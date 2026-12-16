import random
from pathlib import Path

BASE_STREAM_DIR = Path(__file__).resolve().parent.parent.parent.parent / "streaming"
MUSICAS_DIR = BASE_STREAM_DIR / "musicas"
VINHETAS_DIR = BASE_STREAM_DIR / "vinhetas"

MUSICAS_DIR.mkdir(parents=True, exist_ok=True)
VINHETAS_DIR.mkdir(parents=True, exist_ok=True)

_estado_autodj = {
    "indice": 0,
    "faixa_atual": "Rádio Líder Búzios • Sinal Digital HD",
    "pausado": False,
    "mic_ao_vivo": False,
    "fonte_ativa": "autodj",  # "autodj" ou "mesa_externa"
    "url_mesa_externa": "http://localhost:8000/ao-vivo.mp3",
}

def _limpar_nome(stem: str) -> str:
    return stem.replace("_", " ").replace("-", " • ").strip()

def listar_arquivos_acervo() -> dict:
    musicas = sorted([f.name for f in MUSICAS_DIR.glob("*.mp3")])
    vinhetas = sorted([f.name for f in VINHETAS_DIR.glob("*.mp3")])
    return {"musicas": musicas, "vinhetas": vinhetas}

def remover_arquivo_acervo(tipo: str, nome_arquivo: str) -> bool:
    pasta = MUSICAS_DIR if tipo == "musicas" else VINHETAS_DIR if tipo == "vinhetas" else None
    if not pasta:
        return False
    alvo = (pasta / Path(nome_arquivo).name).resolve()
    if alvo.parent == pasta.resolve() and alvo.exists():
        alvo.unlink()
        return True
    return False

def listar_playlist() -> list[Path]:
    musicas = sorted(MUSICAS_DIR.glob("*.mp3"))
    vinhetas = sorted(VINHETAS_DIR.glob("*.mp3"))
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

def configurar_fonte_transmissao(fonte: str, url_externa: str | None = None) -> dict:
    if fonte in {"autodj", "mesa_externa"}:
        _estado_autodj["fonte_ativa"] = fonte
    if url_externa is not None and url_externa.strip():
        _estado_autodj["url_mesa_externa"] = url_externa.strip()
    return obter_estado_mesa()

def comando_autodj(acao: str, valor: float | None = None) -> dict:
    if acao == "pular":
        avancar_faixa()
    elif acao == "pausar":
        _estado_autodj["pausado"] = True
    elif acao == "retomar":
        _estado_autodj["pausado"] = False
    return obter_estado_mesa()

def obter_stream_ativo_url() -> str:
    if _estado_autodj["fonte_ativa"] == "mesa_externa":
        return _estado_autodj["url_mesa_externa"]
    return "/api/stream-piloto"

def obter_faixa_atual() -> str:
    if _estado_autodj["fonte_ativa"] == "mesa_externa":
        return "🎛️ ESTÚDIO PRINCIPAL • Mesa Ao Vivo"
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
        "fonte_ativa": _estado_autodj["fonte_ativa"],
        "url_mesa_externa": _estado_autodj["url_mesa_externa"],
    }
