"""Sintetizador procedimental y gestor de audio (SoundManager).

Todos los efectos se pregeneran en memoria al arrancar el juego usando
buffers PCM de 16 bits (mono, 44.1 kHz) y se reproducen con baja latencia.
"""

from __future__ import annotations

import array
import math
from pathlib import Path
import random
import time
import pygame

SAMPLE_RATE = 44100
SAMPLE_BITS = -16
AUDIO_CHANNELS = 1
AUDIO_BUFFER = 512
NUM_MIXER_CHANNELS = 16

DEFAULT_MASTER_VOLUME = 1.0
MUSIC_VOLUME = 0.25
MIN_REPEAT_INTERVAL = 0.04

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
MUSIC_EXTENSIONS = (".ogg", ".mp3", ".wav")


def pre_init_audio() -> bool:
    """Configura el mixer antes de pygame.init() para minimizar latencia."""
    try:
        pygame.mixer.pre_init(SAMPLE_RATE, SAMPLE_BITS, AUDIO_CHANNELS, AUDIO_BUFFER)
        return True
    except pygame.error:
        return False


def _envelope(
    index: int,
    total_samples: int,
    attack_samples: int,
    release_samples: int,
    decay_curve: float = 1.0,
) -> float:
    """Envolvente de ataque y decaimiento para evitar clics al inicio o final."""
    if total_samples <= 1:
        return 0.0

    # Fade-in lineal corto
    if attack_samples > 0 and index < attack_samples:
        attack_gain = index / attack_samples
    else:
        attack_gain = 1.0

    # Caída progresiva a lo largo del sonido
    progress = index / (total_samples - 1)
    body_gain = (1.0 - progress) ** decay_curve if decay_curve > 0.0 else 1.0

    # Fade-out garantizado al final del buffer
    remaining = total_samples - 1 - index
    if release_samples > 0 and remaining < release_samples:
        release_gain = remaining / release_samples
    else:
        release_gain = 1.0

    return attack_gain * body_gain * release_gain


def _sample_waveform(waveform: str, phase: float, rng: random.Random) -> float:
    """Evalúa una muestra en [-1.0, 1.0] según la forma de onda elegida."""
    if waveform == "sine":
        return math.sin(phase)
    if waveform == "square":
        return 1.0 if math.sin(phase) >= 0.0 else -1.0
    if waveform == "triangle":
        return (2.0 / math.pi) * math.asin(math.sin(phase))
    if waveform == "noise":
        return rng.uniform(-1.0, 1.0)
    return math.sin(phase)


def generate_tone(
    waveform: str,
    freq: float,
    duration: float,
    amplitude: float = 0.8,
    attack: float = 0.005,
    release: float = 0.02,
    decay_curve: float = 1.4,
    mod_rate: float = 0.0,
    mod_depth: float = 0.0,
    seed: int = 1,
) -> list[float]:
    """Genera una onda de frecuencia constante con envolvente suave."""
    total = max(1, int(SAMPLE_RATE * duration))
    atk_n = min(total // 2, int(SAMPLE_RATE * attack))
    rel_n = min(total // 2, int(SAMPLE_RATE * release))
    rng = random.Random(seed)
    phase_step = math.tau * freq / SAMPLE_RATE
    phase = 0.0
    samples: list[float] = [0.0] * total

    for i in range(total):
        env = _envelope(i, total, atk_n, rel_n, decay_curve)
        if mod_rate > 0.0 and mod_depth > 0.0:
            t = i / SAMPLE_RATE
            env *= 1.0 - mod_depth * (0.5 - 0.5 * math.sin(math.tau * mod_rate * t))
        samples[i] = _sample_waveform(waveform, phase, rng) * env * amplitude
        phase += phase_step
    return samples


def generate_sweep(
    waveform: str,
    start_freq: float,
    end_freq: float,
    duration: float,
    amplitude: float = 0.8,
    attack: float = 0.005,
    release: float = 0.02,
    decay_curve: float = 1.2,
    exponential: bool = True,
    mod_rate: float = 0.0,
    mod_depth: float = 0.0,
    seed: int = 7,
) -> list[float]:
    """Genera un barrido continuo de frecuencia (pitch sweep) sin cortes de fase."""
    total = max(1, int(SAMPLE_RATE * duration))
    atk_n = min(total // 2, int(SAMPLE_RATE * attack))
    rel_n = min(total // 2, int(SAMPLE_RATE * release))
    rng = random.Random(seed)
    phase = 0.0
    samples: list[float] = [0.0] * total
    freq_ratio = end_freq / max(1.0, start_freq)

    for i in range(total):
        progress = i / max(1, total - 1)
        if exponential and start_freq > 0.0 and end_freq > 0.0:
            freq = start_freq * (freq_ratio ** progress)
        else:
            freq = start_freq + (end_freq - start_freq) * progress

        env = _envelope(i, total, atk_n, rel_n, decay_curve)
        if mod_rate > 0.0 and mod_depth > 0.0:
            t = i / SAMPLE_RATE
            env *= 1.0 - mod_depth * (0.5 - 0.5 * math.sin(math.tau * mod_rate * t))

        samples[i] = _sample_waveform(waveform, phase, rng) * env * amplitude
        phase += math.tau * freq / SAMPLE_RATE
    return samples


def generate_chord(
    freqs: tuple[float, ...],
    waveform: str,
    duration: float,
    amplitude: float = 0.8,
    attack: float = 0.006,
    release: float = 0.035,
    decay_curve: float = 1.6,
) -> list[float]:
    """Superpone varias frecuencias en un acorde balanceado."""
    if not freqs:
        return []
    per_voice_amp = amplitude / len(freqs)
    voices = [
        generate_tone(
            waveform=waveform,
            freq=f,
            duration=duration,
            amplitude=per_voice_amp,
            attack=attack,
            release=release,
            decay_curve=decay_curve,
        )
        for f in freqs
    ]
    total = len(voices[0])
    out = [0.0] * total
    for v in voices:
        for i in range(total):
            out[i] += v[i]
    return out


def generate_arpeggio(
    freqs: tuple[float, ...],
    waveform: str,
    note_duration: float,
    step_duration: float | None = None,
    amplitude: float = 0.8,
    attack: float = 0.005,
    release: float = 0.03,
    decay_curve: float = 1.5,
) -> list[float]:
    """Encadena varias notas cortas en un mismo buffer (con solapamiento opcional)."""
    if not freqs:
        return []
    step = note_duration if step_duration is None else step_duration
    step_samples = max(1, int(SAMPLE_RATE * step))
    note_samples = max(1, int(SAMPLE_RATE * note_duration))
    total = step_samples * (len(freqs) - 1) + note_samples
    out = [0.0] * total

    for idx, freq in enumerate(freqs):
        # La última nota respira un poco más para cerrar bien la frase musical
        dur = note_duration * 1.35 if idx == len(freqs) - 1 else note_duration
        tone = generate_tone(
            waveform=waveform,
            freq=freq,
            duration=dur,
            amplitude=amplitude,
            attack=attack,
            release=release,
            decay_curve=decay_curve,
        )
        offset = idx * step_samples
        if offset + len(tone) > len(out):
            out.extend([0.0] * (offset + len(tone) - len(out)))
        for i, val in enumerate(tone):
            out[offset + i] += val
    return out


def mix_to_pcm16(tracks: list[tuple[list[float], float, int]]) -> array.array:
    """Mezcla múltiples pistas (samples, ganancia, offset_muestras) en array('h') de 16 bits."""
    if not tracks:
        return array.array("h", [0])

    total = max(offset + len(samples) for samples, _, offset in tracks)
    mixed = [0.0] * total

    for samples, gain, offset in tracks:
        for i, val in enumerate(samples):
            mixed[offset + i] += val * gain

    peak = max((abs(v) for v in mixed), default=1.0)
    norm = 0.96 / peak if peak > 0.96 else 1.0

    pcm = array.array("h")
    for val in mixed:
        scaled = max(-1.0, min(1.0, val * norm))
        pcm.append(int(scaled * 32767))
    return pcm


def generate_arcade_action_loop(bpm: float = 152.0, bars: int = 8) -> array.array:
    """Genera un bucle musical chiptune/synth frenético en La menor (~152 BPM, 8 compases).

    Usa caché de clips cortos de notas y percusión para sintetizar 8 compases limpios
    en memoria en pocos milisegundos sin clics en el borde del bucle.
    """
    steps_per_bar = 16  # Semicorcheas
    total_steps = max(16, bars * steps_per_bar)
    step_dur = 60.0 / bpm / 4.0
    step_samples = max(1, int(round(SAMPLE_RATE * step_dur)))
    total_samples = total_steps * step_samples
    buf = [0.0] * total_samples

    def _stamp(clip: list[float], start: int, gain: float) -> None:
        end = min(total_samples, start + len(clip))
        for i in range(start, end):
            buf[i] += clip[i - start] * gain

    # --- Percusión sintetizada (bombo, caja de ruido y hi-hat) ---
    kick = generate_sweep("sine", 154.0, 40.0, 0.125, amplitude=0.95, attack=0.002, release=0.025, decay_curve=2.1)
    kick_click = generate_tone("triangle", 220.0, 0.028, amplitude=0.50, attack=0.001, release=0.01, decay_curve=2.4)
    for i in range(min(len(kick), len(kick_click))):
        kick[i] = max(-1.0, min(1.0, kick[i] + kick_click[i] * 0.45))

    snare_noise = generate_tone("noise", 0.0, 0.11, amplitude=0.82, attack=0.001, release=0.025, decay_curve=2.2, seed=211)
    snare_body = generate_sweep("triangle", 230.0, 125.0, 0.075, amplitude=0.58, attack=0.001, release=0.02, decay_curve=2.0)
    snare = [snare_noise[i] + (snare_body[i] * 0.65 if i < len(snare_body) else 0.0) for i in range(len(snare_noise))]

    hihat_closed = generate_tone("noise", 0.0, 0.032, amplitude=0.55, attack=0.001, release=0.01, decay_curve=2.8, seed=307)
    hihat_open = generate_tone("noise", 0.0, 0.078, amplitude=0.60, attack=0.001, release=0.02, decay_curve=2.0, seed=313)

    # Caché de notas melódicas y de bajo
    note_cache: dict[tuple[str, int, int], list[float]] = {}

    def _get_note(waveform: str, freq: float, dur_steps: float, decay: float = 1.45) -> list[float]:
        dur = max(0.035, step_dur * dur_steps)
        key = (waveform, int(round(freq * 10)), int(round(dur * 1000)))
        clip = note_cache.get(key)
        if clip is None:
            clip = generate_tone(
                waveform=waveform,
                freq=freq,
                duration=dur,
                amplitude=0.85,
                attack=0.003,
                release=min(0.018, dur * 0.35),
                decay_curve=decay,
            )
            note_cache[key] = clip
        return clip

    # Progresión de 8 compases en La menor: Am -> F -> C -> G -> Am -> F -> Dm -> E
    progression: list[tuple[float, tuple[float, float, float, float]]] = [
        (110.00, (440.00, 523.25, 659.25, 880.00)),   # Am (A2 + A4-C5-E5-A5)
        (87.31,  (349.23, 440.00, 523.25, 698.46)),   # F  (F2 + F4-A4-C5-F5)
        (130.81, (392.00, 523.25, 659.25, 783.99)),   # C  (C3 + G4-C5-E5-G5)
        (98.00,  (392.00, 493.88, 587.33, 783.99)),   # G  (G2 + G4-B4-D5-G5)
        (110.00, (440.00, 523.25, 659.25, 880.00)),   # Am
        (87.31,  (349.23, 440.00, 523.25, 698.46)),   # F
        (146.83, (440.00, 587.33, 698.46, 880.00)),   # Dm (D3 + A4-D5-F5-A5)
        (164.81, (392.00, 493.88, 659.25, 830.61)),   # E7 (E3 + G#5 tension)
    ]

    # Motivos melódicos arcade por compás (índice de semicorchea -> frecuencia Hz)
    lead_patterns: list[dict[int, tuple[float, float]]] = [
        {0: (659.25, 1.8), 3: (659.25, 1.2), 6: (783.99, 1.8), 8: (880.00, 2.2), 12: (783.99, 1.6), 14: (659.25, 1.6)},
        {0: (698.46, 2.0), 4: (659.25, 1.8), 8: (523.25, 2.2), 12: (587.33, 1.6), 14: (659.25, 1.6)},
        {0: (783.99, 2.0), 3: (659.25, 1.5), 6: (523.25, 1.8), 8: (659.25, 2.0), 12: (783.99, 2.8)},
        {0: (783.99, 1.8), 4: (698.46, 1.6), 8: (659.25, 1.8), 11: (587.33, 1.5), 14: (493.88, 1.8)},
        {0: (880.00, 1.8), 3: (880.00, 1.4), 6: (987.77, 1.8), 8: (1046.50, 2.4), 12: (987.77, 1.6), 14: (880.00, 1.6)},
        {0: (880.00, 1.8), 4: (783.99, 1.8), 8: (698.46, 2.0), 12: (659.25, 1.6), 14: (587.33, 1.6)},
        {0: (587.33, 1.8), 3: (698.46, 1.5), 6: (880.00, 2.0), 10: (783.99, 1.8), 12: (698.46, 2.6)},
        {0: (659.25, 2.0), 4: (830.61, 2.0), 8: (987.77, 2.2), 12: (830.61, 1.5), 14: (659.25, 1.6)},
    ]

    arp_order = (0, 1, 2, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2)

    for bar_idx in range(bars):
        bass_root, arp_notes = progression[bar_idx % len(progression)]
        lead_bar = lead_patterns[bar_idx % len(lead_patterns)]
        is_last_bar = bar_idx == bars - 1

        for s in range(steps_per_bar):
            step_idx = bar_idx * steps_per_bar + s
            pos = step_idx * step_samples

            # 1. Batería frenética (bombo en pulso + síncopa, caja en 4 y 12, hi-hat en semicorcheas)
            if s in (0, 6, 8, 10) or (is_last_bar and s == 14):
                _stamp(kick, pos, 0.56)
            if s in (4, 12) or (is_last_bar and s in (13, 15)):
                _stamp(snare, pos, 0.34 if s in (4, 12) else 0.24)
            if s % 2 == 0:
                _stamp(hihat_open if s in (2, 10) else hihat_closed, pos, 0.14 if s in (2, 10) else 0.11)
            else:
                _stamp(hihat_closed, pos, 0.065)

            # 2. Bajo pulsante en octavas (16th-note driving bass)
            bass_freq = bass_root * (2.0 if (s % 4 in (2, 3)) else 1.0)
            bass_sq = _get_note("square", bass_freq, 0.88, decay=1.7)
            bass_tri = _get_note("triangle", bass_root, 0.92, decay=1.4)
            _stamp(bass_sq, pos, 0.22)
            _stamp(bass_tri, pos, 0.24)

            # 3. Arpegio rápido estilo arcade
            arp_freq = arp_notes[arp_order[s]]
            arp_clip = _get_note("triangle", arp_freq, 0.85, decay=1.85)
            _stamp(arp_clip, pos, 0.17)

            # 4. Melodía lead brillante (square + toque triangular)
            if s in lead_bar:
                lead_freq, dur_s = lead_bar[s]
                lead_sq = _get_note("square", lead_freq, dur_s, decay=1.35)
                lead_tri = _get_note("triangle", lead_freq, dur_s, decay=1.25)
                _stamp(lead_sq, pos, 0.16)
                _stamp(lead_tri, pos, 0.14)

    # Normalización limpia a PCM 16 bits
    peak = max((abs(v) for v in buf), default=1.0)
    norm = 0.90 / peak if peak > 0.90 else 1.0
    pcm = array.array("h")
    for val in buf:
        clamped = max(-1.0, min(1.0, val * norm))
        pcm.append(int(clamped * 32767))
    return pcm


class SoundManager:
    """Administra todos los efectos procedimentales con tolerancia a fallos y anti-saturación.

    Para ajustar el volumen maestro en cualquier momento basta con llamar a
    `sound.set_master_volume(0.0 .. 1.0)` o cambiar `DEFAULT_MASTER_VOLUME`.
    """

    def __init__(
        self,
        master_volume: float = DEFAULT_MASTER_VOLUME,
        music_volume: float = MUSIC_VOLUME,
        music_dir: Path | None = None,
    ) -> None:
        self.enabled: bool = False
        self.muted: bool = False
        self.master_volume: float = max(0.0, min(1.0, master_volume))
        self.music_volume: float = max(0.0, min(1.0, music_volume))
        self.music_dir: Path = music_dir if music_dir is not None else MUSIC_DIR
        self.current_music: str | None = None
        self.music_paused: bool = False
        self.min_repeat_interval: float = MIN_REPEAT_INTERVAL
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._procedural_music: dict[str, pygame.mixer.Sound] = {}
        self._music_channel: pygame.mixer.Channel | None = None
        self._using_procedural_music: bool = False
        self._base_volumes: dict[str, float] = {}
        self._last_played: dict[str, float] = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SAMPLE_RATE, SAMPLE_BITS, AUDIO_CHANNELS, AUDIO_BUFFER)
            pygame.mixer.set_num_channels(NUM_MIXER_CHANNELS)
            pygame.mixer.set_reserved(1)
            self._music_channel = pygame.mixer.Channel(0)
            self._pregenerate_catalog()
            self._pregenerate_music()
            self.enabled = True
            self._apply_music_volume()
        except pygame.error:
            self.enabled = False
            self.sounds.clear()
            self._procedural_music.clear()
            self._music_channel = None

    def _register(self, name: str, pcm: array.array, base_volume: float) -> None:
        """Convierte el buffer PCM de 16 bits en pygame.mixer.Sound y guarda su volumen base."""
        snd = pygame.mixer.Sound(buffer=pcm)
        clamped = max(0.0, min(1.0, base_volume))
        self._base_volumes[name] = clamped
        snd.set_volume(clamped * self.master_volume)
        self.sounds[name] = snd

    def _pregenerate_catalog(self) -> None:
        """Sintetiza una sola vez todo el catálogo de efectos RGB, jefe y fin de partida."""
        # --- Disparos R, G, B (acorde de Do mayor: Do4, Mi4, Sol4) ---
        # Rojo (Do4 ~261.6 Hz): cuadrada con barrido descendente breve (empuje/fuerza)
        self._register(
            "shoot_r",
            mix_to_pcm16([
                (generate_sweep("square", 261.63, 178.0, 0.11, 0.72, attack=0.003, release=0.025, decay_curve=1.5), 0.75, 0),
                (generate_sweep("sine", 130.81, 92.0, 0.10, 0.65, attack=0.003, release=0.02, decay_curve=1.7), 0.45, 0),
            ]),
            0.24,
        )

        # Verde (Mi4 ~329.6 Hz): onda triangular suave (control)
        self._register(
            "shoot_g",
            mix_to_pcm16([
                (generate_sweep("triangle", 329.63, 308.0, 0.10, 0.85, attack=0.005, release=0.025, decay_curve=1.35), 0.85, 0),
                (generate_tone("sine", 659.25, 0.08, 0.30, attack=0.004, release=0.02, decay_curve=1.9), 0.28, 0),
            ]),
            0.25,
        )

        # Azul (Sol4 ~392.0 Hz): senoidal + cuadrada rápida y ágil (trayectoria/rebote)
        self._register(
            "shoot_b",
            mix_to_pcm16([
                (generate_sweep("sine", 392.00, 468.0, 0.08, 0.80, attack=0.002, release=0.018, decay_curve=1.4), 0.70, 0),
                (generate_sweep("square", 392.00, 452.0, 0.065, 0.45, attack=0.002, release=0.015, decay_curve=1.8), 0.38, 0),
            ]),
            0.21,
        )

        # --- Cambio de color: clic mecánico breve y sutil (0.03 s) ---
        self._register(
            "color_switch",
            mix_to_pcm16([
                (generate_sweep("triangle", 1180.0, 1620.0, 0.03, 0.75, attack=0.001, release=0.008, decay_curve=1.8), 0.75, 0),
                (generate_tone("noise", 0.0, 0.014, 0.45, attack=0.001, release=0.005, decay_curve=2.2, seed=11), 0.30, 0),
            ]),
            0.17,
        )

        # --- Rebote en pilar prismático: ping cristalino ascendente ---
        self._register(
            "pillar_bounce",
            mix_to_pcm16([
                (generate_sweep("sine", 987.77, 1480.0, 0.15, 0.80, attack=0.002, release=0.035, decay_curve=1.7), 0.78, 0),
                (generate_sweep("triangle", 1975.5, 2637.0, 0.11, 0.42, attack=0.002, release=0.025, decay_curve=2.1), 0.35, 0),
            ]),
            0.26,
        )

        # --- Reacciones secundarias (2 de 3) ---
        # Cian (congelar): timbre cristalino agudo
        self._register(
            "reaction_cyan",
            mix_to_pcm16([
                (generate_chord((1046.50, 1567.98, 2093.00), "sine", 0.25, 0.85, attack=0.003, release=0.05, decay_curve=1.8), 0.75, 0),
                (generate_sweep("triangle", 1760.0, 2349.3, 0.18, 0.45, attack=0.004, release=0.04, decay_curve=2.0), 0.35, 0),
            ]),
            0.27,
        )

        # Magenta (imán): pulso grave vibrante
        self._register(
            "reaction_magenta",
            mix_to_pcm16([
                (generate_tone("triangle", 130.81, 0.30, 0.85, attack=0.01, release=0.06, decay_curve=1.2, mod_rate=24.0, mod_depth=0.55), 0.80, 0),
                (generate_sweep("sine", 196.0, 146.83, 0.28, 0.65, attack=0.01, release=0.05, decay_curve=1.3, mod_rate=24.0, mod_depth=0.45), 0.50, 0),
            ]),
            0.30,
        )

        # Amarillo (destello): barrido ascendente luminoso
        self._register(
            "reaction_yellow",
            mix_to_pcm16([
                (generate_sweep("sine", 440.0, 1280.0, 0.26, 0.80, attack=0.006, release=0.05, decay_curve=1.25), 0.75, 0),
                (generate_sweep("triangle", 659.25, 1760.0, 0.24, 0.55, attack=0.008, release=0.045, decay_curve=1.45), 0.45, 0),
            ]),
            0.27,
        )

        # --- Explosión RGB -> Blanco (y cadena): Do5 + Mi5 + Sol5 + estallido de ruido suave ---
        self._register(
            "rgb_explosion",
            mix_to_pcm16([
                (generate_chord((523.25, 659.25, 783.99), "triangle", 0.34, 0.88, attack=0.004, release=0.07, decay_curve=1.65), 0.78, 0),
                (generate_chord((523.25, 659.25, 783.99), "sine", 0.36, 0.72, attack=0.005, release=0.08, decay_curve=1.5), 0.52, 0),
                (generate_tone("noise", 0.0, 0.16, 0.65, attack=0.002, release=0.04, decay_curve=2.4, seed=23), 0.42, 0),
            ]),
            0.34,
        )

        # --- Castigo por color repetido: tono grave y áspero (~110 Hz cuadrada) ---
        self._register(
            "repeat_punish",
            mix_to_pcm16([
                (generate_sweep("square", 110.0, 88.0, 0.19, 0.80, attack=0.003, release=0.03, decay_curve=1.3), 0.78, 0),
                (generate_tone("square", 116.54, 0.17, 0.45, attack=0.003, release=0.03, decay_curve=1.5), 0.32, 0),
            ]),
            0.28,
        )

        # --- Sobrecalentamiento del prisma: barrido descendente largo (0.35 s) ---
        self._register(
            "overheat",
            mix_to_pcm16([
                (generate_sweep("square", 430.0, 72.0, 0.35, 0.70, attack=0.006, release=0.05, decay_curve=1.25), 0.62, 0),
                (generate_sweep("triangle", 280.0, 58.0, 0.35, 0.75, attack=0.006, release=0.05, decay_curve=1.15), 0.58, 0),
                (generate_tone("noise", 0.0, 0.28, 0.42, attack=0.01, release=0.08, decay_curve=1.8, seed=31), 0.28, 0),
            ]),
            0.31,
        )

        # --- Daño al jugador: golpe seco grave + pulso corto de ruido ---
        self._register(
            "player_damage",
            mix_to_pcm16([
                (generate_sweep("sine", 148.0, 44.0, 0.17, 0.92, attack=0.002, release=0.03, decay_curve=1.6), 0.88, 0),
                (generate_tone("noise", 0.0, 0.095, 0.75, attack=0.001, release=0.025, decay_curve=2.2, seed=41), 0.52, 0),
            ]),
            0.36,
        )

        # --- Jefe Final: rugido (barrido 160 -> 55 Hz + ruido modulado) ---
        self._register(
            "boss_roar",
            mix_to_pcm16([
                (generate_sweep("square", 160.0, 55.0, 0.58, 0.75, attack=0.018, release=0.11, decay_curve=1.05, mod_rate=22.0, mod_depth=0.35), 0.65, 0),
                (generate_sweep("triangle", 156.0, 52.0, 0.60, 0.85, attack=0.015, release=0.12, decay_curve=1.0, mod_rate=16.0, mod_depth=0.28), 0.65, 0),
                (generate_tone("noise", 0.0, 0.54, 0.68, attack=0.02, release=0.14, decay_curve=1.25, mod_rate=26.0, mod_depth=0.55, seed=53), 0.48, 0),
            ]),
            0.38,
        )

        # --- Jefe Final: secuencia fallida (disonancia corta de dos notas graves) ---
        self._register(
            "boss_wrong_order",
            mix_to_pcm16([
                (generate_chord((110.0, 155.56), "square", 0.23, 0.78, attack=0.004, release=0.04, decay_curve=1.4), 0.68, 0),
                (generate_chord((116.54, 123.47), "triangle", 0.22, 0.65, attack=0.004, release=0.04, decay_curve=1.45), 0.45, 0),
            ]),
            0.31,
        )

        # --- Jefe Final: daño crítico / ilusión rota (impacto grave + acorde brillante triunfal) ---
        chord_offset = int(SAMPLE_RATE * 0.035)
        self._register(
            "boss_crit",
            mix_to_pcm16([
                (generate_sweep("sine", 140.0, 42.0, 0.22, 0.95, attack=0.002, release=0.04, decay_curve=1.6), 0.85, 0),
                (generate_tone("noise", 0.0, 0.11, 0.65, attack=0.002, release=0.03, decay_curve=2.2, seed=67), 0.35, 0),
                (generate_chord((523.25, 659.25, 783.99, 1046.50), "triangle", 0.44, 0.85, attack=0.006, release=0.09, decay_curve=1.45), 0.72, chord_offset),
                (generate_chord((523.25, 659.25, 783.99), "sine", 0.46, 0.70, attack=0.008, release=0.10, decay_curve=1.35), 0.48, chord_offset),
            ]),
            0.37,
        )

        # --- Dash prismático: barrido ascendente rápido + brisa suave de ruido ---
        self._register(
            "dash",
            mix_to_pcm16([
                (generate_sweep("triangle", 270.0, 980.0, 0.16, 0.80, attack=0.004, release=0.035, decay_curve=1.35), 0.72, 0),
                (generate_sweep("sine", 540.0, 1420.0, 0.14, 0.50, attack=0.004, release=0.03, decay_curve=1.6), 0.36, 0),
                (generate_tone("noise", 0.0, 0.13, 0.50, attack=0.005, release=0.04, decay_curve=1.9, seed=79), 0.34, 0),
            ]),
            0.28,
        )

        # --- Curación entre oleadas: campanilla ascendente suave ---
        self._register(
            "wave_heal",
            mix_to_pcm16([
                (generate_arpeggio((659.25, 783.99, 1046.50), "sine", 0.14, step_duration=0.08, amplitude=0.82, attack=0.006, release=0.04, decay_curve=1.5), 0.75, 0),
                (generate_arpeggio((659.25, 783.99, 1046.50), "triangle", 0.12, step_duration=0.08, amplitude=0.45, attack=0.006, release=0.035, decay_curve=1.7), 0.35, 0),
            ]),
            0.25,
        )

        # --- Rebote enemigo en espejo prismático: ping agudo más oscuro/violeta ---
        self._register(
            "enemy_mirror_bounce",
            mix_to_pcm16([
                (generate_sweep("triangle", 740.0, 1180.0, 0.12, 0.72, attack=0.002, release=0.025, decay_curve=1.7), 0.70, 0),
                (generate_sweep("sine", 370.0, 520.0, 0.11, 0.45, attack=0.002, release=0.02, decay_curve=1.8), 0.42, 0),
            ]),
            0.22,
        )

        # --- Recoger Orbe / Modo Arcoíris: arpegio ascendente brillante y rápido ---
        self._register(
            "rainbow_pickup",
            mix_to_pcm16([
                (
                    generate_arpeggio(
                        (523.25, 659.25, 783.99, 987.77, 1046.50, 1318.51),
                        "sine",
                        0.095,
                        step_duration=0.048,
                        amplitude=0.86,
                        attack=0.003,
                        release=0.028,
                        decay_curve=1.55,
                    ),
                    0.78,
                    0,
                ),
                (
                    generate_arpeggio(
                        (1046.50, 1318.51, 1567.98, 1975.53, 2093.00, 2637.02),
                        "triangle",
                        0.075,
                        step_duration=0.048,
                        amplitude=0.42,
                        attack=0.002,
                        release=0.022,
                        decay_curve=1.9,
                    ),
                    0.36,
                    0,
                ),
            ]),
            0.34,
        )

        # --- Saltador: despegue (barrido ascendente corto) ---
        self._register(
            "jumper_leap",
            mix_to_pcm16([
                (generate_sweep("triangle", 115.0, 390.0, 0.21, 0.85, attack=0.006, release=0.04, decay_curve=1.2), 0.78, 0),
                (generate_sweep("sine", 82.0, 220.0, 0.19, 0.65, attack=0.005, release=0.035, decay_curve=1.3), 0.52, 0),
                (generate_tone("noise", 0.0, 0.14, 0.36, attack=0.008, release=0.04, decay_curve=1.8, seed=83), 0.26, 0),
            ]),
            0.31,
        )

        # --- Saltador: aterrizaje (golpe sub-grave con ruido seco) ---
        self._register(
            "jumper_slam",
            mix_to_pcm16([
                (generate_sweep("sine", 112.0, 34.0, 0.34, 0.96, attack=0.002, release=0.06, decay_curve=1.45), 0.90, 0),
                (generate_sweep("triangle", 155.0, 46.0, 0.24, 0.72, attack=0.002, release=0.045, decay_curve=1.7), 0.55, 0),
                (generate_tone("noise", 0.0, 0.19, 0.85, attack=0.001, release=0.045, decay_curve=2.3, seed=97), 0.62, 0),
            ]),
            0.39,
        )

        # --- Saltador: 1er ciclo RGB roto (crujido luminoso de armadura) ---
        self._register(
            "armor_crack",
            mix_to_pcm16([
                (generate_chord((440.0, 554.37, 659.25), "triangle", 0.22, 0.80, attack=0.003, release=0.045, decay_curve=1.7), 0.70, 0),
                (generate_sweep("square", 290.0, 120.0, 0.16, 0.65, attack=0.002, release=0.03, decay_curve=1.8), 0.45, 0),
                (generate_tone("noise", 0.0, 0.12, 0.68, attack=0.001, release=0.03, decay_curve=2.4, seed=103), 0.45, 0),
            ]),
            0.33,
        )

        # --- Jefe: telegrafiado tenso de púas o barreras ---
        self._register(
            "boss_telegraph",
            mix_to_pcm16([
                (generate_sweep("sine", 210.0, 520.0, 0.28, 0.72, attack=0.015, release=0.05, decay_curve=0.9, mod_rate=28.0, mod_depth=0.45), 0.72, 0),
                (generate_sweep("triangle", 420.0, 780.0, 0.26, 0.48, attack=0.015, release=0.05, decay_curve=1.0), 0.42, 0),
            ]),
            0.25,
        )

        # --- Jefe: erupción de púas (estallido afilado + grave) ---
        self._register(
            "boss_spike_erupt",
            mix_to_pcm16([
                (generate_sweep("square", 980.0, 210.0, 0.18, 0.74, attack=0.002, release=0.04, decay_curve=1.75), 0.62, 0),
                (generate_sweep("sine", 132.0, 44.0, 0.24, 0.90, attack=0.002, release=0.05, decay_curve=1.5), 0.80, 0),
                (generate_tone("noise", 0.0, 0.17, 0.82, attack=0.001, release=0.04, decay_curve=2.2, seed=109), 0.58, 0),
            ]),
            0.36,
        )

        # --- Jefe: levantamiento de barrera de sombras ---
        self._register(
            "boss_wall_rise",
            mix_to_pcm16([
                (generate_sweep("triangle", 86.0, 175.0, 0.26, 0.86, attack=0.006, release=0.055, decay_curve=1.35, mod_rate=18.0, mod_depth=0.32), 0.78, 0),
                (generate_sweep("square", 340.0, 140.0, 0.20, 0.55, attack=0.003, release=0.04, decay_curve=1.7), 0.44, 0),
                (generate_tone("noise", 0.0, 0.20, 0.65, attack=0.004, release=0.05, decay_curve=1.9, seed=127), 0.48, 0),
            ]),
            0.33,
        )

        # --- Eco Viral: división en 2 Mini-Ecos (doble estallido agudo rápido) ---
        split_offset = int(SAMPLE_RATE * 0.055)
        self._register(
            "viral_split",
            mix_to_pcm16([
                (generate_sweep("square", 680.0, 1240.0, 0.075, 0.78, attack=0.002, release=0.018, decay_curve=1.8), 0.72, 0),
                (generate_tone("noise", 0.0, 0.045, 0.55, attack=0.001, release=0.012, decay_curve=2.4, seed=149), 0.35, 0),
                (generate_sweep("square", 860.0, 1580.0, 0.085, 0.82, attack=0.002, release=0.020, decay_curve=1.7), 0.78, split_offset),
                (generate_sweep("triangle", 1320.0, 1980.0, 0.08, 0.52, attack=0.002, release=0.02, decay_curve=1.9), 0.45, split_offset),
            ]),
            0.30,
        )

        # --- Modo Arcoíris: fin del escudo invulnerable de 3 s (tono breve descendente de aviso) ---
        self._register(
            "rainbow_shield_end",
            mix_to_pcm16([
                (generate_arpeggio((783.99, 587.33, 440.00), "triangle", 0.08, step_duration=0.055, amplitude=0.82, attack=0.003, release=0.022, decay_curve=1.6), 0.75, 0),
                (generate_sweep("sine", 783.99, 392.00, 0.19, 0.65, attack=0.004, release=0.04, decay_curve=1.5), 0.50, 0),
            ]),
            0.29,
        )

        # --- Fin de partida: Victoria (arpegio ascendente) y Derrota (arpegio descendente) ---
        self._register(
            "victory",
            mix_to_pcm16([
                (generate_arpeggio((523.25, 659.25, 783.99, 1046.50), "triangle", 0.16, step_duration=0.095, amplitude=0.85, attack=0.005, release=0.04, decay_curve=1.45), 0.78, 0),
                (generate_arpeggio((523.25, 659.25, 783.99, 1046.50), "sine", 0.18, step_duration=0.095, amplitude=0.65, attack=0.005, release=0.05, decay_curve=1.35), 0.45, 0),
            ]),
            0.34,
        )

        self._register(
            "defeat",
            mix_to_pcm16([
                (generate_arpeggio((392.00, 311.13, 261.63, 196.00), "triangle", 0.18, step_duration=0.115, amplitude=0.85, attack=0.006, release=0.045, decay_curve=1.35), 0.78, 0),
                (generate_arpeggio((196.00, 155.56, 130.81, 98.00), "sine", 0.20, step_duration=0.115, amplitude=0.55, attack=0.008, release=0.05, decay_curve=1.3), 0.42, 0),
            ]),
            0.33,
        )

    def _pregenerate_music(self) -> None:
        """Pregenera pistas musicales procedurales de respaldo (Ronda 1 arcade frenética)."""
        loop_pcm = generate_arcade_action_loop(bpm=152.0, bars=8)
        self._procedural_music["ronda1_action"] = pygame.mixer.Sound(buffer=loop_pcm)

    def _resolve_music_path(self, track_name: str) -> Path | None:
        """Busca `<track_name>.ogg`, `.mp3` o `.wav` en `assets/music/`."""
        try:
            if not self.music_dir.is_dir():
                return None
            for ext in MUSIC_EXTENSIONS:
                candidate = self.music_dir / f"{track_name}{ext}"
                if candidate.is_file():
                    return candidate
        except OSError:
            return None
        return None

    def _apply_music_volume(self) -> None:
        if not self.enabled:
            return
        effective = 0.0 if self.muted else max(0.0, min(1.0, self.music_volume * self.master_volume))
        try:
            pygame.mixer.music.set_volume(effective)
        except pygame.error:
            pass
        if self._music_channel is not None:
            try:
                self._music_channel.set_volume(effective)
            except pygame.error:
                pass

    def set_music_volume(self, volume: float) -> None:
        """Ajusta el volumen base de la música externa y procedural (0.0 a 1.0)."""
        self.music_volume = max(0.0, min(1.0, volume))
        self._apply_music_volume()

    def play_music(self, track_name: str, fade_ms: int = 800) -> bool:
        """Reproduce en bucle una pista externa con prioridad, o la pista procedural arcade si no existe."""
        if not self.enabled:
            return False

        try:
            ext_busy = pygame.mixer.music.get_busy()
        except pygame.error:
            ext_busy = False
        proc_busy = bool(self._music_channel is not None and self._music_channel.get_busy())

        if self.current_music == track_name and (ext_busy or proc_busy or self.music_paused):
            if self.music_paused:
                self.set_music_pause(False)
            self._apply_music_volume()
            return True

        # 1. Prioridad a archivos externos en assets/music/ (ej. ronda1_action.ogg/.mp3, jefe.wav, bosque.wav)
        path = self._resolve_music_path(track_name)
        if path is not None:
            if self._music_channel is not None:
                try:
                    self._music_channel.fadeout(min(300, max(0, int(fade_ms))))
                except pygame.error:
                    pass
            try:
                pygame.mixer.music.load(str(path))
                self._apply_music_volume()
                pygame.mixer.music.play(loops=-1, fade_ms=max(0, int(fade_ms)))
                self._apply_music_volume()
                self.current_music = track_name
                self._using_procedural_music = False
                self.music_paused = False
                return True
            except (pygame.error, OSError):
                self.current_music = None
                self._using_procedural_music = False
                self.music_paused = False
                return False

        # 2. Respaldo procedural arcade frenético (p.ej. ronda1_action)
        proc_sound = self._procedural_music.get(track_name)
        if proc_sound is not None and self._music_channel is not None:
            try:
                if ext_busy:
                    pygame.mixer.music.fadeout(min(300, max(0, int(fade_ms))))
                self._music_channel.play(proc_sound, loops=-1, fade_ms=max(0, int(fade_ms)))
                self.current_music = track_name
                self._using_procedural_music = True
                self.music_paused = False
                self._apply_music_volume()
                return True
            except pygame.error:
                self.current_music = None
                self._using_procedural_music = False
                self.music_paused = False
                return False

        return False

    def stop_music(self, fade_ms: int = 500) -> None:
        """Detiene la música de fondo (externa o procedural) con desvanecimiento suave."""
        self.current_music = None
        self._using_procedural_music = False
        self.music_paused = False
        if not self.enabled:
            return
        try:
            if fade_ms > 0 and pygame.mixer.music.get_busy():
                pygame.mixer.music.fadeout(int(fade_ms))
            else:
                pygame.mixer.music.stop()
        except pygame.error:
            pass
        if self._music_channel is not None:
            try:
                if fade_ms > 0 and self._music_channel.get_busy():
                    self._music_channel.fadeout(int(fade_ms))
                else:
                    self._music_channel.stop()
            except pygame.error:
                pass

    def set_music_pause(self, paused: bool) -> None:
        """Pausa o reanuda la música de fondo (externa o procedural) según la pausa del juego."""
        if not self.enabled:
            self.music_paused = paused
            return
        try:
            if paused:
                if not self.music_paused:
                    if pygame.mixer.music.get_busy():
                        pygame.mixer.music.pause()
                    if self._music_channel is not None and self._music_channel.get_busy():
                        self._music_channel.pause()
                self.music_paused = True
            else:
                if self.music_paused:
                    if self._using_procedural_music and self._music_channel is not None:
                        self._music_channel.unpause()
                    else:
                        pygame.mixer.music.unpause()
                self.music_paused = False
                self._apply_music_volume()
        except pygame.error:
            pass

    def set_master_volume(self, volume: float) -> None:
        """Ajusta el volumen maestro global entre 0.0 y 1.0 y lo aplica al catálogo y música."""
        self.master_volume = max(0.0, min(1.0, volume))
        if not self.enabled:
            return
        for name, snd in self.sounds.items():
            base_vol = self._base_volumes.get(name, 0.25)
            snd.set_volume(base_vol * self.master_volume)
        self._apply_music_volume()

    def toggle_mute(self) -> bool:
        """Activa o silencia tanto los efectos de sonido como la música. Devuelve muted."""
        self.muted = not self.muted
        if self.enabled:
            if self.muted:
                # Detener solo canales de efectos (1..N-1) para no destruir el loop musical en canal 0
                for ch_idx in range(1, NUM_MIXER_CHANNELS):
                    try:
                        pygame.mixer.Channel(ch_idx).stop()
                    except pygame.error:
                        pass
            self._apply_music_volume()
        return self.muted

    def play(self, name: str, volume_scale: float = 1.0) -> bool:
        """Reproduce un efecto pregenerado con control anti-saturación (0.04 s)."""
        if not self.enabled or self.muted:
            return False

        sound = self.sounds.get(name)
        if sound is None:
            return False

        now = time.perf_counter()
        last = self._last_played.get(name)
        if last is not None and (now - last) < self.min_repeat_interval:
            return False
        self._last_played[name] = now

        try:
            channel = sound.play()
            if channel is not None and volume_scale != 1.0:
                channel.set_volume(max(0.0, min(1.0, volume_scale)))
            return channel is not None
        except pygame.error:
            return False
