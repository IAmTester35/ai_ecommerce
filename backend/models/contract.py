from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ContractStatus = Literal[
    "draft",
    "signed_pending_payment",
    "active",
    "completed",
    "cancelled",
]


class ContractPreviewItem(BaseModel):
    car_id: Optional[str] = None
    make: str = "AutoMatch"
    model: str = "Vehicle"
    year: Optional[int] = None
    price: int = 0
    quantity: int = Field(1, ge=1)
    engine_hp: Optional[int] = None
    fuel_type: Optional[str] = None
    transmission: Optional[str] = None


class ContractPreviewRequest(BaseModel):
    buyer_name: str = Field(..., min_length=1, description="Họ và tên Bên B (Người mua)")
    buyer_phone: Optional[str] = ""
    buyer_email: Optional[str] = ""
    buyer_id_number: Optional[str] = ""
    buyer_address: Optional[str] = ""
    showroom_id: Optional[str] = None
    showroom_name: Optional[str] = None
    showroom_address: Optional[str] = None
    showroom_phone: Optional[str] = None
    items: List[ContractPreviewItem] = Field(default_factory=list)
    total_amount: int = Field(0, ge=0)
    deposit_amount: int = Field(0, ge=0)
    remaining_amount: int = Field(0, ge=0)
    discount_amount: int = Field(0, ge=0)
    voucher_code: Optional[str] = None
    note: Optional[str] = None


class ContractSignRequest(BaseModel):
    order_id: str = Field(..., description="Mã đơn hàng UUID")
    buyer_name: str = Field(..., min_length=1)
    buyer_phone: Optional[str] = ""
    buyer_email: Optional[str] = ""
    buyer_id_number: Optional[str] = ""
    buyer_address: Optional[str] = ""
    signature_text: str = Field(..., min_length=1, description="Chữ ký điện tử (họ tên xác nhận)")
    agreed_terms: bool = True


class ContractGenerateRequest(BaseModel):
    force_regenerate: bool = False
    buyer_name: Optional[str] = None
    buyer_phone: Optional[str] = None
    buyer_email: Optional[str] = None
    buyer_id_number: Optional[str] = None
    buyer_address: Optional[str] = None


class ContractClause(BaseModel):
    title: str
    paragraphs: List[str] = Field(default_factory=list)


class ContractResponse(BaseModel):
    order_id: str
    contract_number: str
    status: ContractStatus
    status_label: str
    pdf_url: Optional[str] = None
    document_hash: str
    version: int = 1
    signed_by_buyer: bool = False
    signed_at: Optional[str] = None
    signature_text: Optional[str] = None
    buyer_name: str
    buyer_phone: str = ""
    buyer_email: str = ""
    buyer_id_number: str = ""
    buyer_address: str = ""
    seller_name: str
    showroom_name: str
    showroom_address: str
    showroom_phone: str
    total_amount: int
    total_amount_words: str
    deposit_amount: int
    deposit_amount_words: str
    remaining_amount: int
    remaining_amount_words: str
    discount_amount: int = 0
    app_trans_id: Optional[str] = None
    is_custom_upload: bool = False
    generated_at: str
    items: List[ContractPreviewItem] = Field(default_factory=list)
    clauses: List[ContractClause] = Field(default_factory=list)
