import io
import math
import struct
import wave
from pathlib import Path
from typing import Iterator

MUSICAS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "streaming" / "musicas"

def _gerar_sinal_piloto_wav() -> bytes:
    """Gera um loop acústico suave (acorde harmônico) quando ainda não há MP3 na pasta."""
    sample_rate = 22050
    duracao = 4  # segundos por bloco
    n_samples = sample_rate * duracao
    buf = io.BytesIO()

    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            env = 0.5 * (1 - math.cos(2 * math.pi * (t % 2) / 2))
            sinal = (
                0.22 * math.sin(2 * math.pi * 261.63 * t)
                + 0.16 * math.sin(2 * math.pi * 329.63 * t)
                + 0.14 * math.sin(2 * math.pi * 392.00 * t)
            ) * env
            val = int(max(-32767, min(32767, sinal * 32767)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)

    return buf.getvalue()

def stream_audio_generator() -> Iterator[bytes]:
    """Transmite continuamente os arquivos MP3 de streaming/musicas ou o sinal piloto."""
    while True:
        arquivos = sorted(MUSICAS_DIR.glob("*.mp3")) if MUSICAS_DIR.exists() else []
        if arquivos:
            for mp3 in arquivos:
                with open(mp3, "rb") as f:
                    while chunk := f.read(16384):
                        yield chunk
        else:
            yield _gerar_sinal_piloto_wav()

def obter_faixa_atual() -> str:
    arquivos = sorted(MUSICAS_DIR.glob("*.mp3")) if MUSICAS_DIR.exists() else []
    if arquivos:
        return f"AutoDJ Líder • {arquivos[0].stem}"
    return "Sinal Piloto Digital HD • Adicione MP3 em streaming/musicas"
