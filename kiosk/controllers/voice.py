from flask import Blueprint

blueprint = Blueprint("voice", __name__)


@blueprint.get("/voice/status")
def status():
    return {"available": False, "message": "지금은 터치로 주문해 주세요"}
