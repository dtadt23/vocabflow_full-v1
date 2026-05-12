"""
db.py — VocabFlow Backend
Singleton MongoDB connection. Mọi file khác phải import từ đây,
KHÔNG được tạo MongoClient mới ở bất kỳ nơi nào khác.
"""
import logging
from pymongo import MongoClient

logger = logging.getLogger(__name__)

# ── Singleton instances ────────────────────────────────────────────────────────
_client: MongoClient = None
_db = None


def init_db(mongo_uri: str) -> None:
    """
    Khởi tạo kết nối MongoDB. Gọi một lần duy nhất khi app khởi động.
    """
    global _client, _db
    if _client is not None:
        return  # Đã khởi tạo rồi, bỏ qua

    _client = MongoClient(mongo_uri)
    _db = _client.vocabflow_user
    logger.info("MongoDB connection initialized successfully.")


def get_db():
    """Trả về database instance. Phải gọi init_db() trước."""
    if _db is None:
        raise RuntimeError("Database chưa được khởi tạo. Hãy gọi init_db() trước.")
    return _db


def get_client() -> MongoClient:
    """Trả về MongoClient instance (dùng khi cần ping/admin)."""
    return _client


# ── Collection accessors ───────────────────────────────────────────────────────
# Dùng function thay vì biến module-level để tránh truy cập trước khi init_db().

def users_col():
    return get_db().users

def decks_col():
    return get_db().decks

def progress_col():
    return get_db().progress

def config_col():
    return get_db().config

def voices_col():
    return get_db().voices

def chat_history_col():
    return get_db().chat_history

def chat_sessions_col():
    return get_db().chat_sessions

def groups_col():
    return get_db().groups

def group_members_col():
    return get_db().group_members

def group_progress_col():
    return get_db().group_progress


# ── TOEIC collections ──────────────────────────────────────────────────────────

def toeic_vocab_col():
    return get_db().toeic_vocab

def toeic_questions_col():
    return get_db().toeic_questions

def toeic_passages_col():
    return get_db().toeic_passages

def toeic_listening_col():
    return get_db().toeic_listening

def toeic_attempts_col():
    return get_db().toeic_attempts

def toeic_sets_col():
    return get_db().toeic_sets

def error_book_col():
    return get_db().error_book
