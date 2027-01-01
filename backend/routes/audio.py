
import logging
import time

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import jwt_required

import db
import services.audio_service as audio_service
from config import Config
from extensions import limiter

logger = logging.getLogger(__name__)
audio_bp = Blueprint("audio", __name__)

# ── Cache danh sách voice đang bật (TTL 60s) ─────────────────────────────────
_voice_cache: dict = {"ids": set(), "ts": 0.0}
_VOICE_CACHE_TTL = 60  # giây

def _get_active_voice_ids() -> set:
    """Trả về set các voice ID đang bật. Cache 60s để tránh hit DB mỗi request."""
    now = time.monotonic()
    if now - _voice_cache["ts"] > _VOICE_CACHE_TTL:
        try:
            docs = db.voices_col().find({"status": "on"}, {"_id": 0, "id": 1})
            _voice_cache["ids"] = {d["id"] for d in docs}
            _voice_cache["ts"]  = now
        except Exception:
            pass  # giữ cache cũ nếu DB lỗi
    return _voice_cache["ids"]

def invalidate_voice_cache() -> None:
    """Buộc cache refetch ở lần request tiếp theo (gọi từ admin khi toggle voice)."""
    _voice_cache["ts"] = 0.0


def _resolve_voice(requested: str) -> str:
    """Trả về voice hợp lệ. Nếu voice bị tắt/không tồn tại → fallback giọng đầu tiên đang bật."""
    active = _get_active_voice_ids()
    if requested in active:
        return requested
    # Fallback: ưu tiên en-US-AriaNeural, sau đó lấy bất kỳ voice on nào
    if "en-US-AriaNeural" in active:
        return "en-US-AriaNeural"
    return next(iter(active), "en-US-AriaNeural")


@audio_bp.route("/api/audio", methods=["GET"])
@limiter.limit("120 per minute; 2000 per hour")
def get_audio():
    """
    Tạo file audio TTS từ text và trả về mp3.
    Query params: text (bắt buộc), voice (tuỳ chọn, mặc định en-US-AriaNeural)
    Voice bị tắt bởi admin sẽ tự động fallback về giọng mặc định.
    """
    text = request.args.get("text")
    raw_voice = request.args.get("voice", "en-US-AriaNeural")

    if not text:
        return jsonify({"msg": "Missing text"}), 400
    if len(text) > 1000:
        return jsonify({"msg": "Đoạn văn quá dài (tối đa 1000 ký tự)"}), 400

    voice = _resolve_voice(raw_voice)

    try:
        filepath = audio_service.generate_audio(Config.AUDIO_CACHE_DIR, text, voice)
        return send_file(filepath, mimetype="audio/mpeg")
    except RuntimeError as e:
        logger.error(f"Audio generation failed: {e}")
        return jsonify({"msg": "Error generating audio"}), 500


@audio_bp.route("/api/voices", methods=["GET"])
@jwt_required()
def get_active_voices():
    """Lấy danh sách giọng đọc đang được bật (status='on')."""
    voices = list(db.voices_col().find({"status": "on"}, {"_id": 0}))
    # Invalidate cache khi có request mới (đảm bảo fresh data cho user)
    _voice_cache["ts"] = 0.0
    return jsonify(voices=voices), 200
