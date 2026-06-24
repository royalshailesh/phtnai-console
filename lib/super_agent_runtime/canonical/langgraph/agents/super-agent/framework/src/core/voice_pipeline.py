"""Voice pipeline: Silero VAD → faster-whisper STT → Piper TTS.

Runs entirely local. No cloud APIs.
"""

import io
import os
import wave
import logging
import tempfile
import struct
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List
from datetime import datetime

import numpy as np

logger = logging.getLogger(__name__)

# ─── Lazy singletons ────────────────────────────────────────────────

_vad_model = None
_vad_utils = None
_whisper_model = None
_piper_voice = None

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2  # 16-bit PCM


def _get_vad():
    """Load Silero VAD (once)."""
    global _vad_model, _vad_utils
    if _vad_model is not None:
        return _vad_model, _vad_utils
    import torch
    model, utils = torch.hub.load(
        repo_or_dir="snakers4/silero-vad",
        model="silero_vad",
        trust_repo=True,
        verbose=False,
    )
    _vad_model = model
    _vad_utils = utils
    logger.info("Silero VAD loaded")
    return _vad_model, _vad_utils


def _get_whisper():
    """Load faster-whisper model (once)."""
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model
    from faster_whisper import WhisperModel

    model_size = os.getenv("WHISPER_MODEL", "base")
    device = os.getenv("WHISPER_DEVICE", "cpu")
    compute = os.getenv("WHISPER_COMPUTE", "int8")
    _whisper_model = WhisperModel(model_size, device=device, compute_type=compute)
    logger.info(f"Whisper STT loaded: model={model_size}, device={device}")
    return _whisper_model


def _get_piper():
    """Load Piper TTS voice (once)."""
    global _piper_voice
    if _piper_voice is not None:
        return _piper_voice
    from piper import PiperVoice

    project_root = Path(__file__).resolve().parent.parent
    model_dir = project_root / "models" / "piper"
    model_path = model_dir / "en_US-lessac-medium.onnx"

    if not model_path.exists():
        raise FileNotFoundError(f"Piper model not found: {model_path}")

    _piper_voice = PiperVoice.load(str(model_path))
    logger.info(f"Piper TTS loaded: {model_path.name}")
    return _piper_voice


# ─── VAD ─────────────────────────────────────────────────────────────

def detect_speech(audio_bytes: bytes, threshold: float = 0.5) -> List[Dict[str, Any]]:
    """Run Silero VAD on raw 16-bit PCM audio at 16kHz.
    Returns list of speech segments with start/end in seconds.
    """
    import torch

    model, utils = _get_vad()
    get_speech_timestamps = utils[0]

    audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
    audio_float = audio_int16.astype(np.float32) / 32768.0
    tensor = torch.from_numpy(audio_float)

    timestamps = get_speech_timestamps(tensor, model, sampling_rate=SAMPLE_RATE, threshold=threshold)

    segments = []
    for ts in timestamps:
        segments.append({
            "start": round(ts["start"] / SAMPLE_RATE, 3),
            "end": round(ts["end"] / SAMPLE_RATE, 3),
            "start_sample": ts["start"],
            "end_sample": ts["end"],
        })
    return segments


def extract_speech_audio(audio_bytes: bytes, segments: List[Dict[str, Any]]) -> bytes:
    """Extract only speech portions from raw PCM audio given VAD segments."""
    if not segments:
        return audio_bytes

    audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
    speech_chunks = []
    for seg in segments:
        start = seg["start_sample"]
        end = seg["end_sample"]
        speech_chunks.append(audio_int16[start:end])

    if not speech_chunks:
        return audio_bytes

    return np.concatenate(speech_chunks).tobytes()


def has_speech(audio_bytes: bytes, threshold: float = 0.5) -> bool:
    """Quick check: does the audio contain speech?"""
    segments = detect_speech(audio_bytes, threshold)
    return len(segments) > 0


# ─── STT ─────────────────────────────────────────────────────────────

def transcribe(audio_bytes: bytes, language: str = "en") -> Dict[str, Any]:
    """Transcribe raw 16-bit PCM audio (16kHz mono) to text using faster-whisper.
    Returns dict with text, segments, language, and timing info.
    """
    model = _get_whisper()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
        with wave.open(tmp, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(SAMPLE_WIDTH)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_bytes)

    try:
        segments_gen, info = model.transcribe(
            tmp_path,
            language=language,
            beam_size=5,
            vad_filter=True,
        )
        segments = []
        full_text_parts = []
        for seg in segments_gen:
            segments.append({
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "text": seg.text.strip(),
                "confidence": round(seg.avg_logprob, 3) if seg.avg_logprob else None,
            })
            full_text_parts.append(seg.text.strip())

        return {
            "text": " ".join(full_text_parts),
            "language": info.language,
            "language_probability": round(info.language_probability, 3),
            "duration": round(info.duration, 3),
            "segments": segments,
        }
    finally:
        os.unlink(tmp_path)


# ─── TTS ─────────────────────────────────────────────────────────────

def synthesize(text: str, output_format: str = "wav") -> Tuple[bytes, Dict[str, Any]]:
    """Synthesize text to audio using Piper TTS.
    Returns (wav_bytes, metadata).
    """
    voice = _get_piper()

    raw_pcm = b""
    for chunk in voice.synthesize(text):
        raw_pcm += chunk.audio_int16_bytes

    sample_rate = voice.config.sample_rate
    n_frames = len(raw_pcm) // 2
    duration = n_frames / sample_rate

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(raw_pcm)

    meta = {
        "sample_rate": sample_rate,
        "channels": 1,
        "duration": round(duration, 3),
        "format": output_format,
        "text_length": len(text),
    }
    return buf.getvalue(), meta


# ─── Full Pipeline ───────────────────────────────────────────────────

async def speech_to_text(audio_bytes: bytes, use_vad: bool = True, language: str = "en") -> Dict[str, Any]:
    """Full STT pipeline: optional VAD filtering → transcription."""
    start = datetime.utcnow()

    vad_segments = []
    processed_audio = audio_bytes

    if use_vad:
        vad_segments = detect_speech(audio_bytes)
        if vad_segments:
            processed_audio = extract_speech_audio(audio_bytes, vad_segments)
        elif not vad_segments:
            return {
                "text": "",
                "vad_segments": [],
                "has_speech": False,
                "latency_ms": (datetime.utcnow() - start).total_seconds() * 1000,
            }

    result = await asyncio.to_thread(transcribe, processed_audio, language)
    elapsed = (datetime.utcnow() - start).total_seconds() * 1000

    return {
        **result,
        "has_speech": True,
        "vad_segments": vad_segments,
        "latency_ms": round(elapsed, 1),
    }


async def text_to_speech(text: str) -> Tuple[bytes, Dict[str, Any]]:
    """Full TTS pipeline: text → Piper synthesis."""
    start = datetime.utcnow()
    audio_bytes, meta = await asyncio.to_thread(synthesize, text)
    elapsed = (datetime.utcnow() - start).total_seconds() * 1000
    meta["latency_ms"] = round(elapsed, 1)
    return audio_bytes, meta


async def full_pipeline(
    audio_bytes: bytes,
    process_fn=None,
    language: str = "en",
) -> Dict[str, Any]:
    """Complete S2S pipeline:
    audio_in → VAD → STT → process_fn(text) → TTS → audio_out

    process_fn: async callable(str) -> str  (e.g. orchestrator call)
    If None, echoes the transcribed text back as speech.
    """
    pipeline_start = datetime.utcnow()

    stt_result = await speech_to_text(audio_bytes, use_vad=True, language=language)

    if not stt_result.get("has_speech") or not stt_result.get("text", "").strip():
        return {
            "success": False,
            "reason": "no_speech_detected",
            "stt": stt_result,
        }

    user_text = stt_result["text"]

    if process_fn:
        response_text = await process_fn(user_text)
    else:
        response_text = user_text

    tts_audio, tts_meta = await text_to_speech(response_text)

    total_ms = (datetime.utcnow() - pipeline_start).total_seconds() * 1000

    return {
        "success": True,
        "user_text": user_text,
        "response_text": response_text,
        "audio": tts_audio,
        "stt": stt_result,
        "tts": tts_meta,
        "total_latency_ms": round(total_ms, 1),
    }


# ─── Status / Info ───────────────────────────────────────────────────

def get_pipeline_status() -> Dict[str, Any]:
    """Check which components are loaded and available."""
    status = {
        "vad": {"loaded": _vad_model is not None, "model": "silero-vad"},
        "stt": {
            "loaded": _whisper_model is not None,
            "model": os.getenv("WHISPER_MODEL", "base"),
            "device": os.getenv("WHISPER_DEVICE", "cpu"),
        },
        "tts": {"loaded": _piper_voice is not None, "model": "en_US-lessac-medium"},
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
    }

    for component in ["vad", "stt", "tts"]:
        try:
            if component == "vad":
                _get_vad()
            elif component == "stt":
                _get_whisper()
            elif component == "tts":
                _get_piper()
            status[component]["available"] = True
        except Exception as e:
            status[component]["available"] = False
            status[component]["error"] = str(e)

    # Moshi S2S status
    try:
        from core.moshi_pipeline import get_status as moshi_status
        status["moshi"] = moshi_status()
    except Exception as e:
        status["moshi"] = {"available": False, "error": str(e)}

    return status


# ─── Voice Mode (default: S2S) ───────────────────────────────────────

VOICE_MODE = os.getenv("VOICE_MODE", "s2s")  # "s2s" (Moshi) or "s2t" (STT+TTS)


def get_voice_mode() -> str:
    """Return current voice mode."""
    return VOICE_MODE


def set_voice_mode(mode: str):
    """Switch voice mode at runtime."""
    global VOICE_MODE
    if mode not in ("s2s", "s2t"):
        raise ValueError(f"Invalid voice mode: {mode}. Must be 's2s' or 's2t'.")
    VOICE_MODE = mode
    logger.info(f"Voice mode set to: {mode}")
