"""
utils.py — VocabFlow Backend
Các helper dùng chung: decorators phân quyền, hàm đọc config từ DB.
"""
import logging
from functools import wraps

from bson.objectid import ObjectId
from flask import jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

import db

logger = logging.getLogger(__name__)


# ── Authorization Decorator ────────────────────────────────────────────────────

def admin_required():
    """
    Decorator kiểm tra JWT hợp lệ và user có role 'admin'.
    Dùng giống @jwt_required() nhưng thêm check role.

    Cách dùng:
        @admin_required()
        def my_admin_route():
            ...
    """
    def wrapper(fn):
        @wraps(fn)
        @jwt_required()
        def decorator(*args, **kwargs):
            current_user_id = get_jwt_identity()
            try:
                user = db.users_col().find_one({"_id": ObjectId(current_user_id)})
            except Exception:
                return jsonify(msg="Truy cập bị từ chối: ID người dùng không hợp lệ"), 403

            if user and user.get("role") == "admin":
                return fn(*args, **kwargs)
            return jsonify(msg="Truy cập bị từ chối: Yêu cầu quyền Admin"), 403

        return decorator
    return wrapper


# ── DB Config Helper ───────────────────────────────────────────────────────────

def get_config_value(key: str, default_value):
    """
    Đọc giá trị config từ collection 'config' trong DB.
    Trả về default_value nếu không tìm thấy hoặc có lỗi.
    """
    try:
        config = db.config_col().find_one({"key": key})
        if config:
            return config["value"]
        return default_value
    except Exception:
        return default_value
