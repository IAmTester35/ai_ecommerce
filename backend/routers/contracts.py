import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from supabase import Client

from core.dependencies import get_current_user_id, get_optional_user_id, get_supabase, get_user_role
from models.contract import (
    ContractGenerateRequest,
    ContractPreviewRequest,
    ContractResponse,
    ContractSignRequest,
)
from services.contract_service import contract_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/contracts", tags=["Contracts"])

ADMIN_ROLES = {"owner", "manager", "admin", "staff"}


async def _verify_order_access(order_id: str, user_id: Optional[str], db: Client) -> None:
    """Nếu caller gửi JWT, xác thực caller là chủ đơn hàng hoặc quản trị viên."""
    if not user_id:
        return
    role = await get_user_role(user_id)
    if role in ADMIN_ROLES:
        return

    res = await asyncio.to_thread(
        db.table("orders")
        .select("user_id")
        .eq("id", order_id)
        .maybe_single()
        .execute
    )
    order_row = res.data if res else None
    if not order_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đơn hàng.")
    if order_row.get("user_id") and order_row.get("user_id") != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bạn không có quyền truy cập hợp đồng này.")


@router.post("/preview", response_model=ContractResponse)
async def preview_contract(
    req: ContractPreviewRequest,
    db: Client = Depends(get_supabase),
):
    """Xem trước nội dung Hợp đồng đặt cọc pháp lý trước khi thanh toán."""
    try:
        return await contract_service.build_preview(req, db=db)
    except Exception as e:
        logger.error(f"Error building contract preview: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/sign", response_model=ContractResponse)
async def sign_contract(
    req: ContractSignRequest,
    request: Request,
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Client = Depends(get_supabase),
):
    """Xác nhận ký điện tử từ Bên mua và xuất file PDF hợp đồng lên Storage."""
    await _verify_order_access(req.order_id, user_id, db)
    client_ip = request.client.host if request.client else None
    try:
        return await contract_service.sign_and_generate_contract(req, db=db, client_ip=client_ip)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Error signing contract for order {req.order_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/generate/{order_id}", response_model=ContractResponse)
async def generate_contract(
    order_id: str,
    req: Optional[ContractGenerateRequest] = None,
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Client = Depends(get_supabase),
):
    """Tạo hoặc tái xuất file PDF hợp đồng pháp lý cho đơn hàng."""
    await _verify_order_access(order_id, user_id, db)
    payload = req or ContractGenerateRequest()
    overrides = payload.model_dump(exclude={"force_regenerate"}, exclude_none=True)
    try:
        return await contract_service.generate_contract_for_order(
            order_id,
            db=db,
            force_regenerate=payload.force_regenerate,
            overrides=overrides or None,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except Exception as e:
        logger.error(f"Error generating contract for order {order_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/{order_id}", response_model=ContractResponse)
async def get_contract(
    order_id: str,
    auto_generate: bool = False,
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Client = Depends(get_supabase),
):
    """Lấy thông tin hợp đồng và toàn văn các điều khoản pháp lý của đơn hàng."""
    await _verify_order_access(order_id, user_id, db)
    try:
        return await contract_service.get_contract(order_id, db=db, auto_generate=auto_generate)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except Exception as e:
        logger.error(f"Error getting contract for order {order_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/{order_id}/pdf")
async def download_contract_pdf(
    order_id: str,
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Client = Depends(get_supabase),
):
    """Trả về file PDF Hợp đồng Đặt cọc Mua bán Xe Ô tô."""
    await _verify_order_access(order_id, user_id, db)
    try:
        pdf_bytes, filename = await contract_service.get_contract_pdf_bytes(order_id, db=db)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except Exception as e:
        logger.error(f"Error streaming contract PDF for order {order_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/{order_id}/upload", response_model=ContractResponse)
async def upload_custom_contract_pdf(
    order_id: str,
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
    db: Client = Depends(get_supabase),
):
    """Admin/Manager tải lên file PDF hợp đồng đã ký đóng dấu thực tế."""
    role = await get_user_role(user_id)
    if role not in ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ quản trị viên hoặc quản lý showroom mới có quyền tải lên hợp đồng.",
        )
    try:
        file_bytes = await file.read()
        return await contract_service.upload_custom_pdf(
            order_id=order_id,
            file_bytes=file_bytes,
            filename=file.filename or "contract.pdf",
            db=db,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Error uploading custom contract PDF for order {order_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
