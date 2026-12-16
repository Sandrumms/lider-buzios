import math
import time
from datetime import datetime, timezone, timedelta
import httpx

TZ_BR = timezone(timedelta(hours=-3))

BAIRROS_BUZIOS = {
    "Centro": {"lat": -22.7469, "lon": -41.8817, "praia": "Orla Bardot / Armação"},
    "Geribá": {"lat": -22.7786, "lon": -41.9114, "praia": "Praia de Geribá"},
    "Ferradura": {"lat": -22.7689, "lon": -41.8861, "praia": "Praia da Ferradura"},
    "Manguinhos": {"lat": -22.7658, "lon": -41.9089, "praia": "Porto da Barra / Manguinhos"},
    "Tucuns": {"lat": -22.7965, "lon": -41.9301, "praia": "Praia de Tucuns"},
    "Rasa": {"lat": -22.7358, "lon": -41.9542, "praia": "Praia Rasa / Marina"},
}

_cache_clima = {"ts": 0.0, "dados": None}

def _direcao_vento(graus: float | None) -> str:
    if graus is None:
        return "NE"
    setores = ["N", "NE", "L", "SE", "S", "SO", "O", "NO"]
    idx = round(graus / 45) % 8
    return setores[idx]

def _descricao_wmo(codigo: int | None) -> str:
    mapa = {
        0: "Céu limpo e sol",
        1: "Predomínio de sol",
        2: "Parcialmente nublado",
        3: "Nublado",
        45: "Neblina costeira",
        48: "Neblina",
        51: "Garoa leve",
        53: "Garoa moderada",
        61: "Chuva fraca",
        63: "Chuva moderada",
        65: "Chuva forte",
        80: "Pancadas isoladas de chuva",
        81: "Pancadas de chuva",
        95: "Trovoadas na península",
    }
    return mapa.get(codigo or 0, "Tempo firme em Búzios")

def _estimar_ciclo_mare(agora: datetime) -> str:
    # Ciclo semidiurno aproximado (~12h25m) para referencia continua em Buzios
    horas_dia = agora.hour + agora.minute / 60.0
    fase = math.sin((horas_dia / 12.42) * 2 * math.pi)
    if fase > 0.35:
        return "Maré cheia / enchente"
    if fase < -0.35:
        return "Maré baixa / vazante"
    return "Maré de transição"

def _calcular_transito_automatico(agora: datetime, chovendo: bool) -> dict:
    dia_semana = agora.weekday()  # 0=seg ... 4=sex, 5=sab, 6=dom
    hora = agora.hour

    portico = "Livre"
    usina = "Livre"
    centro = "Livre"
    geriba = "Livre"

    # Horarios comerciais padrao na Estrada da Usina e Centro
    if 8 <= hora <= 10 or 17 <= hora <= 19:
        usina = "Moderado"
        centro = "Moderado"

    # Sexta a noite e Sabado (chegada de turistas)
    if (dia_semana == 4 and hora >= 16) or (dia_semana == 5 and 9 <= hora <= 16):
        portico = "Moderado"
        usina = "Intenso"
        geriba = "Moderado"

    # Domingo (retorno pela RJ-102 / Portico)
    if dia_semana == 6 and 11 <= hora <= 19:
        portico = "Intenso"
        usina = "Moderado"

    # Noite de fim de semana na Orla / Rua das Pedras
    if dia_semana in {4, 5} and 20 <= hora <= 23:
        centro = "Intenso"

    if chovendo:
        if usina == "Livre":
            usina = "Moderado"
        elif usina == "Moderado":
            usina = "Intenso"
        if portico == "Livre":
            portico = "Moderado"

    return {
        "portico": portico,
        "estrada_usina": usina,
        "centro": centro,
        "geriba_manguinhos": geriba,
        "modo": "Automático",
    }

async def obter_dados_buzios() -> dict:
    agora_ts = time.time()
    if _cache_clima["dados"] and (agora_ts - _cache_clima["ts"] < 600):
        return _cache_clima["dados"]

    agora_br = datetime.now(TZ_BR)
    bairros_resultado = {}

    async with httpx.AsyncClient(timeout=8.0) as client:
        for nome_bairro, info in BAIRROS_BUZIOS.items():
            temp = 27
            sensacao = 28
            vento_kmh = 14
            vento_dir = "NE"
            wmo = 1
            onda_m = 0.8
            periodo_s = 8

            try:
                r_clima = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": info["lat"],
                        "longitude": info["lon"],
                        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m",
                        "timezone": "America/Sao_Paulo",
                    },
                )
                if r_clima.status_code == 200:
                    cur = r_clima.json().get("current", {})
                    temp = round(cur.get("temperature_2m", 27))
                    sensacao = round(cur.get("apparent_temperature", temp))
                    vento_kmh = round(cur.get("wind_speed_10m", 14))
                    vento_dir = _direcao_vento(cur.get("wind_direction_10m"))
                    wmo = cur.get("weather_code", 1)
            except Exception:
                pass

            try:
                r_mar = await client.get(
                    "https://marine-api.open-meteo.com/v1/marine",
                    params={
                        "latitude": info["lat"],
                        "longitude": info["lon"],
                        "current": "wave_height,wave_period",
                        "timezone": "America/Sao_Paulo",
                    },
                )
                if r_mar.status_code == 200:
                    mcur = r_mar.json().get("current", {})
                    if mcur.get("wave_height") is not None:
                        onda_m = round(float(mcur["wave_height"]), 1)
                    if mcur.get("wave_period") is not None:
                        periodo_s = round(float(mcur["wave_period"]))
            except Exception:
                pass

            bairros_resultado[nome_bairro] = {
                "nome": nome_bairro,
                "praia": info["praia"],
                "temperatura_c": temp,
                "sensacao_c": sensacao,
                "condicao": _descricao_wmo(wmo),
                "vento": f"{vento_dir} {vento_kmh} km/h",
                "ondas": f"{onda_m}m • Swell {periodo_s}s",
                "chovendo": wmo >= 51,
            }

    centro_ref = bairros_resultado["Centro"]
    dados = {
        "cidade": "Armação dos Búzios - RJ",
        "atualizado_em": agora_br.strftime("%H:%M"),
        "fonte": "Automático • Open-Meteo",
        "temperatura_c": centro_ref["temperatura_c"],
        "sensacao_c": centro_ref["sensacao_c"],
        "condicao": centro_ref["condicao"],
        "vento": centro_ref["vento"],
        "mare": _estimar_ciclo_mare(agora_br),
        "ondas_centro": centro_ref["ondas"],
        "bairros": bairros_resultado,
        "transito": _calcular_transito_automatico(agora_br, centro_ref["chovendo"]),
    }

    _cache_clima["ts"] = agora_ts
    _cache_clima["dados"] = dados
    return dados
