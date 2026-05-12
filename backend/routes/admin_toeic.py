"""
routes/admin_toeic.py - VocabFlow Backend | Admin TOEIC Content Management
Quan ly toan bo noi dung TOEIC: tu vung, cau hoi Part 5, doan van Part 6/7.

GET    /api/admin/toeic/stats              - tong quan noi dung TOEIC
GET    /api/admin/toeic/vocab              - danh sach tu vung (search, filter, paging)
POST   /api/admin/toeic/vocab              - them tu vung moi
PUT    /api/admin/toeic/vocab/<id>         - sua tu vung
DELETE /api/admin/toeic/vocab/<id>         - xoa tu vung
POST   /api/admin/toeic/vocab/import       - import hang loat tu JSON
GET    /api/admin/toeic/questions          - danh sach cau hoi Part 5
POST   /api/admin/toeic/questions          - them cau hoi Part 5
PUT    /api/admin/toeic/questions/<id>     - sua cau hoi
DELETE /api/admin/toeic/questions/<id>     - xoa cau hoi
POST   /api/admin/toeic/questions/import   - import hang loat cau hoi JSON
GET    /api/admin/toeic/passages           - danh sach doan van Part 6/7
POST   /api/admin/toeic/passages           - them doan van
PUT    /api/admin/toeic/passages/<id>      - sua doan van
DELETE /api/admin/toeic/passages/<id>      - xoa doan van
GET    /api/admin/toeic/attempts           - thong ke luyen tap toan he thong
"""
import uuid
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request

import db
from utils import admin_required

admin_toeic_bp = Blueprint("admin_toeic", __name__)


# ── Stats ─────────────────────────────────────────────────────────────────────

@admin_toeic_bp.route("/api/admin/toeic/stats", methods=["GET"])
@admin_required()
def admin_toeic_stats():
    """Tong quan so luong noi dung TOEIC trong he thong."""
    col = db.get_db()
    return jsonify({
        "vocab": {
            "total":    col.toeic_vocab.count_documents({}),
            "active":   col.toeic_vocab.count_documents({"is_active": True}),
            "inactive": col.toeic_vocab.count_documents({"is_active": False}),
        },
        "questions": {
            "total":  col.toeic_questions.count_documents({}),
            "part5":  col.toeic_questions.count_documents({"part": 5}),
            "active": col.toeic_questions.count_documents({"is_active": True}),
        },
        "passages": {
            "total":  col.toeic_passages.count_documents({}),
            "part6":  col.toeic_passages.count_documents({"part": 6}),
            "part7":  col.toeic_passages.count_documents({"part": 7}),
            "single": col.toeic_passages.count_documents({"part": 7, "type": "single"}),
            "double": col.toeic_passages.count_documents({"part": 7, "type": "double"}),
            "triple": col.toeic_passages.count_documents({"part": 7, "type": "triple"}),
            "active": col.toeic_passages.count_documents({"is_active": True}),
        },
        "attempts": {
            "total":  col.toeic_attempts.count_documents({}),
            "part5":  col.toeic_attempts.count_documents({"type": "part5"}),
            "part6":  col.toeic_attempts.count_documents({"type": "part6"}),
            "part7":  col.toeic_attempts.count_documents({"type": "part7"}),
        },
    }), 200


# ── Vocab Management ──────────────────────────────────────────────────────────

@admin_toeic_bp.route("/api/admin/toeic/vocab", methods=["GET"])
@admin_required()
def admin_get_vocab():
    """Lay danh sach tu vung TOEIC voi search, filter, pagination."""
    q          = request.args.get("q", "").strip()
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    is_active  = request.args.get("is_active")
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(100, max(1, request.args.get("per_page", 30, type=int)))

    query = {}
    if q:
        query["$or"] = [{"word": {"$regex": q, "$options": "i"}},
                        {"meaning": {"$regex": q, "$options": "i"}}]
    if topic:
        query["topics"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if is_active is not None:
        query["is_active"] = is_active.lower() == "true"

    total = db.get_db().toeic_vocab.count_documents(query)
    vocab = list(db.get_db().toeic_vocab.find(query)
                 .sort("word", 1).skip((page - 1) * per_page).limit(per_page))

    return jsonify({
        "vocab": [{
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
            "is_active":  v.get("is_active", True),
            "created_at": v.get("created_at", datetime.utcnow()).strftime("%Y-%m-%d"),
        } for v in vocab],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    }), 200


@admin_toeic_bp.route("/api/admin/toeic/vocab", methods=["POST"])
@admin_required()
def admin_create_vocab():
    """Them mot tu vung TOEIC moi."""
    data = request.get_json() or {}
    word = (data.get("word") or "").strip()
    if not word:
        return jsonify({"msg": "Truong 'word' bat buoc"}), 400

    # Kiem tra trung
    if db.get_db().toeic_vocab.find_one({"word": {"$regex": f"^{word}$", "$options": "i"}}):
        return jsonify({"msg": f"Tu '{word}' da ton tai trong ngan hang"}), 409

    doc = {
        "word":       word,
        "ipa":        (data.get("ipa") or "").strip(),
        "type":       (data.get("type") or "").strip(),
        "meaning":    (data.get("meaning") or "").strip(),
        "example_en": (data.get("example_en") or "").strip(),
        "example_vi": (data.get("example_vi") or "").strip(),
        "difficulty": int(data.get("difficulty", 1)),
        "topics":     data.get("topics", ["general"]),
        "parts":      data.get("parts", [5, 6, 7]),
        "is_active":  True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    result = db.get_db().toeic_vocab.insert_one(doc)
    return jsonify({"msg": f"Da them tu '{word}'", "id": str(result.inserted_id)}), 201


@admin_toeic_bp.route("/api/admin/toeic/vocab/<string:vocab_id>", methods=["PUT"])
@admin_required()
def admin_update_vocab(vocab_id):
    """Cap nhat tu vung TOEIC."""
    if not ObjectId.is_valid(vocab_id):
        return jsonify({"msg": "ID khong hop le"}), 400
    data = request.get_json() or {}
    fields = {}
    for key in ("word", "ipa", "type", "meaning", "example_en", "example_vi"):
        if key in data:
            fields[key] = (data[key] or "").strip()
    if "difficulty" in data:
        fields["difficulty"] = int(data["difficulty"])
    if "topics" in data:
        fields["topics"] = data["topics"]
    if "parts" in data:
        fields["parts"] = data["parts"]
    if "is_active" in data:
        fields["is_active"] = bool(data["is_active"])
    if not fields:
        return jsonify({"msg": "Khong co du lieu cap nhat"}), 400
    fields["updated_at"] = datetime.utcnow()
    result = db.get_db().toeic_vocab.update_one({"_id": ObjectId(vocab_id)}, {"$set": fields})
    if result.matched_count == 0:
        return jsonify({"msg": "Khong tim thay tu vung"}), 404
    return jsonify({"msg": "Cap nhat thanh cong"}), 200


@admin_toeic_bp.route("/api/admin/toeic/vocab/<string:vocab_id>", methods=["GET"])
@admin_required()
def admin_get_vocab_by_id(vocab_id):
    """Lay chi tiet mot tu vung theo ID."""
    if not ObjectId.is_valid(vocab_id):
        return jsonify({"msg": "ID khong hop le"}), 400
    v = db.get_db().toeic_vocab.find_one({"_id": ObjectId(vocab_id)})
    if not v:
        return jsonify({"msg": "Khong tim thay tu vung"}), 404
    return jsonify({"vocab": {
        "id": str(v["_id"]), "word": v.get("word", ""), "ipa": v.get("ipa", ""),
        "type": v.get("type", ""), "meaning": v.get("meaning", ""),
        "example_en": v.get("example_en", ""), "example_vi": v.get("example_vi", ""),
        "difficulty": v.get("difficulty", 1), "topics": v.get("topics", []),
        "parts": v.get("parts", []), "is_active": v.get("is_active", True),
    }}), 200


@admin_toeic_bp.route("/api/admin/toeic/vocab/<string:vocab_id>", methods=["DELETE"])
@admin_required()
def admin_delete_vocab(vocab_id):
    """Xoa mem tu vung (is_active = False) hoac xoa han."""
    if not ObjectId.is_valid(vocab_id):
        return jsonify({"msg": "ID khong hop le"}), 400
    hard = request.args.get("hard", "0") == "1"
    if hard:
        db.get_db().toeic_vocab.delete_one({"_id": ObjectId(vocab_id)})
        return jsonify({"msg": "Da xoa vinh vien"}), 200
    db.get_db().toeic_vocab.update_one(
        {"_id": ObjectId(vocab_id)},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )
    return jsonify({"msg": "Da an tu vung"}), 200


@admin_toeic_bp.route("/api/admin/toeic/vocab/import", methods=["POST"])
@admin_required()
def admin_import_vocab():
    """
    Import hang loat tu vung tu JSON array.
    Body: {"vocab": [{word, ipa, type, meaning, example_en, example_vi, difficulty, topics, parts}]}
    Skip tu da ton tai (kiem tra theo word, case-insensitive).
    """
    data  = request.get_json() or {}
    items = data.get("items") or data.get("vocab", [])
    if not items or not isinstance(items, list):
        return jsonify({"msg": "Truong 'items' phai la array"}), 400

    now = datetime.utcnow()
    # Lay tat ca words hien co de dedup nhanh
    existing = {
        v["word"].lower()
        for v in db.get_db().toeic_vocab.find({}, {"word": 1})
    }

    to_insert = []
    skipped = 0
    for item in items:
        word = (item.get("word") or "").strip()
        if not word or word.lower() in existing:
            skipped += 1
            continue
        to_insert.append({
            "word":       word,
            "ipa":        (item.get("ipa") or "").strip(),
            "type":       (item.get("type") or "").strip(),
            "meaning":    (item.get("meaning") or "").strip(),
            "example_en": (item.get("example_en") or "").strip(),
            "example_vi": (item.get("example_vi") or "").strip(),
            "difficulty": int(item.get("difficulty", 1)),
            "topics":     item.get("topics", ["general"]),
            "parts":      item.get("parts", [5, 6, 7]),
            "is_active":  True,
            "created_at": now,
            "updated_at": now,
        })
        existing.add(word.lower())

    inserted = 0
    if to_insert:
        result = db.get_db().toeic_vocab.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Import xong: {inserted} them moi, {skipped} bo qua (trung lap)",
        "inserted": inserted,
        "skipped":  skipped,
    }), 200


# ── Questions Management (Part 5) ─────────────────────────────────────────────

@admin_toeic_bp.route("/api/admin/toeic/questions", methods=["GET"])
@admin_required()
def admin_get_questions():
    """Lay danh sach cau hoi TOEIC (Part 5)."""
    q          = request.args.get("q", "").strip()
    topic      = request.args.get("topic", "").strip()
    difficulty = request.args.get("difficulty", type=int)
    is_active  = request.args.get("is_active")
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(100, max(1, request.args.get("per_page", 20, type=int)))

    query = {"part": 5}
    if q:
        query["stem"] = {"$regex": q, "$options": "i"}
    if topic:
        query["topic"] = topic
    if difficulty:
        query["difficulty"] = difficulty
    if is_active is not None:
        query["is_active"] = is_active.lower() == "true"

    total = db.get_db().toeic_questions.count_documents(query)
    questions = list(db.get_db().toeic_questions.find(query)
                     .sort("created_at", -1).skip((page - 1) * per_page).limit(per_page))

    return jsonify({
        "questions": [{
            "id":            str(q["_id"]),
            "part":          q.get("part", 5),
            "stem":          q.get("stem", ""),
            "options":       q.get("options", []),
            "correct_index": q.get("correct_index", 0),
            "explanation":   q.get("explanation", ""),
            "grammar_point": q.get("grammar_point", ""),
            "difficulty":    q.get("difficulty", 1),
            "topic":         q.get("topic", "general"),
            "is_active":     q.get("is_active", True),
            "created_at":    q.get("created_at", datetime.utcnow()).strftime("%Y-%m-%d"),
        } for q in questions],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    }), 200


@admin_toeic_bp.route("/api/admin/toeic/questions", methods=["POST"])
@admin_required()
def admin_create_question():
    """Them cau hoi Part 5 moi."""
    data    = request.get_json() or {}
    stem    = (data.get("stem") or "").strip()
    options = data.get("options", [])
    correct = data.get("correct_index")

    if not stem:
        return jsonify({"msg": "Truong 'stem' bat buoc"}), 400
    if len(options) != 4:
        return jsonify({"msg": "Part 5 can dung 4 lua chon (A/B/C/D)"}), 400
    if correct is None or int(correct) not in range(4):
        return jsonify({"msg": "correct_index phai la 0-3"}), 400

    doc = {
        "part":          5,
        "stem":          stem,
        "options":       [str(o).strip() for o in options],
        "correct_index": int(correct),
        "explanation":   (data.get("explanation") or "").strip(),
        "grammar_point": (data.get("grammar_point") or "").strip(),
        "difficulty":    int(data.get("difficulty", 1)),
        "topic":         (data.get("topic") or "general").strip(),
        "is_active":     True,
        "created_at":    datetime.utcnow(),
        "updated_at":    datetime.utcnow(),
    }
    result = db.get_db().toeic_questions.insert_one(doc)
    return jsonify({"msg": "Da them cau hoi", "id": str(result.inserted_id)}), 201


@admin_toeic_bp.route("/api/admin/toeic/questions/<string:qid>", methods=["PUT"])
@admin_required()
def admin_update_question(qid):
    """Chinh sua cau hoi Part 5."""
    if not ObjectId.is_valid(qid):
        return jsonify({"msg": "ID khong hop le"}), 400
    data   = request.get_json() or {}
    fields = {}
    for key in ("stem", "explanation", "grammar_point", "topic"):
        if key in data:
            fields[key] = (data[key] or "").strip()
    if "options" in data and len(data["options"]) == 4:
        fields["options"] = [str(o).strip() for o in data["options"]]
    if "correct_index" in data and int(data["correct_index"]) in range(4):
        fields["correct_index"] = int(data["correct_index"])
    if "difficulty" in data:
        fields["difficulty"] = int(data["difficulty"])
    if "is_active" in data:
        fields["is_active"] = bool(data["is_active"])
    if not fields:
        return jsonify({"msg": "Khong co du lieu cap nhat"}), 400
    fields["updated_at"] = datetime.utcnow()
    result = db.get_db().toeic_questions.update_one({"_id": ObjectId(qid)}, {"$set": fields})
    if result.matched_count == 0:
        return jsonify({"msg": "Khong tim thay cau hoi"}), 404
    return jsonify({"msg": "Cap nhat thanh cong"}), 200


@admin_toeic_bp.route("/api/admin/toeic/questions/<string:qid>", methods=["GET"])
@admin_required()
def admin_get_question_by_id(qid):
    """Lay chi tiet mot cau hoi theo ID."""
    if not ObjectId.is_valid(qid):
        return jsonify({"msg": "ID khong hop le"}), 400
    q = db.get_db().toeic_questions.find_one({"_id": ObjectId(qid)})
    if not q:
        return jsonify({"msg": "Khong tim thay cau hoi"}), 404
    return jsonify({"question": {
        "id": str(q["_id"]), "stem": q.get("stem", ""), "options": q.get("options", []),
        "correct_index": q.get("correct_index", 0), "explanation": q.get("explanation", ""),
        "grammar_point": q.get("grammar_point", ""), "difficulty": q.get("difficulty", 1),
        "topic": q.get("topic", "general"), "is_active": q.get("is_active", True),
    }}), 200


@admin_toeic_bp.route("/api/admin/toeic/questions/<string:qid>", methods=["DELETE"])
@admin_required()
def admin_delete_question(qid):
    """Xoa mem cau hoi (is_active=False) hoac xoa han."""
    if not ObjectId.is_valid(qid):
        return jsonify({"msg": "ID khong hop le"}), 400
    hard = request.args.get("hard", "0") == "1"
    if hard:
        db.get_db().toeic_questions.delete_one({"_id": ObjectId(qid)})
        return jsonify({"msg": "Da xoa cau hoi"}), 200
    db.get_db().toeic_questions.update_one(
        {"_id": ObjectId(qid)},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )
    return jsonify({"msg": "Da an cau hoi"}), 200


@admin_toeic_bp.route("/api/admin/toeic/questions/import", methods=["POST"])
@admin_required()
def admin_import_questions():
    """
    Import hang loat cau hoi Part 5 tu JSON array.
    Body: {"questions": [{stem, options[4], correct_index, explanation, grammar_point, difficulty, topic}]}
    """
    data  = request.get_json() or {}
    items = data.get("items") or data.get("questions", [])
    if not items:
        return jsonify({"msg": "Truong 'items' phai la array"}), 400

    now = datetime.utcnow()
    to_insert = []
    errors = []

    for i, item in enumerate(items):
        stem    = (item.get("stem") or "").strip()
        options = item.get("options", [])
        correct = item.get("correct_index")
        if not stem:
            errors.append(f"Dong {i+1}: thieu stem")
            continue
        if len(options) != 4:
            errors.append(f"Dong {i+1}: can dung 4 options")
            continue
        if correct is None or int(correct) not in range(4):
            errors.append(f"Dong {i+1}: correct_index khong hop le")
            continue
        to_insert.append({
            "part":          5,
            "stem":          stem,
            "options":       [str(o).strip() for o in options],
            "correct_index": int(correct),
            "explanation":   (item.get("explanation") or "").strip(),
            "grammar_point": (item.get("grammar_point") or "").strip(),
            "difficulty":    int(item.get("difficulty", 1)),
            "topic":         (item.get("topic") or "general").strip(),
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        })

    inserted = 0
    if to_insert:
        result = db.get_db().toeic_questions.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Import xong: {inserted} cau hoi da them, {len(errors)} loi",
        "inserted": inserted,
        "errors":   errors[:10],
    }), 200


# ── Passages Management (Part 6 & 7) ─────────────────────────────────────────

@admin_toeic_bp.route("/api/admin/toeic/passages", methods=["GET"])
@admin_required()
def admin_get_passages():
    """Lay danh sach doan van Part 6/7."""
    part       = request.args.get("part", type=int)
    ptype      = request.args.get("type", "").strip()
    topic      = request.args.get("topic", "").strip()
    is_active  = request.args.get("is_active")
    page       = max(1, request.args.get("page", 1, type=int))
    per_page   = min(50, max(1, request.args.get("per_page", 10, type=int)))

    query = {}
    if part in (6, 7):
        query["part"] = part
    if ptype in ("single", "double", "triple"):
        query["type"] = ptype
    if topic:
        query["topic"] = topic
    if is_active is not None:
        query["is_active"] = is_active.lower() == "true"

    total = db.get_db().toeic_passages.count_documents(query)
    passages = list(db.get_db().toeic_passages.find(query)
                    .sort("created_at", -1).skip((page - 1) * per_page).limit(per_page))

    return jsonify({
        "passages": [{
            "id":             str(p["_id"]),
            "part":           p.get("part", 7),
            "type":           p.get("type", "single"),
            "title":          p.get("title", ""),
            "texts":          p.get("texts", []),
            "question_count": len(p.get("questions", [])),
            "topic":          p.get("topic", "general"),
            "difficulty":     p.get("difficulty", 1),
            "is_active":      p.get("is_active", True),
            "created_at":     p.get("created_at", datetime.utcnow()).strftime("%Y-%m-%d"),
        } for p in passages],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    }), 200


@admin_toeic_bp.route("/api/admin/toeic/passages/<string:pid>", methods=["GET"])
@admin_required()
def admin_get_passage_detail(pid):
    """Lay chi tiet mot doan van (ke ca questions)."""
    if not ObjectId.is_valid(pid):
        return jsonify({"msg": "ID khong hop le"}), 400
    p = db.get_db().toeic_passages.find_one({"_id": ObjectId(pid)})
    if not p:
        return jsonify({"msg": "Khong tim thay doan van"}), 404
    return jsonify({
        "id":         str(p["_id"]),
        "part":       p.get("part", 7),
        "type":       p.get("type", "single"),
        "title":      p.get("title", ""),
        "texts":      p.get("texts", []),
        "questions":  p.get("questions", []),
        "topic":      p.get("topic", "general"),
        "difficulty": p.get("difficulty", 1),
        "is_active":  p.get("is_active", True),
    }), 200


@admin_toeic_bp.route("/api/admin/toeic/passages", methods=["POST"])
@admin_required()
def admin_create_passage():
    """
    Them bai doan van Part 6 hoac Part 7.
    Part 6: texts=[1 doan co BLANK], questions=[4 cau hoi tuong ung blank]
    Part 7: texts=[1-3 doan], questions=[2-5 cau hoi]
    """
    data  = request.get_json() or {}
    part  = data.get("part", 7)
    texts = data.get("texts", [])
    questions = data.get("questions", [])

    if part not in (6, 7):
        return jsonify({"msg": "part phai la 6 hoac 7"}), 400
    if not texts:
        return jsonify({"msg": "Phai co it nhat 1 doan van (texts)"}), 400
    if not questions:
        return jsonify({"msg": "Phai co it nhat 1 cau hoi (questions)"}), 400

    # Gan ID cho tung question (dung de mapping khi record attempt)
    for i, q in enumerate(questions):
        if not q.get("id"):
            q["id"] = f"q-{uuid.uuid4().hex[:8]}"

    doc = {
        "part":       int(part),
        "type":       data.get("type", "single"),
        "title":      (data.get("title") or "").strip(),
        "texts":      [str(t).strip() for t in texts],
        "questions":  questions,
        "topic":      (data.get("topic") or "general").strip(),
        "difficulty": int(data.get("difficulty", 1)),
        "is_active":  True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    result = db.get_db().toeic_passages.insert_one(doc)
    return jsonify({"msg": f"Da them bai doan van Part {part}",
                    "id": str(result.inserted_id)}), 201


@admin_toeic_bp.route("/api/admin/toeic/passages/<string:pid>", methods=["PUT"])
@admin_required()
def admin_update_passage(pid):
    """Cap nhat bai doan van."""
    if not ObjectId.is_valid(pid):
        return jsonify({"msg": "ID khong hop le"}), 400
    data   = request.get_json() or {}
    fields = {}
    if "title" in data:
        fields["title"] = (data["title"] or "").strip()
    if "texts" in data:
        fields["texts"] = [str(t).strip() for t in data["texts"]]
    if "questions" in data:
        for i, q in enumerate(data["questions"]):
            if not q.get("id"):
                q["id"] = f"q-{uuid.uuid4().hex[:8]}"
        fields["questions"] = data["questions"]
    if "topic" in data:
        fields["topic"] = (data["topic"] or "general").strip()
    if "difficulty" in data:
        fields["difficulty"] = int(data["difficulty"])
    if "type" in data:
        fields["type"] = data["type"]
    if "is_active" in data:
        fields["is_active"] = bool(data["is_active"])
    if not fields:
        return jsonify({"msg": "Khong co du lieu cap nhat"}), 400
    fields["updated_at"] = datetime.utcnow()
    result = db.get_db().toeic_passages.update_one({"_id": ObjectId(pid)}, {"$set": fields})
    if result.matched_count == 0:
        return jsonify({"msg": "Khong tim thay bai doan van"}), 404
    return jsonify({"msg": "Cap nhat thanh cong"}), 200


@admin_toeic_bp.route("/api/admin/toeic/passages/<string:pid>", methods=["DELETE"])
@admin_required()
def admin_delete_passage(pid):
    """Xoa mem hoac xoa han bai doan van."""
    if not ObjectId.is_valid(pid):
        return jsonify({"msg": "ID khong hop le"}), 400
    hard = request.args.get("hard", "0") == "1"
    if hard:
        db.get_db().toeic_passages.delete_one({"_id": ObjectId(pid)})
        return jsonify({"msg": "Da xoa vinh vien"}), 200
    db.get_db().toeic_passages.update_one(
        {"_id": ObjectId(pid)},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )
    return jsonify({"msg": "Da an bai doan van"}), 200


# ── Attempts Analytics ────────────────────────────────────────────────────────

@admin_toeic_bp.route("/api/admin/toeic/attempts", methods=["GET"])
@admin_required()
def admin_toeic_attempts():
    """
    Thong ke ket qua luyen tap TOEIC toan he thong.
    Query: days (mac dinh 30)
    """
    from datetime import timedelta
    days  = min(90, max(1, request.args.get("days", 30, type=int)))
    since = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    since = since - timedelta(days=days - 1)

    col = db.get_db()

    # Tong so luot lam bai trong ky
    total_attempts = col.toeic_attempts.count_documents({"created_at": {"$gte": since}})

    # Thong ke theo type (part5/part6/part7)
    by_type = {}
    for t in ("part5", "part6", "part7"):
        docs = list(col.toeic_attempts.find(
            {"type": t, "created_at": {"$gte": since}},
            {"correct": 1, "total": 1}
        ))
        total_q  = sum(d.get("total", 0)   for d in docs)
        correct  = sum(d.get("correct", 0) for d in docs)
        by_type[t] = {
            "attempts":  len(docs),
            "accuracy":  round(correct / total_q * 100, 1) if total_q > 0 else 0,
        }

    # Overall accuracy
    all_docs = list(col.toeic_attempts.find(
        {"created_at": {"$gte": since}}, {"correct": 1, "total": 1}))
    total_q  = sum(d.get("total", 0)   for d in all_docs)
    correct  = sum(d.get("correct", 0) for d in all_docs)
    overall_accuracy = round(correct / total_q * 100, 1) if total_q > 0 else 0

    # Daily breakdown (for chart — returns {date, count})
    daily_pipeline = [
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {
            "_id":   {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
            "count": {"$sum": 1},
        }},
        {"$sort": {"_id": 1}},
    ]
    daily = [{"date": d["_id"], "count": d["count"]}
             for d in col.toeic_attempts.aggregate(daily_pipeline)]

    # Top 5 cau hoi bi sai nhieu nhat (Part 5)
    wrong_pipeline = [
        {"$match": {"type": "part5"}},
        {"$unwind": "$answers"},
        {"$match": {"answers.is_correct": False}},
        {"$group": {"_id": "$answers.question_id", "wrong_count": {"$sum": 1},
                    "total_seen": {"$sum": 1}}},
        {"$sort": {"wrong_count": -1}},
        {"$limit": 5},
    ]
    most_missed = []
    for w in col.toeic_attempts.aggregate(wrong_pipeline):
        qid = w["_id"]
        stem = ""
        grammar_point = ""
        if qid and ObjectId.is_valid(str(qid)):
            q = col.toeic_questions.find_one(
                {"_id": ObjectId(str(qid))}, {"stem": 1, "grammar_point": 1})
            if q:
                stem = q.get("stem", "")
                grammar_point = q.get("grammar_point", "")
        most_missed.append({
            "question_id":   str(qid),
            "stem":          stem,
            "grammar_point": grammar_point,
            "wrong_count":   w["wrong_count"],
            "wrong_rate":    None,
        })

    return jsonify({
        "total_attempts":   total_attempts,
        "overall_accuracy": overall_accuracy,
        "by_type":          by_type,
        "daily":            daily,
        "most_missed":      most_missed,
        "since":            since.strftime("%Y-%m-%d"),
        "days":             days,
    }), 200
