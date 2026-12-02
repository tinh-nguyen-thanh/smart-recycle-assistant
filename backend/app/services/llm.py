"""F3 (B) - gọi Gemini API để viết câu trả lời từ tài liệu tìm được."""
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

LLM_MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = (
    "Bạn là trợ lý phân loại rác tại Việt Nam, nói chuyện thân thiện. "
    "Chỉ dựa trên tài liệu được cung cấp. Trả lời 2-4 câu: nói rác thuộc nhóm nào, "
    "bỏ vào đâu, và các bước cần làm trước khi bỏ (nếu tài liệu có). "
    "Nếu tài liệu không có thông tin, nói rõ là hệ thống chưa có hướng dẫn cho loại rác này "
    "và gợi ý người dùng chụp ảnh để hệ thống nhận diện. Không tự bịa thông tin. "
    "Không mở đầu bằng lời chào. Trả lời theo ngôn ngữ người hỏi."
)


def generate(question: str, docs: list[str]):
    """Gửi câu hỏi kèm tài liệu cho Gemini, trả về dần từng mẩu chữ khi viết ra."""
    prompt = "Tài liệu:\n" + "\n\n".join(docs) + f"\n\nCâu hỏi: {question}"

    response = client.models.generate_content_stream(
        model=LLM_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.0,
        ),
    )

    for chunk in response:
        if chunk.text:
            yield chunk.text