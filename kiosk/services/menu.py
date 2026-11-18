from kiosk.domain.menu import build_tree


class MenuService:
    def __init__(self, repository):
        self.repository = repository

    def tree(self):
        r = self.repository
        return build_tree(r.list_categories(), r.list_active_menu(), r.list_option_groups(),
                          r.list_option_items(), r.list_voice_aliases())

    def catalog(self):
        """SCR-02 서버 렌더링용: 카테고리별 판매 메뉴."""
        categories, _ = self.tree()
        return [{"name": c.name, "items": [
            {"id": i.id, "name": i.name, "price": i.price, "is_sold_out": not i.is_available(),
             "description": i.description, "photo_url": i.photo_url}
            for i in c.children]} for c in categories]

    def catalog_json(self):
        """IF-07: 고객 화면이 3초마다 가져가는 메뉴·옵션·품절 정보."""
        categories, _ = self.tree()
        return [c.to_dict() for c in categories]

    def items(self):
        return self.tree()[1]

    def set_sold_out(self, menu_id, sold_out):
        return self.repository.set_menu_sold_out(menu_id, sold_out) > 0
