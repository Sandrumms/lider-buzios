import re
import time
from datetime import datetime, timezone, timedelta
from html import unescape
import feedparser
import httpx
from app.database import get_conn

TZ_BR = timezone(timedelta(hours=-3))
_ultimo_sync = 0.0

FEEDS_BUZIOS = [
    "https://news.google.com/rss/search?q=%22Arma%C3%A7%C3%A3o+dos+B%C3%BAzios%22+OR+%22B%C3%BAzios%22+RJ&hl=pt-BR&gl=BR&ceid=BR:pt-419",
]

PALAVRAS_BAIRROS = {
    "Centro": ["centro", "rua das pedras", "orla bardot", "armação", "canto", "ossos", "azedinha", "brava"],
    "Geribá": ["geribá", "geriba", "ferradurinha"],
    "Manguinhos": ["manguinhos", "porto da barra"],
    "Tucuns": ["tucuns", "morro de tucuns"],
    "Rasa": ["rasa", "marina", "baía formosa", "baia formosa", "maria joaquina"],
    "Cem Braças": ["cem braças", "cem bracas", "capão", "capao", "são josé", "sao jose"],
}

def _limpar_html(texto: str) -> str:
    sem_tags = re.sub(r"<[^>]+>", " ", unescape(texto or ""))
    return re.sub(r"\s+", " ", sem_tags).strip()

def _identificar_bairro(texto: str) -> str:
    low = texto.lower()
    for bairro, termos in PALAVRAS_BAIRROS.items():
        if any(t in low for t in termos):
            return bairro
    return "Búzios"

async def sincronizar_noticias_automaticas(forcar: bool = False) -> int:
    global _ultimo_sync
    agora_ts = time.time()
    if not forcar and (agora_ts - _ultimo_sync < 900):  # a cada 15 minutos
        return 0

    _ultimo_sync = agora_ts
    inseridas = 0
    agora_str = datetime.now(TZ_BR).strftime("%d/%m • %H:%M")

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for url in FEEDS_BUZIOS:
            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue
                feed = feedparser.parse(resp.text)
                with get_conn() as conn:
                    for entry in feed.entries[:14]:
                        titulo_bruto = _limpar_html(entry.get("title", ""))
                        titulo = titulo_bruto.rsplit(" - ", 1)[0].strip()
                        fonte = titulo_bruto.rsplit(" - ", 1)[1].strip() if " - " in titulo_bruto else "Redação Regional"
                        link = (entry.get("link") or "").strip()
                        resumo_raw = _limpar_html(entry.get("summary", ""))
                        if not titulo or len(titulo) < 15:
                            continue

                        existe = conn.execute(
                            "SELECT id, url FROM noticias WHERE LOWER(titulo) = LOWER(?)",
                            (titulo,),
                        ).fetchone()
                        if existe:
                            if not existe["url"] and link:
                                conn.execute("UPDATE noticias SET url = ? WHERE id = ?", (link, existe["id"]))
                            continue

                        bairro = _identificar_bairro(f"{titulo} {resumo_raw}")
                        resumo = (
                            f"{resumo_raw[:220]} • Fonte: {fonte}"
                            if len(resumo_raw) > 35 and resumo_raw.lower() != titulo.lower()
                            else f"Cobertura local em Armação dos Búzios • Fonte: {fonte}."
                        )

                        conn.execute(
                            "INSERT INTO noticias (bairro, titulo, resumo, publicado_em, url) VALUES (?, ?, ?, ?, ?)",
                            (bairro, titulo[:160], resumo[:300], agora_str, link),
                        )
                        inseridas += 1
            except Exception:
                continue

    return inseridas
