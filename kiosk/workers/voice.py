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


def cpu_threads():
    """논리 프로세서의 절반(= 보통 물리 코어 수). 기본값 4는 8코어 PC에서 절반만 쓴다."""
    return max(1, (os.cpu_count() or 2) // 2)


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

        # D-02: 매장 PC는 CPU로 돌린다. 기본값(auto)은 NVIDIA GPU가 있으면 CUDA를 고르는데,
        # CUDA 라이브러리(cublas)가 없는 PC에서는 인식할 때 오류가 나서 음성 주문이 503이 된다.
        # PER-02(3초 안에 확인 화면): CPU에서는 float16 모델이 float32로 바뀌어 느리다(Ryzen 7 6850U 평균 4.5초).
        # int8 계산과 물리 코어 수만큼의 스레드로 평균 약 2.3~2.4초(11/30 측정). beam 크기는 정확도를 위해 기본값 유지.
        self.model = WhisperModel(str(path), device="cpu", compute_type="int8",
                                  cpu_threads=cpu_threads(), local_files_only=True)

    def transcribe(self, wav_bytes):
        with BytesIO(wav_bytes) as audio:
            segments, _ = self.model.transcribe(audio, language="ko")
            return "".join(segment.text for segment in segments).strip()
