import { useState, useEffect, useRef } from 'react';
import Hls from 'hls.js';
import {
  Play, Pause, Volume2, VolumeX, Video, Headphones,
  Sun, Wind, Waves, Navigation, Send, MapPin, Newspaper,
  Sparkles, Megaphone, Signal, Sliders, Lock, Trash2, CheckCircle2,
  ArrowLeft, Clock, BarChart3, Mic, MicOff, SkipForward, Radio, Upload, Music,
  ExternalLink, X
} from 'lucide-react';

export default function App() {
  const [rota, setRota] = useState(() =>
    window.location.pathname === '/estudio' ? 'estudio' : 'portal'
  );

  const [status, setStatus] = useState(null);
  const [buzios, setBuzios] = useState(null);
  const [bairroClima, setBairroClima] = useState('Centro');
  const [programacao, setProgramacao] = useState([]);
  const [enquete, setEnquete] = useState(null);
  const [jaVotou, setJaVotou] = useState(() => Boolean(localStorage.getItem('lider_buzios_votou')));
  const [noticias, setNoticias] = useState([]);
  const [noticiaAberta, setNoticiaAberta] = useState(null);
  const [recados, setRecados] = useState([]);
  const [bairroFiltro, setBairroFiltro] = useState('Todos');

  // Controles do Player e Estúdio
  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [volume, setVolume] = useState(0.85);
  const [modoEstudio, setModoEstudio] = useState('audio');
  const [videoOnline, setVideoOnline] = useState(false);
  const audioRef = useRef(null);
  const videoRef = useRef(null);

  // Microfone Ao Vivo na Mesa (/estudio)
  const [micAtivo, setMicAtivo] = useState(false);
  const [nivelMic, setNivelMic] = useState(0);
  const [erroMic, setErroMic] = useState('');
  const wsMicRef = useRef(null);
  const recorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const animVuRef = useRef(null);

  // Acervo MP3 & Fonte Externa (Mesa Física)
  const [acervo, setAcervo] = useState({ musicas: [], vinhetas: [] });
  const [urlMesaExterna, setUrlMesaExterna] = useState('http://localhost:8000/ao-vivo.mp3');
  const [enviandoMp3, setEnviandoMp3] = useState(false);

  // Mural do Ouvinte
  const [nome, setNome] = useState('');
  const [bairro, setBairro] = useState('Centro');
  const [mensagem, setMensagem] = useState('');
  const [enviando, setEnviando] = useState(false);

  // Mesa do Locutor (/estudio)
  const [pin, setPin] = useState(() => sessionStorage.getItem('studio_pin') || '');
  const [autenticado, setAutenticado] = useState(() => Boolean(sessionStorage.getItem('studio_pin')));
  const [erroPin, setErroPin] = useState('');
  const [feedbackMesa, setFeedbackMesa] = useState('');

  const [formStatus, setFormStatus] = useState({
    programa_atual: '',
    locutor: '',
    tocando_agora: '',
    frequencia: '',
    estudio_cam_ativa: true,
    portico: 'Livre',
    estrada_usina: 'Moderado',
    centro: 'Fluindo bem',
  });

  const [novaNoticia, setNovaNoticia] = useState({
    bairro: 'Búzios',
    titulo: '',
    resumo: '',
    url: '',
  });

  const [novaEnquete, setNovaEnquete] = useState({
    pergunta: '',
    opcao_a: '',
    opcao_b: '',
    opcao_c: '',
  });

  const navegar = (destino) => {
    setRota(destino);
    window.history.pushState({}, '', destino === 'estudio' ? '/estudio' : '/');
  };

  const carregarAcervo = () => {
    const pinAtual = pin || sessionStorage.getItem('studio_pin') || 'buzios2026';
    fetch('/api/acervo', { headers: { 'X-Studio-Pin': pinAtual } })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) setAcervo(data);
      })
      .catch(() => {});
  };

  const carregarDados = () => {
    fetch('/api/status')
      .then((r) => r.json())
      .then((data) => {
        setStatus(data);
        if (data?.mesa?.url_mesa_externa) {
          setUrlMesaExterna(data.mesa.url_mesa_externa);
        }
        setFormStatus((prev) =>
          prev.programa_atual
            ? prev
            : {
                programa_atual: data.programa_atual,
                locutor: data.locutor,
                tocando_agora: data.tocando_agora,
                frequencia: data.frequencia,
                estudio_cam_ativa: data.estudio_cam_ativa,
                portico: data.portico || 'Livre',
                estrada_usina: data.estrada_usina || 'Moderado',
                centro: data.centro || 'Livre',
              }
        );
      })
      .catch(() => {});

    fetch('/api/buzios-agora').then((r) => r.json()).then(setBuzios).catch(() => {});
    fetch('/api/programacao').then((r) => r.json()).then(setProgramacao).catch(() => {});
    fetch('/api/enquete').then((r) => r.json()).then(setEnquete).catch(() => {});
    fetch('/api/recados').then((r) => r.json()).then(setRecados).catch(() => {});
  };

  const carregarNoticias = (filtro = bairroFiltro) => {
    const query = filtro === 'Todos' ? '' : `?bairro=${encodeURIComponent(filtro)}`;
    fetch(`/api/noticias${query}`).then((r) => r.json()).then(setNoticias).catch(() => {});
  };

  useEffect(() => {
    carregarDados();
    const timer = setInterval(carregarDados, 30000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (autenticado) carregarAcervo();
  }, [autenticado]);

  useEffect(() => {
    carregarNoticias(bairroFiltro);
  }, [bairroFiltro]);

  const enviarComandoAutoDj = async (acao, valor = null) => {
    const res = await fetch('/api/autodj/comando', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Studio-Pin': pin,
      },
      body: JSON.stringify({ acao, valor }),
    });
    if (res.ok) {
      carregarDados();
      if (acao === 'pular' && isPlaying && audioRef.current) {
        audioRef.current.src = `${status?.stream_audio_url || '/api/stream-piloto'}?t=${Date.now()}`;
        audioRef.current.play().catch(() => {});
      }
    }
  };

  const alternarFonteTransmissao = async (novaFonte) => {
    const res = await fetch('/api/transmissao/fonte', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Studio-Pin': pin,
      },
      body: JSON.stringify({ fonte: novaFonte, url_externa: urlMesaExterna }),
    });
    if (res.ok) {
      carregarDados();
      setFeedbackMesa(
        novaFonte === 'mesa_externa'
          ? 'Sinal comutado para Mesa Física / Estúdio Edson Ramos!'
          : 'Sinal comutado para AutoDJ Nuvem!'
      );
      setTimeout(() => setFeedbackMesa(''), 3500);
      if (isPlaying && audioRef.current) {
        const alvo = novaFonte === 'mesa_externa' ? urlMesaExterna : '/api/stream-piloto';
        audioRef.current.src = `${alvo}?t=${Date.now()}`;
        audioRef.current.play().catch(() => {});
      }
    }
  };

  const handleUploadMp3 = async (e, tipo) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setEnviandoMp3(true);
    try {
      const fd = new FormData();
      fd.append('tipo', tipo);
      fd.append('arquivo', file);
      const res = await fetch('/api/acervo/upload', {
        method: 'POST',
        headers: { 'X-Studio-Pin': pin },
        body: fd,
      });
      if (res.ok) {
        const data = await res.json();
        setAcervo(data);
        setFeedbackMesa(`Arquivo "${file.name}" adicionado!`);
        setTimeout(() => setFeedbackMesa(''), 3000);
      }
    } finally {
      setEnviandoMp3(false);
      e.target.value = '';
    }
  };

  const removerMp3 = async (tipo, nomeArquivo) => {
    const res = await fetch(`/api/acervo/${tipo}/${encodeURIComponent(nomeArquivo)}`, {
      method: 'DELETE',
      headers: { 'X-Studio-Pin': pin },
    });
    if (res.ok) {
      setAcervo(await res.json());
    }
  };

  const iniciarMicrofone = async () => {
    setErroMic('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: false,
          channelCount: 1,
        },
      });
      mediaStreamRef.current = stream;

      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const source = audioCtx.createMediaStreamSource(stream);

      const highPass = audioCtx.createBiquadFilter();
      highPass.type = 'highpass';
      highPass.frequency.value = 110;

      const voicePresence = audioCtx.createBiquadFilter();
      voicePresence.type = 'peaking';
      voicePresence.frequency.value = 2800;
      voicePresence.Q.value = 1.2;
      voicePresence.gain.value = 4.5;

      const lowPass = audioCtx.createBiquadFilter();
      lowPass.type = 'lowpass';
      lowPass.frequency.value = 7500;

      const compressor = audioCtx.createDynamicsCompressor();
      compressor.threshold.value = -24;
      compressor.knee.value = 12;
      compressor.ratio.value = 6;
      compressor.attack.value = 0.005;
      compressor.release.value = 0.18;

      const gateGain = audioCtx.createGain();
      gateGain.gain.value = 0.0;

      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;

      source.connect(highPass);
      highPass.connect(voicePresence);
      voicePresence.connect(lowPass);
      lowPass.connect(analyser);
      lowPass.connect(compressor);
      compressor.connect(gateGain);
      gateGain.connect(audioCtx.destination);

      const dataArray = new Uint8Array(analyser.frequencyBinCount);

      const atualizarVu = () => {
        analyser.getByteFrequencyData(dataArray);
        const sliceVoz = dataArray.slice(3, 45);
        const media = sliceVoz.reduce((a, b) => a + b, 0) / sliceVoz.length;
        const nivel = Math.min(100, Math.round((media / 110) * 100));
        setNivelMic(nivel);

        const alvoGanho = nivel > 14 ? 1.35 : 0.0;
        gateGain.gain.setTargetAtTime(alvoGanho, audioCtx.currentTime, nivel > 14 ? 0.015 : 0.08);

        animVuRef.current = requestAnimationFrame(atualizarVu);
      };
      atualizarVu();

      setMicAtivo(true);
      if (audioRef.current) audioRef.current.volume = Math.min(volume, 0.15);

      try {
        const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
        const wsHost =
          window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
            ? '127.0.0.1:8080'
            : window.location.host;

        const ws = new WebSocket(`${proto}://${wsHost}/ws/microfone?pin=${encodeURIComponent(pin || 'buzios2026')}`);
        wsMicRef.current = ws;

        ws.onopen = () => {
          try {
            const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
              ? 'audio/webm;codecs=opus'
              : MediaRecorder.isTypeSupported('audio/webm')
                ? 'audio/webm'
                : '';
            const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
            recorderRef.current = recorder;
            recorder.ondataavailable = (ev) => {
              if (ev.data && ev.data.size > 0 && ws.readyState === WebSocket.OPEN) {
                ws.send(ev.data);
              }
            };
            recorder.start(300);
            carregarDados();
          } catch {}
        };
        ws.onerror = () => {};
        ws.onclose = () => {};
      } catch {}
    } catch (err) {
      setErroMic(`Erro de microfone: ${err.message}`);
    }
  };

  const pararMicrofone = (manterErro = false) => {
    if (animVuRef.current) cancelAnimationFrame(animVuRef.current);
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try { recorderRef.current.stop(); } catch {}
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
    }
    if (wsMicRef.current && wsMicRef.current.readyState === WebSocket.OPEN) {
      wsMicRef.current.close();
    }
    setMicAtivo(false);
    setNivelMic(0);
    if (audioRef.current) audioRef.current.volume = volume;
    if (!manterErro) setErroMic('');
    carregarDados();
  };

  useEffect(() => {
    return () => pararMicrofone();
  }, []);

  useEffect(() => {
    if (modoEstudio !== 'camera' || !videoRef.current || !status?.stream_video_hls) return;

    const video = videoRef.current;
    const hlsUrl = status.stream_video_hls;
    let hls;

    if (Hls.isSupported()) {
      hls = new Hls({ enableWorker: true, lowLatencyMode: true });
      hls.loadSource(hlsUrl);
      hls.attachMedia(video);
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        setVideoOnline(true);
        video.play().catch(() => {});
      });
      hls.on(Hls.Events.ERROR, (_, data) => {
        if (data.fatal) setVideoOnline(false);
      });
    } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
      video.src = hlsUrl;
      video.addEventListener('loadedmetadata', () => {
        setVideoOnline(true);
        video.play().catch(() => {});
      });
    }

    return () => {
      if (hls) hls.destroy();
    };
  }, [modoEstudio, status?.stream_video_hls]);

  const togglePlay = () => {
    if (!audioRef.current) return;
    if (isPlaying) {
      audioRef.current.pause();
      audioRef.current.removeAttribute('src');
      audioRef.current.load();
      setIsPlaying(false);
    } else {
      const baseUrl = status?.stream_audio_url || '/api/stream-piloto';
      audioRef.current.src = `${baseUrl}?t=${Date.now()}`;
      audioRef.current.volume = volume;
      audioRef.current.play().catch(() => {});
      setIsPlaying(true);
    }
  };

  const handleVolumeChange = (e) => {
    const val = parseFloat(e.target.value);
    setVolume(val);
    if (audioRef.current) {
      audioRef.current.volume = val;
      audioRef.current.muted = val === 0;
    }
    setIsMuted(val === 0);
  };

  const toggleMute = () => {
    if (!audioRef.current) return;
    audioRef.current.muted = !isMuted;
    setIsMuted(!isMuted);
  };

  const handleEnviarRecado = async (e) => {
    e.preventDefault();
    if (!nome.trim() || !mensagem.trim()) return;
    setEnviando(true);
    try {
      const res = await fetch('/api/recados', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, bairro, mensagem }),
      });
      if (res.ok) {
        const novo = await res.json();
        setRecados((prev) => [novo, ...prev]);
        setMensagem('');
      }
    } finally {
      setEnviando(false);
    }
  };

  const votarNaEnquete = async (opcao) => {
    if (jaVotou) return;
    const res = await fetch('/api/enquete/votar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ opcao }),
    });
    if (res.ok) {
      const atualizada = await res.json();
      setEnquete(atualizada);
      setJaVotou(true);
      localStorage.setItem('lider_buzios_votou', '1');
    }
  };

  const entrarMesa = (e) => {
    e.preventDefault();
    if (!pin.trim()) return;
    sessionStorage.setItem('studio_pin', pin.trim());
    setAutenticado(true);
    setErroPin('');
  };

  const salvarStatusNoAr = async (e) => {
    e.preventDefault();
    setFeedbackMesa('');
    const res = await fetch('/api/status', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'X-Studio-Pin': pin,
      },
      body: JSON.stringify(formStatus),
    });

    if (res.status === 401) {
      setErroPin('PIN inválido. Verifique a senha do estúdio.');
      setAutenticado(false);
      sessionStorage.removeItem('studio_pin');
      return;
    }

    if (res.ok) {
      const atualizado = await res.json();
      setStatus(atualizado);
      setFeedbackMesa('No ar atualizado com sucesso!');
      setTimeout(() => setFeedbackMesa(''), 3000);
    }
  };

  const publicarNoticia = async (e) => {
    e.preventDefault();
    if (!novaNoticia.titulo.trim() || !novaNoticia.resumo.trim()) return;
    const res = await fetch('/api/noticias', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Studio-Pin': pin,
      },
      body: JSON.stringify(novaNoticia),
    });
    if (res.ok) {
      setNovaNoticia({ bairro: 'Búzios', titulo: '', resumo: '', url: '' });
      carregarNoticias('Todos');
      setFeedbackMesa('Notícia publicada no portal!');
      setTimeout(() => setFeedbackMesa(''), 3000);
    }
  };

  const salvarNovaEnquete = async (e) => {
    e.preventDefault();
    if (!novaEnquete.pergunta.trim() || !novaEnquete.opcao_a.trim() || !novaEnquete.opcao_b.trim()) return;
    const res = await fetch('/api/enquete', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'X-Studio-Pin': pin,
      },
      body: JSON.stringify({
        pergunta: novaEnquete.pergunta,
        opcao_a: novaEnquete.opcao_a,
        opcao_b: novaEnquete.opcao_b,
        opcao_c: novaEnquete.opcao_c || 'Outra opção',
      }),
    });
    if (res.ok) {
      const atualizada = await res.json();
      setEnquete(atualizada);
      setNovaEnquete({ pergunta: '', opcao_a: '', opcao_b: '', opcao_c: '' });
      localStorage.removeItem('lider_buzios_votou');
      setJaVotou(false);
      setFeedbackMesa('Nova enquete lançada no ar!');
      setTimeout(() => setFeedbackMesa(''), 3000);
    }
  };

  const apagarNoticia = async (id) => {
    await fetch(`/api/noticias/${id}`, {
      method: 'DELETE',
      headers: { 'X-Studio-Pin': pin },
    });
    carregarNoticias(bairroFiltro);
  };

  const apagarRecado = async (id) => {
    await fetch(`/api/recados/${id}`, {
      method: 'DELETE',
      headers: { 'X-Studio-Pin': pin },
    });
    setRecados((prev) => prev.filter((r) => r.id !== id));
  };

  const totalVotos = enquete ? (enquete.votos_a + enquete.votos_b + enquete.votos_c) : 0;
  const pct = (v) => (totalVotos > 0 ? Math.round((v / totalVotos) * 100) : 0);
  const autoDjPausado = Boolean(status?.mesa?.pausado);
  const fonteAtiva = status?.mesa?.fonte_ativa || 'autodj';

  const corTransito = (estado) => {
    if (estado === 'Intenso') return 'text-rose-400';
    if (estado === 'Moderado') return 'text-amber-300';
    return 'text-emerald-400';
  };

  return (
    <div className="min-h-screen bg-[#06131f] text-slate-100 pb-28">
      <audio
        ref={audioRef}
        preload="none"
        onEnded={() => {
          if (fonteAtiva === 'autodj') {
            fetch('/api/autodj/proxima', { method: 'POST' }).then(() => {
              if (audioRef.current) {
                audioRef.current.src = `/api/stream-piloto?t=${Date.now()}`;
                audioRef.current.play().catch(() => {});
              }
              carregarDados();
            });
          }
        }}
      />

      {/* Modal de Leitura da Notícia */}
      {noticiaAberta && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setNoticiaAberta(null)}
        >
          <div
            className="max-w-xl w-full rounded-3xl bg-[#0b2238] border border-sky-700/70 p-6 sm:p-7 shadow-2xl space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-xs">
                <span className="px-2.5 py-1 rounded-md bg-sky-500/20 text-sky-300 font-bold">
                  {noticiaAberta.bairro}
                </span>
                <span className="text-slate-400">{noticiaAberta.publicado_em}</span>
              </div>
              <button
                onClick={() => setNoticiaAberta(null)}
                className="p-1.5 rounded-xl bg-slate-950/70 text-slate-300 hover:text-white transition"
                aria-label="Fechar notícia"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <h3 className="text-xl sm:text-2xl font-extrabold text-white leading-snug">
              {noticiaAberta.titulo}
            </h3>

            <p className="text-sm sm:text-base text-slate-200 leading-relaxed">
              {noticiaAberta.resumo}
            </p>

            <div className="pt-3 border-t border-sky-800/50 flex flex-wrap items-center justify-between gap-3">
              {noticiaAberta.url ? (
                <a
                  href={noticiaAberta.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-sm transition"
                >
                  Ler matéria completa na fonte
                  <ExternalLink className="w-4 h-4" />
                </a>
              ) : (
                <span className="text-xs text-slate-400">Boletim da Redação Rádio Líder Búzios</span>
              )}

              <button
                onClick={() => setNoticiaAberta(null)}
                className="px-4 py-2 rounded-xl bg-slate-950 text-slate-300 hover:text-white text-xs font-semibold transition"
              >
                Fechar
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cabeçalho */}
      <header className="sticky top-0 z-30 bg-[#06131f]/90 backdrop-blur-md border-b border-sky-900/40">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between gap-4">
          <button
            onClick={() => navegar('portal')}
            className="flex items-center gap-3 text-left"
          >
            <img src="/logo-lider-buzios.svg" alt="Rádio Líder Búzios" className="w-11 h-11 rounded-2xl shadow-lg shadow-sky-500/20" />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-extrabold text-lg sm:text-xl tracking-tight text-white">
                  Rádio Líder <span className="text-amber-400">Búzios</span>
                </h1>
                <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                  NO AR
                </span>
              </div>
              <p className="text-xs text-sky-300/80 flex items-center gap-1">
                <Signal className="w-3.5 h-3.5 text-amber-400" />
                {status?.frequencia || 'DIGITAL HD • EM BREVE FM'}
              </p>
            </div>
          </button>

          <div className="flex items-center gap-3 sm:gap-5">
            {rota === 'portal' ? (
              <>
                <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-300">
                  <a href="#estudio" className="hover:text-amber-400 transition">Estúdio</a>
                  <a href="#programacao" className="hover:text-amber-400 transition">Programação</a>
                  <a href="#noticias" className="hover:text-amber-400 transition">Notícias</a>
                  <a href="#mural" className="hover:text-amber-400 transition">Mural</a>
                </nav>
                <button
                  onClick={() => navegar('estudio')}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-sky-500/15 text-sky-300 border border-sky-500/30 hover:bg-sky-500/25 text-xs sm:text-sm font-semibold transition"
                >
                  <Sliders className="w-4 h-4" />
                  Mesa Estúdio
                </button>
              </>
            ) : (
              <button
                onClick={() => navegar('portal')}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-amber-400 text-slate-950 text-xs sm:text-sm font-bold hover:bg-amber-300 transition"
              >
                <ArrowLeft className="w-4 h-4" />
                Voltar ao Portal
              </button>
            )}
          </div>
        </div>
      </header>

      {/* ROTA 1: PORTAL PÚBLICO */}
      {rota === 'portal' && (
        <main className="max-w-7xl mx-auto px-4 pt-6 space-y-6">
          {/* Linha 1: Estúdio + Armação dos Búzios */}
          <section id="estudio" className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            <div className="lg:col-span-8 rounded-3xl bg-gradient-to-br from-[#0b2238] via-[#091b2d] to-[#06131f] border border-sky-800/50 p-6 sm:p-7 shadow-xl flex flex-col justify-between">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
                <div>
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-400">
                    <Sparkles className="w-3.5 h-3.5" />
                    {status?.programa_atual || 'Manhã Líder Búzios'}
                  </span>
                  <h2 className="text-2xl sm:text-3xl font-bold text-white mt-1">
                    {status?.locutor || 'Estúdio 1 - Ao Vivo'}
                  </h2>
                </div>

                <div className="inline-flex rounded-xl bg-slate-950/70 p-1 border border-sky-800/50">
                  <button
                    onClick={() => setModoEstudio('audio')}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                      modoEstudio === 'audio'
                        ? 'bg-sky-500 text-slate-950'
                        : 'text-slate-300 hover:text-white'
                    }`}
                  >
                    <Headphones className="w-3.5 h-3.5" />
                    Só Áudio
                  </button>
                  <button
                    onClick={() => setModoEstudio('camera')}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                      modoEstudio === 'camera'
                        ? 'bg-amber-400 text-slate-950'
                        : 'text-slate-300 hover:text-white'
                    }`}
                  >
                    <Video className="w-3.5 h-3.5" />
                    Câmera Estúdio
                  </button>
                </div>
              </div>

              {modoEstudio === 'camera' ? (
                <div className="relative aspect-video rounded-2xl bg-slate-950 border border-sky-800/60 overflow-hidden flex flex-col items-center justify-center text-center">
                  <div className="absolute top-3 left-3 z-10 flex items-center gap-2 bg-red-600/90 text-white text-[11px] font-bold px-2.5 py-1 rounded-md">
                    <span className="w-2 h-2 rounded-full bg-white animate-ping" />
                    ESTÚDIO CAM 01
                  </div>

                  <video
                    ref={videoRef}
                    controls
                    playsInline
                    muted
                    className={`w-full h-full object-cover ${videoOnline ? 'block' : 'hidden'}`}
                  />

                  {!videoOnline && (
                    <div className="p-6 flex flex-col items-center">
                      <Video className="w-12 h-12 text-sky-400 mb-3 opacity-80" />
                      <p className="font-semibold text-white">Aguardando sinal de vídeo do Estúdio</p>
                      <p className="text-xs text-slate-400 max-w-md mt-1">
                        Transmissão simultânea de áudio e imagem da Rádio Líder Búzios
                      </p>
                    </div>
                  )}
                </div>
              ) : (
                <div className="rounded-2xl bg-slate-950/60 border border-sky-800/40 p-6 sm:p-7 flex flex-col sm:flex-row items-center justify-between gap-6 my-auto">
                  <div className="flex items-center gap-5">
                    <button
                      onClick={togglePlay}
                      className="w-16 h-16 rounded-2xl bg-amber-400 hover:bg-amber-300 text-slate-950 flex items-center justify-center shadow-lg shadow-amber-400/20 transition shrink-0"
                    >
                      {isPlaying ? <Pause className="w-8 h-8 fill-current" /> : <Play className="w-8 h-8 fill-current ml-1" />}
                    </button>
                    <div>
                      <p className="text-xs uppercase tracking-wider text-sky-400 font-semibold">Tocando Agora</p>
                      <p className="text-lg sm:text-xl font-bold text-white mt-0.5">
                        {status?.tocando_agora || 'Rádio Líder Búzios - O Som da Península'}
                      </p>
                      <p className="text-xs text-slate-400 mt-1">
                        A voz e a música de Armação dos Búzios • Transmissão Digital HD
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Painel Armação dos Búzios (Tempo, Mar, Maré e Trânsito) */}
            <div id="buzios-agora" className="lg:col-span-4 rounded-3xl bg-[#0b2238]/90 border border-sky-800/50 p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-sky-400 flex items-center gap-1.5">
                    <MapPin className="w-4 h-4 text-amber-400" />
                    Armação dos Búzios
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {buzios?.atualizado_em ? `Atualizado ${buzios.atualizado_em}` : ''}
                  </span>
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {['Centro', 'Geribá', 'Ferradura', 'Manguinhos', 'Tucuns', 'Rasa'].map((b) => (
                    <button
                      key={b}
                      type="button"
                      onClick={() => setBairroClima(b)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition ${
                        bairroClima === b
                          ? 'bg-sky-500 text-slate-950'
                          : 'bg-slate-950/60 text-slate-300 hover:bg-sky-900/60'
                      }`}
                    >
                      {b}
                    </button>
                  ))}
                </div>

                {(() => {
                  const ativo = buzios?.bairros?.[bairroClima] || buzios?.bairros?.Centro;
                  return (
                    <>
                      <div className="mt-4 flex items-end justify-between">
                        <div>
                          <div className="text-4xl font-extrabold text-white">
                            {ativo?.temperatura_c ?? buzios?.temperatura_c ?? 27}°C
                          </div>
                          <p className="text-xs text-amber-300 font-semibold mt-1">
                            {ativo?.praia || 'Orla Bardot / Centro'} • Sensação {ativo?.sensacao_c ?? 28}°C
                          </p>
                          <p className="text-xs text-sky-200 mt-0.5">{ativo?.condicao || buzios?.condicao || 'Tempo firme'}</p>
                        </div>
                        <Sun className="w-11 h-11 text-amber-400 shrink-0" />
                      </div>

                      <div className="mt-4 space-y-2 text-sm">
                        <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-950/50">
                          <span className="flex items-center gap-2 text-slate-300 text-xs"><Wind className="w-4 h-4 text-sky-400" /> Vento</span>
                          <span className="font-semibold text-white text-xs">{ativo?.vento || buzios?.vento || '--'}</span>
                        </div>
                        <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-950/50">
                          <span className="flex items-center gap-2 text-slate-300 text-xs"><Waves className="w-4 h-4 text-sky-400" /> Tábua de Maré</span>
                          <span className="font-semibold text-white text-xs">{buzios?.mare || '--'}</span>
                        </div>
                        <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-950/50">
                          <span className="flex items-center gap-2 text-slate-300 text-xs"><Waves className="w-4 h-4 text-amber-400" /> Mar / Ondas</span>
                          <span className="font-semibold text-white text-xs">{ativo?.ondas || buzios?.ondas_centro || '--'}</span>
                        </div>
                      </div>
                    </>
                  );
                })()}
              </div>

              <div className="mt-4 pt-3 border-t border-sky-800/40">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                    <Navigation className="w-3.5 h-3.5 text-emerald-400" /> Trânsito na Península
                  </span>
                  <span className="text-[10px] text-slate-500">Fonte: {buzios?.fonte || 'Open-Meteo'}</span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="p-2 rounded-lg bg-slate-950/60">
                    <div className="text-slate-400">Pórtico</div>
                    <div className={`font-bold mt-0.5 ${corTransito(buzios?.transito?.portico)}`}>
                      {buzios?.transito?.portico || 'Livre'}
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-950/60">
                    <div className="text-slate-400">Usina</div>
                    <div className={`font-bold mt-0.5 ${corTransito(buzios?.transito?.estrada_usina)}`}>
                      {buzios?.transito?.estrada_usina || 'Livre'}
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-950/60">
                    <div className="text-slate-400">Centro</div>
                    <div className={`font-bold mt-0.5 ${corTransito(buzios?.transito?.centro)}`}>
                      {buzios?.transito?.centro || 'Livre'}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          {/* Linha 2: Grade de Programação + Enquete Interativa */}
          <section id="programacao" className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            <div className="lg:col-span-7 p-6 rounded-3xl bg-[#0b2238]/75 border border-sky-800/40 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-bold text-white flex items-center gap-2">
                    <Clock className="w-5 h-5 text-amber-400" />
                    Grade de Programação
                  </h3>
                  <span className="text-xs text-slate-400">Horário de Brasília</span>
                </div>

                <div className="space-y-2.5">
                  {programacao.map((p) => (
                    <div
                      key={p.id}
                      className={`p-3.5 rounded-2xl border flex flex-wrap items-center justify-between gap-2 transition ${
                        p.no_ar_agora
                          ? 'bg-amber-400/10 border-amber-400/50'
                          : 'bg-slate-950/50 border-sky-900/40'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <span className="text-xs font-mono font-bold px-2.5 py-1 rounded-lg bg-slate-950 text-sky-300">
                          {p.horario_texto}
                        </span>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-sm text-white">{p.programa}</span>
                            {p.no_ar_agora && (
                              <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full bg-amber-400 text-slate-950">
                                No Ar
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-slate-400">{p.apresentador} • {p.estilo}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="lg:col-span-5 p-6 rounded-3xl bg-[#0b2238]/75 border border-sky-800/40 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-lg font-bold text-white flex items-center gap-2">
                    <BarChart3 className="w-5 h-5 text-sky-400" />
                    Enquete dos Ouvintes
                  </h3>
                  <span className="text-xs text-slate-400">{totalVotos} votos</span>
                </div>

                {enquete && (
                  <>
                    <p className="text-sm font-semibold text-sky-100 mb-4">{enquete.pergunta}</p>
                    <div className="space-y-3">
                      {[
                        { key: 'a', label: enquete.opcao_a, votos: enquete.votos_a },
                        { key: 'b', label: enquete.opcao_b, votos: enquete.votos_b },
                        { key: 'c', label: enquete.opcao_c, votos: enquete.votos_c },
                      ].map((op) => {
                        const percentual = pct(op.votos);
                        return (
                          <button
                            key={op.key}
                            onClick={() => votarNaEnquete(op.key)}
                            disabled={jaVotou}
                            className="w-full text-left relative overflow-hidden rounded-xl bg-slate-950/70 border border-sky-800/50 hover:border-amber-400/60 p-3.5 transition"
                          >
                            <div
                              className="absolute inset-y-0 left-0 bg-sky-500/20 transition-all duration-500"
                              style={{ width: `${percentual}%` }}
                            />
                            <div className="relative flex items-center justify-between text-xs sm:text-sm font-semibold">
                              <span className="text-white">{op.label}</span>
                              <span className="text-amber-300">{percentual}%</span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </>
                )}
              </div>

              <p className="text-[11px] text-slate-400 mt-4 pt-3 border-t border-sky-800/40">
                {jaVotou ? 'Seu voto já foi computado nesta enquete.' : 'Clique em uma opção para participar ao vivo.'}
              </p>
            </div>
          </section>

          {/* Linha 3: Notícias de Búzios (Cards alinhados e clicáveis) + Mural Ao Vivo */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div id="noticias" className="lg:col-span-7 p-6 rounded-3xl bg-[#0b2238]/75 border border-sky-800/40 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-sky-800/40">
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <Newspaper className="w-5 h-5 text-amber-400" />
                  Notícias de Búzios
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {['Todos', 'Búzios', 'Centro', 'Geribá', 'Manguinhos', 'Tucuns', 'Rasa'].map((b) => (
                    <button
                      key={b}
                      onClick={() => setBairroFiltro(b)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition ${
                        bairroFiltro === b
                          ? 'bg-amber-400 text-slate-950'
                          : 'bg-slate-950/60 text-slate-300 hover:bg-sky-900/60'
                      }`}
                    >
                      {b}
                    </button>
                  ))}
                </div>
              </div>

              {noticias.length === 0 ? (
                <div className="p-8 text-center text-sm text-slate-400 rounded-2xl bg-slate-950/50">
                  Nenhuma notícia encontrada para este filtro no momento.
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  {noticias.slice(0, 6).map((item) => (
                    <article
                      key={item.id}
                      onClick={() => setNoticiaAberta(item)}
                      className="cursor-pointer group p-4 rounded-2xl bg-slate-950/60 border border-sky-800/40 hover:border-amber-400/60 hover:bg-slate-950/90 transition flex flex-col justify-between min-h-[165px]"
                    >
                      <div>
                        <div className="flex items-center justify-between text-[11px] mb-2">
                          <span className="px-2 py-0.5 rounded-md bg-sky-500/15 text-sky-300 font-semibold">
                            {item.bairro}
                          </span>
                          <span className="text-slate-400">{item.publicado_em}</span>
                        </div>
                        <h4 className="font-bold text-sm text-white group-hover:text-amber-300 transition line-clamp-2 leading-snug">
                          {item.titulo}
                        </h4>
                        <p className="text-xs text-slate-300 mt-1.5 line-clamp-2 leading-relaxed">
                          {item.resumo}
                        </p>
                      </div>

                      <div className="mt-3 pt-2 border-t border-sky-900/40 flex items-center justify-between text-[11px] font-semibold text-sky-400 group-hover:text-amber-300">
                        <span>Abrir notícia</span>
                        <ExternalLink className="w-3.5 h-3.5" />
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </div>

            <div id="mural" className="lg:col-span-5 space-y-6">
              <div className="p-6 rounded-3xl bg-[#0b2238]/80 border border-sky-800/50">
                <h3 className="text-lg font-bold text-white mb-1">Mural Ao Vivo no Estúdio</h3>
                <p className="text-xs text-slate-400 mb-4">Mande seu alô ou peça sua música direto para o locutor.</p>

                <form onSubmit={handleEnviarRecado} className="space-y-3">
                  <div className="grid grid-cols-2 gap-2.5">
                    <input
                      type="text"
                      placeholder="Seu nome"
                      value={nome}
                      onChange={(e) => setNome(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950/80 border border-sky-800/60 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-amber-400"
                      required
                    />
                    <select
                      value={bairro}
                      onChange={(e) => setBairro(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-slate-950/80 border border-sky-800/60 text-sm text-white focus:outline-none focus:border-amber-400"
                    >
                      <option value="Centro">Centro</option>
                      <option value="Geribá">Geribá</option>
                      <option value="Ferradura">Ferradura</option>
                      <option value="Manguinhos">Manguinhos</option>
                      <option value="Tucuns">Tucuns</option>
                      <option value="Cem Braças">Cem Braças</option>
                      <option value="Rasa">Rasa</option>
                      <option value="Visitante">Visitante / Turista</option>
                    </select>
                  </div>

                  <div className="flex gap-2">
                    <input
                      type="text"
                      placeholder="Escreva seu recado..."
                      value={mensagem}
                      onChange={(e) => setMensagem(e.target.value)}
                      className="flex-1 px-3.5 py-2 rounded-xl bg-slate-950/80 border border-sky-800/60 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-amber-400"
                      required
                    />
                    <button
                      type="submit"
                      disabled={enviando}
                      className="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-sm flex items-center gap-1.5 transition shrink-0"
                    >
                      <Send className="w-4 h-4" />
                      Enviar
                    </button>
                  </div>
                </form>

                <div className="mt-4 space-y-2.5 max-h-64 overflow-y-auto pr-1">
                  {recados.map((r) => (
                    <div key={r.id} className="p-3 rounded-xl bg-slate-950/60 border border-sky-900/40 text-sm">
                      <div className="flex items-center justify-between text-xs mb-1">
                        <span className="font-bold text-amber-300">{r.nome} • {r.bairro}</span>
                        <span className="text-slate-500">{r.hora}</span>
                      </div>
                      <p className="text-slate-200 text-xs sm:text-sm">{r.mensagem}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div id="comercial" className="p-5 rounded-3xl bg-gradient-to-r from-amber-500/15 to-sky-500/15 border border-amber-400/30">
                <div className="flex items-center gap-2 text-amber-300 font-bold text-sm">
                  <Megaphone className="w-4 h-4" />
                  Espaço Comercial & Parceiros Locais
                </div>
                <p className="text-xs text-slate-300 mt-1.5 leading-relaxed">
                  Divulgue sua empresa na programação ao vivo e no portal digital da Rádio Líder Búzios com spots nos programas e destaque no guia comercial.
                </p>
              </div>
            </div>
          </section>
        </main>
      )}

      {/* ROTA 2: MESA DE CONTROLE DO ESTÚDIO */}
      {rota === 'estudio' && (
        <main className="max-w-5xl mx-auto px-4 pt-8 space-y-6">
          {!autenticado ? (
            <div className="max-w-md mx-auto p-6 rounded-3xl bg-[#0b2238] border border-sky-800/60 shadow-xl">
              <div className="w-12 h-12 rounded-2xl bg-amber-400/15 text-amber-400 flex items-center justify-center mb-4">
                <Lock className="w-6 h-6" />
              </div>
              <h2 className="text-xl font-bold text-white">Acesso à Mesa do Estúdio</h2>
              <p className="text-xs text-slate-400 mt-1">
                Digite o PIN de operação da Rádio Líder Búzios (padrão inicial: <code className="text-amber-300">buzios2026</code>).
              </p>
              {erroPin && <p className="text-xs text-red-400 mt-2">{erroPin}</p>}
              <form onSubmit={entrarMesa} className="mt-4 space-y-3">
                <input
                  type="password"
                  placeholder="PIN do Estúdio"
                  value={pin}
                  onChange={(e) => setPin(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-slate-950 border border-sky-800 text-white focus:outline-none focus:border-amber-400"
                  required
                />
                <button
                  type="submit"
                  className="w-full py-2.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-sm transition"
                >
                  Entrar na Mesa
                </button>
              </form>
            </div>
          ) : (
            <>
              {feedbackMesa && (
                <div className="p-3.5 rounded-2xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-200 text-sm font-semibold flex items-center gap-2">
                  <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  {feedbackMesa}
                </div>
              )}

              {/* Seletor de Fonte: AutoDJ Nuvem vs Mesa Física Edson Ramos */}
              <div className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/60 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <Radio className="w-5 h-5 text-amber-400" />
                      Modo de Operação da Emissora
                    </h2>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Alterne entre a programação 24h no servidor ou o sinal ao vivo vindo da mesa física de som.
                    </p>
                  </div>

                  <div className="inline-flex rounded-xl bg-slate-950 p-1 border border-sky-800/60">
                    <button
                      type="button"
                      onClick={() => alternarFonteTransmissao('autodj')}
                      className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                        fonteAtiva === 'autodj'
                          ? 'bg-sky-500 text-slate-950'
                          : 'text-slate-300 hover:text-white'
                      }`}
                    >
                      AutoDJ Nuvem (24h)
                    </button>
                    <button
                      type="button"
                      onClick={() => alternarFonteTransmissao('mesa_externa')}
                      className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                        fonteAtiva === 'mesa_externa'
                          ? 'bg-amber-400 text-slate-950'
                          : 'text-slate-300 hover:text-white'
                      }`}
                    >
                      Mesa Física / Estúdio Edson Ramos
                    </button>
                  </div>
                </div>

                <div className="p-4 rounded-2xl bg-slate-950/70 border border-sky-900/50 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
                  <div className="md:col-span-8">
                    <label className="block text-[11px] font-semibold text-slate-400 mb-1">
                      URL do Stream da Mesa Física (Icecast / RadioBOSS / BUTT)
                    </label>
                    <input
                      type="text"
                      value={urlMesaExterna}
                      onChange={(e) => setUrlMesaExterna(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-900 border border-sky-800/60 text-xs font-mono text-sky-200"
                    />
                  </div>
                  <div className="md:col-span-4">
                    <button
                      type="button"
                      onClick={() => alternarFonteTransmissao('mesa_externa')}
                      className="w-full py-2 px-4 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs transition"
                    >
                      Conectar Sinal da Mesa
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1 text-xs">
                  <div className="p-2.5 rounded-xl bg-slate-950/60 border border-sky-900/40">
                    <span className="block text-[10px] uppercase text-slate-400">Servidor / Host</span>
                    <span className="font-mono font-bold text-sky-300">{window.location.hostname}</span>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-950/60 border border-sky-900/40">
                    <span className="block text-[10px] uppercase text-slate-400">Porta Icecast</span>
                    <span className="font-mono font-bold text-sky-300">8000</span>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-950/60 border border-sky-900/40">
                    <span className="block text-[10px] uppercase text-slate-400">Mountpoint</span>
                    <span className="font-mono font-bold text-amber-300">/ao-vivo.mp3</span>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-950/60 border border-sky-900/40">
                    <span className="block text-[10px] uppercase text-slate-400">Formato / Bitrate</span>
                    <span className="font-mono font-bold text-emerald-300">MP3 • 128/192 kbps</span>
                  </div>
                </div>
              </div>

              {/* Mesa de Som Local: AutoDJ + Microfone Web */}
              <div className="p-6 rounded-3xl bg-gradient-to-r from-[#0b2238] to-[#112a45] border border-sky-700/60 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-sky-800/50">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-sky-400">Deck Musical (AutoDJ)</span>
                    <p className="text-base font-bold text-white mt-0.5">{status?.tocando_agora || 'Carregando faixa...'}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => enviarComandoAutoDj(autoDjPausado ? 'retomar' : 'pausar')}
                      className="px-3.5 py-2 rounded-xl bg-slate-950 hover:bg-slate-900 text-sky-300 border border-sky-700/50 text-xs font-bold flex items-center gap-1.5 transition"
                    >
                      {autoDjPausado ? <Play className="w-4 h-4" /> : <Pause className="w-4 h-4" />}
                      {autoDjPausado ? 'Retomar Música' : 'Pausar Música'}
                    </button>
                    <button
                      type="button"
                      onClick={() => enviarComandoAutoDj('pular')}
                      className="px-3.5 py-2 rounded-xl bg-slate-950 hover:bg-slate-900 text-amber-300 border border-amber-500/40 text-xs font-bold flex items-center gap-1.5 transition"
                    >
                      <SkipForward className="w-4 h-4" />
                      Próxima Faixa
                    </button>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className={`w-3 h-3 rounded-full ${micAtivo ? 'bg-red-500 animate-ping' : 'bg-slate-600'}`} />
                      <h2 className="text-lg font-bold text-white">Microfone Rápido via Navegador (Boletins / Externas)</h2>
                    </div>
                    <p className="text-xs text-slate-300 mt-1">
                      {micAtivo
                        ? 'Microfone NO AR! Voz ativa com filtro vocal e música reduzida.'
                        : 'Use para entradas rápidas sem mesa física, com filtro passa-alta e noise gate.'}
                    </p>
                    {erroMic && <p className="text-xs text-red-400 mt-1">{erroMic}</p>}

                    <div className="mt-3 w-64 h-2.5 rounded-full bg-slate-950 overflow-hidden border border-sky-800/60">
                      <div
                        className="h-full bg-gradient-to-r from-emerald-400 via-amber-400 to-red-500 transition-all duration-75"
                        style={{ width: `${nivelMic}%` }}
                      />
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={micAtivo ? () => pararMicrofone(false) : iniciarMicrofone}
                    className={`px-5 py-3 rounded-2xl font-bold text-sm flex items-center gap-2 shadow-lg transition shrink-0 ${
                      micAtivo
                        ? 'bg-red-600 hover:bg-red-500 text-white shadow-red-600/30'
                        : 'bg-emerald-400 hover:bg-emerald-300 text-slate-950 shadow-emerald-400/20'
                    }`}
                  >
                    {micAtivo ? (
                      <>
                        <MicOff className="w-5 h-5" />
                        Fechar Microfone
                      </>
                    ) : (
                      <>
                        <Mic className="w-5 h-5" />
                        Abrir Microfone Ao Vivo
                      </>
                    )}
                  </button>
                </div>
              </div>

              {/* Gerenciador de Acervo MP3 (Músicas & Vinhetas) */}
              <div className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/50 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <Music className="w-5 h-5 text-sky-400" />
                      Acervo do AutoDJ (Músicas & Vinhetas MP3)
                    </h2>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Envie músicas e vinhetas do Edson Ramos direto para a programação (1 vinheta a cada 2 músicas).
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <label className="cursor-pointer px-3.5 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs flex items-center gap-1.5 transition">
                      <Upload className="w-4 h-4" />
                      {enviandoMp3 ? 'Enviando...' : 'Subir Música (.mp3)'}
                      <input type="file" accept=".mp3,audio/mpeg" className="hidden" onChange={(e) => handleUploadMp3(e, 'musicas')} />
                    </label>
                    <label className="cursor-pointer px-3.5 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs flex items-center gap-1.5 transition">
                      <Upload className="w-4 h-4" />
                      {enviandoMp3 ? 'Enviando...' : 'Subir Vinheta (.mp3)'}
                      <input type="file" accept=".mp3,audio/mpeg" className="hidden" onChange={(e) => handleUploadMp3(e, 'vinhetas')} />
                    </label>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                  <div className="p-4 rounded-2xl bg-slate-950/60 border border-sky-900/40">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-sky-300 mb-2">
                      Músicas na Programação ({acervo.musicas.length})
                    </h3>
                    <div className="space-y-1.5 max-h-40 overflow-y-auto">
                      {acervo.musicas.map((m) => (
                        <div key={m} className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-slate-900/80">
                          <span className="truncate text-slate-200">{m}</span>
                          <button type="button" onClick={() => removerMp3('musicas', m)} className="text-red-400 hover:text-red-300 shrink-0">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-slate-950/60 border border-sky-900/40">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-amber-300 mb-2">
                      Vinhetas & Plástica ({acervo.vinhetas.length})
                    </h3>
                    <div className="space-y-1.5 max-h-40 overflow-y-auto">
                      {acervo.vinhetas.length === 0 ? (
                        <p className="text-xs text-slate-500">Nenhuma vinheta enviada ainda.</p>
                      ) : (
                        acervo.vinhetas.map((v) => (
                          <div key={v} className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-slate-900/80">
                            <span className="truncate text-slate-200">{v}</span>
                            <button type="button" onClick={() => removerMp3('vinhetas', v)} className="text-red-400 hover:text-red-300 shrink-0">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {/* Controle No Ar */}
              <form onSubmit={salvarStatusNoAr} className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/50 space-y-4">
                <h2 className="text-lg font-bold text-white">Identificação do Programa No Ar</h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Programa Atual</label>
                    <input
                      type="text"
                      value={formStatus.programa_atual}
                      onChange={(e) => setFormStatus({ ...formStatus, programa_atual: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Locutor / Estúdio</label>
                    <input
                      type="text"
                      value={formStatus.locutor}
                      onChange={(e) => setFormStatus({ ...formStatus, locutor: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Slogan / Destaque</label>
                    <input
                      type="text"
                      value={formStatus.tocando_agora}
                      onChange={(e) => setFormStatus({ ...formStatus, tocando_agora: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Identificação de Frequência</label>
                    <input
                      type="text"
                      value={formStatus.frequencia}
                      onChange={(e) => setFormStatus({ ...formStatus, frequencia: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-sm transition"
                >
                  Atualizar Identificação No Ar
                </button>
              </form>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <form onSubmit={publicarNoticia} className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/50 space-y-3">
                  <h3 className="text-base font-bold text-white">Publicar Notícia Extra</h3>
                  <select
                    value={novaNoticia.bairro}
                    onChange={(e) => setNovaNoticia({ ...novaNoticia, bairro: e.target.value })}
                    className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                  >
                    <option value="Búzios">Búzios (Geral)</option>
                    <option value="Centro">Centro</option>
                    <option value="Geribá">Geribá</option>
                    <option value="Manguinhos">Manguinhos</option>
                    <option value="Tucuns">Tucuns</option>
                    <option value="Cem Braças">Cem Braças</option>
                    <option value="Rasa">Rasa</option>
                  </select>
                  <input
                    type="text"
                    placeholder="Manchete da notícia"
                    value={novaNoticia.titulo}
                    onChange={(e) => setNovaNoticia({ ...novaNoticia, titulo: e.target.value })}
                    className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    required
                  />
                  <textarea
                    rows="3"
                    placeholder="Resumo da notícia..."
                    value={novaNoticia.resumo}
                    onChange={(e) => setNovaNoticia({ ...novaNoticia, resumo: e.target.value })}
                    className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    required
                  />
                  <input
                    type="url"
                    placeholder="Link da matéria completa (opcional)"
                    value={novaNoticia.url}
                    onChange={(e) => setNovaNoticia({ ...novaNoticia, url: e.target.value })}
                    className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                  />
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-sm transition"
                  >
                    Publicar no Portal
                  </button>

                  <div className="pt-3 border-t border-sky-800/40 space-y-2 max-h-40 overflow-y-auto">
                    {noticias.map((n) => (
                      <div key={n.id} className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-slate-950/60">
                        <span className="truncate text-slate-200">[{n.bairro}] {n.titulo}</span>
                        <button type="button" onClick={() => apagarNoticia(n.id)} className="text-red-400 hover:text-red-300 shrink-0">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                  </div>
                </form>

                <div className="space-y-6">
                  <form onSubmit={salvarNovaEnquete} className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/50 space-y-3">
                    <h3 className="text-base font-bold text-white">Lançar Nova Enquete</h3>
                    <input
                      type="text"
                      placeholder="Pergunta da enquete..."
                      value={novaEnquete.pergunta}
                      onChange={(e) => setNovaEnquete({ ...novaEnquete, pergunta: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                      required
                    />
                    <input
                      type="text"
                      placeholder="Opção A"
                      value={novaEnquete.opcao_a}
                      onChange={(e) => setNovaEnquete({ ...novaEnquete, opcao_a: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                      required
                    />
                    <input
                      type="text"
                      placeholder="Opção B"
                      value={novaEnquete.opcao_b}
                      onChange={(e) => setNovaEnquete({ ...novaEnquete, opcao_b: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                      required
                    />
                    <input
                      type="text"
                      placeholder="Opção C"
                      value={novaEnquete.opcao_c}
                      onChange={(e) => setNovaEnquete({ ...novaEnquete, opcao_c: e.target.value })}
                      className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-sky-800/60 text-sm text-white"
                    />
                    <button
                      type="submit"
                      className="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-sm transition"
                    >
                      Publicar Enquete (Zera Votos)
                    </button>
                  </form>

                  <div className="p-6 rounded-3xl bg-[#0b2238] border border-sky-800/50 space-y-3">
                    <h3 className="text-base font-bold text-white">Moderação do Mural ({recados.length})</h3>
                    <div className="space-y-2 max-h-48 overflow-y-auto">
                      {recados.map((r) => (
                        <div key={r.id} className="flex items-start justify-between gap-2 p-2.5 rounded-xl bg-slate-950/60 text-xs">
                          <div>
                            <span className="font-bold text-amber-300">{r.nome} ({r.bairro}): </span>
                            <span className="text-slate-200">{r.mensagem}</span>
                          </div>
                          <button onClick={() => apagarRecado(r.id)} className="text-red-400 hover:text-red-300 shrink-0">
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </>
          )}
        </main>
      )}

      {/* Player Persistente Fixo na Base */}
      <footer className="fixed bottom-0 inset-x-0 z-40 bg-[#040d16]/95 backdrop-blur-lg border-t border-sky-800/60">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={togglePlay}
              className="w-11 h-11 rounded-full bg-amber-400 hover:bg-amber-300 text-slate-950 flex items-center justify-center shrink-0 transition"
              aria-label={isPlaying ? 'Pausar rádio' : 'Ouvir rádio ao vivo'}
            >
              {isPlaying ? <Pause className="w-5 h-5 fill-current" /> : <Play className="w-5 h-5 fill-current ml-0.5" />}
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="inline-block w-2 h-2 rounded-full bg-red-500 animate-pulse" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-amber-400">
                  {status?.programa_atual || 'Ao Vivo'}
                </span>
              </div>
              <p className="text-sm font-semibold text-white truncate">
                {status?.tocando_agora || 'Rádio Líder Búzios'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {rota === 'portal' && (
              <button
                onClick={() => setModoEstudio(modoEstudio === 'audio' ? 'camera' : 'audio')}
                className="px-3 py-1.5 rounded-lg bg-sky-900/50 hover:bg-sky-800/70 text-xs font-semibold text-sky-200 border border-sky-700/50 transition"
              >
                {modoEstudio === 'audio' ? 'Ver Estúdio' : 'Modo Áudio'}
              </button>
            )}

            <div className="hidden sm:flex items-center gap-2">
              <button onClick={toggleMute} className="text-slate-300 hover:text-white">
                {isMuted ? <VolumeX className="w-5 h-5" /> : <Volume2 className="w-5 h-5" />}
              </button>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={isMuted ? 0 : volume}
                onChange={handleVolumeChange}
                className="w-24 accent-amber-400 cursor-pointer"
              />
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}

