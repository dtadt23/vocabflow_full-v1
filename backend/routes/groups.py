"""
routes/groups.py — VocabFlow Backend | Học Tập Theo Nhóm
Chuyển từ group_api.py vào routes/ để thống nhất cấu trúc.

API Endpoints:
  POST   /api/groups                          — tạo nhóm mới
  GET    /api/groups                          — danh sách nhóm của tôi
  GET    /api/groups/my-decks                 — tất cả bộ từ nhóm tôi tham gia
  POST   /api/groups/join                     — tham gia nhóm bằng mã
  GET    /api/groups/<gid>                    — chi tiết nhóm
  DELETE /api/groups/<gid>                    — giải tán nhóm (owner)
  POST   /api/groups/<gid>/leave              — rời nhóm (member)
  DELETE /api/groups/<gid>/members/<uid>      — kick thành viên (owner)
  GET    /api/groups/<gid>/decks              — lấy bộ từ nhóm
  POST   /api/groups/<gid>/decks              — tạo bộ từ (owner)
  PUT    /api/groups/<gid>/decks/<did>        — cập nhật bộ từ (owner)
  DELETE /api/groups/<gid>/decks/<did>        — xóa bộ từ (owner)
  GET    /api/groups/<gid>/progress           — tiến độ toàn nhóm
  GET    /api/groups/<gid>/progress/<did>     — tiến độ cá nhân theo deck
  PUT    /api/groups/<gid>/progress/<did>     — cập nhật tiến độ cá nhân
"""

import random
import string
import uuid
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

groups_bp = Blueprint("groups", __name__)

MAX_MEMBERS = 30


# ── Helpers ───────────────────────────────────────────────────────────────────

def _gen_code(length: int = 6) -> str:
    """Sinh mã nhóm ngẫu nhiên dạng ABC123 (in hoa + số, unique)."""
    chars = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choices(chars, k=length))
        if not db.groups_col().find_one({"code": code}):
            return code


def _is_member(group_id: str, user_id: str) -> bool:
    return db.group_members_col().find_one({
        "group_id": ObjectId(group_id),
        "user_id":  ObjectId(user_id),
    }) is not None


def _is_owner(group_id: str, user_id: str) -> bool:
    m = db.group_members_col().find_one({
        "group_id": ObjectId(group_id),
        "user_id":  ObjectId(user_id),
    })
    return m is not None and m.get("role") == "owner"


def _fmt_group(g: dict, user_id: str = None) -> dict:
    return {
        "id":           str(g["_id"]),
        "name":         g.get("name", ""),
        "description":  g.get("description", ""),
        "code":         g.get("code", ""),
        "owner_name":   g.get("owner_name", ""),
        "member_count": db.group_members_col().count_documents({"group_id": g["_id"]}),
        "deck_count":   len(g.get("decks", [])),
        "created_at":   g.get("created_at", datetime.utcnow()).strftime("%Y-%m-%d"),
        "is_owner":     _is_owner(str(g["_id"]), user_id) if user_id else False,
    }


def _fmt_deck(d: dict, deck_index: int) -> dict:
    created = d.get("created_at")
    return {
        "id":         d.get("id", str(deck_index)),
        "name":       d.get("name", ""),
        "words":      d.get("words", []),
        "created_at": created.strftime("%Y-%m-%d") if isinstance(created, datetime) else (created or ""),
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@groups_bp.route("/api/groups", methods=["POST"])
@jwt_required()
def create_group():
    """Tạo nhóm học mới."""
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"msg": "Tên nhóm không được để trống"}), 400

    user       = db.users_col().find_one({"_id": ObjectId(uid)})
    owner_name = user.get("username", "Ẩn danh") if user else "Ẩn danh"
    code       = _gen_code()
    now        = datetime.utcnow()

    result = db.groups_col().insert_one({
        "name":        name,
        "description": data.get("description", ""),
        "code":        code,
        "owner_id":    ObjectId(uid),
        "owner_name":  owner_name,
        "decks":       [],
        "created_at":  now,
        "updated_at":  now,
    })
    gid = result.inserted_id
    db.group_members_col().insert_one({
        "group_id":  gid,
        "user_id":   ObjectId(uid),
        "username":  owner_name,
        "role":      "owner",
        "joined_at": now,
    })
    return jsonify({
        "msg": "Tạo nhóm thành công!",
        "group": {
            "id":           str(gid),
            "name":         name,
            "code":         code,
            "member_count": 1,
            "deck_count":   0,
            "is_owner":     True,
            "created_at":   now.strftime("%Y-%m-%d"),
        },
    }), 201


@groups_bp.route("/api/groups", methods=["GET"])
@jwt_required()
def get_my_groups():
    """Lấy danh sách nhóm của user hiện tại."""
    uid         = get_jwt_identity()
    memberships = list(db.group_members_col().find({"user_id": ObjectId(uid)}))
    result = []
    for m in memberships:
        g = db.groups_col().find_one({"_id": m["group_id"]})
        if g:
            fd           = _fmt_group(g, uid)
            fd["my_role"] = m.get("role", "member")
            result.append(fd)
    return jsonify({"groups": result}), 200


@groups_bp.route("/api/groups/my-decks", methods=["GET"])
@jwt_required()
def get_all_my_group_decks():
    """Lấy tất cả bộ từ từ mọi nhóm user tham gia (dùng cho sidebar)."""
    uid         = get_jwt_identity()
    memberships = list(db.group_members_col().find({"user_id": ObjectId(uid)}))
    result = []
    for m in memberships:
        g = db.groups_col().find_one({"_id": m["group_id"]})
        if not g:
            continue
        for d in g.get("decks", []):
            result.append({
                "group_id":   str(g["_id"]),
                "group_name": g.get("name", ""),
                "group_code": g.get("code", ""),
                "is_owner":   m.get("role") == "owner",
                **_fmt_deck(d, 0),
            })
    return jsonify({"decks": result}), 200


@groups_bp.route("/api/groups/join", methods=["POST"])
@jwt_required()
def join_group():
    """Tham gia nhóm bằng mã."""
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    code = (data.get("code") or "").strip().upper()
    if not code:
        return jsonify({"msg": "Vui lòng nhập mã nhóm"}), 400

    group = db.groups_col().find_one({"code": code})
    if not group:
        return jsonify({"msg": "Mã nhóm không tồn tại"}), 404

    gid = group["_id"]
    if _is_member(str(gid), uid):
        return jsonify({"msg": "Bạn đã là thành viên của nhóm này"}), 409

    count = db.group_members_col().count_documents({"group_id": gid})
    if count >= MAX_MEMBERS:
        return jsonify({"msg": f"Nhóm đã đạt số thành viên tối đa ({MAX_MEMBERS} người)"}), 403

    user     = db.users_col().find_one({"_id": ObjectId(uid)})
    username = user.get("username", "Ẩn danh") if user else "Ẩn danh"
    db.group_members_col().insert_one({
        "group_id":  gid,
        "user_id":   ObjectId(uid),
        "username":  username,
        "role":      "member",
        "joined_at": datetime.utcnow(),
    })
    return jsonify({
        "msg":   f"Đã tham gia nhóm \"{group['name']}\" thành công!",
        "group": _fmt_group(group, uid),
    }), 200


@groups_bp.route("/api/groups/<string:gid>", methods=["GET"])
@jwt_required()
def get_group_detail(gid):
    """Chi tiết nhóm: info + members + decks."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    if not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403

    group = db.groups_col().find_one({"_id": ObjectId(gid)})
    if not group:
        return jsonify({"msg": "Nhóm không tồn tại"}), 404

    members_raw = list(db.group_members_col().find({"group_id": ObjectId(gid)}))
    members = [{
        "user_id":   str(m["user_id"]),
        "username":  m.get("username", ""),
        "role":      m.get("role", "member"),
        "joined_at": m["joined_at"].strftime("%Y-%m-%d")
                     if isinstance(m.get("joined_at"), datetime) else "",
    } for m in members_raw]

    decks = [_fmt_deck(d, i) for i, d in enumerate(group.get("decks", []))]
    fmt          = _fmt_group(group, uid)
    fmt["members"] = members
    fmt["decks"]   = decks
    return jsonify({"group": fmt}), 200


@groups_bp.route("/api/groups/<string:gid>", methods=["DELETE"])
@jwt_required()
def delete_group(gid):
    """Giải tán nhóm (chỉ owner)."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    if not _is_owner(gid, uid):
        return jsonify({"msg": "Chỉ chủ nhóm mới có thể giải tán nhóm"}), 403

    db.groups_col().delete_one({"_id": ObjectId(gid)})
    db.group_members_col().delete_many({"group_id": ObjectId(gid)})
    db.group_progress_col().delete_many({"group_id": ObjectId(gid)})
    return jsonify({"msg": "Đã giải tán nhóm"}), 200


@groups_bp.route("/api/groups/<string:gid>/leave", methods=["POST"])
@jwt_required()
def leave_group(gid):
    """Rời nhóm (member)."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    if _is_owner(gid, uid):
        return jsonify({"msg": "Chủ nhóm không thể rời nhóm. Hãy giải tán nhóm nếu muốn."}), 403

    result = db.group_members_col().delete_one({
        "group_id": ObjectId(gid), "user_id": ObjectId(uid)
    })
    if result.deleted_count == 0:
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 404
    db.group_progress_col().delete_many({"group_id": ObjectId(gid), "user_id": ObjectId(uid)})
    return jsonify({"msg": "Đã rời nhóm"}), 200


@groups_bp.route("/api/groups/<string:gid>/members/<string:target_uid>", methods=["DELETE"])
@jwt_required()
def kick_member(gid, target_uid):
    """Kick thành viên khỏi nhóm (chỉ owner)."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid):
        return jsonify({"msg": "ID nhóm không hợp lệ"}), 400
    if not _is_owner(gid, uid):
        return jsonify({"msg": "Chỉ chủ nhóm mới có quyền này"}), 403
    if target_uid == uid:
        return jsonify({"msg": "Không thể kick chính mình"}), 400

    result = db.group_members_col().delete_one({
        "group_id": ObjectId(gid), "user_id": ObjectId(target_uid)
    })
    if result.deleted_count == 0:
        return jsonify({"msg": "Không tìm thấy thành viên"}), 404
    db.group_progress_col().delete_many({
        "group_id": ObjectId(gid), "user_id": ObjectId(target_uid)
    })
    return jsonify({"msg": "Đã xóa thành viên khỏi nhóm"}), 200


# ── Deck routes ───────────────────────────────────────────────────────────────

@groups_bp.route("/api/groups/<string:gid>/decks", methods=["GET"])
@jwt_required()
def get_group_decks(gid):
    uid = get_jwt_identity()
    if not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403
    group = db.groups_col().find_one({"_id": ObjectId(gid)}, {"decks": 1})
    if not group:
        return jsonify({"msg": "Nhóm không tồn tại"}), 404
    return jsonify({"decks": [_fmt_deck(d, i) for i, d in enumerate(group.get("decks", []))]}), 200


@groups_bp.route("/api/groups/<string:gid>/decks", methods=["POST"])
@jwt_required()
def create_group_deck(gid):
    """Tạo bộ từ nhóm (chỉ owner)."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid):
        return jsonify({"msg": "ID không hợp lệ"}), 400
    if not _is_owner(gid, uid):
        return jsonify({"msg": "Chỉ chủ nhóm mới có thể tạo bộ từ"}), 403

    data  = request.get_json() or {}
    name  = (data.get("name") or "").strip()
    words = data.get("words", [])
    if not name:
        return jsonify({"msg": "Tên bộ từ không được để trống"}), 400

    deck_id  = f"gd-{uuid.uuid4().hex[:12]}"
    new_deck = {
        "id":         deck_id,
        "name":       name,
        "words":      words,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    db.groups_col().update_one(
        {"_id": ObjectId(gid)},
        {"$push": {"decks": new_deck}, "$set": {"updated_at": datetime.utcnow()}},
    )
    return jsonify({"msg": "Tạo bộ từ nhóm thành công!", "deck": _fmt_deck(new_deck, 0)}), 201


@groups_bp.route("/api/groups/<string:gid>/decks/<string:did>", methods=["PUT"])
@jwt_required()
def update_group_deck(gid, did):
    uid = get_jwt_identity()
    if not _is_owner(gid, uid):
        return jsonify({"msg": "Chỉ chủ nhóm mới có thể chỉnh sửa bộ từ"}), 403

    data       = request.get_json() or {}
    set_fields = {}
    if "name"  in data: set_fields["decks.$.name"]       = data["name"]
    if "words" in data: set_fields["decks.$.words"]      = data["words"]
    set_fields["decks.$.updated_at"] = datetime.utcnow()
    set_fields["updated_at"]         = datetime.utcnow()

    result = db.groups_col().update_one(
        {"_id": ObjectId(gid), "decks.id": did},
        {"$set": set_fields},
    )
    if result.matched_count == 0:
        return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
    return jsonify({"msg": "Cập nhật bộ từ thành công!"}), 200


@groups_bp.route("/api/groups/<string:gid>/decks/<string:did>", methods=["DELETE"])
@jwt_required()
def delete_group_deck(gid, did):
    uid = get_jwt_identity()
    if not _is_owner(gid, uid):
        return jsonify({"msg": "Chỉ chủ nhóm mới có thể xóa bộ từ"}), 403

    result = db.groups_col().update_one(
        {"_id": ObjectId(gid)},
        {"$pull": {"decks": {"id": did}}, "$set": {"updated_at": datetime.utcnow()}},
    )
    if result.modified_count == 0:
        return jsonify({"msg": "Không tìm thấy bộ từ"}), 404
    db.group_progress_col().delete_many({"group_id": ObjectId(gid), "deck_id": did})
    return jsonify({"msg": "Đã xóa bộ từ"}), 200


# ── Progress routes ───────────────────────────────────────────────────────────

@groups_bp.route("/api/groups/<string:gid>/progress", methods=["GET"])
@jwt_required()
def get_group_progress(gid):
    """Tiến độ toàn nhóm (tất cả thành viên × tất cả deck)."""
    uid = get_jwt_identity()
    if not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403

    group = db.groups_col().find_one({"_id": ObjectId(gid)})
    if not group:
        return jsonify({"msg": "Nhóm không tồn tại"}), 404

    members_raw      = list(db.group_members_col().find({"group_id": ObjectId(gid)}))
    decks            = group.get("decks", [])
    deck_word_counts = {d["id"]: len(d.get("words", [])) for d in decks}
    all_progress     = list(db.group_progress_col().find({"group_id": ObjectId(gid)}))

    result = []
    for m in members_raw:
        mid       = str(m["user_id"])
        user_prog = [p for p in all_progress if str(p["user_id"]) == mid]

        total_learned, total_words = 0, 0
        deck_details = []
        for d in decks:
            did     = d["id"]
            wc      = deck_word_counts.get(did, 0)
            learned = len([p for p in user_prog
                           if p.get("deck_id") == did and p.get("status") == "learned"])
            pct     = round((learned / wc * 100) if wc > 0 else 0)
            total_learned += learned
            total_words   += wc
            deck_details.append({
                "deck_id":   did,
                "deck_name": d.get("name", ""),
                "learned":   learned,
                "total":     wc,
                "percent":   pct,
            })

        overall_pct = round((total_learned / total_words * 100) if total_words > 0 else 0)
        result.append({
            "user_id":       mid,
            "username":      m.get("username", ""),
            "role":          m.get("role", "member"),
            "total_learned": total_learned,
            "total_words":   total_words,
            "overall_pct":   overall_pct,
            "decks":         deck_details,
        })

    result.sort(key=lambda x: x["overall_pct"], reverse=True)
    return jsonify({"progress": result, "my_id": uid}), 200


@groups_bp.route("/api/groups/<string:gid>/progress/<string:did>", methods=["GET"])
@jwt_required()
def get_my_deck_progress(gid, did):
    """Tiến độ cá nhân của user cho một deck cụ thể (dùng khi load study deck)."""
    uid = get_jwt_identity()
    if not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403

    records = list(db.group_progress_col().find({
        "group_id": ObjectId(gid),
        "deck_id":  did,
        "user_id":  ObjectId(uid),
    }))
    learned = [{"word_id": r["word_id"], "status": r["status"]} for r in records]
    return jsonify({"learned_words": learned}), 200


@groups_bp.route("/api/groups/<string:gid>/progress/<string:did>", methods=["PUT"])
@jwt_required()
def update_group_progress(gid, did):
    """Cập nhật tiến độ cá nhân trong nhóm cho một từ."""
    uid = get_jwt_identity()
    if not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403

    data    = request.get_json() or {}
    word_id = data.get("word_id")
    status  = data.get("status")   # "learned" | "review"
    if not word_id or not status:
        return jsonify({"msg": "Thiếu word_id hoặc status"}), 400

    db.group_progress_col().update_one(
        {"group_id": ObjectId(gid), "deck_id": did,
         "user_id": ObjectId(uid), "word_id": word_id},
        {"$set": {"status": status, "updated_at": datetime.utcnow()}},
        upsert=True,
    )
    return jsonify({"msg": "Đã cập nhật tiến độ"}), 200


@groups_bp.route("/api/groups/<string:gid>/progress/<string:did>", methods=["DELETE"])
@jwt_required()
def reset_group_progress(gid, did):
    """Đặt lại tiến độ của chính mình cho một bộ từ nhóm."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(gid) or not _is_member(gid, uid):
        return jsonify({"msg": "Bạn không phải thành viên nhóm này"}), 403
    db.group_progress_col().delete_many(
        {"group_id": ObjectId(gid), "deck_id": did, "user_id": ObjectId(uid)})
    return jsonify({"msg": "Đã đặt lại tiến độ"}), 200
