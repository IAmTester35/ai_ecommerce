import asyncio
from fastapi import Depends, Header, HTTPException
from google import genai
from supabase import create_client, Client
from core.config import settings

# Khởi tạo Supabase client tập trung từ cấu hình
if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be configured in environment variables.")

supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

# Khởi tạo Google GenAI client tập trung (mặc định API v1 & httpx2 từ google-genai >= 3.0)
genai_client = genai.Client(api_key=settings.GEMINI_API_KEY)

# Các vai trò quản trị, dùng chung cho mọi router
ADMIN_ROLES = {"owner", "manager", "admin", "staff"}

def get_supabase() -> Client:
    return supabase

async def _extract_user_id_from_header(authorization: str | None) -> str | None:
    """
    Helper trích xuất và xác thực user_id từ JWT Bearer token qua Supabase Auth.
    Chạy async qua thread pool để không block event loop.
    """
    if not authorization:
        return None

    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None

    token = parts[1]
    try:
        user_resp = await asyncio.to_thread(supabase.auth.get_user, token)
        if user_resp and user_resp.user:
            return user_resp.user.id
    except Exception:
        return None

    return None

async def get_current_user_id(authorization: str = Header(None)) -> str:
    """
    Trích xuất user_id từ token. Bắt buộc có token hợp lệ, ngược lại trả về lỗi 401.
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    user_id = await _extract_user_id_from_header(authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token")

    return user_id

async def get_optional_user_id(authorization: str = Header(None)) -> str | None:
    """
    Trích xuất user_id nếu có token hợp lệ, trả về None nếu là khách vãng lai (guest).
    """
    return await _extract_user_id_from_header(authorization)

async def get_user_role(user_id: str) -> str | None:
    """
    Truy vấn vai trò người dùng từ bảng profiles ('user', 'manager', 'owner').
    """
    if not user_id:
        return None
    try:
        res = await asyncio.to_thread(
            supabase.table("profiles")
            .select("role")
            .eq("id", user_id)
            .maybe_single()
            .execute
        )
        if res and res.data:
            return res.data.get("role")
    except Exception:
        return None
    return None

async def require_admin(user_id: str = Depends(get_current_user_id)) -> str:
    """
    Chỉ cho phép quản trị viên: 401 nếu thiếu/sai token, 403 nếu không đủ quyền.
    """
    if await get_user_role(user_id) not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên mới có quyền thực hiện thao tác này.")
    return user_id
