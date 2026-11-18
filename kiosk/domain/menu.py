"""FR-C02~C05, FR-A02~A04. 카테고리 → 메뉴 → 옵션 그룹 → 옵션의 메뉴 트리 (Composite 패턴).

모든 노드는 is_available()과 to_dict()를 같은 방식으로 제공한다.
상위 노드는 자식 노드를 순회해 판매 가능 여부와 화면용 데이터를 만든다.
"""


class MenuNode:
    def __init__(self, node_id, name):
        self.id = node_id
        self.name = name
        self.children = []

    def add(self, child):
        self.children.append(child)
        return child

    def is_available(self):
        return True

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class OptionItem(MenuNode):
    def __init__(self, row):
        super().__init__(row["id"], row["name"])
        self.extra_price = row["extra_price"]
        self.is_default = bool(row["is_default"])
        self.sold_out = bool(row["is_sold_out"])

    def is_available(self):
        return not self.sold_out

    def to_dict(self):
        return {**super().to_dict(), "extra_price": self.extra_price,
                "is_default": self.is_default, "sold_out": self.sold_out}


class OptionGroup(MenuNode):
    def __init__(self, row):
        super().__init__(row["id"], row["name"])
        self.required = bool(row["is_required"])
        self.max_select = row["max_select"]

    def available_items(self):
        return [item for item in self.children if item.is_available()]

    def defaults(self):
        return [item for item in self.available_items() if item.is_default]

    def is_available(self):
        # 필수 그룹은 고를 수 있는 옵션이 하나 이상 있어야 한다.
        return not self.required or bool(self.available_items())

    def to_dict(self):
        return {**super().to_dict(), "required": self.required, "max_select": self.max_select,
                "items": [item.to_dict() for item in self.children]}


DEFAULT_PHOTO_URL = "/static/img/menu/default.svg"  # DC-07: 사진이 없는 메뉴의 기본 이미지
UPLOADED_PHOTO_URL = "/menu-photos/"  # FR-A05: 관리자가 올린 사진(instance/menu_photos)


def photo_url(photo_path):
    """photo_path → 화면에서 쓸 주소.
    - 비어 있음: 기본 이미지
    - /static/으로 시작: 저장소에 들어 있는 시연용 그림(demo_seed.sql) 그대로
    - 그 밖: 관리자가 올린 사진 파일 이름(menu_photos 폴더 기준)"""
    if not photo_path:
        return DEFAULT_PHOTO_URL
    if photo_path.startswith("/static/"):
        return photo_path
    return UPLOADED_PHOTO_URL + photo_path.lstrip("/")


class MenuItem(MenuNode):
    def __init__(self, row, aliases=()):
        super().__init__(row["id"], row["name"])
        self.category_id = row["category_id"]
        self.price = row["price"]
        self.description = row["description"]
        self.photo_path = row["photo_path"] if "photo_path" in row.keys() else None
        self.sold_out = bool(row["is_sold_out"])
        self.aliases = list(aliases)

    @property
    def photo_url(self):
        return photo_url(self.photo_path)

    def is_available(self):
        return not self.sold_out and all(group.is_available() for group in self.children)

    def group(self, group_id):
        return next((g for g in self.children if g.id == group_id), None)

    def to_dict(self):
        return {**super().to_dict(), "category_id": self.category_id, "price": self.price,
                "description": self.description, "photo_url": self.photo_url, "sold_out": not self.is_available(),
                "option_groups": [group.to_dict() for group in self.children]}


class Category(MenuNode):
    def is_available(self):
        return any(item.is_available() for item in self.children)

    def to_dict(self):
        return {**super().to_dict(), "items": [item.to_dict() for item in self.children]}


def build_tree(categories, menus, groups, options, aliases):
    """repository에서 읽은 행으로 트리를 만든다. 반환: (카테고리 목록, {menu_id: MenuItem})."""
    by_alias = {}
    for row in aliases:
        by_alias.setdefault(row["menu_id"], []).append(row["alias"])
    cats = {row["id"]: Category(row["id"], row["name"]) for row in categories}
    items = {}
    for row in menus:
        item = MenuItem(row, by_alias.get(row["id"], ()))
        items[item.id] = item
        cats[row["category_id"]].add(item)
    group_nodes = {}
    for row in groups:
        if row["menu_id"] in items:
            group_nodes[row["id"]] = items[row["menu_id"]].add(OptionGroup(row))
    for row in options:
        if row["option_group_id"] in group_nodes:
            group_nodes[row["option_group_id"]].add(OptionItem(row))
    return list(cats.values()), items
