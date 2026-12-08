# 카페 키오스크 주문 시스템 (소프트웨어공학 7조)

> 이 저장소는 한국외국어대학교 소프트웨어공학 수업의 팀 과제입니다. 비틀쥬스 본사나 매장과는 관계가 없으며, 데모·테스트에 쓰인 매장 이름과 메뉴·가격은 시연을 위한 예시 데이터입니다.

비틀쥬스 외대용인점 매장 PC 한 대에서 **인터넷 없이** 동작하는 키오스크입니다. 고객은 터치나 음성으로 주문하고, 직원은 보조 모니터에서 주문을 처리하고, 관리자는 PIN으로 로그인해 품절을 관리합니다. 결제는 모의 결제입니다.

## 🏆 수상

**2026학년도 2학기 G-앵커 캡스톤디자인 경진대회 장려상** (한국외국어대학교 G-앵커사업단, 2026년 12월 2일)

- 팀명: 정통7조 · 팀원: 최은준, 윤지호, 변영빈, 유승열
- 상금: 300,000원

<p>
  <img src="docs/awards/certificate.jpg" alt="장려상 상장" height="360">
  <img src="docs/awards/prize.jpg" alt="장려상 상금 300,000원" height="360">
</p>

## 📄 과제 문서

| 단계 | 문서 | 제출일 |
|---|---|---|
| 1 | [개발 계획서](docs/reports/1-plan.pdf) | 2026. 9. 22. |
| 2 | [요구분석 명세서](docs/reports/2-requirements.pdf) | 2026. 10. 12. |
| 3 | [설계서](docs/reports/3-design.pdf) | 2026. 11. 10. |
| 4 | [최종 보고서](docs/reports/4-final-report.pdf) | 2026. 12. 1. |
| 5 | [최종 발표 자료](docs/reports/5-final-presentation.pdf) | 2026. 12. 2. |

- 기술: Python 3.10 이상, Flask, HTML·CSS·JavaScript(프레임워크 없음), SQLite, faster-whisper(선택)
- 설계 기준 환경: Windows 10/11, Chrome 또는 Edge, 24인치 세로 터치 모니터(1080×1920) + 직원용 보조 모니터 (설계서 2.1 표 5)
- 시연·시험 환경: 터치 모니터가 없어서 **노트북 터치스크린** 또는 **태블릿을 노트북의 확장 터치 화면**으로 씁니다 → [10. 시연·시험 화면](#10-시연시험-화면-터치-모니터-대체)
- **최종 제출: 12/1(화)** · 최종 보고서: [PDF](docs/reports/4-final-report.pdf) (전체 산출물은 아래 [과제 문서](#-과제-문서))

> **처음 읽는 사람은 [1. 규칙](#1-한눈에-보는-규칙-꼭-지켜-주세요)과 [2. 고정된 결정](#2-바꾸지-않는-것-설계서에서-확정)을 먼저 읽어 주세요.** 각자 다르게 이해하고 만들면 11/24 통합에서 하루 이상을 잃습니다.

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
9. **내 담당이 아닌 파일은 고치지 않습니다.** 꼭 고쳐야 하면 단톡방에 먼저 말하고, 그 파일 담당자를 PR 리뷰어로 지정합니다([파일 담당표](#파일-담당표)).
10. **공용 약속(DB 구조, API, 설정 키)을 바꾸려면 A(최은준)와 먼저 합의합니다.** 혼자 바꾸면 다른 파트 코드가 깨집니다([공용 약속 바꾸는 법](#공용-약속-바꾸는-법)).

---

## 2. 바꾸지 않는 것 (설계서에서 확정)

아래는 계획서·명세서·설계서에서 이미 정한 내용이라 **개발 중에 임의로 바꾸지 않습니다.** 바꿔야 할 이유가 생기면 단톡방에서 합의하고, 보고서에 "변경 사항"으로 기록합니다.

| 항목 | 정한 내용 | 근거 |
|---|---|---|
| 구조 | 매장 PC 한 대에서 도는 로컬 웹. 서버(Python)·화면(브라우저)·DB(SQLite 파일 1개) | D-01 |
| 접속 | 서버는 **127.0.0.1만** 받습니다. 다른 기기(태블릿 브라우저 등)의 접속은 403으로 막습니다 | SEC-02 |
| 인터넷 | 쓰지 않습니다. 음성 인식 모델도 PC 안에서 실행합니다 | DC-04 |
| 화면 기준 | 고객 화면은 **세로 1080×1920** 기준. 버튼 15mm 이상, 본문 24px 이상, 명도 대비 4.5:1 | TBD-02, USA-04 |
| 화면 배치 | 브라우저 창 1 = 고객·관리자 화면(터치 화면), 창 2 = 직원 화면(보조 화면) | D-04, 설계서 표 7 |
| 음성 인식 | 서버와 **별도 프로세스**(`workers/voice.py`). 실패하면 [말로 주문]만 끄고 터치 주문은 계속 | D-02, FR-V12 |
| 음성 → 주문 | 인식 결과는 바로 주문하지 않고, 손님이 확인한 항목만 장바구니에 넣습니다 | FR-V09 |
| 직원 화면 갱신 | 1초 폴링(IF-05). 대기 번호·품절은 3초 폴링(IF-06~07) | D-03 |
| 주문 상태 | 접수 → 준비완료 → 수령완료. **취소는 접수 상태에서만** | FR-S03~S04 |
| 수량 | 메뉴당 1~9 | FR-C05 |
| 주문번호 | 영업일마다 001부터, 하루 최대 999 | FR-C10, FR-C15 |
| 무입력 초기화 | 90초 조작 없으면 확인 창, 10초 더 없으면 장바구니 비우고 처음 화면 | FR-C12 |
| 결제 | 모의 결제만(`MockPayment`). 카드 번호 등은 입력·저장하지 않습니다 | D-07, DC-05 |
| 음성 안내 | 브라우저 내장 TTS. 안 되면 화면 표시만 | D-06 |
| 관리자 | 처음 화면 오른쪽 위 5초 누르기 → PIN 6자리, 5회 틀리면 5분 잠금, 5분 무입력 로그아웃 | DT-03, FR-A01 |
| 이름 규칙 | 요구사항·화면 ID는 명세서·설계서 그대로(FR-xnn, SCR-nn). 테스트는 `test_TC_<ID>`, 시스템 테스트는 `TC-<ID>-M`, 버그는 `BUG-nnn` | 보고서 1.5 |

**구현하지 않는 것(선택 요구사항):** FR-S06 주문표 출력, FR-A09 CSV 내보내기(시간이 남으면 C가 판단), POR-02 macOS 정식 지원(개발용 실행은 됨).

---

## 3. 일정 (제출 12/1까지)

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

## 4. 파트별 담당과 남은 작업

PR #1·#2에서 핵심 흐름(터치 주문, 음성 매칭, 직원 화면, PIN·품절)은 구현되어 있습니다. 아래 체크리스트가 각자 남은 일입니다. 끝나면 PR에서 체크해 주세요.

| 파트 | 담당 | 계획서 WBS 작업(M/M) | 주 화면 | 내 테스트 파일 |
|---|---|---|---|---|
| A. 백엔드 코어·통합 | 최은준 | M 데이터 관리(0.35), S 통합·테스트(0.10) | — (서버, DB, 운영) | `tests/test_order.py`, `tests/test_kiosk.py`, `tests/test_operations.py`, `tests/test_menu_admin.py`, `tests/fixtures/` |
| B. 고객 화면 | 윤지호 | N 고객 주문 화면(0.40) | SCR-01~06 | `tests/test_customer.py` |
| C. 직원·관리자 화면 | 변영빈 | O 주문 처리(0.20), U 발표(0.10) | SCR-09~14 | `tests/test_admin.py` |
| D. 음성 주문·테스트 | 유승열 | P·Q·R 음성(0.55), T 테스트 보고(0.05) | SCR-07~08 | `tests/test_voice.py` |

- 관리자 화면(SCR-11·13·14)과 운영 지원(SS-6)은 계획서 이후 명세서·설계서에서 추가된 범위라 WBS 기호가 없습니다(보고서 2.5 표 9).
- **테스트는 자기 파트 파일에만 추가합니다.** 같은 파일을 여럿이 고치면 병합 충돌이 납니다. 공용 도우미(`Base.make()`, `FakeVoice`)는 `tests/test_order.py`에서 import해서 씁니다.

### A. 백엔드 코어·통합 (최은준)
- [ ] PR 리뷰·병합 관리, 11/24 대상 PC 통합
- [x] SS-6: 영업 종료 백업(DB-07), 오류 로그 30일 보관(MNT-02), 고객 오류 안내(REL-03) → `services/operations.py`
- [x] 실행기·자동 재시작(AVL-01~02) → `kiosk/launcher.py`, Windows 시작 프로그램 등록 → `scripts/windows/`
- [ ] 대상 PC(Windows)에서 자동 실행·재시작 실제 확인(11/24 통합 때)
- [x] SCR-11용 메뉴·카테고리·옵션·별칭 저장 함수, 메뉴 사진 저장(`services/menu_photos.py`), 업로드 크기 제한 → 아래 "관리자 메뉴 관리 함수"
- [ ] B·C·D가 요청한 repository 메서드 추가(요청은 이슈나 단톡방으로)
- [ ] 보고서 통합, 단위 테스트 결과표 정리, PDF 제출
- [ ] **발표자료**(`[5] 최종 보고서 발표자료.pdf`, 11/28~30)

### B. 고객 화면 (윤지호)
- [ ] 실제 비틀쥬스 메뉴·가격으로 `demo_seed.sql` 교체. **테스트는 `tests/fixtures/test_seed.sql`을 쓰므로 seed만 바꾸면 됩니다**
- [ ] 메뉴 사진은 넣지 않고 `photo_path`는 비워 둡니다. 사진 자리에는 **기본 이미지 1장** + 메뉴명·가격을 크게(DC-07, 설계서 5.4 SCR-02). 기본 이미지는 직접 만든 단색·글자 이미지처럼 저작권 걱정 없는 것으로
- [ ] 1080×1920 세로 기준으로 레이아웃 점검(터치 크기, 글자, 대비: USA-03~05)
- [ ] 터치 화면용 CSS: 길게 누르기 메뉴·글자 선택·두 번 탭 확대 막기(`user-select: none`, `touch-action: manipulation`)
- [ ] 카테고리 탭 또는 바로가기(메뉴가 많아질 경우)
- [ ] 사용자 매뉴얼 3.2(고객 화면) 캡처

### C. 직원·관리자 화면 (변영빈)
- [ ] SCR-11 메뉴·카테고리·옵션·음성 별칭 관리(FR-A02~A05)
- [ ] SCR-13 주문·매출 조회, 취소 제외 집계(FR-A07~A08), CSV(FR-A09, 선택)
- [ ] SCR-14 설정: 음성 기능 토글(FR-A10), PIN 변경(FR-A11)
- [ ] 사용자 매뉴얼 3.4·3.5 캡처(11/25~26)

### D. 음성 주문·테스트 (유승열)
- [ ] 대상 PC에서 base·small 모델 응답 시간·메모리 비교 후 결정(DT-01)
- [ ] 매장 메뉴로 시험 문장 50개 만들어 인식률 측정, 유사도 기준 결정(TBD-07, PER-05)
- [ ] 로컬 TTS 동작 확인(TBD-06)
- [ ] 시스템 테스트 주관(11/24, 11/27), 결과표·버그리스트 관리. 실행은 전원이 나눠 맡고 D가 취합

### 메뉴 그림 규칙 (FR-A05, DC-07)

`menu.photo_path` 값 하나로 정하고, 화면은 서버가 계산한 `photo_url`만 씁니다(`kiosk/domain/menu.py`의 `photo_url()`).

| `photo_path` | `photo_url` | 쓰는 곳 |
|---|---|---|
| 비어 있음 | `/static/img/menu/default.svg` | 그림이 없는 메뉴(기본 이미지) |
| `/static/img/menu/coffee.svg`처럼 `/static/`으로 시작 | 그대로 | 시연용 일러스트(`demo_seed.sql`, B) |
| `6.png`처럼 파일 이름만 | `/menu-photos/6.png` | 관리자가 올린 사진. `instance/menu_photos/`에 저장(SCR-11, C) |

- B: SCR-02 카드의 `<img>`는 `item.photo_url`(서버 렌더링) 또는 `/api/menu`의 `photo_url`을 씁니다.
- C: 사진은 `menu_photos.save()`로 저장하고(아래 표), `photo_path`에는 돌려받은 **파일 이름만** 넣습니다. 바꾼 뒤 예전 사진은 `remove()`로 지웁니다.

### 관리자 메뉴 관리 함수 (SCR-11, A가 제공)

C는 아래 함수를 `services/menu.py`에서 불러 쓰고, **입력 검증(FR-A05)과 감사 기록(`add_admin_log("가격 변경", ...)`)은 서비스에서** 합니다. SQL을 새로 쓰지 않아도 됩니다.

| 하는 일 | 함수 (`svc("repository")`) | 참고 |
|---|---|---|
| 메뉴 목록(판매 중지 포함) / 하나 | `list_all_menu()` / `get_menu(id)` | 고객 화면은 기존 `list_active_menu()` |
| 메뉴 추가 | `add_menu(category_id, name, price, description=None, photo_path=None, sort_order=0)` → 새 id | 이름 중복이면 `DuplicateName` |
| 메뉴 수정 | `update_menu(id, price=.., name=.., photo_path=.., is_active=0, ...)` → **바꾸기 전 행**(없으면 `None`) | 가격 변경 기록·옛 사진 삭제에 이전 값 사용 |
| 메뉴 삭제 | `delete_menu(id)` | 주문된 적 있으면 `InUse` → `update_menu(id, is_active=0)`(판매 중지, DB-03) |
| 음성 별칭 | `set_voice_aliases(menu_id, ["아아", ...])` | 통째로 교체, 빈 값·중복 제거 |
| 카테고리 | `add_category(name, sort_order)`, `update_category(id, ...)`, `delete_category(id)` | 메뉴가 남아 있으면 `InUse` |
| 옵션 그룹 | `add_option_group(menu_id, name, is_required, max_select)`, `update_option_group`, `delete_option_group` | 주문된 옵션이 있으면 `InUse` |
| 옵션 | `add_option_item(group_id, name, extra_price, is_default)`, `update_option_item(id, is_sold_out=1, ...)`, `delete_option_item` | 주문된 옵션은 품절로 |
| 사진 저장 | `svc("menu_photos").save(menu_id, request.files["photo"])` → 파일 이름 | png·jpg·webp만, 5MB 이하, 아니면 `InvalidPhoto`(문구 그대로 화면에) |
| 사진 삭제 | `svc("menu_photos").remove(이전 photo_path)` | `/static/` 그림·빈 값은 무시 |

- 예외는 `kiosk.repository.kiosk`의 `DuplicateName`, `InUse`, `ValueError`(없는 카테고리 등)와 `kiosk.services.menu_photos`의 `InvalidPhoto`입니다. 모두 화면에 보여 줄 한국어 문구를 담고 있습니다.
- 사진 파일 이름은 서버가 `menu<id>-<시각>.png`로 새로 짓습니다. 사진 주소는 5분 캐시되므로 같은 이름으로 덮어쓰면 고객 화면에 옛 사진이 남습니다.
- 요청 하나는 10MB까지입니다(`MAX_CONTENT_LENGTH`, 넘으면 413). 사진 업로드 폼은 `enctype="multipart/form-data"`로 보냅니다.
- 예: 사진 바꾸기(서비스 안)
  ```python
  name = photos.save(menu_id, upload)                      # InvalidPhoto면 그대로 안내
  before = repository.update_menu(menu_id, photo_path=name)
  photos.remove(name if before is None else before["photo_path"])  # 없는 메뉴면 새 파일, 아니면 옛 파일 삭제
  ```

### 파일 담당표

모든 파일에 담당자가 한 명씩 있습니다. **담당이 아닌 파일을 고치는 PR은 그 파일 담당자가 리뷰어**입니다.

| 담당 | 파일 |
|---|---|
| A 최은준 | `kiosk/__init__.py`, `kiosk/__main__.py`, `kiosk/repository/kiosk.py`, `kiosk/repository/schema.sql`, `kiosk/services/order.py`, `payment.py`, `notification.py`, `operations.py`, `menu_photos.py`, `kiosk/domain/order.py`, `kiosk/domain/settings.py`, `kiosk/controllers/order.py`, `kiosk/launcher.py`, `scripts/windows/`, `requirements*.txt`, `.github/`, `.gitattributes`, `tests/test_order.py`, `tests/test_kiosk.py`, `tests/test_operations.py`, `tests/test_menu_admin.py`, `tests/fixtures/` |
| B 윤지호 | `kiosk/templates/base.html`, `screen.html`, `home.html`, `menu.html`, `kiosk/static/js/customer.js`, `common.js`, `kiosk/static/css/kiosk.css`, `kiosk/repository/demo_seed.sql`(메뉴 데이터만) |
| C 변영빈 | `kiosk/templates/staff.html`, `admin_*.html`, `kiosk/static/js/staff.js`, `kiosk/controllers/admin.py`, `kiosk/services/auth.py`, `kiosk/services/menu.py`, `kiosk/domain/menu.py` |
| D 유승열 | `kiosk/templates/voice.html`, `kiosk/static/js/voice.js`, `kiosk/controllers/voice.py`, `kiosk/services/voice_match.py`, `kiosk/workers/voice.py` |
| 공동(수정 전 단톡 공지) | `README.md`, `docs/` |

- `base.html`, `kiosk.css`, `common.js`는 **모든 화면에 영향**을 줍니다. B가 바꿀 때도 단톡방에 공지하고, 다른 파트는 자기 화면 전용 스타일을 `kiosk.css` 맨 아래 `/* C: 관리자 */`처럼 구역을 나눠 추가하는 PR을 B에게 리뷰받습니다.
- `services/menu.py`와 `domain/menu.py`는 고객 화면(B)·주문(A)·음성 매칭(D)이 모두 읽습니다. C가 **읽기 함수의 반환 형식**을 바꾸면 A·D를 리뷰어로 추가합니다.

### 공용 약속 바꾸는 법

| 바꾸려는 것 | 절차 |
|---|---|
| **DB 구조** (`schema.sql` 테이블·열) | ① 단톡방에 "어떤 테이블에 무슨 열이 왜 필요한지" 공유 → ② A가 `schema.sql`·`repository/kiosk.py`에 반영해 PR → ③ 병합 후 각자 `instance/kiosk.db` 삭제하고 재실행. **기존 열 이름·의미는 바꾸지 않고 추가만** 합니다 |
| **SQL이 필요한 새 기능** | 직접 `repository/kiosk.py`에 메서드를 추가해도 되지만, PR 리뷰어에 A를 넣습니다. SQL은 repository 밖에 쓰지 않습니다 |
| **API** (경로, 요청·응답 JSON) | 기존 경로·필드는 **삭제·이름 변경 금지, 추가만 허용**. 새 API는 아래 [API 요약](#9-api-요약) 표에 같은 PR에서 한 줄 추가 |
| **설정 키** (`setting` 테이블) | `domain/settings.py`의 `DEFAULTS`에 키와 주석(요구사항 ID)을 추가. 키 이름은 영어 소문자_밑줄 |
| **화면 ID·요구사항 ID** | 새로 만들지 않습니다. 명세서·설계서의 ID를 그대로 씁니다 |

---

## 5. 코드 구조와 계층 규칙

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

## 6. Git 작업 흐름 (처음이면 그대로 따라 하세요)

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

## 7. 테스트 규칙

### 단위 테스트 (자동)
- 위치: `tests/`, 프레임워크: `unittest`. **자기 파트 파일에만 추가**합니다([4장 표](#4-파트별-담당과-남은-작업))
- 이름: `test_TC_<요구사항ID>_<설명>` (예: `test_TC_FR_C05_quantity_1_to_9`). 이 ID가 보고서 5.1의 TC ID입니다.
- 임시 DB를 씁니다. `tests/test_order.py`의 `Base.make()`를 쓰면 **테스트 고정 메뉴(`tests/fixtures/test_seed.sql`)**가 들어간 앱이 만들어집니다. 시연용 `demo_seed.sql`을 바꿔도 테스트는 깨지지 않습니다.
- 결제 실패는 `MockPayment(decline=True)`, 음성 인식은 `FakeVoice("크로플 두 개")`로 흉내 냅니다.
- PR 전에 **전부 통과**해야 합니다. 결과는 보고서 6.1에 차수·날짜와 함께 적습니다.

### 시스템 테스트 (수동, 대상 PC)
- 케이스는 보고서 5.2(`TC-<요구사항ID>-M`)를 그대로 따라 합니다.
- 1차 11/24, 2차 11/27. 결과는 보고서 6.2에 "일치" 또는 실제로 본 내용을 적고 PASS/FAIL 판정.
- **FAIL이면** 보고서 7장 버그리스트에 `BUG-###` 행을 추가하고, GitHub **Issues → 버그 신고** 템플릿으로도 등록합니다. 고친 PR 제목에 같은 BUG ID를 씁니다.

---

## 8. 코딩 규칙

- **화면 문구:** 짧고 쉬운 한국어, 존댓말("골라 주세요", "다시 말씀해 주세요"). 영어 약어는 쓰지 않습니다.
- **고객 화면에서 `alert`, `confirm` 금지.** 확인이 필요하면 화면 안 대화상자(`<dialog>`)나 "한 번 더 누르기"를 씁니다.
- **터치 영역:** 버튼은 높이 64px 이상(주요 버튼 96px), 글자 28px 기준. 큰 글씨 모드에서 1.5배.
- **시간 기준(설계서):** 직원 화면 폴링 1초(IF-05), 대기 번호·품절 3초(IF-06~07), 무입력 90초+확인 10초(FR-C12), 관리자 무입력 로그아웃 5분.
- **서버는 127.0.0.1에만 엽니다.** 외부 접속을 허용하는 코드를 넣지 않습니다.
- **가격 계산은 서버에서만** 확정합니다. 화면의 금액은 표시용이고, 주문 직전에 `/api/cart/quote`로 다시 확인합니다.
- 함수·변수 이름은 영어, 주석·문서·화면 문구는 한국어. 주석에는 관련 요구사항 ID를 적습니다(예: `# FR-C14 최신 품절 재검증`).

---

## 9. API 요약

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

## 10. 시연·시험 화면 (터치 모니터 대체)

설계 기준은 24인치 세로 터치 모니터지만 지금 없으므로 아래 둘 중 하나로 시연·시스템 테스트를 합니다. **어느 쪽이든 서버와 브라우저는 노트북에서 실행**하고, 터치 화면만 바꿉니다. 그래서 코드는 바꾸지 않고 설계(D-01, SEC-02)도 그대로 지킵니다.

| 방법 | 고객 화면(브라우저 창 1) | 직원 화면(창 2) | 마이크 |
|---|---|---|---|
| **① 노트북 터치스크린 (1순위)** | 노트북 화면. 2-in-1이면 세로로 돌려서 씀 | 외부 모니터, 없으면 같은 화면 옆 창 | 노트북 마이크 |
| **② 태블릿 = 노트북의 확장 터치 화면** | 태블릿(spacedesk로 확장 디스플레이 연결) | 노트북 본체 화면 | 노트북 마이크 |

### 실행기로 한 번에 띄우기 (A 파트, AVL-01~02)

```sh
python -m kiosk.launcher --windowed --seed-demo                          # 개발 PC: 일반 창 2개
python -m kiosk.launcher --customer-position 1920,0 --staff-position 0,0 # 시연: 오른쪽 확장 화면(태블릿)이 고객 화면
```

- 서버 → 고객 화면 → 직원 화면 순서로 띄우고, 서버가 죽으면 2초 안에 알아채서 다시 실행한 뒤 두 창을 처음 화면으로 새로 엽니다.
- 창 위치는 Windows 디스플레이 설정의 모니터 배치(왼쪽 위 기준 x,y)에 맞춰 줍니다. 모니터가 1대면 `--no-staff`.
- 매장·시연 PC 자동 실행: `scripts\windows\kiosk.env.example.bat`을 `kiosk.env.bat`으로 복사해 창 위치·모델 경로를 고치고, `powershell -ExecutionPolicy Bypass -File scripts\windows\install_autostart.ps1`을 한 번 실행합니다. Windows 자동 로그인도 켜야 부팅만으로 화면이 뜹니다.
- 기록: `instance/logs/launcher.log`(재시작), `server.log`(서버 출력), `error.log`(오류, 30일 보관), 백업은 `instance/backup/kiosk-YYYYMMDD.db`(영업 종료 시각, 기본 21:00).

### ② 태블릿 연결 순서 (spacedesk)
1. 노트북(Windows)에 spacedesk 드라이버, 태블릿에 spacedesk 뷰어 앱을 설치합니다. 둘 다 비상업용 무료입니다.
2. **USB 케이블로 연결**합니다(무선은 지연·끊김이 생길 수 있음). 태블릿 화면이 노트북의 두 번째 모니터가 됩니다.
3. 뷰어 설정에서 터치를 **Touchscreen(절대 좌표)** 으로 둡니다. 누르기는 되지만 두 손가락 스크롤·확대는 안 됩니다. 우리 화면은 누르기만 쓰므로 괜찮습니다.
4. 노트북에서 실행기를 `--customer-position <태블릿 화면 x>,0 --staff-position 0,0`으로 실행합니다. 수동으로 하려면 `python -m kiosk` 후 창 1(`/`)을 태블릿으로 끌어 옮겨 F11, 창 2(`/staff`)는 노트북 화면에 둡니다.

### 하지 말 것
- **태블릿 브라우저로 노트북 IP에 직접 접속하지 않습니다.** 서버가 403으로 막고(SEC-02), HTTP라서 마이크도 막힙니다. 이걸 풀려고 서버 접속 범위를 넓히는 코드를 넣지 않습니다.
- **화면 미러링(터치 입력 없는 화면 공유)으로 시연하지 않습니다.** 보이기만 하고 터치 주문을 보여 줄 수 없습니다.

### 시험 기록 규칙
- 보고서 4.2 테스트 환경에 실제로 쓴 화면(①/②, 기기명, 화면 크기·해상도)을 적습니다.
- TC-USA-04(버튼 15mm, 글자 24px)는 실제 화면에서 **자로 잰 값**을 적고, 24인치 기준 화면이 아니라는 점을 함께 적습니다.
- 개발 중 세로 화면 확인은 Chrome 개발자 도구(F12 → 기기 툴바)에서 1080×1920으로 맞춰서 봅니다.

---

## 11. 자주 막히는 것

| 증상 | 해결 |
|---|---|
| PowerShell에서 `Activate.ps1` 실행이 막힘 | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 후 다시 실행 |
| `Address already in use` / 5000번 포트 사용 중 | 켜져 있는 다른 서버 창을 끄거나 작업 관리자에서 python 종료 |
| 메뉴가 하나도 안 보임 | `python -m kiosk --seed-demo`로 실행했는지 확인. 이미 DB가 있으면 `instance/kiosk.db` 삭제 후 재실행 |
| PIN을 5번 틀려 잠김 | 5분 기다리기. 개발 중이면 DB 삭제 후 재실행(PIN이 `000000`으로 초기화) |
| 403 Forbidden | `localhost`나 `127.0.0.1`로 접속했는지 확인(다른 IP는 막혀 있음) |
| 태블릿 브라우저로 접속하면 403 | 의도된 동작입니다(SEC-02). 태블릿은 [10장 ②](#10-시연시험-화면-터치-모니터-대체)처럼 확장 화면으로 씁니다 |
| 태블릿에서 터치가 엉뚱한 곳을 누름 | spacedesk 뷰어의 터치 모드를 Touchscreen(절대 좌표)으로, Windows 디스플레이 설정에서 태블릿 화면 배율을 100%로 |
| [말로 주문]이 꺼져 있음 | `KIOSK_STT_MODEL` 환경 변수와 모델 폴더 확인, 같은 터미널에서 서버 실행 |
| `git push`가 거절됨 | `git pull` 또는 `git merge main`으로 최신 내용을 먼저 합친 뒤 다시 push |

---

## 12. 문서

- [요구사항과 구현 위치](docs/requirements.md) · [개발 로드맵](docs/roadmap.md) · [설계 TODO](docs/todo.md)
- [시스템 구성도](docs/architecture.png)
- [최종 보고서 (공유 문서)](https://docs.google.com/document/d/1aUDYTsmDvCONqI0O2dJpZmFsx1C5HDAizYjJmUsPUPI/edit)
