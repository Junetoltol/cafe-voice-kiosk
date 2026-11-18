# 카페 키오스크 주문 시스템 (소프트웨어공학 7조)

비틀쥬스 외대용인점 매장 PC 한 대에서 **인터넷 없이** 동작하는 키오스크입니다. 고객은 터치나 음성으로 주문하고, 직원은 보조 모니터에서 주문을 처리하고, 관리자는 PIN으로 로그인해 품절을 관리합니다. 결제는 모의 결제입니다.

- 기술: Python 3.10 이상, Flask, HTML·CSS·JavaScript(프레임워크 없음), SQLite, faster-whisper(선택)
- 대상 환경: Windows 10/11, Chrome 또는 Edge, 1080×1920 세로 터치 모니터 + 보조 모니터
- **최종 제출: 12/1(화)** · 보고서 공유 문서: [최종 보고서](https://docs.google.com/document/d/1aUDYTsmDvCONqI0O2dJpZmFsx1C5HDAizYjJmUsPUPI/edit)

---

## 0. 처음 한 번만: 내 PC에서 실행하기

```sh
git clone https://github.com/Junetoltol/cafe-voice-kiosk.git
cd cafe-voice-kiosk
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS:               source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kiosk --seed-demo
```

| 화면 | 주소 | 화면 ID |
|---|---|---|
| 고객 처음 화면 | http://127.0.0.1:5000/ | SCR-01 |
| 메뉴·옵션·장바구니·결제·완료 | http://127.0.0.1:5000/menu | SCR-02~06 |
| 음성 주문 | http://127.0.0.1:5000/voice | SCR-07~08 |
| 직원 주문 현황 (보조 모니터) | http://127.0.0.1:5000/staff | SCR-09 |
| 관리자 로그인 → 품절 관리 | http://127.0.0.1:5000/admin/login | SCR-10, 12 |

- `--seed-demo`는 메뉴가 비어 있을 때만 **예시 메뉴**를 넣습니다. 실제 메뉴는 `kiosk/repository/demo_seed.sql`을 고치거나 SCR-11(개발 예정)에서 입력합니다.
- 관리자 최초 PIN은 `000000`입니다. 고객 처음 화면 오른쪽 위를 5초 누르면 로그인 화면이 열립니다.
- DB를 처음 상태로 되돌리려면 서버를 끄고 `instance/kiosk.db`를 지운 뒤 다시 실행합니다.
- 테스트: `python -m unittest discover -s tests -v` (전부 통과해야 PR을 올릴 수 있습니다)

### 음성 주문을 켜려면 (선택)

```sh
python -m pip install -r requirements-voice.txt
python -c "from faster_whisper import download_model; download_model('small', output_dir='models/small')"
# Windows PowerShell:  $env:KIOSK_STT_MODEL = "$PWD\models\small"
# macOS:               export KIOSK_STT_MODEL="$PWD/models/small"
python -m kiosk
```

모델을 받을 때만 인터넷이 필요합니다. `models/` 폴더는 Git에 올리지 않습니다. 모델이 없으면 [말로 주문] 버튼이 꺼지고 터치 주문만 됩니다. 음성 화면의 "직원 시험용 문장 입력"으로 모델 없이도 문장→주문 변환을 시험할 수 있습니다.

---

## 1. 한눈에 보는 규칙 (꼭 지켜 주세요)

1. **`main`에 직접 커밋하지 않습니다.** 항상 브랜치를 만들고 PR로 합칩니다.
2. **브랜치 하나 = 작업 하나.** 이름은 `feature/<요구사항ID>-짧은설명` (예: `feature/FR-A02-menu-edit`).
3. **모든 작업에 요구사항 ID를 붙입니다.** 커밋 메시지, 테스트 이름, PR 제목, 보고서에 같은 ID를 씁니다.
4. **테스트를 같이 씁니다.** 기능 하나에 `test_TC_<요구사항ID>_...` 테스트 하나 이상.
5. **PR은 1명 이상 승인 후 병합합니다.** 리뷰어는 실제로 실행해 보고 승인합니다.
6. **SQL은 `kiosk/repository/`에서만** 씁니다. 화면 코드나 controller에 SQL을 넣지 않습니다.
7. **음성, 인식 문장, 결제 정보, API 키는 저장하거나 커밋하지 않습니다.**
8. 막히면 **하루를 넘기지 말고** 단톡방에 공유합니다(매일 밤 10시 진행 상황 공유).

---

## 2. 일정 (제출 12/1까지)

| 날짜 | 개발 | 문서 |
|---|---|---|
| **11/18 (수)** | PR #1 리뷰·병합, 각자 브랜치 생성 | 각 파트 담당 장 확인 |
| **11/19~11/23** | 파트별 남은 기능 개발 + 단위 테스트 | 테스트 케이스 보완 |
| **11/24 (월)** | 대상 PC에서 통합, **1차 시스템 테스트** | 결과표·버그리스트 기록 |
| **11/25~11/26** | 버그 수정만 (**새 기능 금지**) | 매뉴얼 화면 캡처 |
| **11/27 (목)** | **2차 시스템 테스트(회귀)** | 결과표 완성 |
| **11/28~11/30** | 코드 동결 | 보고서 통합, 발표자료, PDF 변환 |
| **12/1 (화)** | 제출 | `[4] 최종 보고서.pdf`, `[5] 최종 보고서 발표자료.pdf` |

---

## 3. 파트별 담당과 남은 작업

PR #1에서 핵심 흐름은 구현되어 있습니다. 아래 체크리스트가 각자 할 일입니다. 끝나면 PR에서 체크해 주세요.

### A. 백엔드 코어·통합 (최은준)
담당 파일: `kiosk/repository/`, `kiosk/services/order.py`, `kiosk/services/payment.py`, `kiosk/domain/order.py`, `kiosk/__init__.py`
- [ ] PR 리뷰·병합 관리, 11/24 대상 PC 통합
- [ ] SS-6: 영업 종료 백업(DB-07), 오류 로그 30일 보관(MNT-02) → `services/operations.py`
- [ ] Windows 부팅 시 자동 실행·장애 시 재시작 스크립트(AVL-01~02)
- [ ] 보고서 통합, 단위 테스트 결과표 정리, PDF 제출

### B. 고객 화면 (윤지호)
담당 파일: `kiosk/templates/home.html`, `menu.html`, `kiosk/static/js/customer.js`, `common.js`, `kiosk/static/css/kiosk.css`
- [ ] 실제 비틀쥬스 메뉴·가격으로 `demo_seed.sql` 교체(사진 경로 포함)
- [ ] 1080×1920 세로 화면에서 레이아웃 점검(터치 크기, 글자, 대비: USA-03~05)
- [ ] 카테고리 탭 또는 바로가기(메뉴가 많아질 경우)
- [ ] 사용자 매뉴얼 3.2(고객 화면) 캡처

### C. 직원·관리자 화면 (변영빈)
담당 파일: `kiosk/templates/staff.html`, `admin_*.html`, `kiosk/static/js/staff.js`, `kiosk/controllers/admin.py`
- [ ] SCR-11 메뉴·카테고리·옵션·음성 별칭 관리(FR-A02~A05)
- [ ] SCR-13 주문·매출 조회, 취소 제외 집계(FR-A07~A08), CSV(FR-A09, 선택)
- [ ] SCR-14 설정: 음성 기능 토글(FR-A10), PIN 변경(FR-A11)
- [ ] 사용자 매뉴얼 3.4·3.5 캡처, **발표자료**

### D. 음성 주문·테스트 (유승열)
담당 파일: `kiosk/templates/voice.html`, `kiosk/static/js/voice.js`, `kiosk/services/voice_match.py`, `kiosk/workers/voice.py`
- [ ] 대상 PC에서 base·small 모델 응답 시간·메모리 비교 후 결정(DT-01)
- [ ] 매장 메뉴로 시험 문장 50개 만들어 인식률 측정, 유사도 기준 결정(TBD-07, PER-05)
- [ ] 로컬 TTS 동작 확인(TBD-06)
- [ ] 시스템 테스트 주관(11/24, 11/27), 결과표·버그리스트 관리

> 남의 담당 파일을 고쳐야 하면 먼저 단톡방에 말하고, PR 리뷰어로 그 담당자를 지정합니다.

---

## 4. 코드 구조와 계층 규칙

```
kiosk/
├─ __init__.py          앱 생성, 서비스 연결(create_app)
├─ controllers/         URL과 화면·JSON 응답 (Flask Blueprint)   ← 요청을 받아 service만 호출
├─ services/            업무 규칙 (주문, 결제, 알림, 음성 매칭, 인증) ← 여기서 검증·계산
├─ repository/          SQLite 접근 전부 + schema.sql + demo_seed.sql  ← SQL은 여기서만
├─ domain/              순수 모델 (주문 상태 State, 메뉴 트리 Composite, 설정 기본값)
├─ workers/voice.py     faster-whisper STT를 별도 프로세스에서 실행
├─ templates/           화면 HTML (base.html 상속, data-screen="SCR-xx" 필수)
└─ static/              css/, js/ (customer, voice, staff, common)
tests/                  unittest. 파일·함수 이름에 TC ID
docs/                   요구사항 대응표, 로드맵, TODO, 구성도
```

요청은 항상 **controller → service → repository** 방향으로만 흐릅니다. 디자인 패턴 위치는 보고서 2.2에 정리되어 있습니다: State(`domain/order.py`), Composite(`domain/menu.py`), Observer(`services/notification.py`), Strategy(`services/payment.py`).

### 새 기능을 만드는 순서 (예: SCR-13 매출 조회)
1. `docs/requirements.md`에서 관련 요구사항(FR-A07~A08)과 화면 ID를 확인합니다.
2. 필요한 SQL을 `repository/kiosk.py`에 메서드로 추가합니다.
3. 계산·검증은 `services/`에 둡니다(예: 취소 주문 제외 집계).
4. URL은 `controllers/admin.py`에 추가하고, 관리자 화면이면 `@login_required`를 붙입니다.
5. 화면은 `templates/`에 `{% extends "base.html" %}`와 `{% block screen %}SCR-13{% endblock %}`으로 만듭니다.
6. `tests/`에 `test_TC_FR_A07_...` 테스트를 추가하고 전부 통과하는지 확인합니다.

---

## 5. Git 작업 흐름 (처음이면 그대로 따라 하세요)

```sh
# 1) 최신 main 받기
git checkout main
git pull

# 2) 작업 브랜치 만들기
git checkout -b feature/FR-A07-sales-report

# 3) 개발 + 테스트
python -m unittest discover -s tests -v

# 4) 커밋 (작게, 자주)
git add -A
git commit -m "FR-A07 기간별 주문 조회 화면 추가"

# 5) 올리기
git push -u origin feature/FR-A07-sales-report
```

6. GitHub에서 **Compare & pull request** → PR 템플릿의 빈칸(변경 내용, 요구사항 ID, 검증 결과)을 채우고 리뷰어 1명 지정.
7. 리뷰 반영은 같은 브랜치에 커밋해서 push하면 PR에 자동으로 붙습니다.
8. 승인되면 **Squash and merge**. 병합 후 브랜치는 삭제합니다.

**작업 중 main이 바뀌었을 때**
```sh
git checkout main && git pull
git checkout feature/내브랜치
git merge main          # 충돌이 나면 파일을 고친 뒤 git add, git commit
```

**커밋 메시지 형식:** `<요구사항ID> <무엇을 했는지>` (예: `FR-C12 무입력 확인 창 시간 수정`, `BUG-005 직원 화면 알림음 중복 수정`)

**올리면 안 되는 것:** `instance/`, `*.db`, `models/`, 녹음 파일, `.env`, API 키 (`.gitignore`에 이미 등록되어 있습니다).

### 리뷰할 때 확인할 것
- [ ] 브랜치를 받아 직접 실행해 봤다 (`git fetch && git checkout <브랜치>` → `python -m kiosk --seed-demo`)
- [ ] 테스트가 전부 통과한다
- [ ] 요구사항의 숫자 조건(시간, 개수, 크기)을 지켰다
- [ ] SQL이 repository 밖에 없다, 민감정보를 저장하지 않는다
- [ ] 고객 화면 문구가 쉬운 한국어다

---

## 6. 테스트 규칙

### 단위 테스트 (자동)
- 위치: `tests/`, 프레임워크: `unittest`
- 이름: `test_TC_<요구사항ID>_<설명>` (예: `test_TC_FR_C05_quantity_1_to_9`). 이 ID가 보고서 5.1의 TC ID입니다.
- 임시 DB를 씁니다. `tests/test_order.py`의 `Base.make()`를 쓰면 예시 메뉴가 들어간 앱이 만들어집니다.
- 결제 실패는 `MockPayment(decline=True)`, 음성 인식은 `FakeVoice("크로플 두 개")`로 흉내 냅니다.
- PR 전에 **전부 통과**해야 합니다. 결과는 보고서 6.1에 차수·날짜와 함께 적습니다.

### 시스템 테스트 (수동, 대상 PC)
- 케이스는 보고서 5.2(`TC-<요구사항ID>-M`)를 그대로 따라 합니다.
- 1차 11/24, 2차 11/27. 결과는 보고서 6.2에 "일치" 또는 실제로 본 내용을 적고 PASS/FAIL 판정.
- **FAIL이면** 보고서 7장 버그리스트에 `BUG-###` 행을 추가하고, GitHub **Issues → 버그 신고** 템플릿으로도 등록합니다. 고친 PR 제목에 같은 BUG ID를 씁니다.

---

## 7. 코딩 규칙

- **화면 문구:** 짧고 쉬운 한국어, 존댓말("골라 주세요", "다시 말씀해 주세요"). 영어 약어는 쓰지 않습니다.
- **고객 화면에서 `alert`, `confirm` 금지.** 확인이 필요하면 화면 안 대화상자(`<dialog>`)나 "한 번 더 누르기"를 씁니다.
- **터치 영역:** 버튼은 높이 64px 이상(주요 버튼 96px), 글자 28px 기준. 큰 글씨 모드에서 1.5배.
- **시간 기준(설계서):** 직원 화면 폴링 1초(IF-05), 대기 번호·품절 3초(IF-06~07), 무입력 90초+확인 10초(FR-C12), 관리자 무입력 로그아웃 5분.
- **서버는 127.0.0.1에만 엽니다.** 외부 접속을 허용하는 코드를 넣지 않습니다.
- **가격 계산은 서버에서만** 확정합니다. 화면의 금액은 표시용이고, 주문 직전에 `/api/cart/quote`로 다시 확인합니다.
- 함수·변수 이름은 영어, 주석·문서·화면 문구는 한국어. 주석에는 관련 요구사항 ID를 적습니다(예: `# FR-C14 최신 품절 재검증`).

---

## 8. API 요약

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/menu` | 카테고리·메뉴·옵션·품절 (IF-07) |
| POST | `/api/cart/quote` | 장바구니 금액 재계산 (FR-C14) |
| POST | `/api/orders` | 주문 + 모의 결제. 201 / 400 검증 실패 / 402 결제 거절 / 409 품절·가격 변경·한도 |
| GET | `/api/orders/ready` | 준비완료 번호 (SCR-01) |
| GET | `/api/staff/orders?since=<버전>` | 직원 화면 목록, 바뀐 게 없으면 `changed: false` |
| POST | `/api/staff/orders/<id>/status` | `{"action": "advance" \| "cancel"}`, 잘못된 전이는 409 |
| GET | `/voice/status` | 음성 사용 가능 여부 |
| POST | `/voice/match` | `{"text": "..."}` → 주문 후보 |
| POST | `/voice/transcribe` | WAV(16 kHz 모노) → 텍스트 + 후보. 모델 없으면 503 |
| POST | `/admin/login` | `{"pin": "000000"}` |
| POST | `/api/admin/menu/<id>/soldout` | `{"sold_out": true}` (로그인 필요) |

---

## 9. 자주 막히는 것

| 증상 | 해결 |
|---|---|
| PowerShell에서 `Activate.ps1` 실행이 막힘 | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 후 다시 실행 |
| `Address already in use` / 5000번 포트 사용 중 | 켜져 있는 다른 서버 창을 끄거나 작업 관리자에서 python 종료 |
| 메뉴가 하나도 안 보임 | `python -m kiosk --seed-demo`로 실행했는지 확인. 이미 DB가 있으면 `instance/kiosk.db` 삭제 후 재실행 |
| PIN을 5번 틀려 잠김 | 5분 기다리기. 개발 중이면 DB 삭제 후 재실행(PIN이 `000000`으로 초기화) |
| 403 Forbidden | `localhost`나 `127.0.0.1`로 접속했는지 확인(다른 IP는 막혀 있음) |
| [말로 주문]이 꺼져 있음 | `KIOSK_STT_MODEL` 환경 변수와 모델 폴더 확인, 같은 터미널에서 서버 실행 |
| `git push`가 거절됨 | `git pull` 또는 `git merge main`으로 최신 내용을 먼저 합친 뒤 다시 push |

---

## 10. 문서

- [요구사항과 구현 위치](docs/requirements.md) · [개발 로드맵](docs/roadmap.md) · [설계 TODO](docs/todo.md)
- [시스템 구성도](docs/architecture.png)
- [최종 보고서 (공유 문서)](https://docs.google.com/document/d/1aUDYTsmDvCONqI0O2dJpZmFsx1C5HDAizYjJmUsPUPI/edit)
