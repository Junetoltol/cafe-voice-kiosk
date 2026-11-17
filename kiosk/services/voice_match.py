"""FR-V05~V07, FR-V11, FR-V13. 인식 문장과 메뉴·옵션·수량 대조.

예) "아이스 아메리카노 두 잔이랑 크로플 하나" → 아메리카노(ICE) 2, 크로플 1
"""
import difflib
import re

MAX_ITEMS = 3  # FR-V06
KOREAN_NUM = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4,
              "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
QTY_RE = re.compile(r"^(\d+|" + "|".join(sorted(KOREAN_NUM, key=len, reverse=True))
                    + r")(?:잔|개|조각|컵|병)?")
# 옵션 이름 → 손님이 말할 법한 표현
OPTION_WORDS = {"ICE": ("아이스", "차가운", "시원한", "아이스로"), "HOT": ("따뜻한", "뜨거운", "핫"),
                "라지": ("큰", "라지", "큰거"), "샷 추가": ("샷추가", "진하게"), "시럽 추가": ("시럽",)}
IMPLIED = {"아아": "ICE"}


def _compact(text):
    return re.sub(r"\s+", "", text)


def _fuzzy_alias(text, aliases, cutoff):
    """정확히 맞는 별칭이 없을 때 띄어쓰기 단위로 비슷한 별칭을 찾는다."""
    found = []
    for word in text.split():
        word = re.sub(r"(이랑|랑|하고|그리고|주세요|요)$", "", word)
        hit = difflib.get_close_matches(word, aliases, n=1, cutoff=cutoff)
        if hit and len(word) >= 2:
            found.append(hit[0])
    return found


def match(text, menu_items, cutoff=0.8):
    """반환: {"items": [...], "excluded": [...], "partial": bool}."""
    compact = _compact(text)
    aliases = {}
    for menu in menu_items.values():
        for alias in {menu.name, *menu.aliases}:
            aliases[_compact(alias)] = menu
    # 긴 별칭부터 찾아야 '바닐라라떼'가 '라떼'로 잡히지 않는다.
    hits, used = [], [False] * len(compact)
    for alias in sorted(aliases, key=len, reverse=True):
        start = 0
        while (idx := compact.find(alias, start)) != -1:
            if not any(used[idx:idx + len(alias)]):
                used[idx:idx + len(alias)] = [True] * len(alias)
                hits.append((idx, alias))
            start = idx + 1
    if not hits:
        for alias in _fuzzy_alias(text, list(aliases), cutoff):
            idx = compact.find(_compact(alias))
            hits.append((idx if idx >= 0 else len(compact), _compact(alias)))
    hits.sort()

    items, excluded, prev_end = [], [], 0
    for idx, alias in hits:
        menu = aliases[alias]
        after = compact[idx + len(alias):] if idx < len(compact) else ""
        q = QTY_RE.match(after)
        quantity = (int(q.group(1)) if q.group(1).isdigit() else KOREAN_NUM[q.group(1)]) if q else 1
        # 옵션 표현은 앞 메뉴가 끝난 뒤부터 이 메뉴 앞까지에서만 찾는다(BUG-001).
        window = compact[prev_end:idx]
        prev_end = idx + len(alias) + (q.end() if q else 0)
        if not menu.is_available():  # FR-V11
            excluded.append(menu.name)
            continue
        if any(i["menu_id"] == menu.id for i in items) or len(items) >= MAX_ITEMS:
            continue
        option_ids, notes = [], []
        for group in menu.children:
            picked = None
            for option in group.available_items():
                words = (option.name, *OPTION_WORDS.get(option.name, ()))
                if any(_compact(w) in window for w in words) or IMPLIED.get(alias) == option.name:
                    picked = option
                    break
            if picked is None and group.required:  # FR-V07 기본값
                picked = (group.defaults() or [None])[0]
                if picked:
                    notes.append(f"{group.name}: {picked.name}(기본)")
            if picked:
                option_ids.append(picked.id)
        items.append({"menu_id": menu.id, "name": menu.name, "quantity": min(quantity, 9),
                      "option_ids": option_ids, "notes": notes})
    leftover = len(compact) - sum(used)
    return {"items": items, "excluded": excluded,
            "partial": bool(items) and (bool(excluded) or leftover > 12)}  # FR-V13
