"""
app.py — VocabFlow Backend Entry Point
File này chỉ làm một việc: tạo app, load config, khởi tạo DB, đăng ký blueprints.
Toàn bộ business logic nằm trong /routes và /services.
"""
import logging
import os
import secrets
from datetime import datetime

from bson.objectid import ObjectId
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager, get_jwt_identity, verify_jwt_in_request

from config import Config
from db import init_db, get_client, get_db, config_col, users_col
from extensions import limiter
from routes import register_blueprints
from utils import admin_required

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# ── App Factory ────────────────────────────────────────────────────────────────

def create_app() -> Flask:
    """Tạo và cấu hình Flask application."""
    Config.validate()

    app = Flask(__name__)

    # Load config
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["JWT_SECRET_KEY"] = Config.JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"]  = Config.JWT_ACCESS_TOKEN_EXPIRES
    app.config["JWT_REFRESH_TOKEN_EXPIRES"] = Config.JWT_REFRESH_TOKEN_EXPIRES
    # Giới hạn kích thước request (file upload) — đọc từ config, mặc định 50MB
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_FILE_UPLOAD_MB * 1024 * 1024

    # Khởi tạo extensions
    jwt = JWTManager(app)

    # Tài khoản bị khóa hoặc bị xóa thì phiên đang mở cũng hết hiệu lực ngay
    @jwt.token_in_blocklist_loader
    def _tai_khoan_khong_con_dung_duoc(_header, payload):
        uid = payload.get("sub", "")
        if not ObjectId.is_valid(uid):
            return True
        user = users_col().find_one({"_id": ObjectId(uid)}, {"status": 1})
        return not user or user.get("status") == "banned"

    @jwt.revoked_token_loader
    def _bao_phien_bi_thu(_header, _payload):
        return jsonify(msg="Tài khoản đã bị khóa hoặc không còn tồn tại"), 401
    limiter.init_app(app)
    allowed_origins = [o.strip() for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:5173,"
        "http://localhost:5000,http://127.0.0.1:5000"
    ).split(",") if o.strip()]
    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

    # Khởi tạo DB (singleton — chỉ tạo một lần)
    init_db(Config.MONGO_URI)

    # Đảm bảo thư mục tồn tại
    os.makedirs(Config.AUDIO_CACHE_DIR, exist_ok=True)
    os.makedirs(Config.AVATAR_DIR, exist_ok=True)
    os.makedirs(Config.TOEIC_AUDIO_DIR, exist_ok=True)
    os.makedirs(Config.TOEIC_IMAGE_DIR, exist_ok=True)

    # Đăng ký tất cả blueprints
    register_blueprints(app)

    # ── Chế độ bảo trì: chặn API của người thường, admin vẫn dùng được ──────────
    @app.before_request
    def block_when_maintenance():
        path = request.path
        if request.method == "OPTIONS" or not path.startswith("/api/"):
            return None
        if path == "/api/login" or path.startswith(("/api/auth/", "/api/admin/")):
            return None
        cfg = config_col().find_one({"key": "maintenance"})
        if not cfg or not cfg.get("maintenance_mode"):
            return None
        try:
            verify_jwt_in_request(optional=True)
            uid = get_jwt_identity()
            user = users_col().find_one({"_id": ObjectId(uid)}) if uid else None
            if user and user.get("role") == "admin":
                return None
        except Exception:
            pass
        return jsonify({
            "msg": cfg.get("maintenance_message") or "Hệ thống đang bảo trì.",
            "eta": cfg.get("maintenance_eta", ""),
            "maintenance": True,
        }), 503

    # ── Frontend static serving ────────────────────────────────────────────────
    FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")

    @app.route("/")
    def serve_index():
        """Phục vụ trang chính VocabFlow (không cần Live Server)."""
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/<path:filename>")
    def serve_frontend(filename):
        """Phục vụ mọi file tĩnh của frontend (JS, CSS, HTML views...)."""
        try:
            return send_from_directory(FRONTEND_DIR, filename)
        except Exception:
            # SPA fallback — trả về index.html cho unknown routes
            return send_from_directory(FRONTEND_DIR, "index.html")

    # ── Utilities ─────────────────────────────────────────────────────────────
    @app.route("/api/test_db")
    @admin_required()
    def test_db_connection():
        """Kiểm tra kết nối DB — chỉ admin, chỉ development."""
        if not Config.DEBUG:
            return jsonify(message="Not available in production."), 403
        try:
            db = get_db()
            db.test_collection.insert_one({"test": "connection"})
            db.test_collection.delete_many({"test": "connection"})
            return jsonify(message="Database connection successful!"), 200
        except Exception as e:
            return jsonify(message=f"Database connection failed: {str(e)}"), 500

    return app


# ── Index Creation ─────────────────────────────────────────────────────────────

def _ensure_indexes(db, ASC) -> None:
    """Tạo tất cả MongoDB indexes. Idempotent — safe gọi nhiều lần."""
    def _try(fn):
        try:
            fn()
        except Exception:
            pass  # Index đã tồn tại hoặc lỗi không nghiêm trọng

    # users
    _try(lambda: db.users.create_index("username", background=True))

    # decks
    _try(lambda: db.decks.create_index("user_id", background=True))
    _try(lambda: db.decks.create_index("is_public", background=True))
    _try(lambda: db.decks.create_index("share_status", background=True))

    # progress
    _try(lambda: db.progress.create_index(
        [("user_id", ASC), ("deck_id", ASC)], background=True))
    _try(lambda: db.progress.create_index(
        [("user_id", ASC), ("status", ASC), ("updated_at", -1)], background=True))

    # chat
    _try(lambda: db.chat_sessions.create_index(
        [("user_id", ASC), ("updated_at", -1)], background=True))
    _try(lambda: db.chat_history.create_index("user_id", unique=True))

    # groups
    _try(lambda: db.groups.create_index("code", unique=True, background=True))
    _try(lambda: db.group_members.create_index("user_id", background=True))
    _try(lambda: db.group_members.create_index(
        [("group_id", ASC), ("user_id", ASC)], unique=True, background=True))
    _try(lambda: db.group_progress.create_index(
        [("group_id", ASC), ("deck_id", ASC), ("user_id", ASC)], background=True))

    # notifications
    _try(lambda: db.user_notifications.create_index(
        [("user_id", ASC), ("read", ASC)], background=True))

    # srs_progress (Phase 0.10)
    _try(lambda: db.srs_progress.create_index(
        [("user_id", ASC), ("word_id", ASC)], unique=True, background=True))

    # toeic_listening (Phase 2)
    _try(lambda: db.toeic_listening.create_index(
        [("part", ASC), ("is_active", ASC)], background=True))
    _try(lambda: db.toeic_listening.create_index(
        [("part", ASC), ("difficulty", ASC)], background=True))
    _try(lambda: db.toeic_listening.create_index("is_active", background=True))

    # test_sessions (Phase 3)
    _try(lambda: db.test_sessions.create_index(
        [("user_id", ASC), ("started_at", -1)], background=True))
    _try(lambda: db.test_sessions.create_index("status", background=True))
    _try(lambda: db.test_sessions.create_index("started_at", background=True))

    # toeic (Phase 1)
    _try(lambda: db.toeic_vocab.create_index("word", unique=True, background=True))
    _try(lambda: db.toeic_vocab.create_index(
        [("topics", ASC), ("difficulty", ASC)], background=True))
    _try(lambda: db.toeic_vocab.create_index("is_active", background=True))
    _try(lambda: db.toeic_questions.create_index(
        [("part", ASC), ("is_active", ASC), ("topic", ASC)], background=True))
    _try(lambda: db.toeic_questions.create_index("set_codes", background=True))
    _try(lambda: db.toeic_passages.create_index(
        [("part", ASC), ("is_active", ASC), ("type", ASC)], background=True))
    _try(lambda: db.toeic_passages.create_index("set_codes", background=True))
    _try(lambda: db.toeic_listening.create_index("set_codes", background=True))
    _try(lambda: db.toeic_attempts.create_index(
        [("user_id", ASC), ("created_at", -1)], background=True))
    _try(lambda: db.toeic_attempts.create_index(
        [("created_at", -1)], background=True))

    # error_book
    _try(lambda: db.error_book.create_index(
        [("user_id", ASC), ("question_key", ASC)], unique=True, background=True))
    _try(lambda: db.error_book.create_index(
        [("user_id", ASC), ("next_review", ASC)], background=True))
    _try(lambda: db.error_book.create_index(
        [("user_id", ASC), ("source_type", ASC)], background=True))

    # toeic_sets (Bộ đề)
    _try(lambda: db.toeic_sets.create_index("code", unique=True, background=True))
    _try(lambda: db.toeic_sets.create_index("is_active", background=True))
    _try(lambda: db.toeic_sets.create_index(
        [("source", ASC), ("year", -1)], background=True))

    logger.info("MongoDB indexes ensured.")


# ── Startup Bootstrap ──────────────────────────────────────────────────────────

def _bootstrap(app: Flask) -> None:
    """
    Khởi tạo dữ liệu mặc định trong DB khi app lần đầu chạy.
    Gồm: admin account, system config, indexes, default voices.
    """
    with app.app_context():
        from db import config_col, voices_col, users_col, groups_col, group_members_col, group_progress_col
        from pymongo import ASCENDING as ASC
        from werkzeug.security import generate_password_hash

        db = get_db()

        # ── Tạo admin mặc định nếu chưa có ─────────────────────────────────
        admin_username = os.getenv("ADMIN_EMAIL", "admin@vocabflow.com")
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if users_col().find_one({"username": admin_username, "role": "admin"}) is None:
            if not admin_password:
                # Không dùng mật khẩu mặc định ghi sẵn trong mã công khai
                admin_password = secrets.token_urlsafe(12)
                logger.warning(f"ADMIN_PASSWORD chưa đặt. Mật khẩu admin tạo ngẫu nhiên: {admin_password}")
            users_col().insert_one({
                "username": admin_username,
                "password": generate_password_hash(admin_password),
                "login_type": "email",
                "role": "admin",
                "status": "active",
                "daily_goal": 5,
                "theme": "light",
                "created_at": datetime.utcnow(),
            })
            logger.info(f"Admin account created: {admin_username}")

        # ── Cấu hình hệ thống mặc định ──────────────────────────────────────
        if not config_col().find_one({"key": "gemini_api_key"}):
            config_col().insert_one({
                "key": "gemini_api_key",
                "value": Config.GEMINI_API_KEY,
                "label": "Google Gemini API Key",
            })
        config_col().update_one({"key": "gemini_model"}, {"$set": {"value": "gemini-2.5-flash"}}, upsert=True)
        config_col().update_one({"key": "xp_per_word"}, {"$set": {"value": 10}}, upsert=True)
        config_col().update_one({"key": "daily_goal_limit"}, {"$set": {"value": 100}}, upsert=True)
        # Seed gemini_api_keys nếu chưa có (dùng cho xoay vòng nhiều key)
        if not config_col().find_one({"key": "gemini_api_keys"}):
            config_col().insert_one({
                "key": "gemini_api_keys",
                "value": Config.GEMINI_API_KEY,
                "label": "Danh sách Gemini API Keys (phân cách bằng dấu phẩy)",
            })
        logger.info("System config initialized.")

        # ── MongoDB Indexes ──────────────────────────────────────────────────
        _ensure_indexes(db, ASC)

        # ── Giọng đọc — upsert toàn bộ danh sách chuẩn ─────────────────────
        # Dùng upsert thay vì chỉ seed 1 lần, để DB cũ tự nhận voice mới.
        # Chỉ chèn name/gender/region khi document chưa tồn tại ($setOnInsert),
        # KHÔNG ghi đè status (admin đã toggle) hay name (admin đã đổi).
        canonical_voices = [
            # ── US ──────────────────────────────────────────────────────────
            {"id": "en-US-AriaNeural",      "name": "Cô Aria (Mỹ - Rõ ràng)",         "gender": "Female", "region": "US", "status": "on"},
            {"id": "en-US-GuyNeural",       "name": "Thầy Guy (Mỹ - Trầm ấm)",        "gender": "Male",   "region": "US", "status": "on"},
            {"id": "en-US-JennyNeural",     "name": "Cô Jenny (Mỹ - Thân thiện)",     "gender": "Female", "region": "US", "status": "on"},
            {"id": "en-US-DavisNeural",     "name": "Thầy Davis (Mỹ - Tự nhiên)",     "gender": "Male",   "region": "US", "status": "on"},
            {"id": "en-US-NancyNeural",     "name": "Cô Nancy (Mỹ - Chuyên nghiệp)", "gender": "Female", "region": "US", "status": "off"},
            {"id": "en-US-TonyNeural",      "name": "Thầy Tony (Mỹ - Năng động)",     "gender": "Male",   "region": "US", "status": "off"},
            # ── UK ──────────────────────────────────────────────────────────
            {"id": "en-GB-SoniaNeural",     "name": "Cô Sonia (Anh - Trang trọng)",   "gender": "Female", "region": "UK", "status": "on"},
            {"id": "en-GB-RyanNeural",      "name": "Thầy Ryan (Anh - Chuyên nghiệp)","gender": "Male",   "region": "UK", "status": "on"},
            {"id": "en-GB-LibbyNeural",     "name": "Cô Libby (Anh - Trẻ trung)",     "gender": "Female", "region": "UK", "status": "off"},
            {"id": "en-GB-OliverNeural",    "name": "Thầy Oliver (Anh - Lịch lãm)",   "gender": "Male",   "region": "UK", "status": "off"},
            # ── AU ──────────────────────────────────────────────────────────
            {"id": "en-AU-NatashaNeural",   "name": "Cô Natasha (Úc - Năng động)",    "gender": "Female", "region": "AU", "status": "on"},
            {"id": "en-AU-WilliamNeural",   "name": "Thầy William (Úc - Điềm tĩnh)",  "gender": "Male",   "region": "AU", "status": "off"},
        ]
        from pymongo import UpdateOne as _UpdateOne
        ops = []
        for v in canonical_voices:
            ops.append(_UpdateOne(
                {"id": v["id"]},
                {
                    "$setOnInsert": {
                        "name":   v["name"],
                        "gender": v["gender"],
                        "region": v["region"],
                        "status": v["status"],
                    }
                },
                upsert=True,
            ))
        if ops:
            voices_col().bulk_write(ops, ordered=False)
        logger.info("Voices upserted (canonical list).")


# ── Main ───────────────────────────────────────────────────────────────────────

app = create_app()

# Bootstrap luôn chạy khi module được load — idempotent (safe gọi nhiều lần).
# Không giới hạn DEBUG để production cũng được seed admin + indexes đúng cách.
_bootstrap(app)

if __name__ == "__main__":
    # Kiểm tra kết nối DB
    try:
        get_client().admin.command("ismaster")
        logger.info("Successfully connected to MongoDB!")
    except Exception as e:
        logger.error(f"Could not connect to MongoDB: {e}")
        exit(1)

    port = Config.PORT
    print("\n" + "=" * 55)
    print("  VocabFlow Backend - dang chay...")
    print(f"  Giao dien nguoi dung : http://127.0.0.1:{port}")
    print(f"  Trang quan tri admin : http://127.0.0.1:{port}/admin")
    print(f"  API Base             : http://127.0.0.1:{port}/api")
    print("=" * 55 + "\n")

    app.run(debug=Config.DEBUG, port=port)