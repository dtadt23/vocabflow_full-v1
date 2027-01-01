"""
routes/progress.py — VocabFlow Backend
Theo dõi tiến độ học tập: cập nhật trạng thái từ, ghi nhận XP, streak.
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db
from utils import get_config_value

progress_bp = Blueprint("progress", __name__)


@progress_bp.route("/api/progress", methods=["GET"])
@jwt_required()
def get_all_user_progress():
    """Lấy toàn bộ tiến độ học của user (theo deck)."""
    current_user_id = get_jwt_identity()
    user_progress_records = db.progress_col().find({"user_id": ObjectId(current_user_id)})

    formatted_progress = {}
    for record in user_progress_records:
        deck_id = record.get("deck_id")
        word_id = record.get("word_id")
        status  = record.get("status")
        if not deck_id or not word_id:
            continue
        if deck_id not in formatted_progress:
            formatted_progress[deck_id] = {"learnedWords": [], "reviewNeeded": []}
        if status == "learned":
            formatted_progress[deck_id]["learnedWords"].append(word_id)
        elif status == "review":
            formatted_progress[deck_id]["reviewNeeded"].append(word_id)
    return jsonify(progress=formatted_progress), 200


@progress_bp.route("/api/progress/<string:deck_id>", methods=["PUT"])
@jwt_required()
def update_deck_progress(deck_id):
    """Cập nhật trạng thái của một từ trong deck (learned/review)."""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    word_id = data.get("word_id")
    status = data.get("status")

    if not word_id or not status:
        return jsonify({"msg": "Word ID và Status là bắt buộc"}), 400

    update_data = {
        "deck_id": deck_id,
        "user_id": ObjectId(current_user_id),
        "word_id": word_id,
        "status": status,
        "updated_at": datetime.utcnow(),
    }
    db.progress_col().update_one(
        {"deck_id": deck_id, "user_id": ObjectId(current_user_id), "word_id": word_id},
        {"$set": update_data},
        upsert=True,
    )
    return jsonify({"msg": "Tiến độ đã được cập nhật"}), 200


@progress_bp.route("/api/progress/<string:deck_id>/reset", methods=["DELETE"])
@jwt_required()
def reset_deck_progress(deck_id):
    """Xóa toàn bộ tiến độ của một bộ từ (nút Đặt Lại)."""
    current_user_id = get_jwt_identity()
    db.progress_col().delete_many({"deck_id": deck_id, "user_id": ObjectId(current_user_id)})
    return jsonify({"msg": "Đã đặt lại tiến độ"}), 200


@progress_bp.route("/api/user/study_action", methods=["POST"])
@jwt_required()
def record_study_action():
    """Ghi nhận hành động học — cập nhật XP và streak.

    Frontend gửi kèm local_date (YYYY-MM-DD) để tránh timezone mismatch.
    Nếu không có thì fallback về UTC date.
    """
    current_user_id = get_jwt_identity()
    user = db.users_col().find_one({"_id": ObjectId(current_user_id)})
    if not user:
        return jsonify({"msg": "User not found"}), 404

    data = request.get_json() or {}

    # Dùng local_date từ client (string YYYY-MM-DD) để tránh UTC offset bug
    local_date_str = data.get("local_date", "")
    try:
        if local_date_str:
            today_date = datetime.strptime(local_date_str, "%Y-%m-%d").date()
        else:
            today_date = datetime.utcnow().date()
    except ValueError:
        today_date = datetime.utcnow().date()

    last_study_raw = user.get("last_study_date")
    current_streak = user.get("streak", 0)
    total_xp = user.get("xp", 0)
    new_streak = current_streak

    # Parse last_study_date thành date object
    last_date = None
    if last_study_raw:
        if isinstance(last_study_raw, datetime):
            last_date = last_study_raw.date()
        elif isinstance(last_study_raw, str):
            try:
                last_date = datetime.strptime(last_study_raw[:10], "%Y-%m-%d").date()
            except ValueError:
                pass

    if last_date:
        diff = (today_date - last_date).days
        if diff == 0:
            pass              # Cùng ngày — không thay đổi streak
        elif diff == 1:
            new_streak += 1   # Ngày kế tiếp — streak +1
        else:
            new_streak = 1    # Bỏ lỡ — reset streak
    else:
        new_streak = 1

    first_time_today = (last_date != today_date)
    xp_bonus = int(get_config_value("xp_per_word", 10)) if first_time_today else 0
    new_xp = total_xp + xp_bonus

    db.users_col().update_one(
        {"_id": ObjectId(current_user_id)},
        {"$set": {
            "last_study_date": datetime.combine(today_date, datetime.min.time()),
            "streak": new_streak,
            "xp": new_xp,
        }},
    )
    return jsonify({
        "msg": "Recorded",
        "streak": new_streak,
        "xp": new_xp,
        "first_time_today": first_time_today,
    }), 200
