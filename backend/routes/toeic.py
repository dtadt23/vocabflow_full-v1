"""
routes/toeic.py - VocabFlow Backend | TOEIC Practice
User-facing APIs cho 4 loai noi dung TOEIC:
  GET  /api/toeic/vocab           - lay tu vung TOEIC (filter: topic, difficulty, part, q)
  POST /api/toeic/vocab/save-deck - luu tu vung vao deck ca nhan
  GET  /api/toeic/part5           - cau hoi Part 5 (Grammar Cloze)
  GET  /api/toeic/part6           - Part 6 (Text Completion)
  GET  /api/toeic/part7           - Part 7 (Reading Comprehension)
  POST /api/toeic/attempt         - ghi nhan ket qua tra loi
  GET  /api/toeic/my-stats        - thong ke luyen tap 30 ngay
"""
from datetime import datetime, timedelta

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db
from routes.error_book import upsert_wrong_answers

toeic_bp = Blueprint("toeic", __name__)

VALID_TOPICS = [
    "business", "office", "finance", "travel", "technology",
    "health", "environment", "education", "law", "marketing",
    "hr", "logistics", "general",
]


# ── Formatters ────────────────────────────────────────────────────────────────

def _fmt_vocab(v):
    return {
        "id":         str(v["_id"]),
        "word":       v.get("word", ""),
        "ipa":        v.get("ipa", ""),
        "type":       v.get("type", ""),
        "meaning":    v.get("meaning", ""),
        "example_en": v.get("example_en", ""),
        "example_vi": v.get("example_vi", ""),
        "difficulty": v.get("difficulty", 1),
        "topics":     v.get("topics", []),
        "parts":      v.get("parts", []),
    }


def _fmt_question(q):
    return {
        "id":            str(q["_id"]),
        "part":          q.get("part", 5),
        "stem":          q.get("stem", ""),
        "options":       q.get("options", []),
        "correct_index": q.get("correct_index", 0),
        "explanation":   q.get("explanation", ""),
        "grammar_point": q.get("grammar_point", ""),
        "difficulty":    q.get("difficulty", 1),
        "topic":         q.get("topic", "general"),
    }


def _fmt_passage(p):
    return {
        "id":         str(p["_id"]),
        "part":       p.get("part", 7),
        "type":       p.get("type", "single"),
        "title":      p.get("title", ""),
        "texts":      p.get("texts", []),
        "questions":  p.get("questions", []),
        "topic":      p.get("topic", "general"),
        "difficulty": p.get("difficulty", 1),
    }


# ── Vocab Bank ────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/vocab", methods=["GET"])
@jwt_required()
def get_toeic_vocab():
    """Lay danh sach tu vung TOEIC co filter va pagination."""
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    part       = request.args.get("part", type=int)
    q          = request.args.get("q", "").strip()
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(50, max(1, request.args.get("per_page", 20, type=int)))

    query = {"is_active": True}
    if topic:
        query["topics"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if part:
        query["parts"] = part
    if q:
        query["$or"] = [
            {"word":    {"$regex": q, "$options": "i"}},
            {"meaning": {"$regex": q, "$options": "i"}},
        ]

    total = db.get_db().toeic_vocab.count_documents(query)
    vocab = list(
        db.get_db().toeic_vocab
        .find(query).sort("word", 1)
        .skip((page - 1) * per_page).limit(per_page)
    )
    return jsonify({
        "vocab":    [_fmt_vocab(v) for v in vocab],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
        "topics":   VALID_TOPICS,
    }), 200


@toeic_bp.route("/api/toeic/vocab/save-deck", methods=["POST"])
@jwt_required()
def save_vocab_to_deck():
    """Luu tu vung TOEIC vao deck ca nhan (tao moi hoac them vao deck hien co)."""
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    vocab_ids = data.get("vocab_ids", [])
    deck_name = (data.get("deck_name") or "TOEIC Vocabulary").strip()
    deck_id   = data.get("deck_id")

    if not vocab_ids:
        return jsonify({"msg": "Danh sach tu trong"}), 400

    oids = [ObjectId(v) for v in vocab_ids if ObjectId.is_valid(v)]
    vocab_docs = list(db.get_db().toeic_vocab.find({"_id": {"$in": oids}, "is_active": True}))
    if not vocab_docs:
        return jsonify({"msg": "Khong tim thay tu vung"}), 404

    words = [{
        "id":      str(v["_id"]),
        "word":    v.get("word", ""),
        "ipa":     v.get("ipa", ""),
        "type":    v.get("type", ""),
        "meaning": v.get("meaning", ""),
        "example": {"en": v.get("example_en", ""), "vi": v.get("example_vi", "")},
    } for v in vocab_docs]

    uid_obj = ObjectId(uid)
    now = datetime.utcnow()

    if deck_id and ObjectId.is_valid(deck_id):
        deck = db.decks_col().find_one({"_id": ObjectId(deck_id), "user_id": uid_obj})
        if not deck:
            return jsonify({"msg": "Khong tim thay deck"}), 404
        existing = {w["word"].lower() for w in deck.get("words", [])}
        new_words = [w for w in words if w["word"].lower() not in existing]
        if new_words:
            db.decks_col().update_one(
                {"_id": ObjectId(deck_id)},
                {"$push": {"words": {"$each": new_words}}, "$set": {"updated_at": now}},
            )
        return jsonify({
            "msg":     f"Da them {len(new_words)} tu vao deck",
            "added":   len(new_words),
            "deck_id": deck_id,
        }), 200
    else:
        result = db.decks_col().insert_one({
            "user_id": uid_obj, "name": deck_name, "words": words,
            "is_public": False, "is_toeic": True, "downloads": 0,
            "share_status": "private", "update_history": [],
            "created_at": now, "updated_at": now,
        })
        return jsonify({
            "msg":     f"Da tao deck '{deck_name}' voi {len(words)} tu",
            "added":   len(words),
            "deck_id": str(result.inserted_id),
        }), 201


# ── Part 5 ─────────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/part5", methods=["GET"])
@jwt_required()
def get_part5_questions():
    """Lay cau hoi Part 5 ngau nhien, co filter theo topic va difficulty."""
    count      = min(40, max(1, request.args.get("count", 10, type=int)))
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    shuffle    = request.args.get("shuffle", "1") != "0"
    set_code   = request.args.get("set", "").strip()

    query = {"part": 5, "is_active": True}
    if topic:
        query["topic"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_questions.count_documents(query)
    if total == 0:
        return jsonify({"questions": [], "total": 0}), 200

    if shuffle and total > count:
        questions = list(db.get_db().toeic_questions.aggregate(
            [{"$match": query}, {"$sample": {"size": count}}]))
    else:
        questions = list(db.get_db().toeic_questions.find(query).limit(count))

    return jsonify({
        "questions": [_fmt_question(q) for q in questions],
        "total":     total,
        "count":     len(questions),
    }), 200


# ── Part 6 ─────────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/part6", methods=["GET"])
@jwt_required()
def get_part6_passages():
    """Lay bai doan van Part 6 ngau nhien."""
    count      = min(4, max(1, request.args.get("count", 1, type=int)))
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    set_code   = request.args.get("set", "").strip()

    query = {"part": 6, "is_active": True}
    if topic:
        query["topic"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_passages.count_documents(query)
    if total == 0:
        return jsonify({"passages": [], "total": 0}), 200

    passages = list(db.get_db().toeic_passages.aggregate(
        [{"$match": query}, {"$sample": {"size": count}}]))
    return jsonify({"passages": [_fmt_passage(p) for p in passages], "total": total}), 200


# ── Part 7 ─────────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/part7", methods=["GET"])
@jwt_required()
def get_part7_passages():
    """Lay bai doc hieu Part 7 (single/double/triple passage)."""
    count      = min(3, max(1, request.args.get("count", 1, type=int)))
    ptype      = request.args.get("type", "").strip()
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    set_code   = request.args.get("set", "").strip()

    query = {"part": 7, "is_active": True}
    if ptype in ("single", "double", "triple"):
        query["type"] = ptype
    if topic:
        query["topic"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if set_code:
        query["set_codes"] = set_code

    total = db.get_db().toeic_passages.count_documents(query)
    if total == 0:
        return jsonify({"passages": [], "total": 0}), 200

    passages = list(db.get_db().toeic_passages.aggregate(
        [{"$match": query}, {"$sample": {"size": count}}]))
    return jsonify({"passages": [_fmt_passage(p) for p in passages], "total": total}), 200


# ── Attempt ───────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/attempt", methods=["POST"])
@jwt_required()
def record_attempt():
    """
    Ghi nhan ket qua tra loi, tra ve dap an dung + giai thich.
    Body: {type, ref_id, answers:[{question_id, selected_index}], time_spent}
    """
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    ptype      = data.get("type", "part5")
    ref_id     = data.get("ref_id")
    answers    = data.get("answers", [])
    time_spent = data.get("time_spent", 0)

    if not answers:
        return jsonify({"msg": "Khong co cau tra loi"}), 400

    now     = datetime.utcnow()
    uid_obj = ObjectId(uid)
    results = []

    for ans in answers:
        qid = ans.get("question_id")
        sel = ans.get("selected_index")
        if sel is None:
            continue

        correct_index = None
        explanation   = ""

        if ptype == "part5" and ObjectId.is_valid(qid or ""):
            q = db.get_db().toeic_questions.find_one({"_id": ObjectId(qid)})
            if q:
                correct_index = q.get("correct_index")
                explanation   = q.get("explanation", "")

        elif ptype in ("part6", "part7") and ref_id and ObjectId.is_valid(ref_id):
            passage = db.get_db().toeic_passages.find_one({"_id": ObjectId(ref_id)})
            if passage:
                for eq in passage.get("questions", []):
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
        "type":       ptype,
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
        if ptype == "part5" and ObjectId.is_valid(qid or ""):
            q = db.get_db().toeic_questions.find_one({"_id": ObjectId(qid)})
            if q:
                wrong_entries.append({
                    "question_key": f"p5:{qid}",
                    "source_type":  "part5",
                    "snapshot": {
                        "part":          5,
                        "stem":          q.get("stem", ""),
                        "options":       q.get("options", []),
                        "correct_index": q.get("correct_index", 0),
                        "explanation":   q.get("explanation", ""),
                        "grammar_point": q.get("grammar_point", ""),
                    },
                })
        elif ptype in ("part6", "part7") and ref_id and ObjectId.is_valid(ref_id):
            passage = db.get_db().toeic_passages.find_one({"_id": ObjectId(ref_id)})
            if passage:
                for eq in passage.get("questions", []):
                    if str(eq.get("id", "")) == str(qid):
                        wrong_entries.append({
                            "question_key": f"{ptype}:{ref_id}:{qid}",
                            "source_type":  ptype,
                            "snapshot": {
                                "part":           passage.get("part", 7),
                                "passage_id":     ref_id,
                                "passage_title":  passage.get("title", ""),
                                "passage_texts":  passage.get("texts", []),
                                "question_id":    qid,
                                "stem":           eq.get("stem", ""),
                                "options":        eq.get("options", []),
                                "correct_index":  eq.get("correct_index", 0),
                                "explanation":    eq.get("explanation", ""),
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


# ── My Stats ──────────────────────────────────────────────────────────────────

@toeic_bp.route("/api/toeic/my-stats", methods=["GET"])
@jwt_required()
def get_my_toeic_stats():
    """Thong ke luyen tap TOEIC cua user trong 30 ngay qua."""
    uid     = get_jwt_identity()
    uid_obj = ObjectId(uid)
    since   = datetime.utcnow() - timedelta(days=30)

    attempts = list(db.get_db().toeic_attempts.find(
        {"user_id": uid_obj, "created_at": {"$gte": since}}))

    by_type = {}
    for a in attempts:
        t = a.get("type", "part5")
        if t not in by_type:
            by_type[t] = {"attempts": 0, "correct": 0, "total": 0}
        by_type[t]["attempts"] += 1
        by_type[t]["correct"]  += a.get("correct", 0)
        by_type[t]["total"]    += a.get("total", 0)

    stats = [{
        "type":     t,
        "attempts": d["attempts"],
        "correct":  d["correct"],
        "total":    d["total"],
        "accuracy": round(d["correct"] / d["total"] * 100, 1) if d["total"] > 0 else 0,
    } for t, d in by_type.items()]

    return jsonify({
        "stats":          stats,
        "total_attempts": len(attempts),
        "since":          since.strftime("%Y-%m-%d"),
    }), 200
