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

            CREATE TABLE IF NOT EXISTS programacao (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hora_inicio INTEGER NOT NULL,
                hora_fim INTEGER NOT NULL,
                horario_texto TEXT NOT NULL,
                programa TEXT NOT NULL,
                apresentador TEXT NOT NULL,
                estilo TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS enquete (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                pergunta TEXT NOT NULL,
                opcao_a TEXT NOT NULL,
                votos_a INTEGER NOT NULL DEFAULT 0,
                opcao_b TEXT NOT NULL,
                votos_b INTEGER NOT NULL DEFAULT 0,
                opcao_c TEXT NOT NULL,
                votos_c INTEGER NOT NULL DEFAULT 0
            );
        """)

        if conn.execute("SELECT COUNT(*) FROM radio_status").fetchone()[0] == 0:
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

        if conn.execute("SELECT COUNT(*) FROM noticias").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO noticias (bairro, titulo, resumo, publicado_em) VALUES (?, ?, ?, ?)",
                [
                    ("Tucuns", "Fim de semana movimenta a orla de Tucuns com campeonatos locais e turismo", "Condições favoráveis de vento e ondas atraem moradores e visitantes para a praia.", "Hoje, 09:30"),
                    ("Centro", "Agenda cultural e gastronômica ganha reforço na Rua das Pedras e Orla Bardot", "Programação musical ao vivo começa a partir das 19h nos principais polos.", "Hoje, 08:45"),
                    ("Geribá", "Previsão indica mar calmo a moderado e vento nordeste durante toda a tarde", "Ideal para atividades náuticas e passeios de escuna na península.", "Hoje, 08:00"),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM recados").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO recados (nome, bairro, mensagem, hora) VALUES (?, ?, ?, ?)",
                ("Carlos", "Tucuns", "Sintonizado aqui direto da praia! Manda um som pra galera do surf.", "10:15"),
            )

        if conn.execute("SELECT COUNT(*) FROM programacao").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO programacao (hora_inicio, hora_fim, horario_texto, programa, apresentador, estilo) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (6, 10, "06:00 - 10:00", "Acorda Búzios", "Automação & Boletim", "Brasilidades, Pop Leve & Notícias"),
                    (10, 13, "10:00 - 13:00", "Manhã Líder Búzios", "Estúdio 1 - Ao Vivo", "Hits, Entrevistas & Giro nos Bairros"),
                    (13, 17, "13:00 - 17:00", "Conexão Tucuns", "Equipe Líder", "Surf Music, Reggae, Pop & Clássicos"),
                    (17, 21, "17:00 - 21:00", "Sunset Península", "Ao Vivo do Estúdio", "Lounge, Deep House & Flashback"),
                    (21, 6, "21:00 - 06:00", "Madrugada Líder HD", "AutoDJ Inteligente", "Seleção Musical Sem Intervalos"),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM enquete").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO enquete VALUES (1, ?, ?, 14, ?, 9, ?, 6)",
                (
                    "Qual ritmo combina mais com o fim de tarde em Búzios?",
                    "Pop & Brasilidades",
                    "Surf Music & Reggae",
                    "Flashback & Lounge",
                ),
            )
