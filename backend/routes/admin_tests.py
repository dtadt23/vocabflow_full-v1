"""
routes/admin_tests.py - VocabFlow | Admin: Mock Test Analytics & Session Management

GET  /api/admin/tests/stats     - overall test statistics
GET  /api/admin/tests           - list all test sessions (paginated)
GET  /api/admin/tests/<sid>     - view a specific session (admin)
DELETE /api/admin/tests/<sid>   - hard-delete a session
"""
from datetime import datetime, timedelta

from bson.objectid import ObjectId
from flask import Blueprint, jsonify, request

import db
from utils import admin_required

admin_tests_bp = Blueprint("admin_tests", __name__)


# ── Stats ──────────────────────────────────────────────────────────────────────

@admin_tests_bp.route("/api/admin/tests/stats", methods=["GET"])
@admin_required()
def admin_test_stats():
    """Overall mock test statistics."""
    col   = db.get_db().test_sessions
    since = datetime.utcnow() - timedelta(days=30)

    total     = col.count_documents({})
    completed = col.count_documents({"status": "completed"})
    active    = col.count_documents({"status": "in_progress"})
    recent    = col.count_documents({"started_at": {"$gte": since}})

    # Average score across completed sessions
    completed_docs = list(col.find(
        {"status": "completed", "score": {"$ne": None}},
        {"score": 1, "type": 1}
    ))

    avg_total = avg_listen = avg_read = 0
    by_type   = {}
    if completed_docs:
        totals  = [d["score"].get("total", 0) for d in completed_docs]
        listens = [d["score"].get("listening_scaled", 0) for d in completed_docs]
        reads   = [d["score"].get("reading_scaled", 0) for d in completed_docs]
        avg_total  = round(sum(totals)  / len(totals), 1)
        avg_listen = round(sum(listens) / len(listens), 1)
        avg_read   = round(sum(reads)   / len(reads), 1)
        for d in completed_docs:
            t = d.get("type", "mini")
            if t not in by_type:
                by_type[t] = 0
            by_type[t] += 1

    # Daily test counts (last 14 days)
    pipeline = [
        {"$match": {"started_at": {"$gte": datetime.utcnow() - timedelta(days=14)}}},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$started_at"}},
            "count": {"$sum": 1},
        }},
        {"$sort": {"_id": 1}},
    ]
    daily = [{"date": d["_id"], "count": d["count"]}
             for d in col.aggregate(pipeline)]

    return jsonify({
        "total":      total,
        "completed":  completed,
        "active":     active,
        "recent_30d": recent,
        "avg_total":  avg_total,
        "avg_listening": avg_listen,
        "avg_reading":   avg_read,
        "by_type":    by_type,
        "daily":      daily,
    }), 200


# ── List ───────────────────────────────────────────────────────────────────────

@admin_tests_bp.route("/api/admin/tests", methods=["GET"])
@admin_required()
def admin_list_tests():
    """List all test sessions with filter + pagination."""
    status    = request.args.get("status")
    test_type = request.args.get("type")
    page      = max(1, request.args.get("page", 1, type=int))
    per_page  = min(50, max(1, request.args.get("per_page", 20, type=int)))

    query = {}
    if status:
        query["status"] = status
    if test_type:
        query["type"] = test_type

    total = db.get_db().test_sessions.count_documents(query)
    items = list(db.get_db().test_sessions.find(
        query, {"questions": 0, "results": 0, "groups": 0}
    ).sort("started_at", -1).skip((page - 1) * per_page).limit(per_page))

    def _fmt(s):
        sc = s.get("score") or {}
        return {
            "id":              str(s["_id"]),
            "user_id":         str(s.get("user_id", "")),
            "type":            s.get("type", "mini"),
            "status":          s.get("status", "in_progress"),
            "total_questions": sc.get("total_questions", 0),
            "total_correct":   sc.get("total_correct", 0),
            "score_total":     sc.get("total", 0),
            "score_listening": sc.get("listening_scaled", 0),
            "score_reading":   sc.get("reading_scaled", 0),
            "time_spent_secs": s.get("time_spent_secs", 0),
            "started_at":  s["started_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("started_at") else None,
            "submitted_at": s["submitted_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("submitted_at") else None,
        }

    return jsonify({
        "items":    [_fmt(s) for s in items],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    }), 200


# ── Get by ID ──────────────────────────────────────────────────────────────────

@admin_tests_bp.route("/api/admin/tests/<string:sid>", methods=["GET"])
@admin_required()
def admin_get_test(sid):
    """View full session details (admin)."""
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400
    s = db.get_db().test_sessions.find_one({"_id": ObjectId(sid)})
    if not s:
        return jsonify({"msg": "Khong tim thay"}), 404

    sc = s.get("score") or {}
    by_part = {}
    for r in (s.get("results") or []):
        p = str(r["part"])
        if p not in by_part:
            by_part[p] = {"correct": 0, "total": 0}
        by_part[p]["total"]   += 1
        by_part[p]["correct"] += 1 if r["is_correct"] else 0
    for v in by_part.values():
        v["accuracy"] = round(v["correct"] / v["total"] * 100, 1) if v["total"] else 0

    return jsonify({
        "id":              str(s["_id"]),
        "user_id":         str(s.get("user_id", "")),
        "type":            s.get("type"),
        "status":          s.get("status"),
        "total_questions": len(s.get("questions", [])),
        "score":           sc,
        "by_part":         by_part,
        "time_spent_secs": s.get("time_spent_secs", 0),
        "started_at":  s["started_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("started_at") else None,
        "submitted_at": s["submitted_at"].strftime("%Y-%m-%dT%H:%M:%S") if s.get("submitted_at") else None,
    }), 200


# ── Delete ─────────────────────────────────────────────────────────────────────

@admin_tests_bp.route("/api/admin/tests/<string:sid>", methods=["DELETE"])
@admin_required()
def admin_delete_test(sid):
    """Hard-delete a test session."""
    if not ObjectId.is_valid(sid):
        return jsonify({"msg": "ID khong hop le"}), 400
    db.get_db().test_sessions.delete_one({"_id": ObjectId(sid)})
    return jsonify({"msg": "Da xoa session"}), 200
