"""
routes/ai.py — VocabFlow Backend
Toàn bộ endpoint AI: chat session, phân tích text/ảnh, kiểm tra phát âm.
Logic AI thực tế được delegate sang services/ai_service.py.
"""
import base64
import logging
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db
import services.ai_service as ai_service
from config import Config
from extensions import limiter

logger = logging.getLogger(__name__)
ai_bp = Blueprint("ai", __name__)


# ── Chat Sessions ──────────────────────────────────────────────────────────────

@ai_bp.route("/api/ai/sessions", methods=["GET"])
@jwt_required()
def get_chat_sessions():
    """Lấy danh sách các phiên chat của user (không kèm nội dung tin nhắn)."""
    current_user_id = get_jwt_identity()
    sessions = list(
        db.chat_sessions_col()
        .find({"user_id": ObjectId(current_user_id)}, {"messages": 0})
        .sort("updated_at", -1)
    )
    results = []
    for s in sessions:
        results.append({
            "id": str(s["_id"]),
            "title": s.get("title", "Cuộc trò chuyện mới"),
            "message_count": s.get("message_count", 0),
            "created_at": s.get("created_at", datetime.utcnow()).isoformat(),
            "updated_at": s.get("updated_at", datetime.utcnow()).isoformat(),
        })
    return jsonify({"sessions": results}), 200


@ai_bp.route("/api/ai/sessions", methods=["POST"])
@jwt_required()
def create_chat_session():
    """Tạo phiên chat mới."""
    current_user_id = get_jwt_identity()
    data = request.get_json() or {}
    title = data.get("title", "Cuộc trò chuyện mới")
    now = datetime.utcnow()

    new_session = {
        "user_id": ObjectId(current_user_id),
        "title": title,
        "messages": [],
        "message_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    result = db.chat_sessions_col().insert_one(new_session)
    return jsonify({
        "id": str(result.inserted_id),
        "title": title,
        "message_count": 0,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }), 201


@ai_bp.route("/api/ai/sessions/<string:session_id>", methods=["GET"])
@jwt_required()
def get_session_messages(session_id):
    """Lấy toàn bộ tin nhắn trong một phiên chat."""
    current_user_id = get_jwt_identity()
    if not ObjectId.is_valid(session_id):
        return jsonify({"msg": "Session ID không hợp lệ"}), 400

    session = db.chat_sessions_col().find_one({
        "_id": ObjectId(session_id),
        "user_id": ObjectId(current_user_id),
    })
    if not session:
        return jsonify({"msg": "Không tìm thấy phiên chat"}), 404

    messages = session.get("messages", [])
    for msg in messages:
        if isinstance(msg.get("timestamp"), datetime):
            msg["timestamp"] = msg["timestamp"].isoformat()

    return jsonify({
        "id": str(session["_id"]),
        "title": session.get("title", "Cuộc trò chuyện mới"),
        "messages": messages,
    }), 200


@ai_bp.route("/api/ai/sessions/<string:session_id>", methods=["DELETE"])
@jwt_required()
def delete_chat_session(session_id):
    """Xóa một phiên chat."""
    current_user_id = get_jwt_identity()
    if not ObjectId.is_valid(session_id):
        return jsonify({"msg": "Session ID không hợp lệ"}), 400

    result = db.chat_sessions_col().delete_one({
        "_id": ObjectId(session_id),
        "user_id": ObjectId(current_user_id),
    })
    if result.deleted_count == 0:
        return jsonify({"msg": "Không tìm thấy phiên chat"}), 404
    return jsonify({"msg": "Đã xóa phiên chat."}), 200


@ai_bp.route("/api/ai/chat", methods=["POST"])
@jwt_required()
@limiter.limit("120 per hour; 500 per day")
def ai_chat():
    """Gửi tin nhắn và nhận phản hồi từ AI. Lưu vào session."""
    data = request.get_json()
    user_message = data.get("user_message")
    session_id = data.get("session_id")
    history = data.get("history", [])
    current_user_id = get_jwt_identity()

    if not user_message:
        return jsonify({"msg": "Tin nhắn người dùng là bắt buộc"}), 400

    try:
        response_text = ai_service.generate_chat_response(history, user_message)
        now = datetime.utcnow()
        new_messages = [
            {"role": "user", "content": user_message, "timestamp": now},
            {"role": "assistant", "content": response_text, "timestamp": now},
        ]
        actual_session_id = None

        if session_id and ObjectId.is_valid(session_id):
            # Thêm tin nhắn vào session hiện có
            result = db.chat_sessions_col().update_one(
                {"_id": ObjectId(session_id), "user_id": ObjectId(current_user_id)},
                {
                    "$push": {"messages": {"$each": new_messages}},
                    "$inc": {"message_count": 2},
                    "$set": {"updated_at": now},
                },
            )
            if result.matched_count == 0:
                return jsonify({"msg": "Không tìm thấy phiên chat"}), 404
            actual_session_id = session_id
        else:
            # Tạo session mới với tiêu đề từ tin nhắn đầu tiên
            title = user_message[:40] + ("..." if len(user_message) > 40 else "")
            new_session = {
                "user_id": ObjectId(current_user_id),
                "title": title,
                "messages": new_messages,
                "message_count": 2,
                "created_at": now,
                "updated_at": now,
            }
            insert_result = db.chat_sessions_col().insert_one(new_session)
            actual_session_id = str(insert_result.inserted_id)

        return jsonify({"response": response_text, "session_id": actual_session_id}), 200

    except Exception as e:
        logger.error(f"Chat Error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


# ── Legacy Chat History (backward compatibility) ───────────────────────────────

@ai_bp.route("/api/ai/history", methods=["GET"])
@jwt_required()
def get_chat_history():
    """[Legacy] Lấy lịch sử chat cũ (không dùng session)."""
    current_user_id = get_jwt_identity()
    record = db.chat_history_col().find_one({"user_id": ObjectId(current_user_id)})
    if not record:
        return jsonify({"history": []}), 200

    messages = record.get("messages", [])
    for msg in messages:
        if isinstance(msg.get("timestamp"), datetime):
            msg["timestamp"] = msg["timestamp"].isoformat()
    return jsonify({"history": messages}), 200


@ai_bp.route("/api/ai/history", methods=["DELETE"])
@jwt_required()
def clear_chat_history():
    """[Legacy] Xóa toàn bộ lịch sử chat cũ."""
    current_user_id = get_jwt_identity()
    db.chat_history_col().delete_one({"user_id": ObjectId(current_user_id)})
    return jsonify({"msg": "Đã xóa lịch sử trò chuyện."}), 200


# ── Text / Image Analysis ──────────────────────────────────────────────────────

@ai_bp.route("/api/ai/analyze_text", methods=["POST"])
@jwt_required()
@limiter.limit("30 per hour; 100 per day")
def ai_analyze_text():
    """Trích xuất từ vựng từ text, PDF, DOCX, hoặc ảnh bằng AI."""
    raw_data = ""
    is_image = False
    mime_type = ""

    if "file" in request.files:
        file = request.files["file"]
        if file.filename != "":
            filename = file.filename.lower()
            if filename.endswith((".png", ".jpg", ".jpeg", ".webp")):
                is_image = True
                mime_type = file.mimetype or "image/jpeg"
                raw_data = base64.b64encode(file.read()).decode("utf-8")
            else:
                extracted_text = ai_service.extract_text_from_file(file)
                if extracted_text is None:
                    return jsonify({"msg": "Không hỗ trợ định dạng file này."}), 400
                raw_data = extracted_text

    if not raw_data and "text" in request.form:
        raw_data = request.form["text"]
    elif not raw_data and request.is_json:
        raw_data = request.get_json().get("text")

    if not raw_data:
        return jsonify({"msg": "Vui lòng cung cấp dữ liệu."}), 400

    # Giới hạn độ dài text để tránh token quá lớn
    if not is_image and len(raw_data) > Config.MAX_ANALYZE_CHARS:
        raw_data = raw_data[:Config.MAX_ANALYZE_CHARS]

    try:
        word_list = ai_service.generate_word_list(raw_data, is_image=is_image, mime_type=mime_type)
        return jsonify(word_list=word_list), 200
    except ValueError as e:
        logger.error(f"Analyze Config Error: {e}")
        return jsonify({"msg": str(e)}), 400
    except RuntimeError as e:
        err_str = str(e)
        logger.error(f"Analyze Gemini Error: {err_str}")
        if "__TIMEOUT__" in err_str:
            return jsonify({"msg": "Gemini AI phản hồi quá chậm. Thử lại hoặc dùng file/văn bản nhỏ hơn."}), 504
        if "__RATE_LIMITED__" in err_str:
            return jsonify({"msg": "API Key đang bị rate-limit. Thử lại sau vài phút."}), 429
        return jsonify({"msg": f"Lỗi AI: {err_str}"}), 502
    except Exception as e:
        import requests as _req
        if isinstance(e, (_req.exceptions.Timeout, _req.exceptions.ReadTimeout,
                          _req.exceptions.ConnectTimeout)):
            logger.error(f"Analyze Timeout: {e}")
            return jsonify({"msg": "Gemini AI phản hồi quá chậm. Thử lại hoặc dùng văn bản ngắn hơn."}), 504
        if isinstance(e, _req.exceptions.ConnectionError):
            logger.error(f"Analyze Connection Error: {e}")
            return jsonify({"msg": "Không kết nối được tới Gemini API. Kiểm tra kết nối mạng."}), 503
        logger.error(f"Analyze Error: {e}")
        return jsonify({"msg": "Lỗi hệ thống, vui lòng thử lại."}), 500


# ── Pronunciation Check ────────────────────────────────────────────────────────

@ai_bp.route("/api/pronunciation/check", methods=["POST"])
@jwt_required()
@limiter.limit("60 per hour; 300 per day")
def check_pronunciation():
    """Kiểm tra phát âm từ audio recording bằng Gemini AI."""
    try:
        data = request.get_json()
        word = data.get("word", "").strip()
        ipa = data.get("ipa", "").strip()
        audio_b64 = data.get("audio", "")

        if not word or not audio_b64:
            return jsonify({"msg": "Thiếu dữ liệu"}), 400

        # Loại bỏ header data URI nếu có
        if "," in audio_b64:
            audio_b64 = audio_b64.split(",", 1)[1]
        audio_bytes = base64.b64decode(audio_b64)

        result = ai_service.check_pronunciation(word, audio_bytes, ipa)
        return jsonify(result), 200

    except Exception as e:
        logger.error(f"Pronunciation check error: {str(e)}")
        # Trả về 200 với kết quả lỗi để frontend hiển thị được (không throw)
        return jsonify({
            "score": 0,
            "overall": "Lỗi kết nối",
            "correct": "",
            "errors": str(e),
            "tip": "Kiểm tra kết nối server và thử lại.",
            "phonetic_feedback": "",
        }), 200
