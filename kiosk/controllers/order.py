from flask import Blueprint, current_app, render_template

blueprint = Blueprint("order", __name__)


@blueprint.get("/")
def home():
    return render_template("home.html")


@blueprint.get("/menu")
def menu():
    catalog = current_app.extensions["menu_service"].catalog()
    return render_template("menu.html", categories=catalog)


@blueprint.get("/staff")
def staff():
    return render_template(
        "screen.html", screen="SCR-09", title="직원 주문 현황",
        message="주문 접수와 상태 변경 기능은 준비 중입니다.",
    )
