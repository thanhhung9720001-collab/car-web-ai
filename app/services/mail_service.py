from email.message import EmailMessage
import os
import smtplib


def send_reset_email(email: str, reset_url: str):
    message = EmailMessage()
    message["From"] = os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "no-reply@example.com"))
    message["To"] = email
    message["Subject"] = "Đặt lại mật khẩu"
    message.set_content(f"Mở link sau để đặt lại mật khẩu:\n{reset_url}")

    host = os.getenv("SMTP_HOST")
    if not host:
        raise RuntimeError("SMTP_HOST chưa được cấu hình; không thể gửi email đặt lại mật khẩu.")
    port = int(os.getenv("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=15) as smtp:
        if os.getenv("SMTP_STARTTLS", "true").lower() == "true":
            smtp.starttls()
        username = os.getenv("SMTP_USER")
        password = os.getenv("SMTP_PASSWORD")
        if username and password:
            smtp.login(username, password)
        smtp.send_message(message)
