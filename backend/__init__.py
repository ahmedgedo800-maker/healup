"""Healup - تطبيق Flask (الواجهة الخلفية)."""
import os
import secrets

from flask import Flask, jsonify, send_from_directory, request

from . import core, database
from .config import PAGE_ROUTES, INFO_SLUGS
from .routes import ALL_BLUEPRINTS

ROOT = database.ROOT_DIR
FRONTEND = os.path.join(ROOT, "frontend")
PAGES = os.path.join(FRONTEND, "pages")


def create_app(db_path=None, dev_otp=None):
    if db_path:
        database.DB_PATH = db_path
    app = Flask(__name__, static_folder=os.path.join(FRONTEND, "static"), static_url_path="/static")
    key = os.environ.get("HEALUP_SECRET")
    if not key:
        kf = os.path.join(os.path.dirname(database.DB_PATH), "secret.key")
        os.makedirs(os.path.dirname(kf), exist_ok=True)
        if not os.path.exists(kf):
            with open(kf, "w") as f:
                f.write(secrets.token_hex(32))
        key = open(kf).read().strip()
    app.config["SECRET_KEY"] = key
    app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
    app.config["DEV_OTP"] = (os.environ.get("HEALUP_DEV_OTP", "1") == "1") if dev_otp is None else dev_otp

    database.init_db(seed=True)
    app.teardown_appcontext(core.close_db)
    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    def make_view(fname):
        def view():
            resp = send_from_directory(PAGES, fname)
            resp.headers["Cache-Control"] = "no-store"
            return resp
        return view

    for route, fname in PAGE_ROUTES.items():
        app.add_url_rule(route, endpoint=fname, view_func=make_view(fname))

    @app.get("/page/<slug>")
    def info_page(slug):
        if slug not in INFO_SLUGS:
            return send_from_directory(PAGES, "404.html"), 404
        return send_from_directory(PAGES, "info.html")

    @app.errorhandler(404)
    def not_found(_e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "المسار غير موجود"}), 404
        return send_from_directory(PAGES, "404.html"), 404

    @app.errorhandler(405)
    def bad_method(_e):
        return jsonify({"error": "طريقة الطلب غير مسموحة"}), 405

    @app.errorhandler(413)
    def too_big(_e):
        return jsonify({"error": "حجم الملف كبير جداً"}), 413

    @app.errorhandler(500)
    def server_error(_e):
        return jsonify({"error": "حدث خطأ غير متوقع في الخادم"}), 500

    return app


