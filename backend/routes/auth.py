"""
routes/auth.py — VocabFlow Backend
Xác thực người dùng: đăng ký, đăng nhập, refresh token, kiểm tra token.

Thay đổi bảo mật:
- register: không cho phép client tự set role (luôn là "student")
- login: trả về cả access_token + refresh_token
- /api/auth/refresh: endpoint gia hạn access token
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
)
from flask_jwt_extended import verify_jwt_in_request
from werkzeug.security import check_password_hash, generate_password_hash

import db
from extensions import limiter

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/api/register", methods=["POST"])
@limiter.limit("5 per minute; 20 per hour")
def register():
    """Đăng ký tài khoản mới. Role luôn là 'student' — không nhận từ client."""
    data       = request.get_json() or {}
    username   = (data.get("username") or "").strip()
    password   = (data.get("password") or "").strip()
    login_type = data.get("login_type", "email")

    if not username or not password:
        return jsonify({"msg": "Username và mật khẩu là bắt buộc"}), 400
    if any(c in username for c in "<>\"'`\\"):
        return jsonify({"msg": "Tên đăng nhập không được chứa ký tự < > \" ' ` \\"}), 400
    if len(password) < 6:
        return jsonify({"msg": "Mật khẩu phải có ít nhất 6 ký tự"}), 400

    if db.users_col().find_one({"username": username, "login_type": login_type}):
        return jsonify({"msg": f"Tên người dùng '{username}' đã tồn tại"}), 409

    db.users_col().insert_one({
        "username":   username,
        "password":   generate_password_hash(password),
        "login_type": login_type,
        "role":       "student",        # ← luôn cố định, không nhận từ client
        "status":     "active",
        "daily_goal": 5,
        "theme":      "light",
        "created_at": datetime.utcnow(),
    })
    return jsonify({"msg": "Đăng ký thành công"}), 201


@auth_bp.route("/api/login", methods=["POST"])
@limiter.limit("10 per minute; 50 per hour")
def login():
    """Đăng nhập — trả về access_token (ngắn) + refresh_token (dài)."""
    data       = request.get_json() or {}
    username   = (data.get("username") or "").strip()
    password   = (data.get("password") or "").strip()
    login_type = data.get("login_type", "email")

    if not username or not password:
        return jsonify({"msg": "Tên người dùng và mật khẩu là bắt buộc"}), 400

    user = db.users_col().find_one({"username": username, "login_type": login_type})
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"msg": "Tên người dùng hoặc mật khẩu không đúng"}), 401

    if user.get("status") == "banned":
        return jsonify({"msg": "Tài khoản của bạn đã bị cấm truy cập."}), 403

    uid           = str(user["_id"])
    access_token  = create_access_token(identity=uid)
    refresh_token = create_refresh_token(identity=uid)

    return jsonify(
        access_token=access_token,
        refresh_token=refresh_token,
        username=username,
        userId=uid,
        login_type=login_type,
        role=user.get("role", "student"),
    ), 200


@auth_bp.route("/api/auth/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh_token():
    """Dùng refresh_token để lấy access_token mới (không cần đăng nhập lại)."""
    uid          = get_jwt_identity()
    access_token = create_access_token(identity=uid)
    return jsonify(access_token=access_token), 200


@auth_bp.route("/api/protected", methods=["GET"])
@jwt_required()
def protected():
    """Endpoint kiểm tra token hợp lệ."""
    current_user_id = get_jwt_identity()
    user = db.users_col().find_one({"_id": ObjectId(current_user_id)}) if ObjectId.is_valid(current_user_id) else None
    if not user:
        return jsonify({"msg": "Tài khoản không còn tồn tại"}), 401
    return jsonify(message=f"Chào mừng! User ID: {current_user_id}",
                   username=user.get("username", ""), role=user.get("role", "student")), 200
