"""FR-A01, SEC: 관리자 PIN 인증. PIN은 PBKDF2 해시로만 저장한다."""
import hashlib
import hmac
import os
from datetime import datetime, timedelta

from kiosk.domain import settings as cfg


def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200_000).hex()


class AdminAuth:
    def __init__(self, repository, clock=datetime.now):
        self.repository = repository
        self.clock = clock
        if not repository.get_setting("admin_pin_hash"):
            self.change_pin(cfg.DEFAULT_PIN)

    @staticmethod
    def check_format(pin):
        """FR-A11: 새 PIN 형식. 틀리면 화면에 보여 줄 문구로 ValueError."""
        if not (isinstance(pin, str) and pin.isdigit() and len(pin) == 6):
            raise ValueError("PIN은 숫자 6자리여야 합니다.")

    def change_pin(self, pin):
        self.check_format(pin)
        salt = os.urandom(16)
        self.repository.set_setting("admin_pin_salt", salt.hex())
        self.repository.set_setting("admin_pin_hash", _hash(pin, salt))

    def login(self, pin):
        """반환: (성공 여부, 안내 문구). 성공하면 감사 기록에 '관리자 로그인'을 남긴다."""
        ok, message = self.verify(pin)
        if ok:
            self.repository.add_admin_log(self.clock().isoformat(timespec="seconds"), "관리자 로그인")
        return ok, message

    def verify(self, pin):
        """PIN만 확인한다(PIN 변경 때 현재 PIN 확인용). 틀린 횟수·5분 잠금은 로그인과 같이 센다."""
        r, now = self.repository, self.clock()
        locked = r.get_setting("admin_pin_locked_until")
        if locked and now < datetime.fromisoformat(locked):
            return False, "PIN을 5회 틀려 5분 동안 잠겼습니다."
        salt = bytes.fromhex(r.get_setting("admin_pin_salt"))
        if hmac.compare_digest(_hash(str(pin), salt), r.get_setting("admin_pin_hash")):
            r.set_setting("admin_pin_fail_count", 0)
            r.set_setting("admin_pin_locked_until", "")
            return True, ""
        fails = int(r.get_setting("admin_pin_fail_count") or 0) + 1
        if fails >= cfg.PIN_MAX_FAILURES:
            r.set_setting("admin_pin_locked_until",
                          (now + timedelta(seconds=cfg.PIN_LOCK_SECONDS)).isoformat())
            fails = 0
            r.set_setting("admin_pin_fail_count", fails)
            return False, "PIN을 5회 틀려 5분 동안 잠겼습니다."
        r.set_setting("admin_pin_fail_count", fails)
        return False, f"PIN이 맞지 않습니다. ({fails}/{cfg.PIN_MAX_FAILURES})"
