from flask import Blueprint, render_template

blueprint = Blueprint("admin", __name__)


@blueprint.get("/admin/login")
def login():
    return render_template(
        "screen.html", screen="SCR-10", title="관리자 로그인",
        message="PIN 로그인 기능은 준비 중입니다.",
    )
