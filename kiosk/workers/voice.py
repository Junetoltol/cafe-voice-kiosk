from io import BytesIO
from pathlib import Path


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
