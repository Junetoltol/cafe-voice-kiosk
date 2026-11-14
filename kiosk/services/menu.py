class MenuService:
    def __init__(self, repository):
        self.repository = repository

    def catalog(self):
        categories = {
            row["id"]: {"name": row["name"], "items": []}
            for row in self.repository.list_categories()
        }
        for item in self.repository.list_active_menu():
            categories[item["category_id"]]["items"].append(dict(item))
        return list(categories.values())
