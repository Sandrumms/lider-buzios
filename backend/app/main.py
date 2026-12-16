from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Header, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import os

from app.database import get_conn, init_db
from app.services.weather import obter_dados_buzios
from app.services.autodj import (
    obter_arquivo_atual,
    avancar_faixa,
    obter_faixa_atual,
    injetar_audio_microfone,
    ativar_microfone,
    microfone_esta_ativo,
    comando_autodj,
    obter_estado_mesa,
)

STUDIO_PIN = os.getenv("STUDIO_PIN", "buzios2026")
TZ_BR = timezone(timedelta(hours=-3))

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with get_conn() as conn:
        conn.execute("UPDATE radio_status SET stream_audio_url = '/api/stream-piloto' WHERE id = 1")
    yield

app = FastAPI(title="Rádio Líder Búzios API", version="1.5.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class ShoutoutIn(BaseModel):
    nome: str
    bairro: str
    mensagem: str

class StatusUpdateIn(BaseModel):
    programa_atual: str
    locutor: str
    tocando_agora: str
    frequencia: str
    estudio_cam_ativa: bool
    portico: str
    estrada_usina: str
    centro: str

class NoticiaIn(BaseModel):
    bairro: str
    titulo: str
    resumo: str

class VotoIn(BaseModel):
    opcao: str

class EnqueteUpdateIn(BaseModel):
    pergunta: str
    opcao_a: str
    opcao_b: str
    opcao_c: str

class AutoDjComandoIn(BaseModel):
    acao: str
    valor: float | None = None

def _verificar_pin(x_studio_pin: str | None):
    if x_studio_pin != STUDIO_PIN:
        raise HTTPException(status_code=401, detail="PIN do estúdio inválido")

@app.get("/api/stream-piloto")
def stream_piloto():
    arquivo = obter_arquivo_atual()
    if not arquivo or not arquivo.exists():
        raise HTTPException(status_code=404, detail="Nenhum arquivo MP3 encontrado em streaming/musicas")
    return FileResponse(path=arquivo, media_type="audio/mpeg", filename=arquivo.name)

@app.post("/api/autodj/proxima")
def proxima_faixa_publica():
    nova = avancar_faixa()
    return {"faixa_atual": nova}

@app.post("/api/autodj/comando")
def post_comando_autodj(payload: AutoDjComandoIn, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    return comando_autodj(payload.acao, payload.valor)

@app.websocket("/ws/microfone")
async def websocket_microfone(websocket: WebSocket, pin: str = ""):
    if pin != STUDIO_PIN:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    ativar_microfone(True)
    try:
        while True:
            await websocket.receive_bytes()
            injetar_audio_microfone(b"")
    except (WebSocketDisconnect, Exception):
        ativar_microfone(False)

@app.get("/api/status")
def get_radio_status():
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM radio_status WHERE id = 1").fetchone()
        data = dict(row)
        data["emissora"] = "Rádio Líder Búzios"
        data["no_ar"] = bool(data["no_ar"])
        data["estudio_cam_ativa"] = bool(data["estudio_cam_ativa"])
        data["mesa"] = obter_estado_mesa()
        data["tocando_agora"] = obter_faixa_atual()
        return data

@app.put("/api/status")
def update_radio_status(payload: StatusUpdateIn, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    with get_conn() as conn:
        conn.execute("""
            UPDATE radio_status
            SET programa_atual = ?, locutor = ?, tocando_agora = ?, frequencia = ?,
                estudio_cam_ativa = ?, portico = ?, estrada_usina = ?, centro = ?
            WHERE id = 1
        """, (
            payload.programa_atual.strip(),
            payload.locutor.strip(),
            payload.tocando_agora.strip(),
            payload.frequencia.strip(),
            1 if payload.estudio_cam_ativa else 0,
            payload.portico.strip(),
            payload.estrada_usina.strip(),
            payload.centro.strip(),
        ))
    return get_radio_status()

@app.get("/api/buzios-agora")
async def get_buzios_agora():
    dados = await obter_dados_buzios()
    with get_conn() as conn:
        row = conn.execute("SELECT portico, estrada_usina, centro FROM radio_status WHERE id = 1").fetchone()
        if row:
            dados["transito"] = dict(row)
    return dados

@app.get("/api/programacao")
def get_programacao():
    hora_atual = datetime.now(TZ_BR).hour
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM programacao ORDER BY id ASC").fetchall()
        lista = []
        for r in rows:
            item = dict(r)
            ini, fim = item["hora_inicio"], item["hora_fim"]
            ao_vivo = (ini <= hora_atual < fim) if ini < fim else (hora_atual >= ini or hora_atual < fim)
            item["no_ar_agora"] = ao_vivo
            lista.append(item)
        return lista

@app.get("/api/enquete")
def get_enquete():
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM enquete WHERE id = 1").fetchone()
        return dict(row)

@app.post("/api/enquete/votar")
def votar_enquete(voto: VotoIn):
    op = voto.opcao.lower().strip()
    if op not in {"a", "b", "c"}:
        raise HTTPException(status_code=400, detail="Opção inválida")
    coluna = f"votos_{op}"
    with get_conn() as conn:
        conn.execute(f"UPDATE enquete SET {coluna} = {coluna} + 1 WHERE id = 1")
        row = conn.execute("SELECT * FROM enquete WHERE id = 1").fetchone()
        return dict(row)

@app.put("/api/enquete")
def atualizar_enquete(payload: EnqueteUpdateIn, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    with get_conn() as conn:
        conn.execute("""
            UPDATE enquete
            SET pergunta = ?, opcao_a = ?, votos_a = 0, opcao_b = ?, votos_b = 0, opcao_c = ?, votos_c = 0
            WHERE id = 1
        """, (
            payload.pergunta.strip(),
            payload.opcao_a.strip(),
            payload.opcao_b.strip(),
            payload.opcao_c.strip(),
        ))
        row = conn.execute("SELECT * FROM enquete WHERE id = 1").fetchone()
        return dict(row)

@app.get("/api/noticias")
def get_noticias(bairro: str | None = None):
    with get_conn() as conn:
        if bairro and bairro.lower() != "todos":
            rows = conn.execute(
                "SELECT * FROM noticias WHERE LOWER(bairro) = LOWER(?) ORDER BY id DESC",
                (bairro,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM noticias ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/noticias")
def criar_noticia(noticia: NoticiaIn, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    agora = f"Hoje, {datetime.now(TZ_BR).strftime('%H:%M')}"
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO noticias (bairro, titulo, resumo, publicado_em) VALUES (?, ?, ?, ?)",
            (noticia.bairro.strip(), noticia.titulo.strip(), noticia.resumo.strip(), agora),
        )
        row = conn.execute("SELECT * FROM noticias WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

@app.delete("/api/noticias/{noticia_id}")
def deletar_noticia(noticia_id: int, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    with get_conn() as conn:
        conn.execute("DELETE FROM noticias WHERE id = ?", (noticia_id,))
    return {"ok": True}

@app.get("/api/recados")
def listar_recados():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM recados ORDER BY id DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/recados")
def enviar_recado(recado: ShoutoutIn):
    hora = datetime.now(TZ_BR).strftime("%H:%M")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO recados (nome, bairro, mensagem, hora) VALUES (?, ?, ?, ?)",
            (recado.nome.strip()[:40], recado.bairro.strip()[:40], recado.mensagem.strip()[:220], hora),
        )
        row = conn.execute("SELECT * FROM recados WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

@app.delete("/api/recados/{recado_id}")
def deletar_recado(recado_id: int, x_studio_pin: str | None = Header(default=None)):
    _verificar_pin(x_studio_pin)
    with get_conn() as conn:
        conn.execute("DELETE FROM recados WHERE id = ?", (recado_id,))
    return {"ok": True}
