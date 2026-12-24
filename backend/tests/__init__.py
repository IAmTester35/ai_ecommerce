"""Backend test suite. Chạy từ thư mục backend/: python -m unittest discover -s tests -t ."""
import os

# Gán giá trị giả TRƯỚC khi import app: load_dotenv() không ghi đè biến đã có,
# nên test không bao giờ dùng khóa thật hay chạm vào Supabase/Gemini thật.
os.environ.update(
    SUPABASE_URL="https://test.supabase.co",
    SUPABASE_KEY="sb_secret_test",
    GEMINI_API_KEY="test",
)
