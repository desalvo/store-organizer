from __future__ import annotations

import os

from flask import Flask

from .auth import init_auth
from .routes import bp
from .security import init_security
from .db import init_db


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_prefixed_env("SDR")
    app.secret_key = os.getenv("SECRET_KEY", os.getenv("SDR_SECRET_KEY", "change-me-in-production"))
    init_security(app)
    init_auth(app)
    init_db()
    app.register_blueprint(bp)
    return app
