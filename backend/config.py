"""
config.py — VocabFlow Backend
Tập trung toàn bộ cấu hình từ biến môi trường vào một nơi duy nhất.
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class Config:
    # ── MongoDB ────────────────────────────────────────────────────────────────
    MONGO_URI: str = os.getenv("MONGO_URI", "")

    # ── Flask Security ─────────────────────────────────────────────────────────
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ACCESS_TOKEN_EXPIRES:  timedelta = timedelta(minutes=60)   # ngắn hạn
    JWT_REFRESH_TOKEN_EXPIRES: timedelta = timedelta(days=30)      # dài hạn

    # ── AI ─────────────────────────────────────────────────────────────────────
    # Hỗ trợ nhiều key xoay vòng: GEMINI_API_KEYS="key1,key2,key3"
    # hoặc chỉ dùng GEMINI_API_KEY một mình (tương thích ngược)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_API_KEYS: list = [
        k.strip()
        for k in os.getenv("GEMINI_API_KEYS", os.getenv("GEMINI_API_KEY", "")).split(",")
        if k.strip()
    ]

    # ── File Storage ───────────────────────────────────────────────────────────
    BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
    AUDIO_CACHE_DIR: str    = os.path.join(BASE_DIR, "audio_cache")
    AVATAR_DIR: str         = os.path.join(BASE_DIR, "static", "avatars")
    TOEIC_AUDIO_DIR: str    = os.path.join(BASE_DIR, "static", "toeic_audio")
    TOEIC_IMAGE_DIR: str    = os.path.join(BASE_DIR, "static", "toeic_images")
    MAX_AUDIO_SIZE_MB: int      = int(os.getenv("MAX_AUDIO_SIZE_MB", 50))
    MAX_IMAGE_SIZE_MB: int      = int(os.getenv("MAX_IMAGE_SIZE_MB", 10))
    # Giới hạn kích thước file upload cho tạo bộ từ (PDF/DOCX/TXT/ảnh)
    # Override bằng biến môi trường: MAX_FILE_UPLOAD_MB=50
    MAX_FILE_UPLOAD_MB: int     = int(os.getenv("MAX_FILE_UPLOAD_MB", 50))
    # Số ký tự tối đa gửi cho Gemini AI để phân tích từ vựng
    # Lớn hơn → nhiều từ hơn nhưng chậm hơn; retry logic sẽ tự giảm nếu timeout
    MAX_ANALYZE_CHARS: int      = int(os.getenv("MAX_ANALYZE_CHARS", 30000))

    # ── Server ─────────────────────────────────────────────────────────────────
    DEBUG: bool = os.getenv("FLASK_ENV") == "development"
    PORT: int = int(os.getenv("PORT", 5000))

    @classmethod
    def validate(cls) -> None:
        """Kiểm tra các config bắt buộc khi khởi động."""
        import logging
        _log = logging.getLogger(__name__)

        if not cls.MONGO_URI:
            raise ValueError("MONGO_URI environment variable not set.")
        if not cls.SECRET_KEY:
            raise ValueError("SECRET_KEY phải được set trong .env")
        if not cls.JWT_SECRET_KEY:
            raise ValueError("JWT_SECRET_KEY phải được set trong .env")

        if not cls.GEMINI_API_KEYS:
            _log.warning("GEMINI_API_KEY chưa được thiết lập. Các tính năng AI sẽ không hoạt động.")
