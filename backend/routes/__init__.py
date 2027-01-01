# routes/__init__.py
"""
Đăng ký tất cả Blueprint vào Flask app.
Thêm blueprint mới ở đây mà không cần chạm vào app.py.
"""
from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Import và register tất cả route blueprints."""
    from routes.auth import auth_bp
    from routes.users import users_bp
    from routes.decks import decks_bp
    from routes.progress import progress_bp
    from routes.library import library_bp
    from routes.ai import ai_bp
    from routes.audio import audio_bp
    from routes.stats import stats_bp
    from routes.admin import admin_bp
    from routes.groups import groups_bp
    from routes.srs import srs_bp
    from routes.toeic import toeic_bp
    from routes.admin_toeic import admin_toeic_bp
    from routes.listening import listening_bp
    from routes.admin_listening import admin_listening_bp
    from routes.tests import tests_bp
    from routes.admin_tests import admin_tests_bp
    from routes.admin_ai_toeic import admin_ai_toeic_bp
    from routes.admin_import_toeic import admin_import_toeic_bp
    from routes.admin_sets import admin_sets_bp
    from routes.error_book import error_book_bp
    from routes.bot_nhap import bot_nhap_bp

    blueprints = [
        auth_bp,
        bot_nhap_bp,
        users_bp,
        decks_bp,
        progress_bp,
        library_bp,
        ai_bp,
        audio_bp,
        stats_bp,
        admin_bp,
        groups_bp,
        srs_bp,
        toeic_bp,
        admin_toeic_bp,
        listening_bp,
        admin_listening_bp,
        tests_bp,
        admin_tests_bp,
        admin_ai_toeic_bp,
        admin_import_toeic_bp,
        admin_sets_bp,
        error_book_bp,
    ]

    for bp in blueprints:
        app.register_blueprint(bp)
