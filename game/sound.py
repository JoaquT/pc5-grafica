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
        self._base_volumes: dict[str, float] = {}
        self._last_played: dict[str, float] = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SAMPLE_RATE, SAMPLE_BITS, AUDIO_CHANNELS, AUDIO_BUFFER)
            pygame.mixer.set_num_channels(NUM_MIXER_CHANNELS)
            self._pregenerate_catalog()
            self.enabled = True
            self._apply_music_volume()
        except pygame.error:
            self.enabled = False
            self.sounds.clear()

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

    def set_music_volume(self, volume: float) -> None:
        """Ajusta el volumen base de la música externa (0.0 a 1.0)."""
        self.music_volume = max(0.0, min(1.0, volume))
        self._apply_music_volume()

    def play_music(self, track_name: str, fade_ms: int = 800) -> bool:
        """Reproduce en bucle una pista externa (`bosque` o `jefe`) sin reiniciar la misma pista."""
        if not self.enabled:
            return False

        try:
            busy = pygame.mixer.music.get_busy()
        except pygame.error:
            return False

        if self.current_music == track_name and (busy or self.music_paused):
            if self.music_paused:
                self.set_music_pause(False)
            self._apply_music_volume()
            return True

        path = self._resolve_music_path(track_name)
        if path is None:
            return False

        try:
            pygame.mixer.music.load(str(path))
            self._apply_music_volume()
            pygame.mixer.music.play(loops=-1, fade_ms=max(0, int(fade_ms)))
            self._apply_music_volume()
            self.current_music = track_name
            self.music_paused = False
            return True
        except (pygame.error, OSError):
            self.current_music = None
            self.music_paused = False
            return False

    def stop_music(self, fade_ms: int = 500) -> None:
        """Detiene la música de fondo con desvanecimiento suave."""
        self.current_music = None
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

    def set_music_pause(self, paused: bool) -> None:
        """Pausa o reanuda la música de fondo según el estado de pausa del juego."""
        if not self.enabled:
            self.music_paused = paused
            return
        try:
            if paused:
                if not self.music_paused and pygame.mixer.music.get_busy():
                    pygame.mixer.music.pause()
                self.music_paused = True
            else:
                if self.music_paused:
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
                try:
                    pygame.mixer.stop()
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
