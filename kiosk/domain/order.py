"""FR-S03~S04, DB-02. 주문 상태 전이 (State 패턴).

접수 → 준비완료 → 수령완료. 취소는 접수 상태에서만 가능하다.
"""

RECEIVED, READY, PICKED_UP, CANCELLED = "접수", "준비완료", "수령완료", "취소"
MAX_QUANTITY = 9          # FR-C05
MAX_ORDERS_PER_DAY = 999  # FR-C15


class InvalidTransition(Exception):
    pass


class OrderState:
    name = ""

    def advance(self):
        raise InvalidTransition(f"'{self.name}' 주문은 다음 단계로 바꿀 수 없습니다.")

    def cancel(self):
        raise InvalidTransition(f"'{self.name}' 주문은 취소할 수 없습니다.")


class Received(OrderState):
    name = RECEIVED

    def advance(self):
        return Ready()

    def cancel(self):
        return Cancelled()


class Ready(OrderState):
    name = READY

    def advance(self):
        return PickedUp()


class PickedUp(OrderState):
    name = PICKED_UP


class Cancelled(OrderState):
    name = CANCELLED


STATES = {state.name: state for state in (Received, Ready, PickedUp, Cancelled)}


def transition(current, action):
    """action: 'advance' | 'cancel' → 바뀐 상태 이름."""
    if current not in STATES:
        raise InvalidTransition(f"알 수 없는 상태입니다: {current}")
    state = STATES[current]()
    if action == "advance":
        return state.advance().name
    if action == "cancel":
        return state.cancel().name
    raise InvalidTransition(f"알 수 없는 동작입니다: {action}")
