"""
routes/library.py — VocabFlow Backend
Thư viện bộ từ công khai: xem và clone về.
"""
from datetime import datetime

from bson.objectid import ObjectId
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

import db

library_bp = Blueprint("library", __name__)


@library_bp.route("/api/library", methods=["GET"])
@jwt_required()
def get_public_library():
    """Lấy danh sách tất cả bộ từ công khai trong thư viện."""
    public_decks = db.decks_col().find({"is_public": True})
    results = []
    for deck in public_decks:
        author = db.users_col().find_one({"_id": deck["user_id"]})
        author_name = author.get("username", "System").split("@")[0] if author else "System"
        results.append({
            "id": str(deck["_id"]),
            "name": deck["name"],
            "word_count": len(deck.get("words", [])),
            "author": author_name,
            "downloads": deck.get("downloads", 0),
            "created_at": deck["created_at"].strftime("%d/%m/%Y"),
        })
    return jsonify(library=results), 200


@library_bp.route("/api/library/clone/<string:deck_id>", methods=["POST"])
@jwt_required()
def clone_deck(deck_id):
    """Clone một bộ từ từ thư viện công khai về tài khoản của mình."""
    current_user_id = get_jwt_identity()
    original_deck = db.decks_col().find_one({"_id": ObjectId(deck_id), "is_public": True})
    if not original_deck:
        return jsonify({"msg": "Bộ từ không tồn tại hoặc chưa được công khai"}), 404

    new_deck = {
        "user_id": ObjectId(current_user_id),
        "name": f"{original_deck['name']} (Copy)",
        "words": original_deck.get("words", []),
        "is_public": False,
        "origin_id": deck_id,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    db.decks_col().insert_one(new_deck)
    db.decks_col().update_one({"_id": ObjectId(deck_id)}, {"$inc": {"downloads": 1}})
    return jsonify({"msg": "Đã tải bộ từ về thành công!"}), 201
