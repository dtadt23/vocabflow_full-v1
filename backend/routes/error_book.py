"""
routes/error_book.py — VocabFlow | Sổ lỗi sai TOEIC

Tự động lưu câu sai khi user làm bài, lên lịch ôn tập theo SM-2.

Endpoints:
  GET    /api/toeic/error-book          - danh sách câu sai (filter: due, source, page)
  GET    /api/toeic/error-book/stats    - thống kê (tổng, due today, theo nguồn)
  POST   /api/toeic/error-book/<key>/review - đánh dấu đã ôn (SM-2 quality 0-5)
  DELETE /api/toeic/error-book/<key>    - xóa khỏi sổ lỗi
"""
from datetime import datetime, timedelta, timezone
from math import ceil

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

error_book_bp = Blueprint("error_book", __name__)


# ── SM-2 ─────────────────────────────────────────────────────────────────────

def _sm2_next(ef: float, interval: int, rep: int, quality: int):
    """
    SM-2 algorithm.
    quality: 0-5  (0-2 = sai hoàn toàn, 3 = đúng nhưng khó, 4 = đúng, 5 = dễ)
    Trả về (new_ef, new_interval, new_rep)
    """
    if quality < 3:
        return max(1.3, ef), 1, 0

    new_ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ef = max(1.3, round(new_ef, 3))

    if rep == 0:
        new_interval = 1
    elif rep == 1:
        new_interval = 6
    else:
        new_interval = ceil(interval * ef)

    return new_ef, new_interval, rep + 1


# ── Public helper (gọi từ toeic.py / listening.py) ───────────────────────────

def upsert_wrong_answers(uid_obj: ObjectId, entries: list[dict]) -> None:
    """
    Upsert danh sách câu sai vào error_book.
    Mỗi entry: {question_key, source_type, snapshot}
    Nếu đã có → tăng wrong_count, reset SM-2 về interval=1.
    Nếu chưa có → tạo mới.
    """
    now = datetime.now(timezone.utc)
    for entry in entries:
        key      = entry["question_key"]
        src_type = entry["source_type"]
        snapshot = entry["snapshot"]

        existing = db.error_book_col().find_one({"user_id": uid_obj, "question_key": key})

        if existing:
            # Sai lại → reset interval về 1, giữ ef
            db.error_book_col().update_one(
                {"_id": existing["_id"]},
                {"$set": {
                    "wrong_count":   existing.get("wrong_count", 1) + 1,
                    "last_wrong_at": now,
                    "next_review":   now + timedelta(days=1),
                    "interval":      1,
                    "rep":           0,
                    "is_mastered":   False,
                    "updated_at":    now,
                }},
            )
        else:
            db.error_book_col().insert_one({
                "user_id":      uid_obj,
                "question_key": key,
                "source_type":  src_type,
                "snapshot":     snapshot,
                "wrong_count":  1,
                "last_wrong_at": now,
                "next_review":  now + timedelta(days=1),
                "interval":     1,
                "ef":           2.5,
                "rep":          0,
                "is_mastered":  False,
                "created_at":   now,
                "updated_at":   now,
            })


def _fmt_entry(e):
    now = datetime.now(timezone.utc)
    nr  = e.get("next_review")
    if nr and nr.tzinfo is None:
        nr = nr.replace(tzinfo=timezone.utc)
    return {
        "id":           str(e["_id"]),
        "question_key": e.get("question_key", ""),
        "source_type":  e.get("source_type", ""),
        "snapshot":     e.get("snapshot", {}),
        "wrong_count":  e.get("wrong_count", 1),
        "last_wrong_at": e["last_wrong_at"].isoformat() if e.get("last_wrong_at") else "",
        "next_review":  nr.isoformat() if nr else "",
        "is_due":       nr is not None and nr <= now,
        "interval":     e.get("interval", 1),
        "ef":           e.get("ef", 2.5),
        "rep":          e.get("rep", 0),
        "is_mastered":  e.get("is_mastered", False),
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@error_book_bp.route("/api/toeic/error-book", methods=["GET"])
@jwt_required()
def list_error_book():
    """Danh sách câu sai. ?due=1 chỉ lấy câu đến hạn ôn hôm nay."""
    uid     = get_jwt_identity()
    uid_obj = ObjectId(uid)
    now     = datetime.now(timezone.utc)

    due        = request.args.get("due") == "1"
    source     = request.args.get("source", "").strip()
    mastered   = request.args.get("mastered") == "1"
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(50, max(1, request.args.get("per_page", 20, type=int)))

    query = {"user_id": uid_obj, "is_mastered": mastered}
    if due:
        query["next_review"] = {"$lte": now}
    if source:
        query["source_type"] = source

    total = db.error_book_col().count_documents(query)
    entries = list(
        db.error_book_col()
        .find(query)
        .sort("next_review", 1)
        .skip((page - 1) * per_page)
        .limit(per_page)
    )

    return jsonify({
        "entries":  [_fmt_entry(e) for e in entries],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    ceil(total / per_page) if total else 0,
    }), 200


@error_book_bp.route("/api/toeic/error-book/stats", methods=["GET"])
@jwt_required()
def error_book_stats():
    """Thống kê sổ lỗi: tổng, due today, theo nguồn."""
    uid     = get_jwt_identity()
    uid_obj = ObjectId(uid)
    now     = datetime.now(timezone.utc)

    total      = db.error_book_col().count_documents({"user_id": uid_obj, "is_mastered": False})
    due_today  = db.error_book_col().count_documents(
        {"user_id": uid_obj, "is_mastered": False, "next_review": {"$lte": now}})
    mastered   = db.error_book_col().count_documents({"user_id": uid_obj, "is_mastered": True})

    pipeline = [
        {"$match": {"user_id": uid_obj, "is_mastered": False}},
        {"$group": {"_id": "$source_type", "count": {"$sum": 1}}},
    ]
    by_source = {r["_id"]: r["count"] for r in db.error_book_col().aggregate(pipeline)}

    return jsonify({
        "total":     total,
        "due_today": due_today,
        "mastered":  mastered,
        "by_source": by_source,
    }), 200


@error_book_bp.route("/api/toeic/error-book/<key>/review", methods=["POST"])
@jwt_required()
def review_entry(key):
    """
    Đánh dấu đã ôn xong.
    Body: {quality: 0-5}
      0-2 = sai hoàn toàn  → lặp lại ngày mai
      3   = đúng nhưng khó → interval tăng chậm
      4   = đúng bình thường
      5   = quá dễ, nhớ rõ → interval tăng nhanh
    """
    uid     = get_jwt_identity()
    uid_obj = ObjectId(uid)
    data    = request.get_json() or {}
    quality = max(0, min(5, int(data.get("quality", 3))))

    entry = db.error_book_col().find_one({"user_id": uid_obj, "question_key": key})
    if not entry:
        return jsonify({"msg": "Không tìm thấy trong sổ lỗi"}), 404

    hen = entry.get("next_review")
    if hen and hen.tzinfo is None:
        hen = hen.replace(tzinfo=timezone.utc)
    if quality >= 3 and entry.get("rep", 0) > 0 and hen and hen > datetime.now(timezone.utc):
        return jsonify({"msg": "Chưa đến hạn, giữ nguyên lịch", "next_review": hen.isoformat(),
                        "interval": entry.get("interval", 1),
                        "is_mastered": entry.get("is_mastered", False)}), 200

    new_ef, new_interval, new_rep = _sm2_next(
        ef=entry.get("ef", 2.5),
        interval=entry.get("interval", 1),
        rep=entry.get("rep", 0),
        quality=quality,
    )
    now         = datetime.now(timezone.utc)
    next_review = now + timedelta(days=new_interval)
    # Sau 5 lần ôn đúng liên tiếp (rep >= 5, interval >= 21 ngày) → đánh dấu thành thạo
    is_mastered = new_rep >= 5 and new_interval >= 21

    db.error_book_col().update_one(
        {"_id": entry["_id"]},
        {"$set": {
            "ef":          new_ef,
            "interval":    new_interval,
            "rep":         new_rep,
            "next_review": next_review,
            "is_mastered": is_mastered,
            "updated_at":  now,
        }},
    )

    return jsonify({
        "msg":         "Đã cập nhật lịch ôn",
        "next_review": next_review.isoformat(),
        "interval":    new_interval,
        "is_mastered": is_mastered,
    }), 200


@error_book_bp.route("/api/toeic/error-book/<key>", methods=["DELETE"])
@jwt_required()
def delete_entry(key):
    """Xóa câu khỏi sổ lỗi (người dùng tự quyết định đã nhớ)."""
    uid     = get_jwt_identity()
    uid_obj = ObjectId(uid)

    result = db.error_book_col().delete_one({"user_id": uid_obj, "question_key": key})
    if result.deleted_count == 0:
        return jsonify({"msg": "Không tìm thấy"}), 404
    return jsonify({"msg": "Đã xóa khỏi sổ lỗi"}), 200
