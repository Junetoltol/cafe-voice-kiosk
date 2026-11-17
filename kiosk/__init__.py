import os
from pathlib import Path

from flask import Flask, abort, request

from kiosk.controllers import admin, order, voice
from kiosk.repository.kiosk import KioskRepository
from kiosk.services.auth import AdminAuth
from kiosk.services.menu import MenuService
from kiosk.services.notification import ChangeLog, OrderEventBus
from kiosk.services.order import OrderService
from kiosk.services.payment import MockPayment
from kiosk.workers.voice import VoiceProcess


def create_app(database=None, payment=None, voice_process=None, seed_demo=False):
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    app.secret_key = os.urandom(32)  # 관리자 세션은 서버 재시작 시 만료
    path = database if database is not None else Path(app.instance_path) / "kiosk.db"
    repository = KioskRepository(Path(path))
    repository.initialize()
    if seed_demo:
        repository.load_demo_seed()
    menu_service = MenuService(repository)
    bus, changes = OrderEventBus(), ChangeLog()
    bus.subscribe(changes)
    app.extensions.update(
        repository=repository,
        menu_service=menu_service,
        order_service=OrderService(repository, menu_service, payment or MockPayment(), bus),
        changes=changes,
        admin_auth=AdminAuth(repository),
        voice_process=voice_process or VoiceProcess(),
    )

    @app.before_request
    def require_loopback():
        if request.remote_addr != "127.0.0.1":
            abort(403)

    for controller in (order.blueprint, voice.blueprint, admin.blueprint):
        app.register_blueprint(controller)
    return app
