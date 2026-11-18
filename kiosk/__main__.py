import sys

from kiosk import create_app

if __name__ == "__main__":
    # --seed-demo: 메뉴가 비어 있으면 시연용 예시 메뉴를 넣는다.
    # 실제 실행에서는 영업 종료 백업 스케줄러(D-08, DB-07)를 함께 돌린다.
    app = create_app(seed_demo="--seed-demo" in sys.argv, start_operations=True)
    app.run(host="127.0.0.1", port=5000)
