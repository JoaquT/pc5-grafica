"""Sintetizador procedimental y gestor de audio (SoundManager).

Todos los efectos se pregeneran en memoria al arrancar el juego usando
buffers PCM de 16 bits (mono, 44.1 kHz) y se reproducen con baja latencia.
"""

from __future__ import annotations

import array
import math
from pathlib import Path
import random
import threading
import time
import pygame

from game.settings import IS_WEB

SAMPLE_RATE = 44100
SAMPLE_BITS = -16
AUDIO_CHANNELS = 1
AUDIO_BUFFER = 2048 if IS_WEB else 1024
NUM_MIXER_CHANNELS = 24

DEFAULT_MASTER_VOLUME = 1.0
MUSIC_VOLUME = 0.25
MIN_REPEAT_INTERVAL = 0.04

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
MUSIC_EXTENSIONS = (".ogg", ".mp3", ".wav")
CUSTOM_MUSIC_TRACKS: dict[str, Path] = {}


def pre_init_audio() -> bool:
    """Configura el mixer antes de pygame.init() para minimizar latencia."""
    if not hasattr(pygame, "mixer"):
        return False
    try:
        pygame.mixer.pre_init(SAMPLE_RATE, SAMPLE_BITS, AUDIO_CHANNELS, AUDIO_BUFFER)
        return True
    except Exception:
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
    if waveform == "soft_square":
        # Cuadrada suavizada (band-limited 3 armónicos) para timbre darksynth sin estridencia
        return (
            0.74 * math.sin(phase)
            + 0.22 * math.sin(3.0 * phase)
            + 0.08 * math.sin(5.0 * phase)
        )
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
    """Genera una onda de frecuencia constante con envolvente suave (optimizado en bucle local)."""
    total = max(1, int(SAMPLE_RATE * duration))
    if total <= 1:
        return [0.0]
    atk_n = min(total // 2, int(SAMPLE_RATE * attack))
    rel_n = min(total // 2, int(SAMPLE_RATE * release))
    rng = random.Random(seed)
    sin = math.sin
    asin = math.asin
    two_over_pi = 2.0 / math.pi
    phase_step = math.tau * freq / SAMPLE_RATE
    phase = 0.0
    inv_total = 1.0 / (total - 1)
    inv_atk = (1.0 / atk_n) if atk_n > 0 else 0.0
    inv_rel = (1.0 / rel_n) if rel_n > 0 else 0.0
    rel_start = total - 1 - rel_n
    has_mod = mod_rate > 0.0 and mod_depth > 0.0
    mod_step = math.tau * mod_rate / SAMPLE_RATE
    has_decay = decay_curve > 0.0
    uniform = rng.uniform
    samples: list[float] = [0.0] * total

    for i in range(total):
        env = amplitude
        if i < atk_n:
            env *= i * inv_atk
        if has_decay:
            env *= (1.0 - i * inv_total) ** decay_curve
        if i > rel_start:
            env *= (total - 1 - i) * inv_rel
        if has_mod:
            env *= 1.0 - mod_depth * (0.5 - 0.5 * sin(mod_step * i))

        if waveform == "sine":
            s = sin(phase)
        elif waveform == "square":
            s = 1.0 if sin(phase) >= 0.0 else -1.0
        elif waveform == "soft_square":
            s = 0.74 * sin(phase) + 0.22 * sin(3.0 * phase) + 0.08 * sin(5.0 * phase)
        elif waveform == "triangle":
            s = two_over_pi * asin(sin(phase))
        elif waveform == "noise":
            s = uniform(-1.0, 1.0)
        else:
            s = sin(phase)

        samples[i] = s * env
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
    if total <= 1:
        return [0.0]
    atk_n = min(total // 2, int(SAMPLE_RATE * attack))
    rel_n = min(total // 2, int(SAMPLE_RATE * release))
    rng = random.Random(seed)
    sin = math.sin
    asin = math.asin
    two_over_pi = 2.0 / math.pi
    tau_over_sr = math.tau / SAMPLE_RATE
    phase = 0.0
    inv_total = 1.0 / (total - 1)
    inv_atk = (1.0 / atk_n) if atk_n > 0 else 0.0
    inv_rel = (1.0 / rel_n) if rel_n > 0 else 0.0
    rel_start = total - 1 - rel_n
    has_mod = mod_rate > 0.0 and mod_depth > 0.0
    mod_step = math.tau * mod_rate / SAMPLE_RATE
    has_decay = decay_curve > 0.0
    use_exp = exponential and start_freq > 0.0 and end_freq > 0.0
    freq_ratio = end_freq / max(1.0, start_freq)
    freq_diff = end_freq - start_freq
    uniform = rng.uniform
    samples: list[float] = [0.0] * total

    for i in range(total):
        progress = i * inv_total
        freq = (start_freq * (freq_ratio ** progress)) if use_exp else (start_freq + freq_diff * progress)

        env = amplitude
        if i < atk_n:
            env *= i * inv_atk
        if has_decay:
            env *= (1.0 - progress) ** decay_curve
        if i > rel_start:
            env *= (total - 1 - i) * inv_rel
        if has_mod:
            env *= 1.0 - mod_depth * (0.5 - 0.5 * sin(mod_step * i))

        if waveform == "sine":
            s = sin(phase)
        elif waveform == "square":
            s = 1.0 if sin(phase) >= 0.0 else -1.0
        elif waveform == "soft_square":
            s = 0.74 * sin(phase) + 0.22 * sin(3.0 * phase) + 0.08 * sin(5.0 * phase)
        elif waveform == "triangle":
            s = two_over_pi * asin(sin(phase))
        elif waveform == "noise":
            s = uniform(-1.0, 1.0)
        else:
            s = sin(phase)

        samples[i] = s * env
        phase += tau_over_sr * freq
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

    peak = max(max(mixed), -min(mixed), 1e-6)
    scale = (0.96 / peak if peak > 0.96 else 1.0) * 32767.0
    return array.array("h", (int(v * scale) for v in mixed))


def generate_arcade_action_loop(bpm: float = 144.0, bars: int = 16) -> array.array:
    """Genera un bucle darksynth/arcade de 16 compases en La menor (~144 BPM, Sección A + B).

    Opera en un registro una octava más grave y cálido (timbre triangular + cuadrada suavizada),
    con base rítmica marcada (bombo grave, caja filtrada, hi-hat suave) y bajo pulsante en corcheas.
    Se sintetiza internamente a 22.05 kHz y se interpola linealmente a 44.1 kHz para un sonido
    más analógico y un arranque rápido (< 0.4 s).
    """
    synth_rate = SAMPLE_RATE // 2  # 22050 Hz -> upsample 2x limpio a 44100 Hz
    steps_per_bar = 16  # Semicorcheas
    total_steps = max(16, bars * steps_per_bar)
    step_dur = 60.0 / bpm / 4.0
    step_samples = max(1, int(round(synth_rate * step_dur)))
    bar_samples = steps_per_bar * step_samples
    total_samples = total_steps * step_samples

    def _stamp(target: list[float], clip: list[float], start: int, gain: float) -> None:
        end = min(len(target), start + len(clip))
        for i in range(start, end):
            target[i] += clip[i - start] * gain

    def _tone_lr(
        waveform: str,
        freq: float,
        duration: float,
        amp: float = 0.85,
        attack: float = 0.005,
        release: float = 0.02,
        decay_curve: float = 1.6,
    ) -> list[float]:
        n = max(1, int(synth_rate * duration))
        atk_n = min(n // 2, int(synth_rate * attack))
        rel_n = min(n // 2, int(synth_rate * release))
        step_p = math.tau * freq / synth_rate
        phase = 0.0
        out = [0.0] * n
        inv_n = 1.0 / max(1, n - 1)
        for i in range(n):
            a_g = (i / atk_n) if (atk_n > 0 and i < atk_n) else 1.0
            rem = n - 1 - i
            r_g = (rem / rel_n) if (rel_n > 0 and rem < rel_n) else 1.0
            body = (1.0 - i * inv_n) ** decay_curve
            if waveform == "soft_square":
                s_val = 0.74 * math.sin(phase) + 0.22 * math.sin(3.0 * phase) + 0.08 * math.sin(5.0 * phase)
            elif waveform == "triangle":
                s_val = (2.0 / math.pi) * math.asin(math.sin(phase))
            else:
                s_val = math.sin(phase)
            out[i] = s_val * a_g * body * r_g * amp
            phase += step_p
        return out

    def _filtered_noise_lr(
        duration: float,
        alpha: float,
        amp: float,
        decay_curve: float,
        seed: int,
        highpass: bool = False,
    ) -> list[float]:
        n = max(1, int(synth_rate * duration))
        rng = random.Random(seed)
        out = [0.0] * n
        lp = 0.0
        inv_n = 1.0 / max(1, n - 1)
        rel_n = min(n // 2, int(synth_rate * 0.018))
        for i in range(n):
            raw = rng.uniform(-1.0, 1.0)
            lp += alpha * (raw - lp)
            sig = (raw - lp) if highpass else lp
            rem = n - 1 - i
            r_g = (rem / rel_n) if (rel_n > 0 and rem < rel_n) else 1.0
            env = ((1.0 - i * inv_n) ** decay_curve) * r_g
            out[i] = sig * env * amp
        return out

    # --- Percusión darksynth cálida (bombo grave, caja filtrada y hi-hat suave) ---
    kick_n = max(1, int(synth_rate * 0.155))
    kick = [0.0] * kick_n
    k_phase = 0.0
    k_ratio = 36.0 / 132.0
    for i in range(kick_n):
        prog = i / max(1, kick_n - 1)
        freq = 132.0 * (k_ratio ** prog)
        env = ((1.0 - prog) ** 1.95) * (min(1.0, i / 45.0))
        kick[i] = math.sin(k_phase) * env * 0.96
        k_phase += math.tau * freq / synth_rate

    snare_lp = _filtered_noise_lr(0.135, alpha=0.28, amp=0.92, decay_curve=2.1, seed=211, highpass=False)
    snare_body = _tone_lr("triangle", 172.0, 0.085, amp=0.62, attack=0.002, release=0.02, decay_curve=2.2)
    snare = [snare_lp[i] + (snare_body[i] * 0.65 if i < len(snare_body) else 0.0) for i in range(len(snare_lp))]

    hihat_closed = _filtered_noise_lr(0.036, alpha=0.45, amp=0.42, decay_curve=2.6, seed=307, highpass=True)
    hihat_open = _filtered_noise_lr(0.082, alpha=0.38, amp=0.46, decay_curve=1.9, seed=313, highpass=True)

    # Pre-hornear 2 patrones de batería de 1 compás (normal y cierre) para estampar rapidísimo
    drum_bar_a = [0.0] * bar_samples
    drum_bar_b = [0.0] * bar_samples
    drum_bar_fill = [0.0] * bar_samples
    for s in range(steps_per_bar):
        p = s * step_samples
        # Sección A: pulso firme 4-on-floor + síncopa
        if s in (0, 6, 8, 10):
            _stamp(drum_bar_a, kick, p, 0.66)
        if s in (4, 12):
            _stamp(drum_bar_a, snare, p, 0.42)
        if s % 2 == 0:
            _stamp(drum_bar_a, hihat_open if s in (2, 10) else hihat_closed, p, 0.16 if s in (2, 10) else 0.11)
        else:
            _stamp(drum_bar_a, hihat_closed, p, 0.055)

        # Sección B: groove más tenso y empujado
        if s in (0, 3, 8, 10, 14):
            _stamp(drum_bar_b, kick, p, 0.64 if s != 14 else 0.48)
        if s in (4, 12):
            _stamp(drum_bar_b, snare, p, 0.44)
        if s % 2 == 0:
            _stamp(drum_bar_b, hihat_open if s in (6, 14) else hihat_closed, p, 0.16 if s in (6, 14) else 0.12)
        else:
            _stamp(drum_bar_b, hihat_closed, p, 0.065)

        # Compás de transición/cierre (compases 8 y 16)
        if s in (0, 6, 8, 10, 14):
            _stamp(drum_bar_fill, kick, p, 0.64)
        if s in (4, 12, 13, 15):
            _stamp(drum_bar_fill, snare, p, 0.44 if s in (4, 12) else 0.30)
        if s % 2 == 0:
            _stamp(drum_bar_fill, hihat_closed, p, 0.12)

    # Caché de notas melódicas, arpegios y bajo (registro 1 octava más bajo y suave)
    note_cache: dict[tuple[str, int, int], list[float]] = {}

    def _get_note(waveform: str, freq: float, dur_steps: float, decay: float = 1.65) -> list[float]:
        dur = max(0.045, step_dur * dur_steps)
        key = (waveform, int(round(freq * 10)), int(round(dur * 1000)))
        clip = note_cache.get(key)
        if clip is None:
            clip = _tone_lr(
                waveform=waveform,
                freq=freq,
                duration=dur,
                amp=0.82,
                attack=0.005,
                release=min(0.022, dur * 0.32),
                decay_curve=decay,
            )
            note_cache[key] = clip
        return clip

    # 16 compases en La menor:
    # Sección A (0..7): Am -> F -> C -> G | Am -> F -> Dm -> E
    # Sección B (8..15): Am -> G -> F -> E | F -> G -> Am -> E
    # (Bajo en A1..E2 [55..110 Hz], arpegios en A3..E4 [174..392 Hz])
    progression: list[tuple[float, tuple[float, float, float, float]]] = [
        # Sección A
        (55.00, (220.00, 261.63, 329.63, 392.00)),   # 0: Am
        (87.31, (174.61, 220.00, 261.63, 329.63)),   # 1: F
        (65.41, (196.00, 261.63, 329.63, 392.00)),   # 2: C
        (98.00, (196.00, 246.94, 293.66, 392.00)),   # 3: G
        (55.00, (220.00, 261.63, 329.63, 440.00)),   # 4: Am
        (87.31, (174.61, 220.00, 261.63, 349.23)),   # 5: F
        (73.42, (220.00, 293.66, 349.23, 440.00)),   # 6: Dm
        (82.41, (196.00, 246.94, 329.63, 415.30)),   # 7: E
        # Sección B (variación armónica oscura y envolvente)
        (55.00, (220.00, 261.63, 329.63, 440.00)),   # 8: Am
        (98.00, (196.00, 246.94, 293.66, 392.00)),   # 9: G
        (87.31, (174.61, 220.00, 261.63, 349.23)),   # 10: F
        (82.41, (164.81, 246.94, 329.63, 415.30)),   # 11: E
        (87.31, (174.61, 220.00, 261.63, 349.23)),   # 12: F
        (98.00, (196.00, 246.94, 293.66, 392.00)),   # 13: G
        (55.00, (220.00, 261.63, 329.63, 440.00)),   # 14: Am
        (82.41, (196.00, 246.94, 329.63, 415.30)),   # 15: E7 turnaround
    ]

    # Motivos melódicos una octava más bajos (A3..G4, ~220..440 Hz), Sección A y Sección B
    lead_patterns: list[dict[int, tuple[float, float]]] = [
        # Sección A (bars 0..7)
        {0: (329.63, 2.2), 4: (261.63, 1.8), 8: (392.00, 2.4), 12: (329.63, 2.2)},
        {0: (349.23, 2.2), 4: (329.63, 1.8), 8: (261.63, 2.4), 12: (293.66, 1.8), 14: (329.63, 1.8)},
        {0: (392.00, 2.4), 4: (329.63, 1.8), 8: (261.63, 2.0), 12: (329.63, 2.6)},
        {0: (392.00, 2.0), 4: (349.23, 1.8), 8: (329.63, 2.0), 12: (293.66, 1.8), 14: (246.94, 1.8)},
        {0: (440.00, 2.2), 4: (392.00, 1.6), 6: (329.63, 1.8), 8: (440.00, 2.4), 12: (392.00, 2.2)},
        {0: (349.23, 2.2), 4: (329.63, 1.8), 8: (293.66, 2.0), 12: (261.63, 2.2)},
        {0: (293.66, 2.0), 4: (349.23, 1.8), 8: (440.00, 2.4), 12: (349.23, 2.2)},
        {0: (329.63, 2.4), 4: (415.30, 2.2), 8: (392.00, 1.8), 12: (329.63, 2.2)},
        # Sección B (bars 8..15 — respuesta sincopada más intensa)
        {0: (440.00, 1.8), 3: (392.00, 1.5), 6: (329.63, 1.8), 8: (261.63, 2.2), 12: (329.63, 2.0)},
        {0: (392.00, 1.8), 3: (349.23, 1.5), 6: (293.66, 1.8), 8: (246.94, 2.2), 12: (293.66, 2.0)},
        {0: (349.23, 2.0), 4: (293.66, 1.6), 6: (261.63, 1.8), 8: (220.00, 2.4), 12: (261.63, 1.8), 14: (293.66, 1.6)},
        {0: (329.63, 2.2), 4: (246.94, 1.8), 8: (329.63, 2.0), 12: (415.30, 2.4)},
        {0: (349.23, 1.8), 3: (392.00, 1.6), 6: (440.00, 2.0), 10: (349.23, 2.0), 12: (329.63, 2.0)},
        {0: (392.00, 1.8), 3: (440.00, 1.6), 6: (392.00, 1.8), 8: (349.23, 2.0), 12: (293.66, 2.0)},
        {0: (329.63, 2.2), 4: (261.63, 1.6), 6: (220.00, 1.8), 8: (329.63, 2.4), 12: (392.00, 2.0)},
        {0: (415.30, 2.0), 4: (329.63, 1.8), 8: (293.66, 1.6), 10: (246.94, 1.6), 12: (329.63, 2.4)},
    ]

    arp_order_a = (0, 2, 1, 3, 2, 1, 3, 2)  # Corcheas suaves en Sección A
    arp_order_b = (0, 1, 2, 3, 2, 3, 1, 2)  # Patrón variado en Sección B

    # Inicializar buf directamente concatenando los 16 compases de batería (velocidad C)
    buf: list[float] = []
    for bar_idx in range(bars):
        is_section_b = bar_idx >= 8
        is_fill = bar_idx in (7, bars - 1)
        buf.extend(drum_bar_fill if is_fill else (drum_bar_b if is_section_b else drum_bar_a))

    for bar_idx in range(bars):
        bar_start = bar_idx * bar_samples
        is_section_b = bar_idx >= 8

        bass_root, arp_notes = progression[bar_idx % len(progression)]
        lead_bar = lead_patterns[bar_idx % len(lead_patterns)]
        arp_order = arp_order_b if is_section_b else arp_order_a

        # 1. Bajo pulsante en corcheas (8th notes: pasos 0, 2, 4, 6, 8, 10, 12, 14)
        for eig in range(8):
            s = eig * 2
            pos = bar_start + s * step_samples
            # Alternancia de octava en contratiempos para pulso darksynth hipnótico
            b_freq = bass_root * (2.0 if (eig % 2 == 1) else 1.0)
            bass_tri = _get_note("triangle", b_freq, 1.75, decay=1.45)
            bass_sq = _get_note("soft_square", b_freq, 1.55, decay=1.85)
            _stamp(buf, bass_tri, pos, 0.34)
            _stamp(buf, bass_sq, pos, 0.22)

            # 2. Arpegio cálido en corcheas (una octava más grave que antes)
            arp_freq = arp_notes[arp_order[eig]]
            arp_tri = _get_note("triangle", arp_freq, 1.45, decay=1.95)
            _stamp(buf, arp_tri, pos, 0.16 if is_section_b else 0.13)

        # 3. Melodía principal suave (triángulo + cuadrada suavizada, envolvente corta)
        for s, (lead_freq, dur_s) in lead_bar.items():
            pos = bar_start + s * step_samples
            lead_tri = _get_note("triangle", lead_freq, dur_s, decay=1.55)
            lead_sq = _get_note("soft_square", lead_freq, dur_s * 0.9, decay=1.85)
            _stamp(buf, lead_tri, pos, 0.22)
            _stamp(buf, lead_sq, pos, 0.14)

    # Normalización + upsample lineal 2x (22.05 kHz -> 44.1 kHz) a PCM 16 bits sin llamadas redundantes
    peak = max(max(buf), -min(buf), 1e-6)
    scale = (0.88 / peak if peak > 0.88 else 1.0) * 32767.0
    half_scale = scale * 0.5
    pcm = array.array("h", [0]) * (total_samples * 2)
    buf_next = buf[1:] + [buf[0]]
    pcm[0::2] = array.array("h", (int(v * scale) for v in buf))
    pcm[1::2] = array.array("h", (int((a + b) * half_scale) for a, b in zip(buf, buf_next)))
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
        self._desired_music: str | None = None
        self.music_paused: bool = False
        self.min_repeat_interval: float = MIN_REPEAT_INTERVAL
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._procedural_music: dict[str, pygame.mixer.Sound] = {}
        self._music_gen_thread: threading.Thread | None = None
        self._music_channel: pygame.mixer.Channel | None = None
        self._using_procedural_music: bool = False
        self._base_volumes: dict[str, float] = {}
        self._last_played: dict[str, float] = {}
        self._watchdog_timer: float = 0.0
        self._reinit_cooldown: float = 0.0

        self._init_mixer()

    def _init_mixer(self) -> bool:
        """Inicializa (o recupera) el mezclador SDL2 y pregenera el catálogo de SFX."""
        try:
            if not hasattr(pygame, "mixer"):
                raise RuntimeError("pygame.mixer unavailable")
            if not pygame.mixer.get_init():
                pygame.mixer.init(SAMPLE_RATE, SAMPLE_BITS, AUDIO_CHANNELS, AUDIO_BUFFER)
            pygame.mixer.set_num_channels(NUM_MIXER_CHANNELS)
            pygame.mixer.set_reserved(1)
            self._music_channel = pygame.mixer.Channel(0)
            if not self.sounds:
                self._pregenerate_catalog()
            self._pregenerate_music()
            self.enabled = True
            self._apply_music_volume()
            return True
        except Exception:
            self.enabled = False
            self.sounds.clear()
            self._procedural_music.clear()
            self._music_channel = None
            return False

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

        # --- Estruendo: carga sónica breve (pulso grave ascendente de aviso) ---
        self._register(
            "estruendo_sonic_charge",
            mix_to_pcm16([
                (generate_sweep("sine", 78.0, 185.0, 0.24, 0.78, attack=0.02, release=0.045, decay_curve=0.75, mod_rate=22.0, mod_depth=0.35), 0.78, 0),
                (generate_sweep("triangle", 156.0, 310.0, 0.22, 0.45, attack=0.02, release=0.04, decay_curve=0.9), 0.44, 0),
            ]),
            0.24,
        )

        # --- Estruendo: lanzamiento de Onda Sónica en Arco (pulso grave resonante con barrido descendente) ---
        self._register(
            "estruendo_sonic",
            mix_to_pcm16([
                (generate_sweep("sine", 168.0, 44.0, 0.38, 0.94, attack=0.008, release=0.09, decay_curve=1.35, mod_rate=24.0, mod_depth=0.28), 0.86, 0),
                (generate_sweep("triangle", 315.0, 88.0, 0.30, 0.70, attack=0.010, release=0.075, decay_curve=1.55), 0.56, 0),
                (generate_sweep("soft_square", 118.0, 52.0, 0.24, 0.48, attack=0.006, release=0.06, decay_curve=1.65), 0.36, 0),
                (generate_tone("noise", 0.0, 0.22, 0.56, attack=0.024, release=0.07, decay_curve=1.95, mod_rate=18.0, mod_depth=0.32, seed=113), 0.38, 0),
            ]),
            0.35,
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

        # --- Power-up Sobrecarga Prismática: barrido eléctrico ascendente ---
        self._register(
            "overcharge_pickup",
            mix_to_pcm16([
                (generate_sweep("square", 330.0, 1320.0, 0.24, 0.72, attack=0.004, release=0.045, decay_curve=1.25, mod_rate=34.0, mod_depth=0.35), 0.62, 0),
                (generate_arpeggio((659.25, 987.77, 1318.51, 1975.53), "sine", 0.085, step_duration=0.045, amplitude=0.84, attack=0.002, release=0.025, decay_curve=1.5), 0.72, 0),
            ]),
            0.33,
        )

        # --- Power-up Pulso Blanco: onda expansiva prismática 360° ---
        self._register(
            "white_pulse",
            mix_to_pcm16([
                (generate_sweep("sine", 160.0, 48.0, 0.34, 0.90, attack=0.003, release=0.07, decay_curve=1.5), 0.74, 0),
                (generate_chord((523.25, 783.99, 1046.50, 1567.98), "triangle", 0.48, 0.86, attack=0.008, release=0.12, decay_curve=1.4), 0.72, int(SAMPLE_RATE * 0.02)),
                (generate_sweep("sine", 880.0, 1760.0, 0.36, 0.58, attack=0.01, release=0.08, decay_curve=1.5), 0.45, int(SAMPLE_RATE * 0.02)),
                (generate_tone("noise", 0.0, 0.22, 0.55, attack=0.003, release=0.06, decay_curve=2.1, seed=173), 0.32, 0),
            ]),
            0.37,
        )

        # --- Escalada de Combo (x2 / x3 / x4): campanilla ascendente rápida ---
        self._register(
            "combo_up",
            mix_to_pcm16([
                (generate_arpeggio((587.33, 880.00, 1174.66), "triangle", 0.075, step_duration=0.042, amplitude=0.82, attack=0.002, release=0.02, decay_curve=1.6), 0.75, 0),
                (generate_tone("sine", 1174.66, 0.14, 0.55, attack=0.003, release=0.04, decay_curve=1.7), 0.42, int(SAMPLE_RATE * 0.08)),
            ]),
            0.26,
        )

        # --- Punto de giro al 50% de Ronda 1: pulso sonoro grave y tenso ---
        self._register(
            "rumor_surge",
            mix_to_pcm16([
                (generate_sweep("sine", 92.0, 38.0, 0.78, 0.96, attack=0.018, release=0.16, decay_curve=1.15, mod_rate=10.0, mod_depth=0.22), 0.88, 0),
                (generate_sweep("triangle", 138.59, 65.41, 0.72, 0.72, attack=0.02, release=0.15, decay_curve=1.25), 0.58, 0),
                (generate_chord((110.0, 155.56, 207.65), "triangle", 0.58, 0.48, attack=0.04, release=0.16, decay_curve=1.4), 0.40, int(SAMPLE_RATE * 0.05)),
                (generate_tone("noise", 0.0, 0.48, 0.42, attack=0.03, release=0.14, decay_curve=1.6, seed=191), 0.25, 0),
            ]),
            0.40,
        )

        # --- Jefe Final: Furia Intangible (desmaterialización sombría) ---
        self._register(
            "boss_intangible",
            mix_to_pcm16([
                (generate_sweep("sine", 340.0, 96.0, 0.36, 0.84, attack=0.012, release=0.08, decay_curve=1.2, mod_rate=24.0, mod_depth=0.45), 0.75, 0),
                (generate_sweep("triangle", 620.0, 180.0, 0.32, 0.58, attack=0.01, release=0.07, decay_curve=1.35), 0.50, 0),
                (generate_tone("noise", 0.0, 0.30, 0.56, attack=0.01, release=0.08, decay_curve=1.7, mod_rate=18.0, mod_depth=0.4, seed=211), 0.42, 0),
            ]),
            0.34,
        )

        # --- Jefe Final: Embestida rápida durante Furia Intangible ---
        self._register(
            "boss_dash",
            mix_to_pcm16([
                (generate_sweep("square", 240.0, 76.0, 0.22, 0.76, attack=0.004, release=0.045, decay_curve=1.4), 0.65, 0),
                (generate_sweep("triangle", 460.0, 145.0, 0.20, 0.68, attack=0.004, release=0.04, decay_curve=1.5), 0.55, 0),
                (generate_tone("noise", 0.0, 0.19, 0.72, attack=0.003, release=0.05, decay_curve=1.8, seed=227), 0.50, 0),
            ]),
            0.34,
        )

        # --- Jefe Final: Destello RGB en la secuencia de derrota ---
        self._register(
            "boss_death_flash",
            mix_to_pcm16([
                (generate_sweep("sine", 260.0, 740.0, 0.22, 0.84, attack=0.004, release=0.045, decay_curve=1.35), 0.72, 0),
                (generate_chord((440.0, 659.25, 880.0), "triangle", 0.24, 0.76, attack=0.005, release=0.055, decay_curve=1.5), 0.62, 0),
                (generate_tone("noise", 0.0, 0.12, 0.58, attack=0.002, release=0.03, decay_curve=2.0, seed=239), 0.36, 0),
            ]),
            0.35,
        )

        # --- Jefe Final: Desintegración final en luz blanca ---
        self._register(
            "boss_disintegrate",
            mix_to_pcm16([
                (generate_sweep("sine", 140.0, 32.0, 0.72, 0.96, attack=0.004, release=0.16, decay_curve=1.25), 0.86, 0),
                (generate_tone("noise", 0.0, 0.68, 0.84, attack=0.003, release=0.18, decay_curve=1.65, mod_rate=16.0, mod_depth=0.25, seed=251), 0.58, 0),
                (generate_chord((523.25, 659.25, 783.99, 1046.50, 1567.98), "triangle", 0.85, 0.88, attack=0.015, release=0.22, decay_curve=1.35), 0.76, int(SAMPLE_RATE * 0.04)),
                (generate_sweep("sine", 523.25, 2093.0, 0.78, 0.60, attack=0.02, release=0.18, decay_curve=1.3), 0.48, int(SAMPLE_RATE * 0.06)),
            ]),
            0.42,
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
        """Pregenera la pista darksynth de respaldo en segundo plano sin bloquear el arranque."""
        if IS_WEB or self._resolve_music_path("ronda1_action") is not None:
            return

        def _worker() -> None:
            try:
                loop_pcm = generate_arcade_action_loop(bpm=144.0, bars=16)
                if pygame.mixer.get_init():
                    self._procedural_music["ronda1_action"] = pygame.mixer.Sound(buffer=loop_pcm)
            except Exception:
                pass

        self._music_gen_thread = threading.Thread(target=_worker, name="ronda1-music-synth", daemon=True)
        self._music_gen_thread.start()

    def _resolve_music_path(self, track_name: str) -> Path | None:
        """Busca primero rutas personalizadas y luego `<track_name>.ogg/.mp3/.wav` en `assets/music/`."""
        try:
            custom_path = CUSTOM_MUSIC_TRACKS.get(track_name)
            if custom_path is not None and custom_path.is_file():
                return custom_path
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
        except Exception:
            pass
        if self._music_channel is not None:
            try:
                self._music_channel.set_volume(effective)
            except Exception:
                pass

    def set_music_volume(self, volume: float) -> None:
        """Ajusta el volumen base de la música externa y procedural (0.0 a 1.0)."""
        self.music_volume = max(0.0, min(1.0, volume))
        self._apply_music_volume()

    def update(self, dt: float) -> None:
        """Vigilante ligero de salud de audio: recupera mixer o música si se cortan inesperadamente."""
        if self._reinit_cooldown > 0.0:
            self._reinit_cooldown = max(0.0, self._reinit_cooldown - dt)
        self._watchdog_timer += dt
        if self._watchdog_timer < 0.85:
            return
        self._watchdog_timer = 0.0

        if not hasattr(pygame, "mixer"):
            return

        # 1) Recuperar si el dispositivo de audio / mixer se cerró inesperadamente
        try:
            mixer_ok = pygame.mixer.get_init() is not None
        except Exception:
            mixer_ok = False

        if not mixer_ok or not self.enabled:
            if self._reinit_cooldown <= 0.0:
                self._reinit_cooldown = 2.0
                self.sounds.clear()
                if self._init_mixer() and self._desired_music and not self.music_paused:
                    self.current_music = None
                    self.play_music(self._desired_music, fade_ms=0)
            return

        # 2) Recuperar la música en bucle si se detuvo inesperadamente (p.ej. cambio de pestaña o fallo de loop)
        if self._desired_music and not self.muted and not self.music_paused:
            self.ensure_music_playing()

    def ensure_music_playing(self) -> None:
        """Reintenta arrancar o reanudar la música deseada si se detuvo o bloqueó en el navegador."""
        if not self.enabled or self.muted or self.music_paused or not self._desired_music:
            return
        try:
            ext_busy = pygame.mixer.music.get_busy()
        except Exception:
            ext_busy = False
        proc_busy = bool(self._music_channel is not None and self._music_channel.get_busy())
        if not ext_busy and not proc_busy:
            self.current_music = None
            self.play_music(self._desired_music, fade_ms=0 if IS_WEB else 250)

    def play_music(self, track_name: str, fade_ms: int = 800) -> bool:
        """Reproduce en bucle una pista externa con prioridad, o la pista procedural arcade si no existe."""
        self._desired_music = track_name
        if not self.enabled:
            if not self._init_mixer():
                return False

        # En WebAssembly/Emscripten los fade_ms de SDL_mixer pueden atascar el stream WebAudio
        eff_fade = 0 if IS_WEB else max(0, int(fade_ms))

        try:
            ext_busy = pygame.mixer.music.get_busy()
        except Exception:
            ext_busy = False
        proc_busy = bool(self._music_channel is not None and self._music_channel.get_busy())

        if self.current_music == track_name and (ext_busy or proc_busy):
            if self.music_paused:
                self.set_music_pause(False)
            self._apply_music_volume()
            return True

        # 1. Prioridad a archivos externos en assets/music/ (ronda1_action.ogg, jefe.ogg, bosque.ogg)
        path = self._resolve_music_path(track_name)
        if path is not None:
            if self._music_channel is not None:
                try:
                    self._music_channel.stop()
                except Exception:
                    pass
            try:
                # Detener explícitamente antes de load() evita el bloqueo fadeout->load en SDL2_mixer
                pygame.mixer.music.stop()
                try:
                    pygame.mixer.music.unload()
                except Exception:
                    pass
                pygame.mixer.music.load(str(path))
                self._apply_music_volume()
                if eff_fade > 0:
                    pygame.mixer.music.play(loops=-1, fade_ms=eff_fade)
                else:
                    pygame.mixer.music.play(loops=-1)
                self._apply_music_volume()
                self.current_music = track_name
                self._using_procedural_music = False
                self.music_paused = False
                return True
            except Exception:
                self.current_music = None
                self._using_procedural_music = False
                self.music_paused = False
                return False

        # 2. Respaldo procedural arcade frenético (p.ej. ronda1_action)
        if track_name == "ronda1_action" and self._music_gen_thread is not None and self._music_gen_thread.is_alive():
            self._music_gen_thread.join(timeout=3.0)
        proc_sound = self._procedural_music.get(track_name)
        if proc_sound is not None and self._music_channel is not None:
            try:
                if ext_busy:
                    pygame.mixer.music.stop()
                self._music_channel.play(proc_sound, loops=-1, fade_ms=eff_fade)
                self.current_music = track_name
                self._using_procedural_music = True
                self.music_paused = False
                self._apply_music_volume()
                return True
            except Exception:
                self.current_music = None
                self._using_procedural_music = False
                self.music_paused = False
                return False

        return False

    def stop_music(self, fade_ms: int = 500) -> None:
        """Detiene la música de fondo (externa o procedural) de forma segura."""
        self.current_music = None
        self._desired_music = None
        self._using_procedural_music = False
        self.music_paused = False
        if not self.enabled:
            return
        eff_fade = 0 if IS_WEB else max(0, int(fade_ms))
        try:
            if eff_fade > 0 and pygame.mixer.music.get_busy():
                pygame.mixer.music.fadeout(eff_fade)
            else:
                pygame.mixer.music.stop()
        except Exception:
            pass
        if self._music_channel is not None:
            try:
                if eff_fade > 0 and self._music_channel.get_busy():
                    self._music_channel.fadeout(eff_fade)
                else:
                    self._music_channel.stop()
            except Exception:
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
                self.ensure_music_playing()
        except Exception:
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
                    except Exception:
                        pass
            self._apply_music_volume()
            if not self.muted:
                self.ensure_music_playing()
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
            if channel is not None:
                channel.set_volume(max(0.0, min(1.0, volume_scale)))
            return channel is not None
        except Exception:
            return False
