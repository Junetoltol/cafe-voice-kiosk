"""테스트 앱의 로그 파일을 닫은 뒤 임시 폴더를 정리한다."""
import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kiosk.services.operations import ErrorLog


class AppTemporaryDirectory(tempfile.TemporaryDirectory):
    def cleanup(self):
        # Windows는 열린 error.log를 지울 수 없다. 다른 앱의 핸들러는 유지한다.
        folder = Path(self.name).resolve()
        logger = logging.getLogger("kiosk")
        for handler in list(logger.handlers):
            filename = getattr(handler, "baseFilename", None)
            if (getattr(handler, "kiosk_error_log", False) and filename
                    and Path(filename).resolve().is_relative_to(folder)):
                logger.removeHandler(handler)
                handler.close()
        super().cleanup()


class TemporaryDirectoryCleanupTests(unittest.TestCase):
    """Windows 파일 잠금 조건을 다른 개발 OS에서도 검사한다."""
    def test_TC_MNT_02_log_is_closed_before_directory_removal(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        handler = ErrorLog(Path(folder.name) / "logs").install()
        logger = logging.getLogger("kiosk")
        remove_tree = tempfile._shutil.rmtree

        def require_closed_handle(*args, **kwargs):
            self.assertIsNone(handler.stream)
            self.assertNotIn(handler, logger.handlers)
            return remove_tree(*args, **kwargs)

        with patch.object(tempfile._shutil, "rmtree", side_effect=require_closed_handle):
            folder.cleanup()
        self.assertFalse(Path(folder.name).exists())
