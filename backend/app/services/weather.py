import time
import httpx

_cache = {"timestamp": 0, "data": None}
CACHE_TTL = 900  # 15 minutos

WMO_CODES = {
    0: "Céu limpo",
    1: "Predominantemente limpo",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Neblina",
    48: "Nevoeiro",
    51: "Garoa leve",
    61: "Chuva leve",
    63: "Chuva moderada",
    65: "Chuva forte",
    80: "Pancadas de chuva",
    95: "Trovoadas",
}

def _direcao_vento(graus: float) -> str:
    setores = ["N", "NE", "L", "SE", "S", "SO", "O", "NO"]
    idx = round(graus / 45) % 8
    return setores[idx]

async def obter_dados_buzios() -> dict:
    agora = time.time()
    if _cache["data"] and (agora - _cache["timestamp"] < CACHE_TTL):
        return _cache["data"]

    lat, lon = -22.775, -41.915  # Praia de Tucuns / Búzios
    weather_url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m"
        "&timezone=America%2FSao_Paulo"
    )
    marine_url = (
        f"https://marine-api.open-meteo.com/v1/marine?latitude={lat}&longitude={lon}"
        "&current=wave_height,wave_period"
        "&timezone=America%2FSao_Paulo"
    )

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            w_res, m_res = await client.get(weather_url), await client.get(marine_url)
            w_curr = w_res.json().get("current", {})
            m_curr = m_res.json().get("current", {})

        temp = round(w_curr.get("temperature_2m", 27))
        sensacao = round(w_curr.get("apparent_temperature", temp))
        condicao = WMO_CODES.get(w_curr.get("weather_code", 1), "Tempo firme")
        vento_vel = round(w_curr.get("wind_speed_10m", 18))
        vento_dir = _direcao_vento(w_curr.get("wind_direction_10m", 45))
        onda_alt = m_curr.get("wave_height", 1.0)
        onda_per = round(m_curr.get("wave_period", 8))

        dados = {
            "cidade": "Armação dos Búzios - RJ",
            "temperatura_c": temp,
            "sensacao_c": sensacao,
            "condicao": condicao,
            "vento": f"{vento_dir} {vento_vel} km/h",
            "mare": f"Período {onda_per}s • Monitoramento costeiro",
            "ondas_tucuns": f"{onda_alt:.1f}m • Swell {onda_per}s",
            "transito": {
                "portico": "Livre",
                "estrada_usina": "Moderado",
                "centro": "Fluindo bem",
            },
            "fonte": "Open-Meteo Live",
        }
        _cache["data"] = dados
        _cache["timestamp"] = agora
        return dados
    except Exception:
        return _cache["data"] or {
            "cidade": "Armação dos Búzios - RJ",
            "temperatura_c": 27,
            "sensacao_c": 29,
            "condicao": "Sol com poucas nuvens",
            "vento": "NE 18 km/h",
            "mare": "Monitoramento costeiro",
            "ondas_tucuns": "1.0m - Formação regular",
            "transito": {
                "portico": "Livre",
                "estrada_usina": "Moderado",
                "centro": "Fluindo bem",
            },
            "fonte": "Fallback local",
        }
