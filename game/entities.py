"""Entidades de la arena: canales RGB, jugador, proyectiles, pilares, enemigos y jefe."""

from __future__ import annotations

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
    BOSS_ENRAGE_BREATHER_DURATION,
    BOSS_ENRAGED_SPEED_BONUS,
    BOSS_FLASH_DURATION,
    BOSS_MAX_HP,
    BOSS_MIN_SHOOT_COOLDOWN,
    BOSS_PUNISH_FAN_SPEED,
    BOSS_RADIUS,
    BOSS_RED_KNOCKBACK_IMPULSE,
    BOSS_RGB_CHANNEL_DURATION,
    BOSS_SPEED_PER_MISSING_HP,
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
    ENEMY_PURIFY_FLASH_TIME,
    ENEMY_RADIUS,
    ENEMY_RGB_CHANNEL_DURATION,
    ENEMY_STEER_SMOOTHING,
    ENEMY_WOBBLE_AMPLITUDE,
    FLANK_OFFSET_DISTANCE,
    FLANK_SWITCH_DISTANCE,
    FRAGMENT_BULLET_RADIUS,
    GREEN_SLOW_FACTOR,
    HUD_HEIGHT,
    ILLUSION_COLOR_DURATION,
    ILLUSION_CONVERGE_DURATION,
    ILLUSION_SWAP_BLINK_TIME,
    ILLUSION_SWAP_INTERVAL,
    ILLUSION_TIGER_RADIUS,
    MAGENTA_PULL_DURATION,
    MAGENTA_PULL_RADIUS,
    MAGENTA_PULL_STRENGTH,
    PILLAR_AVOID_FORCE,
    PILLAR_AVOID_RADIUS,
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
    PUDDLE_DURATION,
    PUDDLE_RADIUS,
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
    VOICE_BULLET_SPEED,
    VOICE_LEAD_FACTOR,
    VOICE_PREFERRED_DIST_MAX,
    VOICE_PREFERRED_DIST_MIN,
    VOICE_SHOOT_COOLDOWN,
    compute_additive_color,
)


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
        self.pillar_bounces_remaining = PRISM_MAX_BULLET_BOUNCES if not is_enemy else 0

    @property
    def color(self) -> tuple[int, int, int]:
        if self.is_enemy:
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
            trail_col = (120, 25, 145) if self.is_enemy else self.color
            pygame.draw.circle(glow, (*trail_col, alpha), (r + 1, r + 1), r)
            surface.blit(glow, (int(tx - cam_x) - r - 1, int(ty - cam_y) - r - 1))

        ix, iy = int(sx), int(sy)
        if self.is_enemy:
            pulse = 1.0 + 0.14 * math.sin(self.age * 16.0)
            outer_r = int(self.radius * 1.45 * pulse)
            aura = pygame.Surface((outer_r * 2 + 4, outer_r * 2 + 4), pygame.SRCALPHA)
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


class PrismPillar:
    """Pilar triangular de cristal que cubre disparos enemigos y refleja/muta rayos."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = PRISM_PILLAR_RADIUS,
        rotation: float = -math.pi / 2.0,
    ) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.rotation = rotation
        self.vertices: list[tuple[float, float]] = [
            (
                x + math.cos(rotation + i * (math.tau / 3.0)) * radius,
                y + math.sin(rotation + i * (math.tau / 3.0)) * radius,
            )
            for i in range(3)
        ]
        self.edges: list[tuple[tuple[float, float], tuple[float, float], float, float]] = []
        for i in range(3):
            a = self.vertices[i]
            b = self.vertices[(i + 1) % 3]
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

        # Piedras pequeñas y sombra proyectada para integrar el monolito al bosque
        rng = random.Random(int(x * 31 + y * 17))
        self._stones: list[tuple[float, float, int, int, tuple[int, int, int]]] = []
        stone_count = 7
        for i in range(stone_count):
            ang = rotation + i * (math.tau / stone_count) + rng.uniform(-0.24, 0.24)
            dist = radius * rng.uniform(1.18, 1.56)
            ox = math.cos(ang) * dist
            oy = math.sin(ang) * dist
            sw = rng.randint(6, 11)
            sh = rng.randint(4, 8)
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
            bullet.alive = False
            self.flash_timer = max(self.flash_timer, 0.18)
            self.flash_color = (195, 115, 245)
            return True, None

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

        # Caras del monolito de cristal rúnico tallado
        facet_colors = (
            (38, 68, 76),
            (25, 48, 56),
            (54, 92, 96),
        )
        for i in range(3):
            a = pts[i]
            b = pts[(i + 1) % 3]
            f_col = facet_colors[i]
            if self.flash_timer > 0.0:
                blend = min(1.0, self.flash_timer / 0.36) * 0.72
                f_col = tuple(
                    min(255, int(f_col[k] * (1.0 - blend) + self.flash_color[k] * blend))
                    for k in range(3)
                )
            pygame.draw.polygon(surface, f_col, [(cx, cy), a, b])

        # Núcleo interior del cristal y glifos rúnicos luminosos
        inner_pts = [
            (int(sx + (vx - self.x) * 0.48), int(sy + (vy - self.y) * 0.48))
            for vx, vy in self.vertices
        ]
        rune_col = (
            self.flash_color
            if self.flash_timer > 0.0
            else (
                int(105 + 48 * pulse),
                int(210 + 35 * pulse),
                int(202 + 40 * pulse),
            )
        )
        pygame.draw.polygon(surface, (64, 118, 122), inner_pts)
        pygame.draw.polygon(surface, rune_col, inner_pts, 1)

        # Inscripciones rúnicas en cada cara entre el centro y el borde
        for i in range(3):
            p = pts[i]
            q = pts[(i + 1) % 3]
            pygame.draw.line(surface, (118, 178, 182), (cx, cy), p, 1)
            mx = int((p[0] + q[0]) * 0.5)
            my = int((p[1] + q[1]) * 0.5)
            rx = int(cx + (mx - cx) * 0.58)
            ry = int(cy + (my - cy) * 0.58)
            pygame.draw.line(surface, rune_col, (rx, ry), (int(cx + (p[0] - cx) * 0.46), int(cy + (p[1] - cy) * 0.46)), 1)
            pygame.draw.circle(surface, rune_col, (rx, ry), 2)

        rim_col = COLOR_PURE_WHITE if self.flash_timer > 0.14 else (
            self.flash_color if self.flash_timer > 0.0 else (142, 224, 218)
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
        return self.invuln_timer > 0.0 or self.dash_timer > 0.0

    @property
    def is_overheated(self) -> bool:
        return self.overheat_timer > 0.0

    @property
    def energy_ratio(self) -> float:
        return max(0.0, min(1.0, self.energy / max(1.0, self.max_energy)))

    def select_channel(self, channel: str) -> bool:
        if self.switch_cooldown > 0.0 or channel not in CHANNEL_ORDER:
            return False
        new_idx = CHANNEL_ORDER.index(channel)
        if new_idx == self.selected_index:
            return False
        self.selected_index = new_idx
        self.switch_cooldown = COLOR_SWITCH_COOLDOWN
        return True

    def cycle_channel(self, step: int) -> bool:
        if self.switch_cooldown > 0.0 or step == 0:
            return False
        self.selected_index = (self.selected_index + step) % len(CHANNEL_ORDER)
        self.switch_cooldown = COLOR_SWITCH_COOLDOWN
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
    ) -> None:
        prev_x, prev_y = self.x, self.y

        # Actualizar estela translúcida del dash
        for ghost in self.dash_ghosts:
            ghost["life"] = max(0.0, float(ghost["life"]) - dt)
        self.dash_ghosts = [g for g in self.dash_ghosts if float(g["life"]) > 0.0]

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
                tree.push_out_circle(self)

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

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.fire_timer > 0.0:
            self.fire_timer = max(0.0, self.fire_timer - dt)
        if self.switch_cooldown > 0.0:
            self.switch_cooldown = max(0.0, self.switch_cooldown - dt)
        if self.recoil_offset > 0.0:
            self.recoil_offset = max(0.0, self.recoil_offset - 28.0 * dt)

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
        self.recoil_offset = 4.5
        self.energy = max(0.0, self.energy - PRISM_SHOT_COST)
        self.regen_delay_timer = PRISM_REGEN_DELAY

        just_overheated = False
        if self.energy <= 0.0:
            self.overheat_timer = PRISM_OVERHEAT_DURATION
            just_overheated = True

        muzzle_dist = self.radius + 8
        bx = self.x + math.cos(self.aim_angle) * muzzle_dist
        by = self.y + math.sin(self.aim_angle) * muzzle_dist
        vx = math.cos(self.aim_angle) * PLAYER_BULLET_SPEED
        vy = math.sin(self.aim_angle) * PLAYER_BULLET_SPEED
        bullet = Bullet(bx, by, vx, vy, channel=self.selected_channel, is_enemy=False)
        return bullet, just_overheated

    def take_damage(self) -> bool:
        if self.is_invulnerable or self.hp <= 0:
            return False
        self.hp = max(0, self.hp - 1)
        self.invuln_timer = PLAYER_INVULN_DURATION
        return True

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        cam_x, cam_y = cam_offset

        # Estela de 3 siluetas translúcidas del dash prismático
        for ghost in self.dash_ghosts:
            gx = float(ghost["x"]) - cam_x
            gy = float(ghost["y"]) - cam_y
            g_angle = float(ghost["angle"])
            g_col = ghost["color"]
            ratio = float(ghost["life"]) / max(0.01, float(ghost["max_life"]))
            alpha = int(150 * ratio)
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
        color = COLOR_PURE_WHITE if self.is_dashing else (
            COLOR_DANGER if (self.is_overheated and int(elapsed_time * 14) % 2 == 0) else self.selected_color
        )
        breathe = 1.0 + 0.04 * math.sin(elapsed_time * 4.5)

        aura_r = int((self.radius + (18 if self.is_dashing else 14)) * breathe)
        aura = pygame.Surface((aura_r * 2 + 2, aura_r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(aura, (*color, 72 if self.is_dashing else 44), (aura_r + 1, aura_r + 1), aura_r)
        surface.blit(aura, (int(ox) - aura_r - 1, int(oy) - aura_r - 1))

        # Haz suave proyectado desde el prisma frontal
        beam_r = 34
        beam_surf = pygame.Surface((beam_r * 2, beam_r * 2), pygame.SRCALPHA)
        beam_pts = _rotate_points([(12, -3), (30, -10), (30, 10), (12, 3)], self.aim_angle, beam_r, beam_r)
        pygame.draw.polygon(beam_surf, (*color, 44), beam_pts)
        surface.blit(beam_surf, (int(ox) - beam_r, int(oy) - beam_r))

        cloak_pts = _rotate_points(
            [(13, 0), (4, -14), (-11, -13), (-16, 0), (-11, 13), (4, 14)],
            self.aim_angle,
            ox,
            oy,
        )
        pygame.draw.polygon(surface, (26, 29, 44), cloak_pts)
        pygame.draw.polygon(surface, COLOR_PURE_WHITE if self.is_dashing else (215, 224, 245), cloak_pts, 2)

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

        # Barra de energía del prisma
        bar_w, bar_h = 40, 5
        bx = ix - bar_w // 2
        by = iy + self.radius + 9
        bg_rect = pygame.Rect(bx - 1, by - 1, bar_w + 2, bar_h + 2)
        pygame.draw.rect(surface, (12, 14, 22), bg_rect, border_radius=3)

        fill_w = int(bar_w * self.energy_ratio)
        if self.is_overheated:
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
    """Sombra enemiga ('chase', 'zigzag' o 'voice')."""

    def __init__(
        self,
        x: float,
        y: float,
        speed: float,
        behavior: str = "chase",
    ) -> None:
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.radius = ENEMY_RADIUS
        self.speed = speed
        self.behavior = behavior
        self.rgb = RGBChannels(ENEMY_RGB_CHANNEL_DURATION)
        self.alive = True
        self.purifying = False
        self.purify_timer = 0.0
        self.purified_by_chain = False
        self.phase_offset = random.uniform(0.0, math.tau)
        self.flank_angle = random.uniform(0.0, math.tau)
        self.wobble_freq = random.uniform(2.6, 4.2)
        self.age = 0.0
        self.facing_angle = 0.0
        self.hit_pulse = 0.0
        self.zigzag_freq = random.uniform(4.2, 5.6)
        self.zigzag_amp = random.uniform(0.62, 0.90)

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
        if self.purifying or not self.alive:
            return False, None

        # Repetir color activo: apaga otro canal y lanza un dash hacia el jugador
        if not from_chain and self.rgb.is_active(channel):
            other_active = [c for c in CHANNEL_ORDER if c != channel and self.rgb.is_active(c)]
            if other_active:
                self.rgb.timers[other_active[0]] = 0.0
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

    def _fire_predictive_shot(self, player: Player) -> Bullet:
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
                    fired_bullet = self._fire_predictive_shot(player)
                    self.shoot_timer = VOICE_SHOOT_COOLDOWN
            else:
                self.shoot_timer -= dt
                if self.shoot_timer <= 0.0 and dist < 520.0:
                    self.telegraph_timer = 0.32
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

            # Ligera oscilación sinusoidal perpendicular (mayor en enemigos zigzag)
            if dist > 28.0:
                perp_x = -move_y
                perp_y = move_x
                if self.behavior == "zigzag":
                    wave = math.sin(self.age * self.zigzag_freq + self.phase_offset) * self.zigzag_amp
                else:
                    wave = math.sin(self.age * self.wobble_freq + self.phase_offset) * ENEMY_WOBBLE_AMPLITUDE
                move_x += perp_x * wave
                move_y += perp_y * wave
                mlen = math.hypot(move_x, move_y)
                if mlen > 0.001:
                    move_x /= mlen
                    move_y /= mlen

        # Separación inversamente proporcional a la distancia + atracción Magenta
        sep_x = 0.0
        sep_y = 0.0
        pull_x = 0.0
        pull_y = 0.0
        for other in neighbors:
            if other is self or not other.alive or other.purifying:
                continue
            odx = self.x - other.x
            ody = self.y - other.y
            odist = math.hypot(odx, ody)
            if 0.001 < odist < SEPARATION_RADIUS:
                inv_strength = min(3.2, (SEPARATION_RADIUS - odist) / max(12.0, odist))
                sep_x += (odx / odist) * inv_strength * SEPARATION_FORCE
                sep_y += (ody / odist) * inv_strength * SEPARATION_FORCE

            if other.magnet_timer > 0.0 and 24.0 < odist <= MAGENTA_PULL_RADIUS:
                pull_factor = 1.0 - (odist / MAGENTA_PULL_RADIUS) * 0.45
                pull_x -= (odx / odist) * MAGENTA_PULL_STRENGTH * pull_factor
                pull_y -= (ody / odist) * MAGENTA_PULL_STRENGTH * pull_factor

        # Evasión suave de pilares prismáticos y troncos de árboles para rodearlos sin trabarse
        avoid_x = 0.0
        avoid_y = 0.0
        tang_sign = 1.0 if math.sin(self.flank_angle) >= 0.0 else -1.0
        if pillars:
            for pillar in pillars:
                pdx = self.x - pillar.x
                pdy = self.y - pillar.y
                pdist = math.hypot(pdx, pdy)
                safe_r = pillar.radius + self.radius + PILLAR_AVOID_RADIUS
                if 0.001 < pdist < safe_r:
                    ratio = (safe_r - pdist) / safe_r
                    nx = pdx / pdist
                    ny = pdy / pdist
                    avoid_x += (nx * 0.85 - ny * 0.38 * tang_sign) * ratio * PILLAR_AVOID_FORCE
                    avoid_y += (ny * 0.85 + nx * 0.38 * tang_sign) * ratio * PILLAR_AVOID_FORCE
        if trees:
            for tree in trees:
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

        if pillars:
            for pillar in pillars:
                pillar.push_out_circle(self)
        if trees:
            for tree in trees:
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
            glow_r = int(r * (1.75 if self.purifying else 1.4))
            glow_alpha = 185 if self.purifying else 60 + 25 * self.rgb.active_count()
            glow = pygame.Surface((glow_r * 2 + 2, glow_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, glow_alpha), (glow_r + 1, glow_r + 1), glow_r)
            surface.blit(glow, (int(sx) - glow_r - 1, int(sy) - glow_r - 1))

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
        body_col = (26, 12, 34) if self.dark_flash_timer > 0.12 else (color if is_lit else (30, 32, 44))
        pygame.draw.polygon(surface, body_col, poly)

        border_col = COLOR_PURE_WHITE if self.purifying else (
            COLOR_DANGER if self.dark_flash_timer > 0.0 else (
                (62, 68, 90) if not is_lit else (245, 248, 255)
            )
        )
        pygame.draw.polygon(surface, border_col, poly, 2 if (is_lit or self.dark_flash_timer > 0.0) else 1)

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
                eye_l = _rotate_points([(r * 0.34, -r * 0.28)], self.facing_angle, sx, sy)[0]
                eye_r = _rotate_points([(r * 0.34, r * 0.28)], self.facing_angle, sx, sy)[0]
                pygame.draw.circle(surface, (20, 22, 32), eye_l, 3)
                pygame.draw.circle(surface, (20, 22, 32), eye_r, 3)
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
        if self.telegraph_timer > 0.0:
            mouth = _rotate_points([(r * 0.9, 0)], self.facing_angle, sx, sy)[0]
            pygame.draw.circle(surface, (235, 95, 255), mouth, 5)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth, 2)

        if self.rgb.active_count() > 0:
            return
        eye_l = _rotate_points([(r * 0.34, -r * 0.28)], self.facing_angle, sx, sy)[0]
        eye_r = _rotate_points([(r * 0.34, r * 0.28)], self.facing_angle, sx, sy)[0]
        if self.behavior == "voice":
            glow_col = (235, 115, 255)
        elif self.behavior == "zigzag":
            glow_col = (255, 195, 115)
        else:
            glow_col = (210, 230, 255)
        for ex, ey in (eye_l, eye_r):
            pygame.draw.circle(surface, glow_col, (ex, ey), 3)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex, ey), 1)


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

        s = self.radius / BOSS_RADIUS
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
            badge_y = int(sy - self.radius - 18)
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
        self.age = 0.0
        self.flash_timer = 0.0
        self.wrong_flash_timer = 0.0
        self.hit_pulse = 0.0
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
        self.illusion_triggered = False
        self.in_illusion_phase = False
        self.illusion_tigers: list[IllusionTiger] = []
        self.illusion_converging = False
        self.converge_timer = 0.0
        self.orbit_base_angle = 0.0
        self.orbit_cx = x
        self.orbit_cy = y
        self.illusion_shoot_timer = 1.15
        self.illusion_shooter_idx = 0
        self.illusion_swap_timer = ILLUSION_SWAP_INTERVAL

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
    def missing_hp(self) -> int:
        return self.max_hp - self.hp

    @property
    def current_speed(self) -> float:
        base = BOSS_BASE_SPEED + self.missing_hp * BOSS_SPEED_PER_MISSING_HP
        if self.enraged:
            base += BOSS_ENRAGED_SPEED_BONUS
        if self.rgb.is_active("g") and not self.in_illusion_phase:
            base *= GREEN_SLOW_FACTOR
        return base

    @property
    def shoot_cooldown(self) -> float:
        cd = max(BOSS_MIN_SHOOT_COOLDOWN, BOSS_BASE_SHOOT_COOLDOWN - self.missing_hp * 0.15)
        if self.enraged:
            cd = max(0.68, cd * 0.82)
        return cd

    def apply_knockback(self, dir_x: float, dir_y: float) -> None:
        if self.in_illusion_phase or not self.alive:
            return
        self.kb_vx = dir_x * BOSS_RED_KNOCKBACK_IMPULSE
        self.kb_vy = dir_y * BOSS_RED_KNOCKBACK_IMPULSE

    def _enter_illusion_phase(self) -> None:
        self.in_illusion_phase = True
        self.illusion_triggered = True
        self.illusion_converging = False
        self.converge_timer = 0.0
        self.rgb.reset()
        self.sequence_progress = 0
        self.pending_burst = False
        self.pending_punish_fan = False
        self.telegraph_timer = 0.0
        self.orbit_base_angle = random.uniform(0.0, math.tau)
        self.illusion_shoot_timer = 1.1
        self.illusion_shooter_idx = 0
        self.illusion_swap_timer = ILLUSION_SWAP_INTERVAL

        self.orbit_cx = max(ARENA_LEFT + 320.0, min(ARENA_RIGHT - 320.0, self.x))
        self.orbit_cy = max(ARENA_TOP + 220.0, min(ARENA_BOTTOM - 220.0, self.y))
        self.illusion_tigers = []
        for i in range(3):
            offset = i * (math.tau / 3.0)
            ang = self.orbit_base_angle + offset
            tx = self.orbit_cx + math.cos(ang) * 280.0
            ty = self.orbit_cy + math.sin(ang) * 195.0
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
        if not self.alive or self.in_illusion_phase:
            return "none"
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
            self._roll_new_sequence()
            if self.hp <= 0:
                self.alive = False
                return "damaged"
            if self.hp <= self.max_hp * 0.5 and not self.illusion_triggered:
                self._enter_illusion_phase()
                return "entered_illusion"
            self.pending_burst = True
            return "damaged"

        return "step"

    def _create_punish_fan(self, player: Player) -> list[Bullet]:
        aim = math.atan2(player.y - self.y, player.x - self.x)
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
        count = BOSS_BURST_COUNT_BASE + self.missing_hp + (2 if self.enraged else 0)
        base_angle = math.atan2(player.y - self.y, player.x - self.x)
        offset = math.pi / count
        projectiles: list[Bullet] = []
        speed = BOSS_BURST_BULLET_SPEED + self.missing_hp * 12.0 + (20.0 if self.enraged else 0.0)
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
        aim = math.atan2(player.y - self.y, player.x - self.x)
        speed = BOSS_BULLET_SPEED + self.missing_hp * 18.0 + (24.0 if self.enraged else 0.0)
        if self.enraged:
            spread = [-0.30, -0.10, 0.10, 0.30]
        elif self.hp <= 3:
            spread = [-0.24, 0.0, 0.24]
        else:
            spread = [-0.11, 0.11] if self.hp == 4 else [0.0]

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

    def update(
        self,
        dt: float,
        player: Player,
        pillars: list[PrismPillar] | None = None,
        trees: list[Tree] | None = None,
    ) -> tuple[list[Bullet], bool, bool]:
        if not self.alive:
            return [], False, False

        self.age += dt
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.wrong_flash_timer > 0.0:
            self.wrong_flash_timer = max(0.0, self.wrong_flash_timer - dt)
        if self.hit_pulse > 0.0:
            self.hit_pulse = max(0.0, self.hit_pulse - dt)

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
                    tree.push_out_circle(self)

            margin = self.radius + 12
            self.x = max(ARENA_LEFT + margin, min(ARENA_RIGHT - margin, self.x))
            self.y = max(ARENA_TOP + margin, min(ARENA_BOTTOM - margin, self.y))
            return [], False, False

        self.rgb.update(dt)
        for i in range(self.sequence_progress):
            if not self.rgb.is_active(self.required_sequence[i]):
                self.sequence_progress = 0
                self.rgb.reset()
                break

        spawned_bullets: list[Bullet] = []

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
        self.x += (vx * speed + self.kb_vx) * dt
        self.y += (vy * speed + self.kb_vy) * dt

        kb_damp = max(0.0, 1.0 - 9.0 * dt)
        self.kb_vx *= kb_damp
        self.kb_vy *= kb_damp

        if pillars:
            for pillar in pillars:
                pillar.push_out_circle(self)
        if trees:
            for tree in trees:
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

        return spawned_bullets, False, False

    def _update_illusion_phase(
        self,
        dt: float,
        player: Player,
        pillars: list[PrismPillar] | None,
        trees: list[Tree] | None = None,
    ) -> tuple[list[Bullet], bool, bool]:
        # Desplaza suavemente el centro de órbita hacia la zona del jugador dentro del mundo grande
        drift = min(1.0, dt * 0.65)
        target_cx = max(ARENA_LEFT + 320.0, min(ARENA_RIGHT - 320.0, player.x))
        target_cy = max(ARENA_TOP + 220.0, min(ARENA_BOTTOM - 220.0, player.y))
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
                            tree.push_out_circle(self)

                self.in_illusion_phase = False
                self.illusion_converging = False
                self.illusion_tigers.clear()
                self.rgb.reset()
                self._roll_new_sequence()
                self.flash_timer = BOSS_FLASH_DURATION * 1.4
                self.enraged = True
                self.telegraph_timer = 0.0
                self.pending_burst = False
                self.pending_punish_fan = False
                if self.hp <= 0:
                    self.alive = False
                else:
                    self.reorganize_timer = BOSS_ENRAGE_BREATHER_DURATION
                    self.shoot_timer = 0.25
                return [], True, False
            return [], False, False

        swapped = False
        self.illusion_swap_timer -= dt
        blinking = self.illusion_swap_timer <= ILLUSION_SWAP_BLINK_TIME
        for tiger in self.illusion_tigers:
            tiger.swap_blinking = blinking

        if self.illusion_swap_timer <= 0.0 and len(self.illusion_tigers) == 3:
            self.illusion_swap_timer = ILLUSION_SWAP_INTERVAL
            direction = random.choice((1, 2))
            coords = [(t.x, t.y, t.orbit_offset) for t in self.illusion_tigers]
            for i, tiger in enumerate(self.illusion_tigers):
                nx, ny, noff = coords[(i + direction) % 3]
                tiger.x = nx
                tiger.y = ny
                tiger.orbit_offset = noff
                tiger.swap_blinking = False
            swapped = True

        self.orbit_base_angle += 0.62 * dt
        rx = 290.0 + math.sin(self.age * 1.4) * 24.0
        ry = 195.0 + math.cos(self.age * 1.4) * 18.0
        spawned_bullets: list[Bullet] = []

        for tiger in self.illusion_tigers:
            tiger.update_timer(dt)
            ang = self.orbit_base_angle + tiger.orbit_offset
            target_x = cx + math.cos(ang) * rx
            target_y = cy + math.sin(ang) * ry
            follow = min(1.0, dt * 5.2)
            tiger.x += (target_x - tiger.x) * follow
            tiger.y += (target_y - tiger.y) * follow
            if pillars:
                for pillar in pillars:
                    pillar.push_out_circle(tiger)
            if trees:
                for tree in trees:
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
                    spd = BOSS_BULLET_SPEED + 25.0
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
            shooter.telegraph_timer = 0.30
            self.illusion_shooter_idx = (self.illusion_shooter_idx + 1) % len(self.illusion_tigers)
            self.illusion_shoot_timer = 1.15

        return spawned_bullets, False, swapped

    def draw(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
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

        sx = self.x - cam_x
        sy = self.y - cam_y
        sw, sh = surface.get_size()
        margin = int(self.radius * 3.0) + 40
        if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
            return

        is_white_flash = self.flash_timer > 0.0
        is_wrong_flash = self.wrong_flash_timer > 0.0
        is_roaring = self.reorganize_timer > 0.0
        base_color = COLOR_PURE_WHITE if is_white_flash else (
            (180, 28, 72) if is_wrong_flash else self.rgb.get_color()
        )
        roar_pulse = 0.06 * math.sin(self.age * 24.0) if is_roaring else 0.0
        scale = 1.0 + (0.09 if is_white_flash else self.hit_pulse * 0.4) + roar_pulse
        s = scale

        aura_r = int(self.radius * (2.05 if is_roaring else (1.85 if self.enraged else 1.65)))
        aura = pygame.Surface((aura_r * 2 + 4, aura_r * 2 + 4), pygame.SRCALPHA)
        if is_white_flash:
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
            165
            if (is_white_flash or is_wrong_flash)
            else (int(120 + 45 * math.sin(self.age * 16.0)) if is_roaring else ((85 if self.enraged else 55) + self.rgb.active_count() * 26))
        )
        pygame.draw.circle(aura, (*aura_col, min(220, aura_alpha)), (aura_r + 2, aura_r + 2), aura_r)
        surface.blit(aura, (int(sx) - aura_r - 2, int(sy) - aura_r - 2))

        tail_wag = math.sin(self.age * (8.0 if self.enraged else 6.0)) * 15.0
        tail_local = [
            (-26 * s, -4 * s),
            (-46 * s, tail_wag * 0.45 - 3 * s),
            (-64 * s, tail_wag),
            (-50 * s, tail_wag * 0.55 + 5 * s),
            (-26 * s, 4 * s),
        ]
        tail_pts = _rotate_points(tail_local, self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, base_color, tail_pts)

        paw_l = _rotate_points([(22 * s, -22 * s), (36 * s, -32 * s), (12 * s, -34 * s)], self.facing_angle, sx, sy)
        paw_r = _rotate_points([(22 * s, 22 * s), (36 * s, 32 * s), (12 * s, 34 * s)], self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, base_color, paw_l)
        pygame.draw.polygon(surface, base_color, paw_r)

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
        silhouette_pts = _rotate_points(silhouette_local, self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, base_color, silhouette_pts)

        ear_l = _rotate_points([(16 * s, -19 * s), (5 * s, -36 * s), (26 * s, -24 * s)], self.facing_angle, sx, sy)
        ear_r = _rotate_points([(16 * s, 19 * s), (5 * s, 36 * s), (26 * s, 24 * s)], self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, base_color, ear_l)
        pygame.draw.polygon(surface, base_color, ear_r)

        stripe_color = (210, 215, 232) if is_white_flash else (
            (18, 18, 26) if base_color != COLOR_SHADOW_BASE else (120, 62, 130) if self.enraged else (85, 72, 112)
        )
        stripes_local = [
            [(-4 * s, -25 * s), (-9 * s, -8 * s), (-15 * s, -22 * s)],
            [(-4 * s, 25 * s), (-9 * s, 8 * s), (-15 * s, 22 * s)],
            [(-18 * s, -19 * s), (-21 * s, -5 * s), (-27 * s, -15 * s)],
            [(-18 * s, 19 * s), (-21 * s, 5 * s), (-27 * s, 15 * s)],
            [(18 * s, -22 * s), (24 * s, -11 * s), (13 * s, -12 * s)],
            [(18 * s, 22 * s), (24 * s, 11 * s), (13 * s, 12 * s)],
            [(20 * s, -4 * s), (28 * s, 0), (20 * s, 4 * s)],
        ]
        for stripe in stripes_local:
            pygame.draw.polygon(surface, stripe_color, _rotate_points(stripe, self.facing_angle, sx, sy))

        rim_color = COLOR_PURE_WHITE if is_white_flash else (
            COLOR_DANGER if is_wrong_flash else (
                ((255, 95, 165) if self.enraged else (185, 105, 225))
                if base_color == COLOR_SHADOW_BASE
                else (245, 248, 255)
            )
        )
        pygame.draw.polygon(surface, rim_color, silhouette_pts, 2)
        pygame.draw.polygon(surface, rim_color, ear_l, 2)
        pygame.draw.polygon(surface, rim_color, ear_r, 2)

        nose_pts = _rotate_points([(44 * s, -4 * s), (44 * s, 4 * s), (38 * s, 0)], self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, stripe_color, nose_pts)

        self.rgb.draw_indicators(surface, sx, sy, self.radius + 6, elapsed_time, thickness=4)

    def draw_eyes_overlay(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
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

        is_white_flash = self.flash_timer > 0.0
        s = 1.0 + (0.09 if is_white_flash else self.hit_pulse * 0.4)
        eye_col = COLOR_PURE_WHITE if is_white_flash else ((255, 95, 95) if self.enraged else (255, 220, 70))
        eye_l_pts = _rotate_points([(34 * s, -11 * s), (25 * s, -6 * s), (29 * s, -15 * s)], self.facing_angle, sx, sy)
        eye_r_pts = _rotate_points([(34 * s, 11 * s), (25 * s, 6 * s), (29 * s, 15 * s)], self.facing_angle, sx, sy)
        pygame.draw.polygon(surface, eye_col, eye_l_pts)
        pygame.draw.polygon(surface, eye_col, eye_r_pts)

        if self.telegraph_timer > 0.0 or self.reorganize_timer > 0.0:
            mouth_pos = _rotate_points([(46 * s, 0)], self.facing_angle, sx, sy)[0]
            mouth_r = int(8 + 2 * math.sin(self.age * 20.0)) if self.reorganize_timer > 0.0 else 7
            pygame.draw.circle(surface, (255, 110, 210), mouth_pos, mouth_r)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, mouth_pos, max(3, mouth_r // 2))

        seq_y = max(HUD_HEIGHT + 30, int(sy - self.radius - 36))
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
