import collections
import io
import math
import random
import struct
import time
import wave
from pathlib import Path
from typing import Iterator

BASE_STREAM_DIR = Path(__file__).resolve().parent.parent.parent.parent / "streaming"
MUSICAS_DIR = BASE_STREAM_DIR / "musicas"
VINHETAS_DIR = BASE_STREAM_DIR / "vinhetas"

_estado_autodj = {
    "faixa_atual": "Rádio Líder Búzios • Sinal Digital HD",
    "tipo": "piloto",
    "mic_ao_vivo": False,
    "ultimo_pacote_mic": 0.0,
}

# Fila circular de chunks de áudio enviados pelo microfone do estúdio
_fila_mic: collections.deque[bytes] = collections.deque(maxlen=250)

def _limpar_nome(stem: str) -> str:
    return stem.replace("_", " ").replace("-", " • ").strip()

def ativar_microfone(ativo: bool):
    _estado_autodj["mic_ao_vivo"] = ativo
    if ativo:
        _estado_autodj["ultimo_pacote_mic"] = time.time()
    else:
        _fila_mic.clear()

def injetar_audio_microfone(chunk: bytes):
    _estado_autodj["mic_ao_vivo"] = True
    _estado_autodj["ultimo_pacote_mic"] = time.time()
    _fila_mic.append(chunk)

def microfone_esta_ativo() -> bool:
    if _estado_autodj["mic_ao_vivo"] and (time.time() - _estado_autodj["ultimo_pacote_mic"] > 4.0):
        _estado_autodj["mic_ao_vivo"] = False
        _fila_mic.clear()
    return _estado_autodj["mic_ao_vivo"]

def _gerar_sinal_piloto_wav() -> bytes:
    sample_rate = 22050
    duracao = 4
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

def _transmitir_arquivo(caminho: Path, label: str, tipo: str) -> Iterator[bytes]:
    _estado_autodj["faixa_atual"] = label
    _estado_autodj["tipo"] = tipo
    with open(caminho, "rb") as f:
        while True:
            # Se o locutor abriu o microfone, escoa os pacotes de voz ao vivo primeiro
            if microfone_esta_ativo():
                while _fila_mic:
                    yield _fila_mic.popleft()
                time.sleep(0.05)
                continue

            chunk = f.read(16384)
            if not chunk:
                break
            yield chunk

def stream_audio_generator() -> Iterator[bytes]:
    contador_musicas = 0
    while True:
        if microfone_esta_ativo():
            while _fila_mic:
                yield _fila_mic.popleft()
            time.sleep(0.05)
            continue

        musicas = list(MUSICAS_DIR.glob("*.mp3")) if MUSICAS_DIR.exists() else []
        vinhetas = list(VINHETAS_DIR.glob("*.mp3")) if VINHETAS_DIR.exists() else []

        if musicas:
            random.shuffle(musicas)
            for mp3 in musicas:
                yield from _transmitir_arquivo(mp3, _limpar_nome(mp3.stem), "musica")
                contador_musicas += 1

                if vinhetas and contador_musicas % 2 == 0:
                    vinheta = random.choice(vinhetas)
                    yield from _transmitir_arquivo(
                        vinheta,
                        f"Vinheta • {_limpar_nome(vinheta.stem)}",
                        "vinheta",
                    )
        else:
            _estado_autodj["faixa_atual"] = "Sinal Piloto Digital HD • Adicione MP3 em streaming/musicas"
            _estado_autodj["tipo"] = "piloto"
            yield _gerar_sinal_piloto_wav()

def obter_faixa_atual() -> str:
    if microfone_esta_ativo():
        return "🎙️ LOCUTOR AO VIVO NO ESTÚDIO"
    return _estado_autodj["faixa_atual"]
