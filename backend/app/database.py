import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "radio_buzios.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS radio_status (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            programa_atual TEXT NOT NULL,
            locutor TEXT NOT NULL,
            tocando_agora TEXT NOT NULL,
            frequencia TEXT NOT NULL,
            no_ar INTEGER NOT NULL DEFAULT 1,
            estudio_cam_ativa INTEGER NOT NULL DEFAULT 1,
            stream_audio_url TEXT NOT NULL,
            stream_video_hls TEXT NOT NULL,
            portico TEXT NOT NULL DEFAULT 'Livre',
            estrada_usina TEXT NOT NULL DEFAULT 'Moderado',
            centro TEXT NOT NULL DEFAULT 'Fluindo bem'
        );

        CREATE TABLE IF NOT EXISTS noticias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bairro TEXT NOT NULL,
            titulo TEXT NOT NULL,
            resumo TEXT NOT NULL,
            publicado_em TEXT NOT NULL,
            url TEXT NOT NULL DEFAULT ''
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

        # Migração segura para bancos já existentes: adiciona coluna url se faltar
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(noticias)").fetchall()]
        if "url" not in cols:
            conn.execute("ALTER TABLE noticias ADD COLUMN url TEXT NOT NULL DEFAULT ''")

        # Limpa prefixos técnicos "Auto • " antigos das datas
        conn.execute("UPDATE noticias SET publicado_em = REPLACE(publicado_em, 'Auto • ', '')")

        existe = conn.execute("SELECT COUNT(*) FROM radio_status").fetchone()[0]
        if existe == 0:
            conn.execute("""
                INSERT INTO radio_status (
                    id, programa_atual, locutor, tocando_agora, frequencia,
                    no_ar, estudio_cam_ativa, stream_audio_url, stream_video_hls,
                    portico, estrada_usina, centro
                ) VALUES (
                    1,
                    'Manhã Líder Búzios',
                    'Estúdio 1 - Ao Vivo',
                    'Rádio Líder Búzios - O Som da Península',
                    'DIGITAL HD • EM BREVE FM',
                    1,
                    1,
                    '/api/stream-piloto',
                    'http://localhost:8888/estudio/index.m3u8',
                    'Livre',
                    'Moderado',
                    'Fluindo bem'
                )
            """)

        if conn.execute("SELECT COUNT(*) FROM programacao").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO programacao (hora_inicio, hora_fim, horario_texto, programa, apresentador, estilo) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (6, 10, "06:00 - 10:00", "Acorda Búzios", "Automação & Boletim", "Brasilidades, Pop Leve & Notícias"),
                    (10, 13, "10:00 - 13:00", "Manhã Líder Búzios", "Estúdio 1 - Ao Vivo", "Hits, Entrevistas & Giro nos Bairros"),
                    (13, 17, "13:00 - 17:00", "Conexão Península", "Equipe Líder", "Surf Music, Reggae, Pop & Clássicos"),
                    (17, 20, "17:00 - 20:00", "Sunset Búzios", "Ao Vivo do Estúdio", "Lounge, Última Hora & Trânsito"),
                    (20, 6, "20:00 - 06:00", "Madrugada Líder HD", "Seleção Musical", "Clássicos Internacionais & MPB"),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM enquete").fetchone()[0] == 0:
            conn.execute("""
                INSERT INTO enquete (id, pergunta, opcao_a, votos_a, opcao_b, votos_b, opcao_c, votos_c)
                VALUES (1, 'Qual ritmo combina mais com o fim de tarde em Búzios?', 'Pop & Brasilidades', 14, 'Surf Music & Reggae', 9, 'Flashback & Lounge', 6)
            """)


