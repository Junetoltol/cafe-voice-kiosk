"""SS-4: 관리자 로그인(SCR-10)과 품절 관리(SCR-12). 나머지 관리 화면은 후속 작업."""
import time
from functools import wraps

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from kiosk.domain.settings import ADMIN_IDLE_SECONDS

from kiosk.repository.kiosk import DuplicateName, InUse
from kiosk.services import admin_menu
from kiosk.services.menu_photos import InvalidPhoto
from kiosk.services import admin_orders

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



# ---------- SCR-11: 메뉴 관리 ----------
@blueprint.get("/admin/menu")
@login_required
def menu_screen():
    return render_template("admin_menu.html")


@blueprint.get("/api/admin/menu")
@login_required
def menu_list():
    return jsonify({"categories": admin_menu.list_category(), "menu": admin_menu.list_menu()})


@blueprint.post("/api/admin/menu")
@login_required
def menu_create():
    f = request.form
    try:
        menu_id = admin_menu.add_menu(
            f.get("category_id", type=int), f.get("name", ""), f.get("price", ""),
            description=f.get("description") or None, photo=request.files.get("photo"))
    except (ValueError, DuplicateName, InvalidPhoto) as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"ok": True, "id": menu_id})


@blueprint.post("/api/admin/menu/<int:menu_id>")
@login_required
def menu_update(menu_id):
    f = request.form
    fields = {}
    if "category_id" in f: fields["category_id"] = f.get("category_id", type=int)
    if "name" in f: fields["name"] = f.get("name")
    if "description" in f: fields["description"] = f.get("description") or None
    if "price" in f: fields["price"] = f.get("price")
    if "is_active" in f: fields["is_active"] = 1 if f.get("is_active") in ("1", "true", "on") else 0
    if "sort_order" in f: fields["sort_order"] = f.get("sort_order", type=int)
    try:
        before = admin_menu.update_menu(menu_id, photo=request.files.get("photo"), **fields)
    except (ValueError, DuplicateName, InvalidPhoto) as e:
        return jsonify({"error": str(e)}), 400
    if before is None:
        return jsonify({"error": "메뉴를 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


@blueprint.post("/api/admin/menu/<int:menu_id>/delete")
@login_required
def menu_delete(menu_id):
    try:
        ok = admin_menu.delete_menu(menu_id)
    except InUse as e:
        return jsonify({"error": str(e)}), 409
    if not ok:
        return jsonify({"error": "메뉴를 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


# ---------- 카테고리 ----------
@blueprint.post("/api/admin/category")
@login_required
def category_create():
    try:
        new_id = admin_menu.add_category(request.form.get("name", ""),
                                          request.form.get("sort_order", 0, type=int))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"ok": True, "id": new_id})


@blueprint.post("/api/admin/category/<int:category_id>")
@login_required
def category_update(category_id):
    fields = {}
    if "name" in request.form: fields["name"] = request.form.get("name")
    if "sort_order" in request.form: fields["sort_order"] = request.form.get("sort_order", type=int)
    try:
        before = admin_menu.update_category(category_id, **fields)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if before is None:
        return jsonify({"error": "카테고리를 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


@blueprint.post("/api/admin/category/<int:category_id>/delete")
@login_required
def category_delete(category_id):
    try:
        deleted = admin_menu.delete_category(category_id)
    except InUse as e:
        return jsonify({"error": str(e)}), 409
    if not deleted:
        return jsonify({"error": "카테고리를 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


# ---------- 옵션 그룹 ----------
@blueprint.post("/api/admin/menu/<int:menu_id>/option-group")
@login_required
def option_group_create(menu_id):
    f = request.form
    try:
        new_id = admin_menu.add_option_group(
            menu_id, f.get("name", ""),
            is_required=f.get("is_required") in ("1", "true", "on"),
            max_select=f.get("max_select", 1, type=int))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"ok": True, "id": new_id})


@blueprint.post("/api/admin/option-group/<int:group_id>")
@login_required
def option_group_update(group_id):
    f = request.form
    fields = {}
    if "name" in f: fields["name"] = f.get("name")
    if "is_required" in f: fields["is_required"] = 1 if f.get("is_required") in ("1", "true", "on") else 0
    if "max_select" in f: fields["max_select"] = f.get("max_select", type=int)
    try:
        before = admin_menu.update_option_group(group_id, **fields)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if before is None:
        return jsonify({"error": "옵션 그룹을 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


@blueprint.post("/api/admin/option-group/<int:group_id>/delete")
@login_required
def option_group_delete(group_id):
    try:
        deleted = admin_menu.delete_option_group(group_id)
    except InUse as e:
        return jsonify({"error": str(e)}), 409
    if not deleted:
        return jsonify({"error": "옵션 그룹을 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


# ---------- 옵션 ----------
@blueprint.post("/api/admin/option-group/<int:group_id>/option-item")
@login_required
def option_item_create(group_id):
    f = request.form
    try:
        new_id = admin_menu.add_option_item(
            group_id, f.get("name", ""), extra_price=f.get("extra_price", 0, type=int),
            is_default=f.get("is_default") in ("1", "true", "on"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"ok": True, "id": new_id})


@blueprint.post("/api/admin/option-item/<int:item_id>")
@login_required
def option_item_update(item_id):
    f = request.form
    fields = {}
    if "name" in f: fields["name"] = f.get("name")
    if "extra_price" in f: fields["extra_price"] = f.get("extra_price", type=int)
    if "is_default" in f: fields["is_default"] = 1 if f.get("is_default") in ("1", "true", "on") else 0
    if "is_sold_out" in f: fields["is_sold_out"] = 1 if f.get("is_sold_out") in ("1", "true", "on") else 0
    try:
        before = admin_menu.update_option_item(item_id, **fields)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if before is None:
        return jsonify({"error": "옵션을 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


@blueprint.post("/api/admin/option-item/<int:item_id>/delete")
@login_required
def option_item_delete(item_id):
    try:
        deleted = admin_menu.delete_option_item(item_id)
    except InUse as e:
        return jsonify({"error": str(e)}), 409
    if not deleted:
        return jsonify({"error": "옵션을 찾을 수 없습니다."}), 404
    return jsonify({"ok": True})


# ---------- 음성 별칭 ----------
@blueprint.post("/api/admin/menu/<int:menu_id>/voice-aliases")
@login_required
def voice_aliases_update(menu_id):
    aliases = (request.get_json(silent=True) or {}).get("aliases", [])
    cleaned = admin_menu.set_voice_aliases(menu_id, aliases)
    return jsonify({"ok": True, "aliases": cleaned})

@blueprint.post("/api/admin/voice")
@login_required
def update_voice():  # FR-A10
    flag = bool((request.get_json(silent=True) or {}).get("enabled"))
    current_app.extensions["repository"].set_setting("voice_enabled", "1" if flag else "0")
    return jsonify({"ok": True, "voice_enabled": flag})


# ---------- SCR-13: 주문·매출 조회 ----------
@blueprint.get("/admin/sales")
@login_required
def sales_screen():
    return render_template("admin_sales.html")


@blueprint.get("/api/admin/orders")
@login_required
def orders_list():
    start = request.args.get("start", "")
    end = request.args.get("end", "")
    try:
        orders = admin_orders.list_orders(start, end)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"orders": orders})


@blueprint.get("/api/admin/sales")
@login_required
def sales_summary():
    start = request.args.get("start", "")
    end = request.args.get("end", "")
    try:
        summary = admin_orders.sales_summary(start, end)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(summary)