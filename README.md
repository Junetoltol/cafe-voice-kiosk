# ☕ 카페 음성 키오스크

**터치가 어려운 손님도 "아이스 아메리카노 두 잔이요"라고 말하면 주문되는, 인터넷 없이 돌아가는 카페 키오스크**

[![2026-2 G-앵커 캡스톤디자인 경진대회 장려상](https://img.shields.io/badge/🏆_2026--2_G--앵커_캡스톤디자인-장려상-c0392b)](#-수상)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![faster-whisper](https://img.shields.io/badge/STT-faster--whisper-6E44FF)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

> 한국외국어대학교 소프트웨어공학 수업(2026-2) 7조의 팀 프로젝트입니다. 비틀쥬스 본사나 매장과는 관계가 없으며, 데모·테스트에 쓰인 매장 이름과 메뉴·가격은 시연을 위한 예시 데이터입니다.

<p align="center">
  <img src="docs/images/customer.png" alt="고객 주문 화면 (처음 화면부터 주문 완료까지)" width="62%">
  <img src="docs/images/voice.png" alt="음성 주문 확인 화면" width="30%">
</p>

---

## 🏆 수상

**2026학년도 2학기 G-앵커 캡스톤디자인 경진대회 장려상** (한국외국어대학교 G-앵커사업단, 2026. 12. 2.)

<p>
  <img src="docs/awards/certificate.jpg" alt="장려상 상장" height="320">
  <img src="docs/awards/prize.jpg" alt="장려상 상금 300,000원" height="320">
</p>

## 🤔 왜 만들었나

캠퍼스 안에서 실제로 영업하는 카페를 대상으로 했습니다.

- 점심시간마다 주문 줄이 길어지고, 직원이 주문을 받느라 음료 만들 손이 모자랍니다.
- 말로 전하는 주문은 메뉴·옵션·수량이 틀리기 쉽습니다.
- 기존 키오스크는 화면이 복잡해서 **고령 손님이 쓰기 어렵습니다.**

그래서 **터치와 음성 둘 다로 주문할 수 있고, 매장 PC 한 대에서 인터넷 없이 돌아가는** 키오스크를 만들었습니다. 음성 인식도 매장 PC 안에서 처리하므로 손님 목소리가 밖으로 나가지 않습니다.

## ✨ 주요 기능

| | 기능 | 내용 |
|---|---|---|
| 👆 | **터치 주문** | 카테고리 → 옵션(온도·크기·샷) → 장바구니 → 모의 결제 → 주문번호. 큰 글씨 모드, 90초 무입력 시 처음 화면 |
| 🎤 | **음성 주문** | "아메리카노 세 잔 그리고 카페라떼 두 잔"처럼 한 번에 세 가지까지. 알아들은 메뉴·옵션·수량을 보여 주고 손님이 확인한 뒤 담음 |
| 🧑‍🍳 | **직원 화면** | 보조 모니터에서 접수 → 준비완료 → 수령완료, 새 주문 알림음, 접수 상태에서만 취소 |
| 🔐 | **관리자** | PIN 로그인(5회 실패 시 잠금), 품절·메뉴·사진·음성 별칭 관리, 기간별 주문·매출 조회 |
| 🛠️ | **무인 운영** | 부팅 시 자동 실행, 서버가 죽으면 30초 안에 재시작, 영업 종료 시 DB 자동 백업, 오류 로그 30일 보관 |

<details>
<summary>📸 직원·관리자 화면 보기</summary>

<p align="center">
  <img src="docs/images/staff.png" alt="직원 주문 현황 화면" width="70%">
</p>
<p align="center">
  <img src="docs/images/admin.png" alt="관리자 화면 (로그인, 품절 관리, 메뉴 관리, 주문·매출 조회)" width="85%">
</p>
</details>

## 📊 결과

| 항목 | 결과 |
|---|---|
| 시스템 테스트 | **22 / 22 통과** (단위 테스트 120 / 120) |
| 음성 응답 시간 (GPU 없는 매장 노트북) | **4.60초 → 2.57초**, 20문장 중 19문장이 3초 이내 |
| 기존 매장 키오스크와 같은 주문 비교 | 터치 **14회 → 11회 (21.4%↓)**, 시간 **84초 → 70초 (16.7%↓)** |
| 장시간 운영 | 12시간 연속 HTTP 요청 2,163회 정상 처리, 재시작 0회 |
| 장애 복구 | 서버 강제 종료 후 **26초** 만에 전체 화면 복구 |

## 🏗️ 구조

![시스템 구성도](docs/architecture.png)

- **계층 구조**: 컨트롤러 → 서비스 → 저장소. SQL은 저장소에만 둡니다.
- **음성 인식 분리**: 무거운 STT 모델(faster-whisper small)은 별도 프로세스에서 돌려서, 음성 처리 중에도 터치 주문이 멈추지 않습니다. 모델이 없으면 터치 주문만 켜집니다.
- **디자인 패턴**: 매장에서 생긴 문제마다 하나씩 적용했습니다.

| 패턴 | 해결한 문제 |
|---|---|
| **State** | 주문 상태가 정해진 방향으로만 바뀜. 준비완료된 주문은 취소 불가 |
| **Composite** | 메뉴마다 다른 옵션(ICE/HOT, 샷 추가)을 같은 트리로 처리 |
| **Observer** | 새 주문이 들어오면 직원 화면이 바로 알 수 있게 함 |
| **Strategy** | 지금은 모의 결제, 나중에 실제 결제(VAN)로 결제 부분만 교체 |

- **중복 주문 방지**: 결제 요청마다 ID를 붙여 같은 요청이 두 번 와도 주문은 하나만 생기고, 저장에 실패하면 결제 승인도 취소합니다.

## 🚀 실행해 보기

```sh
git clone https://github.com/Junetoltol/cafe-voice-kiosk.git
cd cafe-voice-kiosk
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kiosk --seed-demo
```

| 화면 | 주소 |
|---|---|
| 고객 키오스크 | http://127.0.0.1:5000/ |
| 직원 주문 현황 | http://127.0.0.1:5000/staff |
| 관리자 (최초 PIN `000000`) | http://127.0.0.1:5000/admin/login |

<details>
<summary>🎤 음성 주문 켜기</summary>

```sh
python -m pip install -r requirements-voice.txt
python -c "from faster_whisper import download_model; download_model('small', output_dir='models/small')"
# Windows: $env:KIOSK_STT_MODEL = "$PWD\models\small"   macOS/Linux: export KIOSK_STT_MODEL="$PWD/models/small"
python -m kiosk
```

모델을 받을 때만 인터넷이 필요합니다.
</details>

<details>
<summary>🖥️ 고객·직원 화면 두 개 띄우기, 매장 PC 자동 실행</summary>

```sh
python -m kiosk.launcher --windowed --seed-demo   # 일반 창 2개
```

매장 PC에서는 `scripts/windows/kiosk.env.example.bat`을 `kiosk.env.bat`으로 복사해 창 위치를 고친 뒤 `scripts/windows/install_autostart.ps1`을 한 번 실행하면 부팅만으로 키오스크가 뜹니다. 자세한 내용은 [팀 개발 가이드](docs/team-guide.md#10-시연시험-화면-터치-모니터-대체)를 보세요.
</details>

테스트: `python -m unittest discover -s tests -v`

## 👥 팀 (정통7조)

| 이름 | 역할 |
|---|---|
| **최은준** | 총괄, 백엔드 코어·통합 (DB, 주문·결제, 운영·자동 실행) |
| **윤지호** | 고객 주문 화면 |
| **변영빈** | 직원·관리자 화면, 발표 |
| **유승열** | 음성 주문, 테스트 |

모든 작업을 요구사항 ID 하나로 묶어 **요구사항 → 코드·PR → 테스트 → 보고서**까지 추적했습니다. 팀 규칙과 작업 방식은 [팀 개발 가이드](docs/team-guide.md)에 있습니다.

## 📄 과제 문서

| 단계 | 문서 | 제출일 |
|---|---|---|
| 1 | [개발 계획서](docs/reports/1-plan.pdf) | 2026. 9. 22. |
| 2 | [요구분석 명세서](docs/reports/2-requirements.pdf) | 2026. 10. 12. |
| 3 | [설계서](docs/reports/3-design.pdf) | 2026. 11. 10. |
| 4 | [최종 보고서](docs/reports/4-final-report.pdf) | 2026. 12. 1. |
| 5 | [최종 발표 자료](docs/reports/5-final-presentation.pdf) | 2026. 12. 2. |

## 📝 라이선스

[MIT](LICENSE) © 2026 소프트웨어공학 7조
