"""
routes/srs.py - VocabFlow Backend
SRS (Spaced Repetition System) progress sync.
Luu trang thai SM-2 cua tung tu len MongoDB thay vi chi localStorage.

API:
  GET  /api/srs/progress       - Lay toan bo SRS data cua user
  PUT  /api/srs/progress       - Luu/cap nhat nhieu tu cung luc (bulk upsert)
  DELETE /api/srs/progress     - Xoa toan bo SRS data (reset)
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

srs_bp = Blueprint("srs", __name__)


@srs_bp.route("/api/srs/progress", methods=["GET"])
@jwt_required()
def get_srs_progress():
    """Lay toan bo SRS progress cua user (dung khi load trang)."""
    uid = get_jwt_identity()
    records = list(db.get_db().srs_progress.find(
        {"user_id": ObjectId(uid)},
        {"_id": 0, "user_id": 0}
    ))
    # Chuyen thanh dict key=word_id de frontend dung nhu localStorage format
    result = {}
    for r in records:
        result[r["word_id"]] = {
            "word":       r.get("word", ""),
            "ipa":        r.get("ipa", ""),
            "meaning":    r.get("meaning", ""),
            "exampleEn":  r.get("exampleEn", ""),
            "deckName":   r.get("deckName", ""),
            "interval":   r.get("interval", 1),
            "ef":         r.get("ef", 2.5),
            "reps":       r.get("reps", 0),
            "learnedDate":  r.get("learnedDate", ""),
            "nextReview":   r.get("nextReview", ""),
            "lastReview":   r.get("lastReview", ""),
        }
    return jsonify({"srs": result}), 200


@srs_bp.route("/api/srs/progress", methods=["PUT"])
@jwt_required()
def save_srs_progress():
    """
    Bulk upsert SRS progress.
    Body: { "words": { word_id: { word, ipa, meaning, interval, ef, reps, ... } } }
    """
    uid = get_jwt_identity()
    data = request.get_json() or {}
    words = data.get("words", {})

    if not words:
        return jsonify({"msg": "Khong co du lieu"}), 400

    now = datetime.utcnow()
    uid_obj = ObjectId(uid)
    col = db.get_db().srs_progress

    # Máy mở lâu vẫn giữ bản cũ: không cho nó ghi đè lần ôn mới hơn từ máy khác
    da_co = {r["word_id"]: r.get("lastReview", "")
             for r in col.find({"user_id": uid_obj}, {"word_id": 1, "lastReview": 1})}
    ops = []
    for word_id, card in words.items():
        if not isinstance(card, dict):
            continue
        if (card.get("lastReview") or "") < (da_co.get(str(word_id)) or ""):
            continue
        ops.append({
            "filter": {"user_id": uid_obj, "word_id": str(word_id)},
            "update": {"$set": {
                "user_id":    uid_obj,
                "word_id":    str(word_id),
                "word":       card.get("word", ""),
                "ipa":        card.get("ipa", ""),
                "meaning":    card.get("meaning", ""),
                "exampleEn":  card.get("exampleEn", ""),
                "deckName":   card.get("deckName", ""),
                "interval":   card.get("interval", 1),
                "ef":         card.get("ef", 2.5),
                "reps":       card.get("reps", 0),
                "learnedDate":  card.get("learnedDate", ""),
                "nextReview":   card.get("nextReview", ""),
                "lastReview":   card.get("lastReview", ""),
                "updated_at": now,
            }},
            "upsert": True,
        })

    if ops:
        from pymongo import UpdateOne
        col.bulk_write([UpdateOne(o["filter"], o["update"], upsert=o["upsert"]) for o in ops])

    return jsonify({"msg": f"Da luu {len(ops)} tu", "count": len(ops)}), 200


@srs_bp.route("/api/srs/progress", methods=["DELETE"])
@jwt_required()
def reset_srs_progress():
    """Xoa toan bo SRS data cua user (dung nut Reset trong Settings)."""
    uid = get_jwt_identity()
    result = db.get_db().srs_progress.delete_many({"user_id": ObjectId(uid)})
    return jsonify({"msg": f"Da xoa {result.deleted_count} ban ghi SRS"}), 200
