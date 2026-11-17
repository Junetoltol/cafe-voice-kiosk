import sys

from kiosk import create_app

if __name__ == "__main__":
    # --seed-demo: 메뉴가 비어 있으면 시연용 예시 메뉴를 넣는다.
    create_app(seed_demo="--seed-demo" in sys.argv).run(host="127.0.0.1", port=5000)
