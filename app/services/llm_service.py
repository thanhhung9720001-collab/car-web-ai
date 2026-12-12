import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

# Hàm ask_gemini để gửi câu hỏi đến API Gemini và nhận phản hồi
def ask_gemini(question: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    if not api_key:
        raise ValueError("Thiếu GEMINI_API_KEY trong file .env. Vui lòng thêm nó để sử dụng dịch vụ Gemini API.")
    if not model:
        raise ValueError("Thiếu GEMINI_MODEL trong file .env. Vui lòng thêm nó để sử dụng dịch vụ Gemini API.")

    client = genai.Client(api_key=api_key)

    response = client.interactions.create(
        model=model,
        input=question,
    )

    return response.output_text.strip()