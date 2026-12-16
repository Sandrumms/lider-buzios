import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "lider_buzios.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS radio_status (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                frequencia TEXT NOT NULL,
                no_ar INTEGER NOT NULL,
                estudio_cam_ativa INTEGER NOT NULL,
                programa_atual TEXT NOT NULL,
                locutor TEXT NOT NULL,
                tocando_agora TEXT NOT NULL,
                stream_audio_url TEXT NOT NULL,
                stream_video_hls TEXT NOT NULL,
                portico TEXT NOT NULL,
                estrada_usina TEXT NOT NULL,
                centro TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS noticias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bairro TEXT NOT NULL,
                titulo TEXT NOT NULL,
                resumo TEXT NOT NULL,
                publicado_em TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recados (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                bairro TEXT NOT NULL,
                mensagem TEXT NOT NULL,
                hora TEXT NOT NULL
            );
        """)

        cur = conn.execute("SELECT COUNT(*) FROM radio_status")
        if cur.fetchone()[0] == 0:
            conn.execute("""
                INSERT INTO radio_status VALUES (
                    1,
                    'DIGITAL HD • EM BREVE FM',
                    1,
                    1,
                    'Manhã Líder Búzios',
                    'Estúdio 1 - Ao Vivo',
                    'Rádio Líder Búzios - O Som da Península',
                    'http://localhost:8000/liderbuzios.mp3',
                    'http://localhost:8888/estudio/index.m3u8',
                    'Livre',
                    'Moderado',
                    'Fluindo bem'
                )
            """)

        cur = conn.execute("SELECT COUNT(*) FROM noticias")
        if cur.fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO noticias (bairro, titulo, resumo, publicado_em) VALUES (?, ?, ?, ?)",
                [
                    ("Tucuns", "Fim de semana movimenta a orla de Tucuns com campeonatos locais e turismo", "Condições favoráveis de vento e ondas atraem moradores e visitantes para a praia.", "Hoje, 09:30"),
                    ("Centro", "Agenda cultural e gastronômica ganha reforço na Rua das Pedras e Orla Bardot", "Programação musical ao vivo começa a partir das 19h nos principais polos.", "Hoje, 08:45"),
                    ("Geribá", "Previsão indica mar calmo a moderado e vento nordeste durante toda a tarde", "Ideal para atividades náuticas e passeios de escuna na península.", "Hoje, 08:00"),
                ],
            )

        cur = conn.execute("SELECT COUNT(*) FROM recados")
        if cur.fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO recados (nome, bairro, mensagem, hora) VALUES (?, ?, ?, ?)",
                ("Carlos", "Tucuns", "Sintonizado aqui direto da praia! Manda um som pra galera do surf.", "10:15"),
            )
