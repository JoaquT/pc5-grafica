"""Entidades de la arena: canales RGB, jugador, proyectiles, pilares, enemigos y jefe."""

from __future__ import annotations

import colorsys
import math
import random
from collections import deque
from typing import TYPE_CHECKING
import pygame

if TYPE_CHECKING:
    from game.forest import Tree

from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    BLUE_BULLET_MAX_PIERCES,
    BLUE_BULLET_WALL_BOUNCES,
    BOSS_BASE_SHOOT_COOLDOWN,
    BOSS_BASE_SPEED,
    BOSS_BULLET_RADIUS,
    BOSS_BULLET_SPEED,
    BOSS_BURST_BULLET_SPEED,
    BOSS_BURST_COUNT_BASE,
    BOSS_DEATH_DURATION,
    BOSS_ENRAGE_BREATHER_DURATION,
    BOSS_ENRAGED_SPEED_BONUS,
    BOSS_FLASH_DURATION,
    BOSS_ILLUSION_PHASE1_HP,
    BOSS_ILLUSION_PHASE2_HP,
    BOSS_INTANGIBLE_DASH_DURATION,
    BOSS_INTANGIBLE_DASH_SPEED,
    BOSS_INTANGIBLE_DASH_TELEGRAPH,
    BOSS_INTANGIBLE_DURATION,
    BOSS_INTANGIBLE_INTERVAL,
    BOSS_MAX_HP,
    BOSS_MIN_SHOOT_COOLDOWN,
    BOSS_PUNISH_FAN_SPEED,
    BOSS_RADIUS,
    BOSS_RED_KNOCKBACK_IMPULSE,
    BOSS_RGB_CHANNEL_DURATION,
    BOSS_SPEED_PER_MISSING_HP,
    BOSS_SPIKE_ACTIVE_DURATION,
    BOSS_SPIKE_COOLDOWN,
    BOSS_SPIKE_COUNT_MAX,
    BOSS_SPIKE_COUNT_MIN,
    BOSS_SPIKE_ENRAGED_COOLDOWN,
    BOSS_SPIKE_RADIUS,
    BOSS_SPIKE_TELEGRAPH,
    BOSS_WALL_COOLDOWN,
    BOSS_WALL_DURATION,
    BOSS_WALL_ENRAGED_COOLDOWN,
    BOSS_WALL_LENGTH_MAX,
    BOSS_WALL_LENGTH_MIN,
    BOSS_WALL_TELEGRAPH,
    BOSS_WALL_THICKNESS,
    CHANNEL_COLORS,
    CHANNEL_LABELS,
    CHANNEL_ORDER,
    COLOR_DANGER,
    COLOR_PURE_WHITE,
    COLOR_SHADOW_BASE,
    COLOR_SWITCH_COOLDOWN,
    COLOR_WARNING,
    CYAN_FREEZE_DURATION,
    DARK_ENEMY_SPEED_MULT,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_SPEED,
    ENEMY_MIRROR_MAX_BOUNCES,
    ENEMY_PURIFY_FLASH_TIME,
    ENEMY_RADIUS,
    ENEMY_RGB_CHANNEL_DURATION,
    ENEMY_STEER_SMOOTHING,
    ENEMY_WOBBLE_AMPLITUDE,
    FLANK_OFFSET_DISTANCE,
    FLANK_SWITCH_DISTANCE,
    FRAGMENT_BULLET_RADIUS,
    GREEN_SLOW_FACTOR,
    ESTRUENDO_SEPARATION_FORCE,
    ESTRUENDO_SEPARATION_RADIUS,
    ESTRUENDO_SONIC_COOLDOWN,
    ESTRUENDO_SONIC_PREP_DURATION,
    ESTRUENDO_SONIC_RANGE_MAX,
    ESTRUENDO_SONIC_RANGE_MIN,
    HUD_HEIGHT,
    ILLUSION_COLOR_DURATION,
    ILLUSION_CONVERGE_DURATION,
    ILLUSION_ORBIT_SPEED_PHASE1,
    ILLUSION_ORBIT_SPEED_PHASE2,
    ILLUSION_SHOOT_INTERVAL_PHASE1,
    ILLUSION_SHOOT_INTERVAL_PHASE2,
    ILLUSION_SPREAD_RADIUS_PHASE1,
    ILLUSION_SPREAD_RADIUS_PHASE2,
    ILLUSION_SWAP_BLINK_TIME,
    ILLUSION_SWAP_INTERVAL,
    ILLUSION_SWAP_INTERVAL_FAST,
    ILLUSION_TIGER_RADIUS,
    JUMPER_AIR_DURATION,
    JUMPER_JUMP_HEIGHT,
    JUMPER_LEAP_COOLDOWN,
    JUMPER_LEAP_RANGE_MAX,
    JUMPER_LEAP_RANGE_MIN,
    JUMPER_PREP_DURATION,
    JUMPER_RADIUS,
    JUMPER_RECOVER_DURATION,
    JUMPER_RGB_CYCLES,
    JUMPER_SLAM_RADIUS,
    JUMPER_SPEED,
    MAGENTA_PULL_DURATION,
    MAGENTA_PULL_RADIUS,
    MAGENTA_PULL_STRENGTH,
    MINI_ECHO_RADIUS,
    MINI_ECHO_RGB_DURATION,
    MINI_ECHO_SPAWN_INVULN,
    MIRROR_HALF_LENGTH,
    MIRROR_HALF_THICKNESS,
    OVERCHARGE_BULLET_SPEED_MULT,
    OVERCHARGE_DURATION,
    PILLAR_AVOID_FORCE,
    PILLAR_AVOID_RADIUS,
    PIXEL_SCALE,
    PLAYER_BULLET_RADIUS,
    PLAYER_BULLET_SPEED,
    PLAYER_FIRE_COOLDOWN,
    PLAYER_INVULN_DURATION,
    PLAYER_MAX_HP,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    PRISM_MAX_BULLET_BOUNCES,
    PRISM_MAX_ENERGY,
    PRISM_OVERHEAT_DURATION,
    PRISM_PILLAR_RADIUS,
    PRISM_REGEN_DELAY,
    PRISM_REGEN_RATE,
    PRISM_SHOT_COST,
    SONIC_WAVE_LIFETIME,
    SONIC_WAVE_MAX_DISTANCE,
    SONIC_WAVE_SPAN_END,
    SONIC_WAVE_SPAN_START,
    SONIC_WAVE_SPEED,
    PUDDLE_DURATION,
    PUDDLE_RADIUS,
    RAINBOW_DURATION,
    RAINBOW_INVULN_DURATION,
    RAINBOW_ORB_BLINK_TIME,
    RAINBOW_ORB_DURATION,
    RAINBOW_ORB_RADIUS,
    RED_KNOCKBACK_IMPULSE,
    RED_KNOCKBACK_NUDGE,
    REPEAT_DASH_DURATION,
    REPEAT_DASH_SPEED,
    RGB_CHANNEL_DURATION,
    SECONDARY_REACTION_COOLDOWN,
    SEPARATION_FORCE,
    SEPARATION_RADIUS,
    TREE_AVOID_FORCE,
    TREE_AVOID_RADIUS,
    USE_PIXEL_ART_CHARACTERS,
    VIRAL_ECHO_RADIUS,
    VOICE_BANK_SHOT_CHANCE,
    VOICE_BULLET_SPEED,
    VOICE_LEAD_FACTOR,
    VOICE_PREFERRED_DIST_MAX,
    VOICE_PREFERRED_DIST_MIN,
    VOICE_SHOOT_COOLDOWN,
    compute_additive_color,
)
from game.sprite_loader import get_sprite_assets


def _angle_to_cardinal(angle: float) -> str:
    """Convierte un ángulo en radianes a dirección cardinal ('right', 'left', 'down', 'up')."""
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    if abs(cos_a) >= abs(sin_a):
        return "right" if cos_a >= 0.0 else "left"
    return "down" if sin_a >= 0.0 else "up"


def hsv_color(hue: float, sat: float = 0.92, val: float = 1.0) -> tuple[int, int, int]:
    """Convierte HSV [0..1] a tupla RGB [0..255] para el Modo Arcoíris."""
    r, g, b = colorsys.hsv_to_rgb(hue % 1.0, max(0.0, min(1.0, sat)), max(0.0, min(1.0, val)))
    return (int(r * 255), int(g * 255), int(b * 255))


def _rotate_points(
    points: list[tuple[float, float]],
    angle: float,
    ox: float,
    oy: float,
) -> list[tuple[int, int]]:
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    result: list[tuple[int, int]] = []
    for px, py in points:
        rx = px * cos_a - py * sin_a + ox
        ry = px * sin_a + py * cos_a + oy
        result.append((int(rx), int(ry)))
    return result


class RGBChannels:
    """Temporizadores independientes de los canales R, G y B."""

    def __init__(self, duration: float = RGB_CHANNEL_DURATION) -> None:
        self.duration = duration
        self.timers: dict[str, float] = {"r": 0.0, "g": 0.0, "b": 0.0}

    def activate(self, channel: str) -> bool:
        if channel in self.timers:
            self.timers[channel] = self.duration
        return self.is_complete()

    def update(self, dt: float) -> None:
        for ch in CHANNEL_ORDER:
            if self.timers[ch] > 0.0:
                self.timers[ch] = max(0.0, self.timers[ch] - dt)

    def reset(self) -> None:
        for ch in CHANNEL_ORDER:
            self.timers[ch] = 0.0

    def is_active(self, channel: str) -> bool:
        return self.timers[channel] > 0.0

    def is_complete(self) -> bool:
        return all(self.timers[ch] > 0.0 for ch in CHANNEL_ORDER)

    def active_count(self) -> int:
        return sum(1 for ch in CHANNEL_ORDER if self.timers[ch] > 0.0)

    def ratio(self, channel: str) -> float:
        return max(0.0, min(1.0, self.timers[channel] / self.duration))

    def get_color(self) -> tuple[int, int, int]:
        return compute_additive_color(
            self.timers["r"] > 0.0,
            self.timers["g"] > 0.0,
            self.timers["b"] > 0.0,
        )

    def draw_indicators(
        self,
        surface: pygame.Surface,
        cx: float,
        cy: float,
        radius: float,
        elapsed_time: float,
        thickness: int = 3,
    ) -> None:
        arc_r = int(radius + 8)
        rect = pygame.Rect(int(cx) - arc_r, int(cy) - arc_r, arc_r * 2, arc_r * 2)

        sector_span = math.radians(102)
        sector_starts = {
            "r": math.radians(99),
            "g": math.radians(339),
            "b": math.radians(219),
        }

        for ch in CHANNEL_ORDER:
            start_ang = sector_starts[ch]
            end_full = start_ang + sector_span
            pygame.draw.arc(surface, (52, 56, 74), rect, start_ang, end_full, max(1, thickness - 1))

            ratio = self.ratio(ch)
            if ratio > 0.0:
                color = CHANNEL_COLORS[ch]
                if self.timers[ch] < 1.1 and int(elapsed_time * 14) % 2 == 0:
                    color = tuple(max(40, int(c * 0.5)) for c in color)
                active_end = start_ang + sector_span * ratio
                pygame.draw.arc(surface, color, rect, start_ang, active_end, thickness)

        dot_y = int(cy + radius + 14)
        spacing = 9 if radius < 30 else 13
        dot_r = 3 if radius < 30 else 4
        for idx, ch in enumerate(CHANNEL_ORDER):
            dot_x = int(cx + (idx - 1) * spacing)
            if self.is_active(ch):
                pygame.draw.circle(surface, CHANNEL_COLORS[ch], (dot_x, dot_y), dot_r)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (dot_x, dot_y), dot_r, 1)
            else:
                pygame.draw.circle(surface, (46, 50, 66), (dot_x, dot_y), dot_r)
                pygame.draw.circle(surface, (82, 88, 110), (dot_x, dot_y), dot_r, 1)


class Bullet:

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        channel: str | None = "r",
        is_enemy: bool = False,
        radius: int | None = None,
        is_fragment: bool = False,
        max_distance: float | None = None,
        leaves_puddle: bool = False,
    ) -> None:
        self.x = x
        self.y = y
        self.prev_x = x
        self.prev_y = y
        self.vx = vx
        self.vy = vy
        self.channel = channel
        self.is_enemy = is_enemy
        self.is_fragment = is_fragment
        self.max_distance = max_distance
        self.leaves_puddle = leaves_puddle
        self.distance_traveled = 0.0
        if radius is not None:
            self.radius = radius
        elif is_enemy:
            self.radius = BOSS_BULLET_RADIUS
        elif is_fragment:
            self.radius = FRAGMENT_BULLET_RADIUS
        else:
            self.radius = PLAYER_BULLET_RADIUS

        self.alive = True
        self.trail: deque[tuple[float, float]] = deque(maxlen=6)
        self.trail.append((x, y))
        self.age = 0.0

        self.hit_targets: set[int] = set()
        if not is_enemy and not is_fragment and channel == "b":
            self.pierces_remaining = BLUE_BULLET_MAX_PIERCES
            self.wall_bounces_remaining = BLUE_BULLET_WALL_BOUNCES
        else:
            self.pierces_remaining = 0
            self.wall_bounces_remaining = 0
        self.pillar_bounces_remaining = (
            ENEMY_MIRROR_MAX_BOUNCES if is_enemy else PRISM_MAX_BULLET_BOUNCES
        )
        self.bounced_off_mirror = False

    @property
    def color(self) -> tuple[int, int, int]:
        if self.is_enemy:
            if self.bounced_off_mirror:
                return (255, 62, 148)
            return (175, 45, 195)
        return CHANNEL_COLORS.get(self.channel or "r", COLOR_PURE_WHITE)

    @property
    def direction(self) -> tuple[float, float]:
        spd = math.hypot(self.vx, self.vy)
        if spd > 1e-4:
            return self.vx / spd, self.vy / spd
        return 1.0, 0.0

    def mutate_channel(self) -> str:
        """Avanza al siguiente color (R -> G -> B -> R) tras rebotar en un pilar."""
        if self.channel in CHANNEL_ORDER:
            next_idx = (CHANNEL_ORDER.index(self.channel) + 1) % len(CHANNEL_ORDER)
            self.channel = CHANNEL_ORDER[next_idx]
        else:
            self.channel = "r"

        if not self.is_fragment and self.channel == "b":
            self.pierces_remaining = max(self.pierces_remaining, BLUE_BULLET_MAX_PIERCES)
            self.wall_bounces_remaining = max(self.wall_bounces_remaining, BLUE_BULLET_WALL_BOUNCES)
        self.hit_targets.clear()
        return self.channel

    def register_enemy_hit(self, target_id: int) -> bool:
        self.hit_targets.add(target_id)
        if self.pierces_remaining > 0:
            self.pierces_remaining -= 1
            return True
        self.alive = False
        return False

    def update(self, dt: float) -> tuple[float, float] | None:
        self.prev_x = self.x
        self.prev_y = self.y
        step_x = self.vx * dt
        step_y = self.vy * dt
        self.x += step_x
        self.y += step_y
        self.distance_traveled += math.hypot(step_x, step_y)
        self.age += dt
        self.trail.append((self.x, self.y))

        if self.max_distance is not None and self.distance_traveled >= self.max_distance:
            self.alive = False
            return None

        if self.wall_bounces_remaining > 0:
            bounced = False
            min_x = ARENA_LEFT + self.radius
            max_x = ARENA_RIGHT - self.radius
            min_y = ARENA_TOP + self.radius
            max_y = ARENA_BOTTOM - self.radius
            if self.x <= min_x and self.vx < 0.0:
                self.x = min_x + 1.0
                self.vx = -self.vx
                bounced = True
            elif self.x >= max_x and self.vx > 0.0:
                self.x = max_x - 1.0
                self.vx = -self.vx
                bounced = True
            if self.y <= min_y and self.vy < 0.0:
                self.y = min_y + 1.0
                self.vy = -self.vy
                bounced = True
            elif self.y >= max_y and self.vy > 0.0:
                self.y = max_y - 1.0
                self.vy = -self.vy
                bounced = True

            if bounced:
                self.wall_bounces_remaining -= 1
                self.hit_targets.clear()
                return (self.x, self.y)

        pad = self.radius + 8
        if (
            self.x < ARENA_LEFT - pad
            or self.x > ARENA_RIGHT + pad
            or self.y < ARENA_TOP - pad
            or self.y > ARENA_BOTTOM + pad
        ):
            self.alive = False
        return None

    def draw(
        self,
        surface: pygame.Surface,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return

        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = self.radius * 3 + 24
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        trail_list = list(self.trail)
        for i, (tx, ty) in enumerate(trail_list[:-1]):
            factor = (i + 1) / max(1, len(trail_list))
            r = max(2, int(self.radius * factor * 0.75))
            alpha = int(125 * factor)
            glow = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            trail_col = (
                ((230, 48, 128) if self.bounced_off_mirror else (120, 25, 145))
                if self.is_enemy
                else self.color
            )
            pygame.draw.circle(glow, (*trail_col, alpha), (r + 1, r + 1), r)
            surface.blit(glow, (int(tx - cam_x) - r - 1, int(ty - cam_y) - r - 1))

        ix, iy = int(sx), int(sy)
        if self.is_enemy:
            pulse = 1.0 + 0.16 * math.sin(self.age * (22.0 if self.bounced_off_mirror else 16.0))
            outer_r = int(self.radius * (1.70 if self.bounced_off_mirror else 1.45) * pulse)
            aura = pygame.Surface((outer_r * 2 + 4, outer_r * 2 + 4), pygame.SRCALPHA)
            if self.bounced_off_mirror:
                pygame.draw.circle(
                    aura, (255, 55, 138, 155), (outer_r + 2, outer_r + 2), outer_r
                )
                surface.blit(aura, (ix - outer_r - 2, iy - outer_r - 2))
                pygame.draw.circle(surface, (62, 12, 42), (ix, iy), self.radius)
                pygame.draw.circle(surface, (255, 78, 162), (ix, iy), self.radius, 2)
                pygame.draw.circle(surface, (255, 225, 245), (ix, iy), max(3, self.radius // 2))
            else:
                pygame.draw.circle(
                    aura, (185, 40, 140, 120), (outer_r + 2, outer_r + 2), outer_r
                )
                surface.blit(aura, (ix - outer_r - 2, iy - outer_r - 2))
                pygame.draw.circle(surface, (28, 12, 34), (ix, iy), self.radius)
                pygame.draw.circle(surface, (255, 95, 175), (ix, iy), self.radius, 2)
                pygame.draw.circle(surface, (255, 220, 240), (ix, iy), max(2, self.radius // 3))
        elif self.is_fragment:
            angle = math.atan2(self.vy, self.vx)
            r = self.radius
            shard_pts = _rotate_points(
                [(r * 1.7, 0), (0, -r * 0.85), (-r * 1.2, 0), (0, r * 0.85)],
                angle,
                sx,
                sy,
            )
            pygame.draw.polygon(surface, self.color, shard_pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, shard_pts, 1)
        else:
            halo_r = self.radius * 2
            halo = pygame.Surface((halo_r * 2 + 2, halo_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*self.color, 95), (halo_r + 1, halo_r + 1), halo_r)
            surface.blit(halo, (ix - halo_r - 1, iy - halo_r - 1))
            pygame.draw.circle(surface, self.color, (ix, iy), self.radius)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (ix, iy), max(2, self.radius // 2))


class SonicWave:
    """Onda Sónica en Arco (Crescent Wave) lanzada a larga distancia por Estruendo.

    Avanza en línea recta ensanchándose progresivamente, atraviesa enemigos/espejos,
    usa colisión justa con 5 nodos a lo largo de la media luna y puede cruzarse con Dash.
    """

    _ARC_STEPS = (-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0)
    _INNER_STEPS = (1.0, 0.68, 0.35, 0.0, -0.35, -0.68, -1.0)
    _HIT_NODES = (-0.92, -0.46, 0.0, 0.46, 0.92)

    def __init__(
        self,
        x: float,
        y: float,
        angle: float,
        speed: float = SONIC_WAVE_SPEED,
        max_lifetime: float = SONIC_WAVE_LIFETIME,
        max_distance: float = SONIC_WAVE_MAX_DISTANCE,
    ) -> None:
        self.x = x
        self.y = y
        self.angle = angle
        self.cos_a = math.cos(angle)
        self.sin_a = math.sin(angle)
        self.perp_x = -self.sin_a
        self.perp_y = self.cos_a
        self.vx = self.cos_a * speed
        self.vy = self.sin_a * speed
        self.speed = speed
        self.age = 0.0
        self.max_lifetime = max(0.2, max_lifetime)
        self.distance_traveled = 0.0
        self.max_distance = max(80.0, max_distance)
        self.alive = True

        # Buffer SRCALPHA reutilizable (0 asignaciones por fotograma)
        buf_size = int(SONIC_WAVE_SPAN_END * 1.55 + 40)
        buf_size += buf_size % 2
        self._buf_size = buf_size
        self._buf_half = buf_size // 2
        self._buf = pygame.Surface((buf_size, buf_size), pygame.SRCALPHA)

    @property
    def progress(self) -> float:
        t_prog = self.age / self.max_lifetime
        d_prog = self.distance_traveled / self.max_distance
        return max(0.0, min(1.0, max(t_prog, d_prog)))

    @property
    def span(self) -> float:
        return SONIC_WAVE_SPAN_START + (SONIC_WAVE_SPAN_END - SONIC_WAVE_SPAN_START) * self.progress

    @property
    def fade(self) -> float:
        p = self.progress
        if p < 0.78:
            return 1.0
        return max(0.0, (1.0 - p) / 0.22)

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        step = self.speed * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.age += dt
        self.distance_traveled += step

        if (
            self.age >= self.max_lifetime
            or self.distance_traveled >= self.max_distance
            or self.x < ARENA_LEFT - 18
            or self.x > ARENA_RIGHT + 18
            or self.y < ARENA_TOP - 18
            or self.y > ARENA_BOTTOM + 18
        ):
            self.alive = False

    def hits_circle(self, cx: float, cy: float, radius: float) -> bool:
        """Colisión justa en forma de media luna (5 círculos pequeños sobre el arco real)."""
        if not self.alive or self.fade < 0.14:
            return False
        half_span = self.span * 0.5
        broad_r = half_span + radius + 16.0
        dx0 = cx - self.x
        dy0 = cy - self.y
        if dx0 * dx0 + dy0 * dy0 > broad_r * broad_r:
            return False

        bow = half_span * 0.48
        cos_a, sin_a = self.cos_a, self.sin_a
        perp_x, perp_y = self.perp_x, self.perp_y
        for t in self._HIT_NODES:
            lat = t * half_span
            fwd = bow * (1.0 - t * t) - bow * 0.30
            nx = self.x + cos_a * fwd + perp_x * lat
            ny = self.y + sin_a * fwd + perp_y * lat
            node_r = (8.8 - 2.6 * abs(t)) + radius
            ndx = cx - nx
            ndy = cy - ny
            if ndx * ndx + ndy * ndy <= node_r * node_r:
                return True
        return False

    def _build_crescent_points(
        self,
        cx: float,
        cy: float,
        half_span: float,
        bow: float,
        thickness: float,
        fwd_offset: float = 0.0,
    ) -> list[tuple[float, float]]:
        cos_a, sin_a = self.cos_a, self.sin_a
        perp_x, perp_y = self.perp_x, self.perp_y
        pts: list[tuple[float, float]] = []
        for t in self._ARC_STEPS:
            t2 = t * t
            lat = t * half_span
            fwd = fwd_offset + bow * (1.0 - t2) - bow * 0.30 + thickness * 0.55 * (1.0 - 0.72 * t2)
            pts.append((cx + cos_a * fwd + perp_x * lat, cy + sin_a * fwd + perp_y * lat))
        for t in self._INNER_STEPS:
            t2 = t * t
            lat = t * half_span * 0.95
            fwd = fwd_offset + bow * (1.0 - t2) - bow * 0.30 - thickness * 0.45 * (1.0 - 0.88 * t2)
            pts.append((cx + cos_a * fwd + perp_x * lat, cy + sin_a * fwd + perp_y * lat))
        return pts

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        sx = self.x - cam_offset[0]
        sy = self.y - cam_offset[1]
        sw, sh = surface.get_size()
        half_b = self._buf_half
        if sx < -half_b or sx > sw + half_b or sy < -half_b or sy > sh + half_b:
            return

        fade = self.fade
        if fade <= 0.02:
            return

        half_span = self.span * 0.5
        bow = half_span * 0.48
        pulse = 0.92 + 0.08 * math.sin(elapsed_time * 26.0 + self.age * 12.0)

        self._buf.fill((0, 0, 0, 0))
        c = float(half_b)

        # 1. Estela oscura arcana detrás de la onda
        wake_pts = self._build_crescent_points(c, c, half_span * 1.04, bow * 1.06, 17.0, fwd_offset=-9.0)
        pygame.draw.polygon(self._buf, (44, 16, 86, int(115 * fade)), wake_pts)

        # 2. Chispas sónicas rezagadas en la estela
        for i, lat_frac in enumerate((-0.62, 0.0, 0.62)):
            trail_dist = 13.0 + ((self.age * 48.0 + i * 7.0) % 12.0)
            lat = lat_frac * half_span * 0.78
            px = int(c - self.cos_a * trail_dist + self.perp_x * lat)
            py = int(c - self.sin_a * trail_dist + self.perp_y * lat)
            sp_col = (128, 244, 255, int(185 * fade)) if i == 1 else (206, 98, 255, int(165 * fade))
            pygame.draw.circle(self._buf, sp_col, (px, py), 2 if i != 1 else 3)

        # 3. Halo medio violeta-magenta del arco
        outer_pts = self._build_crescent_points(c, c, half_span * 1.02, bow, 15.0 * pulse, fwd_offset=-1.5)
        pygame.draw.polygon(self._buf, (186, 60, 248, int(205 * fade)), outer_pts)

        # 4. Núcleo brillante cian eléctrico
        mid_pts = self._build_crescent_points(c, c, half_span * 0.94, bow * 0.98, 9.2 * pulse, fwd_offset=1.0)
        pygame.draw.polygon(self._buf, (92, 242, 255, int(238 * fade)), mid_pts)

        # 5. Filo frontal blanco incandescente
        core_pts = self._build_crescent_points(c, c, half_span * 0.80, bow * 0.95, 4.2, fwd_offset=3.2)
        pygame.draw.polygon(self._buf, (242, 254, 255, int(252 * fade)), core_pts)

        surface.blit(self._buf, (int(sx) - half_b, int(sy) - half_b))


class PrismPillar:
    """Espejo / monolito prismático facetado que refleja rayos del jugador (mutando RGB) y enemigos (1 rebote)."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = PRISM_PILLAR_RADIUS,
        rotation: float = 0.0,
        half_length: float = MIRROR_HALF_LENGTH,
        half_thickness: float = MIRROR_HALF_THICKNESS,
    ) -> None:
        self.x = x
        self.y = y
        self.half_length = half_length
        self.half_thickness = half_thickness
        self.radius = max(radius, math.hypot(half_length, half_thickness))
        self.rotation = rotation
        self.mirror_axis = (math.cos(rotation), math.sin(rotation))
        self.mirror_normal = (-math.sin(rotation), math.cos(rotation))

        # Polígono hexagonal biselado (dos caras largas reflectantes + puntas prismáticas)
        local_verts = [
            (-half_length, 0.0),
            (-half_length * 0.72, -half_thickness),
            (half_length * 0.72, -half_thickness),
            (half_length, 0.0),
            (half_length * 0.72, half_thickness),
            (-half_length * 0.72, half_thickness),
        ]
        cos_r = math.cos(rotation)
        sin_r = math.sin(rotation)
        self.vertices: list[tuple[float, float]] = [
            (x + vx * cos_r - vy * sin_r, y + vx * sin_r + vy * cos_r)
            for vx, vy in local_verts
        ]
        self.edges: list[tuple[tuple[float, float], tuple[float, float], float, float]] = []
        n_verts = len(self.vertices)
        for i in range(n_verts):
            a = self.vertices[i]
            b = self.vertices[(i + 1) % n_verts]
            ex = b[0] - a[0]
            ey = b[1] - a[1]
            elen = math.hypot(ex, ey) or 1.0
            nx, ny = -ey / elen, ex / elen
            mid_x = (a[0] + b[0]) * 0.5
            mid_y = (a[1] + b[1]) * 0.5
            if (mid_x - x) * nx + (mid_y - y) * ny < 0.0:
                nx, ny = -nx, -ny
            self.edges.append((a, b, nx, ny))

        self.flash_timer = 0.0
        self.flash_color: tuple[int, int, int] = (150, 225, 255)
        self.pulse_phase = random.uniform(0.0, math.tau)

        # Piedras pequeñas y sombra proyectada para integrar el espejo al bosque
        rng = random.Random(int(x * 31 + y * 17))
        self._stones: list[tuple[float, float, int, int, tuple[int, int, int]]] = []
        stone_count = 6
        for i in range(stone_count):
            ang = rotation + i * (math.tau / stone_count) + rng.uniform(-0.24, 0.24)
            dist = self.radius * rng.uniform(1.05, 1.32)
            ox = math.cos(ang) * dist
            oy = math.sin(ang) * dist
            sw = rng.randint(6, 10)
            sh = rng.randint(4, 7)
            shade = rng.randint(52, 74)
            self._stones.append((ox, oy, sw, sh, (shade, shade + 6, shade + 4)))

        self._shadow_surface = self._build_shadow_surface()
        self._shadow_half_w = self._shadow_surface.get_width() // 2
        self._shadow_half_h = self._shadow_surface.get_height() // 2

    def _build_shadow_surface(self) -> pygame.Surface:
        rx = int(self.radius * 1.45)
        ry = int(self.radius * 1.15)
        surf = pygame.Surface((rx * 2 + 12, ry * 2 + 12), pygame.SRCALPHA)
        cx, cy = surf.get_width() // 2, surf.get_height() // 2
        pygame.draw.ellipse(surf, (4, 8, 8, 86), pygame.Rect(cx - rx, cy - ry, rx * 2, ry * 2))
        irx, iry = int(rx * 0.72), int(ry * 0.72)
        pygame.draw.ellipse(surf, (3, 6, 7, 118), pygame.Rect(cx - irx, cy - iry, irx * 2, iry * 2))
        return surf

    def draw_shadow(
        self,
        surface: pygame.Surface,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        sx = int(self.x - cam_offset[0]) + 10
        sy = int(self.y - cam_offset[1]) + 8
        sw, sh = surface.get_size()
        if (
            sx + self._shadow_half_w < 0
            or sx - self._shadow_half_w > sw
            or sy + self._shadow_half_h < 0
            or sy - self._shadow_half_h > sh
        ):
            return
        surface.blit(self._shadow_surface, (sx - self._shadow_half_w, sy - self._shadow_half_h))

    def update(self, dt: float) -> None:
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)

    def circle_collision(self, cx: float, cy: float, r: float) -> tuple[bool, float, float, float]:
        max_dist = self.radius + r + 2.0
        if (cx - self.x) ** 2 + (cy - self.y) ** 2 > max_dist * max_dist:
            return False, 0.0, 0.0, 0.0

        inside = True
        max_sd = -1e9
        best_inside_n = (0.0, -1.0)
        best_dist_sq = 1e9
        best_closest = (cx, cy)
        best_edge_n = (0.0, -1.0)

        for a, b, nx, ny in self.edges:
            sd = (cx - a[0]) * nx + (cy - a[1]) * ny
            if sd > 0.0:
                inside = False
            if sd > max_sd:
                max_sd = sd
                best_inside_n = (nx, ny)

            ex = b[0] - a[0]
            ey = b[1] - a[1]
            denom = ex * ex + ey * ey or 1.0
            t = max(0.0, min(1.0, ((cx - a[0]) * ex + (cy - a[1]) * ey) / denom))
            qx = a[0] + t * ex
            qy = a[1] + t * ey
            dx = cx - qx
            dy = cy - qy
            d_sq = dx * dx + dy * dy
            if d_sq < best_dist_sq:
                best_dist_sq = d_sq
                best_closest = (qx, qy)
                best_edge_n = (nx, ny)

        if inside:
            return True, best_inside_n[0], best_inside_n[1], r - max_sd

        if best_dist_sq < r * r:
            dist = math.sqrt(best_dist_sq)
            if dist > 1e-4:
                nx = (cx - best_closest[0]) / dist
                ny = (cy - best_closest[1]) / dist
            else:
                nx, ny = best_edge_n
            return True, nx, ny, r - dist

        return False, 0.0, 0.0, 0.0

    def push_out_circle(self, entity: object) -> None:
        hit, nx, ny, pen = self.circle_collision(entity.x, entity.y, entity.radius)
        if hit:
            entity.x += nx * (pen + 0.5)
            entity.y += ny * (pen + 0.5)

    def handle_bullet(self, bullet: Bullet) -> tuple[bool, str | None]:
        mid_x = (bullet.prev_x + bullet.x) * 0.5
        mid_y = (bullet.prev_y + bullet.y) * 0.5
        hit, nx, ny, pen = self.circle_collision(mid_x, mid_y, bullet.radius)
        if hit:
            bullet.x = mid_x
            bullet.y = mid_y
        else:
            hit, nx, ny, pen = self.circle_collision(bullet.x, bullet.y, bullet.radius)
        if not hit:
            return False, None

        if bullet.is_enemy:
            if bullet.pillar_bounces_remaining <= 0:
                bullet.alive = False
                self.flash_timer = max(self.flash_timer, 0.18)
                self.flash_color = (195, 115, 245)
                return True, None

            bullet.pillar_bounces_remaining -= 1
            dot = bullet.vx * nx + bullet.vy * ny
            if dot < 0.0:
                bullet.vx -= 2.0 * dot * nx
                bullet.vy -= 2.0 * dot * ny
            else:
                spd = math.hypot(bullet.vx, bullet.vy) or VOICE_BULLET_SPEED
                bullet.vx = nx * spd
                bullet.vy = ny * spd

            bullet.x += nx * (pen + 3.0)
            bullet.y += ny * (pen + 3.0)
            bullet.prev_x = bullet.x
            bullet.prev_y = bullet.y
            bullet.bounced_off_mirror = True
            self.flash_timer = 0.28
            self.flash_color = (255, 72, 162)
            return True, "enemy_bounce"

        if bullet.pillar_bounces_remaining <= 0:
            bullet.alive = False
            return True, None

        bullet.pillar_bounces_remaining -= 1
        dot = bullet.vx * nx + bullet.vy * ny
        if dot < 0.0:
            bullet.vx -= 2.0 * dot * nx
            bullet.vy -= 2.0 * dot * ny
        else:
            spd = math.hypot(bullet.vx, bullet.vy) or PLAYER_BULLET_SPEED
            bullet.vx = nx * spd
            bullet.vy = ny * spd

        bullet.x += nx * (pen + 2.5)
        bullet.y += ny * (pen + 2.5)
        bullet.prev_x = bullet.x
        bullet.prev_y = bullet.y

        new_ch = bullet.mutate_channel()
        self.flash_timer = 0.36
        self.flash_color = CHANNEL_COLORS[new_ch]
        return True, new_ch

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.radius * 2.2) + 16
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        pts = [(int(vx - cam_x), int(vy - cam_y)) for vx, vy in self.vertices]
        cx, cy = int(sx), int(sy)
        pulse = 0.5 + 0.5 * math.sin(elapsed_time * 2.4 + self.pulse_phase)

        # Pequeñas piedras musgosas rodeando el monolito en el suelo
        for ox, oy, st_w, st_h, st_col in self._stones:
            px = int(sx + ox)
            py = int(sy + oy)
            pygame.draw.ellipse(surface, (10, 15, 13), (px - st_w // 2 + 1, py - st_h // 2 + 2, st_w, st_h))
            pygame.draw.ellipse(surface, st_col, (px - st_w // 2, py - st_h // 2, st_w, st_h))
            pygame.draw.ellipse(surface, (86, 102, 95), (px - st_w // 2, py - st_h // 2, st_w, st_h), 1)

        # Pedestal de piedra antigua tallada con musgo en los bordes
        base_pts = [
            (int(sx + (vx - self.x) * 1.24), int(sy + (vy - self.y) * 1.24))
            for vx, vy in self.vertices
        ]
        moss_pts = [
            (int(sx + (vx - self.x) * 1.13), int(sy + (vy - self.y) * 1.13))
            for vx, vy in self.vertices
        ]
        pygame.draw.polygon(surface, (28, 35, 34), base_pts)
        pygame.draw.polygon(surface, (52, 64, 60), base_pts, 2)
        pygame.draw.polygon(surface, (22, 42, 33), moss_pts, 2)

        # Halo rúnico suave (se intensifica con el color mutado al reflejar un disparo)
        halo_r = int(self.radius * (1.75 if self.flash_timer > 0.0 else 1.38))
        halo = pygame.Surface((halo_r * 2 + 2, halo_r * 2 + 2), pygame.SRCALPHA)
        halo_col = self.flash_color if self.flash_timer > 0.0 else (98, 212, 206)
        halo_alpha = int(138 * (self.flash_timer / 0.36)) if self.flash_timer > 0.0 else int(26 + 20 * pulse)
        pygame.draw.circle(halo, (*halo_col, halo_alpha), (halo_r + 1, halo_r + 1), halo_r)
        surface.blit(halo, (cx - halo_r - 1, cy - halo_r - 1))

        # Caras del espejo prismático facetado (6 caras desde el núcleo central)
        facet_palette = (
            (46, 86, 98),
            (62, 116, 128),
            (38, 74, 86),
            (32, 62, 74),
            (54, 102, 114),
            (40, 78, 90),
        )
        n_pts = len(pts)
        for i in range(n_pts):
            a = pts[i]
            b = pts[(i + 1) % n_pts]
            f_col = facet_palette[i % len(facet_palette)]
            if self.flash_timer > 0.0:
                blend = min(1.0, self.flash_timer / 0.36) * 0.72
                f_col = tuple(
                    min(255, int(f_col[k] * (1.0 - blend) + self.flash_color[k] * blend))
                    for k in range(3)
                )
            pygame.draw.polygon(surface, f_col, [(cx, cy), a, b])

        # Núcleo interior del espejo y brillo especular reflectante en ambas caras largas
        inner_pts = [
            (int(sx + (vx - self.x) * 0.56), int(sy + (vy - self.y) * 0.56))
            for vx, vy in self.vertices
        ]
        rune_col = (
            self.flash_color
            if self.flash_timer > 0.0
            else (
                int(128 + 52 * pulse),
                int(228 + 25 * pulse),
                int(232 + 22 * pulse),
            )
        )
        pygame.draw.polygon(surface, (82, 146, 156), inner_pts)
        pygame.draw.polygon(surface, rune_col, inner_pts, 1)

        # Franjas especulares brillantes en las dos caras planas del espejo (aristas 1->2 y 4->5)
        if n_pts >= 6:
            pygame.draw.line(surface, (198, 248, 252), pts[1], pts[2], 3)
            pygame.draw.line(surface, (198, 248, 252), pts[4], pts[5], 3)
            pygame.draw.line(surface, (132, 198, 208), pts[0], pts[3], 1)

        rim_col = COLOR_PURE_WHITE if self.flash_timer > 0.14 else (
            self.flash_color if self.flash_timer > 0.0 else (158, 236, 234)
        )
        pygame.draw.polygon(surface, rim_col, pts, 2)
        pygame.draw.circle(surface, COLOR_PURE_WHITE, (cx, cy), 3)


class RumorPuddle:
    """Charco de sombra en el suelo que ralentiza al jugador."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = PUDDLE_RADIUS,
        lifetime: float = PUDDLE_DURATION,
    ) -> None:
        pad = radius + 8.0
        self.x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, x))
        self.y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, y))
        self.radius = radius
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)
        self.phase = random.uniform(0.0, math.tau)
        self._lobes: list[tuple[float, float, float]] = [
            (
                math.cos(self.phase + i * 1.55) * (radius * 0.30),
                math.sin(self.phase + i * 1.55) * (radius * 0.26),
                radius * (0.58 + 0.12 * ((i * 3) % 2)),
            )
            for i in range(4)
        ]

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0

    def update(self, dt: float) -> None:
        self.lifetime -= dt

    def contains(self, px: float, py: float, entity_radius: float = 0.0) -> bool:
        if not self.alive:
            return False
        hit_r = self.radius + entity_radius * 0.35
        dx = px - self.x
        dy = py - self.y
        return dx * dx + dy * dy <= hit_r * hit_r

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.radius * 1.6) + 20
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        fade = min(1.0, self.lifetime / 0.85)
        pulse = 1.0 + 0.04 * math.sin(elapsed_time * 3.8 + self.phase)
        r = int(self.radius * pulse)
        size = r * 2 + 28
        pool = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (size // 2, size // 2)

        for lx, ly, lr in self._lobes:
            pos = (int(center[0] + lx * pulse), int(center[1] + ly * pulse))
            pygame.draw.circle(pool, (44, 16, 60, int(145 * fade)), pos, int(lr * pulse))

        pygame.draw.circle(pool, (42, 14, 58, int(150 * fade)), center, int(r * 0.92))
        pygame.draw.circle(pool, (18, 7, 28, int(190 * fade)), center, int(r * 0.68))
        pygame.draw.circle(pool, (158, 66, 210, int(125 * fade)), center, int(r * 0.92), 2)

        ripple_r = int(r * (0.30 + 0.55 * ((elapsed_time * 0.68 + self.phase) % 1.0)))
        if ripple_r > 4:
            pygame.draw.circle(pool, (195, 100, 238, int(85 * fade)), center, ripple_r, 1)

        surface.blit(pool, (int(sx) - center[0], int(sy) - center[1]))


class RainbowOrb:
    """Orbe de Power-up soltado por el Enemigo Portador en Ronda 1.

    Tipos soportados ('orb_type'):
    - 'rainbow': Orbe Arcoíris (embestida letal + 3.0 s invulnerabilidad).
    - 'overcharge': Orbe de Sobrecarga Prismática (cian/blanco eléctrico, 6.0 s).
    - 'white_pulse': Orbe de Pulso Blanco (dorado/blanco, onda 360° instantánea).
    """

    def __init__(
        self,
        x: float,
        y: float,
        lifetime: float = RAINBOW_ORB_DURATION,
        orb_type: str = "rainbow",
    ) -> None:
        pad = RAINBOW_ORB_RADIUS + 12.0
        self.x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, x))
        self.y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, y))
        self.radius = RAINBOW_ORB_RADIUS
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)
        self.orb_type = orb_type
        self.age = 0.0
        self.alive = True

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.age += dt
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False

    def current_color(self, elapsed_time: float) -> tuple[int, int, int]:
        if self.orb_type == "overcharge":
            p = 0.5 + 0.5 * math.sin(elapsed_time * 8.5 + self.age)
            return (int(42 + 95 * p), int(235 + 20 * p), 255)
        if self.orb_type == "white_pulse":
            p = 0.5 + 0.5 * math.sin(elapsed_time * 7.2 + self.age)
            return (255, int(212 + 38 * p), int(86 + 115 * p))
        return hsv_color((elapsed_time * 1.35 + self.age * 0.4) % 1.0, 0.92, 1.0)

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        if self.lifetime <= RAINBOW_ORB_BLINK_TIME and int(elapsed_time * 16) % 2 == 0:
            return

        cam_x, cam_y = cam_offset
        bob = math.sin(elapsed_time * 5.2 + self.age) * 4.0
        sx = self.x - cam_x
        sy = self.y - cam_y + bob
        sw, sh = surface.get_size()
        if sx < -56 or sx > sw + 56 or sy < -56 or sy > sh + 56:
            return

        col1 = self.current_color(elapsed_time)
        ix, iy = int(sx), int(sy)

        # Sombra sutil en el suelo
        pygame.draw.ellipse(
            surface,
            (10, 14, 18),
            (int(self.x - cam_x) - 11, int(self.y - cam_y) + 9, 22, 8),
        )

        r = self.radius
        halo_r = int(r * (1.92 + 0.22 * math.sin(elapsed_time * 7.0)))
        halo = pygame.Surface((halo_r * 2 + 4, halo_r * 2 + 4), pygame.SRCALPHA)
        hc = halo_r + 2

        if self.orb_type == "overcharge":
            # Cian / Blanco eléctrico con rayo interno
            pygame.draw.circle(halo, (36, 225, 255, 108), (hc, hc), halo_r)
            pygame.draw.circle(halo, (200, 252, 255, 165), (hc, hc), int(halo_r * 0.72), 2)
            surface.blit(halo, (ix - hc, iy - hc))

            hex_pts = [
                (
                    int(sx + math.cos(elapsed_time * 1.8 + i * (math.tau / 6.0)) * (r + 1)),
                    int(sy + math.sin(elapsed_time * 1.8 + i * (math.tau / 6.0)) * (r + 1)),
                )
                for i in range(6)
            ]
            pygame.draw.polygon(surface, (18, 86, 118), hex_pts)
            pygame.draw.polygon(surface, col1, hex_pts, 2)
            # Ícono de rayo eléctrico blanco-cian en el centro
            bolt = [
                (ix + 2, iy - 9),
                (ix - 5, iy + 1),
                (ix, iy + 1),
                (ix - 2, iy + 9),
                (ix + 5, iy - 1),
                (ix, iy - 1),
            ]
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, bolt)
            pygame.draw.polygon(surface, (90, 248, 255), bolt, 1)
        elif self.orb_type == "white_pulse":
            # Dorado / Blanco radiante con ícono de onda/estrella 360°
            pygame.draw.circle(halo, (255, 212, 84, 112), (hc, hc), halo_r)
            pulse_ring_r = max(6, int(halo_r * (0.45 + 0.45 * ((elapsed_time * 1.6) % 1.0))))
            pygame.draw.circle(halo, (255, 248, 210, 175), (hc, hc), pulse_ring_r, 2)
            surface.blit(halo, (ix - hc, iy - hc))

            pygame.draw.circle(surface, (96, 72, 24), (ix, iy), r)
            pygame.draw.circle(surface, col1, (ix, iy), r, 2)
            # Ícono de estrella radiante 360°
            star_pts: list[tuple[int, int]] = []
            for i in range(8):
                ang = elapsed_time * 1.4 + i * (math.tau / 8.0)
                rad = (r * 0.78) if (i % 2 == 0) else (r * 0.34)
                star_pts.append((int(sx + math.cos(ang) * rad), int(sy + math.sin(ang) * rad)))
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, star_pts)
            pygame.draw.circle(surface, (255, 224, 96), (ix, iy), 3)
        else:
            # Orbe Arcoíris: halo iridiscente + gema prismática con tríada RGB
            col2 = hsv_color((elapsed_time * 1.35 + 0.33) % 1.0, 0.92, 1.0)
            pygame.draw.circle(halo, (*col1, 105), (hc, hc), halo_r)
            pygame.draw.circle(halo, (*col2, 145), (hc, hc), int(halo_r * 0.65), 2)
            surface.blit(halo, (ix - hc, iy - hc))

            pts = _rotate_points(
                [(0, -r - 1), (r * 0.90, 0), (0, r + 1), (-r * 0.90, 0)],
                elapsed_time * 2.2,
                sx,
                sy,
            )
            pygame.draw.polygon(surface, col1, pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, pts, 2)
            for idx, ch in enumerate(CHANNEL_ORDER):
                a = elapsed_time * 3.0 + idx * (math.tau / 3.0)
                dx = int(sx + math.cos(a) * 4.5)
                dy = int(sy + math.sin(a) * 4.5)
                pygame.draw.circle(surface, CHANNEL_COLORS[ch], (dx, dy), 2)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (ix, iy), 3)


PowerUpOrb = RainbowOrb


class ShadowSpikeZone:
    """Ataque A del Jefe: zona circular telegrafiada que hace brotar púas oscuras."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = BOSS_SPIKE_RADIUS,
        telegraph_duration: float = BOSS_SPIKE_TELEGRAPH,
        active_duration: float = BOSS_SPIKE_ACTIVE_DURATION,
    ) -> None:
        pad = radius + 12.0
        self.x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, x))
        self.y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, y))
        self.radius = radius
        self.telegraph_duration = max(0.05, telegraph_duration)
        self.active_duration = max(0.05, active_duration)
        self.timer = self.telegraph_duration
        self.state = "telegraph"  # "telegraph" | "active"
        self.alive = True
        self.just_erupted = False

        rng = random.Random(int(x * 19 + y * 37))
        self._spikes: list[tuple[float, float, float, float]] = []
        # 7 púas geométricas distribuidas en la zona
        self._spikes.append((0.0, 0.0, radius * 0.95, 16.0))
        for i in range(6):
            ang = i * (math.tau / 6.0) + rng.uniform(-0.22, 0.22)
            dist = radius * rng.uniform(0.36, 0.68)
            h = radius * rng.uniform(0.58, 0.82)
            w = rng.uniform(10.0, 14.0)
            self._spikes.append((math.cos(ang) * dist, math.sin(ang) * dist, h, w))

    @property
    def is_damaging(self) -> bool:
        return self.alive and self.state == "active"

    def update(self, dt: float) -> None:
        self.just_erupted = False
        if not self.alive:
            return
        self.timer -= dt
        if self.state == "telegraph" and self.timer <= 0.0:
            self.state = "active"
            self.timer = self.active_duration
            self.just_erupted = True
        elif self.state == "active" and self.timer <= 0.0:
            self.alive = False

    def contains_player(self, px: float, py: float, pr: float) -> bool:
        if not self.is_damaging:
            return False
        hit_r = self.radius + pr * 0.35
        dx = px - self.x
        dy = py - self.y
        return dx * dx + dy * dy <= hit_r * hit_r

    def draw_ground(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        cam_x, cam_y = cam_offset
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        r = int(self.radius)
        sw, sh = surface.get_size()
        if sx + r + 20 < 0 or sx - r - 20 > sw or sy + r + 20 < 0 or sy - r - 20 > sh:
            return

        size = r * 2 + 12
        ring = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        if self.state == "telegraph":
            prog = 1.0 - max(0.0, self.timer / self.telegraph_duration)
            pulse = 0.6 + 0.4 * math.sin(elapsed_time * 18.0)
            pygame.draw.circle(ring, (28, 8, 36, 130), (c, c), r)
            fill_r = max(3, int(r * prog))
            pygame.draw.circle(ring, (235, 42, 112, int(65 + 95 * prog)), (c, c), fill_r)
            border_col = (255, int(68 + 65 * pulse), 145, 235)
            pygame.draw.circle(ring, border_col, (c, c), r, 3)
            pygame.draw.circle(ring, (255, 195, 225, 190), (c, c), fill_r, 1)
            surface.blit(ring, (sx - c, sy - c))
        else:
            rem = max(0.0, self.timer / self.active_duration)
            # Retracción suave en el último 25%
            pop = min(1.0, rem / 0.28)
            pygame.draw.circle(ring, (22, 6, 30, int(195 * pop)), (c, c), r)
            pygame.draw.circle(ring, (255, 78, 152, int(230 * pop)), (c, c), r, 3)
            surface.blit(ring, (sx - c, sy - c))

            # Púas geométricas oscuras emergiendo con filo brillante
            for ox, oy, h, w in self._spikes:
                bx = sx + ox
                by = sy + oy
                sh_h = max(6.0, h * pop)
                hw = w * 0.5
                pts = [
                    (int(bx - hw), int(by + 3)),
                    (int(bx), int(by - sh_h)),
                    (int(bx + hw), int(by + 3)),
                    (int(bx), int(by + 7)),
                ]
                pygame.draw.polygon(surface, (20, 8, 30), pts)
                edge_col = COLOR_PURE_WHITE if rem > 0.82 else (245, 72, 158)
                pygame.draw.polygon(surface, edge_col, pts, 2)
                # Brillo central en la púa
                pygame.draw.line(surface, (255, 185, 235), (int(bx), int(by - sh_h + 3)), (int(bx), int(by + 1)), 1)


class ShadowBarrier:
    """Ataque B del Jefe: muro temporal de sombras/púas que bloquea paso y disparos normales."""

    def __init__(
        self,
        x: float,
        y: float,
        angle: float,
        length: float = 250.0,
        thickness: float = BOSS_WALL_THICKNESS,
        telegraph_duration: float = BOSS_WALL_TELEGRAPH,
        solid_duration: float = BOSS_WALL_DURATION,
    ) -> None:
        pad = 64.0
        self.x = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, x))
        self.y = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, y))
        self.angle = angle
        self.half_length = length * 0.5
        self.half_thickness = thickness * 0.5
        self.cos_a = math.cos(angle)
        self.sin_a = math.sin(angle)
        self.telegraph_duration = max(0.05, telegraph_duration)
        self.solid_duration = max(0.05, solid_duration)
        self.timer = self.telegraph_duration
        self.state = "telegraph"  # "telegraph" | "solid"
        self.alive = True
        self.just_solidified = False
        self.just_expired = False

        # Picos dentados precalculados a lo largo de la barrera
        rng = random.Random(int(x * 13 + y * 29))
        self._teeth: list[tuple[float, float]] = []
        tooth_count = max(6, int(length // 26))
        for i in range(tooth_count):
            u = -self.half_length + (i + 0.5) * (length / tooth_count)
            h = rng.uniform(14.0, 24.0)
            self._teeth.append((u, h))

    @property
    def is_solid(self) -> bool:
        return self.alive and self.state == "solid"

    def update(self, dt: float) -> None:
        self.just_solidified = False
        self.just_expired = False
        if not self.alive:
            return
        self.timer -= dt
        if self.state == "telegraph" and self.timer <= 0.0:
            self.state = "solid"
            self.timer = self.solid_duration
            self.just_solidified = True
        elif self.state == "solid" and self.timer <= 0.0:
            self.alive = False
            self.just_expired = True

    def circle_collision(self, cx: float, cy: float, r: float) -> tuple[bool, float, float, float]:
        if not self.is_solid:
            return False, 0.0, 0.0, 0.0
        dx = cx - self.x
        dy = cy - self.y
        max_r = self.half_length + self.half_thickness + r + 4.0
        if dx * dx + dy * dy > max_r * max_r:
            return False, 0.0, 0.0, 0.0

        # Coordenadas locales del OBB
        lx = dx * self.cos_a + dy * self.sin_a
        ly = -dx * self.sin_a + dy * self.cos_a

        clamped_x = max(-self.half_length, min(self.half_length, lx))
        clamped_y = max(-self.half_thickness, min(self.half_thickness, ly))
        diff_x = lx - clamped_x
        diff_y = ly - clamped_y
        dist_sq = diff_x * diff_x + diff_y * diff_y

        if dist_sq == 0.0:
            # Centro dentro de la barrera: empujar por el eje de menor penetración
            pen_x = self.half_length - abs(lx)
            pen_y = self.half_thickness - abs(ly)
            if pen_y <= pen_x:
                lnx, lny = 0.0, (1.0 if ly >= 0.0 else -1.0)
                pen = pen_y + r
            else:
                lnx, lny = (1.0 if lx >= 0.0 else -1.0), 0.0
                pen = pen_x + r
            wnx = lnx * self.cos_a - lny * self.sin_a
            wny = lnx * self.sin_a + lny * self.cos_a
            return True, wnx, wny, pen

        if dist_sq < r * r:
            dist = math.sqrt(dist_sq)
            lnx = diff_x / dist
            lny = diff_y / dist
            wnx = lnx * self.cos_a - lny * self.sin_a
            wny = lnx * self.sin_a + lny * self.cos_a
            return True, wnx, wny, r - dist

        return False, 0.0, 0.0, 0.0

    def push_out_circle(self, entity: object) -> bool:
        hit, nx, ny, pen = self.circle_collision(entity.x, entity.y, entity.radius)
        if hit:
            entity.x += nx * (pen + 0.5)
            entity.y += ny * (pen + 0.5)
            return True
        return False

    def hits_bullet(self, bullet: Bullet) -> bool:
        if not self.is_solid:
            return False
        mid_x = (bullet.prev_x + bullet.x) * 0.5
        mid_y = (bullet.prev_y + bullet.y) * 0.5
        hit, _, _, _ = self.circle_collision(mid_x, mid_y, bullet.radius)
        if hit:
            return True
        hit, _, _, _ = self.circle_collision(bullet.x, bullet.y, bullet.radius)
        return hit

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.half_length + 40)
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        ax_x, ax_y = self.cos_a, self.sin_a
        n_x, n_y = -self.sin_a, self.cos_a

        if self.state == "telegraph":
            prog = 1.0 - max(0.0, self.timer / self.telegraph_duration)
            pulse = 0.55 + 0.45 * math.sin(elapsed_time * 18.0)
            col = (255, int(75 + 85 * pulse), 215)
            # Grieta punteada en el suelo
            dashes = 9
            step = (self.half_length * 2.0) / dashes
            for i in range(dashes):
                u0 = -self.half_length + i * step + 3.0
                u1 = u0 + step * 0.62
                p0 = (int(sx + ax_x * u0), int(sy + ax_y * u0))
                p1 = (int(sx + ax_x * u1), int(sy + ax_y * u1))
                pygame.draw.line(surface, col, p0, p1, 3)

            # Borde proyectado del futuro muro
            hl = self.half_length
            ht = self.half_thickness * (0.4 + 0.6 * prog)
            corners = [
                (int(sx - ax_x * hl - n_x * ht), int(sy - ax_y * hl - n_y * ht)),
                (int(sx + ax_x * hl - n_x * ht), int(sy + ax_y * hl - n_y * ht)),
                (int(sx + ax_x * hl + n_x * ht), int(sy + ax_y * hl + n_y * ht)),
                (int(sx - ax_x * hl + n_x * ht), int(sy - ax_y * hl + n_y * ht)),
            ]
            pygame.draw.polygon(surface, (195, 65, 225), corners, 1)
            return

        # Estado sólido (parpadea suavemente en los últimos 0.8 s)
        if self.timer < 0.8 and int(elapsed_time * 16) % 2 == 0:
            edge_col = (255, 165, 225)
        else:
            edge_col = (215, 72, 238)

        hl = self.half_length
        ht = self.half_thickness
        corners = [
            (int(sx - ax_x * hl - n_x * ht), int(sy - ax_y * hl - n_y * ht)),
            (int(sx + ax_x * hl - n_x * ht), int(sy + ax_y * hl - n_y * ht)),
            (int(sx + ax_x * hl + n_x * ht), int(sy + ax_y * hl + n_y * ht)),
            (int(sx - ax_x * hl + n_x * ht), int(sy - ax_y * hl + n_y * ht)),
        ]
        # Base oscura del muro
        pygame.draw.polygon(surface, (20, 9, 30), corners)
        pygame.draw.polygon(surface, edge_col, corners, 2)

        # Cresta dentada oscura de púas a lo largo de la barrera
        for u, h in self._teeth:
            cx = sx + ax_x * u
            cy = sy + ax_y * u
            p_left = (int(cx - ax_x * 9.0), int(cy - ax_y * 9.0))
            p_right = (int(cx + ax_x * 9.0), int(cy + ax_y * 9.0))
            p_tip = (int(cx), int(cy - h))
            pygame.draw.polygon(surface, (34, 12, 48), [p_left, p_tip, p_right])
            pygame.draw.polygon(surface, edge_col, [p_left, p_tip, p_right], 1)
            pygame.draw.line(surface, (255, 185, 240), (int(cx), int(cy)), p_tip, 1)


class Player:
    """Portador de la linterna prismática."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.radius = PLAYER_RADIUS
        self.speed = PLAYER_SPEED
        self.hp = PLAYER_MAX_HP
        self.max_hp = PLAYER_MAX_HP
        self.invuln_timer = 0.0
        self.fire_timer = 0.0
        self.aim_angle = 0.0
        self.selected_index = 0
        self.recoil_offset = 0.0

        self.energy = PRISM_MAX_ENERGY
        self.max_energy = PRISM_MAX_ENERGY
        self.regen_delay_timer = 0.0
        self.overheat_timer = 0.0
        self.switch_cooldown = 0.0
        self.in_puddle = False

        # Dash prismático
        self.dash_timer = 0.0
        self.dash_cooldown = 0.0
        self.dash_dx = 1.0
        self.dash_dy = 0.0
        self.dash_ghost_timer = 0.0
        self.dash_ghost_count = 0
        self.dash_ghosts: list[dict[str, object]] = []
        self.move_dir_x = 0.0
        self.move_dir_y = 0.0
        self.anim_time = 0.0
        self.facing_dir = "down"
        self.facing_right = True
        self.shoot_anim_timer = 0.0
        self._is_moving = False

        # Modo Arcoíris (Power-up temporal en Ronda 1) + escudo de 3 s de invulnerabilidad total
        self.rainbow_timer = 0.0
        self.rainbow_invuln_timer = 0.0
        self.rainbow_invuln_just_ended = False
        self.rainbow_trail_timer = 0.0
        self.rainbow_trail: list[dict[str, object]] = []
        self._rainbow_age = 0.0

        # Sobrecarga Prismática (Power-up Cian/Blanco eléctrico: 6.0 s sin sobrecalentamiento, sin CD de color y +25% vel. balas)
        self.overcharge_timer = 0.0
        # Pulso Blanco: destello radial dorado/blanco alrededor del jugador al activarlo
        self.white_pulse_aura_timer = 0.0

    @property
    def selected_channel(self) -> str:
        return CHANNEL_ORDER[self.selected_index]

    @property
    def selected_color(self) -> tuple[int, int, int]:
        return CHANNEL_COLORS[self.selected_channel]

    @property
    def is_dashing(self) -> bool:
        return self.dash_timer > 0.0

    @property
    def dash_ready(self) -> bool:
        return self.dash_cooldown <= 0.0 and self.dash_timer <= 0.0

    @property
    def dash_cooldown_ratio(self) -> float:
        if self.dash_cooldown <= 0.0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - (self.dash_cooldown / max(0.01, DASH_COOLDOWN))))

    @property
    def is_invulnerable(self) -> bool:
        return self.invuln_timer > 0.0 or self.dash_timer > 0.0 or self.rainbow_invuln_timer > 0.0

    @property
    def is_overheated(self) -> bool:
        return self.overheat_timer > 0.0 and not self.is_overcharged

    @property
    def is_overcharged(self) -> bool:
        return self.overcharge_timer > 0.0

    @property
    def overcharge_ratio(self) -> float:
        if self.overcharge_timer <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.overcharge_timer / max(0.01, OVERCHARGE_DURATION)))

    @property
    def energy_ratio(self) -> float:
        return max(0.0, min(1.0, self.energy / max(1.0, self.max_energy)))

    @property
    def is_rainbow(self) -> bool:
        return self.rainbow_timer > 0.0

    @property
    def is_rainbow_invulnerable(self) -> bool:
        return self.rainbow_invuln_timer > 0.0

    @property
    def rainbow_ratio(self) -> float:
        if self.rainbow_timer <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.rainbow_timer / max(0.01, RAINBOW_DURATION)))

    @property
    def rainbow_invuln_ratio(self) -> float:
        if self.rainbow_invuln_timer <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.rainbow_invuln_timer / max(0.01, RAINBOW_INVULN_DURATION)))

    def activate_rainbow(
        self,
        duration: float = RAINBOW_DURATION,
        invuln_duration: float = RAINBOW_INVULN_DURATION,
    ) -> None:
        self.rainbow_timer = max(self.rainbow_timer, duration)
        self.rainbow_invuln_timer = max(self.rainbow_invuln_timer, min(duration, invuln_duration))
        self.rainbow_invuln_just_ended = False

    def activate_overcharge(self, duration: float = OVERCHARGE_DURATION) -> None:
        self.overcharge_timer = max(self.overcharge_timer, duration)
        self.overheat_timer = 0.0
        self.energy = self.max_energy
        self.switch_cooldown = 0.0

    def trigger_white_pulse_aura(self, duration: float = 0.65) -> None:
        self.white_pulse_aura_timer = max(self.white_pulse_aura_timer, duration)

    def rainbow_color(self, elapsed_time: float, offset: float = 0.0) -> tuple[int, int, int]:
        return hsv_color((elapsed_time * 1.8 + offset) % 1.0, 0.92, 1.0)

    def select_channel(self, channel: str) -> bool:
        if (not self.is_overcharged and self.switch_cooldown > 0.0) or channel not in CHANNEL_ORDER:
            return False
        new_idx = CHANNEL_ORDER.index(channel)
        if new_idx == self.selected_index:
            return False
        self.selected_index = new_idx
        self.switch_cooldown = 0.0 if self.is_overcharged else COLOR_SWITCH_COOLDOWN
        return True

    def cycle_channel(self, step: int) -> bool:
        if (not self.is_overcharged and self.switch_cooldown > 0.0) or step == 0:
            return False
        self.selected_index = (self.selected_index + step) % len(CHANNEL_ORDER)
        self.switch_cooldown = 0.0 if self.is_overcharged else COLOR_SWITCH_COOLDOWN
        return True

    def try_dash(self, keys: pygame.key.ScancodeWrapper | None = None) -> bool:
        """Activa el dash prismático en dirección de movimiento (o hacia el cursor)."""
        if self.dash_cooldown > 0.0 or self.dash_timer > 0.0:
            return False

        dx, dy = 0.0, 0.0
        if keys is not None:
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy -= 1.0
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy += 1.0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx -= 1.0
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx += 1.0
        else:
            dx, dy = self.move_dir_x, self.move_dir_y

        length = math.hypot(dx, dy)
        if length > 0.01:
            self.dash_dx = dx / length
            self.dash_dy = dy / length
        else:
            self.dash_dx = math.cos(self.aim_angle)
            self.dash_dy = math.sin(self.aim_angle)

        self.dash_timer = DASH_DURATION
        self.dash_cooldown = DASH_COOLDOWN
        self.dash_ghost_timer = 0.0
        self.dash_ghost_count = 0
        self.in_puddle = False
        self._spawn_dash_ghost()
        return True

    def _spawn_dash_ghost(self) -> None:
        ch = CHANNEL_ORDER[self.dash_ghost_count % 3]
        self.dash_ghosts.append(
            {
                "x": self.x,
                "y": self.y,
                "angle": self.aim_angle,
                "dir": self.facing_dir,
                "lr": "right" if self.facing_right else "left",
                "channel": ch,
                "color": CHANNEL_COLORS[ch],
                "life": 0.24,
                "max_life": 0.24,
            }
        )
        self.dash_ghost_count += 1
        if len(self.dash_ghosts) > 4:
            self.dash_ghosts.pop(0)

    def refund_energy(self, amount: float) -> bool:
        """Reembolsa energía al purificar una sombra (no anula sobrecalentamiento)."""
        if self.is_overheated or amount <= 0.0:
            return False
        self.energy = min(self.max_energy, self.energy + amount)
        return True

    def heal(self, amount: int = 1) -> bool:
        """Restaura corazones hasta el máximo. Devuelve True si aumentó la vida."""
        if self.hp >= self.max_hp or amount <= 0:
            return False
        self.hp = min(self.max_hp, self.hp + amount)
        return True

    def update(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper,
        mouse_world_pos: tuple[float, float],
        pillars: list[PrismPillar] | None = None,
        speed_mult: float = 1.0,
        trees: list[Tree] | None = None,
        barriers: list[ShadowBarrier] | None = None,
    ) -> None:
        prev_x, prev_y = self.x, self.y
        self._rainbow_age += dt

        # Actualizar estela translúcida del dash
        for ghost in self.dash_ghosts:
            ghost["life"] = max(0.0, float(ghost["life"]) - dt)
        self.dash_ghosts = [g for g in self.dash_ghosts if float(g["life"]) > 0.0]

        # Actualizar Modo Arcoíris, escudo de 3 s y su estela continua
        self.rainbow_invuln_just_ended = False
        if self.rainbow_invuln_timer > 0.0:
            self.rainbow_invuln_timer = max(0.0, self.rainbow_invuln_timer - dt)
            if self.rainbow_invuln_timer <= 0.0:
                self.rainbow_invuln_just_ended = True

        for node in self.rainbow_trail:
            node["life"] = max(0.0, float(node["life"]) - dt)
        self.rainbow_trail = [n for n in self.rainbow_trail if float(n["life"]) > 0.0]

        if self.rainbow_timer > 0.0:
            self.rainbow_timer = max(0.0, self.rainbow_timer - dt)
            if self.rainbow_timer <= 0.0:
                self.rainbow_invuln_timer = 0.0
            self.rainbow_trail_timer += dt
            if self.rainbow_trail_timer >= 0.032:
                self.rainbow_trail_timer = 0.0
                self.rainbow_trail.append(
                    {
                        "x": self.x,
                        "y": self.y,
                        "color": self.rainbow_color(self._rainbow_age),
                        "life": 0.30,
                        "max_life": 0.30,
                    }
                )
                if len(self.rainbow_trail) > 14:
                    self.rainbow_trail.pop(0)

        if self.dash_cooldown > 0.0:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)

        move_x = 0.0
        move_y = 0.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move_y -= 1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move_y += 1.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move_x -= 1.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move_x += 1.0

        length = math.hypot(move_x, move_y)
        if length > 0.0:
            move_x /= length
            move_y /= length
        self.move_dir_x = move_x
        self.move_dir_y = move_y

        if self.dash_timer > 0.0:
            # Durante el dash ignora charcos de rumor y mantiene impulso veloz
            self.in_puddle = False
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.x += self.dash_dx * DASH_SPEED * dt
            self.y += self.dash_dy * DASH_SPEED * dt
            self.dash_ghost_timer += dt
            if self.dash_ghost_count < 3 and self.dash_ghost_timer >= DASH_DURATION / 3.0:
                self.dash_ghost_timer = 0.0
                self._spawn_dash_ghost()
        else:
            self.in_puddle = speed_mult < 0.99
            if length > 0.0:
                eff_speed = self.speed * speed_mult
                self.x += move_x * eff_speed * dt
                self.y += move_y * eff_speed * dt

        if pillars:
            for pillar in pillars:
                pillar.push_out_circle(self)
        if trees:
            for tree in trees:
                if tree.has_collision:
                    tree.push_out_circle(self)
        # Las barreras de sombras bloquean movimiento normal, pero el Dash prismático las atraviesa
        if barriers and not self.is_dashing:
            for barrier in barriers:
                barrier.push_out_circle(self)

        min_x = ARENA_LEFT + self.radius + 4
        max_x = ARENA_RIGHT - self.radius - 4
        min_y = ARENA_TOP + self.radius + 4
        max_y = ARENA_BOTTOM - self.radius - 4
        self.x = max(min_x, min(max_x, self.x))
        self.y = max(min_y, min(max_y, self.y))

        if dt > 1e-5:
            self.vx = (self.x - prev_x) / dt
            self.vy = (self.y - prev_y) / dt
        else:
            self.vx = 0.0
            self.vy = 0.0

        dx = mouse_world_pos[0] - self.x
        dy = mouse_world_pos[1] - self.y
        if dx != 0.0 or dy != 0.0:
            self.aim_angle = math.atan2(dy, dx)

        self._is_moving = (length > 0.01) or (self.dash_timer > 0.0)
        self.facing_dir = _angle_to_cardinal(self.aim_angle)
        if self.shoot_anim_timer > 0.0:
            self.facing_right = math.cos(self.aim_angle) >= 0.0
        elif self.dash_timer > 0.0:
            if abs(self.dash_dx) > 0.15:
                self.facing_right = self.dash_dx >= 0.0
            else:
                self.facing_right = math.cos(self.aim_angle) >= 0.0
        elif abs(move_x) > 0.10:
            self.facing_right = move_x >= 0.0
        else:
            self.facing_right = math.cos(self.aim_angle) >= 0.0
        self.anim_time += dt * (9.5 if self._is_moving else 5.2)

        if self.shoot_anim_timer > 0.0:
            self.shoot_anim_timer = max(0.0, self.shoot_anim_timer - dt)
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.fire_timer > 0.0:
            self.fire_timer = max(0.0, self.fire_timer - dt)
        if self.switch_cooldown > 0.0:
            self.switch_cooldown = max(0.0, self.switch_cooldown - dt)
        if self.recoil_offset > 0.0:
            self.recoil_offset = max(0.0, self.recoil_offset - 28.0 * dt)

        if self.overcharge_timer > 0.0:
            self.overcharge_timer = max(0.0, self.overcharge_timer - dt)
            self.overheat_timer = 0.0
            self.energy = self.max_energy
            self.switch_cooldown = 0.0
        if self.white_pulse_aura_timer > 0.0:
            self.white_pulse_aura_timer = max(0.0, self.white_pulse_aura_timer - dt)

        if self.overheat_timer > 0.0:
            self.overheat_timer = max(0.0, self.overheat_timer - dt)
            recovery = 1.0 - (self.overheat_timer / max(0.01, PRISM_OVERHEAT_DURATION))
            self.energy = self.max_energy * recovery
        else:
            if self.regen_delay_timer > 0.0:
                self.regen_delay_timer = max(0.0, self.regen_delay_timer - dt)
            elif self.energy < self.max_energy:
                self.energy = min(self.max_energy, self.energy + PRISM_REGEN_RATE * dt)

    def try_shoot(self) -> tuple[Bullet | None, bool]:
        if self.is_overheated or self.fire_timer > 0.0:
            return None, False

        self.fire_timer = PLAYER_FIRE_COOLDOWN
        self.shoot_anim_timer = 0.18
        self.facing_right = math.cos(self.aim_angle) >= 0.0
        self.recoil_offset = 4.5

        just_overheated = False
        if self.is_overcharged:
            self.energy = self.max_energy
            self.overheat_timer = 0.0
        else:
            self.energy = max(0.0, self.energy - PRISM_SHOT_COST)
            self.regen_delay_timer = PRISM_REGEN_DELAY
            if self.energy <= 0.0:
                self.overheat_timer = PRISM_OVERHEAT_DURATION
                just_overheated = True

        muzzle_dist = self.radius + 8
        bx = self.x + math.cos(self.aim_angle) * muzzle_dist
        by = self.y + math.sin(self.aim_angle) * muzzle_dist
        bullet_speed = PLAYER_BULLET_SPEED * (OVERCHARGE_BULLET_SPEED_MULT if self.is_overcharged else 1.0)
        vx = math.cos(self.aim_angle) * bullet_speed
        vy = math.sin(self.aim_angle) * bullet_speed
        bullet = Bullet(bx, by, vx, vy, channel=self.selected_channel, is_enemy=False)
        return bullet, just_overheated

    def take_damage(self, amount: int = 1) -> bool:
        if self.is_invulnerable or self.hp <= 0:
            return False
        self.hp = max(0, self.hp - max(1, int(amount)))
        self.invuln_timer = PLAYER_INVULN_DURATION
        return True

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        cam_x, cam_y = cam_offset

        # Estela continua del Modo Arcoíris
        for node in self.rainbow_trail:
            nx = int(float(node["x"]) - cam_x)
            ny = int(float(node["y"]) - cam_y)
            ratio = float(node["life"]) / max(0.01, float(node["max_life"]))
            r = max(3, int(self.radius * (0.45 + 0.55 * ratio)))
            col = node["color"]
            t_surf = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(t_surf, (*col, int(155 * ratio)), (r + 1, r + 1), r)
            surface.blit(t_surf, (nx - r - 1, ny - r - 1))

        # Estela de 3 siluetas translúcidas del dash prismático
        assets = get_sprite_assets() if USE_PIXEL_ART_CHARACTERS else None
        use_pixel_player = bool(assets is not None and assets.has_player)
        for ghost in self.dash_ghosts:
            gx = float(ghost["x"]) - cam_x
            gy = float(ghost["y"]) - cam_y
            ratio = float(ghost["life"]) / max(0.01, float(ghost["max_life"]))
            alpha = int(155 * ratio)
            if use_pixel_player and assets is not None:
                g_dir = str(ghost.get("lr", "right")) if assets.has_custom_player else str(ghost.get("dir", self.facing_dir))
                g_ch = str(ghost.get("channel", "r"))
                g_spr = assets.player_dash_ghosts.get(g_dir, {}).get(g_ch)
                if g_spr is not None:
                    g_spr.set_alpha(alpha)
                    y_off = (g_spr.get_height() - 22) if assets.has_custom_player else (g_spr.get_height() // 2 + 4)
                    surface.blit(g_spr, (int(gx) - g_spr.get_width() // 2, int(gy) - y_off))
                    continue
            g_angle = float(ghost["angle"])
            g_col = ghost["color"]
            g_size = 56
            g_surf = pygame.Surface((g_size, g_size), pygame.SRCALPHA)
            half = g_size // 2
            cloak = _rotate_points(
                [(13, 0), (4, -14), (-11, -13), (-16, 0), (-11, 13), (4, 14)],
                g_angle,
                half,
                half,
            )
            tip = _rotate_points([(23, 0), (13, -6), (9, 0), (13, 6)], g_angle, half, half)
            pygame.draw.polygon(g_surf, (*g_col, alpha), cloak)
            pygame.draw.polygon(g_surf, (255, 255, 255, int(alpha * 0.75)), cloak, 1)
            pygame.draw.polygon(g_surf, (*g_col, min(255, int(alpha * 1.15))), tip)
            surface.blit(g_surf, (int(gx) - half, int(gy) - half))

        if self.invuln_timer > 0.0 and not self.is_dashing and int(elapsed_time * 16) % 2 == 0:
            return

        ox = self.x - math.cos(self.aim_angle) * self.recoil_offset - cam_x
        oy = self.y - math.sin(self.aim_angle) * self.recoil_offset - cam_y
        rainbow_col = self.rainbow_color(elapsed_time) if self.is_rainbow else None
        color = COLOR_PURE_WHITE if self.is_dashing else (
            rainbow_col
            if rainbow_col is not None
            else (
                (84, 248, 255)
                if self.is_overcharged
                else (
                    COLOR_DANGER
                    if (self.is_overheated and int(elapsed_time * 14) % 2 == 0)
                    else self.selected_color
                )
            )
        )
        breathe = 1.0 + 0.04 * math.sin(elapsed_time * 4.5)

        aura_r = int((self.radius + (22 if self.is_rainbow else (18 if self.is_dashing else 14))) * breathe)
        aura = pygame.Surface((aura_r * 2 + 2, aura_r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(
            aura,
            (*color, 95 if self.is_rainbow else (72 if self.is_dashing else 44)),
            (aura_r + 1, aura_r + 1),
            aura_r,
        )
        surface.blit(aura, (int(ox) - aura_r - 1, int(oy) - aura_r - 1))

        # Haz suave proyectado desde el prisma frontal
        beam_r = 34
        beam_surf = pygame.Surface((beam_r * 2, beam_r * 2), pygame.SRCALPHA)
        beam_pts = _rotate_points([(12, -3), (30, -10), (30, 10), (12, 3)], self.aim_angle, beam_r, beam_r)
        pygame.draw.polygon(beam_surf, (*color, 44), beam_pts)
        surface.blit(beam_surf, (int(ox) - beam_r, int(oy) - beam_r))

        if use_pixel_player and assets is not None:
            if assets.has_custom_player:
                lr_key = "right" if self.facing_right else "left"
                if self.is_dashing:
                    frames = assets.player_anims["dash"][lr_key]
                    prog = 1.0 - max(0.0, min(1.0, self.dash_timer / max(0.01, DASH_DURATION)))
                    frame = frames[min(len(frames) - 1, int(prog * len(frames)))]
                elif self.shoot_anim_timer > 0.0:
                    shoot_lr = "right" if math.cos(self.aim_angle) >= 0.0 else "left"
                    frames = assets.player_anims["shoot"][shoot_lr]
                    prog = 1.0 - max(0.0, min(1.0, self.shoot_anim_timer / 0.18))
                    frame = frames[min(len(frames) - 1, int(prog * len(frames)))]
                elif self._is_moving:
                    frames = assets.player_anims["walk"][lr_key]
                    frame = frames[int(self.anim_time) % len(frames)]
                else:
                    frames = assets.player_anims["idle"][lr_key]
                    frame = frames[int(self.anim_time) % len(frames)]
                fw, fh = frame.get_size()
                # Sombra suave a los pies (alineada con el recorte por base del sprite)
                pygame.draw.ellipse(surface, (8, 12, 16), (int(ox) - 14, int(oy) + 14, 28, 9))
                surface.blit(frame, (int(ox) - fw // 2, int(oy) - fh + 22))
            else:
                anim_key = "walk" if self._is_moving else "idle"
                frames = assets.player_anims[anim_key].get(self.facing_dir, assets.player_anims[anim_key]["down"])
                frame = frames[int(self.anim_time) % len(frames)]
                fw, fh = frame.get_size()
                # Sombra suave a los pies
                pygame.draw.ellipse(surface, (8, 12, 16), (int(ox) - 13, int(oy) + 12, 26, 9))
                surface.blit(frame, (int(ox) - fw // 2, int(oy) - fh // 2 - 4))
            # Prisma luminoso indicador del color activo apuntando siempre hacia el cursor
            crystal_pts = _rotate_points([(28, 0), (19, -5), (14, 0), (19, 5)], self.aim_angle, ox, oy)
            pygame.draw.polygon(surface, color, crystal_pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, crystal_pts, 1)
            prism_tip = _rotate_points([(21, 0)], self.aim_angle, ox, oy)[0]
            pygame.draw.circle(surface, COLOR_PURE_WHITE, prism_tip, 2)
        else:
            cloak_pts = _rotate_points(
                [(13, 0), (4, -14), (-11, -13), (-16, 0), (-11, 13), (4, 14)],
                self.aim_angle,
                ox,
                oy,
            )
            body_fill = (
                tuple(max(30, int(c * 0.45)) for c in rainbow_col)
                if rainbow_col is not None
                else (26, 29, 44)
            )
            body_rim = (
                rainbow_col
                if rainbow_col is not None
                else (COLOR_PURE_WHITE if self.is_dashing else (215, 224, 245))
            )
            pygame.draw.polygon(surface, body_fill, cloak_pts)
            pygame.draw.polygon(surface, body_rim, cloak_pts, 2)

            crystal_pts = _rotate_points([(24, 0), (14, -6), (9, 0), (14, 6)], self.aim_angle, ox, oy)
            pygame.draw.polygon(surface, color, crystal_pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, crystal_pts, 1)

            core_pts = _rotate_points([(7, 0), (-4, -6), (-8, 0), (-4, 6)], self.aim_angle, ox, oy)
            pygame.draw.polygon(surface, color, core_pts)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(ox), int(oy)), 3)

    def draw_status_overlay(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        font: pygame.font.Font,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        ix = int(self.x - cam_offset[0])
        iy = int(self.y - cam_offset[1])

        if self.in_puddle:
            r = self.radius + 5 + int(2 * math.sin(elapsed_time * 10.0))
            pygame.draw.circle(surface, (190, 85, 245), (ix, iy), r, 2)

        # Anillo multicolor de tiempo restante del Modo Arcoíris (+ escudo blanco-dorado en los primeros 3 s)
        if self.is_rainbow:
            arc_r = self.radius + 12
            arc_rect = pygame.Rect(ix - arc_r, iy - arc_r, arc_r * 2, arc_r * 2)
            ratio = self.rainbow_ratio
            segs = 12
            active_segs = max(1, int(math.ceil(segs * ratio)))
            start_base = math.pi * 0.5
            seg_span = (math.tau * ratio) / active_segs
            for i in range(active_segs):
                a0 = start_base + i * seg_span
                a1 = a0 + seg_span + 0.04
                col = hsv_color((elapsed_time * 1.6 + i / float(segs)) % 1.0, 0.92, 1.0)
                pygame.draw.arc(surface, col, arc_rect, a0, a1, 3)

            # Motas prismáticas orbitando alrededor del jugador
            for k in range(3):
                ang = elapsed_time * 5.2 + k * (math.tau / 3.0)
                mx = int(ix + math.cos(ang) * (arc_r + 4))
                my = int(iy + math.sin(ang) * (arc_r + 4))
                mcol = hsv_color((elapsed_time * 1.4 + k / 3.0) % 1.0, 0.92, 1.0)
                pygame.draw.circle(surface, mcol, (mx, my), 3)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (mx, my), 1)

            if self.is_rainbow_invulnerable:
                pulse = 0.5 + 0.5 * math.sin(elapsed_time * 14.0)
                sh_r = self.radius + 18 + int(2.5 * pulse)
                shield_surf = pygame.Surface((sh_r * 2 + 8, sh_r * 2 + 8), pygame.SRCALPHA)
                sc = sh_r + 4
                pygame.draw.circle(shield_surf, (255, 240, 170, int(48 + 34 * pulse)), (sc, sc), sh_r)
                pygame.draw.circle(shield_surf, (255, 224, 118, int(215 + 35 * pulse)), (sc, sc), sh_r, 3)
                pygame.draw.circle(shield_surf, (255, 255, 255, 235), (sc, sc), sh_r - 3, 1)
                surface.blit(shield_surf, (ix - sc, iy - sc))

        # Anillo eléctrico Cian/Blanco y chispas de Sobrecarga Prismática
        if self.is_overcharged:
            oc_r = self.radius + (22 if self.is_rainbow else 14)
            oc_rect = pygame.Rect(ix - oc_r, iy - oc_r, oc_r * 2, oc_r * 2)
            oc_col = (100, 248, 255) if int(elapsed_time * 16) % 2 == 0 else COLOR_PURE_WHITE
            start_a = math.pi * 0.5
            end_a = start_a + math.tau * self.overcharge_ratio
            pygame.draw.arc(surface, oc_col, oc_rect, start_a, end_a, 2)
            # Chispas eléctricas zigzagueantes alrededor del prisma
            tick = int(elapsed_time * 18.0)
            for k in range(4):
                a0 = elapsed_time * 4.5 + k * (math.tau / 4.0) + (tick % 3) * 0.25
                a1 = a0 + 0.48
                am = (a0 + a1) * 0.5
                r_mid = oc_r + (5 if ((tick + k) % 2 == 0) else -4)
                p0 = (int(ix + math.cos(a0) * oc_r), int(iy + math.sin(a0) * oc_r))
                pm = (int(ix + math.cos(am) * r_mid), int(iy + math.sin(am) * r_mid))
                p1 = (int(ix + math.cos(a1) * oc_r), int(iy + math.sin(a1) * oc_r))
                pygame.draw.lines(surface, (62, 242, 255), False, [p0, pm, p1], 2)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, pm, 2)

        # Halo radiante dorado/blanco al disparar Pulso Blanco
        if self.white_pulse_aura_timer > 0.0:
            wp_ratio = max(0.0, min(1.0, self.white_pulse_aura_timer / 0.65))
            wp_r = int(self.radius + 14 + (1.0 - wp_ratio) * 34)
            wp_surf = pygame.Surface((wp_r * 2 + 12, wp_r * 2 + 12), pygame.SRCALPHA)
            wc = wp_r + 6
            pygame.draw.circle(wp_surf, (255, 242, 165, int(90 * wp_ratio)), (wc, wc), wp_r, 3)
            for i in range(8):
                ang = elapsed_time * 3.0 + i * (math.tau / 8.0)
                p_in = (int(wc + math.cos(ang) * (wp_r * 0.45)), int(wc + math.sin(ang) * (wp_r * 0.45)))
                p_out = (int(wc + math.cos(ang) * wp_r), int(wc + math.sin(ang) * wp_r))
                pygame.draw.line(wp_surf, (255, 252, 225, int(215 * wp_ratio)), p_in, p_out, 2)
            surface.blit(wp_surf, (ix - wc, iy - wc))

        # Barra de energía del prisma
        bar_w, bar_h = 40, 5
        bx = ix - bar_w // 2
        by = iy + self.radius + 9
        bg_rect = pygame.Rect(bx - 1, by - 1, bar_w + 2, bar_h + 2)
        pygame.draw.rect(surface, (12, 14, 22), bg_rect, border_radius=3)

        fill_w = int(bar_w * self.energy_ratio)
        if self.is_overcharged:
            fill_col = (80, 248, 255) if int(elapsed_time * 12) % 2 == 0 else COLOR_PURE_WHITE
            border_col = (120, 248, 255)
        elif self.is_overheated:
            fill_col = COLOR_DANGER if int(elapsed_time * 14) % 2 == 0 else COLOR_WARNING
            border_col = COLOR_DANGER
        elif self.energy_ratio <= 0.28:
            fill_col = COLOR_WARNING
            border_col = (130, 110, 70)
        else:
            fill_col = self.selected_color
            border_col = (85, 95, 125)

        if fill_w > 0:
            pygame.draw.rect(surface, fill_col, (bx, by, fill_w, bar_h), border_radius=2)
        pygame.draw.rect(surface, border_col, bg_rect, 1, border_radius=3)

        # Micro-barra de recarga del dash prismático
        d_by = by + bar_h + 4
        d_bg = pygame.Rect(bx, d_by, bar_w, 3)
        pygame.draw.rect(surface, (18, 22, 34), d_bg, border_radius=2)
        d_fill_w = int(bar_w * self.dash_cooldown_ratio)
        d_col = (150, 240, 255) if self.dash_ready else (92, 118, 152)
        if d_fill_w > 0:
            pygame.draw.rect(surface, d_col, (bx, d_by, d_fill_w, 3), border_radius=2)

        if self.is_overheated:
            warn_col = COLOR_DANGER if int(elapsed_time * 12) % 2 == 0 else COLOR_WARNING
            lbl = font.render("SOBRECALENTADO", True, warn_col)
            surface.blit(lbl, lbl.get_rect(midtop=(ix, d_by + 6)))


class Enemy:
    """Sombra enemiga ('chase', 'zigzag', 'voice', 'carrier', 'viral', 'mini_echo' o 'jumper')."""

    def __init__(
        self,
        x: float,
        y: float,
        speed: float,
        behavior: str = "chase",
        preloaded_channels: tuple[str, str] | None = None,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        if behavior == "viral":
            self.radius = VIRAL_ECHO_RADIUS
        elif behavior == "mini_echo":
            self.radius = MINI_ECHO_RADIUS
        else:
            self.radius = ENEMY_RADIUS
        self.speed = speed
        self.behavior = behavior
        rgb_dur = MINI_ECHO_RGB_DURATION if behavior == "mini_echo" else ENEMY_RGB_CHANNEL_DURATION
        self.rgb = RGBChannels(rgb_dur)
        self.alive = True
        self.purifying = False
        self.purify_timer = 0.0
        self.purified_by_chain = False
        self.spawn_invuln_timer = MINI_ECHO_SPAWN_INVULN if behavior == "mini_echo" else 0.0
        self.phase_offset = random.uniform(0.0, math.tau)
        self.flank_angle = random.uniform(0.0, math.tau)
        self.wobble_freq = random.uniform(2.6, 4.2)
        self.age = 0.0
        self.facing_angle = 0.0
        self.look_angle = 0.0
        self.facing_right = True
        self.dist_to_player = 999.0
        self.shoot_release_timer = 0.0
        self.hit_pulse = 0.0
        if behavior == "viral":
            self.zigzag_freq = random.uniform(5.8, 7.2)
            self.zigzag_amp = random.uniform(1.05, 1.32)
        elif behavior == "mini_echo":
            self.zigzag_freq = random.uniform(6.4, 8.2)
            self.zigzag_amp = random.uniform(0.55, 0.80)
        else:
            self.zigzag_freq = random.uniform(4.2, 5.6)
            self.zigzag_amp = random.uniform(0.62, 0.90)

        # Mini-Eco nace pre-cargado con 2 colores primarios aleatorios (Amarillo, Cian o Magenta)
        if behavior == "mini_echo":
            pair = preloaded_channels if preloaded_channels is not None else tuple(random.sample(CHANNEL_ORDER, 2))
            for ch in pair:
                if ch in self.rgb.timers:
                    self.rgb.timers[ch] = MINI_ECHO_RGB_DURATION

        self.kb_vx = 0.0
        self.kb_vy = 0.0
        self.dash_timer = 0.0
        self.dash_vx = 0.0
        self.dash_vy = 0.0
        self.dark_flash_timer = 0.0
        self.freeze_timer = 0.0
        self.magnet_timer = 0.0
        self.secondary_cooldowns: dict[str, float] = {
            "cyan": 0.0,
            "magenta": 0.0,
            "yellow": 0.0,
        }

        self.strafe_dir = random.choice((-1.0, 1.0))
        self.strafe_timer = random.uniform(1.6, 2.8)
        self.shoot_timer = random.uniform(1.1, VOICE_SHOOT_COOLDOWN)
        self.telegraph_timer = 0.0

    def apply_knockback(self, dir_x: float, dir_y: float) -> None:
        if self.purifying or not self.alive or self.dash_timer > 0.0:
            return
        self.x += dir_x * RED_KNOCKBACK_NUDGE
        self.y += dir_y * RED_KNOCKBACK_NUDGE
        self.vx = self.vx * 0.25 + dir_x * RED_KNOCKBACK_IMPULSE
        self.vy = self.vy * 0.25 + dir_y * RED_KNOCKBACK_IMPULSE
        self.kb_vx = dir_x * RED_KNOCKBACK_IMPULSE * 0.45
        self.kb_vy = dir_y * RED_KNOCKBACK_IMPULSE * 0.45
        self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
        self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))

    def apply_color(
        self,
        channel: str,
        from_chain: bool = False,
        player_pos: tuple[float, float] | None = None,
    ) -> tuple[bool, str | None]:
        if self.purifying or not self.alive or self.spawn_invuln_timer > 0.0:
            return False, None

        # Repetir color activo: conserva la combinación RGB actual y lanza un dash hacia el jugador
        if not from_chain and self.rgb.is_active(channel):
            self.freeze_timer = 0.0
            self.kb_vx = 0.0
            self.kb_vy = 0.0
            self.dark_flash_timer = 0.28
            self.dash_timer = REPEAT_DASH_DURATION

            if player_pos is not None:
                dx = player_pos[0] - self.x
                dy = player_pos[1] - self.y
                dist = math.hypot(dx, dy)
                if dist > 0.001:
                    self.dash_vx = (dx / dist) * REPEAT_DASH_SPEED
                    self.dash_vy = (dy / dist) * REPEAT_DASH_SPEED
                    self.facing_angle = math.atan2(dy, dx)
                else:
                    self.dash_vx = math.cos(self.facing_angle) * REPEAT_DASH_SPEED
                    self.dash_vy = math.sin(self.facing_angle) * REPEAT_DASH_SPEED
            else:
                self.dash_vx = math.cos(self.facing_angle) * REPEAT_DASH_SPEED
                self.dash_vy = math.sin(self.facing_angle) * REPEAT_DASH_SPEED
            return False, "repeated"

        self.hit_pulse = 0.14
        completed = self.rgb.activate(channel)
        if completed:
            self.purifying = True
            self.purify_timer = ENEMY_PURIFY_FLASH_TIME
            self.purified_by_chain = from_chain
            self.freeze_timer = 0.0
            self.magnet_timer = 0.0
            self.dash_timer = 0.0
            return True, None

        triggered_reaction: str | None = None
        if self.rgb.active_count() == 2:
            if self.rgb.is_active("g") and self.rgb.is_active("b"):
                combo = "cyan"
            elif self.rgb.is_active("r") and self.rgb.is_active("b"):
                combo = "magenta"
            else:
                combo = "yellow"

            if self.secondary_cooldowns[combo] <= 0.0:
                self.secondary_cooldowns[combo] = SECONDARY_REACTION_COOLDOWN
                triggered_reaction = combo
                if combo == "cyan":
                    self.freeze_timer = CYAN_FREEZE_DURATION
                    self.kb_vx = 0.0
                    self.kb_vy = 0.0
                    self.dash_timer = 0.0
                elif combo == "magenta":
                    self.magnet_timer = MAGENTA_PULL_DURATION

        return False, triggered_reaction

    @property
    def is_airborne(self) -> bool:
        return False

    @property
    def is_spawn_invulnerable(self) -> bool:
        return self.spawn_invuln_timer > 0.0

    def _try_mirror_bank_shot(
        self,
        player: Player,
        pillars: list[PrismPillar] | None,
    ) -> tuple[float, float] | None:
        """Busca un espejo cercano con ángulo favorable para disparar un tiro de rebote."""
        if not pillars or random.random() > VOICE_BANK_SHOT_CHANCE:
            return None

        best_hit: tuple[float, float] | None = None
        best_total_dist = 620.0

        for mirror in pillars:
            mdist = math.hypot(mirror.x - self.x, mirror.y - self.y)
            if mdist < 65.0 or mdist > 390.0:
                continue

            nx, ny = mirror.mirror_normal
            ax, ay = mirror.mirror_axis
            d_self = (self.x - mirror.x) * nx + (self.y - mirror.y) * ny
            d_player = (player.x - mirror.x) * nx + (player.y - mirror.y) * ny

            # Tirador y jugador deben estar del mismo lado de la cara reflectante
            if d_self * d_player <= 0.0:
                continue
            if abs(d_self) < 32.0 or abs(d_player) < 32.0:
                continue

            # Imagen reflejada del jugador respecto al plano del espejo
            rx = player.x - 2.0 * d_player * nx
            ry = player.y - 2.0 * d_player * ny
            vx = rx - self.x
            vy = ry - self.y
            denom = vx * nx + vy * ny
            if abs(denom) < 1e-4:
                continue
            t = -d_self / denom
            if not (0.05 < t < 0.95):
                continue

            hx = self.x + vx * t
            hy = self.y + vy * t
            along = (hx - mirror.x) * ax + (hy - mirror.y) * ay
            if abs(along) > mirror.half_length * 0.72:
                continue

            vlen = math.hypot(vx, vy)
            if vlen < 1e-3:
                continue
            inc_cos = abs(denom) / vlen
            if inc_cos < 0.28:
                continue

            total_d = math.hypot(hx - self.x, hy - self.y) + math.hypot(player.x - hx, player.y - hy)
            if total_d < best_total_dist:
                best_total_dist = total_d
                best_hit = (hx, hy)

        return best_hit

    def _fire_predictive_shot(
        self,
        player: Player,
        pillars: list[PrismPillar] | None = None,
    ) -> Bullet:
        bank_target = self._try_mirror_bank_shot(player, pillars)
        if bank_target is not None:
            target_x, target_y = bank_target
        else:
            dist = math.hypot(player.x - self.x, player.y - self.y)
            lead_t = min(0.85, dist / max(1.0, VOICE_BULLET_SPEED)) * VOICE_LEAD_FACTOR
            target_x = player.x + player.vx * lead_t
            target_y = player.y + player.vy * lead_t
        ang = math.atan2(target_y - self.y, target_x - self.x)
        sx = self.x + math.cos(ang) * (self.radius + 6)
        sy = self.y + math.sin(ang) * (self.radius + 6)
        return Bullet(
            sx,
            sy,
            math.cos(ang) * VOICE_BULLET_SPEED,
            math.sin(ang) * VOICE_BULLET_SPEED,
            channel=None,
            is_enemy=True,
            radius=7,
            leaves_puddle=False,
        )

    def update(
        self,
        dt: float,
        player: Player,
        neighbors: list[Enemy],
        pillars: list[PrismPillar] | None = None,
        trees: list[Tree] | None = None,
    ) -> tuple[bool, Bullet | None]:
        self.age += dt
        # Mirada direccional activa hacia el jugador (incluso al esquivar o frenar)
        ldx = player.x - self.x
        ldy = player.y - self.y
        if abs(ldx) > 0.001 or abs(ldy) > 0.001:
            self.look_angle = math.atan2(ldy, ldx)
        if self.spawn_invuln_timer > 0.0:
            self.spawn_invuln_timer = max(0.0, self.spawn_invuln_timer - dt)
        if self.hit_pulse > 0.0:
            self.hit_pulse = max(0.0, self.hit_pulse - dt)
        if self.dark_flash_timer > 0.0:
            self.dark_flash_timer = max(0.0, self.dark_flash_timer - dt)

        for key in self.secondary_cooldowns:
            if self.secondary_cooldowns[key] > 0.0:
                self.secondary_cooldowns[key] = max(0.0, self.secondary_cooldowns[key] - dt)

        if self.magnet_timer > 0.0:
            self.magnet_timer = max(0.0, self.magnet_timer - dt)

        if self.purifying:
            self.purify_timer -= dt
            if self.purify_timer <= 0.0:
                self.alive = False
                return True, None
            return False, None

        self.rgb.update(dt)

        if self.freeze_timer > 0.0:
            self.freeze_timer = max(0.0, self.freeze_timer - dt)
            self.vx *= max(0.0, 1.0 - 12.0 * dt)
            self.vy *= max(0.0, 1.0 - 12.0 * dt)
            self.kb_vx = 0.0
            self.kb_vy = 0.0
            self.telegraph_timer = 0.0
            return False, None

        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.vx = self.dash_vx
            self.vy = self.dash_vy
            self.x += self.dash_vx * dt
            self.y += self.dash_vy * dt
            if pillars:
                for pillar in pillars:
                    pillar.push_out_circle(self)
            if trees:
                for tree in trees:
                    tree.push_out_circle(self)
            self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
            self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))
            return False, None

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)
        self.dist_to_player = dist
        if self.shoot_release_timer > 0.0:
            self.shoot_release_timer = max(0.0, self.shoot_release_timer - dt)
        if dist > 0.001:
            dir_x = dx / dist
            dir_y = dy / dist
        else:
            dir_x, dir_y = 0.0, 0.0

        fired_bullet: Bullet | None = None

        if self.behavior == "voice":
            self.strafe_timer -= dt
            if self.strafe_timer <= 0.0:
                self.strafe_dir *= -1.0
                self.strafe_timer = random.uniform(1.6, 2.8)
            perp_x = -dir_y * self.strafe_dir
            perp_y = dir_x * self.strafe_dir
            if dist > VOICE_PREFERRED_DIST_MAX:
                move_x = dir_x * 0.85 + perp_x * 0.35
                move_y = dir_y * 0.85 + perp_y * 0.35
            elif dist < VOICE_PREFERRED_DIST_MIN:
                move_x = -dir_x * 0.72 + perp_x * 0.65
                move_y = -dir_y * 0.72 + perp_y * 0.65
            else:
                move_x = perp_x * 0.92 + dir_x * 0.12
                move_y = perp_y * 0.92 + dir_y * 0.12
            mlen = math.hypot(move_x, move_y)
            if mlen > 0.001:
                move_x /= mlen
                move_y /= mlen

            if self.telegraph_timer > 0.0:
                self.telegraph_timer -= dt
                if self.telegraph_timer <= 0.0:
                    fired_bullet = self._fire_predictive_shot(player, pillars)
                    self.shoot_timer = VOICE_SHOOT_COOLDOWN
                    self.shoot_release_timer = 0.26
                    if fired_bullet is not None and abs(fired_bullet.vx) > 4.0:
                        self.facing_right = fired_bullet.vx >= 0.0
            else:
                self.shoot_timer -= dt
                if self.shoot_timer <= 0.0 and dist < 520.0:
                    self.telegraph_timer = 0.32
        elif self.behavior == "carrier":
            # Enemigo Portador: movimiento ligeramente evasivo que invita al jugador a perseguirlo
            self.strafe_timer -= dt
            if self.strafe_timer <= 0.0:
                self.strafe_dir *= -1.0
                self.strafe_timer = random.uniform(1.4, 2.5)
            perp_x = -dir_y * self.strafe_dir
            perp_y = dir_x * self.strafe_dir

            if dist < 290.0:
                move_x = -dir_x * 0.70 + perp_x * 0.72
                move_y = -dir_y * 0.70 + perp_y * 0.72
            elif dist > 460.0:
                move_x = dir_x * 0.55 + perp_x * 0.80
                move_y = dir_y * 0.55 + perp_y * 0.80
            else:
                move_x = -dir_x * 0.25 + perp_x * 0.96
                move_y = -dir_y * 0.25 + perp_y * 0.96

            # Fuerza suave de retorno desde los bordes para no quedar arrinconado
            edge_pad = 150.0
            if self.x < ARENA_LEFT + edge_pad:
                move_x += 0.85
            elif self.x > ARENA_RIGHT - edge_pad:
                move_x -= 0.85
            if self.y < ARENA_TOP + edge_pad:
                move_y += 0.85
            elif self.y > ARENA_BOTTOM - edge_pad:
                move_y -= 0.85

            mlen = math.hypot(move_x, move_y)
            if mlen > 0.001:
                move_x /= mlen
                move_y /= mlen
        else:
            # Flanqueo por ángulo propio (Offset Pursuit) a >140 px; ataque directo al acercarse
            if dist > FLANK_SWITCH_DISTANCE:
                target_x = max(
                    ARENA_LEFT + self.radius,
                    min(ARENA_RIGHT - self.radius, player.x + math.cos(self.flank_angle) * FLANK_OFFSET_DISTANCE),
                )
                target_y = max(
                    ARENA_TOP + self.radius,
                    min(ARENA_BOTTOM - self.radius, player.y + math.sin(self.flank_angle) * FLANK_OFFSET_DISTANCE),
                )
            else:
                target_x = player.x
                target_y = player.y

            tdx = target_x - self.x
            tdy = target_y - self.y
            tdist = math.hypot(tdx, tdy)
            if tdist > 0.001:
                move_x = tdx / tdist
                move_y = tdy / tdist
            else:
                move_x, move_y = dir_x, dir_y

            # Ligera oscilación sinusoidal perpendicular (más marcada en Eco Viral y zigzag)
            if dist > 28.0:
                perp_x = -move_y
                perp_y = move_x
                if self.behavior in ("zigzag", "viral", "mini_echo"):
                    wave = math.sin(self.age * self.zigzag_freq + self.phase_offset) * self.zigzag_amp
                else:
                    wave = math.sin(self.age * self.wobble_freq + self.phase_offset) * ENEMY_WOBBLE_AMPLITUDE
                move_x += perp_x * wave
                move_y += perp_y * wave
                mlen = math.hypot(move_x, move_y)
                if mlen > 0.001:
                    move_x /= mlen
                    move_y /= mlen

        # Separación inversamente proporcional a la distancia + atracción Magenta (optimizado con dist^2)
        sep_x = 0.0
        sep_y = 0.0
        pull_x = 0.0
        pull_y = 0.0
        sep_r_sq = SEPARATION_RADIUS * SEPARATION_RADIUS
        estruendo_sep_r_sq = ESTRUENDO_SEPARATION_RADIUS * ESTRUENDO_SEPARATION_RADIUS
        is_self_estruendo = self.behavior == "jumper"
        mag_r_sq = MAGENTA_PULL_RADIUS * MAGENTA_PULL_RADIUS
        mag_min_sq = 24.0 * 24.0
        for other in neighbors:
            if other is self or not other.alive or other.purifying or other.is_airborne:
                continue
            odx = self.x - other.x
            ody = self.y - other.y
            odist_sq = odx * odx + ody * ody
            if odist_sq < 1e-6:
                continue
            estruendo_pair = is_self_estruendo and other.behavior == "jumper"
            cur_sep_r_sq = estruendo_sep_r_sq if estruendo_pair else sep_r_sq
            need_sep = odist_sq < cur_sep_r_sq
            need_mag = other.magnet_timer > 0.0 and mag_min_sq < odist_sq <= mag_r_sq
            if not (need_sep or need_mag):
                continue
            odist = math.sqrt(odist_sq)
            inv_odist = 1.0 / odist
            if need_sep:
                if estruendo_pair:
                    inv_strength = min(3.8, (ESTRUENDO_SEPARATION_RADIUS - odist) / max(18.0, odist))
                    sep_x += odx * inv_odist * inv_strength * ESTRUENDO_SEPARATION_FORCE
                    sep_y += ody * inv_odist * inv_strength * ESTRUENDO_SEPARATION_FORCE
                else:
                    inv_strength = min(3.2, (SEPARATION_RADIUS - odist) / max(12.0, odist))
                    sep_x += odx * inv_odist * inv_strength * SEPARATION_FORCE
                    sep_y += ody * inv_odist * inv_strength * SEPARATION_FORCE
            if need_mag:
                pull_factor = 1.0 - (odist / MAGENTA_PULL_RADIUS) * 0.45
                pull_x -= odx * inv_odist * MAGENTA_PULL_STRENGTH * pull_factor
                pull_y -= ody * inv_odist * MAGENTA_PULL_STRENGTH * pull_factor

        # Evasión suave de pilares prismáticos (optimizado con dist^2)
        avoid_x = 0.0
        avoid_y = 0.0
        tang_sign = 1.0 if math.sin(self.flank_angle) >= 0.0 else -1.0
        if pillars:
            for pillar in pillars:
                safe_r = pillar.radius + self.radius + PILLAR_AVOID_RADIUS
                pdx = self.x - pillar.x
                pdy = self.y - pillar.y
                pdist_sq = pdx * pdx + pdy * pdy
                if 1e-6 < pdist_sq < safe_r * safe_r:
                    pdist = math.sqrt(pdist_sq)
                    ratio = (safe_r - pdist) / safe_r
                    nx = pdx / pdist
                    ny = pdy / pdist
                    avoid_x += (nx * 0.85 - ny * 0.38 * tang_sign) * ratio * PILLAR_AVOID_FORCE
                    avoid_y += (ny * 0.85 + nx * 0.38 * tang_sign) * ratio * PILLAR_AVOID_FORCE
        if trees:
            for tree in trees:
                if not tree.has_collision:
                    continue
                tdx = self.x - tree.x
                tdy = self.y - tree.y
                safe_r = tree.trunk_radius + self.radius + TREE_AVOID_RADIUS
                if abs(tdx) >= safe_r or abs(tdy) >= safe_r:
                    continue
                tdist = math.hypot(tdx, tdy)
                if 0.001 < tdist < safe_r:
                    ratio = (safe_r - tdist) / safe_r
                    nx = tdx / tdist
                    ny = tdy / tdist
                    avoid_x += (nx * 0.82 - ny * 0.44 * tang_sign) * ratio * TREE_AVOID_FORCE
                    avoid_y += (ny * 0.82 + nx * 0.44 * tang_sign) * ratio * TREE_AVOID_FORCE

        eff_speed = self.speed
        if self.rgb.active_count() == 0:
            eff_speed *= DARK_ENEMY_SPEED_MULT
        elif self.rgb.is_active("g"):
            eff_speed *= GREEN_SLOW_FACTOR

        desired_vx = move_x * eff_speed + sep_x + avoid_x + pull_x
        desired_vy = move_y * eff_speed + sep_y + avoid_y + pull_y

        # Inercia y giro suave hacia la velocidad deseada
        steer_alpha = min(1.0, ENEMY_STEER_SMOOTHING * dt)
        self.vx += (desired_vx - self.vx) * steer_alpha
        self.vy += (desired_vy - self.vy) * steer_alpha

        self.x += (self.vx + self.kb_vx) * dt
        self.y += (self.vy + self.kb_vy) * dt

        kb_damp = max(0.0, 1.0 - 9.0 * dt)
        self.kb_vx *= kb_damp
        self.kb_vy *= kb_damp

        # Orientación suave según movimiento (o hacia el jugador en Voces)
        if self.behavior == "voice" and dist > 0.001:
            target_ang = math.atan2(dy, dx)
        elif math.hypot(self.vx, self.vy) > 12.0:
            target_ang = math.atan2(self.vy, self.vx)
        elif dist > 0.001:
            target_ang = math.atan2(dy, dx)
        else:
            target_ang = self.facing_angle
        ang_diff = (target_ang - self.facing_angle + math.pi) % math.tau - math.pi
        self.facing_angle += ang_diff * min(1.0, 9.0 * dt)
        if self.behavior == "voice":
            if self.shoot_release_timer <= 0.0:
                if abs(dx) > 4.0:
                    self.facing_right = dx >= 0.0
                elif abs(self.vx) > 14.0:
                    self.facing_right = self.vx >= 0.0
        elif self.dist_to_player <= 115.0 and abs(dx) > 4.0:
            self.facing_right = dx >= 0.0
        elif abs(self.vx) > 14.0:
            self.facing_right = self.vx >= 0.0
        elif abs(dx) > 4.0:
            self.facing_right = dx >= 0.0

        if pillars:
            for pillar in pillars:
                pillar.push_out_circle(self)
        if trees:
            for tree in trees:
                if tree.has_collision:
                    tree.push_out_circle(self)

        self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
        self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))
        return False, fired_bullet

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return

        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(MAGENTA_PULL_RADIUS + 20) if self.magnet_timer > 0.0 else int(self.radius * 3 + 32)
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        is_lit = self.purifying or self.rgb.active_count() > 0
        color = COLOR_PURE_WHITE if self.purifying else self.rgb.get_color()
        scale = 1.0 + (0.28 if self.purifying else self.hit_pulse * 0.85)
        r = self.radius * scale

        if self.magnet_timer > 0.0 and not self.purifying:
            for ring_idx in range(2):
                phase = (elapsed_time * 1.9 + ring_idx * 0.5) % 1.0
                mag_r = int(MAGENTA_PULL_RADIUS * (1.0 - phase * 0.78))
                if mag_r > 8:
                    ring_alpha = int(105 * (1.0 - abs(phase - 0.5) * 1.6))
                    ring_surf = pygame.Surface((mag_r * 2 + 4, mag_r * 2 + 4), pygame.SRCALPHA)
                    pygame.draw.circle(
                        ring_surf,
                        (255, 70, 245, max(20, ring_alpha)),
                        (mag_r + 2, mag_r + 2),
                        mag_r,
                        2,
                    )
                    surface.blit(ring_surf, (int(sx) - mag_r - 2, int(sy) - mag_r - 2))

        if self.dark_flash_timer > 0.0:
            d_r = int(r * 1.7)
            d_surf = pygame.Surface((d_r * 2 + 4, d_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(d_surf, (185, 25, 95, 130), (d_r + 2, d_r + 2), d_r)
            surface.blit(d_surf, (int(sx) - d_r - 2, int(sy) - d_r - 2))

        if is_lit:
            glow_r = int(r * (1.75 if self.purifying else 1.45))
            glow_alpha = 185 if self.purifying else 68 + 26 * self.rgb.active_count()
            glow = pygame.Surface((glow_r * 2 + 2, glow_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, glow_alpha), (glow_r + 1, glow_r + 1), glow_r)
            surface.blit(glow, (int(sx) - glow_r - 1, int(sy) - glow_r - 1))
        elif self.behavior == "carrier":
            pulse = 0.5 + 0.5 * math.sin(elapsed_time * 7.5 + self.phase_offset)
            irid = hsv_color((elapsed_time * 0.85) % 1.0, 0.72, 1.0)
            glow_r = int(r * (1.85 + 0.22 * pulse))
            glow = pygame.Surface((glow_r * 2 + 4, glow_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 212, 72, int(85 + 45 * pulse)), (glow_r + 2, glow_r + 2), glow_r)
            pygame.draw.circle(glow, (*irid, int(130 + 60 * pulse)), (glow_r + 2, glow_r + 2), int(glow_r * 0.72), 2)
            surface.blit(glow, (int(sx) - glow_r - 2, int(sy) - glow_r - 2))

        # Sprites pixel art personalizados: Fantasma común, Fantasma tirador ("Voz"), Eco Viral y Mini-Ecos
        if USE_PIXEL_ART_CHARACTERS and self.behavior in ("chase", "zigzag", "voice", "viral", "mini_echo"):
            assets = get_sprite_assets()
            if self.dark_flash_timer > 0.12:
                state_key: object = "dark_flash"
            elif self.purifying:
                state_key = (True, True, True)
            else:
                state_key = (
                    self.rgb.is_active("r"),
                    self.rgb.is_active("g"),
                    self.rgb.is_active("b"),
                )

            spr: pygame.Surface | None = None
            if self.behavior in ("chase", "zigzag") and assets.has_shadow_ghost:
                cur_spd = math.hypot(self.vx, self.vy)
                if self.purifying:
                    row_idx = 3
                    frame_idx = 1
                elif self.hit_pulse > 0.04 or self.dark_flash_timer > 0.12:
                    # Fila 3 frame 0: retroceso breve al recibir disparo RGB o castigo por repetición
                    row_idx = 3
                    frame_idx = 0
                elif self.dist_to_player <= 105.0 or self.dash_timer > 0.0:
                    # Fila 2 (0-3): ataque a corta distancia estirando las garras espectrales
                    row_idx = 2
                    frame_idx = int(self.age * 11.0 + self.phase_offset * 2.0)
                elif self.freeze_timer > 0.0 or self.age < 0.35 or cur_spd < 38.0:
                    # Fila 0 (0-3): flotación en reposo / recién aparecido
                    row_idx = 0
                    frame_idx = 0 if self.freeze_timer > 0.0 else int(self.age * 6.5 + self.phase_offset * 2.0)
                else:
                    # Fila 1 (0-3): desplazamiento/persecución rápida
                    row_idx = 1
                    chase_fps = 10.0 if self.behavior == "zigzag" else 8.5
                    frame_idx = int(self.age * chase_fps + self.phase_offset * 2.0)
                spr = assets.get_shadow_ghost_frame(state_key, row_idx, self.facing_right, frame_idx)
            elif self.behavior == "voice" and assets.has_shadow_shooter:
                cur_spd = math.hypot(self.vx, self.vy)
                if self.purifying:
                    row_idx = 3
                    frame_idx = 1
                elif self.hit_pulse > 0.04 or self.dark_flash_timer > 0.12:
                    # Fila 3 frame 0: reacción al impacto
                    row_idx = 3
                    frame_idx = 0
                elif self.telegraph_timer > 0.0:
                    # Fila 2 frames 0-1: preparación/telegrafiado cargando el orbe entre las manos
                    prog = 1.0 - max(0.0, self.telegraph_timer / 0.32)
                    row_idx = 2
                    frame_idx = 0 if prog < 0.48 else 1
                elif self.shoot_release_timer > 0.0:
                    # Fila 2 frames 2-3: liberación del proyectil (directo o hacia espejo)
                    prog = 1.0 - max(0.0, self.shoot_release_timer / 0.26)
                    row_idx = 2
                    frame_idx = 2 if prog < 0.50 else 3
                elif self.freeze_timer > 0.0 or (
                    cur_spd < 55.0 and VOICE_PREFERRED_DIST_MIN <= self.dist_to_player <= VOICE_PREFERRED_DIST_MAX
                ) or cur_spd < 34.0:
                    # Fila 0 (0-3): flotación canalizando energía al mantener distancia
                    row_idx = 0
                    frame_idx = 0 if self.freeze_timer > 0.0 else int(self.age * 6.5 + self.phase_offset * 2.0)
                else:
                    # Fila 1 (0-3): desplazamiento lateral / reposicionamiento táctico
                    row_idx = 1
                    frame_idx = int(self.age * 8.2 + self.phase_offset * 2.0)
                spr = assets.get_shadow_shooter_frame(state_key, row_idx, self.facing_right, frame_idx)
            elif self.behavior == "viral" and assets.has_eco_viral:
                cur_spd = math.hypot(self.vx, self.vy)
                if self.purifying:
                    row_idx = 2
                    frame_idx = 1
                elif self.freeze_timer > 0.0 or cur_spd < self.speed * 0.72:
                    row_idx = 0
                    frame_idx = 0 if self.freeze_timer > 0.0 else int(self.age * 7.0 + self.phase_offset * 2.0)
                else:
                    row_idx = 1
                    frame_idx = int(self.age * 9.5 + self.phase_offset * 2.0)
                spr = assets.get_eco_viral_frame(state_key, row_idx, self.facing_right, frame_idx)
            elif self.behavior == "mini_echo" and assets.has_mini_eco:
                frame_idx = 0 if self.freeze_timer > 0.0 else int(self.age * 11.0 + self.phase_offset * 2.0)
                spr = assets.get_mini_eco_frame(state_key, self.facing_right, frame_idx)

            if spr is not None:
                sw_s, sh_s = spr.get_size()
                vis_r = max(int(r + 4), int(max(sw_s, sh_s) * 0.44))
                if is_lit or self.dark_flash_timer > 0.0:
                    ring_col = COLOR_DANGER if self.dark_flash_timer > 0.0 else color
                    pygame.draw.circle(surface, ring_col, (int(sx), int(sy)), vis_r, 1)
                surface.blit(spr, (int(sx) - sw_s // 2, int(sy) - sh_s // 2))

                if self.behavior == "mini_echo" and self.spawn_invuln_timer > 0.0 and not self.purifying:
                    pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(sx), int(sy)), vis_r + 2, 1)

                if self.freeze_timer > 0.0 and not self.purifying:
                    ice_r = vis_r + 3
                    hex_pts = [
                        (
                            int(sx + math.cos(i * (math.tau / 6.0)) * ice_r),
                            int(sy + math.sin(i * (math.tau / 6.0)) * ice_r),
                        )
                        for i in range(6)
                    ]
                    pygame.draw.polygon(surface, (110, 250, 255), hex_pts, 2)
                    pygame.draw.circle(surface, (200, 255, 255), (int(sx), int(sy)), int(ice_r + 2), 1)

                if not self.purifying and is_lit:
                    self.rgb.draw_indicators(surface, sx, sy, vis_r - 2, elapsed_time, thickness=3)
                return

        # Sprite pixel art slime.png pre-cacheado con lectura RGB estricta (chase, zigzag, fallback mini_echo)
        if USE_PIXEL_ART_CHARACTERS and self.behavior in ("chase", "zigzag", "mini_echo"):
            assets = get_sprite_assets()
            if assets.has_slime:
                if self.dark_flash_timer > 0.12:
                    state_key: object = "dark_flash"
                elif self.purifying:
                    state_key = (True, True, True)
                else:
                    state_key = (
                        self.rgb.is_active("r"),
                        self.rgb.is_active("g"),
                        self.rgb.is_active("b"),
                    )
                slime_scale = max(1, PIXEL_SCALE - 1) if self.behavior == "mini_echo" else PIXEL_SCALE
                anim_fps = 11.0 if self.behavior in ("zigzag", "mini_echo") else 8.5
                frame_idx = 0 if self.freeze_timer > 0.0 else int(self.age * anim_fps + self.phase_offset * 2.0)
                direction = _angle_to_cardinal(self.look_angle)
                spr = assets.get_slime_frame(slime_scale, state_key, direction, frame_idx)
                if spr is not None:
                    sw_s, sh_s = spr.get_size()
                    # Halo/contorno sutil del color RGB activo para máxima legibilidad
                    if is_lit or self.dark_flash_timer > 0.0:
                        ring_col = COLOR_DANGER if self.dark_flash_timer > 0.0 else color
                        pygame.draw.circle(surface, ring_col, (int(sx), int(sy)), int(r + 2), 2)
                    surface.blit(spr, (int(sx) - sw_s // 2, int(sy) - sh_s // 2 - 2))

                    if self.behavior == "mini_echo" and self.spawn_invuln_timer > 0.0 and not self.purifying:
                        pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(sx), int(sy)), int(r + 4), 1)

                    if self.freeze_timer > 0.0 and not self.purifying:
                        ice_r = r + 5
                        hex_pts = [
                            (
                                int(sx + math.cos(i * (math.tau / 6.0)) * ice_r),
                                int(sy + math.sin(i * (math.tau / 6.0)) * ice_r),
                            )
                            for i in range(6)
                        ]
                        pygame.draw.polygon(surface, (110, 250, 255), hex_pts, 2)
                        pygame.draw.circle(surface, (200, 255, 255), (int(sx), int(sy)), int(ice_r + 2), 1)

                    if not self.purifying and is_lit:
                        self.rgb.draw_indicators(surface, sx, sy, self.radius, elapsed_time, thickness=3)
                    return

        wobble = 0.0 if self.freeze_timer > 0.0 else math.sin(self.age * 6.5 + self.phase_offset) * 2.4

        if not self.purifying:
            tail_wisp = _rotate_points(
                [(-r * 0.7, -r * 0.35), (-r * 1.55, wobble * 0.75), (-r * 0.7, r * 0.35)],
                self.facing_angle,
                sx,
                sy,
            )
            wisp_col = tuple(max(18, int(c * 0.55)) for c in (color if is_lit else (44, 48, 66)))
            pygame.draw.polygon(surface, wisp_col, tail_wisp)

        if self.behavior == "voice":
            local_pts = [
                (r * 1.18, -r * 0.42),
                (r * 0.55, 0),
                (r * 1.18, r * 0.42),
                (r * 0.15, r * 1.02),
                (-r * 0.95, r * 0.65 - wobble * 0.4),
                (-r * 1.15, 0),
                (-r * 0.95, -r * 0.65 + wobble * 0.4),
                (r * 0.15, -r * 1.02),
            ]
        elif self.behavior == "carrier":
            # Silueta de estrella/prisma dorado iridiscente para el Portador del Orbe
            local_pts = [
                (r * 1.25, 0),
                (r * 0.46, -r * 0.42),
                (0, -r * 1.18),
                (-r * 0.48, -r * 0.44),
                (-r * 1.18, 0),
                (-r * 0.48, r * 0.44),
                (0, r * 1.18),
                (r * 0.46, r * 0.42),
            ]
        elif self.behavior == "viral":
            # Silueta de rombo doble dividido con núcleo geométrico
            local_pts = [
                (r * 1.24, 0),
                (r * 0.38, -r * 0.56),
                (0, -r * 1.12),
                (-r * 0.38, -r * 0.56),
                (-r * 1.24, 0),
                (-r * 0.38, r * 0.56),
                (0, r * 1.12),
                (r * 0.38, r * 0.56),
            ]
        elif self.behavior == "mini_echo":
            # Mini-Eco: dardo romboidal pequeño y afilado
            local_pts = [
                (r * 1.35, 0),
                (0, -r * 0.88),
                (-r * 1.05, 0),
                (0, r * 0.88),
            ]
        elif self.behavior == "zigzag":
            local_pts = [
                (r * 1.28, 0),
                (r * 0.12, -r * 0.96),
                (-r * 1.15, -r * 0.45 + wobble * 0.4),
                (-r * 0.62, 0),
                (-r * 1.15, r * 0.45 - wobble * 0.4),
                (r * 0.12, r * 0.96),
            ]
        else:
            local_pts = [
                (r * 1.10, 0),
                (r * 0.72, -r * 0.76),
                (-r * 0.15, -r * 0.94),
                (-r * 1.02, -r * 0.62 + wobble * 0.5),
                (-r * 0.78, 0),
                (-r * 1.02, r * 0.62 - wobble * 0.5),
                (-r * 0.15, r * 0.94),
                (r * 0.72, r * 0.76),
            ]

        poly = _rotate_points(local_pts, self.facing_angle, sx, sy)
        if self.dark_flash_timer > 0.12:
            body_col = (26, 12, 34)
        elif is_lit:
            body_col = color
        elif self.behavior == "carrier":
            body_col = (232, 184, 54)
        elif self.behavior == "viral":
            body_col = (34, 48, 56)
        else:
            body_col = (30, 32, 44)
        pygame.draw.polygon(surface, body_col, poly)

        if self.purifying:
            border_col = COLOR_PURE_WHITE
        elif self.dark_flash_timer > 0.0:
            border_col = COLOR_DANGER
        elif self.behavior == "carrier" and not is_lit:
            border_col = hsv_color((elapsed_time * 1.2) % 1.0, 0.85, 1.0)
        elif self.behavior == "viral" and not is_lit:
            border_col = (108, 245, 206)
        elif not is_lit:
            border_col = (62, 68, 90)
        else:
            border_col = (245, 248, 255)
        pygame.draw.polygon(
            surface,
            border_col,
            poly,
            2 if (is_lit or self.dark_flash_timer > 0.0 or self.behavior in ("carrier", "viral", "mini_echo")) else 1,
        )
        if self.behavior == "carrier" and not self.purifying:
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(sx), int(sy)), 4)
        elif self.behavior == "viral" and not self.purifying:
            # Línea divisoria en el núcleo + 2 pequeños satélites orbitando a su alrededor
            split_a = _rotate_points([(0, -r * 0.78), (0, r * 0.78)], self.facing_angle, sx, sy)
            pygame.draw.line(surface, (140, 255, 224) if not is_lit else COLOR_PURE_WHITE, split_a[0], split_a[1], 2)
            orb_r = r + 7.5
            for idx in range(2):
                ang = elapsed_time * 5.2 + self.phase_offset + idx * math.pi
                ox = int(sx + math.cos(ang) * orb_r)
                oy = int(sy + math.sin(ang) * orb_r)
                sat_col = (112, 248, 212) if not is_lit else COLOR_PURE_WHITE
                pygame.draw.circle(surface, sat_col, (ox, oy), 3)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (ox, oy), 1)
        elif self.behavior == "mini_echo" and self.spawn_invuln_timer > 0.0 and not self.purifying:
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(sx), int(sy)), int(r + 4), 1)

        if self.freeze_timer > 0.0 and not self.purifying:
            ice_r = r + 5
            hex_pts = [
                (
                    int(sx + math.cos(i * (math.tau / 6.0)) * ice_r),
                    int(sy + math.sin(i * (math.tau / 6.0)) * ice_r),
                )
                for i in range(6)
            ]
            pygame.draw.polygon(surface, (110, 250, 255), hex_pts, 2)
            pygame.draw.circle(surface, (200, 255, 255), (int(sx), int(sy)), int(ice_r + 2), 1)

        if not self.purifying:
            if is_lit:
                self.rgb.draw_indicators(surface, sx, sy, self.radius, elapsed_time, thickness=3)

            if self.telegraph_timer > 0.0:
                mouth = _rotate_points([(r * 0.9, 0)], self.facing_angle, sx, sy)[0]
                pygame.draw.circle(surface, (235, 95, 255), mouth, 6)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth, 2)

    def draw_eyes_overlay(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive or self.purifying:
            return
        sx = self.x - cam_offset[0]
        sy = self.y - cam_offset[1]
        sw, sh = surface.get_size()
        r = self.radius
        if sx < -r - 20 or sx > sw + r + 20 or sy < -r - 20 or sy > sh + r + 20:
            return
        # Los sprites personalizados ya incluyen ojos brillantes (y orbe de carga en el tirador)
        if USE_PIXEL_ART_CHARACTERS and self.behavior in ("chase", "zigzag", "voice", "viral", "mini_echo"):
            assets = get_sprite_assets()
            if (
                (self.behavior in ("chase", "zigzag") and assets.has_shadow_ghost)
                or (self.behavior == "voice" and assets.has_shadow_shooter)
                or (self.behavior == "viral" and assets.has_eco_viral)
                or (self.behavior == "mini_echo" and assets.has_mini_eco)
            ):
                return
        if self.telegraph_timer > 0.0:
            mouth = _rotate_points([(r * 0.9, 0)], self.facing_angle, sx, sy)[0]
            pygame.draw.circle(surface, (235, 95, 255), mouth, 5)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth, 2)

        # Ojos direccionales rotados hacia la posición actual del jugador
        ang = self.look_angle
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        eye_l = _rotate_points([(r * 0.36, -r * 0.28)], ang, sx, sy)[0]
        eye_r = _rotate_points([(r * 0.36, r * 0.28)], ang, sx, sy)[0]

        if self.behavior == "voice":
            glow_col = (238, 118, 255)
        elif self.behavior == "carrier":
            glow_col = (255, 232, 95)
        elif self.behavior == "viral":
            glow_col = (108, 250, 212)
        elif self.behavior == "mini_echo":
            glow_col = (180, 248, 255)
        elif self.behavior == "zigzag":
            glow_col = (255, 195, 115)
        else:
            glow_col = (205, 230, 255)

        unlit = self.rgb.active_count() == 0
        # En slimes pixel art ya iluminados (respaldo), su propia cara pixel art es totalmente legible;
        # en penumbra (sin color) mantenemos el brillo direccional de ojos acechando al jugador.
        if not unlit and USE_PIXEL_ART_CHARACTERS and self.behavior in ("chase", "zigzag", "mini_echo"):
            return
        pupil_dx = int(round(cos_a * 1.4))
        pupil_dy = int(round(sin_a * 1.4))
        eye_rad = 3 if r >= 16 else 2

        if unlit:
            # En la penumbra sin color, los ojos brillan intensamente acechando al jugador
            pulse = 0.72 + 0.28 * math.sin(elapsed_time * 7.5 + self.phase_offset)
            halo_r = eye_rad + 4
            halo = pygame.Surface((halo_r * 2 + 2, halo_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*glow_col, int(92 * pulse)), (halo_r + 1, halo_r + 1), halo_r)
            for ex, ey in (eye_l, eye_r):
                surface.blit(halo, (ex - halo_r - 1, ey - halo_r - 1))
                pygame.draw.circle(surface, glow_col, (ex, ey), eye_rad)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex + pupil_dx, ey + pupil_dy), max(1, eye_rad - 1))
        else:
            # Cuando están teñidos de RGB, mantienen pupilas direccionales oscuras nítidas
            for ex, ey in (eye_l, eye_r):
                pygame.draw.circle(surface, (16, 18, 28), (ex, ey), eye_rad + 1)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex + pupil_dx, ey + pupil_dy), 1)


class JumperEnemy(Enemy):
    """Enemigo tanque saltador Estruendo (solo Ronda 1).

    Requiere JUMPER_RGB_CYCLES (2) ciclos RGB->Blanco para morir y ejecuta
    un salto en 3 fases (preparación -> vuelo parabólico -> impacto + recuperación).
    """

    def __init__(self, x: float, y: float, speed: float = JUMPER_SPEED) -> None:
        super().__init__(x, y, speed=speed, behavior="jumper")
        self.radius = JUMPER_RADIUS
        self.max_cycles = max(1, JUMPER_RGB_CYCLES)
        self.cycles_remaining = self.max_cycles
        self.armor_crack_flash = 0.0

        self.leap_state = "chase"  # "chase" | "prep" | "air" | "recover" | "sonic_prep"
        self.leap_timer = 0.0
        self.leap_cooldown = random.uniform(2.2, JUMPER_LEAP_COOLDOWN)
        self.leap_start = (x, y)
        self.leap_target = (x, y)
        self.height_offset = 0.0
        self.air_scale = 1.0

        self.sonic_cooldown = random.uniform(2.2, ESTRUENDO_SONIC_COOLDOWN)
        self.sonic_timer = 0.0
        self.sonic_aim_angle = 0.0
        self.just_started_sonic_prep = False
        self.just_fired_sonic = False
        self.pending_sonic_wave: SonicWave | None = None

        self.just_leaped = False
        self.just_landed = False
        self.just_started_prep = False

    @property
    def is_airborne(self) -> bool:
        return self.leap_state == "air"

    def apply_knockback(self, dir_x: float, dir_y: float) -> None:
        if self.is_airborne or self.leap_state in ("prep", "sonic_prep"):
            return
        # Tanque pesado: recibe menos retroceso
        if self.purifying or not self.alive or self.dash_timer > 0.0:
            return
        self.x += dir_x * (RED_KNOCKBACK_NUDGE * 0.45)
        self.y += dir_y * (RED_KNOCKBACK_NUDGE * 0.45)
        self.kb_vx = dir_x * (RED_KNOCKBACK_IMPULSE * 0.25)
        self.kb_vy = dir_y * (RED_KNOCKBACK_IMPULSE * 0.25)
        self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
        self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))

    def apply_color(
        self,
        channel: str,
        from_chain: bool = False,
        player_pos: tuple[float, float] | None = None,
    ) -> tuple[bool, str | None]:
        if self.purifying or not self.alive or self.is_airborne:
            return False, None

        # Castigo por color repetido: conserva la combinación RGB actual e impulsa hacia el jugador
        if not from_chain and self.rgb.is_active(channel):
            self.freeze_timer = 0.0
            self.kb_vx = 0.0
            self.kb_vy = 0.0
            self.dark_flash_timer = 0.28
            if self.leap_state == "chase":
                self.dash_timer = REPEAT_DASH_DURATION * 0.85
                if player_pos is not None:
                    dx = player_pos[0] - self.x
                    dy = player_pos[1] - self.y
                    dist = math.hypot(dx, dy)
                    if dist > 0.001:
                        self.dash_vx = (dx / dist) * (REPEAT_DASH_SPEED * 0.85)
                        self.dash_vy = (dy / dist) * (REPEAT_DASH_SPEED * 0.85)
                        self.facing_angle = math.atan2(dy, dx)
                    else:
                        self.dash_vx = math.cos(self.facing_angle) * (REPEAT_DASH_SPEED * 0.85)
                        self.dash_vy = math.sin(self.facing_angle) * (REPEAT_DASH_SPEED * 0.85)
            return False, "repeated"

        self.hit_pulse = 0.16
        completed = self.rgb.activate(channel)
        if completed:
            if self.cycles_remaining > 1:
                self.cycles_remaining -= 1
                self.rgb.reset()
                self.armor_crack_flash = 0.45
                self.hit_pulse = 0.26
                self.freeze_timer = 0.0
                return False, "armor_break"

            self.purifying = True
            self.purify_timer = ENEMY_PURIFY_FLASH_TIME
            self.purified_by_chain = from_chain
            self.freeze_timer = 0.0
            self.magnet_timer = 0.0
            self.dash_timer = 0.0
            self.leap_state = "recover"
            self.sonic_timer = 0.0
            self.pending_sonic_wave = None
            self.height_offset = 0.0
            self.air_scale = 1.0
            return True, None

        triggered_reaction: str | None = None
        if self.rgb.active_count() == 2:
            if self.rgb.is_active("g") and self.rgb.is_active("b"):
                combo = "cyan"
            elif self.rgb.is_active("r") and self.rgb.is_active("b"):
                combo = "magenta"
            else:
                combo = "yellow"
            if self.secondary_cooldowns[combo] <= 0.0:
                self.secondary_cooldowns[combo] = SECONDARY_REACTION_COOLDOWN
                triggered_reaction = combo
                if combo == "cyan":
                    self.freeze_timer = CYAN_FREEZE_DURATION
                    self.kb_vx = 0.0
                    self.kb_vy = 0.0
                    self.dash_timer = 0.0
                    if self.leap_state == "prep":
                        self.leap_state = "chase"
                        self.leap_cooldown = 1.4
                        self.air_scale = 1.0
                    elif self.leap_state == "sonic_prep":
                        self.leap_state = "chase"
                        self.sonic_timer = 0.0
                        self.sonic_cooldown = 1.6
                        self.air_scale = 1.0
                elif combo == "magenta":
                    self.magnet_timer = MAGENTA_PULL_DURATION

        return False, triggered_reaction

    def update(
        self,
        dt: float,
        player: Player,
        neighbors: list[Enemy],
        pillars: list[PrismPillar] | None = None,
        trees: list[Tree] | None = None,
    ) -> tuple[bool, Bullet | None]:
        self.just_leaped = False
        self.just_landed = False
        self.just_started_prep = False
        self.just_started_sonic_prep = False
        self.just_fired_sonic = False
        self.pending_sonic_wave = None
        ldx = player.x - self.x
        ldy = player.y - self.y
        if abs(ldx) > 0.001 or abs(ldy) > 0.001:
            self.look_angle = math.atan2(ldy, ldx)

        if self.armor_crack_flash > 0.0:
            self.armor_crack_flash = max(0.0, self.armor_crack_flash - dt)
        if self.leap_state == "chase":
            if self.leap_cooldown > 0.0:
                self.leap_cooldown = max(0.0, self.leap_cooldown - dt)
            if self.sonic_cooldown > 0.0:
                self.sonic_cooldown = max(0.0, self.sonic_cooldown - dt)

        if self.purifying:
            self.age += dt
            self.purify_timer -= dt
            if self.purify_timer <= 0.0:
                self.alive = False
                return True, None
            return False, None

        # Fase 1: Preparación / Telegrafiado (0.65 s)
        if self.leap_state == "prep":
            self.age += dt
            if self.hit_pulse > 0.0:
                self.hit_pulse = max(0.0, self.hit_pulse - dt)
            if self.dark_flash_timer > 0.0:
                self.dark_flash_timer = max(0.0, self.dark_flash_timer - dt)
            for key in self.secondary_cooldowns:
                if self.secondary_cooldowns[key] > 0.0:
                    self.secondary_cooldowns[key] = max(0.0, self.secondary_cooldowns[key] - dt)
            self.rgb.update(dt)
            if self.freeze_timer > 0.0:
                self.freeze_timer = max(0.0, self.freeze_timer - dt)
                return False, None

            self.vx = 0.0
            self.vy = 0.0
            self.leap_timer -= dt
            prog = 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_PREP_DURATION))
            self.air_scale = 1.0 - 0.16 * math.sin(prog * math.pi * 0.5)
            self.height_offset = 0.0
            self.facing_angle = math.atan2(self.leap_target[1] - self.y, self.leap_target[0] - self.x)
            if abs(self.leap_target[0] - self.x) > 4.0:
                self.facing_right = (self.leap_target[0] - self.x) >= 0.0

            if self.leap_timer <= 0.0:
                self.leap_state = "air"
                self.leap_timer = JUMPER_AIR_DURATION
                self.leap_start = (self.x, self.y)
                self.air_scale = 1.0
                self.just_leaped = True
            return False, None

        # Fase 2: En el aire (0.55 s) — ignora espejos/charcos y traza parábola 2D
        if self.leap_state == "air":
            self.age += dt
            self.rgb.update(dt)
            self.leap_timer -= dt
            prog = 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_AIR_DURATION))
            prog = max(0.0, min(1.0, prog))
            sx, sy = self.leap_start
            tx, ty = self.leap_target
            self.x = sx + (tx - sx) * prog
            self.y = sy + (ty - sy) * prog
            ht = 4.0 * prog * (1.0 - prog)
            self.height_offset = JUMPER_JUMP_HEIGHT * ht
            self.air_scale = 1.0 + 0.35 * ht
            self.facing_angle = math.atan2(ty - sy, tx - sx)
            if abs(tx - sx) > 4.0:
                self.facing_right = (tx - sx) >= 0.0

            if self.leap_timer <= 0.0:
                self.x = tx
                self.y = ty
                self.height_offset = 0.0
                self.air_scale = 1.0
                if pillars:
                    for pillar in pillars:
                        pillar.push_out_circle(self)
                self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
                self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))
                self.leap_state = "recover"
                self.leap_timer = JUMPER_RECOVER_DURATION
                self.vx = 0.0
                self.vy = 0.0
                self.just_landed = True
            return False, None

        # Fase 3: Recuperación tras impacto (0.85 s) — ventana clara de contraataque RGB
        if self.leap_state == "recover":
            self.age += dt
            if self.hit_pulse > 0.0:
                self.hit_pulse = max(0.0, self.hit_pulse - dt)
            if self.dark_flash_timer > 0.0:
                self.dark_flash_timer = max(0.0, self.dark_flash_timer - dt)
            for key in self.secondary_cooldowns:
                if self.secondary_cooldowns[key] > 0.0:
                    self.secondary_cooldowns[key] = max(0.0, self.secondary_cooldowns[key] - dt)
            self.rgb.update(dt)
            if self.freeze_timer > 0.0:
                self.freeze_timer = max(0.0, self.freeze_timer - dt)
            self.vx = 0.0
            self.vy = 0.0
            self.height_offset = 0.0
            self.air_scale = 1.0
            self.leap_timer -= dt
            if self.leap_timer <= 0.0:
                self.leap_state = "chase"
                self.leap_cooldown = JUMPER_LEAP_COOLDOWN
            return False, None

        # Fase especial: Carga de Onda Sónica a larga distancia (~0.50 s)
        if self.leap_state == "sonic_prep":
            self.age += dt
            if self.hit_pulse > 0.0:
                self.hit_pulse = max(0.0, self.hit_pulse - dt)
            if self.dark_flash_timer > 0.0:
                self.dark_flash_timer = max(0.0, self.dark_flash_timer - dt)
            for key in self.secondary_cooldowns:
                if self.secondary_cooldowns[key] > 0.0:
                    self.secondary_cooldowns[key] = max(0.0, self.secondary_cooldowns[key] - dt)
            self.rgb.update(dt)
            if self.freeze_timer > 0.0:
                self.freeze_timer = max(0.0, self.freeze_timer - dt)
                return False, None

            self.vx = 0.0
            self.vy = 0.0
            self.height_offset = 0.0
            self.air_scale = 1.0
            self.sonic_aim_angle = math.atan2(player.y - self.y, player.x - self.x)
            self.facing_angle = self.sonic_aim_angle
            if abs(player.x - self.x) > 4.0:
                self.facing_right = (player.x - self.x) >= 0.0

            self.sonic_timer -= dt
            if self.sonic_timer <= 0.0:
                release_angle = math.atan2(player.y - self.y, player.x - self.x)
                spawn_off = self.radius * 0.85
                sx = self.x + math.cos(release_angle) * spawn_off
                sy = self.y + math.sin(release_angle) * spawn_off
                self.pending_sonic_wave = SonicWave(sx, sy, release_angle)
                self.just_fired_sonic = True
                self.leap_state = "chase"
                self.sonic_cooldown = ESTRUENDO_SONIC_COOLDOWN + random.uniform(-0.35, 0.45)
                self.leap_cooldown = max(self.leap_cooldown, 1.1)
            return False, None

        # Estado "chase": prioridad táctica al salto cercano; a larga distancia carga Onda Sónica
        dist = math.hypot(player.x - self.x, player.y - self.y)
        if (
            self.leap_cooldown <= 0.0
            and self.freeze_timer <= 0.0
            and self.dash_timer <= 0.0
            and JUMPER_LEAP_RANGE_MIN <= dist <= JUMPER_LEAP_RANGE_MAX
        ):
            pad = self.radius + 14.0
            tx = max(ARENA_LEFT + pad, min(ARENA_RIGHT - pad, player.x))
            ty = max(ARENA_TOP + pad, min(ARENA_BOTTOM - pad, player.y))
            self.leap_target = (tx, ty)
            self.leap_state = "prep"
            self.leap_timer = JUMPER_PREP_DURATION
            self.just_started_prep = True
            self.vx = 0.0
            self.vy = 0.0
            self.facing_angle = math.atan2(ty - self.y, tx - self.x)
            return False, None

        if (
            self.sonic_cooldown <= 0.0
            and self.freeze_timer <= 0.0
            and self.dash_timer <= 0.0
            and self.armor_crack_flash <= 0.0
            and ESTRUENDO_SONIC_RANGE_MIN <= dist <= ESTRUENDO_SONIC_RANGE_MAX
        ):
            self.leap_state = "sonic_prep"
            self.sonic_timer = ESTRUENDO_SONIC_PREP_DURATION
            self.sonic_aim_angle = math.atan2(player.y - self.y, player.x - self.x)
            self.facing_angle = self.sonic_aim_angle
            if abs(player.x - self.x) > 4.0:
                self.facing_right = (player.x - self.x) >= 0.0
            self.just_started_sonic_prep = True
            self.vx = 0.0
            self.vy = 0.0
            return False, None

        return super().update(dt, player, neighbors, pillars, trees=trees)

    def draw_ground_telegraph(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        """Dibuja el círculo de peligro pulsante en el suelo y la sombra en vuelo."""
        if not self.alive or self.purifying:
            return
        cam_x, cam_y = cam_offset
        sw, sh = surface.get_size()

        if self.leap_state in ("prep", "air"):
            tx = int(self.leap_target[0] - cam_x)
            ty = int(self.leap_target[1] - cam_y)
            r = int(JUMPER_SLAM_RADIUS)
            if not (tx + r + 16 < 0 or tx - r - 16 > sw or ty + r + 16 < 0 or ty - r - 16 > sh):
                size = r * 2 + 12
                ring = pygame.Surface((size, size), pygame.SRCALPHA)
                c = size // 2
                pulse = 0.55 + 0.45 * math.sin(elapsed_time * 18.0)
                if self.leap_state == "prep":
                    prog = 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_PREP_DURATION))
                    fill_r = max(6, int(r * (0.25 + 0.45 * prog)))
                    alpha = int(52 + 48 * pulse)
                else:
                    prog = 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_AIR_DURATION))
                    fill_r = max(8, int(r * (0.70 + 0.30 * prog)))
                    alpha = int(85 + 75 * prog)

                pygame.draw.circle(ring, (48, 10, 26, 95), (c, c), r)
                pygame.draw.circle(ring, (255, 68, 92, alpha), (c, c), fill_r)
                pygame.draw.circle(ring, (255, int(85 + 75 * pulse), 110, 235), (c, c), r, 3)
                pygame.draw.circle(ring, (255, 200, 210, 175), (c, c), fill_r, 1)
                surface.blit(ring, (tx - c, ty - c))

        if self.leap_state == "sonic_prep":
            gx = int(self.x - cam_x)
            gy = int(self.y - cam_y)
            prog = 1.0 - max(0.0, self.sonic_timer / max(0.01, ESTRUENDO_SONIC_PREP_DURATION))
            if not (gx + 90 < 0 or gx - 90 > sw or gy + 90 < 0 or gy - 90 > sh):
                ring_r = int(self.radius + 26 - 10 * prog)
                ring_s = ring_r * 2 + 12
                rsurf = pygame.Surface((ring_s, ring_s), pygame.SRCALPHA)
                rc = ring_s // 2
                pygame.draw.circle(rsurf, (165, 72, 245, int(68 + 85 * prog)), (rc, rc), ring_r, 3)
                pygame.draw.circle(rsurf, (105, 242, 255, int(90 + 135 * prog)), (rc, rc), max(8, ring_r - 6), 2)
                surface.blit(rsurf, (gx - rc, gy - rc))
                # Pequeño arco direccional apuntando hacia el jugador para telegrafiar la trayectoria
                ang = self.sonic_aim_angle
                chev_d = self.radius + 20.0 + 10.0 * prog
                pts = _rotate_points(
                    [(chev_d + 10.0, 0.0), (chev_d - 2.0, -16.0), (chev_d + 3.0, 0.0), (chev_d - 2.0, 16.0)],
                    ang,
                    gx,
                    gy,
                )
                pygame.draw.polygon(surface, (118, 246, 255), pts)
                pygame.draw.polygon(surface, (235, 254, 255), pts, 1)

        # Sombra pegada al suelo avanzando en línea recta durante el vuelo
        if self.leap_state == "air":
            gx = int(self.x - cam_x)
            gy = int(self.y - cam_y)
            shrink = max(0.55, 1.0 - (self.height_offset / max(1.0, JUMPER_JUMP_HEIGHT)) * 0.42)
            rx = int(self.radius * 1.15 * shrink)
            ry = int(self.radius * 0.72 * shrink)
            sh_surf = pygame.Surface((rx * 2 + 8, ry * 2 + 8), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_surf, (6, 8, 12, 165), (4, 4, rx * 2, ry * 2))
            surface.blit(sh_surf, (gx - rx - 4, gy - ry - 4))

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y - self.height_offset
        sw, sh = surface.get_size()
        margin = int(self.radius * 3.5 + 48)
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        is_lit = self.purifying or self.rgb.active_count() > 0
        color = COLOR_PURE_WHITE if (self.purifying or self.armor_crack_flash > 0.22) else self.rgb.get_color()
        scale = self.air_scale * (1.0 + (0.24 if self.purifying else self.hit_pulse * 0.65))
        r = self.radius * scale

        # Halo denso del tanque
        glow_r = int(r * (1.82 if (self.purifying or self.leap_state in ("prep", "sonic_prep")) else 1.48))
        glow = pygame.Surface((glow_r * 2 + 4, glow_r * 2 + 4), pygame.SRCALPHA)
        if self.purifying or self.armor_crack_flash > 0.22:
            g_col, g_a = COLOR_PURE_WHITE, 180
        elif self.leap_state == "sonic_prep":
            s_prog = 1.0 - max(0.0, self.sonic_timer / max(0.01, ESTRUENDO_SONIC_PREP_DURATION))
            g_col = (int(165 - 55 * s_prog), int(120 + 122 * s_prog), 255)
            g_a = int(115 + 95 * s_prog)
        elif self.leap_state == "prep":
            g_col, g_a = (225, 92, 245), 145
        elif is_lit:
            g_col, g_a = color, 75 + 28 * self.rgb.active_count()
        else:
            g_col, g_a = (138, 66, 205), 92
        pygame.draw.circle(glow, (*g_col, g_a), (glow_r + 2, glow_r + 2), glow_r)
        surface.blit(glow, (int(sx) - glow_r - 2, int(sy) - glow_r - 2))

        # Sprite pixel art personalizado de Estruendo (4 filas x 4 columnas, 0 escalado en tiempo real)
        if USE_PIXEL_ART_CHARACTERS:
            assets = get_sprite_assets()
            if assets.has_estruendo:
                if self.dark_flash_timer > 0.12:
                    estruendo_state: object = "dark_flash"
                elif self.purifying or self.armor_crack_flash > 0.22:
                    estruendo_state = "white_flash"
                else:
                    estruendo_state = (
                        self.rgb.is_active("r"),
                        self.rgb.is_active("g"),
                        self.rgb.is_active("b"),
                    )

                if self.leap_state == "air":
                    # Fila 1 (0-3) -> Fila 2 (0) en descenso final sincronizado con la parábola
                    prog = max(0.0, min(0.999, 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_AIR_DURATION))))
                    if prog < 0.22:
                        row_idx, frame_idx = 1, 0
                    elif prog < 0.48:
                        row_idx, frame_idx = 1, 1
                    elif prog < 0.68:
                        row_idx, frame_idx = 1, 2
                    elif prog < 0.85:
                        row_idx, frame_idx = 1, 3
                    else:
                        row_idx, frame_idx = 2, 0
                elif self.armor_crack_flash > 0.0:
                    # Fila 3 (0-3): impacto/aturdimiento al perder el 1er ciclo RGB
                    prog = 1.0 - max(0.0, self.armor_crack_flash / 0.45)
                    row_idx = 3
                    frame_idx = min(3, int(max(0.0, min(0.999, prog)) * 4))
                elif self.leap_state == "recover":
                    elapsed_rec = max(0.0, JUMPER_RECOVER_DURATION - self.leap_timer)
                    impact_dur = min(0.42, JUMPER_RECOVER_DURATION * 0.5)
                    if elapsed_rec < impact_dur:
                        # Fila 2 (1-3): impacto con anillo, onda expansiva y humo al aterrizar
                        row_idx = 2
                        frame_idx = 1 + min(2, int((elapsed_rec / max(0.01, impact_dur)) * 3))
                    else:
                        # Fila 3 (2-3): breve aturdimiento y reincorporación tras el golpe
                        row_idx = 3
                        rec_prog = (elapsed_rec - impact_dur) / max(0.01, JUMPER_RECOVER_DURATION - impact_dur)
                        frame_idx = 2 if rec_prog < 0.52 else 3
                elif self.leap_state == "sonic_prep":
                    # Fila 0 (2-3): carga sónica con destello violeta-cian creciente en los puños
                    prog = 1.0 - max(0.0, self.sonic_timer / max(0.01, ESTRUENDO_SONIC_PREP_DURATION))
                    row_idx = 0
                    frame_idx = 2 if prog < 0.52 else 3
                elif self.leap_state == "prep":
                    # Fila 0 (2-3): preparación / carga con vórtice antes del salto
                    prog = 1.0 - max(0.0, self.leap_timer / max(0.01, JUMPER_PREP_DURATION))
                    row_idx = 0
                    frame_idx = 2 if prog < 0.52 else 3
                elif self.freeze_timer > 0.0:
                    row_idx = 3
                    frame_idx = 1
                else:
                    # Fila 0 (0-1): avance flotante pesado
                    row_idx = 0
                    frame_idx = int(self.age * 5.2 + self.phase_offset) % 2

                spr = assets.get_estruendo_frame(estruendo_state, row_idx, self.facing_right, frame_idx)
                if spr is not None:
                    sw_s, sh_s = spr.get_size()
                    if not self.is_airborne:
                        pygame.draw.ellipse(surface, (8, 10, 14), (int(sx) - 38, int(sy) + 22, 76, 18))
                    if is_lit or self.dark_flash_timer > 0.0 or self.leap_state in ("prep", "sonic_prep"):
                        ring_col = (
                            COLOR_DANGER
                            if self.dark_flash_timer > 0.0
                            else (
                                (110, 242, 255)
                                if self.leap_state == "sonic_prep"
                                else (COLOR_WARNING if self.leap_state == "prep" else color)
                            )
                        )
                        pygame.draw.circle(surface, ring_col, (int(sx), int(sy)), int(self.radius + 14), 2)
                    # Alinear base sobre el suelo en tierra, o centrado en el aire
                    blit_y = (int(sy) - sh_s // 2) if self.is_airborne else (int(sy) - sh_s + 36)
                    surface.blit(spr, (int(sx) - sw_s // 2, blit_y))

                    if self.leap_state == "sonic_prep":
                        s_prog = 1.0 - max(0.0, self.sonic_timer / max(0.01, ESTRUENDO_SONIC_PREP_DURATION))
                        fx_sign = 1.0 if self.facing_right else -1.0
                        flare_r = int(7 + 9 * s_prog)
                        fsurf = pygame.Surface((flare_r * 2 + 4, flare_r * 2 + 4), pygame.SRCALPHA)
                        fc = flare_r + 2
                        pygame.draw.circle(fsurf, (188, 76, 255, int(115 + 95 * s_prog)), (fc, fc), flare_r)
                        pygame.draw.circle(fsurf, (120, 248, 255, int(155 + 95 * s_prog)), (fc, fc), max(3, flare_r // 2))
                        pygame.draw.circle(fsurf, COLOR_PURE_WHITE, (fc, fc), max(2, flare_r // 4))
                        for ox, oy in ((int(fx_sign * 26), -6), (int(-fx_sign * 20), -2)):
                            surface.blit(fsurf, (int(sx) + ox - fc, int(sy) + oy - fc))

                    if self.freeze_timer > 0.0 and not self.purifying:
                        ice_r = self.radius + 16
                        hex_pts = [
                            (
                                int(sx + math.cos(i * (math.tau / 6.0)) * ice_r),
                                int(sy + math.sin(i * (math.tau / 6.0)) * ice_r),
                            )
                            for i in range(6)
                        ]
                        pygame.draw.polygon(surface, (110, 250, 255), hex_pts, 2)

                    if not self.purifying and not self.is_airborne and is_lit:
                        self.rgb.draw_indicators(surface, sx, sy, self.radius + 14, elapsed_time, thickness=3)
                    return

        # Silueta pesada de respaldo procedural (Estruendo)
        body_pts = _rotate_points(
            [
                (r * 1.05, -r * 0.36),
                (r * 1.18, 0),
                (r * 1.05, r * 0.36),
                (r * 0.56, r * 0.98),
                (-r * 0.32, r * 1.06),
                (-r * 0.98, r * 0.68),
                (-r * 1.12, 0),
                (-r * 0.98, -r * 0.68),
                (-r * 0.32, -r * 1.06),
                (r * 0.56, -r * 0.98),
            ],
            self.facing_angle,
            sx,
            sy,
        )
        horn_l = _rotate_points(
            [(r * 0.42, -r * 0.72), (r * 0.98, -r * 1.24), (r * 0.08, -r * 0.96)],
            self.facing_angle,
            sx,
            sy,
        )
        horn_r = _rotate_points(
            [(r * 0.42, r * 0.72), (r * 0.98, r * 1.24), (r * 0.08, r * 0.96)],
            self.facing_angle,
            sx,
            sy,
        )
        if self.dark_flash_timer > 0.12:
            fill_col = (34, 12, 34)
        elif self.purifying or self.armor_crack_flash > 0.22:
            fill_col = COLOR_PURE_WHITE
        elif is_lit:
            fill_col = color
        else:
            fill_col = (44, 26, 48)

        rim_col = (
            COLOR_PURE_WHITE
            if (self.purifying or self.armor_crack_flash > 0.12)
            else (
                COLOR_WARNING
                if self.leap_state == "prep"
                else ((255, 118, 138) if not is_lit else (245, 248, 255))
            )
        )
        pygame.draw.polygon(surface, fill_col, horn_l)
        pygame.draw.polygon(surface, fill_col, horn_r)
        pygame.draw.polygon(surface, rim_col, horn_l, 2)
        pygame.draw.polygon(surface, rim_col, horn_r, 2)
        pygame.draw.polygon(surface, fill_col, body_pts)
        pygame.draw.polygon(surface, rim_col, body_pts, 2)

        # Grietas luminosas visibles tras perder el 1er bloque de resistencia
        if self.cycles_remaining < self.max_cycles and not self.purifying:
            crack1 = _rotate_points([(-r * 0.65, -r * 0.25), (0, r * 0.08), (r * 0.55, -r * 0.18)], self.facing_angle, sx, sy)
            crack2 = _rotate_points([(-r * 0.20, -r * 0.55), (0, r * 0.08), (-r * 0.35, r * 0.62)], self.facing_angle, sx, sy)
            pygame.draw.lines(surface, (255, 245, 190), False, crack1, 2)
            pygame.draw.lines(surface, (255, 215, 145), False, crack2, 2)

        if self.freeze_timer > 0.0 and not self.purifying:
            ice_r = r + 6
            hex_pts = [
                (
                    int(sx + math.cos(i * (math.tau / 6.0)) * ice_r),
                    int(sy + math.sin(i * (math.tau / 6.0)) * ice_r),
                )
                for i in range(6)
            ]
            pygame.draw.polygon(surface, (110, 250, 255), hex_pts, 2)

        if not self.purifying and not self.is_airborne and is_lit:
            self.rgb.draw_indicators(surface, sx, sy, self.radius + 3, elapsed_time, thickness=3)

    def draw_eyes_overlay(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive or self.purifying:
            return
        sx = self.x - cam_offset[0]
        sy = self.y - cam_offset[1] - self.height_offset
        sw, sh = surface.get_size()
        r = self.radius * self.air_scale
        if sx < -r - 30 or sx > sw + r + 30 or sy < -r - 30 or sy > sh + r + 30:
            return

        # Si el sprite pixel art de Estruendo está activo, ya incluye ojos brillantes;
        # solo dibujamos la barra de resistencia de 2 ciclos bien alineada sobre su cabeza.
        use_custom_estruendo = USE_PIXEL_ART_CHARACTERS and get_sprite_assets().has_estruendo
        if not use_custom_estruendo:
            # Ojos intensos direccionales de respaldo mirando activamente al jugador
            ang = self.look_angle
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            eye_l = _rotate_points([(r * 0.42, -r * 0.30)], ang, sx, sy)[0]
            eye_r = _rotate_points([(r * 0.42, r * 0.30)], ang, sx, sy)[0]
            eye_col = COLOR_WARNING if self.leap_state in ("prep", "air") else (255, 86, 98)
            px_off = int(round(cos_a * 1.6))
            py_off = int(round(sin_a * 1.6))
            if self.rgb.active_count() == 0 or self.leap_state in ("prep", "air"):
                halo = pygame.Surface((18, 18), pygame.SRCALPHA)
                pygame.draw.circle(halo, (*eye_col, 108), (9, 9), 8)
                for ex, ey in (eye_l, eye_r):
                    surface.blit(halo, (ex - 9, ey - 9))
            for ex, ey in (eye_l, eye_r):
                pygame.draw.circle(surface, (28, 10, 16), (ex, ey), 5)
                pygame.draw.circle(surface, eye_col, (ex, ey), 4)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex + px_off, ey + py_off), 2)

        # Barra de resistencia de 2 segmentos sobre su cabeza
        seg_w = 20 if use_custom_estruendo else 18
        seg_h = 6 if use_custom_estruendo else 5
        gap = 4
        total_w = seg_w * self.max_cycles + gap * (self.max_cycles - 1)
        bx = int(sx - total_w * 0.5)
        by = int(sy - (90 if use_custom_estruendo else (r + 16)))
        pygame.draw.rect(surface, (14, 14, 22), (bx - 2, by - 2, total_w + 4, seg_h + 4), border_radius=3)
        for i in range(self.max_cycles):
            rx = bx + i * (seg_w + gap)
            if i < self.cycles_remaining:
                col = COLOR_PURE_WHITE if self.armor_crack_flash > 0.15 else (255, 118, 128)
                pygame.draw.rect(surface, col, (rx, by, seg_w, seg_h), border_radius=2)
            else:
                pygame.draw.rect(surface, (46, 38, 54), (rx, by, seg_w, seg_h), border_radius=2)


class IllusionTiger:
    """Copia ilusoria de la Fase 2 del jefe (admite un color a la vez)."""

    def __init__(self, x: float, y: float, orbit_offset: float) -> None:
        self.x = x
        self.y = y
        self.radius = ILLUSION_TIGER_RADIUS
        self.orbit_offset = orbit_offset
        self.facing_angle = 0.0
        self.age = 0.0
        self.hit_pulse = 0.0
        self.telegraph_timer = 0.0
        self.swap_blinking = False
        self.active_channel: str | None = None
        self.color_timer = 0.0
        self.color_duration = ILLUSION_COLOR_DURATION

    @property
    def color_ratio(self) -> float:
        if self.active_channel is None:
            return 0.0
        return max(0.0, min(1.0, self.color_timer / self.color_duration))

    @property
    def display_color(self) -> tuple[int, int, int]:
        if self.active_channel is None:
            return COLOR_SHADOW_BASE
        return CHANNEL_COLORS[self.active_channel]

    def apply_color(self, channel: str) -> None:
        if channel in CHANNEL_ORDER:
            self.active_channel = channel
            self.color_timer = self.color_duration
            self.hit_pulse = 0.16

    def update_timer(self, dt: float) -> None:
        self.age += dt
        if self.hit_pulse > 0.0:
            self.hit_pulse = max(0.0, self.hit_pulse - dt)
        if self.color_timer > 0.0:
            self.color_timer = max(0.0, self.color_timer - dt)
            if self.color_timer <= 0.0:
                self.active_channel = None

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        converging: bool = False,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if self.swap_blinking and not converging and int(elapsed_time * 22) % 2 == 0:
            return

        cam_x, cam_y = cam_offset
        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.radius * 3.0) + 32
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        s = (self.radius / BOSS_RADIUS) * (1.0 + self.hit_pulse * 0.45)
        base_color = COLOR_PURE_WHITE if (converging and int(elapsed_time * 20) % 2 == 0) else self.display_color
        is_lit = self.active_channel is not None

        aura_r = int(self.radius * 1.55)
        aura = pygame.Surface((aura_r * 2 + 4, aura_r * 2 + 4), pygame.SRCALPHA)
        aura_col = base_color if is_lit else (145, 55, 195)
        aura_alpha = 115 if is_lit else 55
        pygame.draw.circle(aura, (*aura_col, aura_alpha), (aura_r + 2, aura_r + 2), aura_r)
        surface.blit(aura, (int(sx) - aura_r - 2, int(sy) - aura_r - 2))

        used_custom_sprite = False
        if USE_PIXEL_ART_CHARACTERS:
            assets = get_sprite_assets()
            if assets.has_illusion_tiger:
                if converging and int(elapsed_time * 20) % 2 == 0:
                    ill_state: object = "white_flash"
                elif self.active_channel == "r":
                    ill_state = (True, False, False)
                elif self.active_channel == "g":
                    ill_state = (False, True, False)
                elif self.active_channel == "b":
                    ill_state = (False, False, True)
                else:
                    ill_state = (False, False, False)

                row_idx = 2 if self.telegraph_timer > 0.0 else 1
                frame_idx = int(self.age * (10.0 if row_idx == 2 else 7.5)) % 4
                facing_right = math.cos(self.facing_angle) >= 0.0
                spr = assets.get_illusion_tiger_frame(ill_state, row_idx, facing_right, frame_idx)
                if spr is not None:
                    sw_s, sh_s = spr.get_size()
                    pygame.draw.ellipse(surface, (8, 10, 16), (int(sx) - 34, int(sy) + 22, 68, 16))
                    surface.blit(spr, (int(sx) - sw_s // 2, int(sy) - sh_s + 36))
                    used_custom_sprite = True

        if not used_custom_sprite:
            tail_wag = math.sin(self.age * 7.5) * 14.0
            tail_local = [
                (-26 * s, -4 * s),
                (-48 * s, tail_wag * 0.5 - 3 * s),
                (-62 * s, tail_wag),
                (-48 * s, tail_wag * 0.5 + 4 * s),
                (-26 * s, 4 * s),
            ]
            pygame.draw.polygon(surface, base_color, _rotate_points(tail_local, self.facing_angle, sx, sy))

            silhouette_local = [
                (44 * s, -8 * s),
                (44 * s, 8 * s),
                (30 * s, 18 * s),
                (20 * s, 28 * s),
                (9 * s, 21 * s),
                (-6 * s, 26 * s),
                (-28 * s, 18 * s),
                (-35 * s, 0),
                (-28 * s, -18 * s),
                (-6 * s, -26 * s),
                (9 * s, -21 * s),
                (20 * s, -28 * s),
                (30 * s, -18 * s),
            ]
            sil_pts = _rotate_points(silhouette_local, self.facing_angle, sx, sy)
            pygame.draw.polygon(surface, base_color, sil_pts)

            ear_l = _rotate_points([(16 * s, -18 * s), (5 * s, -35 * s), (26 * s, -23 * s)], self.facing_angle, sx, sy)
            ear_r = _rotate_points([(16 * s, 18 * s), (5 * s, 35 * s), (26 * s, 23 * s)], self.facing_angle, sx, sy)
            pygame.draw.polygon(surface, base_color, ear_l)
            pygame.draw.polygon(surface, base_color, ear_r)

            rim_col = COLOR_PURE_WHITE if (is_lit or self.swap_blinking) else (185, 110, 235)
            pygame.draw.polygon(surface, rim_col, sil_pts, 2)
            pygame.draw.polygon(surface, rim_col, ear_l, 2)
            pygame.draw.polygon(surface, rim_col, ear_r, 2)

        arc_r = int(self.radius + 9)
        arc_rect = pygame.Rect(int(sx) - arc_r, int(sy) - arc_r, arc_r * 2, arc_r * 2)
        pygame.draw.circle(surface, (58, 62, 84), (int(sx), int(sy)), arc_r, 2)
        if self.active_channel is not None and self.color_ratio > 0.0:
            arc_col = CHANNEL_COLORS[self.active_channel]
            if self.color_timer < 1.3 and int(elapsed_time * 14) % 2 == 0:
                arc_col = COLOR_PURE_WHITE
            start_a = math.pi * 0.5
            end_a = start_a + math.tau * self.color_ratio
            pygame.draw.arc(surface, arc_col, arc_rect, start_a, end_a, 4)

    def draw_eyes_overlay(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        sx = self.x - cam_offset[0]
        sy = self.y - cam_offset[1]
        sw, sh = surface.get_size()
        margin = int(self.radius * 2.5) + 32
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        use_custom_ill = USE_PIXEL_ART_CHARACTERS and get_sprite_assets().has_illusion_tiger
        s = self.radius / BOSS_RADIUS
        if not use_custom_ill:
            eye_col = (255, 225, 85) if self.active_channel is None else COLOR_PURE_WHITE
            eye_l = _rotate_points([(33 * s, -11 * s), (24 * s, -6 * s), (28 * s, -15 * s)], self.facing_angle, sx, sy)
            eye_r = _rotate_points([(33 * s, 11 * s), (24 * s, 6 * s), (28 * s, 15 * s)], self.facing_angle, sx, sy)
            pygame.draw.polygon(surface, eye_col, eye_l)
            pygame.draw.polygon(surface, eye_col, eye_r)

        if self.telegraph_timer > 0.0:
            mouth_pos = _rotate_points([(44 * s, 0)], self.facing_angle, sx, sy)[0]
            pygame.draw.circle(surface, (255, 110, 210), mouth_pos, 6)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth_pos, 2)

        if self.active_channel is not None:
            badge_y = int(sy - (66 if use_custom_ill else (self.radius + 18)))
            ch_col = CHANNEL_COLORS[self.active_channel]
            pygame.draw.circle(surface, (16, 18, 28), (int(sx), badge_y), 11)
            pygame.draw.circle(surface, ch_col, (int(sx), badge_y), 11, 2)
            lbl = font.render(CHANNEL_LABELS[self.active_channel], True, COLOR_PURE_WHITE)
            surface.blit(lbl, lbl.get_rect(center=(int(sx), badge_y)))


class Boss:
    """Jefe final: El Tigre de Sombras y su fase de Los 3 Tigres."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.radius = BOSS_RADIUS
        self.hp = BOSS_MAX_HP
        self.max_hp = BOSS_MAX_HP
        self.rgb = RGBChannels(BOSS_RGB_CHANNEL_DURATION)
        self.alive = True

        self.facing_angle = math.pi / 2.0
        self.facing_right = True
        self.age = 0.0
        self.flash_timer = 0.0
        self.wrong_flash_timer = 0.0
        self.hit_pulse = 0.0
        self.attack_anim_timer = 0.0
        self.hurt_anim_timer = 0.0
        self._last_move_vx = 0.0
        self._last_move_vy = 0.0
        self.kb_vx = 0.0
        self.kb_vy = 0.0

        self.required_sequence: list[str] = list(CHANNEL_ORDER)
        self.sequence_progress: int = 0
        self._roll_new_sequence()

        self.strafe_dir = 1.0
        self.strafe_switch_timer = 2.6
        self.lunge_timer = 4.0

        self.shoot_timer = 1.4
        self.telegraph_timer = 0.0
        self.pending_burst = False
        self.pending_punish_fan = False

        self.enraged = False
        self.reorganize_timer = 0.0
        self.illusion_stage = 0  # 0: ninguna, 1: 1ra fase Los 3 Tigres (~66%), 2: 2da fase (~33%)
        self.illusion_triggered = False
        self.in_illusion_phase = False
        self.illusion_tigers: list[IllusionTiger] = []
        self.illusion_converging = False
        self.converge_timer = 0.0
        self.orbit_base_angle = 0.0
        self.orbit_cx = x
        self.orbit_cy = y
        self.illusion_shoot_timer = ILLUSION_SHOOT_INTERVAL_PHASE1
        self.illusion_shooter_idx = 0
        self.illusion_swap_timer = ILLUSION_SWAP_INTERVAL

        # Furia Intangible (~2.5 s) tras perder 1 PV o cada 9.5 s en fase normal
        self.intangible_timer = 0.0
        self.intangible_cooldown_timer = BOSS_INTANGIBLE_INTERVAL
        self.intangible_dash_state = "idle"  # "idle" | "telegraph" | "dash" | "recover"
        self.intangible_dash_timer = 0.0
        self.intangible_dashes_left = 0
        self.intangible_dash_dir = (1.0, 0.0)
        self.intangible_dash_target = (x, y)
        self.intangible_afterimages: list[dict[str, object]] = []
        self._intangible_afterimage_timer = 0.0
        self._pending_intangible_hazards = False
        self.claw_slashes: list[dict[str, object]] = []
        self._dash_claw_timer = 0.0
        self.just_entered_intangible = False
        self.just_materialized = False
        self.just_started_dash_telegraph = False
        self.just_launched_dash = False

        # Secuencia dramática de derrota (1.8 s)
        self.dying = False
        self.death_timer = 0.0
        self.death_origin = (x, y)
        self.death_flash_color: tuple[int, int, int] | None = None
        self.death_flash_key: str | None = None
        self.death_flash_timer = 0.0

        # Ataques tácticos en Ronda 2: Púas en área y Barreras de sombras
        self.spike_attack_timer = 3.2
        self.wall_attack_timer = 5.4

    def _roll_new_sequence(self) -> None:
        prev = list(self.required_sequence)
        seq = list(CHANNEL_ORDER)
        for _ in range(6):
            random.shuffle(seq)
            if seq != prev:
                break
        self.required_sequence = seq
        self.sequence_progress = 0

    @property
    def next_required_channel(self) -> str:
        idx = min(self.sequence_progress, len(self.required_sequence) - 1)
        return self.required_sequence[idx]

    @property
    def is_reorganizing(self) -> bool:
        return self.reorganize_timer > 0.0

    @property
    def is_intangible(self) -> bool:
        return self.intangible_timer > 0.0 and not self.in_illusion_phase and not self.dying

    @property
    def missing_hp(self) -> int:
        return self.max_hp - self.hp

    @property
    def current_speed(self) -> float:
        base = BOSS_BASE_SPEED + self.missing_hp * BOSS_SPEED_PER_MISSING_HP
        if self.enraged:
            base += BOSS_ENRAGED_SPEED_BONUS
        if self.rgb.is_active("g") and not self.in_illusion_phase and not self.is_intangible:
            base *= GREEN_SLOW_FACTOR
        return base

    @property
    def shoot_cooldown(self) -> float:
        cd = max(BOSS_MIN_SHOOT_COOLDOWN, BOSS_BASE_SHOOT_COOLDOWN - self.missing_hp * 0.10)
        if self.enraged:
            cd = max(0.68, cd * 0.84)
        return cd

    def apply_knockback(self, dir_x: float, dir_y: float) -> None:
        if self.in_illusion_phase or self.is_intangible or self.dying or not self.alive:
            return
        self.kb_vx = dir_x * BOSS_RED_KNOCKBACK_IMPULSE
        self.kb_vy = dir_y * BOSS_RED_KNOCKBACK_IMPULSE

    def start_death_sequence(self) -> None:
        """Inicia la secuencia dramática de derrota (1.8 s) manteniendo visible al jefe."""
        self.alive = False
        self.dying = True
        self.death_timer = BOSS_DEATH_DURATION
        self.death_origin = (self.x, self.y)
        self.death_flash_color = None
        self.death_flash_key = None
        self.death_flash_timer = 0.0
        self.in_illusion_phase = False
        self.illusion_converging = False
        self.illusion_tigers.clear()
        self.intangible_timer = 0.0
        self.intangible_dash_state = "idle"
        self.intangible_afterimages.clear()
        self.rgb.reset()

    def trigger_death_flash(self, color: tuple[int, int, int]) -> None:
        self.death_flash_color = color
        if color[0] >= color[1] and color[0] >= color[2]:
            self.death_flash_key = "death_r"
        elif color[1] >= color[0] and color[1] >= color[2]:
            self.death_flash_key = "death_g"
        else:
            self.death_flash_key = "death_b"
        self.death_flash_timer = 0.24

    def update_death(self, dt: float) -> None:
        if not self.dying:
            return
        self.age += dt
        if self.death_flash_timer > 0.0:
            self.death_flash_timer = max(0.0, self.death_flash_timer - dt)
        self.death_timer = max(0.0, self.death_timer - dt)
        prog = 1.0 - (self.death_timer / max(0.01, BOSS_DEATH_DURATION))
        jitter = 2.0 + 13.0 * (prog ** 1.3)
        ox, oy = self.death_origin
        self.x = ox + random.uniform(-jitter, jitter)
        self.y = oy + random.uniform(-jitter, jitter)

    def _enter_intangible_fury(self, player: Player | None = None) -> None:
        """Entra en estado oscuro/intangible durante ~2.5 s con púas, barreras y 1-2 embestidas."""
        self.intangible_timer = BOSS_INTANGIBLE_DURATION
        self.intangible_cooldown_timer = BOSS_INTANGIBLE_INTERVAL
        self.hurt_anim_timer = 0.36
        self.rgb.reset()
        self.sequence_progress = 0
        self.telegraph_timer = 0.0
        self.pending_burst = False
        self.pending_punish_fan = False
        self.kb_vx = 0.0
        self.kb_vy = 0.0
        self.intangible_dashes_left = 1 if self.hp >= 7 else 2
        self.intangible_dash_state = "telegraph"
        self.intangible_dash_timer = BOSS_INTANGIBLE_DASH_TELEGRAPH
        self._intangible_afterimage_timer = 0.0
        self._pending_intangible_hazards = True
        if player is not None:
            dx = player.x - self.x
            dy = player.y - self.y
            dist = math.hypot(dx, dy)
            if dist > 1e-3:
                self.intangible_dash_dir = (dx / dist, dy / dist)
                self.facing_angle = math.atan2(dy, dx)
            self.intangible_dash_target = (player.x, player.y)

    def _enter_illusion_phase(self, stage: int = 1) -> None:
        self.illusion_stage = max(self.illusion_stage, stage)
        self.in_illusion_phase = True
        self.illusion_triggered = True
        self.illusion_converging = False
        self.converge_timer = 0.0
        self.intangible_timer = 0.0
        self.intangible_dash_state = "idle"
        self.intangible_afterimages.clear()
        self._pending_intangible_hazards = False
        self.rgb.reset()
        self.sequence_progress = 0
        self.pending_burst = False
        self.pending_punish_fan = False
        self.telegraph_timer = 0.0
        self.orbit_base_angle = random.uniform(0.0, math.tau)
        is_fast = self.illusion_stage >= 2
        self.illusion_shoot_timer = (
            ILLUSION_SHOOT_INTERVAL_PHASE2 if is_fast else ILLUSION_SHOOT_INTERVAL_PHASE1
        )
        self.illusion_shooter_idx = 0
        self.illusion_swap_timer = (
            ILLUSION_SWAP_INTERVAL_FAST if is_fast else ILLUSION_SWAP_INTERVAL
        )
        self.spike_attack_timer = 3.2 if is_fast else 4.2
        self.wall_attack_timer = 5.4 if is_fast else 6.5

        # Formación triangular amplia (aún más abierta en la 2da división / Furia) respetando 1800x1200
        spread_r = ILLUSION_SPREAD_RADIUS_PHASE2 if is_fast else ILLUSION_SPREAD_RADIUS_PHASE1
        pad_x = spread_r + ILLUSION_TIGER_RADIUS + 20.0
        pad_y = spread_r * 0.88 + ILLUSION_TIGER_RADIUS + 20.0
        self.orbit_cx = max(ARENA_LEFT + pad_x, min(ARENA_RIGHT - pad_x, self.x))
        self.orbit_cy = max(ARENA_TOP + pad_y, min(ARENA_BOTTOM - pad_y, self.y))
        self.illusion_tigers = []
        t_margin = ILLUSION_TIGER_RADIUS + 14.0
        for i in range(3):
            offset = i * (math.tau / 3.0)
            ang = self.orbit_base_angle + offset
            tx = max(
                ARENA_LEFT + t_margin,
                min(ARENA_RIGHT - t_margin, self.orbit_cx + math.cos(ang) * spread_r),
            )
            ty = max(
                ARENA_TOP + t_margin,
                min(ARENA_BOTTOM - t_margin, self.orbit_cy + math.sin(ang) * (spread_r * 0.86)),
            )
            self.illusion_tigers.append(IllusionTiger(tx, ty, offset))

    def apply_illusion_color(self, tiger: IllusionTiger, channel: str) -> bool:
        if not self.in_illusion_phase or self.illusion_converging:
            return False
        tiger.apply_color(channel)
        assigned = {t.active_channel for t in self.illusion_tigers}
        if assigned == {"r", "g", "b"}:
            self.illusion_converging = True
            self.converge_timer = ILLUSION_CONVERGE_DURATION
            for t in self.illusion_tigers:
                t.telegraph_timer = 0.0
                t.swap_blinking = False
            return True
        return False

    def apply_color(self, channel: str, from_chain: bool = False) -> str:
        if not self.alive or self.dying or self.in_illusion_phase:
            return "none"
        if self.is_intangible:
            return "intangible"
        if self.flash_timer > 0.08:
            return "none"

        expected = self.next_required_channel
        if channel != expected:
            if from_chain:
                return "none"
            self.sequence_progress = 0
            self.rgb.reset()
            self.wrong_flash_timer = 0.30
            self.pending_punish_fan = True
            return "wrong_order"

        self.hit_pulse = 0.14
        self.rgb.activate(channel)
        self.sequence_progress += 1

        if self.sequence_progress >= len(self.required_sequence):
            self.hp = max(0, self.hp - 1)
            self.rgb.reset()
            self.flash_timer = BOSS_FLASH_DURATION
            self.hurt_anim_timer = 0.44
            self._roll_new_sequence()
            if self.hp <= 0:
                self.start_death_sequence()
                return "damaged"
            if self.hp <= BOSS_ILLUSION_PHASE1_HP and self.illusion_stage == 0:
                self._enter_illusion_phase(stage=1)
                return "entered_illusion"
            if self.hp <= BOSS_ILLUSION_PHASE2_HP and self.illusion_stage == 1:
                self._enter_illusion_phase(stage=2)
                return "entered_illusion"
            # Al perder 1 bloque de vida en fase normal entra en Furia Intangible (~2.5 s)
            self._enter_intangible_fury()
            return "damaged"

        return "step"

    def _spawn_claw_slash(
        self,
        x: float,
        y: float,
        angle: float,
        scale: float = 1.0,
        color: tuple[int, int, int] = (235, 92, 255),
        duration: float = 0.30,
    ) -> None:
        """Agrega un corte de triple garra luminosa en la arena al embestir o atacar."""
        self.claw_slashes.append(
            {
                "x": x,
                "y": y,
                "angle": angle,
                "scale": scale,
                "color": color,
                "life": duration,
                "max_life": duration,
                "flip": random.choice((-1.0, 1.0)),
            }
        )
        if len(self.claw_slashes) > 8:
            self.claw_slashes.pop(0)

    def _create_punish_fan(self, player: Player) -> list[Bullet]:
        self.attack_anim_timer = max(self.attack_anim_timer, 0.42)
        aim = math.atan2(player.y - self.y, player.x - self.x)
        self._spawn_claw_slash(
            self.x + math.cos(aim) * (self.radius * 0.85),
            self.y + math.sin(aim) * (self.radius * 0.85),
            aim,
            scale=1.15,
            color=(255, 76, 138),
            duration=0.34,
        )
        bullets: list[Bullet] = []
        for delta in (-0.26, 0.0, 0.26):
            ang = aim + delta
            sx = self.x + math.cos(ang) * (self.radius + 6)
            sy = self.y + math.sin(ang) * (self.radius + 6)
            bullets.append(
                Bullet(
                    sx,
                    sy,
                    math.cos(ang) * BOSS_PUNISH_FAN_SPEED,
                    math.sin(ang) * BOSS_PUNISH_FAN_SPEED,
                    channel=None,
                    is_enemy=True,
                    leaves_puddle=True,
                )
            )
        return bullets

    def create_burst_attack(self, player: Player) -> list[Bullet]:
        self.attack_anim_timer = max(self.attack_anim_timer, 0.42)
        count = BOSS_BURST_COUNT_BASE + min(5, self.missing_hp) + (2 if self.enraged else 0)
        base_angle = math.atan2(player.y - self.y, player.x - self.x)
        offset = math.pi / count
        projectiles: list[Bullet] = []
        speed = BOSS_BURST_BULLET_SPEED + min(6, self.missing_hp) * 9.0 + (18.0 if self.enraged else 0.0)
        for i in range(count):
            ang = base_angle + offset + (math.tau * i) / count
            sx = self.x + math.cos(ang) * (self.radius * 0.9)
            sy = self.y + math.sin(ang) * (self.radius * 0.9)
            projectiles.append(
                Bullet(
                    sx,
                    sy,
                    math.cos(ang) * speed,
                    math.sin(ang) * speed,
                    channel=None,
                    is_enemy=True,
                    leaves_puddle=(i % 2 == 0),
                )
            )
        return projectiles

    def _create_aimed_attack(self, player: Player) -> list[Bullet]:
        self.attack_anim_timer = max(self.attack_anim_timer, 0.40)
        aim = math.atan2(player.y - self.y, player.x - self.x)
        self._spawn_claw_slash(
            self.x + math.cos(aim) * (self.radius * 0.9),
            self.y + math.sin(aim) * (self.radius * 0.9),
            aim,
            scale=1.05 if self.enraged else 0.92,
            color=(255, 88, 175) if self.enraged else (218, 95, 255),
            duration=0.28,
        )
        speed = BOSS_BULLET_SPEED + min(6, self.missing_hp) * 11.0 + (22.0 if self.enraged else 0.0)
        if self.enraged:
            spread = [-0.30, -0.10, 0.10, 0.30]
        elif self.hp <= 4:
            spread = [-0.24, 0.0, 0.24]
        elif self.hp <= 6:
            spread = [-0.12, 0.12]
        else:
            spread = [0.0]

        bullets: list[Bullet] = []
        for delta in spread:
            ang = aim + delta
            sx = self.x + math.cos(ang) * (self.radius + 6)
            sy = self.y + math.sin(ang) * (self.radius + 6)
            bullets.append(
                Bullet(
                    sx,
                    sy,
                    math.cos(ang) * speed,
                    math.sin(ang) * speed,
                    channel=None,
                    is_enemy=True,
                    leaves_puddle=True,
                )
            )
        return bullets

    def _create_spike_zones(self, player: Player, aggressive: bool = False) -> list[ShadowSpikeZone]:
        """Ataque A: Invoca 3 a 5 zonas circulares de púas rodeando la ruta del jugador."""
        self.attack_anim_timer = max(self.attack_anim_timer, 0.42)
        lo = BOSS_SPIKE_COUNT_MIN + (1 if aggressive else 0)
        hi = BOSS_SPIKE_COUNT_MAX + (1 if (aggressive and self.enraged) else 0)
        count = random.randint(lo, hi)
        zones: list[ShadowSpikeZone] = [ShadowSpikeZone(player.x, player.y)]

        move_spd = math.hypot(player.vx, player.vy)
        if move_spd > 25.0:
            base_ang = math.atan2(player.vy, player.vx)
        else:
            base_ang = math.atan2(player.y - self.y, player.x - self.x)

        remaining = count - 1
        spread_offsets = [0.0, 1.05, -1.05, 2.2, -2.2, math.pi]
        for i in range(remaining):
            ang = base_ang + spread_offsets[i % len(spread_offsets)] + random.uniform(-0.22, 0.22)
            dist = random.uniform(112.0, 168.0)
            zx = player.x + math.cos(ang) * dist
            zy = player.y + math.sin(ang) * dist
            zones.append(ShadowSpikeZone(zx, zy))
        return zones

    def _create_shadow_barriers(
        self,
        player: Player,
        pillars: list[PrismPillar] | None = None,
        aggressive: bool = False,
    ) -> list[ShadowBarrier]:
        """Ataque B: Crea 1 o 2 muros temporales para cortar rutas de kiting o entre espejos."""
        self.attack_anim_timer = max(self.attack_anim_timer, 0.42)
        count = 2 if (aggressive or self.enraged or self.hp <= 3) else 1
        barriers: list[ShadowBarrier] = []

        move_spd = math.hypot(player.vx, player.vy)
        if move_spd > 30.0:
            kite_ang = math.atan2(player.vy, player.vx)
        else:
            kite_ang = math.atan2(player.y - self.y, player.x - self.x) + math.pi * 0.5

        for idx in range(count):
            if idx == 0:
                offset_ang = kite_ang
                dist = random.uniform(145.0, 185.0)
                wall_ang = kite_ang + math.pi * 0.5 + random.uniform(-0.18, 0.18)
            else:
                # Segundo muro flanqueando o bloqueando línea hacia un espejo cercano
                offset_ang = kite_ang + random.choice((-1.45, 1.45))
                dist = random.uniform(180.0, 230.0)
                wall_ang = offset_ang + math.pi * 0.5
                if pillars:
                    near = min(pillars, key=lambda m: math.hypot(m.x - player.x, m.y - player.y))
                    if math.hypot(near.x - player.x, near.y - player.y) < 360.0:
                        mid_x = (player.x + near.x) * 0.5
                        mid_y = (player.y + near.y) * 0.5
                        wall_ang = math.atan2(near.y - player.y, near.x - player.x) + math.pi * 0.5
                        length = random.uniform(BOSS_WALL_LENGTH_MIN, BOSS_WALL_LENGTH_MAX)
                        barriers.append(ShadowBarrier(mid_x, mid_y, wall_ang, length=length))
                        continue

            bx = player.x + math.cos(offset_ang) * dist
            by = player.y + math.sin(offset_ang) * dist
            length = random.uniform(BOSS_WALL_LENGTH_MIN, BOSS_WALL_LENGTH_MAX)
            barriers.append(ShadowBarrier(bx, by, wall_ang, length=length))

        return barriers

    def update(
        self,
        dt: float,
        player: Player,
        pillars: list[PrismPillar] | None = None,
        trees: list[Tree] | None = None,
    ) -> tuple[list[Bullet], list[ShadowSpikeZone], list[ShadowBarrier], bool, bool]:
        self.just_entered_intangible = False
        self.just_materialized = False
        self.just_started_dash_telegraph = False
        self.just_launched_dash = False

        if not self.alive:
            return [], [], [], False, False

        self.age += dt
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.wrong_flash_timer > 0.0:
            self.wrong_flash_timer = max(0.0, self.wrong_flash_timer - dt)
        if self.hit_pulse > 0.0:
            self.hit_pulse = max(0.0, self.hit_pulse - dt)
        if self.attack_anim_timer > 0.0:
            self.attack_anim_timer = max(0.0, self.attack_anim_timer - dt)
        if self.hurt_anim_timer > 0.0:
            self.hurt_anim_timer = max(0.0, self.hurt_anim_timer - dt)

        # Desvanecer siluetas fantasmales de embestidas y cortes de garra
        for ghost in self.intangible_afterimages:
            ghost["life"] = max(0.0, float(ghost["life"]) - dt)
        self.intangible_afterimages = [
            g for g in self.intangible_afterimages if float(g["life"]) > 0.0
        ]
        for slash in self.claw_slashes:
            slash["life"] = max(0.0, float(slash["life"]) - dt)
        self.claw_slashes = [s for s in self.claw_slashes if float(s["life"]) > 0.0]

        if self.in_illusion_phase:
            return self._update_illusion_phase(dt, player, pillars, trees)

        if self.reorganize_timer > 0.0:
            self.reorganize_timer = max(0.0, self.reorganize_timer - dt)
            dx = player.x - self.x
            dy = player.y - self.y
            if abs(dx) > 0.001 or abs(dy) > 0.001:
                target_angle = math.atan2(dy, dx)
                diff = (target_angle - self.facing_angle + math.pi) % math.tau - math.pi
                self.facing_angle += diff * min(1.0, 5.5 * dt)

            self.x += self.kb_vx * dt
            self.y += self.kb_vy * dt
            kb_damp = max(0.0, 1.0 - 9.0 * dt)
            self.kb_vx *= kb_damp
            self.kb_vy *= kb_damp

            if pillars:
                for pillar in pillars:
                    pillar.push_out_circle(self)
            if trees:
                for tree in trees:
                    if tree.has_collision:
                        tree.push_out_circle(self)

            margin = self.radius + 12
            self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
            self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))
            return [], [], [], False, False

        # Ventana de "Furia Intangible" (~2.5 s)
        if self.intangible_timer > 0.0:
            return self._update_intangible_fury(dt, player, pillars, trees)

        self.rgb.update(dt)
        for i in range(self.sequence_progress):
            if not self.rgb.is_active(self.required_sequence[i]):
                self.sequence_progress = 0
                self.rgb.reset()
                break

        # Temporizador periódico de Furia Intangible (cada 9-10 s en fase normal)
        self.intangible_cooldown_timer -= dt
        if self.intangible_cooldown_timer <= 0.0:
            self._enter_intangible_fury(player)
            self.just_entered_intangible = True
            self.just_started_dash_telegraph = True
            return self._update_intangible_fury(dt, player, pillars, trees)

        spawned_bullets: list[Bullet] = []
        spawned_spikes: list[ShadowSpikeZone] = []
        spawned_barriers: list[ShadowBarrier] = []

        if self.pending_punish_fan:
            self.pending_punish_fan = False
            spawned_bullets.extend(self._create_punish_fan(player))

        if self.pending_burst:
            self.pending_burst = False
            spawned_bullets.extend(self.create_burst_attack(player))
            self.shoot_timer = self.shoot_cooldown * 0.9

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)
        if dist > 0.001:
            dir_x = dx / dist
            dir_y = dy / dist
            target_angle = math.atan2(dy, dx)
            diff = (target_angle - self.facing_angle + math.pi) % math.tau - math.pi
            self.facing_angle += diff * min(1.0, 6.5 * dt)
        else:
            dir_x, dir_y = 1.0, 0.0

        self.strafe_switch_timer -= dt
        if self.strafe_switch_timer <= 0.0:
            self.strafe_dir *= -1.0
            self.strafe_switch_timer = random.uniform(1.6, 2.8) if self.enraged else random.uniform(2.0, 3.4)

        perp_x = -dir_y * self.strafe_dir
        perp_y = dir_x * self.strafe_dir

        if dist > 235.0:
            vx = dir_x * 0.85 + perp_x * 0.45
            vy = dir_y * 0.85 + perp_y * 0.45
        elif dist < 135.0:
            vx = -dir_x * 0.35 + perp_x * 0.95
            vy = -dir_y * 0.35 + perp_y * 0.95
        else:
            vx = dir_x * 0.35 + perp_x * 0.92
            vy = dir_y * 0.35 + perp_y * 0.92

        if trees:
            for tree in trees:
                if not tree.has_collision:
                    continue
                tdx = self.x - tree.x
                tdy = self.y - tree.y
                safe_r = tree.trunk_radius + self.radius + 46.0
                if abs(tdx) >= safe_r or abs(tdy) >= safe_r:
                    continue
                tdist = math.hypot(tdx, tdy)
                if 0.001 < tdist < safe_r:
                    ratio = (safe_r - tdist) / safe_r
                    nx = tdx / tdist
                    ny = tdy / tdist
                    vx += (nx * 0.9 - ny * 0.35 * self.strafe_dir) * ratio * 1.4
                    vy += (ny * 0.9 + nx * 0.35 * self.strafe_dir) * ratio * 1.4

        vlen = math.hypot(vx, vy)
        if vlen > 0.001:
            vx /= vlen
            vy /= vlen

        speed = self.current_speed * (0.45 if self.flash_timer > 0.0 else 1.0)
        self._last_move_vx = vx * speed
        self._last_move_vy = vy * speed
        if abs(self._last_move_vx) > 28.0:
            self.facing_right = self._last_move_vx >= 0.0
        elif abs(dx) > 8.0:
            self.facing_right = dx >= 0.0
        self.x += (self._last_move_vx + self.kb_vx) * dt
        self.y += (self._last_move_vy + self.kb_vy) * dt

        kb_damp = max(0.0, 1.0 - 9.0 * dt)
        self.kb_vx *= kb_damp
        self.kb_vy *= kb_damp

        if pillars:
            for pillar in pillars:
                pillar.push_out_circle(self)
        if trees:
            for tree in trees:
                if tree.has_collision:
                    tree.push_out_circle(self)

        margin = self.radius + 12
        self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
        self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))

        if self.telegraph_timer > 0.0:
            self.telegraph_timer -= dt
            if self.telegraph_timer <= 0.0:
                spawned_bullets.extend(self._create_aimed_attack(player))
                self.shoot_timer = self.shoot_cooldown
        else:
            self.shoot_timer -= dt
            if self.shoot_timer <= 0.0:
                self.telegraph_timer = 0.25 if self.enraged else 0.28

        # Ataque A: Púas en área (Trampas de sombras)
        self.spike_attack_timer -= dt
        if self.spike_attack_timer <= 0.0:
            spawned_spikes.extend(self._create_spike_zones(player))
            self.spike_attack_timer = BOSS_SPIKE_ENRAGED_COOLDOWN if self.enraged else BOSS_SPIKE_COOLDOWN

        # Ataque B: Barreras temporales de sombras
        self.wall_attack_timer -= dt
        if self.wall_attack_timer <= 0.0:
            spawned_barriers.extend(self._create_shadow_barriers(player, pillars))
            self.wall_attack_timer = BOSS_WALL_ENRAGED_COOLDOWN if self.enraged else BOSS_WALL_COOLDOWN

        return spawned_bullets, spawned_spikes, spawned_barriers, False, False

    def _update_intangible_fury(
        self,
        dt: float,
        player: Player,
        pillars: list[PrismPillar] | None,
        trees: list[Tree] | None = None,
    ) -> tuple[list[Bullet], list[ShadowSpikeZone], list[ShadowBarrier], bool, bool]:
        """Ventana de ~2.5 s de Furia Intangible: invoca púas+barreras y ejecuta 1-2 embestidas telegrafiadas."""
        spawned_spikes: list[ShadowSpikeZone] = []
        spawned_barriers: list[ShadowBarrier] = []

        if self._pending_intangible_hazards:
            self._pending_intangible_hazards = False
            spawned_spikes.extend(self._create_spike_zones(player, aggressive=True))
            spawned_barriers.extend(self._create_shadow_barriers(player, pillars, aggressive=True))
            self.just_started_dash_telegraph = True

        self.intangible_timer = max(0.0, self.intangible_timer - dt)

        # Máquina de estados de las embestidas rápidas telegrafiadas
        if self.intangible_dash_state == "telegraph":
            self.intangible_dash_timer -= dt
            # Apunta hacia el jugador al inicio del telegrafiado y fija la trayectoria al final
            if self.intangible_dash_timer > BOSS_INTANGIBLE_DASH_TELEGRAPH * 0.25:
                dx = player.x - self.x
                dy = player.y - self.y
                dist = math.hypot(dx, dy)
                if dist > 1e-3:
                    self.intangible_dash_dir = (dx / dist, dy / dist)
                    self.facing_angle = math.atan2(dy, dx)
                dash_dist = BOSS_INTANGIBLE_DASH_SPEED * BOSS_INTANGIBLE_DASH_DURATION
                tx = max(ARENA_LEFT + self.radius + 12, min(ARENA_RIGHT - self.radius - 12, self.x + self.intangible_dash_dir[0] * dash_dist))
                ty = max(ARENA_TOP + self.radius + 12, min(ARENA_BOTTOM - self.radius - 12, self.y + self.intangible_dash_dir[1] * dash_dist))
                self.intangible_dash_target = (tx, ty)

            if self.intangible_dash_timer <= 0.0:
                self.intangible_dash_state = "dash"
                self.intangible_dash_timer = BOSS_INTANGIBLE_DASH_DURATION
                self.intangible_dashes_left = max(0, self.intangible_dashes_left - 1)
                self._intangible_afterimage_timer = 0.0
                self._dash_claw_timer = 0.0
                self.just_launched_dash = True
                dash_ang = math.atan2(self.intangible_dash_dir[1], self.intangible_dash_dir[0])
                self._spawn_claw_slash(
                    self.x + self.intangible_dash_dir[0] * (self.radius * 0.9),
                    self.y + self.intangible_dash_dir[1] * (self.radius * 0.9),
                    dash_ang,
                    scale=1.35,
                    color=(245, 92, 255),
                    duration=0.36,
                )

        elif self.intangible_dash_state == "dash":
            self.intangible_dash_timer -= dt
            spd = BOSS_INTANGIBLE_DASH_SPEED * (1.10 if self.enraged else 1.0)
            self.x += self.intangible_dash_dir[0] * spd * dt
            self.y += self.intangible_dash_dir[1] * spd * dt
            if abs(self.intangible_dash_dir[0]) > 0.12:
                self.facing_right = self.intangible_dash_dir[0] >= 0.0

            self._dash_claw_timer += dt
            if self._dash_claw_timer >= 0.14:
                self._dash_claw_timer = 0.0
                dash_ang = math.atan2(self.intangible_dash_dir[1], self.intangible_dash_dir[0])
                self._spawn_claw_slash(
                    self.x + self.intangible_dash_dir[0] * (self.radius * 0.55),
                    self.y + self.intangible_dash_dir[1] * (self.radius * 0.55),
                    dash_ang,
                    scale=1.22,
                    color=(255, 112, 228),
                    duration=0.32,
                )

            self._intangible_afterimage_timer += dt
            if self._intangible_afterimage_timer >= 0.045:
                self._intangible_afterimage_timer = 0.0
                self.intangible_afterimages.append(
                    {
                        "x": self.x,
                        "y": self.y,
                        "angle": self.facing_angle,
                        "facing_right": self.facing_right,
                        "life": 0.28,
                        "max_life": 0.28,
                    }
                )
                if len(self.intangible_afterimages) > 7:
                    self.intangible_afterimages.pop(0)

            if self.intangible_dash_timer <= 0.0:
                self.intangible_dash_state = "recover"
                self.intangible_dash_timer = 0.28

        elif self.intangible_dash_state == "recover":
            self.intangible_dash_timer -= dt
            dx = player.x - self.x
            dy = player.y - self.y
            if abs(dx) > 1e-3 or abs(dy) > 1e-3:
                target_ang = math.atan2(dy, dx)
                diff = (target_ang - self.facing_angle + math.pi) % math.tau - math.pi
                self.facing_angle += diff * min(1.0, 9.0 * dt)
            if self.intangible_dash_timer <= 0.0:
                if self.intangible_dashes_left > 0 and self.intangible_timer > 0.72:
                    self.intangible_dash_state = "telegraph"
                    self.intangible_dash_timer = BOSS_INTANGIBLE_DASH_TELEGRAPH
                    self.just_started_dash_telegraph = True
                else:
                    self.intangible_dash_state = "idle"
        else:
            # Acecho sombrío mientras termina de materializarse
            dx = player.x - self.x
            dy = player.y - self.y
            dist = math.hypot(dx, dy)
            if dist > 1e-3:
                dir_x, dir_y = dx / dist, dy / dist
                perp_x, perp_y = -dir_y * self.strafe_dir, dir_x * self.strafe_dir
                spd = self.current_speed * 0.95
                self.x += (perp_x * 0.85 + dir_x * 0.25) * spd * dt
                self.y += (perp_y * 0.85 + dir_y * 0.25) * spd * dt
                target_ang = math.atan2(dy, dx)
                diff = (target_ang - self.facing_angle + math.pi) % math.tau - math.pi
                self.facing_angle += diff * min(1.0, 7.5 * dt)

        margin = self.radius + 14
        self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
        self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))

        # Fin de la ventana de Furia Intangible -> materialización y nueva secuencia RGB
        if self.intangible_timer <= 0.0:
            self.intangible_dash_state = "idle"
            self.intangible_dash_timer = 0.0
            self.intangible_dashes_left = 0
            if pillars:
                for pillar in pillars:
                    pillar.push_out_circle(self)
            if trees:
                for tree in trees:
                    if tree.has_collision:
                        tree.push_out_circle(self)
            self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
            self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))
            self.rgb.reset()
            self._roll_new_sequence()
            self.flash_timer = 0.22
            self.intangible_cooldown_timer = BOSS_INTANGIBLE_INTERVAL
            self.shoot_timer = max(self.shoot_timer, 0.75)
            self.spike_attack_timer = max(self.spike_attack_timer, 2.8)
            self.wall_attack_timer = max(self.wall_attack_timer, 4.0)
            self.just_materialized = True

        return [], spawned_spikes, spawned_barriers, False, False

    def _update_illusion_phase(
        self,
        dt: float,
        player: Player,
        pillars: list[PrismPillar] | None,
        trees: list[Tree] | None = None,
    ) -> tuple[list[Bullet], list[ShadowSpikeZone], list[ShadowBarrier], bool, bool]:
        # Desplaza suavemente el centro de órbita hacia la zona del jugador respetando la dispersión triangular
        is_fast = self.illusion_stage >= 2
        spread_r = ILLUSION_SPREAD_RADIUS_PHASE2 if is_fast else ILLUSION_SPREAD_RADIUS_PHASE1
        pad_x = spread_r + ILLUSION_TIGER_RADIUS + 24.0
        pad_y = spread_r * 0.88 + ILLUSION_TIGER_RADIUS + 24.0
        drift = min(1.0, dt * 0.65)
        target_cx = max(ARENA_LEFT + pad_x, min(ARENA_RIGHT - pad_x, player.x))
        target_cy = max(ARENA_TOP + pad_y, min(ARENA_BOTTOM - pad_y, player.y))
        if not self.illusion_converging:
            self.orbit_cx += (target_cx - self.orbit_cx) * drift
            self.orbit_cy += (target_cy - self.orbit_cy) * drift
        cx = self.orbit_cx
        cy = self.orbit_cy

        if self.illusion_converging:
            self.converge_timer -= dt
            pull = min(1.0, dt * 8.5)
            for tiger in self.illusion_tigers:
                tiger.age += dt
                dx = cx - tiger.x
                dy = cy - tiger.y
                tiger.x += dx * pull
                tiger.y += dy * pull
                if abs(dx) > 1.0 or abs(dy) > 1.0:
                    tiger.facing_angle = math.atan2(dy, dx)

            if self.converge_timer <= 0.0:
                self.hp = max(0, self.hp - 1)
                self.x = cx
                self.y = cy
                # Evitar materializarse encima del jugador tras romper la ilusión
                safe_dist = self.radius + player.radius + 95.0
                dxp = self.x - player.x
                dyp = self.y - player.y
                pdist = math.hypot(dxp, dyp)
                if pdist < safe_dist:
                    if pdist > 1e-3:
                        nx, ny = dxp / pdist, dyp / pdist
                    else:
                        nx, ny = 0.0, -1.0
                    self.x = player.x + nx * safe_dist
                    self.y = player.y + ny * safe_dist
                    margin = self.radius + 16
                    self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
                    self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))
                    if pillars:
                        for pillar in pillars:
                            pillar.push_out_circle(self)
                    if trees:
                        for tree in trees:
                            if tree.has_collision:
                                tree.push_out_circle(self)

                self.in_illusion_phase = False
                self.illusion_converging = False
                self.illusion_tigers.clear()
                self.rgb.reset()
                self._roll_new_sequence()
                self.flash_timer = BOSS_FLASH_DURATION * 1.4
                if self.illusion_stage >= 2:
                    self.enraged = True
                self.telegraph_timer = 0.0
                self.pending_burst = False
                self.pending_punish_fan = False
                self.intangible_cooldown_timer = BOSS_INTANGIBLE_INTERVAL
                self.spike_attack_timer = 2.6 if self.enraged else 3.2
                self.wall_attack_timer = 3.8 if self.enraged else 4.8
                if self.hp <= 0:
                    self.start_death_sequence()
                else:
                    self.reorganize_timer = BOSS_ENRAGE_BREATHER_DURATION
                    self.shoot_timer = 0.35
                return [], [], [], True, False
            return [], [], [], False, False

        is_fast = self.illusion_stage >= 2
        swap_interval = ILLUSION_SWAP_INTERVAL_FAST if is_fast else ILLUSION_SWAP_INTERVAL
        orbit_speed = ILLUSION_ORBIT_SPEED_PHASE2 if is_fast else ILLUSION_ORBIT_SPEED_PHASE1
        shoot_interval = ILLUSION_SHOOT_INTERVAL_PHASE2 if is_fast else ILLUSION_SHOOT_INTERVAL_PHASE1

        swapped = False
        self.illusion_swap_timer -= dt
        blinking = self.illusion_swap_timer <= ILLUSION_SWAP_BLINK_TIME
        for tiger in self.illusion_tigers:
            tiger.swap_blinking = blinking

        if self.illusion_swap_timer <= 0.0 and len(self.illusion_tigers) == 3:
            self.illusion_swap_timer = swap_interval
            direction = random.choice((1, 2))
            coords = [(t.x, t.y, t.orbit_offset) for t in self.illusion_tigers]
            for i, tiger in enumerate(self.illusion_tigers):
                nx, ny, noff = coords[(i + direction) % 3]
                tiger.x = nx
                tiger.y = ny
                tiger.orbit_offset = noff
                tiger.swap_blinking = False
            swapped = True

        self.orbit_base_angle += orbit_speed * dt
        rx = spread_r + math.sin(self.age * (1.8 if is_fast else 1.4)) * 22.0
        ry = spread_r * 0.86 + math.cos(self.age * (1.8 if is_fast else 1.4)) * 18.0
        spawned_bullets: list[Bullet] = []

        for tiger in self.illusion_tigers:
            tiger.update_timer(dt)
            ang = self.orbit_base_angle + tiger.orbit_offset
            target_x = cx + math.cos(ang) * rx
            target_y = cy + math.sin(ang) * ry
            follow = min(1.0, dt * (6.8 if is_fast else 5.2))
            tiger.x += (target_x - tiger.x) * follow
            tiger.y += (target_y - tiger.y) * follow
            if pillars:
                for pillar in pillars:
                    pillar.push_out_circle(tiger)
            if trees:
                for tree in trees:
                    if tree.has_collision:
                        tree.push_out_circle(tiger)

            margin = tiger.radius + 10
            tiger.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, tiger.x))
            tiger.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, tiger.y))

            target_ang = math.atan2(player.y - tiger.y, player.x - tiger.x)
            diff = (target_ang - tiger.facing_angle + math.pi) % math.tau - math.pi
            tiger.facing_angle += diff * min(1.0, 7.0 * dt)

            if tiger.telegraph_timer > 0.0:
                tiger.telegraph_timer -= dt
                if tiger.telegraph_timer <= 0.0:
                    aim = math.atan2(player.y - tiger.y, player.x - tiger.x)
                    spd = BOSS_BULLET_SPEED + (42.0 if is_fast else 25.0)
                    sx = tiger.x + math.cos(aim) * (tiger.radius + 6)
                    sy = tiger.y + math.sin(aim) * (tiger.radius + 6)
                    spawned_bullets.append(
                        Bullet(
                            sx,
                            sy,
                            math.cos(aim) * spd,
                            math.sin(aim) * spd,
                            channel=None,
                            is_enemy=True,
                            leaves_puddle=True,
                        )
                    )

        self.illusion_shoot_timer -= dt
        if self.illusion_shoot_timer <= 0.0 and self.illusion_tigers:
            shooter = self.illusion_tigers[self.illusion_shooter_idx % len(self.illusion_tigers)]
            shooter.telegraph_timer = 0.26 if is_fast else 0.30
            self.illusion_shooter_idx = (self.illusion_shooter_idx + 1) % len(self.illusion_tigers)
            self.illusion_shoot_timer = shoot_interval

        spawned_spikes: list[ShadowSpikeZone] = []
        self.spike_attack_timer -= dt
        if self.spike_attack_timer <= 0.0:
            spawned_spikes.extend(self._create_spike_zones(player))
            self.spike_attack_timer = BOSS_SPIKE_COOLDOWN * (1.20 if is_fast else 1.45)

        return spawned_bullets, spawned_spikes, [], False, swapped

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive and not self.dying:
            return

        cam_x, cam_y = cam_offset
        if self.in_illusion_phase:
            if len(self.illusion_tigers) == 3:
                pts = [(int(t.x - cam_x), int(t.y - cam_y)) for t in self.illusion_tigers]
                line_col = COLOR_PURE_WHITE if self.illusion_converging else (95, 58, 130)
                pygame.draw.polygon(surface, line_col, pts, 2 if self.illusion_converging else 1)
            for tiger in self.illusion_tigers:
                tiger.draw(surface, elapsed_time, converging=self.illusion_converging, cam_offset=cam_offset)
            return

        # Telegrafiado de embestida en el suelo durante Furia Intangible
        if self.is_intangible and self.intangible_dash_state == "telegraph":
            p0 = (int(self.x - cam_x), int(self.y - cam_y))
            p1 = (
                int(self.intangible_dash_target[0] - cam_x),
                int(self.intangible_dash_target[1] - cam_y),
            )
            pulse = 0.55 + 0.45 * math.sin(elapsed_time * 24.0)
            warn_col = (255, int(68 + 80 * pulse), 185)
            # Carril de peligro punteado
            dx_l = p1[0] - p0[0]
            dy_l = p1[1] - p0[1]
            length = math.hypot(dx_l, dy_l)
            if length > 20.0:
                ux, uy = dx_l / length, dy_l / length
                nx, ny = -uy * (self.radius * 0.62), ux * (self.radius * 0.62)
                lane_pts = [
                    (int(p0[0] + nx), int(p0[1] + ny)),
                    (int(p1[0] + nx), int(p1[1] + ny)),
                    (int(p1[0] - nx), int(p1[1] - ny)),
                    (int(p0[0] - nx), int(p0[1] - ny)),
                ]
                pygame.draw.polygon(surface, (150, 35, 135), lane_pts, 1)
                pygame.draw.line(surface, warn_col, p0, p1, 3)
                # Punta de flecha de dirección de embestida
                tip = p1
                left_w = (int(tip[0] - ux * 18 - uy * 11), int(tip[1] - uy * 18 + ux * 11))
                right_w = (int(tip[0] - ux * 18 + uy * 11), int(tip[1] - uy * 18 - ux * 11))
                pygame.draw.polygon(surface, warn_col, [tip, left_w, right_w])

        # Estelas sombrías de las embestidas intangibles
        assets = get_sprite_assets() if USE_PIXEL_ART_CHARACTERS else None
        use_custom_boss = bool(assets is not None and assets.has_boss_tiger)
        for ghost in self.intangible_afterimages:
            gx = float(ghost["x"]) - cam_x
            gy = float(ghost["y"]) - cam_y
            g_ang = float(ghost["angle"])
            ratio = float(ghost["life"]) / max(0.01, float(ghost["max_life"]))
            if use_custom_boss and assets is not None:
                g_right = bool(ghost.get("facing_right", self.facing_right))
                g_spr = assets.get_boss_tiger_frame("intangible", 2, g_right, 2)
                if g_spr is not None:
                    # Estela sombría reutilizando la textura pre-cacheada (sin crear superficies)
                    gw, gh = g_spr.get_size()
                    surface.blit(g_spr, (int(gx) - gw // 2, int(gy) - gh + 44))
                    continue
            g_surf = pygame.Surface((130, 130), pygame.SRCALPHA)
            gc = 65
            g_pts = _rotate_points(
                [(42, -8), (42, 8), (22, 26), (-4, 24), (-32, 0), (-4, -24), (22, -26)],
                g_ang,
                gc,
                gc,
            )
            pygame.draw.polygon(g_surf, (95, 28, 138, int(115 * ratio)), g_pts)
            pygame.draw.polygon(g_surf, (230, 90, 255, int(145 * ratio)), g_pts, 2)
            surface.blit(g_surf, (int(gx) - gc, int(gy) - gc))

        # Cortes de triple garra luminosa durante embestidas y ataques del Tigre
        for slash in self.claw_slashes:
            sl_x = float(slash["x"]) - cam_x
            sl_y = float(slash["y"]) - cam_y
            sl_ang = float(slash["angle"])
            sl_scale = float(slash["scale"])
            sl_col = slash["color"]
            flip = float(slash["flip"])
            ratio = float(slash["life"]) / max(0.01, float(slash["max_life"]))
            prog = 1.0 - ratio
            alpha_main = int(220 * ratio)
            alpha_core = int(245 * ratio)
            buf_r = int(84 * sl_scale)
            sl_surf = pygame.Surface((buf_r * 2, buf_r * 2), pygame.SRCALPHA)
            for claw_idx in (-1, 0, 1):
                lat = claw_idx * 13.0 * sl_scale
                reach = (32.0 + 26.0 * prog) * sl_scale
                curve = flip * (18.0 + abs(claw_idx) * 4.0) * sl_scale
                local_arc = [
                    (-reach * 0.55, lat - curve * 0.55),
                    (0.0, lat + curve * 0.25),
                    (reach * 0.65, lat + curve * 0.72),
                    (reach * 0.92, lat + curve * 0.35),
                    (reach * 0.15, lat - curve * 0.05),
                ]
                pts_arc = _rotate_points(local_arc, sl_ang, buf_r, buf_r)
                pygame.draw.lines(sl_surf, (*sl_col, alpha_main), False, pts_arc[:4], max(2, int(5 * sl_scale * ratio)))
                pygame.draw.lines(sl_surf, (255, 255, 255, alpha_core), False, pts_arc[1:4], max(1, int(2 * sl_scale)))
            surface.blit(sl_surf, (int(sl_x) - buf_r, int(sl_y) - buf_r))

        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.radius * 3.0) + 40
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        is_white_flash = self.flash_timer > 0.0
        is_wrong_flash = self.wrong_flash_timer > 0.0
        is_roaring = self.reorganize_timer > 0.0
        is_intangible = self.is_intangible
        is_dying_flash = self.dying and self.death_flash_timer > 0.0 and self.death_flash_color is not None

        if is_dying_flash and self.death_flash_color is not None:
            base_color = self.death_flash_color
        elif self.dying:
            prog = 1.0 - (self.death_timer / max(0.01, BOSS_DEATH_DURATION))
            wh = int(min(255, 80 + 175 * prog))
            base_color = (wh, wh, min(255, wh + 18))
        elif is_intangible:
            base_color = (26, 16, 44)
        elif is_white_flash:
            base_color = COLOR_PURE_WHITE
        elif is_wrong_flash:
            base_color = (180, 28, 72)
        else:
            base_color = self.rgb.get_color()

        roar_pulse = 0.06 * math.sin(self.age * 24.0) if is_roaring else 0.0
        death_pulse = (0.10 * math.sin(self.age * 36.0)) if self.dying else 0.0
        scale = 1.0 + (0.09 if is_white_flash else self.hit_pulse * 0.4) + roar_pulse + death_pulse
        s = scale

        aura_r = int(self.radius * (2.25 if (is_intangible or self.dying) else (2.05 if is_roaring else (1.85 if self.enraged else 1.65))))
        aura = pygame.Surface((aura_r * 2 + 4, aura_r * 2 + 4), pygame.SRCALPHA)
        ac = aura_r + 2
        if is_dying_flash and self.death_flash_color is not None:
            aura_col = self.death_flash_color
        elif self.dying:
            aura_col = COLOR_PURE_WHITE
        elif is_intangible:
            aura_col = (145, 36, 205)
        elif is_white_flash:
            aura_col = COLOR_PURE_WHITE
        elif is_wrong_flash:
            aura_col = COLOR_DANGER
        elif is_roaring:
            aura_col = (245, 72, 138)
        elif base_color == COLOR_SHADOW_BASE:
            aura_col = (210, 40, 125) if self.enraged else (130, 35, 165)
        else:
            aura_col = base_color
        aura_alpha = (
            185
            if (is_white_flash or is_wrong_flash or is_dying_flash or self.dying)
            else (
                int(105 + 48 * math.sin(self.age * 16.0))
                if is_intangible
                else (
                    int(120 + 45 * math.sin(self.age * 16.0))
                    if is_roaring
                    else ((85 if self.enraged else 55) + self.rgb.active_count() * 26)
                )
            )
        )
        pygame.draw.circle(aura, (*aura_col, min(220, aura_alpha)), (ac, ac), aura_r)
        if is_intangible:
            # Anillo sombrío vibrante indicando estado intangible
            ring_r = int(aura_r * (0.72 + 0.14 * math.sin(self.age * 12.0)))
            pygame.draw.circle(aura, (220, 92, 255, 175), (ac, ac), ring_r, 3)
        surface.blit(aura, (int(sx) - ac, int(sy) - ac))

        # Sprite pixel art personalizado del Tigre de Sombras (4x4, pre-cacheado por RGB/estado)
        if use_custom_boss and assets is not None:
            # 1) Selección de estado/tinte pre-cacheado
            if self.dying:
                death_prog = 1.0 - (self.death_timer / max(0.01, BOSS_DEATH_DURATION))
                if is_dying_flash and self.death_flash_key is not None:
                    boss_state: object = self.death_flash_key
                elif death_prog >= 0.56:
                    # Humo sombrío desintegrándose con pulsos blancos antes de la gran explosión
                    boss_state = "white_flash" if int(self.age * 18.0) % 3 == 0 else (False, False, False)
                else:
                    boss_state = "white_flash"
            elif is_intangible:
                boss_state = "intangible"
            elif is_white_flash:
                boss_state = "white_flash"
            elif is_wrong_flash:
                boss_state = "wrong_flash"
            else:
                boss_state = (
                    self.rgb.is_active("r"),
                    self.rgb.is_active("g"),
                    self.rgb.is_active("b"),
                )

            # 2) Selección de fila y fotograma según estado de combate
            if self.dying:
                # Fila 3 (frames 2-3) integrados en la secuencia dramática de derrota (1.8 s)
                death_prog = 1.0 - (self.death_timer / max(0.01, BOSS_DEATH_DURATION))
                row_idx = 3
                if death_prog < 0.24:
                    frame_idx = 1
                elif death_prog < 0.54:
                    frame_idx = 2
                else:
                    frame_idx = 3
            elif (
                is_white_flash
                or is_wrong_flash
                or self.hurt_anim_timer > 0.0
                or (is_intangible and self.intangible_dash_state == "recover")
            ):
                # Fila 3 (frames 0-1): reacción al daño / bloque roto / transición Furia Intangible
                row_idx = 3
                frame_idx = 1 if (is_white_flash or self.hurt_anim_timer > 0.20) else 0
            elif (
                (is_intangible and self.intangible_dash_state in ("telegraph", "dash"))
                or self.telegraph_timer > 0.0
                or self.attack_anim_timer > 0.0
                or is_roaring
            ):
                # Fila 2 (frames 0-3): zarpazo / embestida / púas / barreras / Furia Intangible
                row_idx = 2
                if is_intangible and self.intangible_dash_state == "dash":
                    d_prog = 1.0 - max(0.0, self.intangible_dash_timer / max(0.01, BOSS_INTANGIBLE_DASH_DURATION))
                    frame_idx = min(3, 1 + int(max(0.0, min(0.999, d_prog)) * 3))
                elif (is_intangible and self.intangible_dash_state == "telegraph") or self.telegraph_timer > 0.0:
                    frame_idx = 0
                elif is_roaring:
                    frame_idx = 2 if int(self.age * 10.0) % 2 == 0 else 3
                else:
                    a_prog = 1.0 - max(0.0, self.attack_anim_timer / 0.42)
                    frame_idx = min(3, int(max(0.0, min(0.999, a_prog)) * 4))
            else:
                # Fila 0: acecho frontal / idle; Fila 1: desplazamiento lateral (prowl / walk)
                lateral_spd = abs(self._last_move_vx)
                vert_spd = abs(self._last_move_vy)
                if lateral_spd < 42.0 and (vert_spd > lateral_spd or math.hypot(lateral_spd, vert_spd) < 30.0):
                    row_idx = 0
                    frame_idx = int(self.age * (7.0 if self.enraged else 5.5)) % 4
                else:
                    row_idx = 1
                    frame_idx = int(self.age * (9.5 if self.enraged else 7.5)) % 4

            spr = assets.get_boss_tiger_frame(boss_state, row_idx, self.facing_right, frame_idx)
            if spr is not None:
                sw_s, sh_s = spr.get_size()
                if not self.dying:
                    pygame.draw.ellipse(surface, (6, 8, 14), (int(sx) - 52, int(sy) + 32, 104, 24))
                blit_y = (int(sy) - sh_s // 2) if (self.dying and frame_idx >= 2) else (int(sy) - sh_s + 52)
                surface.blit(spr, (int(sx) - sw_s // 2, blit_y))
                if not is_intangible and not self.dying:
                    self.rgb.draw_indicators(surface, sx, sy, self.radius + 16, elapsed_time, thickness=4)
                return

        # Si es intangible, dibujamos el cuerpo del tigre sobre una capa translúcida con alpha reducido
        if is_intangible:
            buf_size = 200
            target_surf = pygame.Surface((buf_size, buf_size), pygame.SRCALPHA)
            draw_cx, draw_cy = float(buf_size // 2), float(buf_size // 2)
        else:
            target_surf = surface
            draw_cx, draw_cy = sx, sy

        tail_wag = math.sin(self.age * (10.0 if (self.enraged or is_intangible) else 6.0)) * 15.0
        tail_local = [
            (-26 * s, -4 * s),
            (-46 * s, tail_wag * 0.45 - 3 * s),
            (-64 * s, tail_wag),
            (-50 * s, tail_wag * 0.55 + 5 * s),
            (-26 * s, 4 * s),
        ]
        tail_pts = _rotate_points(tail_local, self.facing_angle, draw_cx, draw_cy)
        pygame.draw.polygon(target_surf, base_color, tail_pts)

        paw_l = _rotate_points([(22 * s, -22 * s), (36 * s, -32 * s), (12 * s, -34 * s)], self.facing_angle, draw_cx, draw_cy)
        paw_r = _rotate_points([(22 * s, 22 * s), (36 * s, 32 * s), (12 * s, 34 * s)], self.facing_angle, draw_cx, draw_cy)
        pygame.draw.polygon(target_surf, base_color, paw_l)
        pygame.draw.polygon(target_surf, base_color, paw_r)

        silhouette_local = [
            (46 * s, -8 * s),
            (46 * s, 8 * s),
            (32 * s, 18 * s),
            (22 * s, 29 * s),
            (10 * s, 22 * s),
            (-4 * s, 28 * s),
            (-28 * s, 20 * s),
            (-36 * s, 0),
            (-28 * s, -20 * s),
            (-4 * s, -28 * s),
            (10 * s, -22 * s),
            (22 * s, -29 * s),
            (32 * s, -18 * s),
        ]
        silhouette_pts = _rotate_points(silhouette_local, self.facing_angle, draw_cx, draw_cy)
        pygame.draw.polygon(target_surf, base_color, silhouette_pts)

        ear_l = _rotate_points([(17 * s, -19 * s), (2 * s, -40 * s), (29 * s, -24 * s)], self.facing_angle, draw_cx, draw_cy)
        ear_r = _rotate_points([(17 * s, 19 * s), (2 * s, 40 * s), (29 * s, 24 * s)], self.facing_angle, draw_cx, draw_cy)
        ear_l_in = _rotate_points([(17 * s, -22 * s), (7 * s, -34 * s), (24 * s, -25 * s)], self.facing_angle, draw_cx, draw_cy)
        ear_r_in = _rotate_points([(17 * s, 22 * s), (7 * s, 34 * s), (24 * s, 25 * s)], self.facing_angle, draw_cx, draw_cy)
        # Mechones felinos en las mejillas (perfil más feroz)
        ruff_l = _rotate_points([(22 * s, -24 * s), (12 * s, -35 * s), (13 * s, -21 * s)], self.facing_angle, draw_cx, draw_cy)
        ruff_r = _rotate_points([(22 * s, 24 * s), (12 * s, 35 * s), (13 * s, 21 * s)], self.facing_angle, draw_cx, draw_cy)
        pygame.draw.polygon(target_surf, base_color, ruff_l)
        pygame.draw.polygon(target_surf, base_color, ruff_r)
        pygame.draw.polygon(target_surf, base_color, ear_l)
        pygame.draw.polygon(target_surf, base_color, ear_r)

        stripe_color = (210, 215, 232) if (is_white_flash or self.dying) else (
            (135, 58, 185) if is_intangible else (
                (18, 18, 26) if base_color != COLOR_SHADOW_BASE else (130, 58, 145) if self.enraged else (92, 74, 126)
            )
        )
        luminous_stripe = (
            COLOR_PURE_WHITE
            if (is_white_flash or self.dying)
            else ((220, 108, 255) if is_intangible else ((255, 112, 175) if self.enraged else (178, 122, 235)))
        )
        pygame.draw.polygon(target_surf, stripe_color, ear_l_in)
        pygame.draw.polygon(target_surf, stripe_color, ear_r_in)

        stripes_local = [
            [(-4 * s, -26 * s), (-9 * s, -7 * s), (-15 * s, -22 * s)],
            [(-4 * s, 26 * s), (-9 * s, 7 * s), (-15 * s, 22 * s)],
            [(-18 * s, -19 * s), (-21 * s, -4 * s), (-27 * s, -15 * s)],
            [(-18 * s, 19 * s), (-21 * s, 4 * s), (-27 * s, 15 * s)],
            [(18 * s, -23 * s), (25 * s, -10 * s), (13 * s, -12 * s)],
            [(18 * s, 23 * s), (25 * s, 10 * s), (13 * s, 12 * s)],
            [(20 * s, -4 * s), (30 * s, 0), (20 * s, 4 * s)],
            [(2 * s, -5 * s), (-12 * s, 0), (2 * s, 5 * s)],
        ]
        for idx_st, stripe in enumerate(stripes_local):
            s_pts = _rotate_points(stripe, self.facing_angle, draw_cx, draw_cy)
            pygame.draw.polygon(target_surf, stripe_color, s_pts)
            # Borde luminoso sutil en las rayas principales para legibilidad en la penumbra
            if base_color == COLOR_SHADOW_BASE or is_intangible or idx_st >= 6:
                pygame.draw.lines(target_surf, luminous_stripe, False, s_pts[:2], 1)

        # Garras visibles asomando en las zarpas delanteras
        for sign in (-1.0, 1.0):
            for c_off in (-3.0, 0.0, 3.0):
                claw_seg = _rotate_points(
                    [(32 * s + c_off, sign * (27 * s + c_off * 0.4)), (41 * s + c_off, sign * (33 * s + c_off * 0.5))],
                    self.facing_angle,
                    draw_cx,
                    draw_cy,
                )
                pygame.draw.line(target_surf, luminous_stripe, claw_seg[0], claw_seg[1], 2)

        rim_color = COLOR_PURE_WHITE if (is_white_flash or self.dying) else (
            (220, 95, 255) if is_intangible else (
                COLOR_DANGER if is_wrong_flash else (
                    ((255, 95, 165) if self.enraged else (185, 105, 225))
                    if base_color == COLOR_SHADOW_BASE
                    else (245, 248, 255)
                )
            )
        )
        pygame.draw.polygon(target_surf, rim_color, silhouette_pts, 2)
        pygame.draw.polygon(target_surf, rim_color, ear_l, 2)
        pygame.draw.polygon(target_surf, rim_color, ear_r, 2)
        pygame.draw.polygon(target_surf, rim_color, ruff_l, 1)
        pygame.draw.polygon(target_surf, rim_color, ruff_r, 1)

        nose_pts = _rotate_points([(44 * s, -4 * s), (44 * s, 4 * s), (38 * s, 0)], self.facing_angle, draw_cx, draw_cy)
        pygame.draw.polygon(target_surf, stripe_color, nose_pts)

        if is_intangible:
            ghost_alpha = int(112 + 24 * math.sin(self.age * 16.0))
            target_surf.set_alpha(ghost_alpha)
            surface.blit(target_surf, (int(sx) - 100, int(sy) - 100))
        elif not self.dying:
            self.rgb.draw_indicators(surface, sx, sy, self.radius + 6, elapsed_time, thickness=4)

    def draw_eyes_overlay(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive and not self.dying:
            return
        if self.in_illusion_phase:
            for tiger in self.illusion_tigers:
                tiger.draw_eyes_overlay(surface, font, cam_offset=cam_offset)
            return

        sx = self.x - cam_offset[0]
        sy = self.y - cam_offset[1]
        sw, sh = surface.get_size()
        margin = int(self.radius * 2.5) + 40
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        use_custom_boss = USE_PIXEL_ART_CHARACTERS and get_sprite_assets().has_boss_tiger
        is_white_flash = self.flash_timer > 0.0 or self.dying
        s = 1.0 + (0.09 if is_white_flash else self.hit_pulse * 0.4)
        if not use_custom_boss:
            if self.dying and self.death_flash_timer > 0.0 and self.death_flash_color is not None:
                eye_col = self.death_flash_color
            elif is_white_flash:
                eye_col = COLOR_PURE_WHITE
            elif self.is_intangible:
                eye_col = (232, 95, 255)
            elif self.enraged:
                eye_col = (255, 95, 95)
            else:
                eye_col = (255, 220, 70)

            # Ojos felinos rasgados con halo y pupila vertical brillante
            eye_l_pts = _rotate_points([(37 * s, -12 * s), (23 * s, -5 * s), (28 * s, -17 * s)], self.facing_angle, sx, sy)
            eye_r_pts = _rotate_points([(37 * s, 12 * s), (23 * s, 5 * s), (28 * s, 17 * s)], self.facing_angle, sx, sy)
            slit_l = _rotate_points([(33 * s, -11 * s), (27 * s, -11 * s)], self.facing_angle, sx, sy)
            slit_r = _rotate_points([(33 * s, 11 * s), (27 * s, 11 * s)], self.facing_angle, sx, sy)
            pygame.draw.polygon(surface, (18, 8, 24), eye_l_pts)
            pygame.draw.polygon(surface, (18, 8, 24), eye_r_pts)
            pygame.draw.polygon(surface, eye_col, eye_l_pts)
            pygame.draw.polygon(surface, eye_col, eye_r_pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, eye_l_pts, 1)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, eye_r_pts, 1)
            pygame.draw.line(surface, (20, 8, 28), slit_l[0], slit_l[1], 2)
            pygame.draw.line(surface, (20, 8, 28), slit_r[0], slit_r[1], 2)

        if self.dying:
            return

        if not use_custom_boss and (self.telegraph_timer > 0.0 or self.reorganize_timer > 0.0):
            mouth_pos = _rotate_points([(46 * s, 0)], self.facing_angle, sx, sy)[0]
            mouth_r = int(8 + 2 * math.sin(self.age * 20.0)) if self.reorganize_timer > 0.0 else 7
            pygame.draw.circle(surface, (255, 110, 210), mouth_pos, mouth_r)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth_pos, max(3, mouth_r // 2))

        seq_y = max(HUD_HEIGHT + 30, int(sy - (98 if use_custom_boss else (self.radius + 36))))
        if self.is_intangible:
            # Insignia clara indicando que no acepta colores RGB durante Furia Intangible
            badge_w, badge_h = 186, 32
            badge_rect = pygame.Rect(int(sx) - badge_w // 2, seq_y - badge_h // 2, badge_w, badge_h)
            badge = pygame.Surface((badge_w, badge_h), pygame.SRCALPHA)
            pulse = 0.55 + 0.45 * math.sin(self.age * 14.0)
            pygame.draw.rect(badge, (22, 10, 34, 224), badge.get_rect(), border_radius=12)
            pygame.draw.rect(badge, (215, int(75 + 65 * pulse), 255, 235), badge.get_rect(), 2, border_radius=12)
            surface.blit(badge, badge_rect.topleft)
            lbl = font.render(f"INTANGIBLE {self.intangible_timer:.1f}s", True, (242, 185, 255))
            surface.blit(lbl, lbl.get_rect(center=badge_rect.center))
            return
        spacing = 46
        start_x = int(sx) - spacing
        panel_rect = pygame.Rect(start_x - 28, seq_y - 24, spacing * 2 + 56, 48)
        panel = pygame.Surface((panel_rect.w, panel_rect.h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 14, 22, 224), panel.get_rect(), border_radius=18)
        pygame.draw.rect(panel, (108, 124, 158, 225), panel.get_rect(), 1, border_radius=18)
        surface.blit(panel, panel_rect.topleft)

        for idx, ch in enumerate(self.required_sequence):
            cx = start_x + idx * spacing
            col = CHANNEL_COLORS[ch]
            done = idx < self.sequence_progress
            is_next = idx == self.sequence_progress

            if idx < 2:
                ax = cx + spacing // 2
                arrow_col = (225, 232, 248) if (idx + 1 == self.sequence_progress) else (128, 138, 168)
                pygame.draw.line(surface, arrow_col, (ax - 5, seq_y), (ax + 4, seq_y), 2)
                pygame.draw.line(surface, arrow_col, (ax + 1, seq_y - 4), (ax + 5, seq_y), 2)
                pygame.draw.line(surface, arrow_col, (ax + 1, seq_y + 4), (ax + 5, seq_y), 2)

            if done:
                done_r = 13
                muted_fill = tuple(min(255, int(c * 0.34 + 12)) for c in col)
                muted_rim = tuple(min(255, int(c * 0.62 + 18)) for c in col)
                pygame.draw.circle(surface, muted_fill, (cx, seq_y), done_r)
                pygame.draw.circle(surface, muted_rim, (cx, seq_y), done_r, 2)
                # Marca de verificación clara para colores ya completados
                check_pts = [(cx - 5, seq_y), (cx - 1, seq_y + 4), (cx + 6, seq_y - 4)]
                pygame.draw.lines(surface, (230, 245, 238), False, check_pts, 2)
            elif is_next:
                pulse = 0.5 + 0.5 * math.sin(self.age * 7.5)
                next_r = int(round(16.0 + 2.2 * pulse))
                halo_r = next_r + 7
                halo = pygame.Surface((halo_r * 2 + 2, halo_r * 2 + 2), pygame.SRCALPHA)
                pygame.draw.circle(
                    halo,
                    (*col, int(75 + 55 * pulse)),
                    (halo_r + 1, halo_r + 1),
                    halo_r,
                )
                pygame.draw.circle(
                    halo,
                    (255, 255, 255, int(115 + 95 * pulse)),
                    (halo_r + 1, halo_r + 1),
                    next_r + 3,
                    2,
                )
                surface.blit(halo, (cx - halo_r - 1, seq_y - halo_r - 1))

                pygame.draw.circle(surface, col, (cx, seq_y), next_r)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (cx, seq_y), next_r, 3)

                lbl_shadow = font.render(CHANNEL_LABELS[ch], True, (10, 12, 18))
                lbl = font.render(CHANNEL_LABELS[ch], True, COLOR_PURE_WHITE)
                surface.blit(lbl_shadow, lbl_shadow.get_rect(center=(cx + 1, seq_y + 1)))
                surface.blit(lbl, lbl.get_rect(center=(cx, seq_y)))
            else:
                pend_r = 12
                dim_fill = tuple(int(18 + c * 0.14) for c in col)
                dim_rim = tuple(int(c * 0.50) for c in col)
                dim_txt = tuple(int(c * 0.72) for c in col)
                pygame.draw.circle(surface, dim_fill, (cx, seq_y), pend_r)
                pygame.draw.circle(surface, dim_rim, (cx, seq_y), pend_r, 2)
                lbl = font.render(CHANNEL_LABELS[ch], True, dim_txt)
                surface.blit(lbl, lbl.get_rect(center=(cx, seq_y)))
