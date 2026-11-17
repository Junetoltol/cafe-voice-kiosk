import os
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path

MODEL_ENV = "KIOSK_STT_MODEL"  # faster-whisper 모델 폴더 경로
_worker = None


def _init_worker(model_path):
    global _worker
    _worker = VoiceRecognitionWorker(model_path)


def _transcribe(wav_bytes):
    return _worker.transcribe(wav_bytes)


class VoiceProcess:
    """IF-02: STT를 별도 프로세스 하나에서 실행해 웹 서버와 장애를 격리한다(REL)."""

    def __init__(self, model_path=None):
        self.model_path = model_path or os.environ.get(MODEL_ENV)
        self._pool = None

    def available(self):
        if not self.model_path or not Path(self.model_path).is_dir():
            return False
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return False
        return True

    def transcribe(self, wav_bytes, timeout=10):
        if self._pool is None:
            self._pool = ProcessPoolExecutor(1, initializer=_init_worker, initargs=(self.model_path,))
        return self._pool.submit(_transcribe, wav_bytes).result(timeout=timeout)


class VoiceRecognitionWorker:
    """별도 작업자 프로세스 안에서 생성할 로컬 STT 어댑터."""

    def __init__(self, model_path):
        path = Path(model_path).resolve(strict=True)
        if not path.is_dir():
            raise ValueError("모델 폴더 경로가 필요합니다.")
        from faster_whisper import WhisperModel

        self.model = WhisperModel(str(path), local_files_only=True)

    def transcribe(self, wav_bytes):
        with BytesIO(wav_bytes) as audio:
            segments, _ = self.model.transcribe(audio, language="ko")
            return "".join(segment.text for segment in segments).strip()
