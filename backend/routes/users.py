"""
routes/users.py — VocabFlow Backend
Quản lý thông tin người dùng: profile, cài đặt, avatar.
"""
import base64
import os

from bson.objectid import ObjectId
from flask import Response, Blueprint, jsonify, request, send_from_directory
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

import db
from config import Config

users_bp = Blueprint("users", __name__)


@users_bp.route("/api/user/me", methods=["GET"])
@jwt_required()
def get_current_user_profile():
    """Lấy thông tin profile của user hiện tại."""
    current_user_id = get_jwt_identity()
    user = db.users_col().find_one({"_id": ObjectId(current_user_id)}, {"password": 0})
    if not user:
        return jsonify({"msg": "Người dùng không tồn tại"}), 404

    return jsonify({
        "username": user.get("username"),
        "daily_goal": user.get("daily_goal", 5),
        "theme": user.get("theme", "light"),
        "role": user.get("role", "student"),
        "preferred_voice": user.get("preferred_voice", "en-US-AriaNeural"),
        "avatar_url": user.get("avatar_url", None),
    }), 200


@users_bp.route("/api/user/settings", methods=["PUT"])
@jwt_required()
def update_user_settings():
    """Cập nhật cài đặt người dùng (mục tiêu, theme, giọng đọc, mật khẩu)."""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    update_fields = {}

    if "daily_goal" in data:
        try:
            update_fields["daily_goal"] = int(data["daily_goal"])
        except (ValueError, TypeError):
            return jsonify({"msg": "Mục tiêu phải là số nguyên"}), 400

    if "theme" in data:
        update_fields["theme"] = data["theme"]
    if "preferred_voice" in data:
        update_fields["preferred_voice"] = data["preferred_voice"]

    # Đăng nhập cắt khoảng trắng đầu/cuối, nên lúc đổi mật khẩu cũng phải cắt
    new_password = (data.get("new_password") or "").strip()
    if new_password:
        if len(new_password) < 6:
            return jsonify({"msg": "Mật khẩu mới phải có ít nhất 6 ký tự"}), 400
        current_password = (data.get("current_password") or "").strip()
        if not current_password:
            return jsonify({"msg": "Vui lòng nhập mật khẩu hiện tại để đổi mật khẩu"}), 400
        user = db.users_col().find_one({"_id": ObjectId(current_user_id)}, {"password": 1})
        if not user or not check_password_hash(user.get("password", ""), current_password):
            return jsonify({"msg": "Mật khẩu hiện tại không đúng"}), 400
        update_fields["password"] = generate_password_hash(new_password)

    if not update_fields:
        return jsonify({"msg": "Không có dữ liệu nào thay đổi"}), 400

    db.users_col().update_one({"_id": ObjectId(current_user_id)}, {"$set": update_fields})
    return jsonify({"msg": "Cập nhật cài đặt thành công!"}), 200


@users_bp.route("/api/user/avatar", methods=["POST"])
@jwt_required()
def upload_avatar():
    """Upload ảnh đại diện (base64 encoded)."""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    avatar_data = data.get("avatar", "")

    if not avatar_data or not avatar_data.startswith("data:image"):
        return jsonify({"msg": "Dữ liệu ảnh không hợp lệ"}), 400
    if len(avatar_data) > 300000:
        return jsonify({"msg": "Ảnh quá lớn (tối đa ~200KB)"}), 400

    try:
        header, encoded = avatar_data.split(",", 1)
        img_bytes = base64.b64decode(encoded)
        if not img_bytes.startswith(b"\xff\xd8"):
            return jsonify({"msg": "Ảnh phải ở dạng JPEG"}), 400
        # Lưu trong MongoDB: ổ đĩa của Render gói miễn phí bị xoá mỗi lần khởi động lại.
        db.get_db().avatars.update_one(
            {"user_id": ObjectId(current_user_id)}, {"$set": {"data": img_bytes}}, upsert=True)

        avatar_url = f"/api/user/avatar/{current_user_id}"
        db.users_col().update_one(
            {"_id": ObjectId(current_user_id)},
            {"$set": {"avatar_url": avatar_url}},
        )
        return jsonify({"msg": "Cập nhật ảnh đại diện thành công!", "avatar_url": avatar_url}), 200
    except Exception as e:
        return jsonify({"msg": f"Lỗi xử lý ảnh: {str(e)}"}), 500


@users_bp.route("/api/user/avatar/<string:user_id>", methods=["GET"])
def serve_avatar(user_id):
    """Phục vụ file ảnh đại diện."""
    if ObjectId.is_valid(user_id):
        anh = db.get_db().avatars.find_one({"user_id": ObjectId(user_id)})
        if anh:
            return Response(bytes(anh["data"]), mimetype="image/jpeg")
    # Ảnh cũ còn nằm trên đĩa.
    filename = f"{user_id}.jpg"
    filepath = os.path.join(Config.AVATAR_DIR, filename)
    if not os.path.exists(filepath):
        return jsonify({"msg": "Không tìm thấy ảnh"}), 404
    return send_from_directory(Config.AVATAR_DIR, filename, mimetype="image/jpeg")


@users_bp.route("/api/user/avatar", methods=["DELETE"])
@jwt_required()
def delete_avatar():
    """Xóa ảnh đại diện."""
    current_user_id = get_jwt_identity()
    db.get_db().avatars.delete_one({"user_id": ObjectId(current_user_id)})
    filepath = os.path.join(Config.AVATAR_DIR, f"{current_user_id}.jpg")
    if os.path.exists(filepath):
        os.remove(filepath)
    db.users_col().update_one(
        {"_id": ObjectId(current_user_id)},
        {"$unset": {"avatar_url": ""}},
    )
    return jsonify({"msg": "Đã xóa ảnh đại diện"}), 200


@users_bp.route("/api/user/notifications", methods=["GET"])
@jwt_required()
def get_user_notifications():
    """Lấy thông báo từ admin gửi đến user hiện tại."""
    current_user_id = get_jwt_identity()
    notifs = list(
        db.get_db().user_notifications
        .find({"user_id": ObjectId(current_user_id)}, {"_id": 1, "title": 1, "message": 1, "sent_at": 1, "read": 1})
        .sort("sent_at", -1)
        .limit(20)
    )
    from datetime import datetime
    for n in notifs:
        n["id"] = str(n.pop("_id"))
        if isinstance(n.get("sent_at"), datetime):
            n["sent_at"] = n["sent_at"].isoformat() + "Z"  # giờ UTC, để trình duyệt đổi sang giờ máy
    return jsonify(notifications=notifs), 200


@users_bp.route("/api/user/notifications/<string:notif_id>/read", methods=["PUT"])
@jwt_required()
def mark_notification_read(notif_id):
    """Đánh dấu một thông báo là đã đọc."""
    current_user_id = get_jwt_identity()
    db.get_db().user_notifications.update_one(
        {"_id": ObjectId(notif_id), "user_id": ObjectId(current_user_id)},
        {"$set": {"read": True}},
    )
    return jsonify({"msg": "Đã đánh dấu đã đọc"}), 200
