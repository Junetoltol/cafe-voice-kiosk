"""FR-A10~A11, TBD-05, TBD-07, DB-07. 관리자 설정 키와 기본값."""

DEFAULTS = {
    "voice_enabled": "1",           # FR-A10
    "voice_match_cutoff": "0.8",    # TBD-07: 시험 발화로 측정 후 조정
    "admin_pin_fail_count": "0",    # FR-A01
    "admin_pin_locked_until": "",
    "business_close_time": "21:00", # DB-07 백업 시각 = 영업 종료 시각(TBD-05: 매장 영업시간 확인 후 조정)
    "last_backup_date": "",          # DB-07 마지막으로 백업한 영업일(YYYY-MM-DD)
}
DEFAULT_PIN = "000000"  # 최초 실행용. FR-A11 PIN 변경 기능으로 바꾼다.
PIN_MAX_FAILURES = 5
PIN_LOCK_SECONDS = 300
ADMIN_IDLE_SECONDS = 300  # 5분 무입력 로그아웃

LOG_RETENTION_DAYS = 30      # MNT-02 오류 로그 보관
BACKUP_RETENTION_DAYS = 365  # DB-06 주문 데이터 1년 보관
MENU_PHOTO_FOLDER = "menu_photos"  # FR-A05 메뉴 사진 저장 폴더(데이터 폴더 안). 없으면 기본 이미지(DC-07)
MAX_REQUEST_BYTES = 10 * 1024 * 1024    # 요청 하나 최대 10MB(넘으면 413). 음성 WAV는 16kHz라 1분에 약 2MB
MENU_PHOTO_MAX_BYTES = 5 * 1024 * 1024  # 메뉴 사진 한 장 최대 5MB(FR-A05)
