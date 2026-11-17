# 카페 키오스크 주문 시스템

소프트웨어공학 7조의 매장 PC용 오프라인 키오스크. Python 3.10 이상, Flask, HTML·CSS·JavaScript, SQLite를 사용한다. 대상 환경은 Windows 10/11과 Chrome 또는 Edge다.

## 실행

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kiosk --seed-demo   # 메뉴가 비어 있으면 시연용 예시 메뉴를 넣는다
```

- 고객 화면 `http://127.0.0.1:5000/`(SCR-01) → `/menu`(SCR-02~06), 음성 주문 `/voice`(SCR-07~08).
- 직원 주문 현황 `/staff`(SCR-09)는 보조 모니터에 띄운다. 1초마다 새 주문을 가져온다.
- 관리자: SCR-01 우측 상단을 5초 누르거나 `/admin/login`(SCR-10). 최초 PIN은 `000000`이며 PIN 변경(FR-A11)은 후속 작업이다. 로그인 후 품절 관리(SCR-12).
- 음성 주문은 `requirements-voice.txt` 설치 후 환경 변수 `KIOSK_STT_MODEL`에 faster-whisper 모델 폴더를 지정해야 켜진다. 없으면 터치 주문만 쓴다.
- 첫 실행에서 `instance/kiosk.db`를 초기화한다. 예시 메뉴(`kiosk/repository/demo_seed.sql`)는 비틀쥬스 실제 메뉴로 바꾼다.
- 테스트는 `python -m unittest discover -s tests -v`로 실행한다.

## 구성

- `kiosk/templates/`, `kiosk/static/` — 고객·음성·직원·관리자 화면
- `kiosk/controllers/` → `kiosk/services/` → `kiosk/repository/` — Flask Blueprint, 업무 처리, SQLite 접근
- `kiosk/domain/` — 메뉴·주문·설정 도메인 모듈
- `kiosk/workers/voice.py` — 한국어 faster-whisper 로컬 모델 어댑터. `requirements-voice.txt`는 선택 설치용이다. `VoiceProcess`가 별도 프로세스 하나에서 실행한다. 모델이 없으면 고객 화면에서 음성 주문을 비활성화한다.
- `tests/` — 초기 실행, 주문·직원·음성·관리자 검증. 테스트 이름의 `TC_<요구사항 ID>`가 테스트 케이스 ID다.

서버는 127.0.0.1에만 바인딩한다. 설계상 고객·관리자 화면은 24인치 세로 터치 모니터, 직원 화면은 같은 PC의 보조 모니터에서 사용한다. 주문에는 모의 결제를 사용하며 음성·인식 문장·실제 결제 정보는 저장하지 않는다.

API 키가 필요한 개발 도구를 쓸 때는 환경 변수 또는 Git에서 제외하는 `.env`에 보관한다. `.env.example`에는 예시 값만 넣는다. SQLite 파일, 모델, 녹음, 원본 PDF와 macOS의 `.DS_Store`도 추적에서 제외한다.

- [요구사항과 모듈](docs/requirements.md)
- [개발 로드맵](docs/roadmap.md)
- [설계 TODO](docs/todo.md)
