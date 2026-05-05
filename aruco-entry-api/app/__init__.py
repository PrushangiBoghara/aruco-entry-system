import os
from flask import Flask


def create_app() -> Flask:
    api_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(api_dir)
    client_dir = os.path.join(project_root, "aruco-entry-client")

    app = Flask(
        __name__,
        template_folder=os.path.join(client_dir, "templates"),
        static_folder=os.path.join(client_dir, "static"),
    )

    app.secret_key = os.environ.get("SECRET_KEY", "dev-only-replace-in-production")

    from .routes.auth_routes import bp as auth_bp
    from .routes.dashboard import bp as dashboard_bp
    from .routes.logs import bp as logs_bp
    from .routes.analytics import bp as analytics_bp
    from .routes.reports import bp as reports_bp
    from .routes.assets import bp as assets_bp
    from .routes.health import bp as health_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(logs_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(assets_bp)
    app.register_blueprint(health_bp)

    return app
