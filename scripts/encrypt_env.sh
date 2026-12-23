#!/usr/bin/env bash
set -euo pipefail

# Ngăn macOS tạo file AppleDouble (._*) chứa metadata/extended attributes
export COPYFILE_DISABLE=1

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

SECRET_FILE="${REPO_ROOT}/secret.txt"
ENC_FILE="${REPO_ROOT}/secrets.enc"

# 1. Kiểm tra hoặc tự tạo secret.txt nếu chưa có
if [ ! -f "$SECRET_FILE" ]; then
    echo "[i] Chưa có secret.txt. Đang tạo khóa AES-256 ngẫu nhiên..."
    openssl rand -base64 24 | tr -d '\r\n' > "$SECRET_FILE"
    chmod 600 "$SECRET_FILE"
    echo "[+] Đã tạo file secret.txt thành công! (Lưu ý: File này đã nằm trong .gitignore)"
fi

# 2. Tìm tất cả file .env (loại trừ node_modules, .venv, .git, .example và file rác ._*)
ENV_FILES=$(find . -type f \( -name ".env" -o -name ".env.local" \) \
    -not -name "._*" \
    -not -path "*/node_modules/*" \
    -not -path "*/.venv/*" \
    -not -path "*/.git/*" \
    -not -name "*.example" | sort)

if [ -z "$ENV_FILES" ]; then
    echo "[!] Không tìm thấy file .env nào để mã hóa."
    exit 0
fi

# 2b. Bỏ qua nếu secrets.enc hiện tại đã chứa đúng nội dung các file .env
#     (salt ngẫu nhiên khiến secrets.enc đổi byte ở mỗi lần mã hóa -> luôn tạo commit thừa).
if [ -f "$ENC_FILE" ]; then
    CHECK_DIR="$(mktemp -d)"
    trap 'rm -rf "$CHECK_DIR"' EXIT
    if openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass file:"$SECRET_FILE" -in "$ENC_FILE" 2>/dev/null \
        | tar -xf - -C "$CHECK_DIR" --exclude="._*" 2>/dev/null; then
        SAME=1
        OLD_LIST="$(cd "$CHECK_DIR" && find . -type f -not -name "._*" | sort)"
        [ "$OLD_LIST" = "$ENV_FILES" ] || SAME=0
        if [ "$SAME" = 1 ]; then
            for f in $ENV_FILES; do
                cmp -s "$f" "$CHECK_DIR/$f" || { SAME=0; break; }
            done
        fi
        if [ "$SAME" = 1 ]; then
            echo "[=] Các file .env không đổi, giữ nguyên secrets.enc."
            exit 0
        fi
    fi
fi

echo "[1/2] Đang đóng gói các file .env:"
for f in $ENV_FILES; do
    echo "  -> $f"
done

# 3. Nén và mã hóa bằng AES-256-CBC PBKDF2 (100,000 iterations)
TAR_CMD=(tar)
if tar --help 2>&1 | grep -q -- "--no-mac-metadata"; then
    TAR_CMD=(tar --no-mac-metadata)
fi
"${TAR_CMD[@]}" -cf - $ENV_FILES | openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -pass file:"$SECRET_FILE" -out "$ENC_FILE"

echo "[2/2] Mã hóa AES-256 thành công: secrets.enc"
echo "========================================================================"
echo " ĐÃ CẬP NHẬT: secrets.enc"
echo " Bạn chỉ cần gửi duy nhất file 'secret.txt' cho user tin cậy."
echo "========================================================================"
