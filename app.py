"""Main Flask application factory and entry point for Smart Blood Donor Finder."""

import os
from pathlib import Path
from flask import Flask, jsonify, render_template, request, session
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFError, CSRFProtect

from config import Config
from models import Notification, User, db
from routes import ALL_BLUEPRINTS
from services.i18n_service import SUPPORTED_LANGUAGES, get_translations
from services.seed_service import seed_demo_data

csrf = CSRFProtect()
login_manager = LoginManager()


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login_page"
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({"error": "Authentication required."}), 401
        from flask import redirect, url_for
        return redirect(url_for("auth.login_page", next=request.path))

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    @app.context_processor
    def inject_globals():
        lang = request.args.get("lang")
        if lang in SUPPORTED_LANGUAGES:
            session["lang"] = lang
        active_lang = session.get("lang")
        if not active_lang and current_user.is_authenticated:
            active_lang = current_user.preferred_language
        if active_lang not in SUPPORTED_LANGUAGES:
            active_lang = "en"

        unread_count = 0
        if current_user.is_authenticated:
            unread_count = Notification.query.filter_by(
                recipient_user_id=current_user.id,
                is_read=False,
            ).count()

        return {
            "t": get_translations(active_lang),
            "current_lang": active_lang,
            "unread_notifications_count": unread_count,
        }

    @app.errorhandler(CSRFError)
    def csrf_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": f"Security validation failed: {err.description}"}), 400
        return render_template("error.html", code=400, title="Security Check Failed", message=err.description), 400

    @app.errorhandler(403)
    def forbidden_error(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Access denied."}), 403
        return render_template("error.html", code=403, title="Access Denied", message="You do not have permission to access this page."), 403

    @app.errorhandler(404)
    def not_found_error(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("error.html", code=404, title="Page Not Found", message="The requested page could not be found."), 404

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING", False):
            seed_demo_data()

    return app


app = create_app()

if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=debug_mode)
