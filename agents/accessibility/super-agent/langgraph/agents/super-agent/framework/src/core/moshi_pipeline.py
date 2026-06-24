"""Moshi S2S pipeline: true Speech-to-Speech using Kyutai Moshi MLX.

Audio in → Mimi codec encode → Moshi LM → Mimi codec decode → Audio out.
No intermediate text. Runs 100% local on Apple Silicon via MLX.
"""

import logging
import time
import queue
import numpy as np
from typing import Dict, Any, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

SAMPLE_RATE = 24000
CHANNELS = 1
FRAME_SIZE = 1920  # 80ms at 24kHz

_moshi_server = None
_mimi_tokenizer = None
_text_tokenizer = None

HF_REPO = "kyutai/moshiko-mlx-q8"


def _get_model_path(filename: str) -> str:
    """Resolve HF-cached model file path."""
    import huggingface_hub
    return huggingface_hub.hf_hub_download(HF_REPO, filename)


def _load_moshi():
    """Load Moshi LM model + Mimi tokenizer (once)."""
    global _moshi_server, _mimi_tokenizer, _text_tokenizer

    if _moshi_server is not None:
        return _moshi_server, _mimi_tokenizer, _text_tokenizer

    import mlx.core as mx
    import mlx.nn as nn
    import sentencepiece
    import rustymimi
    from moshi_mlx import models, utils

    model_file = _get_model_path("model.q8.safetensors")
    tokenizer_file = _get_model_path("tokenizer_spm_32k_3.model")
    mimi_file = _get_model_path("tokenizer-e351c8d8-checkpoint125.safetensors")

    logger.info(f"Loading Moshi text tokenizer: {tokenizer_file}")
    _text_tokenizer = sentencepiece.SentencePieceProcessor(tokenizer_file)

    mx.random.seed(299792458)
    lm_config = models.config_v0_1()
    model = models.Lm(lm_config)
    model.set_dtype(mx.bfloat16)
    nn.quantize(model, bits=8, group_size=64)

    logger.info(f"Loading Moshi LM weights: {model_file}")
    model.load_weights(model_file, strict=True)
    model.warmup()
    logger.info("Moshi LM loaded and warmed up")

    _moshi_server = models.LmGen(
        model=model,
        max_steps=2000,
        text_sampler=utils.Sampler(),
        audio_sampler=utils.Sampler(),
        check=False,
    )

    logger.info(f"Loading Mimi audio tokenizer: {mimi_file}")
    _mimi_tokenizer = rustymimi.StreamTokenizer(mimi_file)
    logger.info("Moshi S2S pipeline fully loaded")

    return _moshi_server, _mimi_tokenizer, _text_tokenizer


def process_audio(input_pcm: np.ndarray) -> Tuple[np.ndarray, str]:
    """Process audio through Moshi: true S2S.

    Args:
        input_pcm: float32 audio at 24kHz mono, can be any length.

    Returns:
        (output_pcm, inner_text): response audio (float32 24kHz) and
        the model's "inner monologue" text tokens.
    """
    import mlx.core as mx

    gen, tokenizer, text_tok = _load_moshi()

    if input_pcm.dtype != np.float32:
        input_pcm = input_pcm.astype(np.float32)

    pad_len = FRAME_SIZE - (len(input_pcm) % FRAME_SIZE)
    if pad_len < FRAME_SIZE:
        input_pcm = np.concatenate([input_pcm, np.zeros(pad_len, dtype=np.float32)])

    num_frames = len(input_pcm) // FRAME_SIZE
    output_chunks = []
    text_tokens = []

    # Warmup frames (3 silent frames to prime the codec)
    for _ in range(3):
        silent = np.zeros(FRAME_SIZE, dtype=np.float32)
        tokenizer.encode(silent)
        _wait_for_encoded(tokenizer)

    for i in range(num_frames):
        chunk = input_pcm[i * FRAME_SIZE:(i + 1) * FRAME_SIZE]
        tokenizer.encode(chunk)
        encoded = _wait_for_encoded(tokenizer)
        if encoded is None:
            continue

        audio_tokens_in = mx.array(encoded).transpose(1, 0)[:, :8]
        text_token = gen.step(audio_tokens_in)
        text_token_id = text_token[0].item()

        if text_token_id not in (0, 3):
            piece = text_tok.id_to_piece(text_token_id)
            piece = piece.replace("▁", " ")
            text_tokens.append(piece)

        audio_tokens_out = gen.last_audio_tokens()
        if audio_tokens_out is not None:
            audio_tokens_np = np.array(audio_tokens_out).astype(np.uint32)
            tokenizer.decode(audio_tokens_np)
            decoded = _wait_for_decoded(tokenizer)
            if decoded is not None:
                output_chunks.append(decoded)

    inner_text = "".join(text_tokens).strip()

    if output_chunks:
        output_pcm = np.concatenate(output_chunks)
    else:
        output_pcm = np.zeros(FRAME_SIZE, dtype=np.float32)

    return output_pcm, inner_text


def _wait_for_encoded(tokenizer, timeout: float = 0.5) -> Optional[Any]:
    """Poll the Mimi encoder for encoded tokens."""
    start = time.time()
    while time.time() - start < timeout:
        data = tokenizer.get_encoded()
        if data is not None:
            return data
        time.sleep(0.001)
    return None


def _wait_for_decoded(tokenizer, timeout: float = 0.5) -> Optional[np.ndarray]:
    """Poll the Mimi decoder for decoded PCM."""
    start = time.time()
    while time.time() - start < timeout:
        data = tokenizer.get_decoded()
        if data is not None:
            return data
        time.sleep(0.001)
    return None


def pcm_to_wav(pcm: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Convert float32 PCM to WAV bytes."""
    import io, wave
    int16 = (pcm * 32767).clip(-32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(int16.tobytes())
    return buf.getvalue()


def wav_to_pcm_24k(wav_bytes: bytes) -> np.ndarray:
    """Convert WAV bytes to float32 PCM at 24kHz."""
    import io, wave
    buf = io.BytesIO(wav_bytes)
    with wave.open(buf, "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        orig_rate = wf.getframerate()

    int16 = np.frombuffer(raw, dtype=np.int16)
    pcm = int16.astype(np.float32) / 32768.0

    if orig_rate != SAMPLE_RATE:
        new_len = int(len(pcm) * SAMPLE_RATE / orig_rate)
        pcm = np.interp(
            np.linspace(0, len(pcm) - 1, new_len),
            np.arange(len(pcm)),
            pcm,
        ).astype(np.float32)

    return pcm


async def s2s_native(audio_bytes: bytes) -> Dict[str, Any]:
    """Full native S2S pipeline via Moshi.

    Args:
        audio_bytes: WAV or raw PCM audio bytes.

    Returns:
        Dict with response_audio (WAV bytes), inner_text, latency info.
    """
    import asyncio
    from datetime import datetime

    start = datetime.utcnow()

    if audio_bytes[:4] == b"RIFF":
        pcm_in = wav_to_pcm_24k(audio_bytes)
    else:
        pcm_in = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if len(pcm_in) > 0:
            new_len = int(len(pcm_in) * SAMPLE_RATE / 16000)
            pcm_in = np.interp(
                np.linspace(0, len(pcm_in) - 1, new_len),
                np.arange(len(pcm_in)),
                pcm_in,
            ).astype(np.float32)

    pcm_out, inner_text = await asyncio.to_thread(process_audio, pcm_in)
    wav_out = await asyncio.to_thread(pcm_to_wav, pcm_out)

    total_ms = (datetime.utcnow() - start).total_seconds() * 1000
    input_duration = len(pcm_in) / SAMPLE_RATE
    output_duration = len(pcm_out) / SAMPLE_RATE

    return {
        "success": True,
        "mode": "s2s",
        "engine": "moshi-mlx-q8",
        "inner_text": inner_text,
        "response_audio": wav_out,
        "input_duration": round(input_duration, 3),
        "output_duration": round(output_duration, 3),
        "total_latency_ms": round(total_ms, 1),
        "sample_rate": SAMPLE_RATE,
    }


def get_status() -> Dict[str, Any]:
    """Check Moshi pipeline availability."""
    status = {
        "engine": "moshi-mlx-q8",
        "hf_repo": HF_REPO,
        "sample_rate": SAMPLE_RATE,
        "loaded": _moshi_server is not None,
    }
    try:
        import mlx.core as mx
        status["mlx_available"] = True
        status["mlx_version"] = mx.__version__ if hasattr(mx, '__version__') else "unknown"
    except ImportError:
        status["mlx_available"] = False

    try:
        import rustymimi
        status["mimi_available"] = True
    except ImportError:
        status["mimi_available"] = False

    try:
        _get_model_path("model.q8.safetensors")
        status["model_downloaded"] = True
    except Exception:
        status["model_downloaded"] = False

    return status
