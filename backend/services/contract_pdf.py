"""Engine soạn thảo điều khoản pháp lý và xuất file PDF Hợp đồng Đặt cọc Mua bán Xe Ô tô."""

from __future__ import annotations

import hashlib
import io
import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape
import zoneinfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from services.vietnamese_number import number_to_vietnamese_words

TZ_VN = zoneinfo.ZoneInfo("Asia/Ho_Chi_Minh")

SELLER_COMPANY_NAME = "CÔNG TY CỔ PHẦN THƯƠNG MẠI Ô TÔ AUTOMATCH VIỆT NAM"
SELLER_TAX_CODE = "0109876543"
SELLER_REPRESENTATIVE = "Ông/Bà Đại diện Hợp pháp — Giám đốc Showroom"

STATUS_LABELS: Dict[str, str] = {
    "draft": "Bản nháp hợp đồng (Chờ ký & thanh toán)",
    "signed_pending_payment": "Bên mua đã ký điện tử — Chờ thanh toán cọc 10%",
    "active": "ĐÃ CÓ HIỆU LỰC PHÁP LÝ — Đã thanh toán cọc 10%",
    "completed": "ĐÃ HOÀN TẤT BÀN GIAO XE & THANH LÝ HỢP ĐỒNG",
    "cancelled": "ĐÃ HỦY HỢP ĐỒNG",
}

_FONT_REGISTERED = False
_FONT_NAMES = {
    "regular": "LegalSerif",
    "bold": "LegalSerif-Bold",
    "italic": "LegalSerif-Italic",
    "bold_italic": "LegalSerif-BoldItalic",
}

_FONT_CANDIDATES = [
    # Linux (Docker python:3.11-slim + fonts-liberation)
    {
        "regular": "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "bold": "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "italic": "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
        "bold_italic": "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
    },
    # macOS Times New Roman
    {
        "regular": "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
        "bold": "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
        "italic": "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf",
        "bold_italic": "/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf",
    },
    # Linux DejaVu fallback
    {
        "regular": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "bold": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "italic": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "bold_italic": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    },
]


def _ensure_unicode_fonts() -> None:
    """Đăng ký bộ font Serif Unicode hỗ trợ đầy đủ dấu tiếng Việt."""
    global _FONT_REGISTERED
    if _FONT_REGISTERED:
        return

    for candidate in _FONT_CANDIDATES:
        reg_path = candidate["regular"]
        if os.path.exists(reg_path):
            bold_path = candidate["bold"] if os.path.exists(candidate["bold"]) else reg_path
            italic_path = candidate["italic"] if os.path.exists(candidate["italic"]) else reg_path
            bi_path = candidate["bold_italic"] if os.path.exists(candidate["bold_italic"]) else bold_path

            pdfmetrics.registerFont(TTFont(_FONT_NAMES["regular"], reg_path))
            pdfmetrics.registerFont(TTFont(_FONT_NAMES["bold"], bold_path))
            pdfmetrics.registerFont(TTFont(_FONT_NAMES["italic"], italic_path))
            pdfmetrics.registerFont(TTFont(_FONT_NAMES["bold_italic"], bi_path))
            registerFontFamily(
                _FONT_NAMES["regular"],
                normal=_FONT_NAMES["regular"],
                bold=_FONT_NAMES["bold"],
                italic=_FONT_NAMES["italic"],
                boldItalic=_FONT_NAMES["bold_italic"],
            )
            _FONT_REGISTERED = True
            return

    raise RuntimeError(
        "No Unicode Serif TTF font found for Vietnamese legal PDF generation "
        "(expected LiberationSerif, Times New Roman, or DejaVuSerif)."
    )


def format_vnd(amount: int | float | None) -> str:
    val = int(round(amount or 0))
    return f"{val:,}".replace(",", ".") + " VNĐ"


def format_vn_datetime(iso_str: Optional[str] = None) -> str:
    if iso_str:
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            dt_vn = dt.astimezone(TZ_VN)
            return dt_vn.strftime("%H:%M:%S ngày %d/%m/%Y")
        except Exception:
            pass
    return datetime.now(TZ_VN).strftime("%H:%M:%S ngày %d/%m/%Y")


def format_vn_date_formal(iso_str: Optional[str] = None) -> str:
    dt = datetime.now(TZ_VN)
    if iso_str:
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(TZ_VN)
        except Exception:
            pass
    return f"ngày {dt.day:02d} tháng {dt.month:02d} năm {dt.year}"


def build_contract_number(order_id: str, created_at: Optional[str] = None) -> str:
    dt = datetime.now(TZ_VN)
    if created_at:
        try:
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00")).astimezone(TZ_VN)
        except Exception:
            pass
    short_id = (order_id or "PREVIEW").replace("-", "")[:8].upper()
    return f"HĐĐC-{dt.strftime('%Y%m%d')}-{short_id}/AUTOMATCH"


def build_legal_clauses(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Sinh toàn văn 8 điều khoản pháp lý chuẩn cho Hợp đồng đặt cọc mua bán xe ô tô."""
    items = context.get("items") or []
    total_amount = int(context.get("total_amount") or 0)
    deposit_amount = int(context.get("deposit_amount") or 0)
    remaining_amount = int(context.get("remaining_amount") or 0)
    discount_amount = int(context.get("discount_amount") or 0)

    total_words = number_to_vietnamese_words(total_amount)
    deposit_words = number_to_vietnamese_words(deposit_amount)
    remaining_words = number_to_vietnamese_words(remaining_amount)
    discount_words = number_to_vietnamese_words(discount_amount) if discount_amount > 0 else ""

    showroom_name = context.get("showroom_name") or "Showroom AutoMatch Flagship"
    showroom_address = context.get("showroom_address") or "Hệ thống Showroom AutoMatch Việt Nam"
    voucher_code = context.get("voucher_code")
    app_trans_id = context.get("app_trans_id")
    note = context.get("note")

    item_lines: List[str] = []
    for idx, it in enumerate(items, start=1):
        make = it.get("make") or "AutoMatch"
        model = it.get("model") or "Vehicle"
        year = it.get("year") or "Mới"
        qty = int(it.get("quantity") or 1)
        unit_price = int(it.get("price") or 0)
        line_total = unit_price * qty
        specs = []
        if it.get("engine_hp"):
            specs.append(f"Công suất {it['engine_hp']} HP")
        if it.get("fuel_type"):
            specs.append(f"Nhiên liệu: {it['fuel_type']}")
        if it.get("transmission"):
            specs.append(f"Hộp số: {it['transmission']}")
        spec_str = f" ({', '.join(specs)})" if specs else ""
        item_lines.append(
            f"1.{idx}. Xe ô tô {make} {model} — Năm sản xuất {year}{spec_str}; "
            f"Số lượng: {qty:02d} xe; Đơn giá niêm yết: {format_vnd(unit_price)}; "
            f"Thành tiền: {format_vnd(line_total)}."
        )
    if not item_lines:
        item_lines.append("1.1. Xe ô tô theo đơn hàng đặt cọc đã xác nhận trên hệ thống AutoMatch AI.")
    if note:
        item_lines.append(f"Ghi chú yêu cầu riêng của Bên B: {note}.")

    payment_paragraphs = [
        f"2.1. Tổng giá trị hợp đồng (sau ưu đãi, nếu có): {format_vnd(total_amount)} (Bằng chữ: {total_words}).",
        f"2.2. Tiền đặt cọc bảo đảm giao kết và thực hiện hợp đồng (10% tổng giá trị): {format_vnd(deposit_amount)} (Bằng chữ: {deposit_words}).",
        f"2.3. Số tiền còn lại Bên B thanh toán khi nhận bàn giao xe tại Showroom (90%): {format_vnd(remaining_amount)} (Bằng chữ: {remaining_words}).",
    ]
    if discount_amount > 0:
        voucher_label = f" (Mã ưu đãi: {voucher_code})" if voucher_code else ""
        payment_paragraphs.append(
            f"2.4. Giá trị ưu đãi đã khấu trừ{voucher_label}: {format_vnd(discount_amount)} (Bằng chữ: {discount_words})."
        )
    trans_note = f" — Mã giao dịch đối soát ZaloPay: {app_trans_id}." if app_trans_id else "."
    payment_paragraphs.append(
        f"2.5. Phương thức thanh toán tiền đặt cọc: Thanh toán trực tuyến qua cổng ZaloPay Gateway (VNĐ){trans_note} "
        "Số tiền đặt cọc được khấu trừ trực tiếp vào tổng giá trị thanh toán xe khi hai bên tất toán hợp đồng."
    )

    return [
        {
            "title": "ĐIỀU 1. ĐỐI TƯỢNG CỦA HỢP ĐỒNG",
            "paragraphs": [
                "Bên A đồng ý bán và giữ quyền ưu tiên giao xe cho Bên B; Bên B đồng ý đặt cọc để mua xe ô tô với thông số kỹ thuật và số lượng chi tiết như sau:",
                *item_lines,
                f"Địa điểm dự kiến bàn giao xe: {showroom_name} — Địa chỉ: {showroom_address}.",
            ],
        },
        {
            "title": "ĐIỀU 2. GIÁ BÁN, TIỀN ĐẶT CỌC VÀ PHƯƠNG THỨC THANH TOÁN",
            "paragraphs": payment_paragraphs,
        },
        {
            "title": "ĐIỀU 3. THỜI HẠN GIỮ XE, BÀN GIAO XE VÀ HỒ SƠ PHÁP LÝ",
            "paragraphs": [
                "3.1. Thời hạn giữ xe: Kể từ thời điểm Bên A xác nhận nhận đủ tiền đặt cọc theo Điều 2, Bên A có trách nhiệm khóa tồn kho và giữ xe cho Bên B trong thời hạn tối đa 15 (mười lăm) ngày làm việc, trừ trường hợp hai bên có thỏa thuận gia hạn bằng văn bản hoặc phụ lục điện tử.",
                "3.2. Khi bàn giao xe tại Showroom, Bên A có trách nhiệm cung cấp đầy đủ hồ sơ pháp lý hợp lệ theo quy định pháp luật Việt Nam, bao gồm: Hóa đơn giá trị gia tăng (GTGT) điện tử, Giấy chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường (hoặc tờ khai nguồn gốc xe nhập khẩu), Sổ bảo hành chính hãng, bộ chìa khóa tiêu chuẩn và Biên bản bàn giao xe ô tô có chữ ký xác nhận của hai bên.",
                "3.3. Quyền sở hữu và rủi ro đối với xe được chuyển giao cho Bên B kể từ thời điểm Bên B hoàn tất thanh toán 100% giá trị hợp đồng và ký Biên bản bàn giao xe.",
            ],
        },
        {
            "title": "ĐIỀU 4. QUYỀN VÀ NGHĨA VỤ CỦA BÊN A (BÊN BÁN)",
            "paragraphs": [
                "4.1. Bảo đảm xe bàn giao đúng chủng loại, nhãn hiệu, năm sản xuất, thông số kỹ thuật như mô tả tại Điều 1; xe có nguồn gốc hợp pháp, không đang bị tranh chấp, kê biên hay thế chấp bên thứ ba.",
                "4.2. Cập nhật minh bạch tiến độ chuẩn bị xe (đã đặt cọc, đang chuẩn bị xe, sẵn sàng bàn giao) trên hệ thống AutoMatch AI để Bên B theo dõi.",
                "4.3. Bảo mật thông tin cá nhân, thông tin giao dịch của Bên B theo quy định pháp luật hiện hành về bảo vệ dữ liệu cá nhân.",
                "4.4. Yêu cầu Bên B thanh toán đúng hạn số tiền còn lại và hoàn tất thủ tục nhận xe theo đúng thời hạn cam kết.",
            ],
        },
        {
            "title": "ĐIỀU 5. QUYỀN VÀ NGHĨA VỤ CỦA BÊN B (BÊN MUA)",
            "paragraphs": [
                "5.1. Thanh toán đầy đủ tiền đặt cọc theo Điều 2 qua cổng thanh toán được chỉ định trong thời hạn hiệu lực của đơn hàng.",
                "5.2. Có mặt tại Showroom theo lịch hẹn để kiểm tra thực tế tình trạng ngoại thất, nội thất, số khung (VIN), số máy, trang bị đi kèm và thực hiện thanh toán 90% giá trị còn lại trước khi nhận xe.",
                "5.3. Cung cấp trung thực, chính xác thông tin cá nhân (Họ tên, số CCCD/CMND, số điện thoại, địa chỉ, email) để lập hợp đồng, xuất hóa đơn GTGT và hỗ trợ thủ tục đăng ký, đăng kiểm xe.",
            ],
        },
        {
            "title": "ĐIỀU 6. PHẠT CỌC, HỦY HỢP ĐỒNG VÀ HOÀN TRẢ TIỀN ĐẶT CỌC",
            "paragraphs": [
                "6.1. Căn cứ Điều 328 Bộ luật Dân sự năm 2015, nếu Bên B đơn phương từ chối giao kết hoặc không thực hiện nghĩa vụ nhận xe và thanh toán phần còn lại quá thời hạn mà không có lý do bất khả kháng hoặc không do lỗi của Bên A, Bên B mất toàn bộ số tiền đã đặt cọc.",
                "6.2. Nếu Bên A không thể bàn giao đúng xe theo thỏa thuận hoặc vi phạm nghiêm trọng nghĩa vụ giao xe mà không có sự đồng ý đổi mẫu/gia hạn từ Bên B, Bên A có trách nhiệm hoàn trả lại 100% số tiền đặt cọc đã nhận và bồi thường một khoản tiền tương đương số tiền đặt cọc (trừ trường hợp hai bên có thỏa thuận khác bằng văn bản).",
                "6.3. Trường hợp hai bên thống nhất hủy giao dịch trước khi bàn giao do yếu tố khách quan được Bên A phê duyệt, khoản hoàn cọc sẽ được xử lý qua cổng thanh toán ban đầu hoặc chuyển khoản ngân hàng chính chủ trong vòng 05–07 ngày làm việc.",
            ],
        },
        {
            "title": "ĐIỀU 7. BẤT KHẢ KHÁNG VÀ GIẢI QUYẾT TRANH CHẤP",
            "paragraphs": [
                "7.1. Sự kiện bất khả kháng là sự kiện xảy ra một cách khách quan, không thể lường trước được và không thể khắc phục được dù đã áp dụng mọi biện pháp cần thiết (thiên tai, dịch bệnh, thay đổi chính sách pháp luật bắt buộc, sự cố hạ tầng thanh toán liên ngân hàng). Bên bị ảnh hưởng phải thông báo cho bên kia trong vòng 48 giờ.",
                "7.2. Mọi tranh chấp phát sinh từ hoặc liên quan đến Hợp đồng này trước hết được hai bên ưu tiên giải quyết thông qua thương lượng, hòa giải trên tinh thần thiện chí trong thời hạn 15 (mười lăm) ngày kể từ ngày phát sinh tranh chấp. Nếu không đạt được thỏa thuận, một trong các bên có quyền khởi kiện tại Tòa án nhân dân có thẩm quyền tại Việt Nam theo quy định pháp luật.",
            ],
        },
        {
            "title": "ĐIỀU 8. HIỆU LỰC HỢP ĐỒNG VÀ GIÁ TRỊ PHÁP LÝ ĐIỆN TỬ",
            "paragraphs": [
                "8.1. Hợp đồng này được lập dưới dạng thông điệp dữ liệu điện tử theo Luật Giao dịch điện tử số 20/2023/QH15 và có giá trị pháp lý như văn bản giấy.",
                "8.2. Hợp đồng phát sinh hiệu lực pháp lý ràng buộc kể từ thời điểm đáp ứng đồng thời hai điều kiện: (i) Bên B xác nhận ký điện tử đồng ý toàn bộ điều khoản hợp đồng và (ii) Hệ thống ghi nhận giao dịch thanh toán tiền đặt cọc 10% thành công từ cổng ZaloPay.",
                "8.3. Bản PDF chính thức có gắn mã băm xác thực SHA-256 được lưu trữ tập trung trên hệ thống AutoMatch AI để hai bên tra cứu, đối chiếu và tải về bất kỳ lúc nào.",
            ],
        },
    ]


def compute_document_hash(doc_data: Dict[str, Any]) -> str:
    """Tính mã băm SHA-256 cố định từ nội dung pháp lý chuẩn của hợp đồng."""
    canonical = {
        "contract_number": doc_data.get("contract_number"),
        "order_id": doc_data.get("order_id"),
        "status": doc_data.get("status"),
        "buyer_name": doc_data.get("buyer_name"),
        "buyer_phone": doc_data.get("buyer_phone"),
        "buyer_email": doc_data.get("buyer_email"),
        "buyer_id_number": doc_data.get("buyer_id_number"),
        "buyer_address": doc_data.get("buyer_address"),
        "showroom_name": doc_data.get("showroom_name"),
        "total_amount": doc_data.get("total_amount"),
        "deposit_amount": doc_data.get("deposit_amount"),
        "remaining_amount": doc_data.get("remaining_amount"),
        "discount_amount": doc_data.get("discount_amount"),
        "items": doc_data.get("items"),
        "signature_text": doc_data.get("signature_text"),
        "signed_at": doc_data.get("signed_at"),
        "app_trans_id": doc_data.get("app_trans_id"),
    }
    raw = json.dumps(canonical, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def render_contract_pdf(doc_data: Dict[str, Any]) -> bytes:
    """Xuất file PDF Hợp đồng Đặt cọc Mua bán Xe Ô tô chuẩn pháp lý Việt Nam (A4)."""
    _ensure_unicode_fonts()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=26 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"Hợp đồng đặt cọc {doc_data.get('contract_number', '')}",
        author="AutoMatch AI Vietnam",
    )

    f_reg = _FONT_NAMES["regular"]
    f_bold = _FONT_NAMES["bold"]
    f_italic = _FONT_NAMES["italic"]
    f_bi = _FONT_NAMES["bold_italic"]

    navy = colors.HexColor("#0F2942")
    slate = colors.HexColor("#475569")
    border_clr = colors.HexColor("#CBD5E1")
    bg_soft = colors.HexColor("#F8FAFC")
    bg_auth = colors.HexColor("#EFF6FF")
    accent_green = colors.HexColor("#166534")
    accent_amber = colors.HexColor("#B45309")
    accent_red = colors.HexColor("#B91C1C")

    s_quochhieu = ParagraphStyle("QH", fontName=f_bold, fontSize=11.5, leading=15, alignment=TA_CENTER, textColor=colors.black)
    s_tieungu = ParagraphStyle("TN", fontName=f_bold, fontSize=11, leading=14, alignment=TA_CENTER, textColor=colors.black)
    s_title = ParagraphStyle("Title", fontName=f_bold, fontSize=14.5, leading=19, alignment=TA_CENTER, textColor=navy, spaceBefore=6, spaceAfter=2)
    s_subtitle = ParagraphStyle("Sub", fontName=f_bold, fontSize=10.5, leading=14, alignment=TA_CENTER, textColor=slate, spaceAfter=6)
    s_center_italic = ParagraphStyle("CI", fontName=f_italic, fontSize=10, leading=14, alignment=TA_CENTER, textColor=colors.black)
    s_body = ParagraphStyle("Body", fontName=f_reg, fontSize=10.2, leading=14.5, alignment=TA_JUSTIFY, spaceAfter=4, textColor=colors.black)
    s_body_left = ParagraphStyle("BodyL", fontName=f_reg, fontSize=10, leading=14, alignment=TA_LEFT, spaceAfter=3, textColor=colors.black)
    s_italic = ParagraphStyle("Italic", fontName=f_italic, fontSize=9.8, leading=13.5, alignment=TA_JUSTIFY, spaceAfter=3, textColor=colors.black)
    s_clause_h = ParagraphStyle("ClauseH", fontName=f_bold, fontSize=10.8, leading=15, alignment=TA_LEFT, textColor=navy, spaceBefore=8, spaceAfter=4)
    s_party_h = ParagraphStyle("PartyH", fontName=f_bold, fontSize=10.5, leading=14, alignment=TA_LEFT, textColor=navy, spaceBefore=5, spaceAfter=2)
    s_tbl_hdr = ParagraphStyle("TblH", fontName=f_bold, fontSize=9.2, leading=12, alignment=TA_CENTER, textColor=colors.white)
    s_tbl_cell = ParagraphStyle("TblC", fontName=f_reg, fontSize=9.2, leading=12.5, alignment=TA_LEFT, textColor=colors.black)
    s_tbl_right = ParagraphStyle("TblR", fontName=f_reg, fontSize=9.2, leading=12.5, alignment=TA_RIGHT, textColor=colors.black)
    s_tbl_center = ParagraphStyle("TblM", fontName=f_reg, fontSize=9.2, leading=12.5, alignment=TA_CENTER, textColor=colors.black)
    s_sig_title = ParagraphStyle("SigT", fontName=f_bold, fontSize=10, leading=13, alignment=TA_CENTER, textColor=navy)
    s_sig_note = ParagraphStyle("SigN", fontName=f_italic, fontSize=9, leading=12, alignment=TA_CENTER, textColor=slate)
    s_sig_val = ParagraphStyle("SigV", fontName=f_bi, fontSize=11, leading=14, alignment=TA_CENTER, textColor=navy)

    story: List[Any] = []

    # 1. Quốc hiệu & Tiêu ngữ
    story.append(Paragraph("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", s_quochhieu))
    story.append(Paragraph("Độc lập - Tự do - Hạnh phúc", s_tieungu))
    story.append(Spacer(1, 2))
    story.append(HRFlowable(width="36%", thickness=1, color=colors.black, hAlign="CENTER"))
    story.append(Spacer(1, 8))

    # 2. Tiêu đề hợp đồng & Số hiệu
    contract_number = escape(str(doc_data.get("contract_number") or ""))
    formal_date = escape(format_vn_date_formal(doc_data.get("created_at")))
    story.append(Paragraph("HỢP ĐỒNG ĐẶT CỌC MUA BÁN XE Ô TÔ", s_title))
    story.append(Paragraph(f"Số: {contract_number}", s_subtitle))
    story.append(Paragraph(f"Hôm nay, {formal_date}, thông qua Nền tảng Thương mại Ô tô AutoMatch AI.", s_center_italic))
    story.append(Spacer(1, 6))

    # 3. Căn cứ pháp lý
    legal_bases = [
        "Căn cứ Bộ luật Dân sự số 91/2015/QH13 được Quốc hội nước CHXHCN Việt Nam thông qua ngày 24/11/2015 (đặc biệt Điều 328 về Đặt cọc);",
        "Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14/06/2005 và các văn bản hướng dẫn thi hành;",
        "Căn cứ Luật Giao dịch điện tử số 20/2023/QH15 ngày 22/06/2023 về giá trị pháp lý của thông điệp dữ liệu và chữ ký điện tử;",
        "Căn cứ nhu cầu và thỏa thuận tự nguyện của hai bên dưới đây.",
    ]
    for basis in legal_bases:
        story.append(Paragraph(f"<i>- {escape(basis)}</i>", s_italic))

    story.append(Spacer(1, 4))
    story.append(Paragraph("Chúng tôi gồm có:", s_body))

    # 4. Thông tin Bên A & Bên B
    showroom_name = escape(str(doc_data.get("showroom_name") or "Showroom AutoMatch Flagship"))
    showroom_address = escape(str(doc_data.get("showroom_address") or "Hà Nội & TP. Hồ Chí Minh"))
    showroom_phone = escape(str(doc_data.get("showroom_phone") or "1900 8888"))

    buyer_name = escape(str(doc_data.get("buyer_name") or "Quý khách hàng"))
    buyer_phone = escape(str(doc_data.get("buyer_phone") or "Chưa cập nhật"))
    buyer_email = escape(str(doc_data.get("buyer_email") or "Chưa cập nhật"))
    buyer_id = escape(str(doc_data.get("buyer_id_number") or "Bổ sung khi nhận xe"))
    buyer_address = escape(str(doc_data.get("buyer_address") or "Theo hồ sơ khách hàng"))

    story.append(Paragraph("BÊN BÁN / BÊN NHẬN ĐẶT CỌC (Gọi tắt là Bên A):", s_party_h))
    story.append(Paragraph(f"<b>Tên đơn vị:</b> {escape(SELLER_COMPANY_NAME)}", s_body_left))
    story.append(Paragraph(f"<b>Chi nhánh Showroom bàn giao:</b> {showroom_name} — <b>Mã số thuế:</b> {SELLER_TAX_CODE}", s_body_left))
    story.append(Paragraph(f"<b>Địa chỉ giao dịch:</b> {showroom_address} — <b>Điện thoại:</b> {showroom_phone}", s_body_left))
    story.append(Paragraph(f"<b>Đại diện giao dịch:</b> {escape(SELLER_REPRESENTATIVE)}", s_body_left))

    story.append(Paragraph("BÊN MUA / BÊN ĐẶT CỌC (Gọi tắt là Bên B):", s_party_h))
    story.append(Paragraph(f"<b>Họ và tên:</b> {buyer_name} — <b>Số CCCD/CMND:</b> {buyer_id}", s_body_left))
    story.append(Paragraph(f"<b>Số điện thoại:</b> {buyer_phone} — <b>Email nhận HĐĐT:</b> {buyer_email}", s_body_left))
    story.append(Paragraph(f"<b>Địa chỉ liên hệ:</b> {buyer_address}", s_body_left))

    story.append(Spacer(1, 4))
    story.append(Paragraph("Hai bên thống nhất ký kết Hợp đồng đặt cọc mua bán xe ô tô với các điều khoản sau:", s_body))

    # 5. Điều 1 -> Điều 8 + Bảng xe ở Điều 1
    clauses = doc_data.get("clauses") or build_legal_clauses(doc_data)
    items = doc_data.get("items") or []

    for idx, clause in enumerate(clauses):
        story.append(Paragraph(escape(clause["title"]), s_clause_h))
        if idx == 0 and items:
            # Render bảng danh sách xe trong Điều 1
            story.append(Paragraph(escape(clause["paragraphs"][0]), s_body))
            table_rows = [[
                Paragraph("STT", s_tbl_hdr),
                Paragraph("Thông tin xe ô tô &amp; Thông số", s_tbl_hdr),
                Paragraph("SL", s_tbl_hdr),
                Paragraph("Đơn giá niêm yết", s_tbl_hdr),
                Paragraph("Thành tiền", s_tbl_hdr),
            ]]
            for i_idx, item in enumerate(items, start=1):
                make = escape(str(item.get("make") or "AutoMatch"))
                model = escape(str(item.get("model") or "Vehicle"))
                year = escape(str(item.get("year") or "-"))
                qty = int(item.get("quantity") or 1)
                price = int(item.get("price") or 0)
                line_total = price * qty
                extra = []
                if item.get("engine_hp"):
                    extra.append(f"{item['engine_hp']} HP")
                if item.get("fuel_type"):
                    extra.append(str(item["fuel_type"]))
                extra_txt = f"<br/><font size='8' color='#475569'>Thông số: {escape(', '.join(extra))}</font>" if extra else ""
                table_rows.append([
                    Paragraph(str(i_idx), s_tbl_center),
                    Paragraph(f"<b>{make} {model}</b> (Năm SX: {year}){extra_txt}", s_tbl_cell),
                    Paragraph(str(qty), s_tbl_center),
                    Paragraph(escape(format_vnd(price)), s_tbl_right),
                    Paragraph(f"<b>{escape(format_vnd(line_total))}</b>", s_tbl_right),
                ])

            car_table = Table(
                table_rows,
                colWidths=[12 * mm, 76 * mm, 12 * mm, 32 * mm, 32 * mm],
                repeatRows=1,
            )
            car_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("GRID", (0, 0), (-1, -1), 0.5, border_clr),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_soft]),
            ]))
            story.append(Spacer(1, 2))
            story.append(car_table)
            story.append(Spacer(1, 5))
            # Render phần còn lại của Điều 1 (địa điểm bàn giao + ghi chú)
            for p in clause["paragraphs"][1:]:
                if not p.startswith("1."):
                    story.append(Paragraph(escape(p), s_body))
        else:
            for p in clause["paragraphs"]:
                story.append(Paragraph(escape(p), s_body))

    # 6. Khối Xác thực giao dịch điện tử
    status = doc_data.get("status") or "draft"
    status_label = STATUS_LABELS.get(status, status)
    status_color = accent_green if status in ("active", "completed") else (accent_red if status == "cancelled" else accent_amber)
    doc_hash = doc_data.get("document_hash") or compute_document_hash(doc_data)
    signed_by_buyer = bool(doc_data.get("signed_by_buyer"))
    signed_at_str = format_vn_datetime(doc_data.get("signed_at")) if doc_data.get("signed_at") else "Chưa ký"
    sig_txt = escape(str(doc_data.get("signature_text") or "Chưa có chữ ký điện tử"))
    app_trans = escape(str(doc_data.get("app_trans_id") or "Chưa phát sinh giao dịch"))

    auth_rows = [[
        Paragraph(
            f"<b>XÁC THỰC CHỨNG TỪ ĐIỆN TỬ (LUẬT GIAO DỊCH ĐIỆN TỬ 2023)</b><br/>"
            f"<b>Trạng thái hiệu lực:</b> <font color='{status_color.hexval()}'><b>{escape(status_label)}</b></font><br/>"
            f"<b>Xác nhận Bên B:</b> {'Đã ký điện tử' if signed_by_buyer else 'Chưa ký'} — <b>Chữ ký:</b> {sig_txt} — <b>Thời điểm:</b> {escape(signed_at_str)}<br/>"
            f"<b>Mã đối soát ZaloPay:</b> {app_trans} — <b>Phiên bản tài liệu:</b> v{int(doc_data.get('version') or 1)}<br/>"
            f"<b>Mã băm toàn vẹn SHA-256:</b> <font size='8'>{escape(doc_hash)}</font>",
            ParagraphStyle("AuthBox", fontName=f_reg, fontSize=9.2, leading=13.5, alignment=TA_LEFT, textColor=colors.black),
        )
    ]]
    auth_table = Table(auth_rows, colWidths=[164 * mm])
    auth_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_auth),
        ("BOX", (0, 0), (-1, -1), 0.8, navy),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(Spacer(1, 8))

    # 7. Khối chữ ký 2 bên (giữ nguyên trang với KeepTogether)
    buyer_sig_block = (
        f"<b>{sig_txt}</b><br/><font size='8' color='#166534'>Đã xác thực đồng ý lúc {escape(signed_at_str)}</font>"
        if signed_by_buyer
        else "<font size='9' color='#94A3B8'><i>(Chờ Bên B ký xác nhận)</i></font>"
    )
    seller_stamp_block = (
        f"<b>AUTOMATCH AI VIỆT NAM</b><br/>"
        f"<font size='8' color='#1E40AF'>ĐÃ XÁC THỰC HỆ THỐNG<br/>{showroom_name}</font>"
    )
    sig_table = Table(
        [
            [
                Paragraph("ĐẠI DIỆN BÊN A (BÊN BÁN)", s_sig_title),
                Paragraph("ĐẠI DIỆN BÊN B (BÊN MUA)", s_sig_title),
            ],
            [
                Paragraph("(Ký điện tử / Xác thực hệ thống)", s_sig_note),
                Paragraph("(Ký điện tử, ghi rõ họ tên)", s_sig_note),
            ],
            [
                Paragraph(seller_stamp_block, s_sig_val),
                Paragraph(buyer_sig_block, s_sig_val),
            ],
            [
                Paragraph(f"<b>{escape(SELLER_COMPANY_NAME)}</b>", ParagraphStyle("SN1", fontName=f_bold, fontSize=8.5, leading=11, alignment=TA_CENTER)),
                Paragraph(f"<b>{buyer_name}</b>", ParagraphStyle("SN2", fontName=f_bold, fontSize=9.5, leading=12, alignment=TA_CENTER)),
            ],
        ],
        colWidths=[82 * mm, 82 * mm],
    )
    sig_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BOX", (0, 2), (0, 2), 0.7, colors.HexColor("#93C5FD")),
        ("BACKGROUND", (0, 2), (0, 2), colors.HexColor("#F0F9FF")),
    ]))

    story.append(KeepTogether([auth_table, Spacer(1, 10), sig_table]))

    # Header/Footer + Watermark callback per page
    short_hash = doc_hash[:16].upper()
    watermark_text = ""
    if status in ("draft", "signed_pending_payment"):
        watermark_text = "BẢN CHỜ THANH TOÁN CỌC"
    elif status == "cancelled":
        watermark_text = "ĐÃ HỦY HỢP ĐỒNG"

    def _draw_page_chrome(canvas_obj, _doc):
        canvas_obj.saveState()
        page_w, page_h = A4

        if watermark_text:
            canvas_obj.saveState()
            canvas_obj.translate(page_w / 2.0, page_h / 2.0)
            canvas_obj.rotate(38)
            canvas_obj.setFont(f_bold, 34)
            canvas_obj.setFillColor(colors.Color(0.75, 0.75, 0.78, alpha=0.18))
            canvas_obj.drawCentredString(0, 0, watermark_text)
            canvas_obj.restoreState()

        # Footer line & metadata
        canvas_obj.setStrokeColor(border_clr)
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(26 * mm, 15 * mm, page_w - 20 * mm, 15 * mm)
        canvas_obj.setFont(f_reg, 8)
        canvas_obj.setFillColor(slate)
        canvas_obj.drawString(
            26 * mm,
            10.5 * mm,
            f"Số HĐ: {doc_data.get('contract_number', '')} | Mã xác thực: {short_hash}",
        )
        canvas_obj.drawRightString(
            page_w - 20 * mm,
            10.5 * mm,
            f"Trang {canvas_obj.getPageNumber()}",
        )
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return buffer.getvalue()
