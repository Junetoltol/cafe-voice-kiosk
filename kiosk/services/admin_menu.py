"""SCR-11 관리자 메뉴 관리 서비스 (FR-A02~A05).
입력 검증(이름 비었는지, 가격 범위)과 감사 기록(가격 변경)은 여기서 한다.
저장 자체는 kiosk.repository.kiosk.KioskRepository와 kiosk.services.menu_photos.MenuPhotoStore(둘 다 A 제공)에 맡긴다.

가격 상한은 확인된 사양이 없어 하한(0보다 큰 정수)만 검사한다. 상한이 정해지면 check_price()에 추가하면 된다.
사진 기본 이미지 경로는 domain/menu.py의 실제 로직 확인 전까지 임시값이다.
"""
from datetime import datetime

from flask import current_app

from kiosk.repository.kiosk import DuplicateName, InUse  # noqa: F401  (컨트롤러에서 그대로 잡아 쓴다)
from kiosk.services.menu_photos import InvalidPhoto  # noqa: F401


def _repo():
    return current_app.extensions["repository"]


def _photos():
    return current_app.extensions["menu_photos"]


def _photo_url(photo_path):
    """DC-07: 없으면 기본 이미지, /static/ 시연 그림은 그대로, 올린 사진은 /menu-photos/.
    기본 이미지 경로는 임시값 — domain/menu.py 확인 후 고친다."""
    if not photo_path:
        return "/static/img/menu-default.png"
    if photo_path.startswith("/static/"):
        return photo_path
    return f"/menu-photos/{photo_path}"


def check_name(name):
    if not name or not name.strip():
        raise ValueError("이름을 입력해 주세요.")
    return name.strip()


def check_price(price):
    try:
        value = int(price)
    except (TypeError, ValueError):
        raise ValueError("가격은 숫자로 입력해 주세요.")
    if value <= 0:
        raise ValueError("가격은 0보다 커야 합니다.")
    return value


def check_extra_price(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError("추가 금액은 숫자로 입력해 주세요.")
    if value < 0:
        raise ValueError("추가 금액은 0 이상이어야 합니다.")
    return value


# ---------- 메뉴 ----------
def list_category():
    return [dict(row) for row in _repo().list_categories()]


def list_menu():
    categories = {c["id"]: c["name"] for c in _repo().list_categories()}
    groups_by_menu = {}
    group_items = {}
    for g in _repo().list_option_groups():
        entry = {**dict(g), "items": []}
        groups_by_menu.setdefault(g["menu_id"], []).append(entry)
        group_items[g["id"]] = entry["items"]
    for it in _repo().list_option_items():
        if it["option_group_id"] in group_items:
            group_items[it["option_group_id"]].append(dict(it))
    aliases_by_menu = {}
    for a in _repo().list_voice_aliases():
        aliases_by_menu.setdefault(a["menu_id"], []).append(a["alias"])
    return [
        {**dict(row), "category_name": categories.get(row["category_id"], ""),
         "photo_url": _photo_url(row["photo_path"]),
         "option_groups": groups_by_menu.get(row["id"], []),
         "voice_aliases": aliases_by_menu.get(row["id"], [])}
        for row in _repo().list_all_menu()
    ]


def get_menu(menu_id):
    row = _repo().get_menu(menu_id)
    return {**row, "photo_url": _photo_url(row["photo_path"])} if row else None


def add_menu(category_id, name, price, description=None, photo=None, sort_order=0):
    name = check_name(name)
    price = check_price(price)
    menu_id = _repo().add_menu(category_id, name, price, description=description, sort_order=sort_order)
    if photo:
        try:
            photo_name = _photos().save(menu_id, photo)
        except InvalidPhoto:
            _repo().delete_menu(menu_id)  # 사진이 틀렸으니 방금 만든 메뉴도 되돌린다
            raise
        _repo().update_menu(menu_id, photo_path=photo_name)
    return menu_id


def update_menu(menu_id, photo=None, **fields):
    if "name" in fields:
        fields["name"] = check_name(fields["name"])
    if "price" in fields:
        fields["price"] = check_price(fields["price"])
    name = None
    if photo:
        name = _photos().save(menu_id, photo)  # InvalidPhoto면 그대로 전파, 메뉴는 안 바뀐다
        fields["photo_path"] = name
    before = _repo().update_menu(menu_id, **fields)
    if photo:
        _photos().remove(name if before is None else before["photo_path"])
    if before is None:
        return None
    if "price" in fields and str(fields["price"]) != str(before["price"]):
        _repo().add_admin_log(datetime.now().isoformat(timespec="seconds"), "가격 변경",
                               target_id=menu_id, before=str(before["price"]), after=str(fields["price"]))
    return before


def delete_menu(menu_id):
    before = _repo().get_menu(menu_id)
    deleted = _repo().delete_menu(menu_id)  # InUse는 그대로 전파
    if deleted and before and before.get("photo_path"):
        _photos().remove(before["photo_path"])
    return bool(deleted)


# ---------- 카테고리 ----------
def add_category(name, sort_order=0):
    return _repo().add_category(check_name(name), sort_order)


def update_category(category_id, **fields):
    if "name" in fields:
        fields["name"] = check_name(fields["name"])
    return _repo().update_category(category_id, **fields)


def delete_category(category_id):
    return _repo().delete_category(category_id)  # InUse는 그대로 전파


# ---------- 옵션 그룹 ----------
def add_option_group(menu_id, name, is_required=False, max_select=1):
    return _repo().add_option_group(menu_id, check_name(name), is_required, max_select)


def update_option_group(group_id, **fields):
    if "name" in fields:
        fields["name"] = check_name(fields["name"])
    return _repo().update_option_group(group_id, **fields)


def delete_option_group(group_id):
    return _repo().delete_option_group(group_id)  # InUse는 그대로 전파


# ---------- 옵션 ----------
def add_option_item(group_id, name, extra_price=0, is_default=False):
    return _repo().add_option_item(group_id, check_name(name), check_extra_price(extra_price), is_default)


def update_option_item(item_id, **fields):
    if "name" in fields:
        fields["name"] = check_name(fields["name"])
    if "extra_price" in fields:
        fields["extra_price"] = check_extra_price(fields["extra_price"])
    return _repo().update_option_item(item_id, **fields)


def delete_option_item(item_id):
    return _repo().delete_option_item(item_id)  # InUse는 그대로 전파


# ---------- 음성 별칭 ----------
def set_voice_aliases(menu_id, aliases):
    return _repo().set_voice_aliases(menu_id, aliases)