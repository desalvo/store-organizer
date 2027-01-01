from __future__ import annotations

import os

from flask import Flask

from .auth import init_auth
from .routes import bp, _seed_local_catalog
from .security import init_security
from .db import init_db
from .metadata import APP_BUILD


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_prefixed_env("SO")

    @app.url_defaults
    def static_build(endpoint, values):
        if endpoint == "static" and values.get("filename", "").endswith((".css", ".js")):
            values.setdefault("v", APP_BUILD)

    app.secret_key = os.getenv("SECRET_KEY", os.getenv("SO_SECRET_KEY", "change-me-in-production"))
    from .plugins import languages
    languages.init_app(app)
    init_security(app)
    init_auth(app)
    from . import devices
    devices.init_app(app)
    from . import warehouses
    warehouses.init_app(app)
    init_db()
    _seed_local_catalog()
    from .operations import ops
    from .label_routes import printing
    from .plugins.workshop import work
    from .plugins.workshop.spatial import spatial
    app.register_blueprint(work)
    app.register_blueprint(spatial)
    app.register_blueprint(printing)
    app.register_blueprint(bp)
    app.register_blueprint(ops)
    return app
