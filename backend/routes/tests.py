"""
routes/tests.py - VocabFlow | TOEIC Mock Test Engine

POST /api/tests/start              - start new test session (random questions)
GET  /api/tests                    - user's test history
GET  /api/tests/<sid>              - resume session (questions, no correct answers)
PUT  /api/tests/<sid>/answers      - batch-save answers + flagged + time_spent
POST /api/tests/<sid>/submit       - finalize, calculate TOEIC scaled score
GET  /api/tests/<sid>/result       - detailed results (only after submission)
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

tests_bp = Blueprint("tests", __name__)

# ── TOEIC Scaled Score Tables (ETS-approximate) ────────────────────────────────
# Index = raw correct count (0-100). Value = scaled score (5-495).
_L_SCALE = [
     5,  5,  5, 10, 15, 20, 25, 30, 35, 40,   # 0-9
    45, 50, 55, 60, 65, 70, 75, 80, 85, 90,   # 10-19
    95,100,105,110,115,120,125,130,135,140,   # 20-29
   145,150,155,160,162,165,170,175,180,182,   # 30-39
   185,190,195,200,202,205,210,215,220,222,   # 40-49
   225,230,235,237,240,245,248,252,255,258,   # 50-59
   260,263,267,270,275,280,283,287,290,295,   # 60-69
   298,302,305,310,312,315,320,325,330,332,   # 70-79
   335,340,345,350,355,360,370,375,380,385,   # 80-89
   390,395,405,415,420,430,440,450,465,480,495,  # 90-100
]

_R_SCALE = [
     5,  5,  5, 10, 15, 20, 25, 30, 35, 38,   # 0-9
    40, 45, 50, 55, 60, 65, 68, 72, 76, 80,   # 10-19
    85, 88, 92, 95,100,105,110,115,118,122,   # 20-29
   125,128,132,135,138,142,145,148,152,155,   # 30-39
   158,162,165,168,172,175,178,182,185,188,   # 40-49
   192,195,198,202,205,208,212,215,220,225,   # 50-59
   228,232,235,240,245,248,252,255,260,265,   # 60-69
   268,272,275,280,285,290,295,300,305,310,   # 70-79
   315,320,325,330,335,342,350,358,365,375,   # 80-89
   382,390,400,410,420,435,450,460,470,480,495,  # 90-100
]


def _scale_score(correct, total, table):
    """Normalize raw to 100-point scale, then look up scaled TOEIC score."""
    if total == 0:
        return 5
    idx = min(100, max(0, round(correct / total * 100)))
    return table[idx]


# ── Preset test configurations ─────────────────────────────────────────────────
_CONFIGS = {
    "mini": dict(
        p1=6, p2=10, p3_sets=2, p4_sets=2,
        p5=15, p6_passages=2, p7_passages=2,
        time_limit=3600,   # 60 min
    ),
    "full": dict(
        p1=6, p2=25, p3_sets=13, p4_sets=10,
        p5=30, p6_passages=4, p7_passages=6,
        time_limit=7200,   # 120 min
    ),
    "listening": dict(
        p1=6, p2=20, p3_sets=5, p4_sets=4,
        p5=0, p6_passages=0, p7_passages=0,
        time_limit=2700,   # 45 min
    ),
    "reading": dict(
        p1=0, p2=0, p3_sets=0, p4_sets=0,
        p5=30, p6_passages=4, p7_passages=4,
        time_limit=4500,   # 75 min
    ),
}


# ── Question assembly helpers ──────────────────────────────────────────────────

def _sample(col, query, n):
    """Random sample of up to n docs from collection."""
    if n <= 0:
        return []
    total = col.count_documents(query)
    if total == 0:
        return []
    return list(col.aggregate([{"$match": query}, {"$sample": {"size": min(n, total)}}]))


def _build_questions(cfg):
    """
    Assemble a flat question list + group metadata from random DB samples.
    Each question includes correct_index (NOT sent to client during exam).
    Groups hold shared context (audio, passage texts) for P3/4/6/7.
    """
    qnum      = 0
    questions = []
    groups    = []

    def _nxt():
        nonlocal qnum
        qnum += 1
        return qnum

    col_l = db.get_db().toeic_listening
    col_q = db.get_db().toeic_questions
    col_p = db.get_db().toeic_passages

    def _audio(fn):
        return f"/api/toeic/audio/{fn}" if fn else ""

    def _image(fn):
        return f"/api/toeic/image/{fn}" if fn else ""

    # ── Part 1 — Photographs ─────────────────────────────────────────────────
    for doc in _sample(col_l, {"part": 1, "is_active": True}, cfg["p1"]):
        n = _nxt()
        questions.append({
            "qnum": n, "part": 1, "section": "listening",
            "doc_id": str(doc["_id"]), "sub_id": None, "group_id": None,
            "audio_url": _audio(doc.get("audio_file")),
            "image_url": _image(doc.get("image_file")),
            "stem": "", "options": doc.get("options", []),
            "correct_index": doc.get("correct_index", 0),
            "explanation": doc.get("explanation", ""),
        })

    # ── Part 2 — Question-Response ────────────────────────────────────────────
    for doc in _sample(col_l, {"part": 2, "is_active": True}, cfg["p2"]):
        n = _nxt()
        questions.append({
            "qnum": n, "part": 2, "section": "listening",
            "doc_id": str(doc["_id"]), "sub_id": None, "group_id": None,
            "audio_url": _audio(doc.get("audio_file")),
            "image_url": "", "stem": "",
            "options": doc.get("options", []),
            "correct_index": doc.get("correct_index", 0),
            "explanation": doc.get("explanation", ""),
        })

    # ── Part 3 — Conversations ────────────────────────────────────────────────
    for doc in _sample(col_l, {"part": 3, "is_active": True}, cfg["p3_sets"]):
        doc_id    = str(doc["_id"])
        audio_url = _audio(doc.get("audio_file"))
        grp_qnums = []
        for sq in doc.get("questions", []):
            n = _nxt()
            grp_qnums.append(n)
            questions.append({
                "qnum": n, "part": 3, "section": "listening",
                "doc_id": doc_id, "sub_id": sq.get("id"), "group_id": doc_id,
                "audio_url": audio_url, "image_url": "",
                "stem": sq.get("stem", ""),
                "options": sq.get("options", []),
                "correct_index": sq.get("correct_index", 0),
                "explanation": sq.get("explanation", ""),
            })
        if grp_qnums:
            groups.append({
                "group_id": doc_id, "part": 3, "qnums": grp_qnums,
                "audio_url": audio_url, "transcript": doc.get("transcript", ""),
                "texts": [], "title": "",
            })

    # ── Part 4 — Talks ────────────────────────────────────────────────────────
    for doc in _sample(col_l, {"part": 4, "is_active": True}, cfg["p4_sets"]):
        doc_id    = str(doc["_id"])
        audio_url = _audio(doc.get("audio_file"))
        grp_qnums = []
        for sq in doc.get("questions", []):
            n = _nxt()
            grp_qnums.append(n)
            questions.append({
                "qnum": n, "part": 4, "section": "listening",
                "doc_id": doc_id, "sub_id": sq.get("id"), "group_id": doc_id,
                "audio_url": audio_url, "image_url": "",
                "stem": sq.get("stem", ""),
                "options": sq.get("options", []),
                "correct_index": sq.get("correct_index", 0),
                "explanation": sq.get("explanation", ""),
            })
        if grp_qnums:
            groups.append({
                "group_id": doc_id, "part": 4, "qnums": grp_qnums,
                "audio_url": audio_url, "transcript": doc.get("transcript", ""),
                "texts": [], "title": "",
            })

    # ── Part 5 — Grammar Cloze ────────────────────────────────────────────────
    for doc in _sample(col_q, {"part": 5, "is_active": True}, cfg["p5"]):
        n = _nxt()
        questions.append({
            "qnum": n, "part": 5, "section": "reading",
            "doc_id": str(doc["_id"]), "sub_id": None, "group_id": None,
            "audio_url": "", "image_url": "",
            "stem": doc.get("stem", ""),
            "options": doc.get("options", []),
            "correct_index": doc.get("correct_index", 0),
            "explanation": doc.get("explanation", ""),
        })

    # ── Part 6 — Text Completion ──────────────────────────────────────────────
    for doc in _sample(col_p, {"part": 6, "is_active": True}, cfg["p6_passages"]):
        doc_id    = str(doc["_id"])
        grp_qnums = []
        for sq in doc.get("questions", []):
            n = _nxt()
            grp_qnums.append(n)
            questions.append({
                "qnum": n, "part": 6, "section": "reading",
                "doc_id": doc_id, "sub_id": sq.get("id"), "group_id": doc_id,
                "audio_url": "", "image_url": "",
                "stem": sq.get("stem", sq.get("question", "")),
                "options": sq.get("options", []),
                "correct_index": sq.get("correct_index", 0),
                "explanation": sq.get("explanation", ""),
            })
        if grp_qnums:
            groups.append({
                "group_id": doc_id, "part": 6, "qnums": grp_qnums,
                "audio_url": "", "transcript": "",
                "texts": doc.get("texts", []),
                "title": doc.get("title", ""),
            })

    # ── Part 7 — Reading Comprehension ───────────────────────────────────────
    for doc in _sample(col_p, {"part": 7, "is_active": True}, cfg["p7_passages"]):
        doc_id    = str(doc["_id"])
        grp_qnums = []
        for sq in doc.get("questions", []):
            n = _nxt()
            grp_qnums.append(n)
            questions.append({
                "qnum": n, "part": 7, "section": "reading",
                "doc_id": doc_id, "sub_id": sq.get("id"), "group_id": doc_id,
                "audio_url": "", "image_url": "",
                "stem": sq.get("stem", sq.get("question", "")),
                "options": sq.get("options", []),
                "correct_index": sq.get("correct_index", 0),
                "explanation": sq.get("explanation", ""),
            })
        if grp_qnums:
            groups.append({
                "group_id": doc_id, "part": 7, "qnums": grp_qnums,
                "audio_url": "", "transcript": "",
                "texts": doc.get("texts", []),
                "title": doc.get("title", ""),
                "type": doc.get("type", "single"),
            })

    return questions, groups


def _strip_answers(questions):
    """Return question list without correct_index / explanation (for client)."""
    strip = {"correct_index", "explanation"}
    return [{k: v for k, v in q.items() if k not in strip} for q in questions]


def _calculate_score(questions, answers):
    """
    Score all answers against stored correct_index.
    answers: dict {str(qnum): selected_index}
    Returns results list + by_part breakdown + score dict.
    """
    results   = []
    l_correct = l_total = 0
    r_correct = r_total = 0
    by_part   = {}

    for q in questions:
        qn  = q["qnum"]
        sel = answers.get(str(qn))
        if sel is None:
            sel = answers.get(qn)
        sel        = int(sel) if sel is not None else None
        correct    = q["correct_index"]
        is_correct = sel is not None and sel == correct

        if q["section"] == "listening":
            l_total   += 1
            l_correct += 1 if is_correct else 0
        else:
            r_total   += 1
            r_correct += 1 if is_correct else 0

        p = str(q["part"])
        if p not in by_part:
            by_part[p] = {"correct": 0, "total": 0}
        by_part[p]["total"]   += 1
        by_part[p]["correct"] += 1 if is_correct else 0

        results.append({
            "qnum":           qn,
            "part":           q["part"],
            "section":        q["section"],
            "group_id":       q.get("group_id"),
            "selected_index": sel,
            "correct_index":  correct,
            "is_correct":     is_correct,
            "explanation":    q.get("explanation", ""),
        })

    for v in by_part.values():
        v["accuracy"] = round(v["correct"] / v["total"] * 100, 1) if v["total"] else 0

    l_scaled = _scale_score(l_correct, l_total, _L_SCALE) if l_total else 0
    r_scaled = _scale_score(r_correct, r_total, _R_SCALE) if r_total else 0

    return {
        "results": results,
        "by_part": by_part,
        "score": {
            "listening_correct": l_correct,
            "listening_total":   l_total,
            "listening_scaled":  l_scaled,
            "reading_correct":   r_correct,
            "reading_total":     r_total,
            "reading_scaled":    r_scaled,
            "total":             l_scaled + r_scaled,
            "total_correct":     l_correct + r_correct,
            "total_questions":   l_total + r_total,
        },
    }


# ── Endpoints ──────────────────────────────────────────────────────────────────

@tests_bp.route("/api/tests/start", methods=["POST"])
@jwt_required()
def start_test():
    """Create a new test session with randomly sampled questions."""
    uid  = get_jwt_identity()
    data = request.get_json() or {}
    test_type = data.get("type", "mini")

    if test_type not in _CONFIGS:
        return jsonify({"msg": "Loai bai thi khong hop le. Chon: mini/full/listening/reading"}), 400

    cfg = dict(_CONFIGS[test_type])
    # Optional client overrides
    for k in ("p1", "p2", "p3_sets", "p4_sets", "p5", "p6_passages", "p7_passages", "time_limit"):
        if k in data:
            try:
                cfg[k] = int(data[k])
            except (TypeError, ValueError):
                pass

    questions, groups = _build_questions(cfg)
    if not questions:
        return jsonify({"msg": "Chua co du noi dung. Hay them cau hoi vao ngan hang truoc."}), 400

    now = datetime.utcnow()
    doc = {
        "user_id":          ObjectId(uid),
        "type":             test_type,
        "status":           "in_progress",
        "questions":        questions,
        "groups":           groups,
        "answers":          {},
        "flagged":          [],
        "started_at":       now,
        "submitted_at":     None,
        "time_limit_secs":  cfg["time_limit"],
        "time_spent_secs":  0,
        "score":            None,
        "results":          None,
    }
    result = db.get_db().test_sessions.insert_one(doc)
    sid    = str(result.inserted_id)

    return jsonify({
        "session_id":      sid,
        "type":            test_type,
        "total":           len(questions),
        "time_limit_secs": cfg["time_limit"],
        "questions":       _strip_answers(questions),
        "groups":          groups,
        "started_at":      now.isoformat(),
    }), 201


@tests_bp.route("/api/tests", methods=["GET"])
@jwt_required()
def list_tests():
    """User's test history (lightweight — no questions/results)."""
    uid  = get_jwt_identity()
    page = max(1, request.args.get("page", 1, type=int))
    per  = min(20, max(1, request.args.get("per_page", 10, type=int)))

    query = {"user_id": ObjectId(uid)}
    total = db.get_db().test_sessions.count_documents(query)
    items = list(db.get_db().test_sessions.find(
        query, {"questions": 0, "results": 0, "groups": 0}
    ).sort("started_at", -1).skip((page - 1) * per).limit(per))

    def _fmt(s):
        sc = s.get("score") or {}
        return {
            "id":               str(s["_id"]),
            "type":             s.get("type", "mini"),
            "status":           s.get("status", "in_progress"),
            "total_questions":  sc.get("total_questions", 0),
            "total_correct":    sc.get("total_correct", 0),
            "score_listening":  sc.get("listening_scaled", 0),
            "score_reading":    sc.get("reading_scaled", 0),
            "score_total":      sc.get("total", 0),
            "time_spent_secs":  s.get("time_spent_secs", 0),
            "started_at":  s["started_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("started_at") else None,
            "submitted_at": s["submitted_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("submitted_at") else None,
        }

    return jsonify({
        "items": [_fmt(s) for s in items],
        "total": total, "page": page,
        "pages": (total + per - 1) // per,
    }), 200


@tests_bp.route("/api/tests/<string:sid>", methods=["GET"])
@jwt_required()
def get_test(sid):
    """Resume / view in-progress test session (no correct answers exposed)."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400

    s = db.get_db().test_sessions.find_one(
        {"_id": ObjectId(sid), "user_id": ObjectId(uid)})
    if not s:
        return jsonify({"msg": "Khong tim thay"}), 404

    return jsonify({
        "session_id":      str(s["_id"]),
        "type":            s.get("type"),
        "status":          s.get("status"),
        "total":           len(s.get("questions", [])),
        "time_limit_secs": s.get("time_limit_secs", 7200),
        "time_spent_secs": s.get("time_spent_secs", 0),
        "questions":       _strip_answers(s.get("questions", [])),
        "groups":          s.get("groups", []),
        "answers":         s.get("answers", {}),
        "flagged":         s.get("flagged", []),
        "started_at":      s["started_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("started_at") else None,
    }), 200


@tests_bp.route("/api/tests/<string:sid>/answers", methods=["PUT"])
@jwt_required()
def save_answers(sid):
    """Auto-save answers, flagged, time_spent. Body: {answers:{qnum:idx}, flagged:[], time_spent:N}"""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400

    data = request.get_json() or {}
    s    = db.get_db().test_sessions.find_one(
        {"_id": ObjectId(sid), "user_id": ObjectId(uid), "status": "in_progress"})
    if not s:
        return jsonify({"msg": "Session khong ton tai hoac da ket thuc"}), 404

    upd = {}
    if "answers" in data:
        upd["answers"] = {str(k): int(v) for k, v in data["answers"].items()}
    if "flagged" in data:
        upd["flagged"] = [int(x) for x in data["flagged"]]
    if "time_spent" in data:
        upd["time_spent_secs"] = int(data["time_spent"])

    if upd:
        db.get_db().test_sessions.update_one({"_id": ObjectId(sid)}, {"$set": upd})
    return jsonify({"msg": "Da luu"}), 200


@tests_bp.route("/api/tests/<string:sid>/submit", methods=["POST"])
@jwt_required()
def submit_test(sid):
    """Finalize test: merge last answers, calculate TOEIC score, mark completed."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400

    data = request.get_json() or {}
    s    = db.get_db().test_sessions.find_one(
        {"_id": ObjectId(sid), "user_id": ObjectId(uid), "status": "in_progress"})
    if not s:
        return jsonify({"msg": "Session khong ton tai hoac da nop"}), 404

    final_answers = dict(s.get("answers", {}))
    if "answers" in data:
        final_answers.update({str(k): int(v) for k, v in data["answers"].items()})

    time_spent = int(data.get("time_spent", s.get("time_spent_secs", 0)))
    scored     = _calculate_score(s["questions"], final_answers)
    now        = datetime.utcnow()

    db.get_db().test_sessions.update_one(
        {"_id": ObjectId(sid)},
        {"$set": {
            "status":          "completed",
            "answers":         final_answers,
            "flagged":         data.get("flagged", s.get("flagged", [])),
            "time_spent_secs": time_spent,
            "submitted_at":    now,
            "score":           scored["score"],
            "results":         scored["results"],
        }}
    )

    return jsonify({
        "session_id": sid,
        "score":      scored["score"],
        "by_part":    scored["by_part"],
    }), 200


@tests_bp.route("/api/tests/<string:sid>/result", methods=["GET"])
@jwt_required()
def get_result(sid):
    """Detailed results with per-question review. Only available after submission."""
    uid = get_jwt_identity()
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400

    s = db.get_db().test_sessions.find_one(
        {"_id": ObjectId(sid), "user_id": ObjectId(uid)})
    if not s:
        return jsonify({"msg": "Khong tim thay"}), 404
    if s.get("status") != "completed":
        return jsonify({"msg": "Bai thi chua duoc nop"}), 400

    # Enrich results with question content
    q_map    = {q["qnum"]: q for q in s.get("questions", [])}
    enriched = []
    for res in s.get("results", []):
        q = q_map.get(res["qnum"], {})
        enriched.append({
            **res,
            "stem":      q.get("stem", ""),
            "options":   q.get("options", []),
            "audio_url": q.get("audio_url", ""),
            "image_url": q.get("image_url", ""),
        })

    # Rebuild by_part from results
    by_part = {}
    for r in s.get("results", []):
        p = str(r["part"])
        if p not in by_part:
            by_part[p] = {"correct": 0, "total": 0}
        by_part[p]["total"]   += 1
        by_part[p]["correct"] += 1 if r["is_correct"] else 0
    for v in by_part.values():
        v["accuracy"] = round(v["correct"] / v["total"] * 100, 1) if v["total"] else 0

    return jsonify({
        "session_id":      sid,
        "type":            s.get("type"),
        "score":           s.get("score", {}),
        "by_part":         by_part,
        "results":         enriched,
        "groups":          s.get("groups", []),
        "flagged":         s.get("flagged", []),
        "time_spent_secs": s.get("time_spent_secs", 0),
        "submitted_at":    s["submitted_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("submitted_at") else None,
    }), 200
