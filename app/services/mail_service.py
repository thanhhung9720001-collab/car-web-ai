from email.message import EmailMessage
from smtplib import SMTP


def send_reset_email(email: str, reset_url: str):
    message = EmailMessage()
    message["From"] = "no-reply@asm.test"
    message["To"] = email
    message["Subject"] = "Đặt lại mật khẩu"
    message.set_content(f"Mở link sau để đặt lại mật khẩu:\n{reset_url}")

    with SMTP("127.0.0.1", 1025, timeout=5) as smtp:
        smtp.send_message(message)