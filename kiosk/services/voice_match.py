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
LARGE_WORDS = ("큰", "라지", "큰거", "엘")
OPTION_WORDS = {"ICE": ("아이스", "차가운", "시원한", "아이스로"), "HOT": ("따뜻한", "뜨거운", "핫"),
                "L": LARGE_WORDS, "라지": LARGE_WORDS, "샷 추가": ("샷추가", "진하게"), "시럽 추가": ("시럽",)}
IMPLIED = {"아아": "ICE", "핫초코": "HOT"}
ORDER_JOIN = re.compile(r"이랑|랑|하고|그리고|[,，]")
PARTICLE_RE = re.compile(r"^(?:으로|로|은|는|을|를)")
FULFILLMENT_RE = re.compile(
    r"(?:(?:포장|매장)(?:으로|에서)?(?:이요|이에요|이예요|요|할게요|해주세요|부탁해요|주세요)?"
    r"|먹고갈게요|먹고가겠습니다|가져갈게요|가져가겠습니다)"
)


def _compact(text):
    return re.sub(r"[\s.,，。!?！？·]+", "", text)


def _mentions(option, text):
    if option.name in {"S", "L"}:
        # 영문 단어 일부인 L은 크기 지정으로 해석하지 않는다.
        if re.search(rf"(?<![a-z0-9]){option.name}(?![a-z0-9])", text, re.IGNORECASE | re.ASCII):
            return True
    compact = _compact(text)
    words = OPTION_WORDS.get(option.name, ())
    if option.name not in {"S", "L"}:
        words = (option.name, *words)
    return any(_compact(word) in compact for word in words)


def _quantity_after_options(after, menu):
    """현재 메뉴의 옵션 표현을 건너뛰고 수량을 찾는다."""
    words = set()
    for group in menu.children:
        for option in group.children:
            words.add(_compact(option.name))
            words.update(_compact(word) for word in OPTION_WORDS.get(option.name, ()))
    option_pattern = "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))
    remaining = PARTICLE_RE.sub("", ORDER_JOIN.split(after, maxsplit=1)[0], count=1)
    quantity = QTY_RE.match(remaining)
    if option_pattern:
        option_prefix = re.compile(rf"^(?:{option_pattern})(?:으로|로)?", re.IGNORECASE)
        while quantity is None:
            option = option_prefix.match(remaining)
            if option is None:
                break
            remaining = remaining[option.end():]
            quantity = QTY_RE.match(remaining)
    return quantity


def _fuzzy_alias(text, aliases, cutoff, used, option_names):
    """이미 찾은 메뉴 밖의 단어만 원문 위치와 함께 유사 매칭한다."""
    option_words = {_compact(word) for name, words in OPTION_WORDS.items() for word in (name, *words)}
    option_words.update(_compact(name) for name in option_names)
    offset = 0
    for original in re.findall(r"[^\s.,，。!?！？·]+", text):
        start = offset
        offset += len(original)
        word = re.sub(r"(이랑|랑|하고|그리고|주세요|으로|로|은|는|을|를|요)$", "", original)
        end = start + len(word)
        if len(word) < 2 or word in option_words or any(used[start:end]):
            continue
        hit = difflib.get_close_matches(word, aliases, n=1, cutoff=cutoff)
        if hit:
            yield start, end, hit[0]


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
                hits.append((idx, idx + len(alias), alias))
            start = idx + 1
    option_names = {option.name for menu in menu_items.values()
                    for group in menu.children for option in group.children}
    for start, end, alias in _fuzzy_alias(text, list(aliases), cutoff, used, option_names):
        used[start:end] = [True] * (end - start)
        hits.append((start, end, alias))
    hits.sort()

    # 옵션 구간은 원문에서 잘라 L과 ICE 사이의 공백을 보존한다.
    positions = [pos for pos, char in enumerate(text) if _compact(char)] + [len(text)]
    items, excluded = [], []
    prefix = text[:positions[hits[0][0]]] if hits else ""
    for index, (idx, end, alias) in enumerate(hits):
        menu = aliases[alias]
        next_hit = hits[index + 1] if index + 1 < len(hits) else None
        next_start = next_hit[0] if next_hit else len(compact)
        after = compact[end:next_start]
        q = QTY_RE.match(after)
        quantity_match = q or _quantity_after_options(after, menu)
        quantity = 1
        if quantity_match:
            spoken = quantity_match.group(1)
            quantity = int(spoken) if spoken.isdigit() else KOREAN_NUM[spoken]
        option_start = end + (q.end() if q else 0)
        gap = text[positions[option_start - 1] + 1:positions[next_start]]
        suffix, next_prefix = gap, ""
        shared_gap = False
        if next_hit:
            join = ORDER_JOIN.search(gap)
            if join:
                suffix, next_prefix = gap[:join.start()], gap[join.end():]
            else:
                # 구분어가 없으면 양쪽 메뉴에 있는 옵션은 뒤 메뉴의 접두 표현으로 본다.
                next_prefix = gap
                shared_gap = True
        next_options = ({option.name for group in aliases[next_hit[2]].children for option in group.children}
                        if shared_gap else set())
        current_prefix, prefix = prefix, next_prefix
        if not menu.is_available():  # FR-V11
            excluded.append(menu.name)
            continue
        if any(i["menu_id"] == menu.id for i in items) or len(items) >= MAX_ITEMS:
            continue
        option_ids, notes = [], []
        for group in menu.children:
            available = group.available_items()
            picked = next((option for option in available if _mentions(option, current_prefix)), None)
            if picked is None:
                picked = next((option for option in available
                               if option.name not in next_options and _mentions(option, suffix)), None)
            if picked is None:
                picked = next((option for option in available if IMPLIED.get(alias) == option.name), None)
            if picked is None and group.required:  # FR-V07 기본값
                picked = (group.defaults() or [None])[0]
                if picked:
                    notes.append(f"{group.name}: {picked.name}(기본)")
            if picked:
                option_ids.append(picked.id)
        items.append({"menu_id": menu.id, "name": menu.name, "quantity": max(1, min(quantity, 9)),
                      "option_ids": option_ids, "notes": notes})
    # 주문 연결어로 나눈 구간에 메뉴 후보가 하나도 없으면 짧은 누락도 안내한다.
    boundaries = [0, *(join.end() for join in ORDER_JOIN.finditer(text)), len(text)]
    ignored_clauses = set()
    for start, stop in zip(boundaries, boundaries[1:]):
        clause = _compact(ORDER_JOIN.sub("", text[start:stop]))
        if FULFILLMENT_RE.fullmatch(clause):
            ignored_clauses.add((start, stop))
            for index, position in enumerate(positions[:-1]):
                if start <= position < stop:
                    used[index] = True
    leftover = len(compact) - sum(used)
    unmatched_clause = any(
        _compact(text[start:stop])
        and (start, stop) not in ignored_clauses
        and not any(positions[idx] < stop and positions[end - 1] >= start for idx, end, _ in hits)
        for start, stop in zip(boundaries, boundaries[1:])
    )
    return {"items": items, "excluded": excluded,
            "partial": bool(items) and (bool(excluded) or leftover > 12 or unmatched_clause)}  # FR-V13
