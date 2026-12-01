"""Dịch vụ quản lý Hợp đồng Đặt cọc & Mua bán Xe Ô tô (PDF, Storage, Hash & DB Sync)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from supabase import Client

from models.contract import (
    ContractClause,
    ContractPreviewItem,
    ContractPreviewRequest,
    ContractResponse,
    ContractSignRequest,
)
from services.contract_pdf import (
    SELLER_COMPANY_NAME,
    STATUS_LABELS,
    build_contract_number,
    build_legal_clauses,
    compute_document_hash,
    render_contract_pdf,
)
from services.vietnamese_number import number_to_vietnamese_words

logger = logging.getLogger(__name__)

CONTRACTS_BUCKET = "contracts"
MAX_CUSTOM_PDF_BYTES = 10 * 1024 * 1024  # 10 MB


def _safe_ascii_key(contract_number: str) -> str:
    """Chuyển số hiệu hợp đồng thành tên file ASCII an toàn cho Supabase Storage."""
    normalized = contract_number.replace("Đ", "D").replace("đ", "d")
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", normalized).strip("_")
    return cleaned or "contract"


def _is_missing_contracts_table(err: Exception) -> bool:
    msg = str(err)
    return (
        "PGRST205" in msg
        or "42P01" in msg
        or "Could not find the table" in msg
        or 'relation "contracts" does not exist' in msg
        or 'relation "public.contracts" does not exist' in msg
    )


def _append_cache_buster(url: str, version_ts: Optional[int] = None) -> str:
    ts = version_ts or int(time.time())
    clean = url.rstrip("?")
    sep = "&" if "?" in clean else "?"
    return f"{clean}{sep}v={ts}"


class ContractService:
    async def _ensure_bucket(self, db: Client) -> None:
        def _sync_ensure():
            buckets = db.storage.list_buckets() or []
            existing = any(
                (getattr(b, "id", None) == CONTRACTS_BUCKET or getattr(b, "name", None) == CONTRACTS_BUCKET)
                for b in buckets
            )
            if not existing:
                db.storage.create_bucket(CONTRACTS_BUCKET, options={"public": True})

        try:
            await asyncio.to_thread(_sync_ensure)
        except Exception as err:
            if "already exists" not in str(err).lower():
                logger.warning(f"Could not ensure contracts bucket: {err}")

    async def _load_order_full(self, db: Client, order_id: str) -> Dict[str, Any]:
        res = await asyncio.to_thread(
            db.table("orders")
            .select(
                "*, showroom:showrooms(*), voucher:vouchers(*), "
                "profile:profiles!orders_user_id_fkey(*), "
                "order_items(*, car:cars(*))"
            )
            .eq("id", order_id)
            .maybe_single()
            .execute
        )
        data = res.data if res else None
        if not data:
            raise ValueError(f"Không tìm thấy đơn hàng #{order_id} trong hệ thống.")
        return data

    async def _load_showroom(self, db: Client, showroom_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not showroom_id:
            return None
        try:
            res = await asyncio.to_thread(
                db.table("showrooms")
                .select("*")
                .eq("id", showroom_id)
                .maybe_single()
                .execute
            )
            return res.data if res else None
        except Exception:
            return None

    async def _read_metadata(self, db: Client, order_id: str) -> Optional[Dict[str, Any]]:
        # 1. Thử đọc từ bảng SQL contracts trước
        try:
            res = await asyncio.to_thread(
                db.table("contracts")
                .select("*")
                .eq("order_id", order_id)
                .maybe_single()
                .execute
            )
            if res and res.data:
                return res.data
        except Exception as err:
            if not _is_missing_contracts_table(err):
                logger.warning(f"Error reading contracts table for {order_id}: {err}")

        # 2. Fallback: đọc metadata.json từ Supabase Storage
        try:
            raw = await asyncio.to_thread(
                db.storage.from_(CONTRACTS_BUCKET).download,
                f"orders/{order_id}/metadata.json",
            )
            if raw:
                return json.loads(raw.decode("utf-8"))
        except Exception:
            return None
        return None

    async def _save_metadata(self, db: Client, order_id: str, meta: Dict[str, Any]) -> None:
        # Luôn lưu backup metadata.json trong Storage để đảm bảo zero-downtime
        await self._ensure_bucket(db)
        meta_bytes = json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8")
        try:
            await asyncio.to_thread(
                db.storage.from_(CONTRACTS_BUCKET).upload,
                f"orders/{order_id}/metadata.json",
                meta_bytes,
                {"content-type": "application/json", "upsert": "true"},
            )
        except Exception as err:
            logger.warning(f"Failed to persist metadata.json for {order_id}: {err}")

        # Đồng bộ vào bảng SQL contracts nếu bảng đã tồn tại
        db_row = {
            "order_id": order_id,
            "contract_number": meta["contract_number"],
            "status": meta["status"],
            "buyer_name": meta["buyer_name"],
            "buyer_phone": meta.get("buyer_phone") or "",
            "buyer_email": meta.get("buyer_email") or "",
            "buyer_id_number": meta.get("buyer_id_number") or "",
            "buyer_address": meta.get("buyer_address") or "",
            "signed_by_buyer": bool(meta.get("signed_by_buyer")),
            "signed_at": meta.get("signed_at"),
            "signature_text": meta.get("signature_text"),
            "signature_ip": meta.get("signature_ip"),
            "document_hash": meta.get("document_hash"),
            "pdf_url": meta.get("pdf_url"),
            "version": int(meta.get("version") or 1),
            "is_custom_upload": bool(meta.get("is_custom_upload")),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            await asyncio.to_thread(
                db.table("contracts")
                .upsert(db_row, on_conflict="order_id")
                .execute
            )
        except Exception as err:
            if not _is_missing_contracts_table(err):
                logger.warning(f"Failed to upsert contracts row for {order_id}: {err}")

    def _resolve_status(self, order: Dict[str, Any], meta: Optional[Dict[str, Any]]) -> str:
        order_status = order.get("status") or "pending"
        deposit_paid = order.get("deposit_status") == "paid" or order.get("payment_status") == "paid"
        if order_status == "cancelled":
            return "cancelled"
        if order_status == "completed":
            return "completed"
        if deposit_paid or order_status in ("deposit_paid", "preparing_car", "ready_for_pickup"):
            return "active"
        if meta and meta.get("signed_by_buyer"):
            return "signed_pending_payment"
        return "draft"

    def _build_order_context(
        self,
        order: Dict[str, Any],
        meta: Optional[Dict[str, Any]],
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        overrides = overrides or {}
        meta = meta or {}
        profile = order.get("profile") or {}
        showroom = order.get("showroom") or {}
        voucher = order.get("voucher") or {}

        items: List[Dict[str, Any]] = []
        for oi in order.get("order_items") or []:
            car = oi.get("car") or {}
            car_meta = car.get("metadata") or {}
            items.append({
                "car_id": oi.get("car_id") or car.get("id"),
                "make": car.get("make") or "AutoMatch",
                "model": car.get("model") or "Vehicle",
                "year": car.get("year"),
                "price": int(oi.get("price") or car.get("price") or 0),
                "quantity": int(oi.get("quantity") or 1),
                "engine_hp": car.get("engine_hp"),
                "fuel_type": car_meta.get("engine_fuel_type") or car_meta.get("fuel_type"),
                "transmission": car_meta.get("transmission_type"),
            })

        total_amount = int(order.get("total_amount") or 0)
        deposit_amount = int(order.get("deposit_amount") or 0)
        remaining_amount = int(order.get("remaining_amount") or max(0, total_amount - deposit_amount))
        discount_amount = int(order.get("discount_amount") or 0)

        buyer_name = (
            overrides.get("buyer_name")
            or meta.get("buyer_name")
            or order.get("customer_name")
            or profile.get("full_name")
            or "Quý khách hàng"
        )
        buyer_phone = (
            overrides.get("buyer_phone")
            if overrides.get("buyer_phone") is not None
            else (meta.get("buyer_phone") or order.get("phone") or profile.get("phone") or "")
        )
        buyer_email = (
            overrides.get("buyer_email")
            if overrides.get("buyer_email") is not None
            else (meta.get("buyer_email") or profile.get("email") or "")
        )
        buyer_id_number = (
            overrides.get("buyer_id_number")
            if overrides.get("buyer_id_number") is not None
            else (meta.get("buyer_id_number") or "")
        )
        buyer_address = (
            overrides.get("buyer_address")
            if overrides.get("buyer_address") is not None
            else (meta.get("buyer_address") or "")
        )

        contract_number = meta.get("contract_number") or build_contract_number(
            order["id"], order.get("created_at")
        )
        status = self._resolve_status(order, {**meta, **overrides})

        doc_data: Dict[str, Any] = {
            "order_id": order["id"],
            "contract_number": contract_number,
            "status": status,
            "status_label": STATUS_LABELS.get(status, status),
            "created_at": order.get("created_at"),
            "buyer_name": buyer_name,
            "buyer_phone": buyer_phone,
            "buyer_email": buyer_email,
            "buyer_id_number": buyer_id_number,
            "buyer_address": buyer_address,
            "seller_name": SELLER_COMPANY_NAME,
            "showroom_name": showroom.get("name") or "Showroom AutoMatch Flagship",
            "showroom_address": showroom.get("address") or "Hà Nội & TP. Hồ Chí Minh",
            "showroom_phone": showroom.get("phone") or "1900 8888",
            "voucher_code": voucher.get("code"),
            "note": order.get("note"),
            "app_trans_id": order.get("app_trans_id"),
            "total_amount": total_amount,
            "deposit_amount": deposit_amount,
            "remaining_amount": remaining_amount,
            "discount_amount": discount_amount,
            "items": items,
            "signed_by_buyer": bool(overrides.get("signed_by_buyer", meta.get("signed_by_buyer", False))),
            "signed_at": overrides.get("signed_at") or meta.get("signed_at"),
            "signature_text": overrides.get("signature_text") or meta.get("signature_text"),
            "signature_ip": overrides.get("signature_ip") or meta.get("signature_ip"),
            "version": int(overrides.get("version") or meta.get("version") or 1),
            "is_custom_upload": bool(overrides.get("is_custom_upload", meta.get("is_custom_upload", False))),
            "pdf_url": meta.get("pdf_url") or order.get("contract_url"),
        }
        doc_data["clauses"] = build_legal_clauses(doc_data)
        doc_data["document_hash"] = compute_document_hash(doc_data)
        return doc_data

    def _to_response(self, doc_data: Dict[str, Any]) -> ContractResponse:
        total_amount = int(doc_data.get("total_amount") or 0)
        deposit_amount = int(doc_data.get("deposit_amount") or 0)
        remaining_amount = int(doc_data.get("remaining_amount") or 0)
        return ContractResponse(
            order_id=doc_data["order_id"],
            contract_number=doc_data["contract_number"],
            status=doc_data["status"],
            status_label=doc_data["status_label"],
            pdf_url=doc_data.get("pdf_url"),
            document_hash=doc_data["document_hash"],
            version=int(doc_data.get("version") or 1),
            signed_by_buyer=bool(doc_data.get("signed_by_buyer")),
            signed_at=doc_data.get("signed_at"),
            signature_text=doc_data.get("signature_text"),
            buyer_name=doc_data["buyer_name"],
            buyer_phone=doc_data.get("buyer_phone") or "",
            buyer_email=doc_data.get("buyer_email") or "",
            buyer_id_number=doc_data.get("buyer_id_number") or "",
            buyer_address=doc_data.get("buyer_address") or "",
            seller_name=doc_data.get("seller_name") or SELLER_COMPANY_NAME,
            showroom_name=doc_data.get("showroom_name") or "Showroom AutoMatch Flagship",
            showroom_address=doc_data.get("showroom_address") or "Hà Nội & TP. Hồ Chí Minh",
            showroom_phone=doc_data.get("showroom_phone") or "1900 8888",
            total_amount=total_amount,
            total_amount_words=number_to_vietnamese_words(total_amount),
            deposit_amount=deposit_amount,
            deposit_amount_words=number_to_vietnamese_words(deposit_amount),
            remaining_amount=remaining_amount,
            remaining_amount_words=number_to_vietnamese_words(remaining_amount),
            discount_amount=int(doc_data.get("discount_amount") or 0),
            app_trans_id=doc_data.get("app_trans_id"),
            is_custom_upload=bool(doc_data.get("is_custom_upload")),
            generated_at=doc_data.get("generated_at") or datetime.now(timezone.utc).isoformat(),
            items=[ContractPreviewItem(**it) for it in doc_data.get("items") or []],
            clauses=[ContractClause(**c) for c in doc_data.get("clauses") or []],
        )

    async def build_preview(self, req: ContractPreviewRequest, db: Optional[Client] = None) -> ContractResponse:
        showroom = await self._load_showroom(db, req.showroom_id) if (db and req.showroom_id) else None
        items = [it.model_dump() for it in req.items]
        total_amount = req.total_amount or sum(int(i["price"]) * int(i["quantity"]) for i in items)
        deposit_amount = req.deposit_amount if req.deposit_amount > 0 else min(round(total_amount * 0.10), total_amount)
        remaining_amount = req.remaining_amount if req.remaining_amount > 0 else max(0, total_amount - deposit_amount)

        now_iso = datetime.now(timezone.utc).isoformat()
        doc_data: Dict[str, Any] = {
            "order_id": "PREVIEW",
            "contract_number": build_contract_number("PREVIEW", now_iso),
            "status": "draft",
            "status_label": STATUS_LABELS["draft"],
            "created_at": now_iso,
            "generated_at": now_iso,
            "buyer_name": req.buyer_name.strip(),
            "buyer_phone": (req.buyer_phone or "").strip(),
            "buyer_email": (req.buyer_email or "").strip(),
            "buyer_id_number": (req.buyer_id_number or "").strip(),
            "buyer_address": (req.buyer_address or "").strip(),
            "seller_name": SELLER_COMPANY_NAME,
            "showroom_name": req.showroom_name or (showroom.get("name") if showroom else "Showroom AutoMatch Flagship"),
            "showroom_address": req.showroom_address or (showroom.get("address") if showroom else "Hà Nội & TP. Hồ Chí Minh"),
            "showroom_phone": req.showroom_phone or (showroom.get("phone") if showroom else "1900 8888"),
            "voucher_code": req.voucher_code,
            "note": req.note,
            "app_trans_id": None,
            "total_amount": int(total_amount),
            "deposit_amount": int(deposit_amount),
            "remaining_amount": int(remaining_amount),
            "discount_amount": int(req.discount_amount or 0),
            "items": items,
            "signed_by_buyer": False,
            "signed_at": None,
            "signature_text": None,
            "version": 1,
            "is_custom_upload": False,
            "pdf_url": None,
        }
        doc_data["clauses"] = build_legal_clauses(doc_data)
        doc_data["document_hash"] = compute_document_hash(doc_data)
        return self._to_response(doc_data)

    async def _render_and_upload_pdf(self, db: Client, doc_data: Dict[str, Any]) -> str:
        await self._ensure_bucket(db)
        pdf_bytes = await asyncio.to_thread(render_contract_pdf, doc_data)
        safe_name = _safe_ascii_key(doc_data["contract_number"])
        storage_path = f"orders/{doc_data['order_id']}/{safe_name}.pdf"

        await asyncio.to_thread(
            db.storage.from_(CONTRACTS_BUCKET).upload,
            storage_path,
            pdf_bytes,
            {"content-type": "application/pdf", "upsert": "true"},
        )
        public_url = db.storage.from_(CONTRACTS_BUCKET).get_public_url(storage_path)
        return _append_cache_buster(public_url)

    async def _persist_contract_state(self, db: Client, order_id: str, doc_data: Dict[str, Any]) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        doc_data["generated_at"] = now_iso
        meta = {
            "order_id": order_id,
            "contract_number": doc_data["contract_number"],
            "status": doc_data["status"],
            "buyer_name": doc_data["buyer_name"],
            "buyer_phone": doc_data.get("buyer_phone") or "",
            "buyer_email": doc_data.get("buyer_email") or "",
            "buyer_id_number": doc_data.get("buyer_id_number") or "",
            "buyer_address": doc_data.get("buyer_address") or "",
            "signed_by_buyer": bool(doc_data.get("signed_by_buyer")),
            "signed_at": doc_data.get("signed_at"),
            "signature_text": doc_data.get("signature_text"),
            "signature_ip": doc_data.get("signature_ip"),
            "document_hash": doc_data["document_hash"],
            "pdf_url": doc_data.get("pdf_url"),
            "version": int(doc_data.get("version") or 1),
            "is_custom_upload": bool(doc_data.get("is_custom_upload")),
            "generated_at": now_iso,
        }
        await self._save_metadata(db, order_id, meta)

        # Cập nhật contract_url lên bảng orders (SSOT cho cả ecommerce-car & admin-dashboard)
        if doc_data.get("pdf_url"):
            await asyncio.to_thread(
                db.table("orders")
                .update({
                    "contract_url": doc_data["pdf_url"],
                    "updated_at": now_iso,
                })
                .eq("id", order_id)
                .execute
            )

    async def sign_and_generate_contract(
        self,
        req: ContractSignRequest,
        db: Client,
        client_ip: Optional[str] = None,
    ) -> ContractResponse:
        if not req.agreed_terms:
            raise ValueError("Bên mua bắt buộc phải đồng ý điều khoản hợp đồng trước khi ký điện tử.")
        sig_clean = req.signature_text.strip()
        if not sig_clean:
            raise ValueError("Vui lòng nhập họ tên chữ ký điện tử để xác nhận hợp đồng.")

        order = await self._load_order_full(db, req.order_id)
        existing_meta = await self._read_metadata(db, req.order_id)
        next_version = (int(existing_meta.get("version") or 0) + 1) if existing_meta else 1

        overrides = {
            "buyer_name": req.buyer_name.strip(),
            "buyer_phone": (req.buyer_phone or "").strip(),
            "buyer_email": (req.buyer_email or "").strip(),
            "buyer_id_number": (req.buyer_id_number or "").strip(),
            "buyer_address": (req.buyer_address or "").strip(),
            "signed_by_buyer": True,
            "signed_at": datetime.now(timezone.utc).isoformat(),
            "signature_text": sig_clean,
            "signature_ip": client_ip or "",
            "version": next_version,
            "is_custom_upload": False,
        }
        doc_data = self._build_order_context(order, existing_meta, overrides=overrides)
        doc_data["pdf_url"] = await self._render_and_upload_pdf(db, doc_data)
        await self._persist_contract_state(db, req.order_id, doc_data)
        return self._to_response(doc_data)

    async def generate_contract_for_order(
        self,
        order_id: str,
        db: Client,
        force_regenerate: bool = False,
        overrides: Optional[Dict[str, Any]] = None,
    ) -> ContractResponse:
        order = await self._load_order_full(db, order_id)
        existing_meta = await self._read_metadata(db, order_id)

        if (
            existing_meta
            and existing_meta.get("pdf_url")
            and not force_regenerate
            and not overrides
        ):
            doc_data = self._build_order_context(order, existing_meta)
            return self._to_response(doc_data)

        merged_overrides = dict(overrides or {})
        if existing_meta:
            merged_overrides["version"] = int(existing_meta.get("version") or 1) + (1 if force_regenerate else 0)
        merged_overrides.setdefault("is_custom_upload", False)

        doc_data = self._build_order_context(order, existing_meta, overrides=merged_overrides)
        doc_data["pdf_url"] = await self._render_and_upload_pdf(db, doc_data)
        await self._persist_contract_state(db, order_id, doc_data)
        return self._to_response(doc_data)

    async def sync_contract_on_payment_paid(
        self,
        order_id: str,
        db: Client,
        app_trans_id: Optional[str] = None,
    ) -> Optional[ContractResponse]:
        """Tự động kích hoạt hiệu lực hợp đồng & xuất PDF bản chính thức khi thanh toán cọc thành công."""
        order = await self._load_order_full(db, order_id)
        if app_trans_id and not order.get("app_trans_id"):
            order["app_trans_id"] = app_trans_id

        existing_meta = await self._read_metadata(db, order_id)
        next_version = (int(existing_meta.get("version") or 1) + 1) if existing_meta else 1
        overrides: Dict[str, Any] = {
            "version": next_version,
            "is_custom_upload": False,
        }
        # Nếu khách đã đồng ý điều khoản ở checkout nhưng chưa kịp gọi /sign thì ghi nhận chữ ký theo tên đặt cọc
        if not existing_meta or not existing_meta.get("signed_by_buyer"):
            buyer_label = order.get("customer_name") or (order.get("profile") or {}).get("full_name") or "Khách hàng"
            overrides.update({
                "signed_by_buyer": True,
                "signed_at": datetime.now(timezone.utc).isoformat(),
                "signature_text": buyer_label,
            })

        doc_data = self._build_order_context(order, existing_meta, overrides=overrides)
        doc_data["pdf_url"] = await self._render_and_upload_pdf(db, doc_data)
        await self._persist_contract_state(db, order_id, doc_data)

        user_id = order.get("user_id")
        if user_id:
            try:
                await asyncio.to_thread(
                    db.table("notifications").insert({
                        "user_id": user_id,
                        "title": "Hợp đồng điện tử đã có hiệu lực",
                        "content": f"Hợp đồng {doc_data['contract_number']} đã được kích hoạt và sẵn sàng tải PDF.",
                        "type": "order",
                    }).execute
                )
            except Exception as notif_err:
                logger.warning(f"Could not insert contract activation notification: {notif_err}")

        return self._to_response(doc_data)

    async def get_contract(
        self,
        order_id: str,
        db: Client,
        auto_generate: bool = False,
    ) -> ContractResponse:
        order = await self._load_order_full(db, order_id)
        existing_meta = await self._read_metadata(db, order_id)

        if auto_generate and (not existing_meta or not existing_meta.get("pdf_url")):
            return await self.generate_contract_for_order(order_id, db, force_regenerate=False)

        doc_data = self._build_order_context(order, existing_meta)
        return self._to_response(doc_data)

    async def get_contract_pdf_bytes(self, order_id: str, db: Client) -> tuple[bytes, str]:
        order = await self._load_order_full(db, order_id)
        existing_meta = await self._read_metadata(db, order_id)
        doc_data = self._build_order_context(order, existing_meta)
        safe_name = _safe_ascii_key(doc_data["contract_number"])

        # Nếu admin đã upload PDF tùy chỉnh, ưu tiên tải bản tùy chỉnh từ Storage
        if existing_meta and existing_meta.get("is_custom_upload") and existing_meta.get("storage_path"):
            try:
                pdf_bytes = await asyncio.to_thread(
                    db.storage.from_(CONTRACTS_BUCKET).download,
                    existing_meta["storage_path"],
                )
                if pdf_bytes:
                    return pdf_bytes, f"{safe_name}.pdf"
            except Exception:
                pass

        # Nếu chưa có PDF trên Storage thì tự động sinh & lưu luôn
        if not existing_meta or not existing_meta.get("pdf_url"):
            generated = await self.generate_contract_for_order(order_id, db, force_regenerate=False)
            safe_name = _safe_ascii_key(generated.contract_number)

        storage_path = f"orders/{order_id}/{safe_name}.pdf"
        try:
            pdf_bytes = await asyncio.to_thread(
                db.storage.from_(CONTRACTS_BUCKET).download,
                storage_path,
            )
            if pdf_bytes:
                return pdf_bytes, f"{safe_name}.pdf"
        except Exception:
            pass

        pdf_bytes = await asyncio.to_thread(render_contract_pdf, doc_data)
        return pdf_bytes, f"{safe_name}.pdf"

    async def upload_custom_pdf(
        self,
        order_id: str,
        file_bytes: bytes,
        filename: str,
        db: Client,
    ) -> ContractResponse:
        if not file_bytes or len(file_bytes) > MAX_CUSTOM_PDF_BYTES:
            raise ValueError("File PDF không hợp lệ hoặc vượt quá dung lượng tối đa 10 MB.")
        if not file_bytes.lstrip().startswith(b"%PDF-"):
            raise ValueError("Tệp tải lên phải là định dạng PDF hợp lệ (%PDF-).")

        order = await self._load_order_full(db, order_id)
        existing_meta = await self._read_metadata(db, order_id)
        ts = int(time.time())
        storage_path = f"orders/{order_id}/custom_v{ts}.pdf"

        await self._ensure_bucket(db)
        await asyncio.to_thread(
            db.storage.from_(CONTRACTS_BUCKET).upload,
            storage_path,
            file_bytes,
            {"content-type": "application/pdf", "upsert": "true"},
        )
        public_url = _append_cache_buster(
            db.storage.from_(CONTRACTS_BUCKET).get_public_url(storage_path),
            version_ts=ts,
        )

        next_version = (int(existing_meta.get("version") or 0) + 1) if existing_meta else 1
        doc_data = self._build_order_context(
            order,
            existing_meta,
            overrides={"version": next_version, "is_custom_upload": True},
        )
        doc_data["pdf_url"] = public_url
        doc_data["generated_at"] = datetime.now(timezone.utc).isoformat()

        meta = {
            "order_id": order_id,
            "contract_number": doc_data["contract_number"],
            "status": doc_data["status"],
            "buyer_name": doc_data["buyer_name"],
            "buyer_phone": doc_data.get("buyer_phone") or "",
            "buyer_email": doc_data.get("buyer_email") or "",
            "buyer_id_number": doc_data.get("buyer_id_number") or "",
            "buyer_address": doc_data.get("buyer_address") or "",
            "signed_by_buyer": bool(doc_data.get("signed_by_buyer")),
            "signed_at": doc_data.get("signed_at"),
            "signature_text": doc_data.get("signature_text"),
            "signature_ip": doc_data.get("signature_ip"),
            "document_hash": doc_data["document_hash"],
            "pdf_url": public_url,
            "storage_path": storage_path,
            "original_filename": filename,
            "version": next_version,
            "is_custom_upload": True,
            "generated_at": doc_data["generated_at"],
        }
        await self._save_metadata(db, order_id, meta)
        await asyncio.to_thread(
            db.table("orders")
            .update({"contract_url": public_url, "updated_at": doc_data["generated_at"]})
            .eq("id", order_id)
            .execute
        )
        return self._to_response(doc_data)


contract_service = ContractService()
