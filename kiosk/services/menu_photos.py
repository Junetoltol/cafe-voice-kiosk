"""메뉴 사진 파일 저장(FR-A05, DC-07). A가 제공하고 C(SCR-11)가 쓴다.

- 올린 파일 이름은 쓰지 않고 서버가 새로 짓는다: menu<메뉴id>-<시각>.<확장자>
  사진 주소는 5분 캐시되므로 이름이 바뀌어야 고객 화면 3초 갱신에 바로 반영된다.
- 확장자가 아니라 파일 앞부분(시그니처)으로 png·jpg·webp만 받는다.
- 저장 폴더는 데이터 폴더의 menu_photos/이고, 백업(DB-07)이 날마다 함께 복사한다.
"""
import os
from datetime import datetime
from pathlib import Path

from kiosk.domain.settings import MENU_PHOTO_MAX_BYTES

SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
)


class InvalidPhoto(ValueError):
    """관리자 화면에 그대로 보여 줄 수 있는 안내 문구를 담는다."""


def photo_kind(data):
    for signature, kind in SIGNATURES:
        if data.startswith(signature):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


class MenuPhotoStore:
    def __init__(self, folder, clock=datetime.now, max_bytes=MENU_PHOTO_MAX_BYTES):
        self.folder = Path(folder)
        self.clock = clock
        self.max_bytes = max_bytes

    def save(self, menu_id, upload):
        """upload: request.files["photo"](FileStorage) 또는 bytes. 저장한 파일 이름을 돌려준다."""
        data = upload if isinstance(upload, (bytes, bytearray)) else (upload.read(self.max_bytes + 1) if upload else b"")
        if not data:
            raise InvalidPhoto("사진 파일을 골라 주세요.")
        if len(data) > self.max_bytes:
            raise InvalidPhoto(f"사진은 {self.max_bytes // (1024 * 1024)}MB 이하만 올릴 수 있습니다.")
        kind = photo_kind(bytes(data[:16]))
        if kind is None:
            raise InvalidPhoto("png, jpg, webp 사진만 올릴 수 있습니다.")
        self.folder.mkdir(parents=True, exist_ok=True)
        name = f"menu{int(menu_id)}-{self.clock():%Y%m%d%H%M%S%f}.{kind}"
        partial = self.folder / (name + ".part")
        partial.write_bytes(bytes(data))
        os.replace(partial, self.folder / name)
        return name

    def remove(self, name):
        """옛 사진을 지운다. 비어 있거나 /static/ 그림이거나 폴더 밖을 가리키면 아무것도 안 한다."""
        if not name or "/" in name or "\\" in name or name in (".", ".."):
            return False
        target = self.folder / name
        if target.resolve().parent != self.folder.resolve() or not target.is_file():
            return False
        target.unlink()
        return True
