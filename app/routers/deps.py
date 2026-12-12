from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User

# API lấy JWT từ header Authorization: Bearer <token>.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token không hợp lệ hoặc đã hết hạn.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        data = decode_token(token)
        user_id = int(data["sub"])
    except (InvalidTokenError, KeyError, ValueError):
        raise credentials_error

    # JWT hợp lệ vẫn cần trỏ tới một tài khoản còn tồn tại.
    user = db.get(User, user_id)
    if user is None:
        raise credentials_error

    return user