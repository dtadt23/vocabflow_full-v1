"""
services/audio_service.py — VocabFlow Backend
Xử lý Text-to-Speech bằng Edge-TTS với cơ chế cache file mp3.
"""
import asyncio
import hashlib
import logging
import os
import re
import sys

import edge_tts

# Fix Windows asyncio: ProactorEventLoop (default trên Windows) gây lỗi với edge_tts
# SelectorEventLoop hoạt động ổn định hơn cho network I/O
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logger = logging.getLogger(__name__)


def get_audio_filepath(cache_dir: str, text: str, voice: str) -> str:
    """
    Tính đường dẫn file cache dựa trên text và voice.
    Tên file: {voice}_{safe_text}_{hash}.mp3 — hash theo TOÀN BỘ văn bản, để hai câu
    dài giống nhau ở đoạn đầu không dùng chung một file.
    """
    safe_text = re.sub(r"[^a-zA-Z0-9]", "_", text.strip()[:40])
    digest = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:12]
    filename = f"{voice}_{safe_text}_{digest}.mp3"
    return os.path.join(cache_dir, filename)


def generate_audio(cache_dir: str, text: str, voice: str) -> str:
    """
    Tạo file audio TTS và trả về đường dẫn file.
    Nếu file đã có trong cache thì dùng lại, không generate lại.

    Args:
        cache_dir: Thư mục lưu cache audio
        text: Văn bản cần đọc
        voice: Tên giọng đọc Edge-TTS (vd: 'en-US-AriaNeural')

    Returns:
        Đường dẫn tuyệt đối tới file mp3

    Raises:
        RuntimeError: Nếu Edge-TTS generate thất bại
    """
    filepath = get_audio_filepath(cache_dir, text, voice)

    if not os.path.exists(filepath):
        async def _generate_and_save():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(filepath)

        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(_generate_and_save())
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"TTS Error (voice={voice}, text='{text[:30]}'): {type(e).__name__}: {e}")
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except OSError:
                    pass
            raise RuntimeError(f"Edge-TTS thất bại: {type(e).__name__}: {e}")

    # Kiểm tra file hợp lệ (không được rỗng)
    if os.path.getsize(filepath) == 0:
        os.remove(filepath)
        raise RuntimeError("Edge-TTS tạo file rỗng.")

    return filepath
