"""
routes/stats.py — VocabFlow Backend
Thống kê học tập cá nhân và bảng xếp hạng XP.
"""
import logging
from datetime import datetime, timedelta

from bson.objectid import ObjectId
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

logger = logging.getLogger(__name__)
stats_bp = Blueprint("stats", __name__)

VN = timedelta(hours=7)  # người học ở Việt Nam, còn máy chủ lưu giờ UTC


def _chuoi_con_lai(user):
    """Bỏ học quá một ngày thì chuỗi coi như đã đứt."""
    last = user.get("last_study_date")
    if not isinstance(last, datetime) or ((datetime.utcnow() + VN).date() - last.date()).days > 1:
        return 0
    return user.get("streak", 0)


@stats_bp.route("/api/statistics", methods=["GET"])
@jwt_required()
def get_user_statistics():
    """Thống kê chi tiết tiến độ học: từ đã học, mastery rate, streak, hoạt động gần đây."""
    current_user_id = get_jwt_identity()
    user_id_obj = ObjectId(current_user_id)

    user = db.users_col().find_one({"_id": user_id_obj})
    if not user:
        return jsonify({"msg": "User not found"}), 404

    # 0 giờ hôm nay ở Việt Nam, đổi ra giờ UTC
    today_start = (datetime.utcnow() + VN).replace(hour=0, minute=0, second=0, microsecond=0) - VN
    seven_days_ago = today_start - timedelta(days=6)

    # Đếm số từ đã học hôm nay
    words_learned_today = db.progress_col().count_documents({
        "user_id": user_id_obj,
        "status": "learned",
        "updated_at": {"$gte": today_start},
    })

    learned_count = db.progress_col().count_documents({"user_id": user_id_obj, "status": "learned"})
    review_count = db.progress_col().count_documents({"user_id": user_id_obj, "status": "review"})

    # Tổng số từ unique trong tất cả deck của user
    all_word_ids = set()
    for deck in db.decks_col().find({"user_id": user_id_obj}, {"words.id": 1}):
        for w in deck.get("words", []):
            if "id" in w:
                all_word_ids.add(w["id"])
    total_unique_words = len(all_word_ids)

    pending_count = max(0, total_unique_words - learned_count - review_count)
    mastery_rate = round((learned_count / total_unique_words * 100), 1) if total_unique_words > 0 else 0

    # Học theo ngày trong 7 ngày gần nhất
    pipeline_daily = [
        {"$match": {"user_id": user_id_obj, "status": "learned", "updated_at": {"$gte": seven_days_ago}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$updated_at", "timezone": "+07:00"}}, "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]
    daily_raw = list(db.progress_col().aggregate(pipeline_daily))
    daily_map = {item["_id"]: item["count"] for item in daily_raw}

    words_learned_daily = []
    for i in range(7):
        ds = (seven_days_ago + VN + timedelta(days=i)).strftime("%Y-%m-%d")
        words_learned_daily.append({"date": ds, "count": daily_map.get(ds, 0)})

    # 5 hoạt động gần nhất
    recent_raw = list(db.progress_col().find({"user_id": user_id_obj}).sort("updated_at", -1).limit(5))
    detailed_activities = []
    for act in recent_raw:
        try:
            deck = db.decks_col().find_one({"_id": ObjectId(act["deck_id"])})
            if deck:
                word_obj = next((w for w in deck["words"] if w["id"] == act["word_id"]), None)
                if word_obj:
                    detailed_activities.append({
                        "word": word_obj["word"],
                        "meaning": word_obj["meaning"],
                        "deck_name": deck["name"],
                        "status": act["status"],
                        "updated_at": (act["updated_at"] + VN).strftime("%Y-%m-%d"),
                    })
        except Exception:
            continue

    return jsonify({
        "learned_words_count": learned_count,
        "review_words_count": review_count,
        "pending_words_count": pending_count,
        "mastery_rate": mastery_rate,
        "streak_days": _chuoi_con_lai(user),
        "total_xp": user.get("xp", 0),
        "daily_goal": user.get("daily_goal", 5),
        "words_learned_today": words_learned_today,
        "words_learned_daily": words_learned_daily,
        "average_weekly_words": round(sum(d["count"] for d in words_learned_daily) / 7, 1),
        "recent_activities": detailed_activities,
    }), 200


@stats_bp.route("/api/leaderboard", methods=["GET"])
@jwt_required()
def get_leaderboard():
    """Bảng xếp hạng top 10 người dùng theo XP."""
    current_user_id = get_jwt_identity()
    try:
        current_user = db.users_col().find_one({"_id": ObjectId(current_user_id)})
        user_xp = current_user.get("xp", 0) if current_user else 0

        # Xếp hạng của user hiện tại
        my_rank = db.users_col().count_documents({"role": "student", "xp": {"$gt": user_xp}}) + 1

        top_users = list(
            db.users_col()
            .find({"role": "student"}, {"_id": 0, "username": 1, "xp": 1, "streak": 1, "last_study_date": 1})
            .sort("xp", -1)
            .limit(10)
        )
        top_users = [{"username": u.get("username", "").split("@")[0], "xp": u.get("xp", 0),
                      "streak": _chuoi_con_lai(u)} for u in top_users]
        return jsonify({"leaderboard": top_users, "my_rank": my_rank, "my_xp": user_xp}), 200

    except Exception as e:
        logger.error(f"Leaderboard Error: {e}")
        return jsonify({"msg": "Lỗi khi tính toán xếp hạng"}), 500
