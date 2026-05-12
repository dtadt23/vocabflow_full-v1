"""
routes/decks.py — VocabFlow Backend
Quản lý bộ từ vựng cá nhân: CRUD, submit lên thư viện, xem trạng thái.
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

decks_bp = Blueprint("decks", __name__)


@decks_bp.route("/api/decks", methods=["GET"])
@jwt_required()
def get_user_decks():
    """Lấy tất cả bộ từ của user hiện tại."""
    current_user_id = get_jwt_identity()
    user_decks = db.decks_col().find({"user_id": ObjectId(current_user_id)})
    decks = []
    for deck in user_decks:
        deck["id"] = str(deck.pop("_id"))
        deck["user_id"] = str(deck["user_id"])
        decks.append(deck)
    return jsonify(decks=decks), 200


@decks_bp.route("/api/decks", methods=["POST"])
@jwt_required()
def create_user_deck():
    """Tạo bộ từ mới."""
    current_user_id = get_jwt_identity()
    user = db.users_col().find_one({"_id": ObjectId(current_user_id)})
    is_admin = user and user.get("role") == "admin"

    data = request.get_json()
    words = data.get("words", [])
    is_public = data.get("is_public", False) if is_admin else False

    new_deck = {
        "user_id": ObjectId(current_user_id),
        "name": data.get("name", "Untitled Deck"),
        "words": words,
        "is_public": is_public,
        "downloads": 0,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "share_status": "private",
        "update_history": [],
    }
    result = db.decks_col().insert_one(new_deck)
    new_deck["id"] = str(new_deck.pop("_id"))
    new_deck["user_id"] = str(new_deck["user_id"])
    return jsonify(deck=new_deck, msg="Bộ từ đã được tạo thành công"), 201


@decks_bp.route("/api/decks/<string:deck_id>", methods=["GET", "PUT", "DELETE"])
@jwt_required()
def manage_single_deck(deck_id):
    """Xem, cập nhật hoặc xóa một bộ từ."""
    current_user_id = get_jwt_identity()
    if not ObjectId.is_valid(deck_id):
        return jsonify({"msg": "Deck ID không hợp lệ"}), 400

    deck_object_id = ObjectId(deck_id)
    query = {"_id": deck_object_id, "user_id": ObjectId(current_user_id)}

    if request.method == "GET":
        deck = db.decks_col().find_one(query)
        if not deck:
            return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
        deck["id"] = str(deck.pop("_id"))
        deck["user_id"] = str(deck["user_id"])
        return jsonify(deck=deck), 200

    elif request.method == "PUT":
        data = request.get_json()
        update_fields = {}
        if "name" in data:
            update_fields["name"] = data["name"]
        if "words" in data:
            update_fields["words"] = data["words"]
        update_fields["updated_at"] = datetime.utcnow()

        user = db.users_col().find_one({"_id": ObjectId(current_user_id)})
        is_admin = user and user.get("role") == "admin"
        current_deck_info = db.decks_col().find_one(query)
        if not current_deck_info:
            return jsonify({"msg": "Không tìm thấy bộ từ hoặc bạn không có quyền"}), 404

        current_share_status = current_deck_info.get("share_status", "private")
        current_is_public = current_deck_info.get("is_public", False)

        # Nếu deck đang public và đã approved → cần submit lại để duyệt
        if current_share_status == "approved" and current_is_public:
            update_fields["share_status"] = "pending"
            update_fields["request_type"] = "publish"
            update_fields["submitted_at"] = datetime.utcnow()
            update_fields["is_public_before_pending"] = True
            update_fields["is_public"] = False
            history_entry = {
                "version_tag": datetime.utcnow().strftime("%Y%m%d%H%M%S"),
                "timestamp": datetime.utcnow(),
                "action": "submit_update_public_deck",
                "word_count": len(update_fields.get("words", current_deck_info.get("words", []))),
                "name": update_fields.get("name", current_deck_info.get("name")),
            }
            result = db.decks_col().update_one(
                query, {"$set": update_fields, "$push": {"update_history": history_entry}}
            )
            if result.matched_count == 0:
                return jsonify({"msg": "Không tìm thấy bộ từ hoặc bạn không có quyền"}), 404
            return jsonify({"msg": "Đã lưu bản nháp và gửi yêu cầu cập nhật lên Admin!"}), 200
        else:
            if is_admin and "is_public" in data:
                update_fields["is_public"] = data["is_public"]
                update_fields["share_status"] = "approved" if data["is_public"] else "private"
                if data["is_public"]:
                    update_fields["is_public_before_pending"] = True
            result = db.decks_col().update_one(query, {"$set": update_fields})
            if result.matched_count == 0:
                return jsonify({"msg": "Không tìm thấy bộ từ hoặc bạn không có quyền"}), 404
            return jsonify({"msg": "Cập nhật bộ từ thành công!"}), 200

    elif request.method == "DELETE":
        db.progress_col().delete_many({"user_id": ObjectId(current_user_id), "deck_id": deck_id})
        result = db.decks_col().delete_one(query)
        if result.deleted_count == 0:
            return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
        return jsonify({"msg": "Xóa bộ từ thành công"}), 200


@decks_bp.route("/api/decks/submit/<string:deck_id>", methods=["POST"])
@jwt_required()
def submit_deck_to_library(deck_id):
    """Gửi yêu cầu chia sẻ bộ từ lên thư viện công khai."""
    current_user_id = get_jwt_identity()
    deck = db.decks_col().find_one({"_id": ObjectId(deck_id), "user_id": ObjectId(current_user_id)})
    if not deck:
        return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
    if not deck.get("words") or len(deck["words"]) == 0:
        return jsonify({"msg": "Bộ từ trống không thể chia sẻ."}), 400

    history_entry = {
        "version_tag": datetime.utcnow().strftime("%Y%m%d%H%M%S"),
        "timestamp": datetime.utcnow(),
        "action": "submit_update",
        "word_count": len(deck.get("words", [])),
        "name": deck.get("name"),
    }
    db.decks_col().update_one(
        {"_id": ObjectId(deck_id)},
        {
            "$set": {
                "is_public": False,
                "share_status": "pending",
                "request_type": "publish",
                "submitted_at": datetime.utcnow(),
                "is_public_before_pending": deck.get("is_public", False),
            },
            "$push": {"update_history": history_entry},
        },
    )
    return jsonify({"msg": "Yêu cầu chia sẻ đã được gửi lên Admin để kiểm duyệt!"}), 200


@decks_bp.route("/api/decks/request_delete/<string:deck_id>", methods=["POST"])
@jwt_required()
def request_delete_from_library(deck_id):
    """Gửi yêu cầu gỡ bộ từ khỏi thư viện công khai."""
    current_user_id = get_jwt_identity()
    deck = db.decks_col().find_one({"_id": ObjectId(deck_id), "user_id": ObjectId(current_user_id)})
    if not deck:
        return jsonify({"msg": "Không tìm thấy bộ từ"}), 404

    history_entry = {
        "version_tag": datetime.utcnow().strftime("%Y%m%d%H%M%S"),
        "timestamp": datetime.utcnow(),
        "action": "request_delete",
        "name": deck.get("name"),
    }
    db.decks_col().update_one(
        {"_id": ObjectId(deck_id), "user_id": ObjectId(current_user_id)},
        {
            "$set": {
                "share_status": "pending",
                "request_type": "delete",
                "submitted_at": datetime.utcnow(),
                "is_public": False,
                "is_public_before_pending": deck.get("is_public", False),
            },
            "$push": {"update_history": history_entry},
        },
    )
    return jsonify({"msg": "Đã gửi yêu cầu gỡ bỏ bộ từ."}), 200


@decks_bp.route("/api/user/submissions", methods=["GET"])
@jwt_required()
def get_user_submissions():
    """Lấy danh sách bộ từ user đã submit (đang pending/approved/rejected)."""
    current_user_id = get_jwt_identity()
    submissions = list(db.decks_col().find({
        "user_id": ObjectId(current_user_id),
        "share_status": {"$exists": True, "$ne": "private"},
    }))
    results = []
    for s in submissions:
        results.append({
            "id": str(s["_id"]),
            "name": s["name"],
            "word_count": len(s.get("words", [])),
            "share_status": s.get("share_status", "private"),
            "request_type": s.get("request_type", "publish"),
            "submitted_at": s.get("submitted_at", datetime.utcnow()).strftime("%Y-%m-%d %H:%M"),
            "is_public": s.get("is_public", False),
            "history_count": len(s.get("update_history", [])),
        })
    return jsonify(submissions=results), 200
