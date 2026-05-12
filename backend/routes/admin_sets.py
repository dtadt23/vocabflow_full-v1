"""
routes/admin_sets.py — VocabFlow | Bộ đề TOEIC
Quản lý toeic_sets: nhóm câu hỏi/passage/listening thành từng bộ đề cụ thể.

Admin routes:
  GET    /api/admin/toeic/sets              - danh sách tất cả bộ đề
  POST   /api/admin/toeic/sets              - tạo bộ đề mới
  GET    /api/admin/toeic/sets/<code>       - chi tiết bộ đề (kèm nội dung)
  PUT    /api/admin/toeic/sets/<code>       - cập nhật metadata
  DELETE /api/admin/toeic/sets/<code>       - xóa mềm / cứng

User routes:
  GET    /api/toeic/sets                    - danh sách bộ đề active (có filter)
  GET    /api/toeic/sets/<code>             - chi tiết bộ đề cho user
"""
import re
from datetime import datetime, timezone

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

import db
from utils import admin_required

admin_sets_bp = Blueprint("admin_sets", __name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    """Tạo slug từ text: lowercase, dấu cách → dấu gạch."""
    s = text.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s)
    return s


def _fmt_set(s, include_ids=False):
    doc = {
        "id":          str(s["_id"]),
        "name":        s.get("name", ""),
        "code":        s.get("code", ""),
        "source":      s.get("source", "custom"),
        "year":        s.get("year"),
        "difficulty":  s.get("difficulty", 1),
        "description": s.get("description", ""),
        "tags":        s.get("tags", []),
        "is_active":   s.get("is_active", True),
        "created_at":  s.get("created_at", "").isoformat() if s.get("created_at") else "",
        "updated_at":  s.get("updated_at", "").isoformat() if s.get("updated_at") else "",
        # counts
        "count_part5":     len(s.get("part5_ids", [])),
        "count_part6":     len(s.get("part6_ids", [])),
        "count_part7":     len(s.get("part7_ids", [])),
        "count_listening": len(s.get("listening_ids", [])),
    }
    if include_ids:
        doc["part5_ids"]     = [str(i) for i in s.get("part5_ids", [])]
        doc["part6_ids"]     = [str(i) for i in s.get("part6_ids", [])]
        doc["part7_ids"]     = [str(i) for i in s.get("part7_ids", [])]
        doc["listening_ids"] = [str(i) for i in s.get("listening_ids", [])]
    return doc


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN — CRUD
# ══════════════════════════════════════════════════════════════════════════════

@admin_sets_bp.route("/api/admin/toeic/sets", methods=["GET"])
@admin_required()
def admin_list_sets():
    """Danh sách tất cả bộ đề (kể cả inactive)."""
    source = request.args.get("source", "").strip()
    query = {}
    if source:
        query["source"] = source

    sets = list(db.toeic_sets_col().find(query).sort("year", -1))
    return jsonify({
        "sets":  [_fmt_set(s) for s in sets],
        "total": len(sets),
    }), 200


@admin_sets_bp.route("/api/admin/toeic/sets", methods=["POST"])
@admin_required()
def admin_create_set():
    """Tạo bộ đề mới (rỗng). Nội dung được thêm qua import_set.py hoặc PUT."""
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"msg": "Thiếu name"}), 400

    code = (data.get("code") or _slugify(name)).strip()
    if db.toeic_sets_col().find_one({"code": code}):
        return jsonify({"msg": f"Bộ đề code '{code}' đã tồn tại"}), 409

    now = datetime.now(timezone.utc)
    doc = {
        "name":        name,
        "code":        code,
        "source":      data.get("source", "custom"),
        "year":        data.get("year"),
        "difficulty":  max(1, min(3, int(data.get("difficulty", 1)))),
        "description": data.get("description", ""),
        "tags":        data.get("tags", []),
        "part5_ids":   [],
        "part6_ids":   [],
        "part7_ids":   [],
        "listening_ids": [],
        "is_active":   True,
        "created_at":  now,
        "updated_at":  now,
    }
    result = db.toeic_sets_col().insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify({"msg": "Tạo bộ đề thành công", "set": _fmt_set(doc, include_ids=True)}), 201


@admin_sets_bp.route("/api/admin/toeic/sets/<code>", methods=["GET"])
@admin_required()
def admin_get_set(code):
    """Chi tiết bộ đề kèm danh sách ID nội dung."""
    s = db.toeic_sets_col().find_one({"code": code})
    if not s:
        return jsonify({"msg": "Không tìm thấy bộ đề"}), 404
    return jsonify({"set": _fmt_set(s, include_ids=True)}), 200


@admin_sets_bp.route("/api/admin/toeic/sets/<code>", methods=["PUT"])
@admin_required()
def admin_update_set(code):
    """Cập nhật metadata hoặc danh sách IDs của bộ đề."""
    s = db.toeic_sets_col().find_one({"code": code})
    if not s:
        return jsonify({"msg": "Không tìm thấy bộ đề"}), 404

    data = request.get_json() or {}
    update = {"updated_at": datetime.now(timezone.utc)}

    for field in ("name", "source", "description"):
        if field in data:
            update[field] = str(data[field]).strip()
    for field in ("year",):
        if field in data and data[field] is not None:
            update[field] = int(data[field])
    if "difficulty" in data:
        update["difficulty"] = max(1, min(3, int(data["difficulty"])))
    if "tags" in data and isinstance(data["tags"], list):
        update["tags"] = data["tags"]
    if "is_active" in data:
        update["is_active"] = bool(data["is_active"])

    # Cho phép cập nhật danh sách IDs trực tiếp (dùng bởi import_set.py)
    for id_field in ("part5_ids", "part6_ids", "part7_ids", "listening_ids"):
        if id_field in data and isinstance(data[id_field], list):
            update[id_field] = [
                ObjectId(i) for i in data[id_field] if ObjectId.is_valid(str(i))
            ]

    db.toeic_sets_col().update_one({"code": code}, {"$set": update})
    updated = db.toeic_sets_col().find_one({"code": code})
    return jsonify({"msg": "Đã cập nhật", "set": _fmt_set(updated, include_ids=True)}), 200


@admin_sets_bp.route("/api/admin/toeic/sets/<code>", methods=["DELETE"])
@admin_required()
def admin_delete_set(code):
    """
    Xóa bộ đề.
    ?hard=1  → xóa cứng (xóa document, KHÔNG xóa câu hỏi con)
    default  → xóa mềm (is_active=False)
    """
    s = db.toeic_sets_col().find_one({"code": code})
    if not s:
        return jsonify({"msg": "Không tìm thấy bộ đề"}), 404

    if request.args.get("hard") == "1":
        db.toeic_sets_col().delete_one({"code": code})
        # Gỡ set_code khỏi các câu hỏi thuộc bộ đề này
        for col, ids in [
            (db.toeic_questions_col(), s.get("part5_ids", [])),
            (db.toeic_passages_col(), s.get("part6_ids", []) + s.get("part7_ids", [])),
            (db.toeic_listening_col(), s.get("listening_ids", [])),
        ]:
            if ids:
                col.update_many({"_id": {"$in": ids}}, {"$pull": {"set_codes": code}})
        return jsonify({"msg": f"Đã xóa bộ đề '{code}'"}), 200

    db.toeic_sets_col().update_one(
        {"code": code},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc)}},
    )
    return jsonify({"msg": f"Đã ẩn bộ đề '{code}'"}), 200


# ══════════════════════════════════════════════════════════════════════════════
# USER — Browse sets
# ══════════════════════════════════════════════════════════════════════════════

@admin_sets_bp.route("/api/toeic/sets", methods=["GET"])
@jwt_required()
def list_sets():
    """Danh sách bộ đề active cho người dùng."""
    source = request.args.get("source", "").strip()
    query = {"is_active": True}
    if source:
        query["source"] = source

    sets = list(db.toeic_sets_col().find(query).sort([("year", -1), ("name", 1)]))
    return jsonify({
        "sets":  [_fmt_set(s) for s in sets],
        "total": len(sets),
    }), 200


@admin_sets_bp.route("/api/toeic/sets/<code>", methods=["GET"])
@jwt_required()
def get_set(code):
    """Chi tiết một bộ đề (không trả IDs, chỉ metadata + counts)."""
    s = db.toeic_sets_col().find_one({"code": code, "is_active": True})
    if not s:
        return jsonify({"msg": "Không tìm thấy bộ đề"}), 404
    return jsonify({"set": _fmt_set(s)}), 200
