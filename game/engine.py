"""Motor principal del juego: bucle, cámara 2D, 2 Rondas, colisiones, audio y renderizado."""

from __future__ import annotations

import asyncio
import math
import random
import pygame

from game.camera import Camera
from game.effects import (
    FloatingText,
    LightFlare,
    LightingSystem,
    Particle,
    Shockwave,
    SpriteParticle,
    spawn_burst,
    spawn_dust_puff,
)
from game.entities import (
    Boss,
    Bullet,
    Enemy,
    JumperEnemy,
    Player,
    PrismPillar,
    RainbowOrb,
    RumorPuddle,
    ShadowBarrier,
    ShadowSpikeZone,
    SonicWave,
    hsv_color,
)
from game.forest import ForestEnvironment
from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    ARENA_WHITE_FLASH_DURATION,
    AUDIO_MASTER_VOLUME,
    BOSS_CRIT_HITSTOP,
    BOSS_DEATH_DURATION,
    BOSS_ILLUSION_PHASE_NAME,
    BOSS_PHASE_NAME,
    BULLET_LIGHT_RADIUS,
    CHANNEL_COLORS,
    CHANNEL_ORDER,
    COLOR_DANGER,
    COLOR_PURE_WHITE,
    COLOR_VICTORY,
    COLOR_WARNING,
    COMBO_DECAY_TIME,
    COMBO_TIER_2_KILLS,
    COMBO_TIER_3_KILLS,
    COMBO_TIER_4_KILLS,
    DAMAGE_VIGNETTE_DURATION,
    ENEMY_LIT_LIGHT_RADIUS,
    ENEMY_RADIUS,
    ENEMY_SCORES,
    ESTRUENDO_DAMAGE,
    FPS,
    FRAGMENT_BULLET_SPEED,
    FRAGMENT_LIGHT_RADIUS,
    FRAGMENT_MAX_DISTANCE,
    IS_WEB,
    JUMPER_SLAM_RADIUS,
    JUMPER_SPEED,
    MAX_ACTIVE_PUDDLES,
    MAX_CONCURRENT_ENEMIES,
    MAX_CONCURRENT_ESTRUENDOS,
    MAX_CONCURRENT_ESTRUENDOS_SURGE,
    MAX_CONCURRENT_VIRAL_ECHOES,
    MAX_CONCURRENT_VIRAL_ECHOES_SURGE,
    MAX_DT,
    MAX_GAME_TIME,
    MINI_ECHO_SPLIT_IMPULSE,
    MIRROR_COUNT,
    NIGHT_TINT_COLOR,
    OVERCHARGE_DURATION,
    PILLAR_LIGHT_RADIUS,
    PLAYER_FLASHLIGHT_HALF_ANGLE,
    PLAYER_FLASHLIGHT_LENGTH,
    PLAYER_LIGHT_RADIUS,
    POWERUP_TYPES,
    PRISM_KILL_ENERGY_REFUND,
    PRISM_PILLAR_RADIUS,
    PUDDLE_PLAYER_SLOW_FACTOR,
    RAINBOW_DURATION,
    RAINBOW_INVULN_DURATION,
    RAINBOW_SPAWN_INTERVAL_MAX,
    RAINBOW_SPAWN_INTERVAL_MIN,
    ROUND1_CARRIER_SPEED,
    ROUND1_INITIAL_SPAWN,
    ROUND1_MIDPOINT_RATIO,
    ROUND1_MIDPOINT_SPAWN_MIN,
    ROUND1_MIDPOINT_SPAWN_MULT,
    ROUND1_MIDPOINT_TINT,
    ROUND1_MINI_ECHO_SPEED,
    ROUND1_NAME,
    ROUND1_SHADOW_SPEED,
    ROUND1_SPAWN_INTERVAL_MIN,
    ROUND1_SPAWN_INTERVAL_START,
    ROUND1_TARGET_SCORE,
    ROUND1_VIRAL_SPEED,
    ROUND1_VOICE_SPEED,
    ROUND1_ZIGZAG_SPEED,
    ROUND2_NAME,
    SCORE_BONUS_CHAIN_OR_RAINBOW,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SPAWN_OFFSCREEN_MAX,
    SPAWN_OFFSCREEN_MIN,
    WHITE_EXPLOSION_LIGHT_RADIUS,
    WHITE_PULSE_RADIUS,
    WINDOW_TITLE,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    YELLOW_FLASH_DURATION,
    YELLOW_FLASH_RADIUS,
    GameState,
)
from game.sound import SoundManager, pre_init_audio
from game.sprite_loader import get_sprite_assets
from game.tutorial import TOTAL_TUTORIAL_STEPS, TutorialManager
from game.ui import MAIN_MENU_OPTIONS, PAUSE_MENU_OPTIONS, TUTORIAL_COMPLETE_OPTIONS, UIRenderer


def _bullet_hits_circle(bullet: Bullet, cx: float, cy: float, radius: float) -> bool:
    hit_dist = bullet.radius + radius
    hit_dist_sq = hit_dist * hit_dist
    dx1 = bullet.x - cx
    dy1 = bullet.y - cy
    if dx1 * dx1 + dy1 * dy1 <= hit_dist_sq:
        return True
    mid_x = (bullet.prev_x + bullet.x) * 0.5
    mid_y = (bullet.prev_y + bullet.y) * 0.5
    dx2 = mid_x - cx
    dy2 = mid_y - cy
    return dx2 * dx2 + dy2 * dy2 <= hit_dist_sq


class Game:
    def __init__(self, headless: bool = False) -> None:
        pre_init_audio()
        pygame.init()
        self.headless = headless
        self.is_fullscreen = False
        self._web_audio_unlocked = not IS_WEB
        if IS_WEB:
            # En navegador (pygbag/Emscripten) evitamos flags FULLSCREEN/SCALED conflictivos
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        elif headless:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.HIDDEN)
        else:
            # Inicializar con pygame.SCALED desde el arranque evita el error SDL2
            # "failed to create renderer" al alternar a pantalla completa en Windows.
            try:
                self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SCALED)
            except pygame.error:
                self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), 0)
        pygame.display.set_caption(WINDOW_TITLE)
        self.clock = pygame.time.Clock()
        self.ui = UIRenderer()
        self.sound = SoundManager(master_volume=AUDIO_MASTER_VOLUME)
        self.assets = get_sprite_assets()

        # Superficies del tamaño estricto del viewport para mantener 60 FPS constantes
        self.world_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.lighting = LightingSystem(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.camera = Camera()
        self.pillars: list[PrismPillar] = self._build_prism_pillars()
        self.forest = ForestEnvironment()

        self.running = True
        self.state = GameState.START
        self.instructions_return_state = GameState.START
        self.pause_return_state = GameState.PLAYING
        self.tutorial = TutorialManager()
        self.elapsed_time = 0.0
        self.sim_time = 0.0
        self.menu_index = 0
        self.pause_index = 0

        self.player = Player(WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5)
        self.camera.center_on(self.player.x, self.player.y)
        self.forest.generate(self.pillars, (self.player.x, self.player.y))
        self.bullets: list[Bullet] = []
        self.enemy_bullets: list[Bullet] = []
        self.sonic_waves: list[SonicWave] = []
        self.enemies: list[Enemy] = []
        self.puddles: list[RumorPuddle] = []
        self.rainbow_orbs: list[RainbowOrb] = []
        self.spike_zones: list[ShadowSpikeZone] = []
        self.barriers: list[ShadowBarrier] = []
        self.boss: Boss | None = None
        self.particles: list[Particle] = []
        self.shockwaves: list[Shockwave] = []
        self.floating_texts: list[FloatingText] = []
        self.light_flares: list[LightFlare] = []

        self.time_remaining = MAX_GAME_TIME
        self.round_num = 1
        self.phase_name = ROUND1_NAME
        self.score = 0
        self.combo_kills = 0
        self.combo_timer = 0.0
        self.max_combo_kills = 0
        self.max_combo_mult = 1
        self.round1_midpoint_triggered = False
        self.round1_surge_blend = 0.0
        self.spawn_timer = 0.0
        self.rainbow_carrier_timer = random.uniform(
            RAINBOW_SPAWN_INTERVAL_MIN, RAINBOW_SPAWN_INTERVAL_MAX
        )
        self.purified_count = 0
        self.defeat_reason = ""
        self.victory_reason = ""
        self.victory_delay_timer = 0.0
        self.victory_pending = False
        self.boss_death_elapsed = 0.0
        self.boss_death_stage = 0
        self._intangible_hint_cd = 0.0

        self.hitstop_timer = 0.0
        self.arena_flash_timer = 0.0
        self.damage_vignette_timer = 0.0
        self.banner_title = ""
        self.banner_subtitle = ""
        self.banner_timer = 0.0
        self.banner_duration = 2.2

        # Música ambiental del menú y bosque
        self.sound.play_music("bosque")

    def _build_prism_pillars(self) -> list[PrismPillar]:
        """Distribuye 8–10 espejos prismáticos con ángulos verticales, horizontales y diagonales."""
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        specs: list[tuple[float, float, float]] = [
            # 4 espejos diagonales rodeando el claro central
            (cx - 320.0, cy - 205.0, -math.pi / 4.0),
            (cx + 320.0, cy - 205.0, math.pi / 4.0),
            (cx - 320.0, cy + 205.0, math.pi / 4.0),
            (cx + 320.0, cy + 205.0, -math.pi / 4.0),
            # 2 espejos verticales en los flancos izquierdo y derecho
            (cx - 655.0, cy, math.pi / 2.0),
            (cx + 655.0, cy, math.pi / 2.0),
            # 4 espejos horizontales en zona norte y sur
            (cx - 365.0, cy - 410.0, 0.0),
            (cx + 365.0, cy - 410.0, 0.0),
            (cx - 365.0, cy + 410.0, 0.0),
            (cx + 365.0, cy + 410.0, 0.0),
        ]
        count = max(1, min(len(specs), MIRROR_COUNT))
        return [
            PrismPillar(x, y, radius=PRISM_PILLAR_RADIUS, rotation=rot)
            for x, y, rot in specs[:count]
        ]

    def start_new_game(self) -> None:
        self.state = GameState.PLAYING
        self.instructions_return_state = GameState.START
        self.pause_return_state = GameState.PLAYING
        self.tutorial.completed = False
        self.player = Player(WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5)
        self.camera.center_on(self.player.x, self.player.y)
        self.pillars = self._build_prism_pillars()
        self.forest.generate(self.pillars, (self.player.x, self.player.y))
        self.bullets.clear()
        self.enemy_bullets.clear()
        self.sonic_waves.clear()
        self.enemies.clear()
        self.puddles.clear()
        self.rainbow_orbs.clear()
        self.spike_zones.clear()
        self.barriers.clear()
        self.boss = None
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self.light_flares.clear()

        self.time_remaining = MAX_GAME_TIME
        self.sim_time = 0.0
        self.pause_index = 0
        self.score = 0
        self.combo_kills = 0
        self.combo_timer = 0.0
        self.max_combo_kills = 0
        self.max_combo_mult = 1
        self.round1_midpoint_triggered = False
        self.round1_surge_blend = 0.0
        self.purified_count = 0
        self.defeat_reason = ""
        self.victory_reason = ""
        self.victory_pending = False
        self.victory_delay_timer = 0.0
        self.boss_death_elapsed = 0.0
        self.boss_death_stage = 0
        self._intangible_hint_cd = 0.0
        self.hitstop_timer = 0.0
        self.arena_flash_timer = 0.0
        self.damage_vignette_timer = 0.0
        self.rainbow_carrier_timer = random.uniform(
            RAINBOW_SPAWN_INTERVAL_MIN, RAINBOW_SPAWN_INTERVAL_MAX
        )

        self.sound.set_music_pause(False)
        self.sound.play_music("ronda1_action", fade_ms=400)
        self._start_round_1()

    def start_tutorial(self) -> None:
        """Inicia el tutorial secuencial e interactivo de 8 pasos en el claro del bosque."""
        self.state = GameState.TUTORIAL
        self.instructions_return_state = GameState.START
        self.pause_return_state = GameState.TUTORIAL
        self.player = Player(WORLD_WIDTH * 0.5 - 150.0, WORLD_HEIGHT * 0.5)
        self.pillars = []
        self.forest.generate([], (WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5))
        self.time_remaining = MAX_GAME_TIME
        self.sim_time = 0.0
        self.pause_index = 0
        self.score = 0
        self.combo_kills = 0
        self.combo_timer = 0.0
        self.max_combo_kills = 0
        self.max_combo_mult = 1
        self.round1_midpoint_triggered = False
        self.round1_surge_blend = 0.0
        self.purified_count = 0
        self.defeat_reason = ""
        self.victory_reason = ""
        self.victory_pending = False
        self.victory_delay_timer = 0.0
        self.hitstop_timer = 0.0
        self.arena_flash_timer = 0.0
        self.damage_vignette_timer = 0.0
        self.banner_timer = 0.0
        self.sound.set_music_pause(False)
        self.sound.play_music("bosque", fade_ms=500)
        self.tutorial.start(self)

    def _trigger_shake(self, duration: float, intensity: float) -> None:
        self.camera.trigger_shake(duration, intensity)

    def _show_banner(self, title: str, subtitle: str, duration: float = 2.3) -> None:
        self.banner_title = title
        self.banner_subtitle = subtitle
        self.banner_duration = duration
        self.banner_timer = duration

    def _is_clear_of_obstacles(self, x: float, y: float, radius: float) -> bool:
        for pillar in self.pillars:
            if math.hypot(x - pillar.x, y - pillar.y) < pillar.radius + radius + 18.0:
                return False
        return self.forest.is_clear_of_trees(x, y, radius, extra_pad=16.0)

    def _spawn_pos_outside_camera(self, min_dist_from_player: float = 340.0) -> tuple[float, float]:
        """Elige un punto justo fuera del rectángulo visible de la cámara dentro del mapa."""
        pad = ENEMY_RADIUS + 26.0
        vis = self.camera.visible_world_rect()
        vis_padded = vis.inflate(28, 28)

        sides = ["top", "bottom", "left", "right"]
        for _ in range(36):
            side = random.choice(sides)
            margin_out = random.uniform(SPAWN_OFFSCREEN_MIN, SPAWN_OFFSCREEN_MAX)
            if side == "top":
                x = random.uniform(vis.left - 60, vis.right + 60)
                y = vis.top - margin_out
            elif side == "bottom":
                x = random.uniform(vis.left - 60, vis.right + 60)
                y = vis.bottom + margin_out
            elif side == "left":
                x = vis.left - margin_out
                y = random.uniform(vis.top - 60, vis.bottom + 60)
            else:
                x = vis.right + margin_out
                y = random.uniform(vis.top - 60, vis.bottom + 60)

            x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, x))
            y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, y))

            if vis_padded.collidepoint(int(x), int(y)):
                continue
            if math.hypot(x - self.player.x, y - self.player.y) < min_dist_from_player:
                continue
            if not self._is_clear_of_obstacles(x, y, ENEMY_RADIUS + 10.0):
                continue
            return x, y

        # Respaldo: anillo a distancia segura en el mapa
        for _ in range(24):
            ang = random.uniform(0.0, math.tau)
            dist = random.uniform(520.0, 680.0)
            x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, self.player.x + math.cos(ang) * dist))
            y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, self.player.y + math.sin(ang) * dist))
            if not vis.collidepoint(int(x), int(y)) and self._is_clear_of_obstacles(x, y, ENEMY_RADIUS + 10.0):
                return x, y

        # Respaldo final en esquina más lejana al jugador
        corners = [
            (ARENA_LEFT + 70.0, ARENA_TOP + 70.0),
            (ARENA_RIGHT - 70.0, ARENA_TOP + 70.0),
            (ARENA_LEFT + 70.0, ARENA_BOTTOM - 70.0),
            (ARENA_RIGHT - 70.0, ARENA_BOTTOM - 70.0),
        ]
        return max(corners, key=lambda pt: math.hypot(pt[0] - self.player.x, pt[1] - self.player.y))

    def _spawn_enemy(self, behavior: str) -> None:
        sx, sy = self._spawn_pos_outside_camera()
        if behavior == "jumper":
            enemy: Enemy = JumperEnemy(sx, sy, speed=JUMPER_SPEED)
            ring_col = (255, 110, 130)
        elif behavior == "carrier":
            enemy = Enemy(sx, sy, speed=ROUND1_CARRIER_SPEED, behavior="carrier")
            ring_col = (255, 218, 72)
        elif behavior == "viral":
            enemy = Enemy(sx, sy, speed=ROUND1_VIRAL_SPEED, behavior="viral")
            ring_col = (108, 250, 212)
        elif behavior == "voice":
            enemy = Enemy(sx, sy, speed=ROUND1_VOICE_SPEED, behavior="voice")
            ring_col = (200, 95, 245)
        elif behavior == "zigzag":
            enemy = Enemy(sx, sy, speed=ROUND1_ZIGZAG_SPEED, behavior="zigzag")
            ring_col = (235, 175, 105)
        else:
            enemy = Enemy(sx, sy, speed=ROUND1_SHADOW_SPEED, behavior="chase")
            ring_col = (120, 128, 165)

        self.enemies.append(enemy)
        self.shockwaves.append(Shockwave(sx, sy, 4, 38, ring_col, lifetime=0.35, width=2))

    def _spawn_viral_split(self, parent: Enemy) -> None:
        """Divide un Eco Viral en 2 Mini-Ecos veloces pre-cargados con 2 colores distintos."""
        self.sound.play("viral_split")
        # Reproducir brevemente los 4 frames de ruptura/división (Fila 2) en el punto de nacimiento
        split_frames = get_sprite_assets().get_eco_viral_split_frames(getattr(parent, "facing_right", True))
        if split_frames:
            self.particles.append(
                SpriteParticle(
                    parent.x,
                    parent.y,
                    0.0,
                    0.0,
                    frames=split_frames,
                    lifetime=0.34,
                    drag=0.0,
                )
            )
        base_ang = parent.facing_angle + math.pi * 0.5
        # Asegurar pares de colores primarios variados (Amarillo, Cian o Magenta)
        all_pairs = [("r", "g"), ("g", "b"), ("r", "b")]
        chosen_pairs = random.sample(all_pairs, 2)

        for idx, sign in enumerate((-1.0, 1.0)):
            ang = base_ang + (0.0 if sign > 0 else math.pi) + random.uniform(-0.22, 0.22)
            nx = math.cos(ang)
            ny = math.sin(ang)
            mx = max(ARENA_LEFT + 22.0, min(ARENA_RIGHT - 22.0, parent.x + nx * 16.0))
            my = max(ARENA_TOP + 22.0, min(ARENA_BOTTOM - 22.0, parent.y + ny * 16.0))
            mini = Enemy(
                mx,
                my,
                speed=ROUND1_MINI_ECHO_SPEED,
                behavior="mini_echo",
                preloaded_channels=chosen_pairs[idx],
            )
            mini.vx = nx * MINI_ECHO_SPLIT_IMPULSE
            mini.vy = ny * MINI_ECHO_SPLIT_IMPULSE
            mini.facing_angle = ang
            self.enemies.append(mini)
            self.shockwaves.append(
                Shockwave(mx, my, 4, 34, mini.rgb.get_color(), lifetime=0.28, width=2)
            )

        spawn_burst(
            self.particles,
            parent.x,
            parent.y,
            [(108, 250, 212), COLOR_PURE_WHITE, (255, 242, 52), (48, 242, 255), (252, 62, 242)],
            count=14,
            speed_range=(85.0, 230.0),
            radius_range=(2.0, 4.2),
            lifetime_range=(0.18, 0.40),
        )

    def _choose_round1_enemy_type(self) -> str:
        """Escala la composición frenética de Ronda 1 (con intensificación al cruzar el 50%)."""
        progress = min(1.0, self.score / max(1, ROUND1_TARGET_SCORE))
        active_jumpers = sum(1 for e in self.enemies if e.alive and e.behavior == "jumper")
        active_virals = sum(1 for e in self.enemies if e.alive and e.behavior == "viral")
        max_jumpers = (
            MAX_CONCURRENT_ESTRUENDOS_SURGE
            if self.round1_midpoint_triggered
            else MAX_CONCURRENT_ESTRUENDOS
        )
        max_virals = (
            MAX_CONCURRENT_VIRAL_ECHOES_SURGE
            if self.round1_midpoint_triggered
            else MAX_CONCURRENT_VIRAL_ECHOES
        )

        if not self.round1_midpoint_triggered and progress < 0.30:
            # Arranque frenético: Estruendos y Ecos Virales presentes desde el segundo 0
            weights = [
                ("chase", 0.34),
                ("zigzag", 0.18),
                ("voice", 0.20),
                ("viral", 0.16),
                ("jumper", 0.12),
            ]
        elif not self.round1_midpoint_triggered:
            weights = [
                ("chase", 0.26),
                ("zigzag", 0.17),
                ("voice", 0.23),
                ("viral", 0.19),
                ("jumper", 0.15),
            ]
        elif progress < 0.78:
            # Tras el punto de giro del 50%: mayor presión de Estruendos y Ecos Virales
            weights = [
                ("chase", 0.18),
                ("zigzag", 0.14),
                ("voice", 0.22),
                ("viral", 0.25),
                ("jumper", 0.21),
            ]
        else:
            weights = [
                ("chase", 0.14),
                ("zigzag", 0.12),
                ("voice", 0.22),
                ("viral", 0.27),
                ("jumper", 0.25),
            ]

        if active_jumpers >= max_jumpers:
            weights = [(b, w) for b, w in weights if b != "jumper"]
        if active_virals >= max_virals:
            weights = [(b, w) for b, w in weights if b != "viral"]

        total = sum(w for _, w in weights)
        pick = random.uniform(0.0, total)
        acc = 0.0
        for beh, w in weights:
            acc += w
            if pick <= acc:
                return beh
        return "chase"

    def _current_round1_spawn_interval(self) -> float:
        progress = min(1.0, self.score / max(1, ROUND1_TARGET_SCORE))
        interval = ROUND1_SPAWN_INTERVAL_START - (
            ROUND1_SPAWN_INTERVAL_START - ROUND1_SPAWN_INTERVAL_MIN
        ) * progress
        if self.round1_midpoint_triggered:
            interval = max(ROUND1_MIDPOINT_SPAWN_MIN, interval * ROUND1_MIDPOINT_SPAWN_MULT)
        return interval

    def get_combo_multiplier(self) -> int:
        if self.combo_kills >= COMBO_TIER_4_KILLS:
            return 4
        if self.combo_kills >= COMBO_TIER_3_KILLS:
            return 3
        if self.combo_kills >= COMBO_TIER_2_KILLS:
            return 2
        return 1

    def _register_combo_kill(self) -> int:
        prev_mult = self.get_combo_multiplier()
        self.combo_kills += 1
        self.combo_timer = COMBO_DECAY_TIME
        new_mult = self.get_combo_multiplier()
        if self.combo_kills > self.max_combo_kills:
            self.max_combo_kills = self.combo_kills
        if new_mult > self.max_combo_mult:
            self.max_combo_mult = new_mult
        if new_mult > prev_mult:
            self.sound.play("combo_up")
            tier_colors = {2: (90, 245, 195), 3: (255, 224, 88), 4: (255, 112, 232)}
            col = tier_colors.get(new_mult, COLOR_PURE_WHITE)
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 42,
                    f"¡COMBO x{new_mult}!",
                    col,
                    lifetime=1.1,
                )
            )
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 12, 68, col, lifetime=0.30, width=3)
            )
        return new_mult

    def _reset_combo(self, notify: bool = True) -> None:
        had_mult = self.get_combo_multiplier()
        self.combo_kills = 0
        self.combo_timer = 0.0
        if notify and had_mult > 1 and self.round_num == 1:
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 44,
                    "COMBO ROTO",
                    COLOR_WARNING,
                    lifetime=0.85,
                )
            )

    def _trigger_round1_midpoint(self) -> None:
        self.round1_midpoint_triggered = True
        self.sound.play("rumor_surge")
        self._trigger_shake(0.34, 6.2)
        self._show_banner(
            "¡EL RUMOR SE EXTIENDE!",
            "La oscuridad se intensifica · Más Estruendos y Ecos Virales",
            duration=2.6,
        )
        self.shockwaves.append(
            Shockwave(self.player.x, self.player.y, 24, 310, (175, 58, 220), lifetime=0.60, width=5, fill_alpha=55)
        )
        self.light_flares.append(
            LightFlare(self.player.x, self.player.y, 260, (180, 62, 225), 0.65, intensity=0.95)
        )

    def _heal_between_rounds(self) -> None:
        if self.player.heal(1):
            self.sound.play("wave_heal")
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 8, 66, COLOR_VICTORY, lifetime=0.42, width=3)
            )
            spawn_burst(
                self.particles,
                self.player.x,
                self.player.y,
                [COLOR_VICTORY, COLOR_PURE_WHITE],
                count=16,
                speed_range=(60.0, 185.0),
                radius_range=(2.0, 4.4),
                lifetime_range=(0.24, 0.50),
            )
            self.floating_texts.append(
                FloatingText(self.player.x, self.player.y - 32, "+1 CORAZÓN", COLOR_VICTORY, lifetime=1.15)
            )

    def _start_round_1(self) -> None:
        self.round_num = 1
        self.phase_name = ROUND1_NAME
        self._show_banner(
            "Ronda 1 — Cacería Frenética",
            f"Alcanza {ROUND1_TARGET_SCORE} pts !",
            duration=2.6,
        )
        self.spawn_timer = ROUND1_SPAWN_INTERVAL_START * 0.65
        initial_lineup = ["chase", "chase", "zigzag", "voice", "viral", "jumper", "voice"]
        for idx in range(ROUND1_INITIAL_SPAWN):
            beh = initial_lineup[idx] if idx < len(initial_lineup) else self._choose_round1_enemy_type()
            self._spawn_enemy(beh)

    def _transition_to_round_2(self) -> None:
        """Disipa todo lo de Ronda 1 en un destello blanco, cura 1 corazón y lanza al Jefe Final."""
        # Destello blanco masivo disipando sombras, orbes, charcos y proyectiles restantes
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION * 1.6)
        self.light_flares.append(
            LightFlare(
                self.player.x,
                self.player.y,
                WHITE_EXPLOSION_LIGHT_RADIUS * 1.8,
                COLOR_PURE_WHITE,
                0.75,
                intensity=1.5,
            )
        )
        self.shockwaves.append(
            Shockwave(self.player.x, self.player.y, 18, 280, COLOR_PURE_WHITE, lifetime=0.55, width=6, fill_alpha=125)
        )

        for enemy in self.enemies:
            if enemy.alive:
                self.shockwaves.append(
                    Shockwave(enemy.x, enemy.y, 6, 56, COLOR_PURE_WHITE, lifetime=0.32, width=3, fill_alpha=110)
                )
                spawn_burst(
                    self.particles,
                    enemy.x,
                    enemy.y,
                    [COLOR_PURE_WHITE, (210, 235, 255)],
                    count=12,
                    speed_range=(75.0, 210.0),
                    radius_range=(2.2, 5.0),
                    lifetime_range=(0.22, 0.48),
                )
        for orb in self.rainbow_orbs:
            spawn_burst(
                self.particles,
                orb.x,
                orb.y,
                [COLOR_PURE_WHITE, CHANNEL_COLORS["r"], CHANNEL_COLORS["g"], CHANNEL_COLORS["b"]],
                count=10,
                speed_range=(60.0, 170.0),
            )
        for pd in self.puddles:
            self.shockwaves.append(Shockwave(pd.x, pd.y, 8, pd.radius + 14, COLOR_PURE_WHITE, lifetime=0.28, width=2))

        self.enemies.clear()
        self.enemy_bullets.clear()
        self.sonic_waves.clear()
        self.bullets.clear()
        self.rainbow_orbs.clear()
        self.puddles.clear()
        self.spike_zones.clear()
        self.barriers.clear()
        self.player.rainbow_timer = 0.0
        self.player.rainbow_invuln_timer = 0.0
        self.player.overcharge_timer = 0.0
        self.player.rainbow_trail.clear()
        self.combo_timer = 0.0
        self.round1_surge_blend = 0.0

        self._heal_between_rounds()
        self._start_round_2()

    def _start_round_2(self) -> None:
        self.round_num = 2
        self.phase_name = ROUND2_NAME
        self._show_banner(
            ROUND2_NAME,
            "Duelo final: sigue la secuencia RGB y esquiva púas y barreras.",
            duration=3.0,
        )
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        to_center_ang = math.atan2(cy - self.player.y, cx - self.player.x)
        if math.hypot(cx - self.player.x, cy - self.player.y) < 90.0:
            to_center_ang = -math.pi * 0.5
        bx = max(ARENA_LEFT + 110.0, min(ARENA_RIGHT - 110.0, self.player.x + math.cos(to_center_ang) * 350.0))
        by = max(ARENA_TOP + 110.0, min(ARENA_BOTTOM - 110.0, self.player.y + math.sin(to_center_ang) * 260.0))
        if not self._is_clear_of_obstacles(bx, by, 52.0):
            bx, by = cx, cy - 110.0
        self.boss = Boss(bx, by)
        self.shockwaves.append(Shockwave(bx, by, 14, 145, (185, 65, 220), lifetime=0.55, width=5, fill_alpha=75))
        self._trigger_shake(0.34, 7.5)
        self.sound.play("boss_roar")
        self.sound.play_music("jefe", fade_ms=500)

    def _clear_boss_hazards(self) -> None:
        """Limpia púas y barreras activas del jefe con partículas de disipación."""
        for zone in self.spike_zones:
            if zone.alive:
                spawn_burst(
                    self.particles,
                    zone.x,
                    zone.y,
                    [COLOR_PURE_WHITE, (220, 120, 255)],
                    count=8,
                    speed_range=(55.0, 155.0),
                    radius_range=(2.0, 4.0),
                    lifetime_range=(0.18, 0.36),
                )
        for wall in self.barriers:
            if wall.alive:
                for u in (-wall.half_length * 0.6, 0.0, wall.half_length * 0.6):
                    wx = wall.x + wall.cos_a * u
                    wy = wall.y + wall.sin_a * u
                    spawn_burst(
                        self.particles,
                        wx,
                        wy,
                        [COLOR_PURE_WHITE, (215, 95, 245)],
                        count=6,
                        speed_range=(50.0, 150.0),
                        radius_range=(2.0, 4.0),
                        lifetime_range=(0.18, 0.36),
                    )
        self.spike_zones.clear()
        self.barriers.clear()

    def _award_enemy_score(
        self,
        enemy: Enemy,
        bonus_chain: bool = False,
        bonus_rainbow: bool = False,
    ) -> None:
        if self.round_num != 1:
            return
        mult = self._register_combo_kill()
        base = ENEMY_SCORES.get(enemy.behavior, 50)
        bonus = SCORE_BONUS_CHAIN_OR_RAINBOW if (bonus_chain or bonus_rainbow) else 0
        total = (base + bonus) * mult
        self.score += total

        mult_suffix = f" x{mult}" if mult > 1 else ""
        if bonus_rainbow:
            col = hsv_color((self.sim_time * 1.9) % 1.0, 0.9, 1.0)
            label = f"+{total}{mult_suffix} ¡ARCOÍRIS!"
        elif bonus_chain:
            col = COLOR_PURE_WHITE
            label = f"+{total}{mult_suffix} ¡CADENA!"
        elif enemy.behavior == "jumper":
            col = (255, 200, 110)
            label = f"+{total}{mult_suffix}"
        elif enemy.behavior == "viral":
            col = (112, 250, 214)
            label = f"+{total}{mult_suffix}"
        elif enemy.behavior == "mini_echo":
            col = (180, 245, 255)
            label = f"+{total}{mult_suffix}"
        elif enemy.behavior == "carrier":
            col = (255, 232, 95)
            label = f"+{total}{mult_suffix} ORBE"
        else:
            col = (195, 245, 220)
            label = f"+{total}{mult_suffix}"

        self.floating_texts.append(
            FloatingText(enemy.x, enemy.y - enemy.radius - 10, label, col, lifetime=0.95)
        )

        # Punto de giro al 50% de la meta de Ronda 1 (solo en partida normal)
        if (
            self.state == GameState.PLAYING
            and not self.round1_midpoint_triggered
            and self.score >= int(ROUND1_TARGET_SCORE * ROUND1_MIDPOINT_RATIO)
            and self.score < ROUND1_TARGET_SCORE
        ):
            self._trigger_round1_midpoint()

    def _pause_game(self) -> None:
        if self.state in (GameState.PLAYING, GameState.TUTORIAL) and not self.victory_pending:
            if self.state == GameState.TUTORIAL and self.tutorial.completed:
                return
            self.pause_return_state = self.state
            self.state = GameState.PAUSED
            self.pause_index = 0
            self.sound.set_music_pause(True)

    def _resume_game(self, from_mouse: bool = False) -> None:
        if self.state == GameState.PAUSED:
            self.state = self.pause_return_state
            self.sound.set_music_pause(False)

    def _return_to_main_menu(self) -> None:
        self.state = GameState.START
        self.instructions_return_state = GameState.START
        self.pause_return_state = GameState.PLAYING
        self.tutorial.completed = False
        self.menu_index = 0
        self.sound.set_music_pause(False)
        self.sound.play_music("bosque", fade_ms=600)

    def _activate_main_menu_option(self, index: int, from_mouse: bool = False) -> None:
        if index == 0:
            self.start_new_game()
        elif index == 1:
            self.start_tutorial()
        elif index == 2:
            self.instructions_return_state = GameState.START
            self.state = GameState.INSTRUCTIONS
        elif index == 3:
            self.state = GameState.CONTROLS

    def _activate_pause_menu_option(self, index: int, from_mouse: bool = False) -> None:
        if index == 0:
            self._resume_game(from_mouse=from_mouse)
        elif index == 1:
            self.instructions_return_state = GameState.PAUSED
            self.state = GameState.INSTRUCTIONS
        elif index == 2:
            if self.pause_return_state == GameState.TUTORIAL:
                self.start_tutorial()
            else:
                self.start_new_game()
        elif index == 3:
            self._return_to_main_menu()

    def _spawn_puddle(self, x: float, y: float) -> None:
        self.puddles.append(RumorPuddle(x, y))
        if len(self.puddles) > MAX_ACTIVE_PUDDLES:
            self.puddles.pop(0)

    def toggle_fullscreen(self) -> None:
        """Alterna entre modo ventana y pantalla completa escalada conservando resolución lógica y puntería."""
        if self.headless or IS_WEB:
            return
        was_fullscreen = pygame.display.is_fullscreen()
        target_fullscreen = not was_fullscreen
        try:
            pygame.display.toggle_fullscreen()
            now_fullscreen = pygame.display.is_fullscreen()
            if now_fullscreen == target_fullscreen:
                surf = pygame.display.get_surface()
                if surf is not None:
                    self.screen = surf
                self.is_fullscreen = now_fullscreen
                return
        except pygame.error:
            pass

        # Respaldo si el backend no cambió con toggle_fullscreen()
        flags = (pygame.FULLSCREEN | pygame.SCALED) if target_fullscreen else pygame.SCALED
        try:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
            self.is_fullscreen = pygame.display.is_fullscreen()
        except pygame.error:
            try:
                fb_flags = pygame.FULLSCREEN if target_fullscreen else 0
                self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), fb_flags)
                self.is_fullscreen = pygame.display.is_fullscreen()
            except pygame.error:
                pass

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.MOUSEMOTION:
                if self.state == GameState.START:
                    for idx, rect in enumerate(self.ui.get_main_menu_rects()):
                        if rect.collidepoint(event.pos):
                            self.menu_index = idx
                            break
                elif self.state == GameState.PAUSED:
                    for idx, rect in enumerate(self.ui.get_pause_menu_rects()):
                        if rect.collidepoint(event.pos):
                            self.pause_index = idx
                            break
                elif self.state == GameState.TUTORIAL and self.tutorial.completed:
                    for idx, rect in enumerate(self.ui.get_tutorial_complete_rects()):
                        if rect.collidepoint(event.pos):
                            self.tutorial.completion_menu_index = idx
                            break

            elif event.type == pygame.KEYDOWN:
                if IS_WEB:
                    self._web_audio_unlocked = True
                    self.sound.ensure_music_playing()
                if event.key == pygame.K_F11 or (
                    event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT)
                ):
                    if not IS_WEB:
                        self.toggle_fullscreen()
                    continue
                if event.key == pygame.K_m:
                    muted = self.sound.toggle_mute()
                    if self.state in (GameState.PLAYING, GameState.TUTORIAL):
                        self.floating_texts.append(
                            FloatingText(
                                self.player.x,
                                self.player.y - 42,
                                "AUDIO SILENCIADO [M]" if muted else "AUDIO ACTIVADO [M]",
                                COLOR_WARNING if muted else COLOR_VICTORY,
                                lifetime=1.0,
                            )
                        )
                    continue

                if self.state == GameState.START:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.menu_index = (self.menu_index - 1) % len(MAIN_MENU_OPTIONS)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.menu_index = (self.menu_index + 1) % len(MAIN_MENU_OPTIONS)
                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self._activate_main_menu_option(self.menu_index)
                    elif event.key == pygame.K_ESCAPE:
                        if not IS_WEB:
                            self.running = False

                elif self.state == GameState.INSTRUCTIONS:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_SPACE):
                        self.state = self.instructions_return_state

                elif self.state == GameState.CONTROLS:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_SPACE):
                        self.state = GameState.START

                elif self.state == GameState.TUTORIAL and self.tutorial.completed:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.tutorial.completion_menu_index = (self.tutorial.completion_menu_index - 1) % len(
                            TUTORIAL_COMPLETE_OPTIONS
                        )
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.tutorial.completion_menu_index = (self.tutorial.completion_menu_index + 1) % len(
                            TUTORIAL_COMPLETE_OPTIONS
                        )
                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        if self.tutorial.completion_menu_index == 0:
                            self.start_new_game()
                        else:
                            self._return_to_main_menu()
                    elif event.key == pygame.K_ESCAPE:
                        self._return_to_main_menu()

                elif self.state in (GameState.PLAYING, GameState.TUTORIAL):
                    if self.state == GameState.TUTORIAL and event.key == pygame.K_TAB:
                        self.tutorial.skip_step(self)
                    elif self.state == GameState.TUTORIAL and event.key == pygame.K_BACKSPACE:
                        self.tutorial.prev_step(self)
                    elif self.state == GameState.TUTORIAL and event.key == pygame.K_r:
                        self.tutorial.retry_step(self)
                    elif event.key in (pygame.K_1, pygame.K_KP1):
                        if self.player.select_channel("r"):
                            self.sound.play("color_switch")
                    elif event.key in (pygame.K_2, pygame.K_KP2):
                        if self.player.select_channel("g"):
                            self.sound.play("color_switch")
                    elif event.key in (pygame.K_3, pygame.K_KP3):
                        if self.player.select_channel("b"):
                            self.sound.play("color_switch")
                    elif event.key in (pygame.K_SPACE, pygame.K_LSHIFT, pygame.K_RSHIFT) and not self.victory_pending:
                        if self.player.try_dash(pygame.key.get_pressed()):
                            self.sound.play("dash")
                            if self.state == GameState.TUTORIAL:
                                self.tutorial.on_player_dash(self)
                            self.shockwaves.append(
                                Shockwave(self.player.x, self.player.y, 6, 38, self.player.selected_color, lifetime=0.22, width=2)
                            )
                            spawn_burst(
                                self.particles,
                                self.player.x,
                                self.player.y,
                                [CHANNEL_COLORS["r"], CHANNEL_COLORS["g"], CHANNEL_COLORS["b"], COLOR_PURE_WHITE],
                                count=10,
                                speed_range=(60.0, 175.0),
                                radius_range=(2.0, 3.8),
                                lifetime_range=(0.16, 0.34),
                            )
                            if self.assets.has_dust:
                                spawn_dust_puff(
                                    self.particles,
                                    self.player.x,
                                    self.player.y + 8.0,
                                    self.assets.dust_frames_dash,
                                    count=4,
                                    speed_range=(35.0, 95.0),
                                    lifetime_range=(0.24, 0.40),
                                    spread_radius=8.0,
                                )
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self._pause_game()

                elif self.state == GameState.PAUSED:
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self._resume_game()
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        self.pause_index = (self.pause_index - 1) % len(PAUSE_MENU_OPTIONS)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.pause_index = (self.pause_index + 1) % len(PAUSE_MENU_OPTIONS)
                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self._activate_pause_menu_option(self.pause_index)
                    elif event.key == pygame.K_r:
                        if self.pause_return_state == GameState.TUTORIAL:
                            self.start_tutorial()
                        else:
                            self.start_new_game()

                elif self.state in (GameState.VICTORY, GameState.DEFEAT):
                    if event.key == pygame.K_r:
                        self.start_new_game()
                    elif event.key == pygame.K_ESCAPE:
                        self._return_to_main_menu()

            elif event.type == pygame.MOUSEWHEEL and (
                self.state == GameState.PLAYING
                or (self.state == GameState.TUTORIAL and not self.tutorial.completed)
            ):
                if event.y > 0:
                    if self.player.cycle_channel(-1):
                        self.sound.play("color_switch")
                elif event.y < 0:
                    if self.player.cycle_channel(1):
                        self.sound.play("color_switch")

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if IS_WEB:
                    self._web_audio_unlocked = True
                    self.sound.ensure_music_playing()
                in_active_combat = (
                    self.state == GameState.PLAYING
                    or (self.state == GameState.TUTORIAL and not self.tutorial.completed)
                )
                if in_active_combat and not self.victory_pending:
                    if self.player.cycle_channel(1):
                        self.sound.play("color_switch")

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if IS_WEB:
                    self._web_audio_unlocked = True
                    self.sound.ensure_music_playing()
                in_active_combat = (
                    self.state == GameState.PLAYING
                    or (self.state == GameState.TUTORIAL and not self.tutorial.completed)
                )
                # Evitar silenciar todo el juego por error al disparar hacia la esquina inferior derecha
                if (not in_active_combat) and self.ui.get_sfx_badge_rect().collidepoint(event.pos):
                    self.sound.toggle_mute()
                    continue

                if self.state == GameState.START:
                    for idx, rect in enumerate(self.ui.get_main_menu_rects()):
                        if rect.collidepoint(event.pos):
                            self.menu_index = idx
                            self._activate_main_menu_option(idx, from_mouse=True)
                            break

                elif self.state == GameState.INSTRUCTIONS:
                    if self.ui.get_back_button_rect().collidepoint(event.pos):
                        self.state = self.instructions_return_state

                elif self.state == GameState.CONTROLS:
                    if self.ui.get_back_button_rect().collidepoint(event.pos):
                        self.state = GameState.START

                elif self.state == GameState.TUTORIAL and self.tutorial.completed:
                    for idx, rect in enumerate(self.ui.get_tutorial_complete_rects()):
                        if rect.collidepoint(event.pos):
                            if idx == 0:
                                self.start_new_game()
                            else:
                                self._return_to_main_menu()
                            break

                elif self.state in (GameState.PLAYING, GameState.TUTORIAL) and not self.victory_pending:
                    if self.state == GameState.TUTORIAL:
                        nav = self.ui.get_tutorial_nav_rects()
                        if nav["skip"].collidepoint(event.pos):
                            self.tutorial.skip_step(self)
                            continue
                        if nav["prev"].collidepoint(event.pos):
                            self.tutorial.prev_step(self)
                            continue
                        if nav["retry"].collidepoint(event.pos):
                            self.tutorial.retry_step(self)
                            continue
                        if nav["pause"].collidepoint(event.pos):
                            self._pause_game()
                            continue
                    if self.state == GameState.PLAYING and self.ui.get_hud_pause_button_rect().collidepoint(event.pos):
                        self._pause_game()
                    else:
                        wx, wy = self.camera.screen_to_world(*event.pos)
                        dx = wx - self.player.x
                        dy = wy - self.player.y
                        if dx != 0.0 or dy != 0.0:
                            self.player.aim_angle = math.atan2(dy, dx)

                        bullet, just_overheated = self.player.try_shoot()
                        if bullet is not None:
                            self.bullets.append(bullet)
                            self.sound.play(f"shoot_{bullet.channel}")
                        if just_overheated:
                            self.sound.play("overheat")
                            self.floating_texts.append(
                                FloatingText(
                                    self.player.x,
                                    self.player.y - 28,
                                    "¡SOBRECALENTADO!",
                                    COLOR_WARNING,
                                    lifetime=0.95,
                                )
                            )
                            spawn_burst(
                                self.particles,
                                self.player.x,
                                self.player.y,
                                [COLOR_DANGER, COLOR_WARNING, (255, 160, 80)],
                                count=12,
                                speed_range=(55.0, 150.0),
                                radius_range=(2.0, 4.0),
                                lifetime_range=(0.20, 0.42),
                            )

                elif self.state == GameState.PAUSED:
                    for idx, rect in enumerate(self.ui.get_pause_menu_rects()):
                        if rect.collidepoint(event.pos):
                            self.pause_index = idx
                            self._activate_pause_menu_option(idx, from_mouse=True)
                            break

    def update(self, dt: float) -> None:
        self.elapsed_time += dt
        self.sound.update(dt)

        if self.state not in (GameState.PLAYING, GameState.TUTORIAL):
            return

        is_tutorial = self.state == GameState.TUTORIAL
        if is_tutorial and self.tutorial.completed:
            self.sim_time += dt
            self._update_effects(dt)
            self.forest.update(dt, self.sim_time, self.player.x, self.player.y, self.player.radius)
            return

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            return

        self.sim_time += dt
        self._update_effects(dt)

        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.arena_flash_timer > 0.0:
            self.arena_flash_timer = max(0.0, self.arena_flash_timer - dt)
        if self.damage_vignette_timer > 0.0:
            self.damage_vignette_timer = max(0.0, self.damage_vignette_timer - dt)

        for pillar in self.pillars:
            pillar.update(dt)
        self.forest.update(dt, self.sim_time, self.player.x, self.player.y, self.player.radius)

        if self._intangible_hint_cd > 0.0:
            self._intangible_hint_cd = max(0.0, self._intangible_hint_cd - dt)

        if self.victory_pending and not is_tutorial:
            self._update_boss_death_sequence(dt)
            return

        if not is_tutorial:
            self.time_remaining = max(0.0, self.time_remaining - dt)
            if self.time_remaining <= 0.0:
                self.defeat_reason = "Se acabó el tiempo. Las sombras dominaron el bosque."
                self.state = GameState.DEFEAT
                self.sound.stop_music(fade_ms=400)
                self.sound.play("defeat")
                return

        # Decaimiento del Combo y transición atmosférica tras el punto de giro en Ronda 1
        if self.round_num == 1:
            if self.combo_timer > 0.0:
                self.combo_timer = max(0.0, self.combo_timer - dt)
                if self.combo_timer <= 0.0:
                    self.combo_kills = 0
            if self.round1_midpoint_triggered and self.round1_surge_blend < 1.0:
                self.round1_surge_blend = min(1.0, self.round1_surge_blend + dt * 0.55)

        for puddle in self.puddles:
            puddle.update(dt)
        self.puddles = [pd for pd in self.puddles if pd.alive]

        for orb in self.rainbow_orbs:
            orb.update(dt)
        self.rainbow_orbs = [orb for orb in self.rainbow_orbs if orb.alive]

        # Actualizar ataques tácticos del jefe (Púas y Barreras)
        for zone in self.spike_zones:
            zone.update(dt)
            if zone.just_erupted:
                self.sound.play("boss_spike_erupt")
                self._trigger_shake(0.14, 4.2)
                self.shockwaves.append(
                    Shockwave(zone.x, zone.y, 8, zone.radius + 10, (255, 72, 148), lifetime=0.26, width=3)
                )
                spawn_burst(
                    self.particles,
                    zone.x,
                    zone.y,
                    [(255, 72, 148), (165, 42, 225), COLOR_PURE_WHITE],
                    count=10,
                    speed_range=(65.0, 175.0),
                    radius_range=(2.0, 4.2),
                    lifetime_range=(0.18, 0.36),
                )
        self.spike_zones = [z for z in self.spike_zones if z.alive]

        for barrier in self.barriers:
            barrier.update(dt)
            if barrier.just_solidified:
                self.sound.play("boss_wall_rise")
                self._trigger_shake(0.12, 3.6)
                for u in (-barrier.half_length * 0.65, 0.0, barrier.half_length * 0.65):
                    wx = barrier.x + barrier.cos_a * u
                    wy = barrier.y + barrier.sin_a * u
                    spawn_burst(
                        self.particles,
                        wx,
                        wy,
                        [(215, 72, 238), (95, 25, 130), COLOR_PURE_WHITE],
                        count=6,
                        speed_range=(45.0, 140.0),
                        radius_range=(2.0, 4.0),
                        lifetime_range=(0.18, 0.34),
                    )
            elif barrier.just_expired:
                for u in (-barrier.half_length * 0.6, 0.0, barrier.half_length * 0.6):
                    wx = barrier.x + barrier.cos_a * u
                    wy = barrier.y + barrier.sin_a * u
                    spawn_burst(
                        self.particles,
                        wx,
                        wy,
                        [(185, 65, 215), (70, 20, 95)],
                        count=5,
                        speed_range=(40.0, 120.0),
                        radius_range=(1.8, 3.6),
                        lifetime_range=(0.16, 0.32),
                    )
        self.barriers = [b for b in self.barriers if b.alive]

        on_puddle = (
            not self.player.is_dashing
            and not self.player.is_rainbow_invulnerable
            and any(pd.contains(self.player.x, self.player.y, self.player.radius) for pd in self.puddles)
        )
        player_speed_mult = PUDDLE_PLAYER_SLOW_FACTOR if on_puddle else 1.0

        keys = pygame.key.get_pressed()
        mouse_world = self.camera.screen_to_world(*pygame.mouse.get_pos())
        self.player.update(
            dt,
            keys,
            mouse_world,
            self.pillars,
            speed_mult=player_speed_mult,
            trees=self.forest.interior_trees,
            barriers=self.barriers,
        )

        # Aviso audiovisual al terminar los 3 s de escudo invulnerable del Modo Arcoíris
        if self.player.rainbow_invuln_just_ended:
            self.sound.play("rainbow_shield_end")
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 16, 62, (255, 224, 118), lifetime=0.30, width=3)
            )
            if self.player.is_rainbow:
                self.floating_texts.append(
                    FloatingText(self.player.x, self.player.y - 34, "ESCUDO FIN", (255, 228, 130), lifetime=0.85)
                )

        # Seguimiento suave de cámara con lerp y screen shake
        self.camera.update(dt, self.player.x, self.player.y)

        # Ronda 1: spawn infinito hasta alcanzar ROUND1_TARGET_SCORE (desactivado en tutorial)
        if not is_tutorial and self.round_num == 1:
            active_regular = sum(
                1 for e in self.enemies if e.alive and not e.purifying and e.behavior != "carrier"
            )
            if active_regular < MAX_CONCURRENT_ENEMIES:
                self.spawn_timer -= dt
                if self.spawn_timer <= 0.0:
                    beh = self._choose_round1_enemy_type()
                    self._spawn_enemy(beh)
                    self.spawn_timer = self._current_round1_spawn_interval()

            # Temporizador del Enemigo Portador de Orbe (máx. 1 activo a la vez)
            has_carrier = any(e.alive and e.behavior == "carrier" for e in self.enemies)
            if not has_carrier:
                self.rainbow_carrier_timer -= dt
                if self.rainbow_carrier_timer <= 0.0:
                    self._spawn_enemy("carrier")
                    self.rainbow_carrier_timer = random.uniform(
                        RAINBOW_SPAWN_INTERVAL_MIN, RAINBOW_SPAWN_INTERVAL_MAX
                    )
                    self.floating_texts.append(
                        FloatingText(
                            self.player.x,
                            self.player.y - 44,
                            "¡PORTADOR DORADO!",
                            (255, 226, 86),
                            lifetime=1.25,
                        )
                    )

        for bullet in self.bullets:
            bounce_pos = bullet.update(dt)
            if bounce_pos is not None:
                bx, by = bounce_pos
                self.sound.play("pillar_bounce", volume_scale=0.55)
                self.shockwaves.append(Shockwave(bx, by, 4, 24, CHANNEL_COLORS["b"], lifetime=0.18, width=2))
                spawn_burst(
                    self.particles,
                    bx,
                    by,
                    [CHANNEL_COLORS["b"], COLOR_PURE_WHITE],
                    count=7,
                    speed_range=(60.0, 160.0),
                    radius_range=(2.0, 3.8),
                    lifetime_range=(0.14, 0.28),
                )
        for ebullet in self.enemy_bullets:
            was_alive = ebullet.alive
            ebullet.update(dt)
            if was_alive and not ebullet.alive and ebullet.leaves_puddle:
                self._spawn_puddle(ebullet.x, ebullet.y)

        for wave in self.sonic_waves:
            wave.update(dt)

        for enemy in self.enemies:
            just_exploded, voice_bullet = enemy.update(
                dt,
                self.player,
                self.enemies,
                self.pillars,
                trees=self.forest.interior_trees,
            )
            if voice_bullet is not None:
                self.enemy_bullets.append(voice_bullet)

            if isinstance(enemy, JumperEnemy):
                if enemy.just_started_prep:
                    self.sound.play("boss_telegraph", volume_scale=0.68)
                    self.shockwaves.append(
                        Shockwave(enemy.x, enemy.y, 10, 48, COLOR_WARNING, lifetime=0.28, width=2)
                    )
                if enemy.just_leaped:
                    self.sound.play("jumper_leap")
                    spawn_burst(
                        self.particles,
                        enemy.x,
                        enemy.y,
                        [(255, 130, 95), (140, 85, 110), COLOR_PURE_WHITE],
                        count=10,
                        speed_range=(60.0, 165.0),
                        radius_range=(2.2, 4.4),
                        lifetime_range=(0.18, 0.36),
                    )
                if enemy.just_started_sonic_prep:
                    self.sound.play("estruendo_sonic_charge")
                    self.shockwaves.append(
                        Shockwave(enemy.x, enemy.y, 12, 56, (162, 118, 255), lifetime=0.30, width=2)
                    )
                if enemy.just_fired_sonic and enemy.pending_sonic_wave is not None:
                    wave = enemy.pending_sonic_wave
                    self.sonic_waves.append(wave)
                    self.sound.play("estruendo_sonic")
                    self._trigger_shake(0.11, 3.0)
                    self.shockwaves.append(
                        Shockwave(wave.x, wave.y, 8, 46, (112, 242, 255), lifetime=0.22, width=3)
                    )
                    self.light_flares.append(
                        LightFlare(wave.x, wave.y, 120, (142, 196, 255), 0.24, intensity=0.95)
                    )
                    spawn_burst(
                        self.particles,
                        wave.x,
                        wave.y,
                        [(110, 244, 255), (195, 78, 252), COLOR_PURE_WHITE],
                        count=10,
                        speed_range=(65.0, 175.0),
                        radius_range=(2.0, 4.2),
                        lifetime_range=(0.16, 0.34),
                    )
                if enemy.just_landed:
                    self._on_jumper_slam(enemy)

            if just_exploded:
                self._on_enemy_explosion(enemy)

        if self.boss is not None and self.boss.alive:
            (
                new_projectiles,
                new_spikes,
                new_barriers,
                illusion_broken,
                illusion_swapped,
            ) = self.boss.update(
                dt,
                self.player,
                self.pillars,
                trees=self.forest.interior_trees,
            )
            if new_projectiles:
                self.enemy_bullets.extend(new_projectiles)
            if new_spikes:
                self.spike_zones.extend(new_spikes)
                self.sound.play("boss_telegraph")
            if new_barriers:
                self.barriers.extend(new_barriers)
                self.sound.play("boss_telegraph", volume_scale=0.88)
            if self.boss.just_entered_intangible:
                self.sound.play("boss_intangible")
                self._trigger_shake(0.18, 4.8)
                self.shockwaves.append(
                    Shockwave(self.boss.x, self.boss.y, 14, 118, (185, 62, 245), lifetime=0.38, width=4, fill_alpha=75)
                )
                self.floating_texts.append(
                    FloatingText(self.boss.x, self.boss.y - self.boss.radius - 16, "¡FURIA INTANGIBLE!", (230, 140, 255), lifetime=1.1)
                )
            if self.boss.just_started_dash_telegraph:
                self.sound.play("boss_telegraph", volume_scale=0.92)
                self.shockwaves.append(
                    Shockwave(self.boss.x, self.boss.y, 10, 72, (255, 82, 190), lifetime=0.26, width=3)
                )
            if self.boss.just_launched_dash:
                self.sound.play("boss_dash")
                self._trigger_shake(0.14, 4.5)
                spawn_burst(
                    self.particles,
                    self.boss.x,
                    self.boss.y,
                    [(180, 52, 240), (255, 92, 200), (42, 16, 62)],
                    count=14,
                    speed_range=(70.0, 220.0),
                    radius_range=(2.2, 4.8),
                    lifetime_range=(0.18, 0.38),
                )
            if self.boss.just_materialized:
                self.sound.play("boss_roar", volume_scale=0.62)
                self.shockwaves.append(
                    Shockwave(self.boss.x, self.boss.y, 16, 110, COLOR_PURE_WHITE, lifetime=0.34, width=4, fill_alpha=85)
                )
                spawn_burst(
                    self.particles,
                    self.boss.x,
                    self.boss.y,
                    [COLOR_PURE_WHITE, (215, 110, 255)],
                    count=18,
                    speed_range=(80.0, 230.0),
                    radius_range=(2.2, 4.8),
                    lifetime_range=(0.20, 0.44),
                )
                self.floating_texts.append(
                    FloatingText(self.boss.x, self.boss.y - self.boss.radius - 16, "¡MATERIALIZADO!", COLOR_PURE_WHITE, lifetime=0.95)
                )
            if illusion_swapped:
                self.floating_texts.append(
                    FloatingText(self.boss.orbit_cx, self.boss.orbit_cy - 36, "¡CAMBIO!", (220, 140, 255), lifetime=0.85)
                )
                for tiger in self.boss.illusion_tigers:
                    self.shockwaves.append(
                        Shockwave(tiger.x, tiger.y, 8, 56, (195, 95, 255), lifetime=0.30, width=3)
                    )
            if illusion_broken:
                self._on_boss_illusion_broken(self.boss)

        self._handle_collisions()

        self.bullets = [b for b in self.bullets if b.alive]
        self.enemy_bullets = [b for b in self.enemy_bullets if b.alive]
        self.sonic_waves = [w for w in self.sonic_waves if w.alive]
        self.enemies = [e for e in self.enemies if e.alive]
        self.rainbow_orbs = [o for o in self.rainbow_orbs if o.alive]

        if is_tutorial:
            self.tutorial.update(self, dt)
            if self.player.hp < 1:
                self.player.hp = 1
            return

        if self.player.hp <= 0:
            self.defeat_reason = "Te quedaste sin vidas."
            self.state = GameState.DEFEAT
            self.sound.stop_music(fade_ms=400)
            self.sound.play("defeat")
            return

        # Transición de Ronda 1 -> Ronda 2 al alcanzar la meta de puntaje
        if self.round_num == 1 and self.score >= ROUND1_TARGET_SCORE:
            self._transition_to_round_2()

    def _on_jumper_slam(self, jumper: JumperEnemy) -> None:
        self.sound.play("jumper_slam")
        self._trigger_shake(0.28, 7.8)
        self.shockwaves.append(
            Shockwave(
                jumper.x,
                jumper.y,
                16,
                JUMPER_SLAM_RADIUS,
                (255, 86, 102),
                lifetime=0.38,
                width=5,
                fill_alpha=95,
            )
        )
        spawn_burst(
            self.particles,
            jumper.x,
            jumper.y,
            [(255, 95, 110), (255, 185, 95), (90, 62, 74), COLOR_PURE_WHITE],
            count=22,
            speed_range=(95.0, 270.0),
            radius_range=(2.5, 5.5),
            lifetime_range=(0.22, 0.50),
        )
        if self.assets.has_dust:
            spawn_dust_puff(
                self.particles,
                jumper.x,
                jumper.y + 10.0,
                self.assets.dust_frames_slam,
                count=8,
                speed_range=(65.0, 185.0),
                lifetime_range=(0.28, 0.48),
                spread_radius=24.0,
            )
        # La onda expansiva daña al jugador salvo en Dash, invulnerabilidad o escudo de 3 s Arcoíris
        dxp = self.player.x - jumper.x
        dyp = self.player.y - jumper.y
        slam_r = JUMPER_SLAM_RADIUS + self.player.radius * 0.45
        if dxp * dxp + dyp * dyp <= slam_r * slam_r:
            self._damage_player(ESTRUENDO_DAMAGE)

    def _update_effects(self, dt: float) -> None:
        for p in self.particles:
            p.update(dt)
        for sw in self.shockwaves:
            sw.update(dt)
        for ft in self.floating_texts:
            ft.update(dt)
        for lf in self.light_flares:
            lf.update(dt)
        self.particles = [p for p in self.particles if p.alive]
        self.shockwaves = [sw for sw in self.shockwaves if sw.alive]
        self.floating_texts = [ft for ft in self.floating_texts if ft.alive]
        self.light_flares = [lf for lf in self.light_flares if lf.alive]

    def _on_secondary_reaction(self, enemy: Enemy, combo: str) -> None:
        if combo == "cyan":
            self.sound.play("reaction_cyan")
            col = (48, 242, 255)
            self.shockwaves.append(Shockwave(enemy.x, enemy.y, 8, 52, col, lifetime=0.28, width=3, fill_alpha=70))
            spawn_burst(
                self.particles,
                enemy.x,
                enemy.y,
                [col, (200, 255, 255), COLOR_PURE_WHITE],
                count=14,
                speed_range=(60.0, 175.0),
                radius_range=(2.0, 4.5),
                lifetime_range=(0.20, 0.45),
            )
            self.floating_texts.append(
                FloatingText(enemy.x, enemy.y - 26, "¡CIAN!", col, lifetime=0.85)
            )
        elif combo == "magenta":
            self.sound.play("reaction_magenta")
            col = (252, 62, 242)
            self.shockwaves.append(Shockwave(enemy.x, enemy.y, 12, 118, col, lifetime=0.38, width=3, fill_alpha=45))
            spawn_burst(
                self.particles,
                enemy.x,
                enemy.y,
                [col, CHANNEL_COLORS["r"], CHANNEL_COLORS["b"]],
                count=14,
                speed_range=(55.0, 150.0),
                radius_range=(2.0, 4.5),
                lifetime_range=(0.22, 0.46),
            )
            self.floating_texts.append(
                FloatingText(enemy.x, enemy.y - 26, "¡IMÁN!", col, lifetime=0.90)
            )
        elif combo == "yellow":
            self.sound.play("reaction_yellow")
            col = (255, 242, 52)
            self.shockwaves.append(Shockwave(enemy.x, enemy.y, 14, 155, col, lifetime=0.45, width=4, fill_alpha=65))
            self.light_flares.append(
                LightFlare(enemy.x, enemy.y, YELLOW_FLASH_RADIUS, (255, 248, 150), YELLOW_FLASH_DURATION, intensity=1.15)
            )
            spawn_burst(
                self.particles,
                enemy.x,
                enemy.y,
                [col, COLOR_PURE_WHITE, (255, 220, 110)],
                count=16,
                speed_range=(75.0, 210.0),
                radius_range=(2.0, 4.8),
                lifetime_range=(0.22, 0.48),
            )
            self.floating_texts.append(
                FloatingText(enemy.x, enemy.y - 26, "¡DESTELLO!", col, lifetime=0.90)
            )

    def _on_repeat_punish(self, enemy: Enemy) -> None:
        self.sound.play("repeat_punish")
        col = (255, 78, 125)
        self.shockwaves.append(Shockwave(enemy.x, enemy.y, 6, 44, col, lifetime=0.24, width=3, fill_alpha=65))
        spawn_burst(
            self.particles,
            enemy.x,
            enemy.y,
            [(40, 14, 52), col, (195, 55, 165)],
            count=12,
            speed_range=(70.0, 185.0),
            radius_range=(2.0, 4.2),
            lifetime_range=(0.18, 0.38),
        )
        self.floating_texts.append(
            FloatingText(enemy.x, enemy.y - 26, "¡REPETIDO!", col, lifetime=0.85)
        )

    def _on_jumper_armor_break(self, jumper: JumperEnemy) -> None:
        self.sound.play("armor_crack")
        if self.state == GameState.TUTORIAL:
            self.tutorial.on_jumper_armor_break(self)
        self._trigger_shake(0.16, 4.8)
        self.shockwaves.append(
            Shockwave(jumper.x, jumper.y, 10, 74, COLOR_PURE_WHITE, lifetime=0.32, width=4, fill_alpha=120)
        )
        self.light_flares.append(
            LightFlare(jumper.x, jumper.y, WHITE_EXPLOSION_LIGHT_RADIUS * 0.78, COLOR_PURE_WHITE, 0.36, intensity=1.1)
        )
        spawn_burst(
            self.particles,
            jumper.x,
            jumper.y,
            [COLOR_PURE_WHITE, (255, 220, 110), CHANNEL_COLORS["r"], CHANNEL_COLORS["g"], CHANNEL_COLORS["b"]],
            count=20,
            speed_range=(85.0, 240.0),
            radius_range=(2.4, 5.2),
            lifetime_range=(0.22, 0.50),
        )
        self.floating_texts.append(
            FloatingText(
                jumper.x,
                jumper.y - jumper.radius - 14,
                f"¡CORAZA ROTA! ({jumper.cycles_remaining}/{jumper.max_cycles})",
                (255, 238, 140),
                lifetime=1.0,
            )
        )

    def _on_enemy_explosion(self, enemy: Enemy, killed_by_rainbow: bool = False) -> None:
        self.sound.play("rgb_explosion")
        self.player.refund_energy(PRISM_KILL_ENERGY_REFUND)

        # Efecto breve de disolución en humo oscuro/arcano (Fila 3, frames 1-3) al morir
        facing_r = getattr(enemy, "facing_right", True)
        if enemy.behavior in ("chase", "zigzag"):
            death_frames = get_sprite_assets().get_shadow_ghost_death_frames(facing_r)
            if death_frames:
                self.particles.append(
                    SpriteParticle(enemy.x, enemy.y, 0.0, 0.0, frames=death_frames, lifetime=0.34, drag=0.0)
                )
        elif enemy.behavior == "voice":
            death_frames = get_sprite_assets().get_shadow_shooter_death_frames(facing_r)
            if death_frames:
                self.particles.append(
                    SpriteParticle(enemy.x, enemy.y, 0.0, 0.0, frames=death_frames, lifetime=0.38, drag=0.0)
                )

        if enemy.behavior == "voice":
            self._spawn_puddle(enemy.x, enemy.y)
        elif enemy.behavior == "carrier" and self.round_num == 1:
            forced_orb = (
                self.tutorial.get_forced_carrier_orb_type()
                if self.state == GameState.TUTORIAL
                else None
            )
            orb_type = forced_orb if forced_orb is not None else random.choice(POWERUP_TYPES)
            self.rainbow_orbs.append(RainbowOrb(enemy.x, enemy.y, orb_type=orb_type))
        elif enemy.behavior == "viral" and self.round_num == 1 and (not killed_by_rainbow or self.state == GameState.TUTORIAL):
            self._spawn_viral_split(enemy)

        self._award_enemy_score(
            enemy,
            bonus_chain=enemy.purified_by_chain and not killed_by_rainbow,
            bonus_rainbow=killed_by_rainbow,
        )
        if self.state == GameState.TUTORIAL:
            self.tutorial.on_enemy_purified(self, enemy, killed_by_rainbow=killed_by_rainbow)

        if killed_by_rainbow:
            burst_colors = [
                hsv_color((self.sim_time + i * 0.16) % 1.0, 0.92, 1.0)
                for i in range(6)
            ] + [COLOR_PURE_WHITE]
            ring_col = hsv_color(self.sim_time % 1.0, 0.92, 1.0)
        else:
            burst_colors = [
                COLOR_PURE_WHITE,
                COLOR_PURE_WHITE,
                CHANNEL_COLORS["r"],
                CHANNEL_COLORS["g"],
                CHANNEL_COLORS["b"],
            ]
            ring_col = COLOR_PURE_WHITE

        self.shockwaves.append(
            Shockwave(enemy.x, enemy.y, 10, 74 if killed_by_rainbow else 68, ring_col, lifetime=0.34, width=4, fill_alpha=130)
        )
        self.light_flares.append(
            LightFlare(enemy.x, enemy.y, WHITE_EXPLOSION_LIGHT_RADIUS, ring_col, 0.48, intensity=1.25)
        )
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION * (0.75 if killed_by_rainbow else 1.0))

        spawn_burst(
            self.particles,
            enemy.x,
            enemy.y,
            burst_colors,
            count=26 if killed_by_rainbow else 24,
            speed_range=(95.0, 290.0),
            radius_range=(2.5, 6.0),
            lifetime_range=(0.25, 0.58),
        )
        self._trigger_shake(0.11, 3.6 if killed_by_rainbow else 3.4)

        if not killed_by_rainbow:
            base_angle = random.uniform(0.0, math.tau)
            for idx, ch in enumerate(CHANNEL_ORDER):
                ang = base_angle + idx * (math.tau / 3.0)
                fx = enemy.x + math.cos(ang) * (enemy.radius * 0.6)
                fy = enemy.y + math.sin(ang) * (enemy.radius * 0.6)
                self.bullets.append(
                    Bullet(
                        fx,
                        fy,
                        math.cos(ang) * FRAGMENT_BULLET_SPEED,
                        math.sin(ang) * FRAGMENT_BULLET_SPEED,
                        channel=ch,
                        is_enemy=False,
                        is_fragment=True,
                        max_distance=FRAGMENT_MAX_DISTANCE,
                    )
                )

    def _trigger_white_pulse(self, ox: float, oy: float) -> None:
        """Orbe de Pulso Blanco: onda 360° (~420 px) que tiñe enemigos con 2 colores primarios y limpia balas."""
        px, py = self.player.x, self.player.y
        self.player.trigger_white_pulse_aura(0.65)
        self.sound.play("white_pulse")
        self._trigger_shake(0.24, 6.2)
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION * 1.15)
        self.shockwaves.append(
            Shockwave(px, py, 16, WHITE_PULSE_RADIUS, COLOR_PURE_WHITE, lifetime=0.52, width=7, fill_alpha=85)
        )
        self.shockwaves.append(
            Shockwave(px, py, 10, WHITE_PULSE_RADIUS * 0.88, (255, 224, 102), lifetime=0.45, width=4, fill_alpha=45)
        )
        self.light_flares.append(
            LightFlare(px, py, WHITE_PULSE_RADIUS * 0.95, (255, 244, 195), 0.58, intensity=1.45)
        )
        spawn_burst(
            self.particles,
            ox,
            oy,
            [COLOR_PURE_WHITE, (255, 224, 96), CHANNEL_COLORS["r"], CHANNEL_COLORS["g"], CHANNEL_COLORS["b"]],
            count=34,
            speed_range=(110.0, 320.0),
            radius_range=(2.5, 5.8),
            lifetime_range=(0.25, 0.58),
        )
        self.floating_texts.append(
            FloatingText(px, py - 38, "¡PULSO BLANCO!", (255, 244, 165), lifetime=1.25)
        )

        rad_sq = WHITE_PULSE_RADIUS * WHITE_PULSE_RADIUS
        # Tiñe instantáneamente enemigos en el radio con 2 colores primarios aleatorios (a 1 disparo de explotar)
        for enemy in self.enemies:
            if not enemy.alive or enemy.purifying or enemy.is_airborne:
                continue
            dx = enemy.x - px
            dy = enemy.y - py
            if dx * dx + dy * dy <= rad_sq:
                active = [ch for ch in CHANNEL_ORDER if enemy.rgb.is_active(ch)]
                if len(active) == 0:
                    chosen = random.sample(CHANNEL_ORDER, 2)
                elif len(active) == 1:
                    remaining = [ch for ch in CHANNEL_ORDER if ch not in active]
                    chosen = [active[0], random.choice(remaining)]
                else:
                    chosen = active[:2]
                for ch in chosen:
                    enemy.rgb.activate(ch)
                enemy.hit_pulse = 0.18
                spawn_burst(
                    self.particles,
                    enemy.x,
                    enemy.y,
                    [enemy.rgb.get_color(), COLOR_PURE_WHITE, (255, 228, 120)],
                    count=9,
                    speed_range=(55.0, 165.0),
                    radius_range=(2.0, 4.2),
                    lifetime_range=(0.18, 0.38),
                )

        # Limpia proyectiles enemigos dentro del radio del Pulso Blanco
        for ebullet in self.enemy_bullets:
            if not ebullet.alive:
                continue
            dx = ebullet.x - px
            dy = ebullet.y - py
            if dx * dx + dy * dy <= rad_sq:
                ebullet.alive = False
                spawn_burst(
                    self.particles,
                    ebullet.x,
                    ebullet.y,
                    [COLOR_PURE_WHITE, (255, 224, 110)],
                    count=5,
                    speed_range=(45.0, 130.0),
                    radius_range=(1.8, 3.6),
                    lifetime_range=(0.14, 0.28),
                )

        for wave in self.sonic_waves:
            if not wave.alive:
                continue
            dx = wave.x - px
            dy = wave.y - py
            if dx * dx + dy * dy <= rad_sq:
                wave.alive = False
                spawn_burst(
                    self.particles,
                    wave.x,
                    wave.y,
                    [COLOR_PURE_WHITE, (115, 246, 255), (198, 92, 252)],
                    count=9,
                    speed_range=(55.0, 155.0),
                    radius_range=(2.0, 4.2),
                    lifetime_range=(0.16, 0.32),
                )

    def _start_boss_death_sequence(self, boss: Boss, reason: str) -> None:
        """Inicia la secuencia dramática de derrota del Jefe (1.8 s) congelando el temporizador."""
        if not boss.dying:
            boss.start_death_sequence()
        self.sound.stop_music(fade_ms=500)
        self.sound.play("boss_crit")
        self.enemy_bullets.clear()
        self.sonic_waves.clear()
        self.bullets.clear()
        self.puddles.clear()
        self._clear_boss_hazards()
        self.victory_pending = True
        self.victory_delay_timer = BOSS_DEATH_DURATION
        self.boss_death_elapsed = 0.0
        self.boss_death_stage = 0
        self.victory_reason = reason
        self._trigger_shake(0.35, 5.0)
        self.floating_texts.append(
            FloatingText(boss.x, boss.y - boss.radius - 16, "¡CONTENCIÓN ROTA!", COLOR_PURE_WHITE, lifetime=1.1)
        )

    def _update_boss_death_sequence(self, dt: float) -> None:
        """Reproduce los 1.8 s de vibración, shake progresivo, 3 destellos RGB y desintegración blanca."""
        self.boss_death_elapsed += dt
        self.victory_delay_timer = max(0.0, self.victory_delay_timer - dt)

        focus_x = self.player.x
        focus_y = self.player.y
        if self.boss is not None:
            ox, oy = self.boss.death_origin
            focus_x = self.player.x * 0.35 + ox * 0.65
            focus_y = self.player.y * 0.35 + oy * 0.65
            if self.boss.dying:
                self.boss.update_death(dt)
                prog = min(1.0, self.boss_death_elapsed / 1.42)
                self._trigger_shake(0.14, 3.5 + 11.5 * prog)

                # 3 destellos RGB progresivos antes de la desintegración final
                flash_schedule = (
                    (1, 0.32, "r"),
                    (2, 0.70, "g"),
                    (3, 1.08, "b"),
                )
                for stage_id, trigger_t, ch in flash_schedule:
                    if self.boss_death_stage < stage_id and self.boss_death_elapsed >= trigger_t:
                        self.boss_death_stage = stage_id
                        col = CHANNEL_COLORS[ch]
                        self.boss.trigger_death_flash(col)
                        self.sound.play("boss_death_flash")
                        self.shockwaves.append(
                            Shockwave(ox, oy, 18, 175 + stage_id * 22, col, lifetime=0.38, width=5, fill_alpha=125)
                        )
                        self.light_flares.append(
                            LightFlare(ox, oy, 230 + stage_id * 35, col, 0.42, intensity=1.4)
                        )
                        spawn_burst(
                            self.particles,
                            ox,
                            oy,
                            [col, COLOR_PURE_WHITE],
                            count=26,
                            speed_range=(110.0, 320.0),
                            radius_range=(2.8, 6.2),
                            lifetime_range=(0.24, 0.54),
                        )

                # Explosión final de desintegración en partículas blancas
                if self.boss_death_stage < 4 and self.boss_death_elapsed >= 1.42:
                    self.boss_death_stage = 4
                    self.boss.dying = False
                    self.sound.play("boss_disintegrate")
                    self._trigger_shake(0.42, 14.5)
                    self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION * 2.1)
                    self.shockwaves.append(
                        Shockwave(ox, oy, 26, 320, COLOR_PURE_WHITE, lifetime=0.58, width=8, fill_alpha=190)
                    )
                    self.shockwaves.append(
                        Shockwave(ox, oy, 18, 225, (215, 240, 255), lifetime=0.48, width=5, fill_alpha=130)
                    )
                    self.light_flares.append(
                        LightFlare(ox, oy, WHITE_EXPLOSION_LIGHT_RADIUS * 2.1, COLOR_PURE_WHITE, 0.85, intensity=1.75)
                    )
                    spawn_burst(
                        self.particles,
                        ox,
                        oy,
                        [
                            COLOR_PURE_WHITE,
                            COLOR_PURE_WHITE,
                            COLOR_PURE_WHITE,
                            (230, 245, 255),
                            CHANNEL_COLORS["r"],
                            CHANNEL_COLORS["g"],
                            CHANNEL_COLORS["b"],
                        ],
                        count=115,
                        speed_range=(135.0, 490.0),
                        radius_range=(3.0, 8.5),
                        lifetime_range=(0.40, 1.05),
                    )
                    self.floating_texts.append(
                        FloatingText(ox, oy - 36, "¡PURIFICADO!", COLOR_VICTORY, lifetime=1.2)
                    )

        self.camera.update(dt, focus_x, focus_y)

        if self.victory_delay_timer <= 0.0:
            self.state = GameState.VICTORY
            self.sound.stop_music(fade_ms=400)
            self.sound.play("victory")

    def _on_boss_rgb_hit(self, boss: Boss, entered_illusion: bool = False) -> None:
        self.hitstop_timer = max(self.hitstop_timer, BOSS_CRIT_HITSTOP)
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION)
        self.light_flares.append(
            LightFlare(boss.x, boss.y, WHITE_EXPLOSION_LIGHT_RADIUS * 1.2, COLOR_PURE_WHITE, 0.55, intensity=1.35)
        )
        self.shockwaves.append(
            Shockwave(boss.x, boss.y, 24, 155, COLOR_PURE_WHITE, lifetime=0.45, width=6, fill_alpha=155)
        )
        spawn_burst(
            self.particles,
            boss.x,
            boss.y,
            [
                COLOR_PURE_WHITE,
                COLOR_PURE_WHITE,
                CHANNEL_COLORS["r"],
                CHANNEL_COLORS["g"],
                CHANNEL_COLORS["b"],
            ],
            count=42 if boss.alive else 60,
            speed_range=(120.0, 380.0),
            radius_range=(3.0, 7.5),
            lifetime_range=(0.35, 0.85),
        )
        self._trigger_shake(0.24 if boss.alive else 0.40, 7.5 if boss.alive else 9.5)

        if not boss.alive:
            self._start_boss_death_sequence(boss, "Disipaste al Tigre de Sombras a tiempo.")
            return

        if entered_illusion:
            self.sound.play("boss_roar")
            self.enemy_bullets.clear()
            self._clear_boss_hazards()
            is_second = boss.illusion_stage >= 2
            self.phase_name = f"Ronda 2 — {BOSS_ILLUSION_PHASE_NAME}" + (" II" if is_second else "")
            self._show_banner(
                "Los 3 Tigres — Furia" if is_second else "Los 3 Tigres",
                (
                    "¡Más veloces y con intercambio rápido! Tiñe cada tigre con un color distinto."
                    if is_second
                    else "Tiñe cada tigre con un color distinto para romper la ilusión."
                ),
                duration=3.2,
            )
            self.floating_texts.append(
                FloatingText(boss.x, boss.y - boss.radius - 12, "¡LOS 3 TIGRES!", (235, 160, 255), lifetime=1.15)
            )
            for tiger in boss.illusion_tigers:
                self.shockwaves.append(
                    Shockwave(tiger.x, tiger.y, 10, 75, (185, 80, 235), lifetime=0.45, width=4, fill_alpha=80)
                )
        else:
            self.sound.play("boss_crit")
            if boss.is_intangible:
                self.sound.play("boss_intangible")
                self.shockwaves.append(
                    Shockwave(boss.x, boss.y, 18, 128, (185, 62, 245), lifetime=0.40, width=4, fill_alpha=70)
                )
                self.floating_texts.append(
                    FloatingText(boss.x, boss.y - boss.radius - 14, "-1 PV · ¡FURIA INTANGIBLE!", (235, 155, 255), lifetime=1.15)
                )
            else:
                self.floating_texts.append(
                    FloatingText(boss.x, boss.y - boss.radius - 12, "-1 PV", COLOR_PURE_WHITE, lifetime=1.0)
                )

    def _on_boss_illusion_broken(self, boss: Boss) -> None:
        self.sound.play("boss_crit")
        self.hitstop_timer = max(self.hitstop_timer, BOSS_CRIT_HITSTOP)
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION * 1.35)
        self.light_flares.append(
            LightFlare(boss.x, boss.y, WHITE_EXPLOSION_LIGHT_RADIUS * 1.45, COLOR_PURE_WHITE, 0.7, intensity=1.45)
        )
        self.shockwaves.append(
            Shockwave(boss.x, boss.y, 28, 210, COLOR_PURE_WHITE, lifetime=0.55, width=7, fill_alpha=175)
        )
        spawn_burst(
            self.particles,
            boss.x,
            boss.y,
            [
                COLOR_PURE_WHITE,
                COLOR_PURE_WHITE,
                CHANNEL_COLORS["r"],
                CHANNEL_COLORS["g"],
                CHANNEL_COLORS["b"],
            ],
            count=75,
            speed_range=(140.0, 420.0),
            radius_range=(3.5, 8.0),
            lifetime_range=(0.40, 0.90),
        )
        self._trigger_shake(0.38, 10.5)
        self.phase_name = ROUND2_NAME

        # Regla de equidad: limpia proyectiles, charcos cercanos, púas y barreras activas
        self.enemy_bullets.clear()
        self._clear_boss_hazards()
        safe_puddle_radius = 280.0
        kept_puddles: list[RumorPuddle] = []
        for pd in self.puddles:
            dist = math.hypot(pd.x - self.player.x, pd.y - self.player.y)
            if dist > safe_puddle_radius + pd.radius:
                pd.lifetime = min(pd.lifetime, 1.2)
                kept_puddles.append(pd)
        self.puddles = kept_puddles

        if not boss.alive:
            self._start_boss_death_sequence(boss, "Rompiste la ilusión y venciste al Tigre de Sombras.")
        else:
            self.sound.play("boss_roar", volume_scale=0.82)
            self.floating_texts.append(
                FloatingText(boss.x, boss.y - boss.radius - 14, "¡ILUSIÓN ROTA!", (255, 240, 120), lifetime=1.2)
            )
            sub = (
                "El Tigre desata su furia final. ¡Acaba con él!"
                if boss.enraged
                else "El Tigre se recompone más rápido. ¡Prepárate!"
            )
            self._show_banner("¡Ilusión rota!", sub, duration=2.4)

    def _damage_player(self, amount: int = 1) -> None:
        dmg = max(1, int(amount))
        if self.player.take_damage(dmg):
            self.sound.play("player_damage")
            self._reset_combo(notify=True)
            self.damage_vignette_timer = DAMAGE_VIGNETTE_DURATION
            self._trigger_shake(0.26 if dmg >= 2 else 0.22, 8.5 if dmg >= 2 else 6.5)
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 8, 62 if dmg >= 2 else 52, COLOR_DANGER, lifetime=0.3, width=3)
            )
            spawn_burst(
                self.particles,
                self.player.x,
                self.player.y,
                [COLOR_DANGER, (255, 160, 175), COLOR_PURE_WHITE],
                count=22 if dmg >= 2 else 16,
                speed_range=(80.0, 220.0),
            )
            if self.state == GameState.TUTORIAL:
                self.tutorial.on_player_damaged(self)
            else:
                label = f"-{dmg} VIDAS" if dmg > 1 else "-1 VIDA"
                self.floating_texts.append(
                    FloatingText(self.player.x, self.player.y - 26, label, COLOR_DANGER, lifetime=0.95 if dmg > 1 else 0.85)
                )

    def _handle_collisions(self) -> None:
        # 1. Espejos prismáticos contra balas enemigas (1 rebote) y balas del jugador (mutación RGB)
        for pillar in self.pillars:
            for ebullet in self.enemy_bullets:
                if not ebullet.alive:
                    continue
                hit, status = pillar.handle_bullet(ebullet)
                if hit:
                    if status == "enemy_bounce":
                        self.sound.play("enemy_mirror_bounce")
                        self.shockwaves.append(
                            Shockwave(ebullet.x, ebullet.y, 4, 28, (255, 72, 162), lifetime=0.20, width=2)
                        )
                        self.light_flares.append(
                            LightFlare(ebullet.x, ebullet.y, 85, (255, 72, 162), 0.22, intensity=0.85)
                        )
                        spawn_burst(
                            self.particles,
                            ebullet.x,
                            ebullet.y,
                            [(255, 72, 162), (255, 185, 235), COLOR_PURE_WHITE],
                            count=9,
                            speed_range=(65.0, 175.0),
                            radius_range=(1.8, 3.8),
                            lifetime_range=(0.14, 0.30),
                        )
                    else:
                        if ebullet.leaves_puddle:
                            self._spawn_puddle(ebullet.x, ebullet.y)
                        spawn_burst(
                            self.particles,
                            ebullet.x,
                            ebullet.y,
                            [(195, 115, 245), (150, 225, 255)],
                            count=7,
                            speed_range=(55.0, 145.0),
                            radius_range=(2.0, 3.8),
                            lifetime_range=(0.15, 0.30),
                        )

            for bullet in self.bullets:
                if not bullet.alive:
                    continue
                hit, new_ch = pillar.handle_bullet(bullet)
                if hit and new_ch is not None:
                    self.sound.play("pillar_bounce")
                    new_col = CHANNEL_COLORS[new_ch]
                    self.shockwaves.append(Shockwave(bullet.x, bullet.y, 5, 32, new_col, lifetime=0.22, width=3))
                    self.light_flares.append(LightFlare(bullet.x, bullet.y, 110, new_col, 0.28, intensity=0.95))
                    spawn_burst(
                        self.particles,
                        bullet.x,
                        bullet.y,
                        [new_col, COLOR_PURE_WHITE],
                        count=9,
                        speed_range=(65.0, 175.0),
                        radius_range=(2.0, 4.2),
                        lifetime_range=(0.16, 0.32),
                    )

        # 2. Barreras de sombras del Jefe detienen disparos normales del jugador
        for barrier in self.barriers:
            if not barrier.is_solid:
                continue
            for bullet in self.bullets:
                if not bullet.alive:
                    continue
                if barrier.hits_bullet(bullet):
                    bullet.alive = False
                    spawn_burst(
                        self.particles,
                        bullet.x,
                        bullet.y,
                        [bullet.color, (215, 72, 238)],
                        count=6,
                        speed_range=(45.0, 135.0),
                        radius_range=(1.8, 3.4),
                        lifetime_range=(0.12, 0.26),
                    )

        # 3. Árboles internos solo colisionan si has_collision es True (desactivado por defecto)
        for tree in self.forest.interior_trees:
            if not tree.has_collision:
                continue
            tr_pad = tree.trunk_radius + 18.0
            for ebullet in self.enemy_bullets:
                if not ebullet.alive:
                    continue
                if abs(ebullet.x - tree.x) > tr_pad or abs(ebullet.y - tree.y) > tr_pad:
                    continue
                if tree.hits_bullet(ebullet):
                    ebullet.alive = False
                    if ebullet.leaves_puddle:
                        self._spawn_puddle(ebullet.x, ebullet.y)

            for bullet in self.bullets:
                if not bullet.alive:
                    continue
                if abs(bullet.x - tree.x) > tr_pad or abs(bullet.y - tree.y) > tr_pad:
                    continue
                if tree.hits_bullet(bullet):
                    bullet.alive = False

        # 4. Recoger Orbes de Power-up (Ronda 1: Arcoíris, Sobrecarga Prismática o Pulso Blanco)
        px, py, pr = self.player.x, self.player.y, self.player.radius
        for orb in self.rainbow_orbs:
            if not orb.alive:
                continue
            odx = px - orb.x
            ody = py - orb.y
            pick_r = pr + orb.radius + 6.0
            if odx * odx + ody * ody <= pick_r * pick_r:
                orb.alive = False
                if orb.orb_type == "overcharge":
                    self.player.activate_overcharge(OVERCHARGE_DURATION)
                    self.sound.play("overcharge_pickup")
                    self._trigger_shake(0.14, 4.0)
                    self.shockwaves.append(
                        Shockwave(orb.x, orb.y, 10, 108, (64, 246, 255), lifetime=0.40, width=4, fill_alpha=95)
                    )
                    self.light_flares.append(
                        LightFlare(orb.x, orb.y, 210, (90, 248, 255), 0.48, intensity=1.3)
                    )
                    spawn_burst(
                        self.particles,
                        orb.x,
                        orb.y,
                        [(48, 242, 255), (175, 252, 255), COLOR_PURE_WHITE],
                        count=26,
                        speed_range=(85.0, 255.0),
                        radius_range=(2.2, 5.2),
                        lifetime_range=(0.24, 0.52),
                    )
                    self.floating_texts.append(
                        FloatingText(self.player.x, self.player.y - 36, "¡SOBRECARGA PRISMÁTICA!", (92, 250, 255), lifetime=1.2)
                    )
                elif orb.orb_type == "white_pulse":
                    self._trigger_white_pulse(orb.x, orb.y)
                else:
                    self.player.activate_rainbow(RAINBOW_DURATION, RAINBOW_INVULN_DURATION)
                    self.sound.play("rainbow_pickup")
                    self._trigger_shake(0.14, 4.0)
                    self.shockwaves.append(
                        Shockwave(orb.x, orb.y, 10, 95, (255, 232, 128), lifetime=0.42, width=4, fill_alpha=95)
                    )
                    self.light_flares.append(
                        LightFlare(orb.x, orb.y, 200, COLOR_PURE_WHITE, 0.48, intensity=1.25)
                    )
                    spawn_burst(
                        self.particles,
                        orb.x,
                        orb.y,
                        [hsv_color(i / 6.0, 0.92, 1.0) for i in range(6)] + [COLOR_PURE_WHITE, (255, 228, 120)],
                        count=26,
                        speed_range=(80.0, 240.0),
                        radius_range=(2.2, 5.2),
                        lifetime_range=(0.24, 0.54),
                    )
                    self.floating_texts.append(
                        FloatingText(self.player.x, self.player.y - 34, "¡ARCOÍRIS + ESCUDO!", (255, 244, 145), lifetime=1.15)
                    )
                if self.state == GameState.TUTORIAL:
                    self.tutorial.on_orb_picked_up(self, orb.orb_type)

        # 5. Balas del jugador contra enemigos y Jefe Final
        for bullet in self.bullets:
            if not bullet.alive or bullet.channel is None:
                continue

            for enemy in self.enemies:
                if not bullet.alive:
                    break
                if (
                    not enemy.alive
                    or enemy.purifying
                    or enemy.is_airborne
                    or enemy.is_spawn_invulnerable
                    or id(enemy) in bullet.hit_targets
                ):
                    continue
                if _bullet_hits_circle(bullet, enemy.x, enemy.y, enemy.radius):
                    completed, event = enemy.apply_color(
                        bullet.channel,
                        from_chain=bullet.is_fragment,
                        player_pos=(self.player.x, self.player.y),
                    )
                    bullet.register_enemy_hit(id(enemy))

                    if event == "repeated":
                        self._on_repeat_punish(enemy)
                    elif event == "armor_break" and isinstance(enemy, JumperEnemy):
                        self._on_jumper_armor_break(enemy)
                    else:
                        if bullet.channel == "r" and not bullet.is_fragment:
                            enemy.apply_knockback(*bullet.direction)

                        spawn_burst(
                            self.particles,
                            bullet.x,
                            bullet.y,
                            [bullet.color, COLOR_PURE_WHITE],
                            count=7,
                            speed_range=(55.0, 155.0),
                            radius_range=(2.0, 4.0),
                            lifetime_range=(0.15, 0.32),
                        )

                        if completed:
                            self.purified_count += 1
                            self.shockwaves.append(
                                Shockwave(enemy.x, enemy.y, 6, 38, COLOR_PURE_WHITE, lifetime=0.16, width=3, fill_alpha=150)
                            )
                        elif event is not None:
                            self._on_secondary_reaction(enemy, event)

            if not bullet.alive:
                continue

            if self.boss is not None and self.boss.alive:
                if self.boss.in_illusion_phase:
                    if not self.boss.illusion_converging:
                        for tiger in self.boss.illusion_tigers:
                            if not bullet.alive:
                                break
                            if id(tiger) in bullet.hit_targets:
                                continue
                            if _bullet_hits_circle(bullet, tiger.x, tiger.y, tiger.radius):
                                spawn_burst(
                                    self.particles,
                                    bullet.x,
                                    bullet.y,
                                    [bullet.color, COLOR_PURE_WHITE],
                                    count=8,
                                    speed_range=(65.0, 170.0),
                                    radius_range=(2.0, 4.2),
                                    lifetime_range=(0.16, 0.34),
                                )
                                converge_started = self.boss.apply_illusion_color(tiger, bullet.channel)
                                bullet.register_enemy_hit(id(tiger))
                                if converge_started:
                                    self.enemy_bullets.clear()
                                    self._clear_boss_hazards()
                                    self.floating_texts.append(
                                        FloatingText(
                                            self.boss.orbit_cx,
                                            self.boss.orbit_cy - 28,
                                            "¡LUZ BLANCA!",
                                            COLOR_PURE_WHITE,
                                            lifetime=0.8,
                                        )
                                    )
                                    for t in self.boss.illusion_tigers:
                                        self.shockwaves.append(
                                            Shockwave(t.x, t.y, 10, 68, t.display_color, lifetime=0.32, width=4)
                                        )
                else:
                    if _bullet_hits_circle(bullet, self.boss.x, self.boss.y, self.boss.radius):
                        bullet.alive = False
                        result = self.boss.apply_color(bullet.channel, from_chain=bullet.is_fragment)
                        if result == "intangible":
                            spawn_burst(
                                self.particles,
                                bullet.x,
                                bullet.y,
                                [(165, 62, 225), (60, 22, 85), (215, 165, 255)],
                                count=7,
                                speed_range=(55.0, 150.0),
                                radius_range=(1.8, 3.8),
                                lifetime_range=(0.14, 0.30),
                            )
                            if self._intangible_hint_cd <= 0.0:
                                self._intangible_hint_cd = 0.55
                                self.floating_texts.append(
                                    FloatingText(
                                        self.boss.x,
                                        self.boss.y - self.boss.radius - 14,
                                        "INTANGIBLE",
                                        (215, 140, 255),
                                        lifetime=0.65,
                                    )
                                )
                        elif result == "wrong_order":
                            self.sound.play("boss_wrong_order")
                            self._trigger_shake(0.14, 4.5)
                            self.shockwaves.append(
                                Shockwave(self.boss.x, self.boss.y, 18, 95, COLOR_DANGER, lifetime=0.30, width=4, fill_alpha=80)
                            )
                            spawn_burst(
                                self.particles,
                                bullet.x,
                                bullet.y,
                                [COLOR_DANGER, (180, 45, 195), (30, 12, 38)],
                                count=14,
                                speed_range=(75.0, 210.0),
                                radius_range=(2.2, 4.6),
                                lifetime_range=(0.20, 0.42),
                            )
                            self.floating_texts.append(
                                FloatingText(
                                    self.boss.x,
                                    self.boss.y - self.boss.radius - 14,
                                    "¡ORDEN FALLIDO!",
                                    COLOR_DANGER,
                                    lifetime=0.95,
                                )
                            )
                        elif result in ("step", "damaged", "entered_illusion"):
                            if bullet.channel == "r" and not bullet.is_fragment:
                                self.boss.apply_knockback(*bullet.direction)
                            spawn_burst(
                                self.particles,
                                bullet.x,
                                bullet.y,
                                [bullet.color, COLOR_PURE_WHITE],
                                count=9,
                                speed_range=(70.0, 180.0),
                                radius_range=(2.0, 4.5),
                                lifetime_range=(0.18, 0.36),
                            )
                            if result in ("damaged", "entered_illusion"):
                                if self.state == GameState.TUTORIAL:
                                    self.sound.play("boss_crit")
                                    self._trigger_shake(0.24, 6.5)
                                    self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION)
                                    self.tutorial.on_boss_block_broken(self)
                                else:
                                    self._on_boss_rgb_hit(self.boss, entered_illusion=(result == "entered_illusion"))

        # 6. Contacto cuerpo a cuerpo jugador <-> enemigos (optimizado con dist^2)
        px, py, pr = self.player.x, self.player.y, self.player.radius
        is_rainbow = self.player.is_rainbow
        for enemy in self.enemies:
            if not enemy.alive or enemy.purifying or enemy.is_airborne:
                continue
            edx = enemy.x - px
            edy = enemy.y - py
            dist_sq = edx * edx + edy * edy
            if is_rainbow:
                hit_r = enemy.radius + pr + 6.0
                if dist_sq < hit_r * hit_r:
                    enemy.alive = False
                    self.purified_count += 1
                    self._on_enemy_explosion(enemy, killed_by_rainbow=True)
            else:
                if enemy.is_spawn_invulnerable:
                    continue
                hit_r = enemy.radius + pr - 3.0
                if dist_sq < hit_r * hit_r:
                    self._damage_player(ESTRUENDO_DAMAGE if isinstance(enemy, JumperEnemy) else 1)

        # 7. Contacto con Jefe Final / 3 Tigres
        if self.boss is not None and self.boss.alive:
            if self.boss.in_illusion_phase:
                if not self.boss.illusion_converging:
                    for tiger in self.boss.illusion_tigers:
                        tdx = tiger.x - px
                        tdy = tiger.y - py
                        hit_r = tiger.radius + pr - 4.0
                        if tdx * tdx + tdy * tdy < hit_r * hit_r:
                            self._damage_player()
            else:
                if not self.boss.is_reorganizing:
                    bdx = self.boss.x - px
                    bdy = self.boss.y - py
                    hit_r = self.boss.radius + pr - 5.0
                    if bdx * bdx + bdy * bdy < hit_r * hit_r:
                        self._damage_player()

        # 8. Púas activas del Jefe Final
        for zone in self.spike_zones:
            if zone.contains_player(px, py, pr):
                self._damage_player()

        # 9. Proyectiles enemigos (escudo 3 s Arcoíris los bloquea; tras los 3 s vuelven a dañar)
        for ebullet in self.enemy_bullets:
            if not ebullet.alive:
                continue
            if _bullet_hits_circle(ebullet, px, py, pr - 2):
                ebullet.alive = False
                if self.player.is_rainbow_invulnerable:
                    spawn_burst(
                        self.particles,
                        ebullet.x,
                        ebullet.y,
                        [COLOR_PURE_WHITE, (255, 228, 128)],
                        count=8,
                        speed_range=(60.0, 170.0),
                        radius_range=(2.0, 3.8),
                        lifetime_range=(0.14, 0.28),
                    )
                else:
                    if ebullet.leaves_puddle:
                        self._spawn_puddle(ebullet.x, ebullet.y)
                    self._damage_player()

        # 9b. Ondas Sónicas en Arco de Estruendo (el Dash las cruza limpiamente; el Escudo Arcoíris las bloquea)
        for wave in self.sonic_waves:
            if not wave.alive:
                continue
            if not wave.hits_circle(px, py, pr - 2):
                continue
            if self.player.is_dashing:
                continue
            if self.player.is_rainbow_invulnerable:
                wave.alive = False
                spawn_burst(
                    self.particles,
                    px,
                    py,
                    [COLOR_PURE_WHITE, (255, 228, 128), (110, 246, 255)],
                    count=12,
                    speed_range=(70.0, 190.0),
                    radius_range=(2.0, 4.2),
                    lifetime_range=(0.16, 0.34),
                )
            elif not self.player.is_invulnerable:
                wave.alive = False
                spawn_burst(
                    self.particles,
                    px,
                    py,
                    [(110, 244, 255), (196, 72, 250), COLOR_PURE_WHITE],
                    count=12,
                    speed_range=(75.0, 195.0),
                    radius_range=(2.0, 4.2),
                    lifetime_range=(0.16, 0.34),
                )
                self._damage_player(ESTRUENDO_DAMAGE)

    def _apply_dynamic_lighting(self, cam_offset: tuple[float, float]) -> None:
        """Capa 6: Penumbra nocturna (tinte azul profundo + atmósfera tensa al 50% en Ronda 1)."""
        cam_x, cam_y = cam_offset
        flash_ratio = min(1.0, self.arena_flash_timer / max(0.01, ARENA_WHITE_FLASH_DURATION))
        surge = self.round1_surge_blend if self.round_num == 1 else 0.0
        base_ambient = (
            max(12, min(255, int(NIGHT_TINT_COLOR[0] * 5.5 + 32 + 5 * surge))),
            max(12, min(255, int(NIGHT_TINT_COLOR[1] * 5.5 + 32 - 20 * surge))),
            max(12, min(255, int(NIGHT_TINT_COLOR[2] * 5.5 + 32 - 10 * surge))),
        )
        ambient = tuple(
            min(255, int(base_ambient[i] + (215 - base_ambient[i]) * flash_ratio * 0.85))
            for i in range(3)
        )
        self.lighting.begin_frame(ambient)

        if self.player.is_rainbow:
            p_col = self.player.rainbow_color(self.sim_time)
        elif self.player.is_overcharged:
            p_col = (90, 248, 255)
        else:
            p_col = self.player.selected_color
        player_light_col = (
            min(255, int(205 + p_col[0] * 0.20)),
            min(255, int(205 + p_col[1] * 0.20)),
            min(255, int(205 + p_col[2] * 0.20)),
        )
        psx = self.player.x - cam_x
        psy = self.player.y - cam_y
        p_rad = PLAYER_LIGHT_RADIUS + (44 if self.player.is_rainbow else (26 if self.player.is_overcharged else 0))
        p_int = 1.10 if self.player.is_rainbow else (1.02 if self.player.is_overcharged else 0.92)
        self.lighting.add_light(psx, psy, p_rad, player_light_col, intensity=p_int)
        self.lighting.add_cone_light(
            psx,
            psy,
            self.player.aim_angle,
            PLAYER_FLASHLIGHT_LENGTH,
            PLAYER_FLASHLIGHT_HALF_ANGLE,
            player_light_col,
            intensity=0.90,
        )

        for pillar in self.pillars:
            sx = pillar.x - cam_x
            sy = pillar.y - cam_y
            if pillar.flash_timer > 0.0:
                p_boost = pillar.flash_timer / 0.36
                self.lighting.add_light(
                    sx,
                    sy,
                    PILLAR_LIGHT_RADIUS + 42 * p_boost,
                    pillar.flash_color,
                    intensity=0.85 + 0.3 * p_boost,
                )
            else:
                self.lighting.add_light(sx, sy, PILLAR_LIGHT_RADIUS, (108, 212, 214), intensity=0.62)

        for orb in self.rainbow_orbs:
            if orb.alive:
                self.lighting.add_light(
                    orb.x - cam_x,
                    orb.y - cam_y,
                    92,
                    orb.current_color(self.sim_time),
                    intensity=1.05,
                )

        for zone in self.spike_zones:
            if zone.alive:
                col = (255, 78, 152) if zone.is_damaging else (210, 48, 118)
                self.lighting.add_light(
                    zone.x - cam_x,
                    zone.y - cam_y,
                    zone.radius * 1.45,
                    col,
                    intensity=0.82 if zone.is_damaging else 0.50,
                )

        for barrier in self.barriers:
            if barrier.alive:
                col = (215, 78, 238) if barrier.is_solid else (185, 55, 205)
                for u in (-barrier.half_length * 0.55, 0.0, barrier.half_length * 0.55):
                    self.lighting.add_light(
                        barrier.x + barrier.cos_a * u - cam_x,
                        barrier.y + barrier.sin_a * u - cam_y,
                        72,
                        col,
                        intensity=0.62 if barrier.is_solid else 0.38,
                    )

        for bullet in self.bullets:
            if not bullet.alive:
                continue
            b_rad = FRAGMENT_LIGHT_RADIUS if bullet.is_fragment else BULLET_LIGHT_RADIUS
            self.lighting.add_light(bullet.x - cam_x, bullet.y - cam_y, b_rad, bullet.color, intensity=0.95)

        for ebullet in self.enemy_bullets:
            if ebullet.alive:
                if ebullet.bounced_off_mirror:
                    self.lighting.add_light(ebullet.x - cam_x, ebullet.y - cam_y, 70, (255, 68, 155), intensity=0.92)
                else:
                    self.lighting.add_light(ebullet.x - cam_x, ebullet.y - cam_y, 52, (195, 75, 175), intensity=0.68)

        for wave in self.sonic_waves:
            if wave.alive and wave.fade > 0.05:
                self.lighting.add_light(
                    wave.x - cam_x,
                    wave.y - cam_y,
                    wave.span * 1.45,
                    (128, 212, 255),
                    intensity=0.88 * wave.fade,
                )

        for enemy in self.enemies:
            if not enemy.alive:
                continue
            active_n = enemy.rgb.active_count()
            sx = enemy.x - cam_x
            sy = enemy.y - cam_y - (enemy.height_offset if isinstance(enemy, JumperEnemy) else 0.0)
            if enemy.purifying:
                self.lighting.add_light(sx, sy, 145, COLOR_PURE_WHITE, intensity=1.25)
            elif active_n > 0:
                e_col = enemy.rgb.get_color()
                soft_col = tuple(min(255, int(c * 0.65 + 110)) for c in e_col)
                self.lighting.add_light(
                    sx,
                    sy,
                    ENEMY_LIT_LIGHT_RADIUS + 20 + active_n * 18,
                    soft_col,
                    intensity=1.12,
                )
            elif enemy.behavior == "carrier":
                self.lighting.add_light(sx, sy, 112, (255, 218, 86), intensity=1.0)
            elif enemy.behavior == "viral":
                self.lighting.add_light(sx, sy, 104, (148, 245, 228), intensity=0.88)
            elif enemy.behavior == "mini_echo":
                self.lighting.add_light(sx, sy, 74, (155, 175, 235), intensity=0.76)
            elif enemy.behavior == "voice":
                self.lighting.add_light(sx, sy, 98, (192, 152, 248), intensity=0.84)
            elif isinstance(enemy, JumperEnemy):
                if enemy.leap_state in ("prep", "air"):
                    self.lighting.add_light(
                        enemy.leap_target[0] - cam_x,
                        enemy.leap_target[1] - cam_y,
                        JUMPER_SLAM_RADIUS * 1.15,
                        (255, 72, 92),
                        intensity=0.68,
                    )
                if enemy.leap_state == "sonic_prep":
                    self.lighting.add_light(sx, sy, 152, (145, 210, 255), intensity=1.12)
                else:
                    self.lighting.add_light(sx, sy, 128, (192, 156, 248), intensity=0.94)
            else:
                # Fantasma común / zigzag: halo espectral suave para que su pixel art sea siempre nítido
                self.lighting.add_light(sx, sy, 84, (152, 172, 230), intensity=0.76)

        if self.boss is not None and (self.boss.alive or self.boss.dying):
            if self.boss.dying:
                bsx = self.boss.x - cam_x
                bsy = self.boss.y - cam_y
                d_col = (
                    self.boss.death_flash_color
                    if (self.boss.death_flash_timer > 0.0 and self.boss.death_flash_color is not None)
                    else COLOR_PURE_WHITE
                )
                self.lighting.add_light(bsx, bsy, 240, d_col, intensity=1.35)
            elif self.boss.in_illusion_phase:
                for tiger in self.boss.illusion_tigers:
                    tsx = tiger.x - cam_x
                    tsy = tiger.y - cam_y
                    if tiger.active_channel is not None:
                        t_col = tuple(min(255, int(c * 0.65 + 110)) for c in tiger.display_color)
                        self.lighting.add_light(tsx, tsy, 136, t_col, intensity=1.12)
                    else:
                        self.lighting.add_light(tsx, tsy, 108, (186, 140, 242), intensity=0.84)
            else:
                bsx = self.boss.x - cam_x
                bsy = self.boss.y - cam_y
                if self.boss.is_intangible:
                    self.lighting.add_light(bsx, bsy, 165, (190, 95, 245), intensity=0.95)
                elif self.boss.flash_timer > 0.0:
                    self.lighting.add_light(bsx, bsy, 205, COLOR_PURE_WHITE, intensity=1.30)
                elif self.boss.rgb.active_count() > 0:
                    b_col = tuple(min(255, int(c * 0.65 + 110)) for c in self.boss.rgb.get_color())
                    self.lighting.add_light(bsx, bsy, 168, b_col, intensity=1.15)
                else:
                    aura_c = (238, 122, 175) if self.boss.enraged else (188, 148, 242)
                    self.lighting.add_light(bsx, bsy, 152, aura_c, intensity=0.90)

        for puddle in self.puddles:
            if puddle.alive:
                self.lighting.add_light(
                    puddle.x - cam_x,
                    puddle.y - cam_y,
                    puddle.radius * 1.45,
                    (140, 55, 190),
                    intensity=0.45,
                )

        for flare in self.light_flares:
            if flare.alive:
                r = flare.radius * (0.72 + 0.28 * flare.ratio)
                self.lighting.add_light(
                    flare.x - cam_x,
                    flare.y - cam_y,
                    r,
                    flare.color,
                    intensity=flare.intensity * flare.ratio,
                )

        for ff in self.forest.fireflies:
            if ff.brightness < 0.12:
                continue
            fsx = ff.x - cam_x
            fsy = ff.y - cam_y
            if -24 <= fsx <= SCREEN_WIDTH + 24 and -24 <= fsy <= SCREEN_HEIGHT + 24:
                self.lighting.add_light(
                    fsx,
                    fsy,
                    22,
                    (230, 236, 148),
                    intensity=0.16 * ff.brightness,
                )

        tint_scale = 0.72 * (1.0 - flash_ratio * 0.85)
        base_tint = (
            int(NIGHT_TINT_COLOR[0] * (1.0 - surge) + ROUND1_MIDPOINT_TINT[0] * surge),
            int(NIGHT_TINT_COLOR[1] * (1.0 - surge) + ROUND1_MIDPOINT_TINT[1] * surge),
            int(NIGHT_TINT_COLOR[2] * (1.0 - surge) + ROUND1_MIDPOINT_TINT[2] * surge),
        )
        night_tint = (
            int(base_tint[0] * tint_scale),
            int(base_tint[1] * tint_scale),
            int(base_tint[2] * tint_scale),
        )
        self.lighting.apply(self.world_surface, night_tint=night_tint)

    def render(self) -> None:
        in_active_gameplay = (
            self.state == GameState.PLAYING
            or (self.state == GameState.TUTORIAL and not self.tutorial.completed)
        )
        mouse_pos = pygame.mouse.get_pos()
        over_tut_nav = (
            self.state == GameState.TUTORIAL
            and not self.tutorial.completed
            and any(r.collidepoint(mouse_pos) for r in self.ui.get_tutorial_nav_rects().values())
        )
        pygame.mouse.set_visible((not in_active_gameplay) or over_tut_nav)
        sfx_hovered = self.ui.get_sfx_badge_rect().collidepoint(mouse_pos)

        if self.state == GameState.START:
            self.ui.draw_start_screen(
                self.screen,
                self.menu_index,
                self.elapsed_time,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
            pygame.display.flip()
            return

        if self.state == GameState.INSTRUCTIONS:
            back_hovered = self.ui.get_back_button_rect().collidepoint(mouse_pos)
            self.ui.draw_instructions_screen(
                self.screen,
                back_hovered,
                self.elapsed_time,
                from_pause=(self.instructions_return_state == GameState.PAUSED),
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
            pygame.display.flip()
            return

        if self.state == GameState.CONTROLS:
            back_hovered = self.ui.get_back_button_rect().collidepoint(mouse_pos)
            self.ui.draw_controls_screen(
                self.screen,
                back_hovered,
                self.elapsed_time,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
            pygame.display.flip()
            return

        cam_offset = (
            self.camera.render_offset
            if self.state in (GameState.PLAYING, GameState.TUTORIAL)
            else (self.camera.x, self.camera.y)
        )

        # Capa 1: Recorte visible del suelo orgánico pre-renderizado
        self.forest.draw_floor(self.world_surface, cam_offset)

        # Capa 2: Charcos, zonas de peligro del Saltador y Púas del Jefe, zona objetivo del tutorial, sombras
        if self.state == GameState.TUTORIAL or (
            self.state == GameState.PAUSED and self.pause_return_state == GameState.TUTORIAL
        ):
            self.tutorial.draw_world_overlay(self.world_surface, self.sim_time, cam_offset)
        for puddle in self.puddles:
            puddle.draw(self.world_surface, self.sim_time, cam_offset)
        for enemy in self.enemies:
            if isinstance(enemy, JumperEnemy):
                enemy.draw_ground_telegraph(self.world_surface, self.sim_time, cam_offset)
        for zone in self.spike_zones:
            zone.draw_ground(self.world_surface, self.sim_time, cam_offset)
        self.forest.draw_shadows(self.world_surface, cam_offset)
        for pillar in self.pillars:
            pillar.draw_shadow(self.world_surface, cam_offset)

        # Capa 3: Troncos decorativos, espejos prismáticos, barreras, orbes, entidades terrestres y proyectiles
        self.forest.draw_trunks_and_bushes(self.world_surface, cam_offset)
        for pillar in self.pillars:
            pillar.draw(self.world_surface, self.sim_time, cam_offset)
        for barrier in self.barriers:
            barrier.draw(self.world_surface, self.sim_time, cam_offset)
        for orb in self.rainbow_orbs:
            orb.draw(self.world_surface, self.sim_time, cam_offset)

        airborne_jumpers: list[JumperEnemy] = []
        for enemy in self.enemies:
            if isinstance(enemy, JumperEnemy) and enemy.is_airborne:
                airborne_jumpers.append(enemy)
            else:
                enemy.draw(self.world_surface, self.sim_time, cam_offset)

        if self.boss is not None and (self.boss.alive or self.boss.dying):
            self.boss.draw(self.world_surface, self.sim_time, cam_offset)
        self.player.draw(self.world_surface, self.sim_time, cam_offset)
        for bullet in self.bullets:
            bullet.draw(self.world_surface, cam_offset)
        for ebullet in self.enemy_bullets:
            ebullet.draw(self.world_surface, cam_offset)
        for wave in self.sonic_waves:
            wave.draw(self.world_surface, self.sim_time, cam_offset)

        # Saltadores en el aire se dibujan por encima de las entidades terrestres
        for jumper in airborne_jumpers:
            jumper.draw(self.world_surface, self.sim_time, cam_offset)

        # Capa 4: Partículas de combate y destellos RGB
        for sw in self.shockwaves:
            sw.draw(self.world_surface, cam_offset)
        for p in self.particles:
            p.draw(self.world_surface, cam_offset)

        # Capa 5: Copas de los árboles (paralaje 2.5D + transparencia dinámica) y bancos de niebla
        self.forest.draw_canopies_and_fog(self.world_surface, cam_offset)

        # Capa 6: Capa de penumbra (tinte nocturno + luces dinámicas) y luciérnagas ambientales
        self._apply_dynamic_lighting(cam_offset)
        self.forest.draw_fireflies(self.world_surface, cam_offset)

        # Superposiciones nítidas tras la penumbra (ojos brillantes, barras de armadura y estado)
        for enemy in self.enemies:
            enemy.draw_eyes_overlay(self.world_surface, self.sim_time, cam_offset)
        if self.boss is not None and (self.boss.alive or self.boss.dying):
            self.boss.draw_eyes_overlay(self.world_surface, self.ui.font_floating, cam_offset)
        self.player.draw_status_overlay(self.world_surface, self.sim_time, self.ui.font_tiny, cam_offset)

        # Capa 7: Textos flotantes, minimapa limpio, flecha del jefe y HUD
        for ft in self.floating_texts:
            ft.draw(self.world_surface, self.ui.font_floating, cam_offset)

        self.screen.blit(self.world_surface, (0, 0))

        in_tut_view = self.state == GameState.TUTORIAL or (
            self.state == GameState.PAUSED and self.pause_return_state == GameState.TUTORIAL
        )
        if self.state in (GameState.PLAYING, GameState.PAUSED) and not in_tut_view:
            self.ui.draw_boss_offscreen_arrows(self.screen, self.boss, self.camera, self.sim_time)
            self.ui.draw_orb_offscreen_indicators(self.screen, self.rainbow_orbs, self.camera, self.sim_time)
            self.ui.draw_minimap(
                self.screen,
                self.player,
                self.pillars,
                self.enemies,
                self.boss,
                self.camera,
                self.sim_time,
                rainbow_orbs=self.rainbow_orbs,
            )

        if in_tut_view:
            self.ui.draw_tutorial_hud(
                self.screen,
                self.player,
                step_number=self.tutorial.step_number,
                total_steps=TOTAL_TUTORIAL_STEPS,
                step_title=self.tutorial.step_title,
                step_desc=self.tutorial.step_description,
                checklist=self.tutorial.get_checklist_items(),
                show_rgb_guide=self.tutorial.show_rgb_guide,
                show_powerup_legend=self.tutorial.show_powerup_legend,
                step_done_timer=self.tutorial.step_done_timer,
                combo_mult=self.get_combo_multiplier(),
                combo_kills=self.combo_kills,
                elapsed_time=self.sim_time,
                mouse_pos=mouse_pos,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
            if self.state == GameState.TUTORIAL and self.tutorial.completed:
                self.ui.draw_tutorial_complete_screen(
                    self.screen,
                    self.tutorial.completion_menu_index,
                    self.elapsed_time,
                    sfx_enabled=self.sound.enabled,
                    sfx_muted=self.sound.muted,
                    sfx_hovered=sfx_hovered,
                )
        else:
            pause_hovered = (
                self.state == GameState.PLAYING
                and self.ui.get_hud_pause_button_rect().collidepoint(mouse_pos)
            )
            self.ui.draw_hud(
                self.screen,
                self.player,
                self.time_remaining,
                self.round_num,
                self.phase_name,
                self.score,
                ROUND1_TARGET_SCORE,
                self.boss,
                self.sim_time,
                pause_hovered=pause_hovered,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
                combo_kills=self.combo_kills,
                combo_mult=self.get_combo_multiplier(),
                combo_timer=self.combo_timer,
                combo_max_time=COMBO_DECAY_TIME,
            )

        if self.banner_timer > 0.0 and self.state in (GameState.PLAYING, GameState.PAUSED) and not in_tut_view:
            self.ui.draw_phase_banner(
                self.screen,
                self.banner_title,
                self.banner_subtitle,
                self.banner_timer,
                self.banner_duration,
            )

        if self.damage_vignette_timer > 0.0:
            self.ui.draw_damage_vignette(
                self.screen,
                self.damage_vignette_timer,
                DAMAGE_VIGNETTE_DURATION,
            )

        if (self.state == GameState.PLAYING or (self.state == GameState.TUTORIAL and not self.tutorial.completed)) and not over_tut_nav:
            cross_col = self.player.rainbow_color(self.sim_time) if self.player.is_rainbow else self.player.selected_color
            self.ui.draw_crosshair(
                self.screen,
                mouse_pos,
                cross_col,
                self.sim_time,
                overheated=self.player.is_overheated,
            )
        elif self.state == GameState.PAUSED:
            self.ui.draw_pause_screen(
                self.screen,
                self.pause_index,
                self.phase_name,
                self.time_remaining,
                self.elapsed_time,
                score=self.score,
                round_num=self.round_num,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
        elif self.state == GameState.VICTORY:
            self.ui.draw_end_screen(
                self.screen,
                victory=True,
                time_remaining=self.time_remaining,
                reason=self.victory_reason,
                phase_name=self.phase_name,
                purified_count=self.purified_count,
                player_hp=self.player.hp,
                elapsed_time=self.elapsed_time,
                score=self.score,
                max_combo_mult=self.max_combo_mult,
                max_combo_kills=self.max_combo_kills,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )
        elif self.state == GameState.DEFEAT:
            self.ui.draw_end_screen(
                self.screen,
                victory=False,
                time_remaining=self.time_remaining,
                reason=self.defeat_reason,
                phase_name=self.phase_name,
                purified_count=self.purified_count,
                player_hp=self.player.hp,
                elapsed_time=self.elapsed_time,
                score=self.score,
                max_combo_mult=self.max_combo_mult,
                max_combo_kills=self.max_combo_kills,
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )

        pygame.display.flip()

    async def run_async(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, MAX_DT)
            self.handle_events()
            self.update(dt)
            self.render()
            await asyncio.sleep(0)
        if not IS_WEB:
            pygame.quit()

    def run(self) -> None:
        asyncio.run(self.run_async())
