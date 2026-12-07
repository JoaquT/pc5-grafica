"""Motor principal del juego: bucle, cámara 2D, fases, colisiones, audio y renderizado."""

from __future__ import annotations

import math
import random
import pygame

from game.camera import Camera
from game.effects import FloatingText, LightFlare, LightingSystem, Particle, Shockwave, spawn_burst
from game.entities import Boss, Bullet, Enemy, Player, PrismPillar, RumorPuddle
from game.forest import ForestEnvironment
from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    ARENA_WHITE_FLASH_DURATION,
    AUDIO_MASTER_VOLUME,
    BOSS_CRIT_HITSTOP,
    BOSS_ILLUSION_PHASE_NAME,
    BOSS_PHASE_NAME,
    BULLET_LIGHT_RADIUS,
    CHANNEL_COLORS,
    CHANNEL_ORDER,
    COLOR_DANGER,
    COLOR_PURE_WHITE,
    COLOR_VICTORY,
    COLOR_WARNING,
    DAMAGE_VIGNETTE_DURATION,
    ENEMY_LIT_LIGHT_RADIUS,
    ENEMY_RADIUS,
    FPS,
    FRAGMENT_BULLET_SPEED,
    FRAGMENT_LIGHT_RADIUS,
    FRAGMENT_MAX_DISTANCE,
    MAX_ACTIVE_PUDDLES,
    MAX_DT,
    MAX_GAME_TIME,
    NIGHT_TINT_COLOR,
    PILLAR_LIGHT_RADIUS,
    PLAYER_FLASHLIGHT_HALF_ANGLE,
    PLAYER_FLASHLIGHT_LENGTH,
    PLAYER_LIGHT_RADIUS,
    PRISM_KILL_ENERGY_REFUND,
    PRISM_PILLAR_RADIUS,
    PUDDLE_PLAYER_SLOW_FACTOR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SPAWN_OFFSCREEN_MAX,
    SPAWN_OFFSCREEN_MIN,
    WAVE_1_COUNT,
    WAVE_1_ENEMY_SPEED,
    WAVE_1_INITIAL_SPAWN,
    WAVE_1_NAME,
    WAVE_1_SPAWN_INTERVAL,
    WAVE_2_COUNT,
    WAVE_2_ENEMY_SPEED,
    WAVE_2_INITIAL_SPAWN,
    WAVE_2_NAME,
    WAVE_2_RANGED_SPEED,
    WAVE_2_SPAWN_INTERVAL,
    WAVE_2_ZIGZAG_SPEED,
    WHITE_EXPLOSION_LIGHT_RADIUS,
    WINDOW_TITLE,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    YELLOW_FLASH_DURATION,
    YELLOW_FLASH_RADIUS,
    GameState,
)
from game.sound import SoundManager, pre_init_audio
from game.ui import MAIN_MENU_OPTIONS, PAUSE_MENU_OPTIONS, UIRenderer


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
        flags = pygame.HIDDEN if headless else 0
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
        pygame.display.set_caption(WINDOW_TITLE)
        self.clock = pygame.time.Clock()
        self.ui = UIRenderer()
        self.sound = SoundManager(master_volume=AUDIO_MASTER_VOLUME)

        # Superficies del tamaño estricto del viewport (960x640) para mantener 60 FPS
        self.world_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.lighting = LightingSystem(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.camera = Camera()
        self.pillars: list[PrismPillar] = self._build_prism_pillars()
        self.forest = ForestEnvironment()

        self.running = True
        self.state = GameState.START
        self.instructions_return_state = GameState.START
        self.elapsed_time = 0.0
        self.sim_time = 0.0
        self.menu_index = 0
        self.pause_index = 0

        self.player = Player(WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5)
        self.camera.center_on(self.player.x, self.player.y)
        self.forest.generate(self.pillars, (self.player.x, self.player.y))
        self.bullets: list[Bullet] = []
        self.enemy_bullets: list[Bullet] = []
        self.enemies: list[Enemy] = []
        self.puddles: list[RumorPuddle] = []
        self.boss: Boss | None = None
        self.particles: list[Particle] = []
        self.shockwaves: list[Shockwave] = []
        self.floating_texts: list[FloatingText] = []
        self.light_flares: list[LightFlare] = []

        self.time_remaining = MAX_GAME_TIME
        self.phase = 1
        self.phase_name = WAVE_1_NAME
        self.spawn_queue: list[tuple[float, str]] = []
        self.spawn_timer = 0.0
        self.purified_count = 0
        self.defeat_reason = ""
        self.victory_reason = ""
        self.victory_delay_timer = 0.0
        self.victory_pending = False

        self.hitstop_timer = 0.0
        self.arena_flash_timer = 0.0
        self.damage_vignette_timer = 0.0
        self.banner_title = ""
        self.banner_subtitle = ""
        self.banner_timer = 0.0
        self.banner_duration = 2.1

        # Música ambiental del menú y bosque (silenciosa si aún no existen archivos)
        self.sound.play_music("bosque")

    def _build_prism_pillars(self) -> list[PrismPillar]:
        """Distribuye 6 pilares prismáticos equilibrados por el mapa de 1800x1200."""
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        return [
            PrismPillar(cx - 320.0, cy - 235.0, radius=PRISM_PILLAR_RADIUS, rotation=-math.pi / 2.0),
            PrismPillar(cx + 320.0, cy - 235.0, radius=PRISM_PILLAR_RADIUS, rotation=math.radians(-30)),
            PrismPillar(cx - 320.0, cy + 235.0, radius=PRISM_PILLAR_RADIUS, rotation=math.radians(150)),
            PrismPillar(cx + 320.0, cy + 235.0, radius=PRISM_PILLAR_RADIUS, rotation=math.radians(30)),
            PrismPillar(cx - 590.0, cy, radius=PRISM_PILLAR_RADIUS, rotation=math.pi),
            PrismPillar(cx + 590.0, cy, radius=PRISM_PILLAR_RADIUS, rotation=0.0),
        ]

    def start_new_game(self) -> None:
        self.state = GameState.PLAYING
        self.instructions_return_state = GameState.START
        self.player = Player(WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5)
        self.camera.center_on(self.player.x, self.player.y)
        self.pillars = self._build_prism_pillars()
        self.forest.generate(self.pillars, (self.player.x, self.player.y))
        self.bullets.clear()
        self.enemy_bullets.clear()
        self.enemies.clear()
        self.puddles.clear()
        self.boss = None
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self.light_flares.clear()

        self.time_remaining = MAX_GAME_TIME
        self.sim_time = 0.0
        self.pause_index = 0
        self.purified_count = 0
        self.defeat_reason = ""
        self.victory_reason = ""
        self.victory_pending = False
        self.victory_delay_timer = 0.0
        self.hitstop_timer = 0.0
        self.arena_flash_timer = 0.0
        self.damage_vignette_timer = 0.0

        self.sound.set_music_pause(False)
        self.sound.play_music("bosque")
        self._start_phase(1)

    def _trigger_shake(self, duration: float, intensity: float) -> None:
        self.camera.trigger_shake(duration, intensity)

    def _show_banner(self, title: str, subtitle: str, duration: float = 2.2) -> None:
        self.banner_title = title
        self.banner_subtitle = subtitle
        self.banner_duration = duration
        self.banner_timer = duration

    def _is_clear_of_obstacles(self, x: float, y: float, radius: float) -> bool:
        for pillar in self.pillars:
            if math.hypot(x - pillar.x, y - pillar.y) < pillar.radius + radius + 18.0:
                return False
        return self.forest.is_clear_of_trees(x, y, radius, extra_pad=16.0)

    def _spawn_pos_outside_camera(self, min_dist_from_player: float = 310.0) -> tuple[float, float]:
        """Elige un punto justo fuera del rectángulo visible de la cámara dentro del mapa."""
        pad = ENEMY_RADIUS + 18.0
        vis = self.camera.visible_world_rect()
        vis_padded = vis.inflate(24, 24)

        sides = ["top", "bottom", "left", "right"]
        for _ in range(32):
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
            if not self._is_clear_of_obstacles(x, y, ENEMY_RADIUS):
                continue
            return x, y

        # Respaldo: anillo a distancia media alrededor del jugador dentro del mundo
        for _ in range(20):
            ang = random.uniform(0.0, math.tau)
            dist = random.uniform(460.0, 580.0)
            x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, self.player.x + math.cos(ang) * dist))
            y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, self.player.y + math.sin(ang) * dist))
            if not vis.collidepoint(int(x), int(y)) and self._is_clear_of_obstacles(x, y, ENEMY_RADIUS):
                return x, y
        return max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, self.player.x + 480.0)), self.player.y

    def _spawn_enemy(self, speed: float, behavior: str) -> None:
        sx, sy = self._spawn_pos_outside_camera()
        enemy = Enemy(sx, sy, speed=speed, behavior=behavior)
        self.enemies.append(enemy)
        self.shockwaves.append(Shockwave(sx, sy, 4, 34, (120, 128, 165), lifetime=0.35, width=2))

    def _heal_between_waves(self) -> None:
        if self.player.heal(1):
            self.sound.play("wave_heal")
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 8, 60, COLOR_VICTORY, lifetime=0.40, width=3)
            )
            spawn_burst(
                self.particles,
                self.player.x,
                self.player.y,
                [COLOR_VICTORY, COLOR_PURE_WHITE],
                count=14,
                speed_range=(60.0, 175.0),
                radius_range=(2.0, 4.2),
                lifetime_range=(0.24, 0.50),
            )
            self.floating_texts.append(
                FloatingText(self.player.x, self.player.y - 30, "+1 VIDA", COLOR_VICTORY, lifetime=1.05)
            )

    def _start_phase(self, phase: int) -> None:
        self.phase = phase
        self.spawn_queue.clear()

        if phase == 1:
            self.phase_name = WAVE_1_NAME
            self._show_banner(
                WAVE_1_NAME,
                "Ilumina a las sombras con los tres colores",
            )
            self.spawn_queue = [(WAVE_1_ENEMY_SPEED, "chase") for _ in range(WAVE_1_COUNT)]
            self.spawn_timer = WAVE_1_SPAWN_INTERVAL
            for _ in range(min(WAVE_1_INITIAL_SPAWN, len(self.spawn_queue))):
                speed, beh = self.spawn_queue.pop(0)
                self._spawn_enemy(speed, beh)

        elif phase == 2:
            self.phase_name = WAVE_2_NAME
            self._show_banner(
                WAVE_2_NAME,
                "Llegan las Voces. Esquiva sus disparos y charcos.",
            )
            queue: list[tuple[float, str]] = []
            for i in range(WAVE_2_COUNT):
                mod = i % 3
                if mod == 0:
                    queue.append((WAVE_2_RANGED_SPEED, "voice"))
                elif mod == 1:
                    queue.append((WAVE_2_ZIGZAG_SPEED, "zigzag"))
                else:
                    queue.append((WAVE_2_ENEMY_SPEED, "chase"))
            self.spawn_queue = queue
            self.spawn_timer = WAVE_2_SPAWN_INTERVAL
            for _ in range(min(WAVE_2_INITIAL_SPAWN, len(self.spawn_queue))):
                speed, beh = self.spawn_queue.pop(0)
                self._spawn_enemy(speed, beh)

        elif phase == 3:
            self.phase_name = BOSS_PHASE_NAME
            self._show_banner(
                BOSS_PHASE_NAME,
                "Sigue el orden de colores sobre el Tigre para herirlo.",
                duration=2.8,
            )
            # Aparecer cerca del horizonte del jugador hacia el interior del mapa
            cx = WORLD_WIDTH * 0.5
            cy = WORLD_HEIGHT * 0.5
            to_center_ang = math.atan2(cy - self.player.y, cx - self.player.x)
            if math.hypot(cx - self.player.x, cy - self.player.y) < 90.0:
                to_center_ang = -math.pi * 0.5
            bx = max(ARENA_LEFT + 100.0, min(ARENA_RIGHT - 100.0, self.player.x + math.cos(to_center_ang) * 340.0))
            by = max(ARENA_TOP + 100.0, min(ARENA_BOTTOM - 100.0, self.player.y + math.sin(to_center_ang) * 260.0))
            if not self._is_clear_of_obstacles(bx, by, 48.0):
                bx, by = cx, cy - 110.0
            self.boss = Boss(bx, by)
            self.shockwaves.append(Shockwave(bx, by, 14, 135, (185, 65, 220), lifetime=0.55, width=5, fill_alpha=70))
            self._trigger_shake(0.32, 7.0)
            self.sound.play("boss_roar")
            self.sound.play_music("jefe", fade_ms=500)

    def _enemies_remaining_for_hud(self) -> int | None:
        if self.phase in (1, 2):
            active = sum(1 for e in self.enemies if e.alive and not e.purifying)
            return active + len(self.spawn_queue)
        return None

    def _pause_game(self) -> None:
        if self.state == GameState.PLAYING and not self.victory_pending:
            self.state = GameState.PAUSED
            self.pause_index = 0
            self.sound.set_music_pause(True)

    def _resume_game(self, from_mouse: bool = False) -> None:
        if self.state == GameState.PAUSED:
            self.state = GameState.PLAYING
            self.sound.set_music_pause(False)

    def _return_to_main_menu(self) -> None:
        self.state = GameState.START
        self.instructions_return_state = GameState.START
        self.menu_index = 0
        self.sound.set_music_pause(False)
        self.sound.play_music("bosque", fade_ms=600)

    def _activate_main_menu_option(self, index: int, from_mouse: bool = False) -> None:
        if index == 0:
            self.start_new_game()
        elif index == 1:
            self.instructions_return_state = GameState.START
            self.state = GameState.INSTRUCTIONS
        elif index == 2:
            self.state = GameState.CONTROLS

    def _activate_pause_menu_option(self, index: int, from_mouse: bool = False) -> None:
        if index == 0:
            self._resume_game(from_mouse=from_mouse)
        elif index == 1:
            self.instructions_return_state = GameState.PAUSED
            self.state = GameState.INSTRUCTIONS
        elif index == 2:
            self.start_new_game()
        elif index == 3:
            self._return_to_main_menu()

    def _spawn_puddle(self, x: float, y: float) -> None:
        self.puddles.append(RumorPuddle(x, y))
        if len(self.puddles) > MAX_ACTIVE_PUDDLES:
            self.puddles.pop(0)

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

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    self.sound.toggle_mute()
                    continue

                if self.state == GameState.START:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.menu_index = (self.menu_index - 1) % len(MAIN_MENU_OPTIONS)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.menu_index = (self.menu_index + 1) % len(MAIN_MENU_OPTIONS)
                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self._activate_main_menu_option(self.menu_index)
                    elif event.key == pygame.K_ESCAPE:
                        self.running = False

                elif self.state == GameState.INSTRUCTIONS:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_SPACE):
                        self.state = self.instructions_return_state

                elif self.state == GameState.CONTROLS:
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_SPACE):
                        self.state = GameState.START

                elif self.state == GameState.PLAYING:
                    if event.key in (pygame.K_1, pygame.K_KP1):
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
                        self.start_new_game()

                elif self.state in (GameState.VICTORY, GameState.DEFEAT):
                    if event.key == pygame.K_r:
                        self.start_new_game()
                    elif event.key == pygame.K_ESCAPE:
                        self._return_to_main_menu()

            elif event.type == pygame.MOUSEWHEEL and self.state == GameState.PLAYING:
                if event.y > 0:
                    if self.player.cycle_channel(-1):
                        self.sound.play("color_switch")
                elif event.y < 0:
                    if self.player.cycle_channel(1):
                        self.sound.play("color_switch")

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.ui.get_sfx_badge_rect().collidepoint(event.pos):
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

                elif self.state == GameState.PLAYING and not self.victory_pending:
                    if self.ui.get_hud_pause_button_rect().collidepoint(event.pos):
                        self._pause_game()
                    else:
                        # Asegurar ángulo exacto en coordenadas del mundo al disparar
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

        if self.state != GameState.PLAYING:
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

        if self.victory_pending:
            self.camera.update(dt, self.player.x, self.player.y)
            self.victory_delay_timer -= dt
            if self.victory_delay_timer <= 0.0:
                self.state = GameState.VICTORY
                self.sound.stop_music(fade_ms=400)
                self.sound.play("victory")
            return

        self.time_remaining = max(0.0, self.time_remaining - dt)
        if self.time_remaining <= 0.0:
            self.defeat_reason = "Se acabó el tiempo. Las sombras dominaron el bosque."
            self.state = GameState.DEFEAT
            self.sound.stop_music(fade_ms=400)
            self.sound.play("defeat")
            return

        for puddle in self.puddles:
            puddle.update(dt)
        self.puddles = [pd for pd in self.puddles if pd.alive]

        on_puddle = (
            not self.player.is_dashing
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
        )

        # Seguimiento suave de cámara con lerp y screen shake
        self.camera.update(dt, self.player.x, self.player.y)

        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0.0:
                speed, beh = self.spawn_queue.pop(0)
                self._spawn_enemy(speed, beh)
                self.spawn_timer = WAVE_1_SPAWN_INTERVAL if self.phase == 1 else WAVE_2_SPAWN_INTERVAL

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
            if just_exploded:
                self._on_enemy_explosion(enemy)

        if self.boss is not None and self.boss.alive:
            new_projectiles, illusion_broken, illusion_swapped = self.boss.update(
                dt,
                self.player,
                self.pillars,
                trees=self.forest.interior_trees,
            )
            if new_projectiles:
                self.enemy_bullets.extend(new_projectiles)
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
        self.enemies = [e for e in self.enemies if e.alive]

        if self.player.hp <= 0:
            self.defeat_reason = "Te quedaste sin vidas."
            self.state = GameState.DEFEAT
            self.sound.stop_music(fade_ms=400)
            self.sound.play("defeat")
            return

        if self.phase == 1 and not self.spawn_queue and not self.enemies:
            self._heal_between_waves()
            self._start_phase(2)
        elif self.phase == 2 and not self.spawn_queue and not self.enemies:
            self._heal_between_waves()
            self._start_phase(3)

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

    def _on_enemy_explosion(self, enemy: Enemy) -> None:
        self.sound.play("rgb_explosion")
        # Recompensa por precisión: reembolsa ~28% de energía si el prisma no está sobrecalentado
        self.player.refund_energy(PRISM_KILL_ENERGY_REFUND)

        if enemy.behavior == "voice":
            self._spawn_puddle(enemy.x, enemy.y)

        self.shockwaves.append(
            Shockwave(enemy.x, enemy.y, 10, 68, COLOR_PURE_WHITE, lifetime=0.34, width=4, fill_alpha=130)
        )
        self.light_flares.append(
            LightFlare(enemy.x, enemy.y, WHITE_EXPLOSION_LIGHT_RADIUS, COLOR_PURE_WHITE, 0.48, intensity=1.25)
        )
        self.arena_flash_timer = max(self.arena_flash_timer, ARENA_WHITE_FLASH_DURATION)

        spawn_burst(
            self.particles,
            enemy.x,
            enemy.y,
            [
                COLOR_PURE_WHITE,
                COLOR_PURE_WHITE,
                CHANNEL_COLORS["r"],
                CHANNEL_COLORS["g"],
                CHANNEL_COLORS["b"],
            ],
            count=24,
            speed_range=(95.0, 290.0),
            radius_range=(2.5, 6.0),
            lifetime_range=(0.25, 0.58),
        )
        self._trigger_shake(0.11, 3.4)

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
            count=42 if boss.alive else 85,
            speed_range=(120.0, 380.0),
            radius_range=(3.0, 7.5),
            lifetime_range=(0.35, 0.85),
        )
        self._trigger_shake(0.24 if boss.alive else 0.45, 7.5 if boss.alive else 11.0)

        if not boss.alive:
            self.sound.play("boss_crit")
            self.sound.stop_music(fade_ms=400)
            self.enemy_bullets.clear()
            self.victory_pending = True
            self.victory_delay_timer = 0.85
            self.victory_reason = "Disipaste al Tigre de Sombras a tiempo."
            self.floating_texts.append(
                FloatingText(boss.x, boss.y - boss.radius - 10, "¡PURIFICADO!", COLOR_VICTORY, lifetime=1.2)
            )
            return

        if entered_illusion:
            self.sound.play("boss_roar")
            self.enemy_bullets.clear()
            self.phase_name = BOSS_ILLUSION_PHASE_NAME
            self._show_banner(
                "Los 3 Tigres",
                "Tiñe cada tigre con un color distinto para romper la ilusión.",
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
        self.phase_name = BOSS_PHASE_NAME

        # Limpieza justa al romper la ilusión: proyectiles enemigos y charcos cercanos al jugador
        self.enemy_bullets.clear()
        safe_puddle_radius = 280.0
        kept_puddles: list[RumorPuddle] = []
        for pd in self.puddles:
            dist = math.hypot(pd.x - self.player.x, pd.y - self.player.y)
            if dist > safe_puddle_radius + pd.radius:
                pd.lifetime = min(pd.lifetime, 1.2)
                kept_puddles.append(pd)
        self.puddles = kept_puddles

        if not boss.alive:
            self.sound.stop_music(fade_ms=400)
            self.victory_pending = True
            self.victory_delay_timer = 0.85
            self.victory_reason = "Rompiste la ilusión y venciste al Tigre de Sombras."
            self.floating_texts.append(
                FloatingText(boss.x, boss.y - boss.radius - 12, "¡ILUSIÓN ROTA!", COLOR_VICTORY, lifetime=1.25)
            )
        else:
            self.sound.play("boss_roar", volume_scale=0.82)
            self.floating_texts.append(
                FloatingText(boss.x, boss.y - boss.radius - 14, "¡ILUSIÓN ROTA!", (255, 240, 120), lifetime=1.2)
            )
            self._show_banner(
                "¡Ilusión rota!",
                "El Tigre regresa furioso. ¡Acaba con él!",
                duration=2.4,
            )

    def _damage_player(self) -> None:
        if self.player.take_damage():
            self.sound.play("player_damage")
            self.damage_vignette_timer = DAMAGE_VIGNETTE_DURATION
            self._trigger_shake(0.22, 6.5)
            self.shockwaves.append(
                Shockwave(self.player.x, self.player.y, 8, 52, COLOR_DANGER, lifetime=0.3, width=3)
            )
            spawn_burst(
                self.particles,
                self.player.x,
                self.player.y,
                [COLOR_DANGER, (255, 160, 175), COLOR_PURE_WHITE],
                count=16,
                speed_range=(80.0, 220.0),
            )
            self.floating_texts.append(
                FloatingText(self.player.x, self.player.y - 26, "-1 VIDA", COLOR_DANGER, lifetime=0.85)
            )

    def _handle_collisions(self) -> None:
        for pillar in self.pillars:
            for ebullet in self.enemy_bullets:
                if not ebullet.alive:
                    continue
                hit, _ = pillar.handle_bullet(ebullet)
                if hit:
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

        # Colisiones de proyectiles contra troncos de árboles (bloquean el paso)
        for tree in self.forest.interior_trees:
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
                    spawn_burst(
                        self.particles,
                        ebullet.x,
                        ebullet.y,
                        [(72, 48, 34), (175, 85, 215)],
                        count=6,
                        speed_range=(45.0, 130.0),
                        radius_range=(1.8, 3.4),
                        lifetime_range=(0.14, 0.28),
                    )

            for bullet in self.bullets:
                if not bullet.alive:
                    continue
                if abs(bullet.x - tree.x) > tr_pad or abs(bullet.y - tree.y) > tr_pad:
                    continue
                if tree.hits_bullet(bullet):
                    bullet.alive = False
                    spawn_burst(
                        self.particles,
                        bullet.x,
                        bullet.y,
                        [bullet.color, (78, 54, 36)],
                        count=6,
                        speed_range=(45.0, 135.0),
                        radius_range=(1.8, 3.5),
                        lifetime_range=(0.12, 0.26),
                    )

        for bullet in self.bullets:
            if not bullet.alive or bullet.channel is None:
                continue

            for enemy in self.enemies:
                if not bullet.alive:
                    break
                if not enemy.alive or enemy.purifying or id(enemy) in bullet.hit_targets:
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
                            if bullet.is_fragment:
                                self.floating_texts.append(
                                    FloatingText(enemy.x, enemy.y - 26, "¡CADENA!", COLOR_PURE_WHITE, lifetime=0.95)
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
                        if result == "wrong_order":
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
                                self._on_boss_rgb_hit(self.boss, entered_illusion=(result == "entered_illusion"))

        for enemy in self.enemies:
            if not enemy.alive or enemy.purifying:
                continue
            dist = math.hypot(enemy.x - self.player.x, enemy.y - self.player.y)
            if dist < enemy.radius + self.player.radius - 3:
                self._damage_player()

        if self.boss is not None and self.boss.alive:
            if self.boss.in_illusion_phase:
                if not self.boss.illusion_converging:
                    for tiger in self.boss.illusion_tigers:
                        dist = math.hypot(tiger.x - self.player.x, tiger.y - self.player.y)
                        if dist < tiger.radius + self.player.radius - 4:
                            self._damage_player()
            else:
                if not self.boss.is_reorganizing:
                    dist = math.hypot(self.boss.x - self.player.x, self.boss.y - self.player.y)
                    if dist < self.boss.radius + self.player.radius - 5:
                        self._damage_player()

        for ebullet in self.enemy_bullets:
            if not ebullet.alive:
                continue
            if _bullet_hits_circle(ebullet, self.player.x, self.player.y, self.player.radius - 2):
                ebullet.alive = False
                if ebullet.leaves_puddle:
                    self._spawn_puddle(ebullet.x, ebullet.y)
                self._damage_player()

    def _apply_dynamic_lighting(self, cam_offset: tuple[float, float]) -> None:
        """Capa 6: Penumbra nocturna (tinte azul profundo) + aura, cono, balas, monolitos y luciérnagas."""
        cam_x, cam_y = cam_offset
        flash_ratio = min(1.0, self.arena_flash_timer / max(0.01, ARENA_WHITE_FLASH_DURATION))
        base_ambient = (
            min(255, int(NIGHT_TINT_COLOR[0] * 5.5 + 32)),
            min(255, int(NIGHT_TINT_COLOR[1] * 5.5 + 32)),
            min(255, int(NIGHT_TINT_COLOR[2] * 5.5 + 32)),
        )
        ambient = tuple(
            min(255, int(base_ambient[i] + (215 - base_ambient[i]) * flash_ratio * 0.85))
            for i in range(3)
        )
        self.lighting.begin_frame(ambient)

        # Aura circular corta alrededor del jugador + cono de linterna hacia el mouse
        p_col = self.player.selected_color
        player_light_col = (
            min(255, int(205 + p_col[0] * 0.20)),
            min(255, int(205 + p_col[1] * 0.20)),
            min(255, int(205 + p_col[2] * 0.20)),
        )
        psx = self.player.x - cam_x
        psy = self.player.y - cam_y
        self.lighting.add_light(psx, psy, PLAYER_LIGHT_RADIUS, player_light_col, intensity=0.92)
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
                self.lighting.add_light(sx, sy, PILLAR_LIGHT_RADIUS, (96, 198, 194), intensity=0.60)

        for bullet in self.bullets:
            if not bullet.alive:
                continue
            b_rad = FRAGMENT_LIGHT_RADIUS if bullet.is_fragment else BULLET_LIGHT_RADIUS
            self.lighting.add_light(bullet.x - cam_x, bullet.y - cam_y, b_rad, bullet.color, intensity=0.95)

        for ebullet in self.enemy_bullets:
            if ebullet.alive:
                self.lighting.add_light(ebullet.x - cam_x, ebullet.y - cam_y, 52, (195, 75, 175), intensity=0.68)

        for enemy in self.enemies:
            if not enemy.alive:
                continue
            active_n = enemy.rgb.active_count()
            sx = enemy.x - cam_x
            sy = enemy.y - cam_y
            if enemy.purifying:
                self.lighting.add_light(sx, sy, 130, COLOR_PURE_WHITE, intensity=1.2)
            elif active_n > 0:
                e_col = enemy.rgb.get_color()
                soft_col = tuple(min(255, int(c * 0.72 + 75)) for c in e_col)
                self.lighting.add_light(sx, sy, ENEMY_LIT_LIGHT_RADIUS + active_n * 16, soft_col, intensity=0.95)

        if self.boss is not None and self.boss.alive:
            if self.boss.in_illusion_phase:
                for tiger in self.boss.illusion_tigers:
                    tsx = tiger.x - cam_x
                    tsy = tiger.y - cam_y
                    if tiger.active_channel is not None:
                        t_col = tuple(min(255, int(c * 0.75 + 75)) for c in tiger.display_color)
                        self.lighting.add_light(tsx, tsy, 118, t_col, intensity=1.0)
                    else:
                        self.lighting.add_light(tsx, tsy, 76, (150, 70, 195), intensity=0.55)
            else:
                bsx = self.boss.x - cam_x
                bsy = self.boss.y - cam_y
                if self.boss.flash_timer > 0.0:
                    self.lighting.add_light(bsx, bsy, 190, COLOR_PURE_WHITE, intensity=1.25)
                elif self.boss.rgb.active_count() > 0:
                    b_col = tuple(min(255, int(c * 0.75 + 75)) for c in self.boss.rgb.get_color())
                    self.lighting.add_light(bsx, bsy, 145, b_col, intensity=1.0)
                else:
                    aura_c = (210, 65, 130) if self.boss.enraged else (140, 60, 180)
                    self.lighting.add_light(bsx, bsy, 105, aura_c, intensity=0.62)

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

        # Halos muy tenues de luciérnagas visibles dentro del viewport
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
        night_tint = (
            int(NIGHT_TINT_COLOR[0] * tint_scale),
            int(NIGHT_TINT_COLOR[1] * tint_scale),
            int(NIGHT_TINT_COLOR[2] * tint_scale),
        )
        self.lighting.apply(self.world_surface, night_tint=night_tint)

    def render(self) -> None:
        pygame.mouse.set_visible(self.state != GameState.PLAYING)
        mouse_pos = pygame.mouse.get_pos()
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

        cam_offset = self.camera.render_offset if self.state == GameState.PLAYING else (self.camera.x, self.camera.y)

        # Capa 1: Recorte visible del suelo orgánico pre-renderizado
        self.forest.draw_floor(self.world_surface, cam_offset)

        # Capa 2: Charcos de rumor y sombras proyectadas en el suelo
        for puddle in self.puddles:
            puddle.draw(self.world_surface, self.sim_time, cam_offset)
        self.forest.draw_shadows(self.world_surface, cam_offset)
        for pillar in self.pillars:
            pillar.draw_shadow(self.world_surface, cam_offset)

        # Capa 3: Troncos de árboles, monolitos prismáticos, jugador, enemigos, jefe y proyectiles
        self.forest.draw_trunks_and_bushes(self.world_surface, cam_offset)
        for pillar in self.pillars:
            pillar.draw(self.world_surface, self.sim_time, cam_offset)
        for enemy in self.enemies:
            enemy.draw(self.world_surface, self.sim_time, cam_offset)
        if self.boss is not None and self.boss.alive:
            self.boss.draw(self.world_surface, self.sim_time, cam_offset)
        self.player.draw(self.world_surface, self.sim_time, cam_offset)
        for bullet in self.bullets:
            bullet.draw(self.world_surface, cam_offset)
        for ebullet in self.enemy_bullets:
            ebullet.draw(self.world_surface, cam_offset)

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

        # Superposiciones nítidas tras la penumbra (ojos brillantes y micro-barras de estado)
        for enemy in self.enemies:
            enemy.draw_eyes_overlay(self.world_surface, self.sim_time, cam_offset)
        if self.boss is not None and self.boss.alive:
            self.boss.draw_eyes_overlay(self.world_surface, self.ui.font_floating, cam_offset)
        self.player.draw_status_overlay(self.world_surface, self.sim_time, self.ui.font_tiny, cam_offset)

        # Capa 7: Textos flotantes, minimapa limpio, flecha del jefe y HUD
        for ft in self.floating_texts:
            ft.draw(self.world_surface, self.ui.font_floating, cam_offset)

        self.screen.blit(self.world_surface, (0, 0))

        # Flechas de jefe fuera de pantalla y minimapa
        if self.state in (GameState.PLAYING, GameState.PAUSED):
            self.ui.draw_boss_offscreen_arrows(self.screen, self.boss, self.camera, self.sim_time)
            self.ui.draw_minimap(
                self.screen,
                self.player,
                self.pillars,
                self.enemies,
                self.boss,
                self.camera,
                self.sim_time,
            )

        pause_hovered = (
            self.state == GameState.PLAYING
            and self.ui.get_hud_pause_button_rect().collidepoint(mouse_pos)
        )
        self.ui.draw_hud(
            self.screen,
            self.player,
            self.time_remaining,
            self.phase_name,
            self._enemies_remaining_for_hud(),
            self.boss,
            self.sim_time,
            pause_hovered=pause_hovered,
            sfx_enabled=self.sound.enabled,
            sfx_muted=self.sound.muted,
            sfx_hovered=sfx_hovered,
        )

        if self.banner_timer > 0.0 and self.state in (GameState.PLAYING, GameState.PAUSED):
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

        if self.state == GameState.PLAYING:
            self.ui.draw_crosshair(
                self.screen,
                mouse_pos,
                self.player.selected_color,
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
                sfx_enabled=self.sound.enabled,
                sfx_muted=self.sound.muted,
                sfx_hovered=sfx_hovered,
            )

        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, MAX_DT)
            self.handle_events()
            self.update(dt)
            self.render()
        pygame.quit()
