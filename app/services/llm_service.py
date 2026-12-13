import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

def ask_gemini(question: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()

    if not api_key:
        raise ValueError("Thiếu GEMINI_API_KEY trong file .env. Vui lòng thêm nó để sử dụng dịch vụ Gemini API.")
    if not model:
        model = "gemini-3.8-flash"

    client = genai.Client(api_key=api_key)

    response = client.interactions.create(
        model=model,
        input=question,
    )

    return response.output_text.strip()
