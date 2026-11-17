"""SS-2: 음성 주문(SCR-07~08). 음성과 인식 문장은 저장하지 않는다."""
from concurrent.futures import TimeoutError as FutureTimeout

from flask import Blueprint, current_app, jsonify, render_template, request

from kiosk.services import voice_match

blueprint = Blueprint("voice", __name__)


def _enabled():
    ext = current_app.extensions
    return ext["repository"].get_setting("voice_enabled") == "1" and ext["voice_process"].available()


def _match(text):
    ext = current_app.extensions
    cutoff = float(ext["repository"].get_setting("voice_match_cutoff") or 0.8)
    return {"text": text, **voice_match.match(text, ext["menu_service"].items(), cutoff)}


@blueprint.get("/voice/status")
def status():
    if _enabled():
        return {"available": True, "message": ""}
    return {"available": False, "message": "지금은 터치로 주문해 주세요"}


@blueprint.get("/voice")
def page():  # SCR-07~08
    return render_template("voice.html", available=_enabled())


@blueprint.post("/voice/match")
def match_text():  # FR-V05~V07: 인식 문장(또는 시험용 입력)을 주문 후보로 바꾼다
    return jsonify(_match((request.get_json(silent=True) or {}).get("text", "")))


@blueprint.post("/voice/transcribe")
def transcribe():  # FR-V04, FR-V12
    if not _enabled():
        return jsonify({"error": "지금은 터치로 주문해 주세요", "fallback": True}), 503
    try:
        text = current_app.extensions["voice_process"].transcribe(request.get_data())
    except (FutureTimeout, Exception):
        return jsonify({"error": "음성을 처리하지 못했습니다. 터치로 주문해 주세요.", "fallback": True}), 503
    return jsonify(_match(text))
