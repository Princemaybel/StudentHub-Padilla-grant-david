"""Main Flask application entry point for StudentHub."""

from flask import Flask, jsonify, request
from config import Config
from middleware.permissions import csrf_protect, generate_csrf_token
from routes.auth import auth_api_bp, auth_pages_bp
from routes.courses import courses_bp
from routes.dashboard import dashboard_api_bp, dashboard_pages_bp
from routes.enrollments import enrollments_bp
from routes.notifications import notifications_bp
from routes.reports import reports_bp
from routes.students import students_bp
from routes.users import users_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Register blueprints
    app.register_blueprint(auth_pages_bp)
    app.register_blueprint(auth_api_bp)
    app.register_blueprint(dashboard_pages_bp)
    app.register_blueprint(dashboard_api_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(enrollments_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(users_bp)

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": generate_csrf_token}

    @app.before_request
    def check_csrf():
        return csrf_protect()

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return jsonify({"error": "Page not found."}), 404

    @app.errorhandler(500)
    def internal_error(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return jsonify({"error": "An unexpected error occurred."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=Config.DEBUG)
