# 카페 키오스크 주문 시스템

소프트웨어공학 7조의 매장 PC용 오프라인 키오스크. Python 3.10 이상, Flask, HTML·CSS·JavaScript, SQLite를 사용한다. 대상 환경은 Windows 10/11과 Chrome 또는 Edge다.

## 실행

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kiosk
```

- 고객 대기 및 메뉴 목록은 `http://127.0.0.1:5000/`에서 확인한다.
- 직원 주문 현황과 관리자 로그인 화면의 시작점은 각각 `/staff`와 `/admin/login`이다. 현재는 화면 자리만 제공한다.
- 첫 실행에서 `instance/kiosk.db`를 초기화한다. 실제 매장 메뉴 입력과 주문 기능은 후속 작업이다.
- 테스트는 `python -m unittest discover -s tests -v`로 실행한다.

## 구성

- `kiosk/templates/`, `kiosk/static/` — 고객·음성·직원·관리자 화면
- `kiosk/controllers/` → `kiosk/services/` → `kiosk/repository/` — Flask Blueprint, 업무 처리, SQLite 접근
- `kiosk/domain/` — 메뉴·주문·설정 도메인 모듈
- `kiosk/workers/voice.py` — 한국어 faster-whisper 로컬 모델 어댑터. `requirements-voice.txt`는 선택 설치용이다. 모델 경로를 명시해야 하며 프로세스·작업 큐·녹음 연동은 후속 작업이다. 그동안 고객 화면에서 음성 주문을 비활성화한다.
- `tests/` — 초기 실행 및 SQLite 검증

서버는 127.0.0.1에만 바인딩한다. 설계상 고객·관리자 화면은 24인치 세로 터치 모니터, 직원 화면은 같은 PC의 보조 모니터에서 사용한다. 주문에는 모의 결제를 사용하며 음성·인식 문장·실제 결제 정보는 저장하지 않는다.

API 키가 필요한 개발 도구를 쓸 때는 환경 변수 또는 Git에서 제외하는 `.env`에 보관한다. `.env.example`에는 예시 값만 넣는다. SQLite 파일, 모델, 녹음, 원본 PDF와 macOS의 `.DS_Store`도 추적에서 제외한다.

- [요구사항과 모듈](docs/requirements.md)
- [개발 로드맵](docs/roadmap.md)
- [설계 TODO](docs/todo.md)
