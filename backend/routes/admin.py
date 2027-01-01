"""
routes/admin.py — VocabFlow Backend
Tất cả endpoint dành cho Admin: quản lý user, deck, config, voices, library,
groups, broadcast notifications, maintenance mode.
"""
import logging
import os
from datetime import datetime, timedelta

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request, send_from_directory
from werkzeug.security import generate_password_hash

import db
import services.ai_service as ai_service
from config import Config
from flask_jwt_extended import get_jwt_identity
from utils import admin_required, get_config_value
from routes.audio import invalidate_voice_cache

logger = logging.getLogger(__name__)
admin_bp = Blueprint("admin", __name__)


# ── Static Pages ───────────────────────────────────────────────────────────────

@admin_bp.route("/admin")
def admin_page():
    """Phục vụ trang quản trị admin."""
    return send_from_directory(".", "admin.html")

@admin_bp.route("/admin.js")
def admin_js():
    """Phục vụ file JavaScript của admin panel."""
    return send_from_directory(".", "admin.js", mimetype="application/javascript")

@admin_bp.route("/admin.css")
def admin_css():
    """Phục vụ file CSS của admin panel."""
    return send_from_directory(".", "admin.css", mimetype="text/css")


# ── User Management ────────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/users", methods=["GET"])
@admin_required()
def admin_get_all_users():
    """Lấy danh sách tất cả người dùng (không kèm password)."""
    try:
        users_cursor = db.users_col().find({}, {"password": 0})
        users = []
        for user in users_cursor:
            users.append({
                "_id": str(user["_id"]),
                "username": user.get("username", ""),
                "role": user.get("role", "student"),
                "status": user.get("status", "active"),
                "created_at": (
                    user.get("created_at", datetime.utcnow()).strftime("%Y-%m-%d")
                    if user.get("created_at") else "N/A"
                ),
            })
        return jsonify(users=users), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/users/<string:user_id>", methods=["PUT", "DELETE"])
@admin_required()
def admin_manage_single_user(user_id):
    """Cập nhật hoặc xóa một user."""
    if not ObjectId.is_valid(user_id):
        return jsonify({"msg": "ID người dùng không hợp lệ"}), 400

    user_object_id = ObjectId(user_id)

    # Không cho quản trị viên tự khóa ngoài chính mình
    if user_id == get_jwt_identity():
        data = request.get_json(silent=True) or {}
        if (request.method == "DELETE" or data.get("status", "active") != "active"
                or data.get("role", "admin") != "admin"):
            return jsonify({"msg": "Không thể tự xóa, tự khóa hoặc tự hạ quyền tài khoản đang dùng"}), 400

    if request.method == "PUT":
        data = request.get_json()
        update_fields = {}
        if "username" in data:
            update_fields["username"] = data["username"]
        if "password" in data and data["password"]:
            if len(data["password"].strip()) < 6:
                return jsonify({"msg": "Mật khẩu phải có ít nhất 6 ký tự"}), 400
            update_fields["password"] = generate_password_hash(data["password"].strip())
        if "status" in data:
            update_fields["status"] = data["status"]
        if "role" in data:
            update_fields["role"] = data["role"]

        if not update_fields:
            return jsonify({"msg": "Không có trường nào được cung cấp để cập nhật"}), 400

        result = db.users_col().update_one({"_id": user_object_id}, {"$set": update_fields})
        if result.matched_count == 0:
            return jsonify({"msg": "Không tìm thấy người dùng"}), 404
        return jsonify({"msg": "Cập nhật tài khoản thành công"}), 200

    elif request.method == "DELETE":
        db.users_col().delete_one({"_id": user_object_id})
        db.decks_col().delete_many({"user_id": user_object_id})
        db.progress_col().delete_many({"user_id": user_object_id})
        db.chat_history_col().delete_many({"user_id": user_object_id})
        db.chat_sessions_col().delete_many({"user_id": user_object_id})
        # Xóa khỏi nhóm học — tránh orphaned members
        db.group_members_col().delete_many({"user_id": user_object_id})
        db.group_progress_col().delete_many({"user_id": user_object_id})
        db.get_db().user_notifications.delete_many({"user_id": user_object_id})
        return jsonify({"msg": "Đã xóa người dùng và dữ liệu liên quan"}), 200


@admin_bp.route("/api/admin/users", methods=["POST"])
@admin_required()
def admin_create_user():
    """Tạo user mới (từ trang admin)."""
    data = request.get_json()
    username = (data.get("username") or data.get("email") or "").strip()
    password = (data.get("password") or "").strip()   # đăng nhập cũng cắt khoảng trắng
    role = data.get("role", "student")
    status = data.get("status", "active")

    if not username or not password:
        return jsonify({"msg": "Email/Username và mật khẩu là bắt buộc"}), 400
    if len(password) < 6:
        return jsonify({"msg": "Mật khẩu phải có ít nhất 6 ký tự"}), 400
    if any(c in username for c in "<>\"'`\\"):
        return jsonify({"msg": "Tên đăng nhập không được chứa ký tự < > \" ' ` \\"}), 400
    if db.users_col().find_one({"username": username}):
        return jsonify({"msg": f"Người dùng {username} đã tồn tại"}), 409

    result = db.users_col().insert_one({
        "username": username,
        "password": generate_password_hash(password),
        "role": role,
        "status": status,
        "login_type": "email",
        "created_at": datetime.utcnow(),
    })
    return jsonify({"msg": "Tạo người dùng thành công", "userId": str(result.inserted_id)}), 201


# ── Dashboard Stats ────────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/stats", methods=["GET"])
@admin_required()
def get_admin_dashboard_stats():
    """Thống kê tổng quan cho dashboard admin."""
    try:
        total_users = db.users_col().count_documents({})
        total_decks = db.decks_col().count_documents({})
        total_progress = db.progress_col().count_documents({})
        total_learned = db.progress_col().count_documents({"status": "learned"})
        public_decks = db.decks_col().count_documents({"is_public": True})
        private_decks = total_decks - public_decks

        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        seven_days_ago = today - timedelta(days=6)

        pipeline_user_growth = [
            {"$match": {"created_at": {"$gte": seven_days_ago}}},
            {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}}, "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        user_growth_raw = list(db.users_col().aggregate(pipeline_user_growth))

        pipeline_activity = [
            {"$match": {"status": "learned", "updated_at": {"$gte": seven_days_ago}}},
            {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$updated_at"}}, "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        activity_raw = list(db.progress_col().aggregate(pipeline_activity))

        def fill_time_series(raw_data):
            data_map = {item["_id"]: item["count"] for item in raw_data}
            series = []
            curr = seven_days_ago
            for i in range(7):
                date_str = curr.strftime("%Y-%m-%d")
                series.append({"date": date_str, "count": data_map.get(date_str, 0)})
                curr += timedelta(days=1)
            return series

        total_groups = db.groups_col().count_documents({})
        total_notifs = db.get_db().broadcast_history.count_documents({})

        return jsonify({
            "total_users": total_users,
            "total_decks": total_decks,
            "total_learning_records": total_progress,
            "total_learned": total_learned,
            "total_groups": total_groups,
            "total_notifs": total_notifs,
            "deck_breakdown": {"public": public_decks, "private": private_decks},
            "user_growth": fill_time_series(user_growth_raw),
            "system_activity": fill_time_series(activity_raw),
            "online_users": 0,
        }), 200
    except Exception as e:
        logger.error(f"Admin Stats Error: {e}")
        return jsonify({"msg": str(e)}), 500


# ── Deck Management (Admin) ────────────────────────────────────────────────────

@admin_bp.route("/api/admin/decks", methods=["GET"])
@admin_required()
def admin_get_all_decks():
    """Lấy danh sách tất cả deck."""
    try:
        decks = db.decks_col().find().sort("is_public", -1)
        results = []
        for deck in decks:
            author = db.users_col().find_one({"_id": deck["user_id"]})
            author_name = author.get("username", "Unknown") if author else "System"
            results.append({
                "id": str(deck["_id"]),
                "name": deck["name"],
                "word_count": len(deck.get("words", [])),
                "author": author_name,
                "is_public": deck.get("is_public", False),
                "downloads": deck.get("downloads", 0),
                "created_at": deck["created_at"].strftime("%Y-%m-%d"),
            })
        return jsonify(decks=results), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/decks", methods=["POST"])
@admin_required()
def admin_create_deck():
    """Tạo bộ từ mới từ trang quản trị (chủ sở hữu là admin)."""
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    words = data.get("words") or []
    if not name or not words:
        return jsonify({"msg": "Cần tên bộ từ và ít nhất 1 từ"}), 400
    is_public = bool(data.get("is_public"))
    now = datetime.utcnow()
    result = db.decks_col().insert_one({
        "user_id": ObjectId(get_jwt_identity()),
        "name": name,
        "words": words,
        "is_public": is_public,
        "share_status": "approved" if is_public else "private",
        "update_history": [],
        "downloads": 0,
        "created_at": now,
        "updated_at": now,
    })
    return jsonify({"msg": "Đã thêm bộ từ", "id": str(result.inserted_id)}), 201


@admin_bp.route("/api/admin/decks/<string:deck_id>", methods=["GET"])
@admin_required()
def admin_get_deck(deck_id):
    """Lấy chi tiết một deck (kèm toàn bộ từ vựng)."""
    try:
        deck = db.decks_col().find_one({"_id": ObjectId(deck_id)})
        if not deck:
            return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
        author = db.users_col().find_one({"_id": deck["user_id"]}, {"username": 1})
        return jsonify({
            "id": str(deck["_id"]),
            "name": deck["name"],
            "is_public": deck.get("is_public", False),
            "share_status": deck.get("share_status", ""),
            "downloads": deck.get("downloads", 0),
            "created_at": deck.get("created_at", datetime.utcnow()).isoformat(),
            "words": deck.get("words", []),
            "author": {"username": author.get("username", "Unknown") if author else "Unknown"},
        }), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/decks/<string:deck_id>", methods=["PUT"])
@admin_required()
def admin_update_deck(deck_id):
    """Cập nhật nội dung một deck (admin)."""
    try:
        data = request.get_json()
        update = {}
        if "name" in data:
            update["name"] = data["name"]
        if "words" in data:
            update["words"] = data["words"]
        if "is_public" in data:
            update["is_public"] = bool(data["is_public"])
        if not update:
            return jsonify({"msg": "Không có dữ liệu để cập nhật"}), 400
        result = db.decks_col().update_one({"_id": ObjectId(deck_id)}, {"$set": update})
        if result.matched_count == 0:
            return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
        return jsonify({"msg": "Đã cập nhật bộ từ thành công"}), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/decks/<string:deck_id>", methods=["DELETE"])
@admin_required()
def admin_delete_deck(deck_id):
    """Xóa một deck (admin)."""
    deck_oid = ObjectId(deck_id)
    db.decks_col().delete_one({"_id": deck_oid})
    db.progress_col().delete_many({"deck_id": deck_id})
    # Xóa tham chiếu khỏi groups (deck_ids là danh sách string hoặc ObjectId)
    db.groups_col().update_many(
        {"deck_ids": {"$in": [deck_id, deck_oid]}},
        {"$pull": {"deck_ids": {"$in": [deck_id, deck_oid]}}}
    )
    return jsonify({"msg": "Đã xóa bộ từ thành công"}), 200


# ── Library Moderation ─────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/pending_decks", methods=["GET"])
@admin_required()
def get_pending_decks():
    """Lấy danh sách deck đang chờ phê duyệt."""
    pending_decks = list(db.decks_col().find({"share_status": "pending"}))
    results = []
    for deck in pending_decks:
        author = db.users_col().find_one({"_id": deck["user_id"]})
        results.append({
            "id": str(deck["_id"]),
            "name": deck.get("name", "Untitled Deck"),
            "author": author.get("username", "Unknown") if author else "Unknown",
            "words": deck.get("words", []),
            "request_type": deck.get("request_type", "publish"),
            "submitted_at": deck.get("submitted_at", datetime.utcnow()).strftime("%Y-%m-%d %H:%M"),
            "last_public_version": next(
                (h for h in deck.get("update_history", []) if h.get("action") == "approve"), None
            ),
        })
    return jsonify(pending_decks=results), 200


@admin_bp.route("/api/admin/approve_deck/<string:deck_id>", methods=["POST"])
@admin_required()
def approve_deck(deck_id):
    """Phê duyệt hoặc từ chối yêu cầu publish/delete deck."""
    data = request.get_json()
    action = data.get("action")
    deck = db.decks_col().find_one({"_id": ObjectId(deck_id)})
    if not deck:
        return jsonify({"msg": "Không tìm thấy bộ từ"}), 404

    current_history = deck.get("update_history", [])
    last_entry_index = len(current_history) - 1 if current_history else -1

    if action == "approve":
        if deck.get("request_type") == "publish":
            db.decks_col().update_one(
                {"_id": ObjectId(deck_id)},
                {"$set": {"is_public": True, "share_status": "approved", "approved_at": datetime.utcnow()}},
            )
            if last_entry_index != -1:
                db.decks_col().update_one(
                    {"_id": ObjectId(deck_id)},
                    {"$set": {f"update_history.{last_entry_index}.action": "approved_publish"}},
                )
            return jsonify({"msg": "Đã phê duyệt và đưa bộ từ lên thư viện!"}), 200

        elif deck.get("request_type") == "delete":
            db.decks_col().delete_one({"_id": ObjectId(deck_id)})
            db.progress_col().delete_many({"deck_id": deck_id})
            return jsonify({"msg": "Đã phê duyệt yêu cầu xóa."}), 200
    else:
        db.decks_col().update_one(
            {"_id": ObjectId(deck_id)},
            {"$set": {"share_status": "rejected", "is_public": deck.get("is_public_before_pending", False)}},
        )
        if last_entry_index != -1:
            db.decks_col().update_one(
                {"_id": ObjectId(deck_id)},
                {"$set": {f"update_history.{last_entry_index}.action": "rejected"}},
            )
        return jsonify({"msg": "Đã từ chối yêu cầu này."}), 200


@admin_bp.route("/api/admin/deck_history/<string:deck_id>", methods=["GET"])
@admin_required()
def get_deck_history(deck_id):
    """Lấy lịch sử thay đổi của một deck."""
    try:
        deck = db.decks_col().find_one({"_id": ObjectId(deck_id)}, {"update_history": 1, "name": 1})
        if not deck:
            return jsonify({"msg": "Không tìm thấy bộ từ"}), 404

        history = deck.get("update_history", [])
        formatted_history = []
        for entry in history:
            if not isinstance(entry, dict):
                continue
            entry_timestamp = entry.get("timestamp", datetime.min).strftime("%Y-%m-%d %H:%M:%S")
            version_tag = entry.get("version_tag", "")
            action = entry.get("action", "")

            action_map = {
                "submit_update": (f"Yêu cầu chia sẻ/cập nhật phiên bản {version_tag}", "text-primary"),
                "submit_update_public_deck": (f"Yêu cầu chia sẻ/cập nhật phiên bản {version_tag}", "text-primary"),
                "request_delete": ("Yêu cầu gỡ bỏ bộ từ", "text-danger"),
                "approved_publish": (f"Admin đã phê duyệt đăng phiên bản {version_tag}", "text-success"),
                "approved_delete": ("Admin đã phê duyệt gỡ bỏ bộ từ", "text-danger"),
                "rejected": (f"Admin đã từ chối yêu cầu cho phiên bản {version_tag}", "text-warning"),
            }
            action_text, action_class = action_map.get(action, (f"Hành động không xác định ({action})", "text-muted"))

            formatted_history.append({
                "timestamp": entry_timestamp,
                "action": action,
                "action_text": action_text,
                "action_class": action_class,
                "version_tag": version_tag,
                "name": entry.get("name"),
            })

        return jsonify(deck_name=deck.get("name"), history=formatted_history), 200
    except Exception as e:
        logger.error(f"Lỗi API get_deck_history: {e}")
        return jsonify({"msg": "Lỗi khi lấy lịch sử."}), 500


# ── System Configuration ───────────────────────────────────────────────────────

@admin_bp.route("/api/admin/config", methods=["GET"])
@admin_required()
def get_system_config():
    """Lấy cấu hình hệ thống từ DB."""
    try:
        configs = list(db.config_col().find({}, {"_id": 0}))
        default_configs = [
            {"key": "gemini_model",            "value": "gemini-2.5-flash",             "label": "Tên Model AI (Gemini)"},
            {"key": "gemini_api_key",           "value": os.getenv("GEMINI_API_KEY",""), "label": "Google Gemini API Key"},
            {"key": "gemini_api_keys",          "value": os.getenv("GEMINI_API_KEY",""), "label": "Danh sách Gemini Keys xoay vòng (phân cách dấu phẩy)"},
            {"key": "gemini_pronunciation_key", "value": "",                             "label": "Google Gemini API Key (Luyện Phát Âm - Key Riêng)"},
            {"key": "openai_api_key",           "value": os.getenv("OPENAI_API_KEY",""), "label": "OpenAI API Key — Luyện Phát Âm (Whisper + GPT-4O)"},
            {"key": "xp_per_word",             "value": 10,                             "label": "XP nhận được cho mỗi từ đã học"},
            {"key": "daily_goal_limit",         "value": 100,                            "label": "Giới hạn mục tiêu hàng ngày tối đa"},
        ]
        if not configs:
            db.config_col().insert_many([dict(c) for c in default_configs])
            return jsonify(configs=default_configs), 200

        existing_keys = [c["key"] for c in configs]
        for default in default_configs:
            if default["key"] not in existing_keys:
                db.config_col().insert_one(dict(default))
                configs.append(default)

        return jsonify(configs=configs), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/config", methods=["PUT"])
@admin_required()
def update_system_config():
    """Cập nhật một giá trị cấu hình hệ thống."""
    try:
        data = request.get_json()
        key = data.get("key")
        value = data.get("value")
        if not key:
            return jsonify({"msg": "Thiếu khóa cấu hình"}), 400

        db.config_col().update_one(
            {"key": key},
            {"$set": {"value": value}},
            upsert=True,
        )
        return jsonify({"msg": f"Đã cập nhật {key} thành công"}), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


# ── Voice Management ───────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/voices", methods=["GET"])
@admin_required()
def admin_get_all_voices():
    """Lấy tất cả giọng đọc (bao gồm cả đang tắt)."""
    voices = list(db.voices_col().find({}, {"_id": 0}))
    return jsonify(voices=voices), 200


@admin_bp.route("/api/admin/voices/<string:voice_id>", methods=["PUT"])
@admin_required()
def admin_update_voice(voice_id):
    """Cập nhật thông tin hoặc trạng thái một giọng đọc."""
    data = request.get_json()
    update_fields = {}
    if "status" in data:
        update_fields["status"] = data["status"]
    if "name" in data:
        update_fields["name"] = data["name"]

    if not update_fields:
        return jsonify({"msg": "No data"}), 400

    db.voices_col().update_one({"id": voice_id}, {"$set": update_fields})

    # Nếu status thay đổi → invalidate cache audio ngay lập tức
    if "status" in update_fields:
        invalidate_voice_cache()

    return jsonify({"msg": "Đã cập nhật giọng đọc!"}), 200


# ── Group Management ───────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/groups", methods=["GET"])
@admin_required()
def admin_get_all_groups():
    """Lấy danh sách nhóm học có pagination, search, owner info, deck_count."""
    try:
        search = request.args.get("search", "").strip()
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))

        query = {}
        if search:
            query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"code": {"$regex": search, "$options": "i"}},
            ]

        total = db.groups_col().count_documents(query)
        groups = list(
            db.groups_col()
            .find(query)
            .sort("created_at", -1)
            .skip((page - 1) * per_page)
            .limit(per_page)
        )

        results = []
        for g in groups:
            g_oid = g["_id"]
            member_count = db.group_members_col().count_documents({"group_id": g_oid})
            deck_count = db.decks_col().count_documents({"group_id": g_oid}) if db.decks_col().find_one({"group_id": g_oid}) else len(g.get("deck_ids", []))

            # Lấy thông tin owner
            owner_info = {"username": "Unknown"}
            owner_id = g.get("owner_id") or g.get("created_by")
            if owner_id:
                try:
                    owner = db.users_col().find_one({"_id": ObjectId(str(owner_id))}, {"username": 1})
                    if owner:
                        owner_info = {"username": owner.get("username", "Unknown")}
                except Exception:
                    pass

            results.append({
                "id": str(g_oid),
                "name": g.get("name", "Nhóm không tên"),
                "code": g.get("code", ""),
                "owner": owner_info,
                "member_count": member_count,
                "deck_count": deck_count,
                "created_at": g.get("created_at", datetime.utcnow()).isoformat() if g.get("created_at") else None,
            })
        return jsonify(groups=results, total=total), 200
    except Exception as e:
        logger.error(f"Admin Groups Error: {e}")
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/groups/deleted-log", methods=["GET"])
@admin_required()
def admin_group_deleted_log():
    """Lấy lịch sử các nhóm đã bị xóa."""
    try:
        logs = list(
            db.get_db().group_deleted_log
            .find({}, {"_id": 0})
            .sort("deleted_at", -1)
            .limit(50)
        )
        for log in logs:
            if isinstance(log.get("deleted_at"), datetime):
                log["deleted_at"] = log["deleted_at"].isoformat()
        return jsonify(logs=logs), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/groups/<string:group_id>", methods=["GET"])
@admin_required()
def admin_get_group_detail(group_id):
    """Lấy chi tiết một nhóm: thành viên, bộ từ."""
    if not ObjectId.is_valid(group_id):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    try:
        g_oid = ObjectId(group_id)
        g = db.groups_col().find_one({"_id": g_oid})
        if not g:
            return jsonify({"msg": "Không tìm thấy nhóm"}), 404

        # Lấy danh sách thành viên
        members_raw = list(db.group_members_col().find({"group_id": g_oid}))
        members = []
        for m in members_raw:
            user = db.users_col().find_one({"_id": m["user_id"]}, {"username": 1}) if m.get("user_id") else None
            members.append({
                "user_id": str(m.get("user_id", "")),
                "username": user.get("username", "Unknown") if user else "Unknown",
                "role": m.get("role", "member"),
            })

        # Lấy bộ từ nhóm
        decks = []
        deck_ids = g.get("deck_ids", [])
        if g.get("deck_id"):
            deck_ids = [g["deck_id"]]
        for did in deck_ids:
            try:
                deck = db.decks_col().find_one({"_id": ObjectId(str(did))}, {"name": 1, "words": 1})
                if deck:
                    decks.append({"name": deck.get("name", ""), "words": deck.get("words", [])})
            except Exception:
                pass

        return jsonify({
            "id": str(g["_id"]),
            "name": g.get("name", ""),
            "code": g.get("code", ""),
            "created_at": g.get("created_at", datetime.utcnow()).isoformat() if g.get("created_at") else None,
            "members": members,
            "decks": decks,
        }), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/groups/<string:group_id>", methods=["DELETE"])
@admin_required()
def admin_delete_group(group_id):
    """Xóa nhóm học, log lý do, tùy chọn gửi thông báo thành viên."""
    if not ObjectId.is_valid(group_id):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400

    g_oid = ObjectId(group_id)
    data = request.get_json() or {}
    reason_code = data.get("reason_code", "other")
    reason_note = data.get("reason_note", "")
    notify_members = data.get("notify_members", False)

    group = db.groups_col().find_one({"_id": g_oid})
    if not group:
        return jsonify({"msg": "Không tìm thấy nhóm"}), 404

    member_count = db.group_members_col().count_documents({"group_id": g_oid})

    # Ghi log xóa
    db.get_db().group_deleted_log.insert_one({
        "group_name": group.get("name", ""),
        "reason_code": reason_code,
        "reason_note": reason_note,
        "member_count": member_count,
        "deleted_at": datetime.utcnow(),
    })

    # Xóa dữ liệu nhóm
    db.groups_col().delete_one({"_id": g_oid})
    db.group_members_col().delete_many({"group_id": g_oid})
    db.group_progress_col().delete_many({"group_id": g_oid})

    return jsonify({"msg": "Đã xóa nhóm và toàn bộ dữ liệu liên quan."}), 200


@admin_bp.route("/api/admin/groups/<string:group_id>/transfer", methods=["PUT"])
@admin_required()
def admin_transfer_group_ownership(group_id):
    """Chuyển quyền sở hữu nhóm sang thành viên khác."""
    if not ObjectId.is_valid(group_id):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    try:
        data = request.get_json()
        new_owner_id = data.get("new_owner_id")
        if not new_owner_id:
            return jsonify({"msg": "Thiếu new_owner_id"}), 400

        if not ObjectId.is_valid(new_owner_id):
            return jsonify({"msg": "ID chủ mới không hợp lệ"}), 400
        g_oid = ObjectId(group_id)
        new_owner_oid = ObjectId(new_owner_id)
        if not db.group_members_col().find_one({"group_id": g_oid, "user_id": new_owner_oid}):
            return jsonify({"msg": "Chủ mới phải là thành viên của nhóm"}), 400

        # Cập nhật owner trong groups collection
        db.groups_col().update_one({"_id": g_oid}, {"$set": {"owner_id": new_owner_oid}})

        # Cập nhật role trong group_members
        db.group_members_col().update_many(
            {"group_id": g_oid, "role": "owner"},
            {"$set": {"role": "member"}}
        )
        db.group_members_col().update_one(
            {"group_id": g_oid, "user_id": new_owner_oid},
            {"$set": {"role": "owner"}}
        )

        return jsonify({"msg": "Đã chuyển quyền sở hữu thành công."}), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


# ── Broadcast Notifications ────────────────────────────────────────────────────

@admin_bp.route("/api/admin/notifications/broadcast", methods=["POST"])
@admin_required()
def admin_broadcast_notification():
    """Gửi thông báo hàng loạt đến tất cả user hoặc một nhóm cụ thể."""
    try:
        data = request.get_json()
        title = data.get("title", "").strip()
        message = data.get("message", "").strip()
        target = data.get("target", "all")
        group_id = data.get("group_id")

        if not title or not message:
            return jsonify({"msg": "Tiêu đề và nội dung là bắt buộc"}), 400

        recipient_count = 0
        if target == "all":
            recipient_count = db.users_col().count_documents({"role": {"$ne": "admin"}})
        elif target == "group_id" and group_id:
            if ObjectId.is_valid(group_id):
                recipient_count = db.group_members_col().count_documents(
                    {"group_id": ObjectId(group_id)}
                )

        # Lưu vào lịch sử broadcast
        sent_at = datetime.utcnow()
        db.get_db().broadcast_history.insert_one({
            "title": title,
            "message": message,
            "target": target,
            "group_id": group_id,
            "recipient_count": recipient_count,
            "sent_at": sent_at,
        })

        # Ghi thông báo vào từng user (user_notifications)
        notif_doc = {"title": title, "message": message, "sent_at": sent_at, "read": False}
        if target == "all":
            users = list(db.users_col().find({"role": {"$ne": "admin"}}, {"_id": 1}))
            if users:
                db.get_db().user_notifications.insert_many(
                    [{"user_id": u["_id"], **notif_doc} for u in users]
                )
        elif target == "group_id" and group_id and ObjectId.is_valid(group_id):
            members = list(db.group_members_col().find(
                {"group_id": ObjectId(group_id)}, {"user_id": 1}
            ))
            if members:
                db.get_db().user_notifications.insert_many(
                    [{"user_id": m["user_id"], **notif_doc} for m in members]
                )

        return jsonify({
            "msg": f"Đã gửi thông báo đến {recipient_count} người dùng."
        }), 200
    except Exception as e:
        logger.error(f"Broadcast Error: {e}")
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/notifications/broadcast/history", methods=["GET"])
@admin_required()
def admin_broadcast_history():
    """Lấy lịch sử các thông báo đã gửi."""
    try:
        history = list(
            db.get_db().broadcast_history
            .find({}, {"_id": 0})
            .sort("sent_at", -1)
            .limit(50)
        )
        for h in history:
            if isinstance(h.get("sent_at"), datetime):
                h["sent_at"] = h["sent_at"].isoformat()
        return jsonify(history=history), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


# ── Maintenance Mode ───────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/maintenance", methods=["GET"])
@admin_required()
def get_maintenance():
    """Lấy trạng thái bảo trì hiện tại."""
    try:
        cfg = db.config_col().find_one({"key": "maintenance"})
        if not cfg:
            return jsonify(maintenance_mode=False, maintenance_message="", maintenance_eta=""), 200
        return jsonify(
            maintenance_mode=cfg.get("maintenance_mode", False),
            maintenance_message=cfg.get("maintenance_message", ""),
            maintenance_eta=cfg.get("maintenance_eta", ""),
        ), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@admin_bp.route("/api/admin/maintenance", methods=["PUT"])
@admin_required()
def set_maintenance():
    """Bật/tắt chế độ bảo trì hệ thống."""
    try:
        data = request.get_json()
        maintenance_mode = bool(data.get("maintenance_mode", False))
        maintenance_message = data.get("maintenance_message", "Hệ thống đang bảo trì.")
        maintenance_eta = data.get("maintenance_eta", "")

        db.config_col().update_one(
            {"key": "maintenance"},
            {"$set": {
                "key": "maintenance",
                "maintenance_mode": maintenance_mode,
                "maintenance_message": maintenance_message,
                "maintenance_eta": maintenance_eta,
                "updated_at": datetime.utcnow(),
            }},
            upsert=True,
        )

        status = "BẬT" if maintenance_mode else "TẮT"
        return jsonify({"msg": f"Chế độ bảo trì đã được {status}."}), 200
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


# ── Admin API Key Test ─────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/apikeys/test", methods=["POST"])
@admin_required()
def test_api_key():
    """Kiểm tra một Gemini API key bằng cách gọi thử."""
    import requests as req
    data = request.get_json() or {}
    key = (data.get("key") or "").strip()
    if not key:
        return jsonify({"msg": "Thiếu key"}), 400
    try:
        endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        r = req.post(
            endpoint,
            json={"contents": [{"role": "user", "parts": [{"text": "Say OK"}]}]},
            params={"key": key},
            timeout=10,
        )
        if r.status_code == 200:
            return jsonify({"ok": True, "msg": "Key hop le va hoat dong tot!"}), 200
        elif r.status_code == 400:
            return jsonify({"ok": False, "msg": f"Key khong hop le (400)"}), 200
        elif r.status_code == 429:
            return jsonify({"ok": True, "msg": "Key hop le nhung dang bi rate-limit"}), 200
        else:
            return jsonify({"ok": False, "msg": f"Loi {r.status_code}"}), 200
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 200


# ── Admin AI Analyze ───────────────────────────────────────────────────────────

@admin_bp.route("/api/admin/ai/analyze", methods=["POST"])
@admin_required()
def admin_ai_analyze():
    """AI phân tích văn bản/file để trích xuất từ vựng (dành cho Admin tạo deck)."""
    import base64
    raw_data = ""
    is_image = False
    mime_type = ""

    if "file" in request.files:
        file = request.files["file"]
        if file.filename:
            filename = file.filename.lower()
            if filename.endswith((".png", ".jpg", ".jpeg", ".webp")):
                is_image = True
                mime_type = file.mimetype or "image/jpeg"
                raw_data = base64.b64encode(file.read()).decode("utf-8")
            else:
                extracted_text = ai_service.extract_text_from_file(file)
                if extracted_text is None:
                    return jsonify({"msg": "Định dạng file không được hỗ trợ."}), 400
                raw_data = extracted_text

    if not raw_data and request.is_json:
        raw_data = (request.get_json() or {}).get("text", "")
    elif not raw_data and "text" in request.form:
        raw_data = request.form["text"]

    if not raw_data:
        return jsonify({"msg": "Vui lòng cung cấp văn bản hoặc file."}), 400

    if not is_image and len(raw_data) > Config.MAX_ANALYZE_CHARS:
        raw_data = raw_data[:Config.MAX_ANALYZE_CHARS]

    try:
        word_list = ai_service.generate_word_list(raw_data, is_image=is_image, mime_type=mime_type)
        return jsonify(word_list=word_list), 200
    except ValueError as e:
        # Thiếu API key hoặc cấu hình sai
        logger.error(f"Admin AI Config Error: {e}")
        return jsonify({"msg": f"Cấu hình AI: {str(e)}"}), 400
    except RuntimeError as e:
        err_str = str(e)
        logger.error(f"Admin AI Runtime Error: {err_str}")
        if "__TIMEOUT__" in err_str:
            return jsonify({"msg": "Gemini AI phản hồi quá chậm. "
                                   "File quá lớn hoặc mạng chậm — thử lại hoặc dùng file nhỏ hơn."}), 504
        if "__RATE_LIMITED__" in err_str:
            return jsonify({"msg": "API Key đang bị rate-limit. Thử lại sau vài phút."}), 429
        return jsonify({"msg": f"Lỗi Gemini API: {err_str}"}), 502
    except Exception as e:
        import requests as _req
        if isinstance(e, (_req.exceptions.Timeout, _req.exceptions.ReadTimeout,
                          _req.exceptions.ConnectTimeout)):
            logger.error(f"Admin AI Timeout: {e}")
            return jsonify({"msg": "Gemini AI phản hồi quá chậm. Thử lại hoặc dùng file nhỏ hơn."}), 504
        if isinstance(e, _req.exceptions.ConnectionError):
            logger.error(f"Admin AI Connection Error: {e}")
            return jsonify({"msg": "Không kết nối được tới Gemini API. "
                                   "Kiểm tra kết nối mạng/VPN."}), 503
        logger.exception(f"Admin AI Unexpected Error: {e}")
        return jsonify({"msg": f"Lỗi hệ thống: {str(e)}"}), 500
