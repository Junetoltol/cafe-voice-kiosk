"""FR-A10~A11, TBD-05, TBD-07. 관리자 설정 키와 기본값."""

DEFAULTS = {
    "voice_enabled": "1",           # FR-A10
    "voice_match_cutoff": "0.8",    # TBD-07: 시험 발화로 측정 후 조정
    "admin_pin_fail_count": "0",    # FR-A01
    "admin_pin_locked_until": "",
}
DEFAULT_PIN = "000000"  # 최초 실행용. FR-A11 PIN 변경 기능으로 바꾼다.
PIN_MAX_FAILURES = 5
PIN_LOCK_SECONDS = 300
ADMIN_IDLE_SECONDS = 300  # 5분 무입력 로그아웃
