"""IF-05, FR-S01~S02. 커밋된 주문의 변경 알림 (Observer 패턴).

OrderService가 주문 저장·상태 변경 후 이벤트를 발행하고,
ChangeLog 구독자가 버전을 올린다. 직원 화면은 1초 폴링으로 버전을 비교한다.
"""
import threading


class OrderEventBus:
    def __init__(self):
        self._subscribers = []

    def subscribe(self, subscriber):
        self._subscribers.append(subscriber)

    def publish(self, event, order_id):
        for subscriber in list(self._subscribers):
            subscriber.notify(event, order_id)


class ChangeLog:
    def __init__(self, keep=500):
        self._lock = threading.Lock()
        self.version = 0
        self.events = []
        self.keep = keep

    def notify(self, event, order_id):
        with self._lock:
            self.version += 1
            self.events = (self.events + [{"version": self.version, "event": event,
                                           "order_id": order_id}])[-self.keep:]

    def since(self, version):
        with self._lock:
            return self.version, [e for e in self.events if e["version"] > version]
