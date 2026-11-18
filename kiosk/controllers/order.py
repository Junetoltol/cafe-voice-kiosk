"""SS-1·SS-3: 고객 주문(SCR-01~06)과 직원 주문 처리(SCR-09)."""
from flask import Blueprint, current_app, jsonify, render_template, request, send_from_directory

from kiosk.domain.order import READY, RECEIVED
from kiosk.services.order import OrderError

blueprint = Blueprint("order", __name__)


def svc(name):
    return current_app.extensions[name]


@blueprint.errorhandler(OrderError)
def order_error(error):
    return jsonify({"error": error.message}), error.status


@blueprint.get("/menu-photos/<path:name>")
def menu_photo(name):
    """FR-A05: 관리자가 올린 메뉴 사진(instance/menu_photos). 폴더 밖 경로는 404."""
    return send_from_directory(svc("menu_photo_dir"), name, max_age=300)


@blueprint.get("/")
def home():
    return render_template("home.html", voice_available=svc("voice_process").available()
                           and svc("repository").get_setting("voice_enabled") == "1")


@blueprint.get("/menu")
def menu():
    return render_template("menu.html", categories=svc("menu_service").catalog())


@blueprint.get("/staff")
def staff():
    return render_template("staff.html")


# ---------- API ----------
@blueprint.get("/api/menu")
def api_menu():  # IF-07
    return jsonify({"categories": svc("menu_service").catalog_json()})


@blueprint.post("/api/cart/quote")
def api_quote():  # FR-C06, FR-C14
    lines, total = svc("order_service").quote((request.get_json(silent=True) or {}).get("cart"))
    return jsonify({"lines": lines, "total": total})


@blueprint.post("/api/orders")
def api_place():  # FR-C08~C10
    body = request.get_json(silent=True) or {}
    order = svc("order_service").place(
        body.get("cart"), body.get("order_type"), body.get("payment_method"),
        body.get("request_id"), bool(body.get("voice")), body.get("expected_total"))
    return jsonify({"order_id": order["id"], "order_no": f"{order['order_no']:03d}",
                    "total": order["total_price"]}), 201


@blueprint.get("/api/orders/ready")
def api_ready():  # FR-S05, IF-06
    orders = svc("order_service").today_orders([READY])
    return jsonify({"ready": [f"{o['order_no']:03d}" for o in orders]})


@blueprint.get("/api/staff/orders")
def api_staff_orders():  # FR-S01~S02, IF-05
    version, _ = svc("changes").since(0)
    if request.args.get("since", type=int) == version:
        return jsonify({"version": version, "changed": False})
    orders = svc("order_service").today_orders([RECEIVED, READY])
    for o in orders:
        o["order_no_text"] = f"{o['order_no']:03d}"
    return jsonify({"version": version, "changed": True, "orders": orders})


@blueprint.post("/api/staff/orders/<int:order_id>/status")
def api_change_status(order_id):  # FR-S03~S04
    body = request.get_json(silent=True) or {}
    order = svc("order_service").change_status(order_id, body.get("action"), body.get("reason"))
    return jsonify({"id": order["id"], "status": order["status"]})
