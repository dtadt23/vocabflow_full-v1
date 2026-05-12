"""
extensions.py — VocabFlow Backend
Khởi tạo Flask extensions ở đây để tránh circular import.
Import limiter vào bất kỳ route nào cần rate limiting.
"""
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Lưu trong memory (mặc định) — đủ dùng cho single-server.
# Production multi-instance: đổi storage_uri="redis://localhost:6379"
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],          # Không áp default toàn cục — chỉ áp per-route
    storage_uri="memory://",
)
