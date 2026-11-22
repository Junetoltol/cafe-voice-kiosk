"""SS-4: 관리자 로그인(SCR-10)과 품절 관리(SCR-12). 나머지 관리 화면은 후속 작업."""
import time
from functools import wraps

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from kiosk.domain.settings import ADMIN_IDLE_SECONDS

blueprint = Blueprint("admin", __name__)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        last = session.get("admin_at")
        if not last or time.time() - last > ADMIN_IDLE_SECONDS:  # 5분 무입력 로그아웃
            session.pop("admin_at", None)
            if request.path.startswith("/api/"):
                return jsonify({"error": "다시 로그인해 주세요."}), 401
            return redirect(url_for("admin.login"))
        session["admin_at"] = time.time()
        return view(*args, **kwargs)
    return wrapper


@blueprint.get("/admin/login")
def login():
    return render_template("admin_login.html")


@blueprint.post("/admin/login")
def do_login():  # FR-A01
    ok, message = current_app.extensions["admin_auth"].login(
        (request.get_json(silent=True) or {}).get("pin", ""))
    if not ok:
        return jsonify({"error": message}), 401
    session["admin_at"] = time.time()
    return jsonify({"next": url_for("admin.soldout")})


@blueprint.post("/admin/logout")
def logout():
    session.pop("admin_at", None)
    return jsonify({"next": url_for("order.home")})


@blueprint.get("/admin/soldout")
@login_required
def soldout():  # SCR-12
    return render_template("admin_soldout.html")


@blueprint.post("/api/admin/menu/<int:menu_id>/soldout")
@login_required
def set_soldout(menu_id):  # FR-A06
    flag = bool((request.get_json(silent=True) or {}).get("sold_out"))
    if not current_app.extensions["menu_service"].set_sold_out(menu_id, flag):
        return jsonify({"error": "메뉴를 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


@blueprint.get("/admin/settings")
@login_required
def settings_screen():  # SCR-14
    enabled = current_app.extensions["repository"].get_setting("voice_enabled") == "1"
    return render_template("admin_settings.html", voice_enabled=enabled)


@blueprint.post("/api/admin/pin")
@login_required
def update_pin():  # FR-A11
    """새 PIN을 먼저 검사하고 현재 PIN을 확인한다. 현재 PIN이 틀리면 400(401은 로그인 만료 전용)."""
    body = request.get_json(silent=True) or {}
    current, new1, new2 = (str(body.get(k, "")) for k in ("current_pin", "new_pin", "new_pin_confirm"))
    auth = current_app.extensions["admin_auth"]
    if new1 != new2:
        return jsonify({"error": "새 PIN이 서로 다릅니다."}), 400
    try:
        auth.check_format(new1)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    ok, message = auth.verify(current)
    if not ok:
        return jsonify({"error": message}), 400
    auth.change_pin(new1)
    return jsonify({"ok": True})



@blueprint.post("/api/admin/voice")
@login_required
def update_voice():  # FR-A10
    flag = bool((request.get_json(silent=True) or {}).get("enabled"))
    current_app.extensions["repository"].set_setting("voice_enabled", "1" if flag else "0")
    return jsonify({"ok": True, "voice_enabled": flag})
