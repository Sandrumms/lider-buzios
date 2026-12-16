# Rádio Líder Búzios — Portal Digital & Estúdio

Portal web responsivo (Mobile, Tablet e Desktop) com streaming de áudio/vídeo ao vivo, boletim meteorológico e marinho em tempo real de Armação dos Búzios (Praia de Tucuns), grade de programação, enquetes, notícias hiperlocais e mesa de controle do estúdio.

## Como rodar no Windows
Execute na raiz: .\iniciar-radio.ps1

- Portal Público: http://localhost:5173
- Mesa do Estúdio: http://localhost:5173/estudio (PIN padrão: buzios2026)
- API Docs: http://localhost:8080/docs

## Fluxo de Transmissão
- Áudio: Icecast2 (streaming/icecast.xml, porta 8000, mount /liderbuzios.mp3, senha liderbuzios_src).
- Vídeo do Estúdio: MediaMTX (streaming/mediamtx.yml) recebendo RTMP do OBS Studio em rtmp://localhost:1935 (chave estudio) e servindo HLS em http://localhost:8888/estudio/index.m3u8.
