from pathlib import Path
import os

from fastapi import APIRouter, Request, Form, Depends, BackgroundTasks
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.session import get_db
from app.services import user_service
from app.core.security import decode_token, create_access_token, hash_password
from app.models.user import User
from app.services.mail_service import send_reset_email
from app.schemas.user import UserCreate

from jwt.exceptions import InvalidTokenError

from secrets import token_urlsafe
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pydantic import ValidationError



router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")

# Route hiển thị trang đăng nhập
@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

# Route hiển thị trang đăng ký
@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name="register.html")

# Route xử lý POST /register từ form đăng ký
@router.post("/register")
def submit_register(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    cleaned_email = email.strip()
    try:
        data = UserCreate(email=cleaned_email, password=password)
    except ValidationError:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "error": "Email phải đúng định dạng và mật khẩu phải có từ 8 đến 128 ký tự.",
                "email": cleaned_email,
            },
            status_code=422,
        )

    if user_service.get_user_by_email(db, data.email) is not None:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Email đã được đăng ký.", "email": cleaned_email},
            status_code=409,
        )

    user_service.create_user(db, data)
    return RedirectResponse(url="/login", status_code=303)

# Route xử lý POST /login từ form đăng nhập
@router.post("/login")
def submit_login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    cleaned_email = email.strip()
    user = user_service.authenticate(db, cleaned_email, password)

    if user is None:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Email hoặc mật khẩu không đúng.",
                "email": cleaned_email,
            },
            status_code=401,
        )

    token = create_access_token(user.id)
    # Sau POST /login, mã 303 đưa trình duyệt sang GET /.
    response = RedirectResponse(url="/", status_code=303)
    # Trình duyệt lưu JWT và gửi lại qua cookie khi tải trang.
    response.set_cookie(
        "access_token",
        token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        max_age=30 * 60,
    )
    return response

# Route hiển thị trang điều hướng, yêu cầu người dùng đã đăng nhập
@router.get("/")
def home(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
    )

# Route đăng xuất người dùng
@router.post("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("access_token")
    return response

# Route hiển thị trang quên mật khẩu
@router.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="forgot_pw.html",
    )

# Route xử lý POST /forgot-password từ form quên mật khẩu
@router.post("/forgot-password")
def submit_forgot_password(
    request: Request,
    background_tasks: BackgroundTasks,
    email: str = Form(...),
    db: Session = Depends(get_db)
    ):
    user = user_service.get_user_by_email(db, email.strip())
    if user is not None:
        reset_token = token_urlsafe(32)
        user.reset_token_hash = sha256(reset_token.encode()).hexdigest()
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
        db.commit()
        base_url = os.getenv("APP_BASE_URL", str(request.base_url).rstrip("/"))
        reset_url = f"{base_url}/reset-password?token={reset_token}"
        background_tasks.add_task(send_reset_email, email.strip(), reset_url)
    return {"message": "Đã tiếp nhận yêu cầu quên mật khẩu."}

# Route hiển thị trang đặt lại mật khẩu
@router.get("/reset-password", response_class=HTMLResponse)
def reset_password_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="reset_pw.html",
    )

# Route xử lý POST /reset-password từ form đặt lại mật khẩu
@router.post("/reset-password")
def submit_reset_password(
    token: str = Form(...),
    new_password: str = Form(...),
    db: Session = Depends(get_db),
):
    token_hash = sha256(token.encode()).hexdigest()

    statement = select(User).where(
        User.reset_token_hash == token_hash,
        User.reset_token_expires_at > datetime.now(timezone.utc),
    )
    user = db.scalars(statement.with_for_update()).one_or_none()

    if user is None:
        return PlainTextResponse("Mã không hợp lệ hoặc đã hết hạn.", status_code=400)

    if not 8 <= len(new_password) <= 128:
        return PlainTextResponse("Mật khẩu phải có từ 8 đến 128 ký tự.", status_code=400)

    user.password_hash = hash_password(new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    user.updated_at = datetime.now(timezone.utc)
    db.commit()

    return RedirectResponse(url="/login", status_code=303)
