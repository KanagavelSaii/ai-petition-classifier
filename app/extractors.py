"""Extract petition text from photo (OCR) and voice (speech-to-text).

Both integrations are optional: if the library/engine is not installed, the
petition is still accepted and the citizen's typed description is used, with
the extraction status recorded so officials know what happened.
"""
from __future__ import annotations

import io


def extract_from_photo(data: bytes) -> tuple[str, str]:
    """Return (text, status). Uses Tesseract OCR when available."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return "", "ocr_unavailable: install pytesseract + tesseract-ocr (eng+tam)"
    try:
        image = Image.open(io.BytesIO(data))
        text = pytesseract.image_to_string(image, lang="eng+tam")
        return text.strip(), "ocr_ok" if text.strip() else "ocr_no_text_found"
    except Exception as exc:  # engine missing, bad image, language pack absent
        return "", f"ocr_failed: {exc}"


def extract_from_voice(data: bytes, filename: str = "voice.wav") -> tuple[str, str]:
    """Return (transcript, status). Uses OpenAI Whisper when available."""
    try:
        import whisper
    except ImportError:
        return "", "stt_unavailable: install openai-whisper for voice petitions"
    try:
        import os
        import tempfile

        suffix = os.path.splitext(filename)[1] or ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            path = tmp.name
        model = whisper.load_model("small")
        result = model.transcribe(path)  # auto-detects Tamil/English
        return (result.get("text") or "").strip(), "stt_ok"
    except Exception as exc:
        return "", f"stt_failed: {exc}"
