"""
routes/admin_listening.py - VocabFlow Backend | Admin Listening Content Management
Quan ly noi dung Listening TOEIC: Part 1, 2, 3, 4.

POST   /api/admin/toeic/audio/upload        - upload audio file
POST   /api/admin/toeic/image/upload        - upload image file (Part 1)
GET    /api/admin/toeic/listening           - danh sach tat ca listening questions
POST   /api/admin/toeic/listening           - them moi (tat ca parts)
GET    /api/admin/toeic/listening/<id>      - chi tiet mot question
PUT    /api/admin/toeic/listening/<id>      - sua question
DELETE /api/admin/toeic/listening/<id>      - xoa (soft/hard)
GET    /api/admin/toeic/listening/stats     - thong ke listening
"""
import os
import uuid
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from werkzeug.utils import secure_filename

import db
from config import Config
from utils import admin_required

admin_listening_bp = Blueprint("admin_listening", __name__)

ALLOWED_AUDIO  = {"mp3", "wav", "ogg", "m4a", "aac"}
ALLOWED_IMAGE  = {"jpg", "jpeg", "png", "webp"}
VALID_PARTS    = (1, 2, 3, 4)


def _allowed(filename, allowed_set):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_set


def _fmt(q):
    return {
        "id":            str(q["_id"]),
        "part":          q.get("part", 1),
        "audio_file":    q.get("audio_file", ""),
        "image_file":    q.get("image_file", ""),
        "options":       q.get("options", []),
        "correct_index": q.get("correct_index", 0),
        "explanation":   q.get("explanation", ""),
        "transcript":    q.get("transcript", ""),
        "questions":     q.get("questions", []),
        "difficulty":    q.get("difficulty", 1),
        "topic":         q.get("topic", "general"),
        "is_active":     q.get("is_active", True),
        "created_at":    q.get("created_at", datetime.utcnow()).strftime("%Y-%m-%dT%H:%M:%S"),
    }


# ── File Upload ───────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/audio/upload", methods=["POST"])
@admin_required()
def upload_audio():
    """Upload file audio TOEIC. Returns filename de luu vao DB."""
    if "file" not in request.files:
        return jsonify({"msg": "Khong co file"}), 400

    f = request.files["file"]
    if not f.filename:
        return jsonify({"msg": "Ten file trong"}), 400
    if not _allowed(f.filename, ALLOWED_AUDIO):
        return jsonify({"msg": f"Chi chap nhan: {', '.join(ALLOWED_AUDIO)}"}), 400

    max_bytes = Config.MAX_AUDIO_SIZE_MB * 1024 * 1024
    f.stream.seek(0, 2)
    size = f.stream.tell()
    f.stream.seek(0)
    if size > max_bytes:
        return jsonify({"msg": f"File qua lon (max {Config.MAX_AUDIO_SIZE_MB}MB)"}), 413

    ext      = f.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(Config.TOEIC_AUDIO_DIR, filename)
    f.save(filepath)

    return jsonify({
        "msg":      "Upload thanh cong",
        "filename": filename,
        "url":      f"/api/toeic/audio/{filename}",
        "size_kb":  round(size / 1024, 1),
    }), 201


@admin_listening_bp.route("/api/admin/toeic/image/upload", methods=["POST"])
@admin_required()
def upload_image():
    """Upload file anh TOEIC (Part 1). Returns filename."""
    if "file" not in request.files:
        return jsonify({"msg": "Khong co file"}), 400

    f = request.files["file"]
    if not f.filename:
        return jsonify({"msg": "Ten file trong"}), 400
    if not _allowed(f.filename, ALLOWED_IMAGE):
        return jsonify({"msg": f"Chi chap nhan: {', '.join(ALLOWED_IMAGE)}"}), 400

    max_bytes = Config.MAX_IMAGE_SIZE_MB * 1024 * 1024
    f.stream.seek(0, 2)
    size = f.stream.tell()
    f.stream.seek(0)
    if size > max_bytes:
        return jsonify({"msg": f"File qua lon (max {Config.MAX_IMAGE_SIZE_MB}MB)"}), 413

    ext      = f.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(Config.TOEIC_IMAGE_DIR, filename)
    f.save(filepath)

    return jsonify({
        "msg":      "Upload thanh cong",
        "filename": filename,
        "url":      f"/api/toeic/image/{filename}",
        "size_kb":  round(size / 1024, 1),
    }), 201


# ── List ──────────────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/listening", methods=["GET"])
@admin_required()
def admin_list_listening():
    """Lay danh sach cau hoi Listening voi filter va pagination."""
    part       = request.args.get("part", type=int)
    difficulty = request.args.get("difficulty", type=int)
    is_active  = request.args.get("is_active")
    q_text     = request.args.get("q", "").strip()
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(50, max(1, request.args.get("per_page", 20, type=int)))

    query = {}
    if part and part in VALID_PARTS:
        query["part"] = part
    if difficulty:
        query["difficulty"] = difficulty
    if is_active is not None:
        query["is_active"] = is_active.lower() == "true"
    if q_text:
        query["$or"] = [
            {"topic":       {"$regex": q_text, "$options": "i"}},
            {"explanation": {"$regex": q_text, "$options": "i"}},
            {"transcript":  {"$regex": q_text, "$options": "i"}},
        ]

    total = db.get_db().toeic_listening.count_documents(query)
    items = list(db.get_db().toeic_listening.find(query)
                 .sort("created_at", -1)
                 .skip((page - 1) * per_page).limit(per_page))

    return jsonify({
        "items":    [_fmt(q) for q in items],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    }), 200


@admin_listening_bp.route("/api/admin/toeic/listening/stats", methods=["GET"])
@admin_required()
def admin_listening_stats():
    """Thong ke so luong cau hoi theo part."""
    col = db.get_db().toeic_listening
    return jsonify({
        "total":      col.count_documents({}),
        "active":     col.count_documents({"is_active": True}),
        "part1":      col.count_documents({"part": 1}),
        "part2":      col.count_documents({"part": 2}),
        "part3":      col.count_documents({"part": 3}),
        "part4":      col.count_documents({"part": 4}),
        "audio_files": len(os.listdir(Config.TOEIC_AUDIO_DIR)),
        "image_files": len(os.listdir(Config.TOEIC_IMAGE_DIR)),
    }), 200


# ── Create ────────────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/listening", methods=["POST"])
@admin_required()
def admin_create_listening():
    """
    Them cau hoi / bai nghe moi.
    Part 1: {part:1, audio_file, image_file, options[4], correct_index, explanation, difficulty, topic}
    Part 2: {part:2, audio_file, options[3], correct_index, explanation, difficulty, topic}
    Part 3/4: {part:3|4, audio_file, transcript, questions[{stem,options[4],correct_index,explanation}], difficulty, topic}
    """
    data = request.get_json() or {}
    part = data.get("part")
    if part not in VALID_PARTS:
        return jsonify({"msg": "part phai la 1, 2, 3 hoac 4"}), 400

    audio_file = (data.get("audio_file") or "").strip()
    if not audio_file:
        return jsonify({"msg": "audio_file la bat buoc"}), 400

    now = datetime.utcnow()

    if part == 1:
        options = data.get("options", [])
        if len(options) != 4:
            return jsonify({"msg": "Part 1 can dung 4 options"}), 400
        doc = {
            "part":          1,
            "audio_file":    audio_file,
            "image_file":    (data.get("image_file") or "").strip(),
            "options":       [str(o).strip() for o in options],
            "correct_index": int(data.get("correct_index", 0)),
            "explanation":   (data.get("explanation") or "").strip(),
            "difficulty":    int(data.get("difficulty", 1)),
            "topic":         (data.get("topic") or "general").strip(),
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        }

    elif part == 2:
        options = data.get("options", [])
        if len(options) != 3:
            return jsonify({"msg": "Part 2 can dung 3 options"}), 400
        doc = {
            "part":          2,
            "audio_file":    audio_file,
            "options":       [str(o).strip() for o in options],
            "correct_index": int(data.get("correct_index", 0)),
            "explanation":   (data.get("explanation") or "").strip(),
            "difficulty":    int(data.get("difficulty", 1)),
            "topic":         (data.get("topic") or "general").strip(),
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        }

    else:  # part 3 or 4
        questions = data.get("questions", [])
        if not questions:
            return jsonify({"msg": "Part 3/4 can co it nhat 1 cau hoi"}), 400
        for i, q in enumerate(questions):
            if not q.get("stem"):
                return jsonify({"msg": f"Cau hoi {i+1}: thieu stem"}), 400
            if len(q.get("options", [])) != 4:
                return jsonify({"msg": f"Cau hoi {i+1}: can 4 options"}), 400
            q["id"] = q.get("id") or uuid.uuid4().hex[:12]
        doc = {
            "part":          part,
            "audio_file":    audio_file,
            "transcript":    (data.get("transcript") or "").strip(),
            "questions":     questions,
            "difficulty":    int(data.get("difficulty", 1)),
            "topic":         (data.get("topic") or "general").strip(),
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        }

    result = db.get_db().toeic_listening.insert_one(doc)
    return jsonify({"msg": "Da them thanh cong", "id": str(result.inserted_id)}), 201


# ── Get by ID ─────────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/listening/<string:lid>", methods=["GET"])
@admin_required()
def admin_get_listening(lid):
    """Lay chi tiet mot question theo ID."""
    if not ObjectId.is_valid(lid):
        return jsonify({"msg": "ID khong hop le"}), 400
    q = db.get_db().toeic_listening.find_one({"_id": ObjectId(lid)})
    if not q:
        return jsonify({"msg": "Khong tim thay"}), 404
    return jsonify({"item": _fmt(q)}), 200


# ── Update ────────────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/listening/<string:lid>", methods=["PUT"])
@admin_required()
def admin_update_listening(lid):
    """Cap nhat question / bai nghe."""
    if not ObjectId.is_valid(lid):
        return jsonify({"msg": "ID khong hop le"}), 400

    data   = request.get_json() or {}
    fields = {}

    for key in ("audio_file", "image_file", "explanation", "transcript", "topic"):
        if key in data:
            fields[key] = (data[key] or "").strip()
    for key in ("correct_index", "difficulty", "part"):
        if key in data:
            fields[key] = int(data[key])
    if "options" in data:
        fields["options"] = data["options"]
    if "questions" in data:
        qs = data["questions"]
        for q in qs:
            if not q.get("id"):
                q["id"] = uuid.uuid4().hex[:12]
        fields["questions"] = qs
    if "is_active" in data:
        fields["is_active"] = bool(data["is_active"])

    if not fields:
        return jsonify({"msg": "Khong co du lieu cap nhat"}), 400

    fields["updated_at"] = datetime.utcnow()
    result = db.get_db().toeic_listening.update_one(
        {"_id": ObjectId(lid)}, {"$set": fields})
    if result.matched_count == 0:
        return jsonify({"msg": "Khong tim thay"}), 404
    return jsonify({"msg": "Cap nhat thanh cong"}), 200


# ── Delete ────────────────────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/listening/<string:lid>", methods=["DELETE"])
@admin_required()
def admin_delete_listening(lid):
    """Xoa mem (is_active=False) hoac xoa han."""
    if not ObjectId.is_valid(lid):
        return jsonify({"msg": "ID khong hop le"}), 400
    hard = request.args.get("hard", "0") == "1"
    if hard:
        db.get_db().toeic_listening.delete_one({"_id": ObjectId(lid)})
        return jsonify({"msg": "Da xoa"}), 200
    db.get_db().toeic_listening.update_one(
        {"_id": ObjectId(lid)},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )
    return jsonify({"msg": "Da an question"}), 200


# ── Delete uploaded file ──────────────────────────────────────────────────────

@admin_listening_bp.route("/api/admin/toeic/audio/<string:filename>", methods=["DELETE"])
@admin_required()
def delete_audio_file(filename):
    """Xoa file audio khoi server (khi khong con duoc dung)."""
    safe = os.path.basename(filename)
    path = os.path.join(Config.TOEIC_AUDIO_DIR, safe)
    if os.path.isfile(path):
        os.remove(path)
        return jsonify({"msg": "Da xoa file audio"}), 200
    return jsonify({"msg": "Khong tim thay file"}), 404
