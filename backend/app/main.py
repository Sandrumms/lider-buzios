import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from .database import get_connection, init_db

app = FastAPI(title="Rádio Líder Búzios API", version="2.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STUDIO_PIN = os.getenv("STUDIO_PIN", "buzios2026")
BASE_DIR = Path(__file__).resolve().parents[2]
STREAMING_DIR = BASE_DIR / "streaming"
MUSICAS_DIR = STREAMING_DIR / "musicas"
VINHETAS_DIR = STREAMING_DIR / "vinhetas"
CAPA_DIR = STREAMING_DIR / "capa"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

MUSICAS_DIR.mkdir(parents=True, exist_ok=True)
VINHETAS_DIR.mkdir(parents=True, exist_ok=True)
CAPA_DIR.mkdir(parents=True, exist_ok=True)

ESTADO_MESA = {
    "pausado": False,
    "pular_flag": False,
    "fonte_ativa": "autodj",
    "url_mesa_externa": "http://217.216.90.116:8000/ao-vivo.mp3",
    "locutor_ao_vivo": False,
    "faixa_atual": "Rádio Líder Búzios - Programação Musical",
}

ouvintes_mic: set[WebSocket] = set()

_CACHE_CLIMA = {"ts": 0.0, "dados": None}
_CACHE_RSS = {"ts": 0.0, "itens": []}


class RecadoIn(BaseModel):
    nome: str
    bairro: str
    mensagem: str


class VotoIn(BaseModel):
    opcao: str


class StatusUpdateIn(BaseModel):
    programa_atual: str
    locutor: str
    tocando_agora: str
    frequencia: str
    estudio_cam_ativa: bool
    portico: Optional[str] = None
    estrada_usina: Optional[str] = None
    centro: Optional[str] = None


class NoticiaIn(BaseModel):
    bairro: str
    titulo: str
    resumo: str
    url: Optional[str] = ""


class EnqueteIn(BaseModel):
    pergunta: str
    opcao_a: str
    opcao_b: str
    opcao_c: str


class ComandoAutoDjIn(BaseModel):
    acao: str
    valor: Optional[float] = None


class FonteTransmissaoIn(BaseModel):
    fonte: str
    url_externa: Optional[str] = None


def verificar_pin(x_studio_pin: Optional[str]):
    if not x_studio_pin or x_studio_pin != STUDIO_PIN:
        raise HTTPException(status_code=401, detail="PIN do estúdio inválido.")


def _listar_mp3(pasta: Path) -> list[str]:
    if not pasta.exists():
        return []
    return sorted([f.name for f in pasta.glob("*.mp3") if f.is_file()])


def _obter_playlist_intercalada() -> list[tuple[str, Path]]:
    musicas = [MUSICAS_DIR / m for m in _listar_mp3(MUSICAS_DIR)]
    vinhetas = [VINHETAS_DIR / v for v in _listar_mp3(VINHETAS_DIR)]
    if not musicas:
        return []
    if not vinhetas:
        return [("musica", m) for m in musicas]

    fila = []
    v_idx = 0
    for i, m in enumerate(musicas):
        fila.append(("musica", m))
        if (i + 1) % 2 == 0:
            fila.append(("vinheta", vinhetas[v_idx % len(vinhetas)]))
            v_idx += 1
    return fila


def _formatar_nome_faixa(arquivo: Path, tipo: str) -> str:
    nome = arquivo.stem.replace("_", " ").replace("-", " - ")
    nome = re.sub(r"\s+", " ", nome).strip()
    if tipo == "vinheta":
        return f"Vinheta • {nome}"
    return nome


def _traduzir_wmo(code: int) -> tuple[str, str]:
    # Retorna (descricao, categoria_visual: sol | parcialmente_nublado | nublado | chuva | tempestade)
    if code == 0:
        return ("Céu limpo e sol", "sol")
    if code in (1, 2):
        return ("Sol com poucas nuvens", "parcialmente_nublado")
    if code == 3:
        return ("Céu nublado", "nublado")
    if code in (45, 48):
        return ("Neblina costeira", "nublado")
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return ("Pancadas de chuva", "chuva")
    if code in (95, 96, 99):
        return ("Trovoadas na península", "tempestade")
    return ("Tempo firme", "parcialmente_nublado")


def _direcao_vento(graus: float) -> str:
    dirs = ["N", "NE", "L", "SE", "S", "SO", "O", "NO"]
    idx = int((graus + 22.5) // 45) % 8
    return dirs[idx]


def _calcular_mare_aproximada() -> str:
    hora = datetime.now().hour + datetime.now().minute / 60.0
    ciclo = (hora % 12.4) / 12.4
    if ciclo < 0.25:
        return "Subindo (Enchente)"
    if ciclo < 0.50:
        return "Maré Alta"
    if ciclo < 0.75:
        return "Descendo (Vazante)"
    return "Maré Baixa"


def _calcular_transito_dinamico(hora_atual: int, dia_semana: int, chovendo: bool) -> dict:
    fim_de_semana = dia_semana in (4, 5, 6)
    pico_manha = 7 <= hora_atual <= 9
    pico_tarde = 17 <= hora_atual <= 19
    movimento_praia = 10 <= hora_atual <= 16 and fim_de_semana

    if pico_tarde or (fim_de_semana and 16 <= hora_atual <= 21):
        portico = "Intenso" if chovendo else "Moderado"
        usina = "Intenso"
        centro = "Intenso"
    elif pico_manha or movimento_praia or chovendo:
        portico = "Moderado"
        usina = "Intenso" if chovendo else "Moderado"
        centro = "Moderado"
    else:
        portico = "Livre"
        usina = "Livre"
        centro = "Livre"

    return {
        "portico": portico,
        "estrada_usina": usina,
        "centro": centro,
    }


def _consultar_clima_real() -> dict:
    agora_ts = time.time()
    if _CACHE_CLIMA["dados"] and (agora_ts - _CACHE_CLIMA["ts"] < 600):
        return _CACHE_CLIMA["dados"]

    bairros_coords = {
        "Centro": (-22.7469, -41.8817, 0.0, 0.45),
        "Geribá": (-22.7786, -41.9114, -0.4, 1.35),
        "Ferradura": (-22.7689, -41.8831, -0.2, 0.40),
        "Manguinhos": (-22.7682, -41.9061, 0.0, 0.55),
        "Tucuns": (-22.7933, -41.9286, -0.5, 1.45),
        "Rasa": (-22.7431, -41.9469, 0.3, 0.65),
    }

    try:
        url_clima = (
            "https://api.open-meteo.com/v1/forecast?"
            "latitude=-22.7528&longitude=-41.8848"
            "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,wind_direction_10m,is_day"
            "&timezone=America%2FSao_Paulo"
        )
        req = urllib.request.Request(url_clima, headers={"User-Agent": "RadioLiderBuzios/2.2"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            clima_json = __import__("json").loads(resp.read().decode("utf-8"))

        cur = clima_json.get("current", {})
        temp_base = float(cur.get("temperature_2m", 26.0))
        sens_base = float(cur.get("apparent_temperature", temp_base + 1.5))
        umid_base = int(cur.get("relative_humidity_2m", 72))
        wmo = int(cur.get("weather_code", 1))
        is_day = int(cur.get("is_day", 1)) == 1
        vento_vel = float(cur.get("wind_speed_10m", 16.0))
        vento_dir = _direcao_vento(float(cur.get("wind_direction_10m", 65.0)))
        condicao_txt, categoria_clima = _traduzir_wmo(wmo)
        chovendo = categoria_clima in ("chuva", "tempestade")

        onda_base = 0.9
        periodo_base = 9
        try:
            url_mar = (
                "https://marine-api.open-meteo.com/v1/marine?"
                "latitude=-22.7850&longitude=-41.9150"
                "&current=wave_height,wave_period"
                "&timezone=America%2FSao_Paulo"
            )
            req_m = urllib.request.Request(url_mar, headers={"User-Agent": "RadioLiderBuzios/2.2"})
            with urllib.request.urlopen(req_m, timeout=5) as resp_m:
                mar_json = __import__("json").loads(resp_m.read().decode("utf-8"))
                m_cur = mar_json.get("current", {})
                if m_cur.get("wave_height") is not None:
                    onda_base = float(m_cur["wave_height"])
                if m_cur.get("wave_period") is not None:
                    periodo_base = int(round(float(m_cur["wave_period"])))
        except Exception:
            pass

        bairros_detalhes = {}
        for nome_b, (_, _, delta_t, fator_onda) in bairros_coords.items():
            t_b = round(temp_base + delta_t)
            s_b = round(sens_base + delta_t)
            v_b = round(vento_vel * (1.18 if nome_b in ("Geribá", "Tucuns", "Rasa") else 0.92))
            onda_b = round(max(0.2, onda_base * fator_onda), 1)
            bairros_detalhes[nome_b] = {
                "temperatura_c": t_b,
                "sensacao_c": s_b,
                "umidade": umid_base,
                "condicao": condicao_txt,
                "categoria_clima": categoria_clima,
                "is_day": is_day,
                "vento": f"{vento_dir} {v_b} km/h",
                "ondas": f"{onda_b}m • {periodo_base}s",
            }

        agora = datetime.now()
        dados = {
            "cidade": "Armação dos Búzios - RJ",
            "atualizado_em": agora.strftime("%H:%M"),
            "temperatura_c": round(temp_base),
            "sensacao_c": round(sens_base),
            "condicao": condicao_txt,
            "categoria_clima": categoria_clima,
            "is_day": is_day,
            "vento": f"{vento_dir} {round(vento_vel)} km/h",
            "ondas": f"{round(onda_base, 1)}m • {periodo_base}s",
            "mare": _calcular_mare_aproximada(),
            "transito": _calcular_transito_dinamico(agora.hour, agora.weekday(), chovendo),
            "bairros": bairros_detalhes,
            "fonte": "Open-Meteo",
        }
        _CACHE_CLIMA["ts"] = agora_ts
        _CACHE_CLIMA["dados"] = dados
        return dados
    except Exception:
        agora = datetime.now()
        is_day = 6 <= agora.hour < 18
        fallback_bairros = {
            b: {
                "temperatura_c": 26,
                "sensacao_c": 28,
                "umidade": 70,
                "condicao": "Parcialmente nublado",
                "categoria_clima": "parcialmente_nublado",
                "is_day": is_day,
                "vento": "NE 16 km/h",
                "ondas": f"{onda}m • 9s",
            }
            for b, onda in [("Centro", 0.4), ("Geribá", 1.2), ("Ferradura", 0.3), ("Manguinhos", 0.5), ("Tucuns", 1.3), ("Rasa", 0.6)]
        }
        return {
            "cidade": "Armação dos Búzios - RJ",
            "atualizado_em": agora.strftime("%H:%M"),
            "temperatura_c": 26,
            "sensacao_c": 28,
            "condicao": "Parcialmente nublado",
            "categoria_clima": "parcialmente_nublado",
            "is_day": is_day,
            "vento": "NE 16 km/h",
            "ondas": "0.8m • 9s",
            "mare": _calcular_mare_aproximada(),
            "transito": _calcular_transito_dinamico(agora.hour, agora.weekday(), False),
            "bairros": fallback_bairros,
            "fonte": "Estimativa Local",
        }


def _detectar_bairro_noticia(texto: str) -> str:
    t = texto.lower()
    if "gerib" in t:
        return "Geribá"
    if "manguinhos" in t or "porto da barra" in t:
        return "Manguinhos"
    if "tucuns" in t:
        return "Tucuns"
    if "rasa" in t or "marina" in t:
        return "Rasa"
    if "cem bra" in t:
        return "Cem Braças"
    if "ferradura" in t:
        return "Ferradura"
    if "orla bardot" in t or "rua das pedras" in t or "centro" in t or "prefeitura" in t:
        return "Centro"
    return "Búzios"


def _buscar_noticias_rss_buzios() -> list[dict]:
    agora_ts = time.time()
    if _CACHE_RSS["itens"] and (agora_ts - _CACHE_RSS["ts"] < 900):
        return _CACHE_RSS["itens"]

    rss_url = "https://news.google.com/rss/search?q=%22Arma%C3%A7%C3%A3o+dos+B%C3%BAzios%22+OR+%22B%C3%BAzios%22+RJ&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    itens_coletados = []
    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "RadioLiderBuzios/2.2"})
        with urllib.request.urlopen(req, timeout=7) as resp:
            xml_bytes = resp.read()

        root = ET.fromstring(xml_bytes)
        for idx, item in enumerate(root.findall(".//item")[:14]):
            titulo_raw = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc_raw = (item.findtext("description") or "").strip()

            fonte = "Portal Regional"
            if " - " in titulo_raw:
                partes = titulo_raw.rsplit(" - ", 1)
                titulo_limpo = partes[0].strip()
                fonte = partes[1].strip()
            else:
                titulo_limpo = titulo_raw

            resumo_limpo = re.sub(r"<[^>]+>", " ", desc_raw)
            resumo_limpo = re.sub(r"\s+", " ", resumo_limpo).strip()
            if not resumo_limpo or len(resumo_limpo) < 20:
                resumo_limpo = f"Cobertura local de Armação dos Búzios. Fonte: {fonte}."
            else:
                resumo_limpo = f"{resumo_limpo[:210]}... • Fonte: {fonte}"

            bairro_det = _detectar_bairro_noticia(f"{titulo_limpo} {resumo_limpo}")
            itens_coletados.append({
                "id": 9000 + idx,
                "bairro": bairro_det,
                "titulo": titulo_limpo,
                "resumo": resumo_limpo,
                "url": link,
                "publicado_em": datetime.now().strftime("%d/%m • %H:%M"),
                "automatica": True,
            })

        if itens_coletados:
            _CACHE_RSS["ts"] = agora_ts
            _CACHE_RSS["itens"] = itens_coletados
    except Exception:
        pass

    return _CACHE_RSS["itens"]


def _programa_ativo_agora() -> tuple[str, str]:
    hora_atual = datetime.now().hour
    conn = get_connection()
    rows = conn.execute("SELECT * FROM programacao ORDER BY id ASC").fetchall()
    conn.close()
    for r in rows:
        ini, fim = r["hora_inicio"], r["hora_fim"]
        ativo = (ini <= hora_atual < fim) if ini < fim else (hora_atual >= ini or hora_atual < fim)
        if ativo:
            return r["programa"], r["apresentador"]
    return "Rádio Líder Búzios", "Estúdio 1 - Ao Vivo"


@app.on_event("startup")
def on_startup():
    init_db()
    musicas = _listar_mp3(MUSICAS_DIR)
    if musicas:
        ESTADO_MESA["faixa_atual"] = _formatar_nome_faixa(MUSICAS_DIR / musicas[0], "musica")


@app.get("/api/health")
def health():
    return {"status": "online", "emissora": "Rádio Líder Búzios"}


@app.get("/api/capa-buzios")
def obter_capa_buzios():
    for ext in ("jpg", "jpeg", "png", "webp"):
        arq = CAPA_DIR / f"capa.{ext}"
        if arq.exists():
            return FileResponse(arq)
    raise HTTPException(status_code=404, detail="Nenhuma foto personalizada enviada.")


@app.post("/api/capa-buzios")
async def upload_capa_buzios(
    arquivo: UploadFile = File(...),
    x_studio_pin: Optional[str] = Header(default=None),
):
    verificar_pin(x_studio_pin)
    ext = Path(arquivo.filename or "capa.jpg").suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="Envie uma foto JPG, PNG ou WEBP.")

    for old in CAPA_DIR.glob("capa.*"):
        old.unlink(missing_ok=True)

    destino = CAPA_DIR / f"capa{ext}"
    conteudo = await arquivo.read()
    destino.write_bytes(conteudo)
    return {"ok": True, "url": f"/api/capa-buzios?t={int(time.time())}"}


@app.get("/api/status")
def get_status():
    conn = get_connection()
    row = conn.execute("SELECT * FROM radio_status WHERE id = 1").fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Status não encontrado")

    data = dict(row)
    prog_grade, locutor_grade = _programa_ativo_agora()

    if ESTADO_MESA["fonte_ativa"] == "mesa_externa":
        data["stream_audio_url"] = ESTADO_MESA["url_mesa_externa"]
        data["tocando_agora"] = "Transmissão Ao Vivo • Mesa Estúdio Edson Ramos"
    else:
        data["stream_audio_url"] = "/api/stream-piloto"
        data["programa_atual"] = prog_grade
        data["locutor"] = locutor_grade
        if ESTADO_MESA["locutor_ao_vivo"]:
            data["tocando_agora"] = f"AO VIVO NO MICROFONE • {data['locutor']}"
        else:
            data["tocando_agora"] = ESTADO_MESA["faixa_atual"]

    data["tem_capa_personalizada"] = any(CAPA_DIR.glob("capa.*"))
    data["mesa"] = {
        "pausado": ESTADO_MESA["pausado"],
        "fonte_ativa": ESTADO_MESA["fonte_ativa"],
        "url_mesa_externa": ESTADO_MESA["url_mesa_externa"],
        "locutor_ao_vivo": ESTADO_MESA["locutor_ao_vivo"],
    }
    return data


@app.put("/api/status")
def update_status(payload: StatusUpdateIn, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    conn = get_connection()
    conn.execute(
        """
        UPDATE radio_status
        SET programa_atual = ?, locutor = ?, tocando_agora = ?, frequencia = ?, estudio_cam_ativa = ?,
            portico = COALESCE(?, portico),
            estrada_usina = COALESCE(?, estrada_usina),
            centro = COALESCE(?, centro),
            atualizado_em = datetime('now', 'localtime')
        WHERE id = 1
        """,
        (
            payload.programa_atual.strip(),
            payload.locutor.strip(),
            payload.tocando_agora.strip(),
            payload.frequencia.strip(),
            1 if payload.estudio_cam_ativa else 0,
            payload.portico,
            payload.estrada_usina,
            payload.centro,
        ),
    )
    conn.commit()
    conn.close()
    return get_status()


@app.post("/api/autodj/comando")
def comando_autodj(payload: ComandoAutoDjIn, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    acao = payload.acao.lower().strip()
    if acao == "pausar":
        ESTADO_MESA["pausado"] = True
    elif acao == "retomar":
        ESTADO_MESA["pausado"] = False
    elif acao == "pular":
        ESTADO_MESA["pausado"] = False
        ESTADO_MESA["pular_flag"] = True
    else:
        raise HTTPException(status_code=400, detail="Ação inválida.")
    return {"ok": True, "mesa": ESTADO_MESA}


@app.post("/api/transmissao/fonte")
def alterar_fonte_transmissao(payload: FonteTransmissaoIn, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    if payload.fonte not in ("autodj", "mesa_externa"):
        raise HTTPException(status_code=400, detail="Fonte inválida.")
    ESTADO_MESA["fonte_ativa"] = payload.fonte
    if payload.url_externa and payload.url_externa.strip():
        ESTADO_MESA["url_mesa_externa"] = payload.url_externa.strip()
    return get_status()


@app.get("/api/acervo")
def listar_acervo(x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    return {
        "musicas": _listar_mp3(MUSICAS_DIR),
        "vinhetas": _listar_mp3(VINHETAS_DIR),
    }


@app.post("/api/acervo/upload")
async def upload_acervo(
    tipo: str = Form(...),
    arquivo: UploadFile = File(...),
    x_studio_pin: Optional[str] = Header(default=None),
):
    verificar_pin(x_studio_pin)
    if tipo not in ("musicas", "vinhetas"):
        raise HTTPException(status_code=400, detail="Tipo deve ser 'musicas' ou 'vinhetas'.")
    if not arquivo.filename or not arquivo.filename.lower().endswith(".mp3"):
        raise HTTPException(status_code=400, detail="Envie apenas arquivos .mp3.")

    nome_seguro = re.sub(r"[^a-zA-Z0-9._ -]", "_", Path(arquivo.filename).name)
    destino = (MUSICAS_DIR if tipo == "musicas" else VINHETAS_DIR) / nome_seguro
    conteudo = await arquivo.read()
    destino.write_bytes(conteudo)

    return {
        "ok": True,
        "arquivo": nome_seguro,
        "musicas": _listar_mp3(MUSICAS_DIR),
        "vinhetas": _listar_mp3(VINHETAS_DIR),
    }


@app.delete("/api/acervo/{tipo}/{nome_arquivo}")
def remover_arquivo_acervo(
    tipo: str,
    nome_arquivo: str,
    x_studio_pin: Optional[str] = Header(default=None),
):
    verificar_pin(x_studio_pin)
    if tipo not in ("musicas", "vinhetas"):
        raise HTTPException(status_code=400, detail="Tipo inválido.")
    alvo = (MUSICAS_DIR if tipo == "musicas" else VINHETAS_DIR) / Path(nome_arquivo).name
    if alvo.exists():
        alvo.unlink()
    return {
        "ok": True,
        "musicas": _listar_mp3(MUSICAS_DIR),
        "vinhetas": _listar_mp3(VINHETAS_DIR),
    }


@app.websocket("/ws/microfone")
async def websocket_microfone(websocket: WebSocket, pin: str = ""):
    if pin != STUDIO_PIN:
        await websocket.close(code=4001)
        return

    await websocket.accept()
    ESTADO_MESA["locutor_ao_vivo"] = True
    try:
        while True:
            chunk = await websocket.receive_bytes()
            mortos = []
            for ouvinte in list(ouvintes_mic):
                try:
                    await ouvinte.send_bytes(chunk)
                except Exception:
                    mortos.append(ouvinte)
            for m in mortos:
                ouvintes_mic.discard(m)
    except WebSocketDisconnect:
        pass
    finally:
        ESTADO_MESA["locutor_ao_vivo"] = False


@app.websocket("/ws/ouvir-mic")
async def websocket_ouvir_microfone(websocket: WebSocket):
    await websocket.accept()
    ouvintes_mic.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ouvintes_mic.discard(websocket)


@app.get("/api/buzios-agora")
def buzios_agora():
    return _consultar_clima_real()


@app.get("/api/programacao")
def listar_programacao():
    hora_atual = datetime.now().hour
    conn = get_connection()
    rows = conn.execute("SELECT * FROM programacao ORDER BY id ASC").fetchall()
    conn.close()

    lista = []
    for r in rows:
        item = dict(r)
        ini, fim = item["hora_inicio"], item["hora_fim"]
        if ini < fim:
            item["no_ar_agora"] = ini <= hora_atual < fim
        else:
            item["no_ar_agora"] = hora_atual >= ini or hora_atual < fim
        lista.append(item)
    return lista


@app.get("/api/enquete")
def get_enquete():
    conn = get_connection()
    row = conn.execute("SELECT * FROM enquetes WHERE ativa = 1 ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Nenhuma enquete ativa")
    return dict(row)


@app.post("/api/enquete/votar")
def votar_enquete(payload: VotoIn):
    opcao = payload.opcao.lower().strip()
    if opcao not in ("a", "b", "c"):
        raise HTTPException(status_code=400, detail="Opção inválida. Use a, b ou c.")

    coluna = f"votos_{opcao}"
    conn = get_connection()
    conn.execute(f"UPDATE enquetes SET {coluna} = {coluna} + 1 WHERE ativa = 1")
    conn.commit()
    row = conn.execute("SELECT * FROM enquetes WHERE ativa = 1 ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    return dict(row)


@app.put("/api/enquete")
def criar_nova_enquete(payload: EnqueteIn, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    conn = get_connection()
    conn.execute("UPDATE enquetes SET ativa = 0")
    conn.execute(
        """
        INSERT INTO enquetes (pergunta, opcao_a, opcao_b, opcao_c, votos_a, votos_b, votos_c, ativa)
        VALUES (?, ?, ?, ?, 0, 0, 0, 1)
        """,
        (payload.pergunta.strip(), payload.opcao_a.strip(), payload.opcao_b.strip(), payload.opcao_c.strip()),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM enquetes WHERE ativa = 1 ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    return dict(row)


@app.get("/api/noticias")
def listar_noticias(bairro: Optional[str] = None):
    conn = get_connection()
    if bairro and bairro != "Todos":
        rows = conn.execute(
            "SELECT * FROM noticias WHERE bairro = ? ORDER BY id DESC LIMIT 15",
            (bairro,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM noticias ORDER BY id DESC LIMIT 15").fetchall()
    conn.close()
    manuais = [dict(r) for r in rows]

    automaticas = _buscar_noticias_rss_buzios()
    if bairro and bairro != "Todos":
        automaticas = [n for n in automaticas if n["bairro"].lower() == bairro.lower()]

    combinadas = automaticas + manuais
    return combinadas[:18]


@app.post("/api/noticias")
def criar_noticia(payload: NoticiaIn, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    if not payload.titulo.strip() or not payload.resumo.strip():
        raise HTTPException(status_code=400, detail="Título e resumo são obrigatórios.")

    agora = datetime.now().strftime("%d/%m • %H:%M")
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO noticias (bairro, titulo, resumo, url, publicado_em) VALUES (?, ?, ?, ?, ?)",
        (payload.bairro.strip(), payload.titulo.strip(), payload.resumo.strip(), (payload.url or "").strip(), agora),
    )
    conn.commit()
    novo = conn.execute("SELECT * FROM noticias WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return dict(novo)


@app.delete("/api/noticias/{noticia_id}")
def apagar_noticia(noticia_id: int, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    conn = get_connection()
    conn.execute("DELETE FROM noticias WHERE id = ?", (noticia_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/recados")
def listar_recados():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM recados ORDER BY id DESC LIMIT 30").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/recados")
def criar_recado(payload: RecadoIn):
    if not payload.nome.strip() or not payload.mensagem.strip():
        raise HTTPException(status_code=400, detail="Nome e mensagem são obrigatórios.")

    hora_atual = datetime.now().strftime("%H:%M")
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO recados (nome, bairro, mensagem, hora) VALUES (?, ?, ?, ?)",
        (payload.nome.strip()[:40], payload.bairro.strip()[:40], payload.mensagem.strip()[:280], hora_atual),
    )
    conn.commit()
    novo = conn.execute("SELECT * FROM recados WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return dict(novo)


@app.delete("/api/recados/{recado_id}")
def apagar_recado(recado_id: int, x_studio_pin: Optional[str] = Header(default=None)):
    verificar_pin(x_studio_pin)
    conn = get_connection()
    conn.execute("DELETE FROM recados WHERE id = ?", (recado_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.api_route("/api/stream-piloto", methods=["GET", "HEAD"])
def stream_piloto():
    fila = _obter_playlist_intercalada()
    if not fila:
        raise HTTPException(status_code=404, detail="Nenhum arquivo MP3 encontrado em streaming/musicas.")

    def iter_audio():
        idx = 0
        while True:
            fila_atual = _obter_playlist_intercalada()
            if not fila_atual:
                time.sleep(1)
                continue

            tipo, arquivo = fila_atual[idx % len(fila_atual)]
            ESTADO_MESA["faixa_atual"] = _formatar_nome_faixa(arquivo, tipo)

            with open(arquivo, "rb") as f:
                while True:
                    if ESTADO_MESA["pular_flag"]:
                        ESTADO_MESA["pular_flag"] = False
                        break

                    if ESTADO_MESA["pausado"]:
                        time.sleep(0.25)
                        continue

                    chunk = f.read(16384)
                    if not chunk:
                        break
                    yield chunk
                    time.sleep(0.04)

            idx += 1

    return StreamingResponse(
        iter_audio(),
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Accept-Ranges": "none",
        },
    )


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        file_path = FRONTEND_DIST / full_path
        if full_path and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIST / "index.html")
