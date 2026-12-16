import random
from pathlib import Path

BASE_STREAM_DIR = Path(__file__).resolve().parent.parent.parent.parent / "streaming"
MUSICAS_DIR = BASE_STREAM_DIR / "musicas"
VINHETAS_DIR = BASE_STREAM_DIR / "vinhetas"

_estado_autodj = {
    "indice": 0,
    "faixa_atual": "Rádio Líder Búzios • Sinal Digital HD",
    "pausado": False,
    "mic_ao_vivo": False,
}

def _limpar_nome(stem: str) -> str:
    return stem.replace("_", " ").replace("-", " • ").strip()

def listar_playlist() -> list[Path]:
    musicas = sorted(MUSICAS_DIR.glob("*.mp3")) if MUSICAS_DIR.exists() else []
    vinhetas = sorted(VINHETAS_DIR.glob("*.mp3")) if VINHETAS_DIR.exists() else []
    if not musicas:
        return []
    lista = []
    for i, m in enumerate(musicas):
        lista.append(m)
        if vinhetas and (i + 1) % 2 == 0:
            lista.append(random.choice(vinhetas))
    return lista

def obter_arquivo_atual() -> Path | None:
    playlist = listar_playlist()
    if not playlist:
        return None
    idx = _estado_autodj["indice"] % len(playlist)
    caminho = playlist[idx]
    _estado_autodj["faixa_atual"] = _limpar_nome(caminho.stem)
    return caminho

def avancar_faixa() -> str:
    _estado_autodj["indice"] += 1
    arq = obter_arquivo_atual()
    return _limpar_nome(arq.stem) if arq else "Sem faixas na pasta streaming/musicas"

def ativar_microfone(ativo: bool):
    _estado_autodj["mic_ao_vivo"] = ativo

def injetar_audio_microfone(chunk: bytes):
    _estado_autodj["mic_ao_vivo"] = True

def microfone_esta_ativo() -> bool:
    return _estado_autodj["mic_ao_vivo"]

def comando_autodj(acao: str, valor: float | None = None) -> dict:
    if acao == "pular":
        avancar_faixa()
    elif acao == "pausar":
        _estado_autodj["pausado"] = True
    elif acao == "retomar":
        _estado_autodj["pausado"] = False
    return obter_estado_mesa()

def obter_faixa_atual() -> str:
    arq = obter_arquivo_atual()
    nome = _limpar_nome(arq.stem) if arq else "Adicione arquivos .mp3 em streaming/musicas"
    if _estado_autodj["mic_ao_vivo"]:
        return f"🎙️ LOCUTOR AO VIVO • Fundo: {nome}"
    if _estado_autodj["pausado"]:
        return f"⏸️ Pausado • {nome}"
    return nome

def obter_estado_mesa() -> dict:
    return {
        "faixa_atual": obter_faixa_atual(),
        "mic_ao_vivo": _estado_autodj["mic_ao_vivo"],
        "pausado": _estado_autodj["pausado"],
    }
