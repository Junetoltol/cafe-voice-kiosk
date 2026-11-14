from pathlib import Path

from flask import Flask, abort, request

from kiosk.controllers import admin, order, voice
from kiosk.repository.kiosk import KioskRepository
from kiosk.services.menu import MenuService


def create_app(database=None):
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    path = database if database is not None else Path(app.instance_path) / "kiosk.db"
    repository = KioskRepository(Path(path))
    repository.initialize()
    app.extensions["menu_service"] = MenuService(repository)

    @app.before_request
    def require_loopback():
        if request.remote_addr != "127.0.0.1":
            abort(403)

    for controller in (order.blueprint, voice.blueprint, admin.blueprint):
        app.register_blueprint(controller)
    return app
