import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

# Shortcut: khoa mac dinh chi de chay thu, khi trien khai phai dat bien moi truong SECRET_KEY
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-chi-dung-khi-chay-thu")
ALGORITHM = "HS256"
TOKEN_HOURS = 24
VONG_LAP = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), VONG_LAP).hex()
    return f"pbkdf2${VONG_LAP}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    _, vong, salt, digest = stored.split("$")
    thu = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(vong)).hex()
    return hmac.compare_digest(thu, digest)


def create_token(user_id: int) -> str:
    het_han = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": str(user_id), "exp": het_han}, SECRET_KEY, algorithm=ALGORITHM)


bearer = HTTPBearer()


def get_current_user(
    cred: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(cred.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(401, "Token không hợp lệ hoặc hết hạn")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(401, "Tài khoản không tồn tại")
    if user.status != "active":
        raise HTTPException(403, "Tài khoản đã bị khóa")
    return user


bearer_optional = HTTPBearer(auto_error=False)


def get_optional_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer_optional),
    db: Session = Depends(get_db),
) -> User | None:
    # Không gửi token thì là khách; có gửi mà token sai thì vẫn báo 401
    if cred is None:
        return None
    return get_current_user(cred, db)


# Admin = tài khoản có email nằm trong biến môi trường ADMIN_EMAILS (cách nhau dấu phẩy).
# Ví dụ (Windows): set ADMIN_EMAILS=ban@gmail.com   rồi mới chạy uvicorn
ADMIN_EMAILS = {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}


def is_admin(user: User) -> bool:
    return user.email.lower() in ADMIN_EMAILS


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    # Chưa đăng nhập: get_current_user đã báo 401. Đăng nhập rồi mà không phải admin: 403
    if not is_admin(user):
        raise HTTPException(403, "Chỉ quản trị viên mới dùng được chức năng này")
    return user
