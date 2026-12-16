from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime

app = FastAPI(title="Rádio Líder Búzios API", version="0.1.0")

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

recados_db = [
    {
        "id": 1,
        "nome": "Carlos",
        "bairro": "Tucuns",
        "mensagem": "Sintonizado aqui direto da praia! Manda um som pra galera do surf.",
        "hora": "10:15",
    }
]

@app.get("/api/status")
def get_radio_status():
    return {
        "emissora": "Rádio Líder Búzios",
        "frequencia": "DIGITAL HD • EM BREVE FM",
        "no_ar": True,
        "estudio_cam_ativa": True,
        "programa_atual": "Manhã Líder Búzios",
        "locutor": "Estúdio 1 - Ao Vivo",
        "tocando_agora": "Rádio Líder Búzios - O Som da Península",
        "stream_audio_url": "http://localhost:8000/liderbuzios.mp3",
        "stream_video_hls": "http://localhost:8888/estudio/index.m3u8",
    }

@app.get("/api/buzios-agora")
def get_buzios_agora():
    return {
        "cidade": "Armação dos Búzios - RJ",
        "temperatura_c": 27,
        "sensacao_c": 29,
        "condicao": "Sol com poucas nuvens",
        "vento": "NE 18 km/h",
        "mare": "Subindo • Pico 1.1m às 14:20",
        "ondas_tucuns": "1.0m - Formação regular",
        "transito": {
            "portico": "Livre",
            "estrada_usina": "Moderado",
            "centro": "Fluindo bem",
        },
    }

@app.get("/api/noticias")
def get_noticias(bairro: str | None = None):
    noticias = [
        {
            "id": 1,
            "bairro": "Tucuns",
            "titulo": "Fim de semana movimenta a orla de Tucuns com campeonatos locais e turismo",
            "resumo": "Condições favoráveis de vento e ondas atraem moradores e visitantes para a praia.",
            "publicado_em": "Hoje, 09:30",
        },
        {
            "id": 2,
            "bairro": "Centro",
            "titulo": "Agenda cultural e gastronômica ganha reforço na Rua das Pedras e Orla Bardot",
            "resumo": "Programação musical ao vivo começa a partir das 19h nos principais polos.",
            "publicado_em": "Hoje, 08:45",
        },
        {
            "id": 3,
            "bairro": "Geribá",
            "titulo": "Previsão indica mar calmo a moderado e vento nordeste durante toda a tarde",
            "resumo": "Ideal para atividades náuticas e passeios de escuna na península.",
            "publicado_em": "Hoje, 08:00",
        },
    ]
    if bairro and bairro.lower() != "todos":
        return [n for n in noticias if n["bairro"].lower() == bairro.lower()]
    return noticias

@app.get("/api/recados")
def listar_recados():
    return recados_db

@app.post("/api/recados")
def enviar_recado(recado: ShoutoutIn):
    novo = {
        "id": len(recados_db) + 1,
        "nome": recado.nome.strip()[:40],
        "bairro": recado.bairro.strip()[:40],
        "mensagem": recado.mensagem.strip()[:220],
        "hora": datetime.now().strftime("%H:%M"),
    }
    recados_db.insert(0, novo)
    return novo
