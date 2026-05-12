"""
routes/listening.py - VocabFlow Backend | TOEIC Listening Practice
User-facing APIs cho 4 phan Listening:
  GET  /api/toeic/listening/part1       - Part 1 (Photographs)
  GET  /api/toeic/listening/part2       - Part 2 (Question-Response)
  GET  /api/toeic/listening/part34      - Part 3 & 4 (Conversations & Talks)
  POST /api/toeic/listening/attempt     - ghi ket qua tra loi
  GET  /api/toeic/audio/<filename>      - stream audio (range request support)
  GET  /api/toeic/image/<filename>      - serve image
"""
import mimetypes
import os

from bson.objectid import ObjectId
from flask import Blueprint, Response, jsonify, request, send_from_directory
from flask_jwt_extended import get_jwt_identity, jwt_required

import db
from config import Config
from routes.error_book import upsert_wrong_answers

listening_bp = Blueprint("listening", __name__)

ALLOWED_AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".aac"}
ALLOWED_IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt_p1(q):
    return {
        "id":            str(q["_id"]),
        "part":          1,
        "audio_url":     _media_url("audio", q.get("audio_file", "")),
        "image_url":     _media_url("image", q.get("image_file", "")),
        "options":       q.get("options", []),
        "correct_index": q.get("correct_index", 0),
        "explanation":   q.get("explanation", ""),
        "difficulty":    q.get("difficulty", 1),
        "topic":         q.get("topic", "general"),
    }


def _fmt_p2(q):
    return {
        "id":            str(q["_id"]),
        "part":          2,
        "audio_url":     _media_url("audio", q.get("audio_file", "")),
        "options":       q.get("options", []),
        "correct_index": q.get("correct_index", 0),
        "explanation":   q.get("explanation", ""),
        "difficulty":    q.get("difficulty", 1),
        "topic":         q.get("topic", "general"),
    }


def _fmt_p34(q):
    return {
        "id":         str(q["_id"]),
        "part":       q.get("part", 3),
        "audio_url":  _media_url("audio", q.get("audio_file", "")),
        "transcript": q.get("transcript", ""),
        "questions":  q.get("questions", []),
        "difficulty": q.get("difficulty", 1),
        "topic":      q.get("topic", "general"),
    }


def _media_url(kind, filename):
    if not filename:
        return ""
    return f"/api/toeic/{kind}/{filename}"


# ── Audio / Image Streaming ───────────────────────────────────────────────────

@listening_bp.route("/api/toeic/audio/<path:filename>", methods=["GET"])
def stream_toeic_audio(filename):
    """Serve TOEIC audio file with Range request support (HTML5 audio seeking)."""
    safe_name = os.path.basename(filename)
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_AUDIO:
        return jsonify({"msg": "File type not allowed"}), 400

    filepath = os.path.join(Config.TOEIC_AUDIO_DIR, safe_name)
    if not os.path.isfile(filepath):
        return jsonify({"msg": "Audio not found"}), 404

    file_size = os.path.getsize(filepath)
    mime_type = mimetypes.guess_type(filepath)[0] or "audio/mpeg"
    range_header = request.headers.get("Range")

    if range_header:
        byte_start, byte_end = 0, file_size - 1
        try:
            range_spec = range_header.replace("bytes=", "")
            parts = range_spec.split("-")
            byte_start = int(parts[0]) if parts[0] else 0
            byte_end   = int(parts[1]) if parts[1] else file_size - 1
        except (ValueError, IndexError):
            return jsonify({"msg": "Invalid Range header"}), 416

        byte_end = min(byte_end, file_size - 1)
        length   = byte_end - byte_start + 1

        with open(filepath, "rb") as f:
            f.seek(byte_start)
            data = f.read(length)

        resp = Response(
            data,
            status=206,
            mimetype=mime_type,
            direct_passthrough=True,
        )
        resp.headers["Content-Range"]  = f"bytes {byte_start}-{byte_end}/{file_size}"
        resp.headers["Accept-Ranges"]  = "bytes"
        resp.headers["Content-Length"] = str(length)
        resp.headers["Cache-Control"]  = "public, max-age=86400"
        return resp
    else:
        resp = Response(
            open(filepath, "rb").read(),
            status=200,
            mimetype=mime_type,
        )
        resp.headers["Accept-Ranges"]  = "bytes"
        resp.headers["Content-Length"] = str(file_size)
        resp.headers["Cache-Control"]  = "public, max-age=86400"
        return resp


@listening_bp.route("/api/toeic/image/<path:filename>", methods=["GET"])
def serve_toeic_image(filename):
    """Serve TOEIC image file."""
    safe_name = os.path.basename(filename)
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_IMAGE:
        return jsonify({"msg": "File type not allowed"}), 400
    return send_from_directory(Config.TOEIC_IMAGE_DIR, safe_name, max_age=86400)


# ── Part 1 — Photographs ─────────────────────────────────────────────────────

@listening_bp.route("/api/toeic/listening/part1", methods=["GET"])
@jwt_required()
def get_part1():
    """Lay cau hoi Part 1 ngau nhien."""
    count      = min(20, max(1, request.args.get("count", 6, type=int)))
    difficulty = request.args.get("difficulty", type=int)
    set_code   = request.args.get("set", "").strip()

    query = {"part": 1, "is_active": True}
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_listening.count_documents(query)
    if total == 0:
        return jsonify({"questions": [], "total": 0}), 200

    questions = list(db.get_db().toeic_listening.aggregate(
        [{"$match": query}, {"$sample": {"size": count}}]))
    return jsonify({
        "questions": [_fmt_p1(q) for q in questions],
        "total":     total,
        "count":     len(questions),
    }), 200


# ── Part 2 — Question-Response ────────────────────────────────────────────────

@listening_bp.route("/api/toeic/listening/part2", methods=["GET"])
@jwt_required()
def get_part2():
    """Lay cau hoi Part 2 ngau nhien."""
    count      = min(30, max(1, request.args.get("count", 10, type=int)))
    difficulty = request.args.get("difficulty", type=int)
    set_code   = request.args.get("set", "").strip()

    query = {"part": 2, "is_active": True}
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_listening.count_documents(query)
    if total == 0:
        return jsonify({"questions": [], "total": 0}), 200

    questions = list(db.get_db().toeic_listening.aggregate(
        [{"$match": query}, {"$sample": {"size": count}}]))
    return jsonify({
        "questions": [_fmt_p2(q) for q in questions],
        "total":     total,
        "count":     len(questions),
    }), 200


# ── Part 3 & 4 — Conversations & Talks ───────────────────────────────────────

@listening_bp.route("/api/toeic/listening/part34", methods=["GET"])
@jwt_required()
def get_part34():
    """Lay bai nghe Part 3/4 ngau nhien."""
    count      = min(10, max(1, request.args.get("count", 3, type=int)))
    part       = request.args.get("part", type=int)
    difficulty = request.args.get("difficulty", type=int)
    set_code   = request.args.get("set", "").strip()

    query = {"part": {"$in": [3, 4]}, "is_active": True}
    if part in (3, 4):
        query["part"] = part
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_listening.count_documents(query)
    if total == 0:
        return jsonify({"sets": [], "total": 0}), 200

    sets = list(db.get_db().toeic_listening.aggregate(
        [{"$match": query}, {"$sample": {"size": count}}]))
    return jsonify({
        "sets":  [_fmt_p34(s) for s in sets],
        "total": total,
        "count": len(sets),
    }), 200


# ── Attempt ───────────────────────────────────────────────────────────────────

@listening_bp.route("/api/toeic/listening/attempt", methods=["POST"])
@jwt_required()
def record_listening_attempt():
    """
    Ghi nhan ket qua nghe.
    Body: {part, ref_id (cho p34), answers:[{question_id, selected_index}], time_spent}
    """
    from datetime import datetime
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    part       = data.get("part", 1)
    ref_id     = data.get("ref_id")
    answers    = data.get("answers", [])
    time_spent = data.get("time_spent", 0)

    if not answers:
        return jsonify({"msg": "Khong co cau tra loi"}), 400

    uid_obj = ObjectId(uid)
    now     = datetime.utcnow()
    results = []

    for ans in answers:
        qid = ans.get("question_id")
        sel = ans.get("selected_index")
        if sel is None:
            continue

        correct_index = None
        explanation   = ""

        if part in (1, 2) and ObjectId.is_valid(qid or ""):
            q = db.get_db().toeic_listening.find_one({"_id": ObjectId(qid)})
            if q:
                correct_index = q.get("correct_index")
                explanation   = q.get("explanation", "")

        elif part in (3, 4) and ref_id and ObjectId.is_valid(ref_id):
            doc = db.get_db().toeic_listening.find_one({"_id": ObjectId(ref_id)})
            if doc:
                for eq in doc.get("questions", []):
                    if str(eq.get("id", "")) == str(qid):
                        correct_index = eq.get("correct_index")
                        explanation   = eq.get("explanation", "")
                        break

        is_correct = (correct_index is not None and int(sel) == int(correct_index))
        results.append({
            "question_id":    qid,
            "selected_index": sel,
            "correct_index":  correct_index,
            "is_correct":     is_correct,
            "explanation":    explanation,
        })

    correct_count = sum(1 for r in results if r["is_correct"])
    db.get_db().toeic_attempts.insert_one({
        "user_id":    uid_obj,
        "type":       f"part{part}",
        "section":    "listening",
        "ref_id":     ref_id,
        "answers":    results,
        "correct":    correct_count,
        "total":      len(results),
        "time_spent": time_spent,
        "created_at": now,
    })

    # ── Auto-save câu sai vào Error Book ─────────────────────────────────────
    wrong_entries = []
    for r in results:
        if r["is_correct"]:
            continue
        qid = r["question_id"]
        if part in (1, 2) and ObjectId.is_valid(qid or ""):
            q = db.get_db().toeic_listening.find_one({"_id": ObjectId(qid)})
            if q:
                snap = {
                    "part":          part,
                    "listening_id":  qid,
                    "audio_url":     _media_url("audio", q.get("audio_file", "")),
                    "options":       q.get("options", []),
                    "correct_index": q.get("correct_index", 0),
                    "explanation":   q.get("explanation", ""),
                }
                if part == 1:
                    snap["image_url"] = _media_url("image", q.get("image_file", ""))
                wrong_entries.append({
                    "question_key": f"l{part}:{qid}",
                    "source_type":  f"part{part}",
                    "snapshot":     snap,
                })
        elif part in (3, 4) and ref_id and ObjectId.is_valid(ref_id):
            doc = db.get_db().toeic_listening.find_one({"_id": ObjectId(ref_id)})
            if doc:
                for eq in doc.get("questions", []):
                    if str(eq.get("id", "")) == str(qid):
                        wrong_entries.append({
                            "question_key": f"l{part}:{ref_id}:{qid}",
                            "source_type":  f"part{part}",
                            "snapshot": {
                                "part":          part,
                                "listening_id":  ref_id,
                                "audio_url":     _media_url("audio", doc.get("audio_file", "")),
                                "transcript":    doc.get("transcript", ""),
                                "question_id":   qid,
                                "stem":          eq.get("stem", ""),
                                "options":       eq.get("options", []),
                                "correct_index": eq.get("correct_index", 0),
                                "explanation":   eq.get("explanation", ""),
                            },
                        })
                        break
    if wrong_entries:
        upsert_wrong_answers(uid_obj, wrong_entries)

    return jsonify({
        "results":   results,
        "correct":   correct_count,
        "total":     len(results),
        "score_pct": round(correct_count / len(results) * 100) if results else 0,
    }), 200
