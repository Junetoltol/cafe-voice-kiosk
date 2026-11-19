import os
from pathlib import Path

from flask import Flask, abort, jsonify, request
from werkzeug.exceptions import HTTPException

from kiosk.controllers import admin, order, voice
from kiosk.domain.settings import MAX_REQUEST_BYTES, MENU_PHOTO_FOLDER
from kiosk.repository.kiosk import KioskRepository
from kiosk.services.auth import AdminAuth
from kiosk.services.menu import MenuService
from kiosk.services.menu_photos import MenuPhotoStore
from kiosk.services.notification import ChangeLog, OrderEventBus
from kiosk.services.operations import (
    CUSTOMER_ERROR_MESSAGE, BackupService, ErrorLog, OperationsScheduler, log)
from kiosk.services.order import OrderService
from kiosk.services.payment import MockPayment
from kiosk.workers.voice import VoiceProcess


def create_app(database=None, payment=None, voice_process=None, seed_demo=False, start_operations=False,
               seed_file=None):
    """start_operations=True(실제 실행)일 때만 백업 스케줄러를 돌린다. 테스트는 False.
    seed_file: seed_demo일 때 넣을 파일. 테스트는 tests/fixtures/test_seed.sql을 넘겨 시연 메뉴 변경과 분리한다."""
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES  # 너무 큰 업로드는 413
    app.secret_key = os.urandom(32)  # 관리자 세션은 서버 재시작 시 만료
    path = database if database is not None else Path(app.instance_path) / "kiosk.db"
    repository = KioskRepository(Path(path))
    repository.initialize()
    if seed_demo:
        repository.load_demo_seed(seed_file)
    data_dir = Path(path).parent  # 설계서 2.1: kiosk.db와 같은 데이터 폴더에 backup/, logs/
    error_log = ErrorLog(data_dir / "logs")
    error_log.install()
    photo_dir = data_dir / MENU_PHOTO_FOLDER  # C(SCR-11)가 메뉴 사진을 저장할 곳
    backups = BackupService(repository, data_dir / "backup", photo_dir=photo_dir)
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
        backups=backups,
        menu_photo_dir=photo_dir,
        menu_photos=MenuPhotoStore(photo_dir),  # C(SCR-11): save(menu_id, request.files["photo"]) → 파일 이름
    )
    if start_operations:
        app.extensions["operations"] = OperationsScheduler([backups.run_if_due, error_log.prune]).start()

    @app.before_request
    def require_loopback():
        if request.remote_addr != "127.0.0.1":
            abort(403)

    @app.errorhandler(Exception)
    def unexpected_error(error):
        """REL-03: 내부 오류는 로그에만 남기고(MNT-02) 고객에게는 정해진 안내 문구만 보낸다."""
        if isinstance(error, HTTPException):
            return error
        log.error("%s %s (%s) | %s: %s", request.method, request.path, request.endpoint,
                  type(error).__name__, error, exc_info=error)
        if request.path.startswith(("/api/", "/voice/")) or request.is_json:
            return jsonify({"error": CUSTOMER_ERROR_MESSAGE}), 500
        return (f'<!doctype html><meta charset="utf-8"><p style="font-size:32px">{CUSTOMER_ERROR_MESSAGE}</p>'
                '<p style="font-size:32px"><a href="/">처음 화면으로</a></p>'), 500

    for controller in (order.blueprint, voice.blueprint, admin.blueprint):
        app.register_blueprint(controller)
    return app
