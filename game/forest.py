"""Entorno procedural de bosque oscuro nocturno: suelo, árboles 2.5D, niebla y luciérnagas."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING
import pygame

from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    CENTER_CLEARING_RADIUS,
    FIREFLY_COUNT,
    FOG_COUNT,
    FOREST_CANOPY_COLOR,
    FOREST_CANOPY_HIGHLIGHT_COLOR,
    FOREST_FLOOR_BASE_COLOR,
    FOREST_FLOOR_PATCH_COUNT,
    FOREST_TRUNK_COLOR,
    HUD_HEIGHT,
    INTERIOR_TREES_COLLIDE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TREE_CANOPY_ALPHA_NEAR,
    TREE_CANOPY_ALPHA_NORMAL,
    TREE_CANOPY_FADE_SPEED,
    TREE_CANOPY_PARALLAX,
    TREE_CANOPY_RADIUS_MAX,
    TREE_CANOPY_RADIUS_MIN,
    TREE_COUNT,
    TREE_INNER_RING_COUNT,
    TREE_TRUNK_RADIUS_MAX,
    TREE_TRUNK_RADIUS_MIN,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from game.sprite_loader import SpriteAssets, get_sprite_assets

if TYPE_CHECKING:
    from game.entities import Bullet, PrismPillar


def _clamp_rgb(r: float, g: float, b: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
    )


class Tree:
    """Árbol en dos capas (tronco con colisión + copa pre-renderizada con paralaje 2.5D)."""

    def __init__(
        self,
        x: float,
        y: float,
        trunk_radius: float,
        canopy_radius: float,
        is_perimeter: bool = False,
        seed: int | None = None,
        sprite_variant: dict[str, object] | None = None,
    ) -> None:
        self.x = x
        self.y = y
        self.is_perimeter = is_perimeter
        self.has_collision = (not is_perimeter) and INTERIOR_TREES_COLLIDE
        self.is_pixel_art = sprite_variant is not None

        self.current_alpha: float = float(TREE_CANOPY_ALPHA_NORMAL)
        self._applied_alpha: int = -1

        if sprite_variant is not None:
            self.trunk_radius = float(sprite_variant["trunk_radius"])
            self.radius = self.trunk_radius
            self.canopy_radius = float(sprite_variant["canopy_radius"])
            self._sprite_anchor_y = int(sprite_variant["anchor_y"])
            self._sprite_trunk_top = int(sprite_variant["trunk_top"])
            self.trunk_surface = sprite_variant["trunk"]
            # Copia por árbol únicamente de la copa para poder variar su alpha individualmente
            self.canopy_surface = sprite_variant["canopy"].copy()
            self.shadow_surface = self._prerender_pixel_shadow()
            self.shadow_offset = (0, 6)
            self._shadow_half_w = self.shadow_surface.get_width() // 2
            self._shadow_half_h = self.shadow_surface.get_height() // 2
            self._trunk_half = self.trunk_surface.get_width() // 2
            self._canopy_half = self.canopy_surface.get_width() // 2
            self._canopy_h = self.canopy_surface.get_height()
            self._trunk_h = self.trunk_surface.get_height()
        else:
            self.trunk_radius = trunk_radius
            self.radius = trunk_radius
            self.canopy_radius = canopy_radius
            self._sprite_anchor_y = 0
            self._sprite_trunk_top = 0
            rng = random.Random(seed)
            self.shadow_offset = (int(trunk_radius * 0.65) + 6, int(trunk_radius * 0.45) + 5)
            self.shadow_surface = self._prerender_shadow(rng)
            self.trunk_surface = self._prerender_trunk(rng)
            self.canopy_surface = self._prerender_canopy(rng)
            self._shadow_half_w = self.shadow_surface.get_width() // 2
            self._shadow_half_h = self.shadow_surface.get_height() // 2
            self._trunk_half = self.trunk_surface.get_width() // 2
            self._canopy_half = self.canopy_surface.get_width() // 2
            self._canopy_h = self.canopy_surface.get_height()
            self._trunk_h = self.trunk_surface.get_height()

    def _prerender_pixel_shadow(self) -> pygame.Surface:
        rx = max(18, int(self.canopy_radius * 0.78))
        ry = max(10, int(rx * 0.42))
        surf = pygame.Surface((rx * 2 + 8, ry * 2 + 8), pygame.SRCALPHA)
        pygame.draw.ellipse(surf, (5, 9, 12, 82), pygame.Rect(4, 4, rx * 2, ry * 2))
        return surf

    def _prerender_shadow(self, rng: random.Random) -> pygame.Surface:
        rx = int(self.canopy_radius * 0.68)
        ry = int(self.canopy_radius * 0.54)
        w = rx * 2 + 12
        h = ry * 2 + 12
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w // 2, h // 2

        # Sombra suave en dos capas proyectada en el suelo
        outer = pygame.Rect(cx - rx, cy - ry, rx * 2, ry * 2)
        pygame.draw.ellipse(surf, (6, 10, 9, 68), outer)
        inner_rx = max(6, int(self.trunk_radius * 1.45))
        inner_ry = max(5, int(self.trunk_radius * 1.15))
        inner = pygame.Rect(cx - inner_rx, cy - inner_ry, inner_rx * 2, inner_ry * 2)
        pygame.draw.ellipse(surf, (4, 8, 8, 108), inner)
        return surf

    def _prerender_trunk(self, rng: random.Random) -> pygame.Surface:
        r = int(round(self.trunk_radius))
        pad = max(8, int(r * 0.5))
        size = (r + pad) * 2
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        base_r, base_g, base_b = FOREST_TRUNK_COLOR
        tone = rng.randint(-4, 4)
        trunk_col = _clamp_rgb(base_r + tone, base_g + tone * 0.7, base_b + tone * 0.5)
        root_col = _clamp_rgb(trunk_col[0] - 8, trunk_col[1] - 6, trunk_col[2] - 5)
        bark_dark = _clamp_rgb(trunk_col[0] - 14, trunk_col[1] - 10, trunk_col[2] - 8)
        bark_light = _clamp_rgb(trunk_col[0] + 15, trunk_col[1] + 11, trunk_col[2] + 8)

        # Raíces cortas sobresaliendo ligeramente de la base
        root_count = rng.randint(3, 5)
        base_ang = rng.uniform(0.0, math.tau)
        for i in range(root_count):
            ang = base_ang + i * (math.tau / root_count) + rng.uniform(-0.28, 0.28)
            dist = r * rng.uniform(0.75, 1.05)
            rx = int(c + math.cos(ang) * dist)
            ry = int(c + math.sin(ang) * dist)
            rr = max(3, int(r * rng.uniform(0.28, 0.42)))
            pygame.draw.circle(surf, root_col, (rx, ry), rr)

        # Tronco principal marrón oscuro
        pygame.draw.circle(surf, trunk_col, (c, c), r)
        pygame.draw.circle(surf, bark_dark, (c, c), r, 2)

        # Anillos de corteza y ligero brillo superior izquierdo
        if r >= 10:
            pygame.draw.circle(surf, bark_dark, (c, c), max(3, int(r * 0.62)), 1)
            pygame.draw.circle(surf, bark_light, (c - r // 4, c - r // 4), max(2, r // 4))
            pygame.draw.circle(surf, trunk_col, (c - r // 5, c - r // 5), max(1, r // 5))
        return surf

    def _prerender_canopy(self, rng: random.Random) -> pygame.Surface:
        cr = self.canopy_radius
        size = int(cr * 2.8) + 16
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        base_r, base_g, base_b = FOREST_CANOPY_COLOR
        hi_r, hi_g, hi_b = FOREST_CANOPY_HIGHLIGHT_COLOR
        tint = rng.randint(-3, 4)
        pine_dark = _clamp_rgb(base_r - 7 + tint, base_g - 16 + tint, base_b - 10 + tint)
        pine_mid = _clamp_rgb(base_r + tint, base_g + tint, base_b + tint)
        pine_mid2 = _clamp_rgb(
            (base_r + hi_r) * 0.5 + tint,
            (base_g + hi_g) * 0.5 + tint,
            (base_b + hi_b) * 0.5 + tint,
        )
        pine_highlight = _clamp_rgb(hi_r + tint, hi_g + tint, hi_b + tint)
        pine_rim = _clamp_rgb(hi_r + 12 + tint, hi_g + 18 + tint, hi_b + 14 + tint)

        # 3 o 4 lóbulos superpuestos formando una copa de pino orgánica
        lobe_count = rng.choice((3, 4))
        base_angle = rng.uniform(0.0, math.tau)
        lobes: list[tuple[int, int, int]] = []
        for i in range(lobe_count):
            ang = base_angle + i * (math.tau / lobe_count) + rng.uniform(-0.35, 0.35)
            dist = cr * rng.uniform(0.22, 0.40)
            lx = int(c + math.cos(ang) * dist)
            ly = int(c + math.sin(ang) * dist)
            lr = int(cr * rng.uniform(0.56, 0.72))
            lobes.append((lx, ly, lr))

        # Capa inferior más oscura (volumen y separación respecto al suelo)
        for lx, ly, lr in lobes:
            pygame.draw.circle(surf, (*pine_dark, 248), (lx + 2, ly + 3), lr + 2)

        # Capa media verde pino + capa interna más clara y borde contrastado
        for idx, (lx, ly, lr) in enumerate(lobes):
            col = pine_mid if idx % 2 == 0 else pine_mid2
            pygame.draw.circle(surf, (*col, 248), (lx, ly), lr)
            inner_r = max(6, int(lr * 0.68))
            pygame.draw.circle(surf, (*pine_highlight, 145), (lx - 2, ly - 2), inner_r)
            pygame.draw.circle(surf, (*pine_rim, 195), (lx, ly), lr, 2)

        # Pequeños mechones de hojas en el borde para silueta natural legible en penumbra
        tufts = 9
        for i in range(tufts):
            ang = base_angle * 0.5 + i * (math.tau / tufts) + rng.uniform(-0.18, 0.18)
            dist = cr * rng.uniform(0.66, 0.88)
            tx = int(c + math.cos(ang) * dist)
            ty = int(c + math.sin(ang) * dist)
            tr = max(4, int(cr * rng.uniform(0.16, 0.24)))
            pygame.draw.circle(surf, (*pine_mid2, 232), (tx, ty), tr)
            pygame.draw.circle(surf, (*pine_highlight, 175), (tx - 1, ty - 1), max(2, int(tr * 0.65)))
            pygame.draw.circle(surf, (*pine_rim, 165), (tx, ty), tr, 1)

        # Corona central elevada con capas verde pino claro y reflejo lunar sutil
        core_r = max(10, int(cr * 0.46))
        pygame.draw.circle(surf, (*pine_mid2, 252), (c - 2, c - 2), core_r)
        pygame.draw.circle(surf, (*pine_highlight, 220), (c - 3, c - 3), max(7, int(core_r * 0.74)))
        pygame.draw.circle(surf, (*pine_rim, 200), (c - 3, c - 3), max(6, int(core_r * 0.76)), 2)
        pygame.draw.circle(
            surf,
            (*_clamp_rgb(pine_rim[0] + 10, pine_rim[1] + 14, pine_rim[2] + 10), 140),
            (c - int(core_r * 0.28), c - int(core_r * 0.28)),
            max(4, int(core_r * 0.36)),
        )

        return surf

    def push_out_circle(self, entity: object) -> bool:
        if not self.has_collision:
            return False
        dx = entity.x - self.x
        dy = entity.y - self.y
        min_dist = self.trunk_radius + entity.radius
        dist_sq = dx * dx + dy * dy
        if dist_sq >= min_dist * min_dist:
            return False
        dist = math.sqrt(dist_sq)
        if dist > 1e-4:
            nx = dx / dist
            ny = dy / dist
        else:
            nx, ny = 1.0, 0.0
        pen = min_dist - dist
        entity.x += nx * (pen + 0.5)
        entity.y += ny * (pen + 0.5)
        return True

    def hits_bullet(self, bullet: Bullet) -> bool:
        if not self.has_collision:
            return False
        hit_dist = self.trunk_radius + bullet.radius
        hit_dist_sq = hit_dist * hit_dist
        dx1 = bullet.x - self.x
        dy1 = bullet.y - self.y
        if dx1 * dx1 + dy1 * dy1 <= hit_dist_sq:
            return True
        mid_x = (bullet.prev_x + bullet.x) * 0.5
        mid_y = (bullet.prev_y + bullet.y) * 0.5
        dx2 = mid_x - self.x
        dy2 = mid_y - self.y
        return dx2 * dx2 + dy2 * dy2 <= hit_dist_sq

    def update(self, dt: float, player_x: float, player_y: float, player_radius: float) -> None:
        if self.is_pixel_art:
            # La copa pixel art se eleva por encima del tronco (self.y), así que comprobamos la caja del follaje
            canopy_cy = self.y - self._sprite_anchor_y + self._canopy_h * 0.55
            dx = player_x - self.x
            dy = player_y - canopy_cy
            rx = self._canopy_half + player_radius + 12.0
            ry = self._canopy_h * 0.55 + player_radius + 14.0
            near = (dx * dx) / max(1.0, rx * rx) + (dy * dy) / max(1.0, ry * ry) <= 1.0
        else:
            dx = player_x - self.x
            dy = player_y - self.y
            trigger_r = self.canopy_radius + player_radius + 20.0
            near = dx * dx + dy * dy <= trigger_r * trigger_r

        target_alpha = float(TREE_CANOPY_ALPHA_NEAR) if near else float(TREE_CANOPY_ALPHA_NORMAL)
        blend = 1.0 - math.exp(-TREE_CANOPY_FADE_SPEED * dt)
        self.current_alpha += (target_alpha - self.current_alpha) * blend

    def draw_shadow(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        sw: int,
        sh: int,
    ) -> None:
        sx = int(self.x - cam_x) + self.shadow_offset[0]
        sy = int(self.y - cam_y) + self.shadow_offset[1]
        if (
            sx + self._shadow_half_w < 0
            or sx - self._shadow_half_w > sw
            or sy + self._shadow_half_h < 0
            or sy - self._shadow_half_h > sh
        ):
            return
        surface.blit(self.shadow_surface, (sx - self._shadow_half_w, sy - self._shadow_half_h))

    def draw_trunk(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        sw: int,
        sh: int,
    ) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        if self.is_pixel_art:
            top_y = sy - self._sprite_anchor_y + self._sprite_trunk_top
            if (
                sx + self._trunk_half < 0
                or sx - self._trunk_half > sw
                or top_y + self._trunk_h < 0
                or top_y > sh
            ):
                return
            surface.blit(self.trunk_surface, (sx - self._trunk_half, top_y))
            return

        if (
            sx + self._trunk_half < 0
            or sx - self._trunk_half > sw
            or sy + self._trunk_half < 0
            or sy - self._trunk_half > sh
        ):
            return
        surface.blit(self.trunk_surface, (sx - self._trunk_half, sy - self._trunk_half))

    def draw_canopy(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        sw: int,
        sh: int,
        view_cx: float,
        view_cy: float,
    ) -> None:
        sx = self.x - cam_x
        sy = self.y - cam_y
        if self.is_pixel_art:
            px = int(sx)
            top_y = int(sy) - self._sprite_anchor_y
            if (
                px + self._canopy_half < 0
                or px - self._canopy_half > sw
                or top_y + self._canopy_h < 0
                or top_y > sh
            ):
                return
            alpha_int = max(0, min(255, int(round(self.current_alpha))))
            if alpha_int != self._applied_alpha:
                self.canopy_surface.set_alpha(alpha_int)
                self._applied_alpha = alpha_int
            surface.blit(self.canopy_surface, (px - self._canopy_half, top_y))
            return

        px = int(sx + (sx - view_cx) * TREE_CANOPY_PARALLAX)
        py = int(sy + (sy - view_cy) * TREE_CANOPY_PARALLAX)
        if (
            px + self._canopy_half < 0
            or px - self._canopy_half > sw
            or py + self._canopy_half < 0
            or py - self._canopy_half > sh
        ):
            return
        alpha_int = max(0, min(255, int(round(self.current_alpha))))
        if alpha_int != self._applied_alpha:
            self.canopy_surface.set_alpha(alpha_int)
            self._applied_alpha = alpha_int
        surface.blit(self.canopy_surface, (px - self._canopy_half, py - self._canopy_half))


class FogBank:
    """Banco de niebla nocturna pre-renderizado que se desplaza lentamente por el bosque."""

    def __init__(self, rng: random.Random) -> None:
        self.width = rng.randint(390, 620)
        self.height = rng.randint(175, 290)
        self.x = rng.uniform(0.0, float(WORLD_WIDTH))
        self.base_y = rng.uniform(110.0, float(WORLD_HEIGHT - 110))
        self.y = self.base_y
        self.vx = rng.uniform(9.0, 21.0) * rng.choice((-1.0, 1.0))
        self.bob_amp = rng.uniform(14.0, 32.0)
        self.bob_freq = rng.uniform(0.18, 0.34)
        self.phase = rng.uniform(0.0, math.tau)
        self.alpha = rng.randint(15, 24)
        self.surface = self._prerender(rng)
        self._half_w = self.surface.get_width() // 2
        self._half_h = self.surface.get_height() // 2

    def _prerender(self, rng: random.Random) -> pygame.Surface:
        w, h = self.width, self.height
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (
            rng.randint(108, 128),
            rng.randint(138, 158),
            rng.randint(168, 192),
        )
        # Tres elipses suaves anidadas cuya transparencia combinada se mantiene entre 15 y 25
        a1 = max(5, int(self.alpha * 0.38))
        a2 = max(4, int(self.alpha * 0.36))
        a3 = max(3, int(self.alpha * 0.30))

        pygame.draw.ellipse(surf, (*col, a1), pygame.Rect(0, 0, w, h))
        r2 = pygame.Rect(int(w * 0.14), int(h * 0.15), int(w * 0.72), int(h * 0.70))
        pygame.draw.ellipse(surf, (*col, a2), r2)
        r3 = pygame.Rect(int(w * 0.28), int(h * 0.26), int(w * 0.46), int(h * 0.48))
        pygame.draw.ellipse(surf, (*col, a3), r3)
        return surf

    def update(self, dt: float, elapsed_time: float) -> None:
        self.x += self.vx * dt
        margin = self._half_w + 40
        if self.vx > 0.0 and self.x > WORLD_WIDTH + margin:
            self.x = -margin
        elif self.vx < 0.0 and self.x < -margin:
            self.x = WORLD_WIDTH + margin
        self.y = self.base_y + math.sin(elapsed_time * self.bob_freq + self.phase) * self.bob_amp

    def draw(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        sw: int,
        sh: int,
    ) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        if (
            sx + self._half_w < 0
            or sx - self._half_w > sw
            or sy + self._half_h < 0
            or sy - self._half_h > sh
        ):
            return
        surface.blit(self.surface, (sx - self._half_w, sy - self._half_h))


class Firefly:
    """Luciérnaga ambiental diminuta (2 px) con movimiento sinusoidal y parpadeo tenue."""

    def __init__(self, rng: random.Random) -> None:
        self.anchor_x = rng.uniform(ARENA_LEFT + 35.0, ARENA_RIGHT - 35.0)
        self.anchor_y = rng.uniform(ARENA_TOP + 35.0, ARENA_BOTTOM - 35.0)
        self.x = self.anchor_x
        self.y = self.anchor_y
        self.amp_x = rng.uniform(16.0, 44.0)
        self.amp_y = rng.uniform(12.0, 34.0)
        self.freq_x = rng.uniform(0.32, 0.65)
        self.freq_y = rng.uniform(0.28, 0.58)
        self.phase_x = rng.uniform(0.0, math.tau)
        self.phase_y = rng.uniform(0.0, math.tau)
        self.blink_freq = rng.uniform(1.1, 2.2)
        self.blink_phase = rng.uniform(0.0, math.tau)
        self.brightness = 0.0

    def update(self, elapsed_time: float) -> None:
        self.x = self.anchor_x + math.sin(elapsed_time * self.freq_x + self.phase_x) * self.amp_x
        self.y = self.anchor_y + math.cos(elapsed_time * self.freq_y + self.phase_y) * self.amp_y
        # Parpadeo suave y discreto (pasa tiempo atenuada para no distraer en combate)
        wave = 0.5 + 0.5 * math.sin(elapsed_time * self.blink_freq + self.blink_phase)
        self.brightness = wave * wave


class ForestEnvironment:
    """Gestiona todo el bosque nocturno procedural: suelo, árboles, arbustos, niebla y luciérnagas."""

    def __init__(self) -> None:
        self.assets: SpriteAssets | None = None
        self.forest_floor: pygame.Surface | None = None
        self.interior_trees: list[Tree] = []
        self.perimeter_trees: list[Tree] = []
        self.all_trees: list[Tree] = []
        self.perimeter_bushes: list[tuple[float, float, pygame.Surface, int]] = []
        self.fog_banks: list[FogBank] = []
        self.fireflies: list[Firefly] = []
        self._firefly_glow_cache: list[pygame.Surface] = self._build_firefly_sprites()

    @staticmethod
    def _build_firefly_sprites() -> list[pygame.Surface]:
        """Pre-renderiza 8 niveles discretos de brillo para luciérnagas (2 px + halo tenue)."""
        sprites: list[pygame.Surface] = []
        for lvl in range(8):
            ratio = (lvl + 1) / 8.0
            surf = pygame.Surface((12, 12), pygame.SRCALPHA)
            halo_a = int(34 * ratio)
            core_a = int(145 * ratio)
            pygame.draw.circle(surf, (226, 232, 138, halo_a), (6, 6), 5)
            pygame.draw.circle(surf, (242, 245, 178, core_a), (6, 6), 2)
            sprites.append(surf)
        return sprites

    def generate(
        self,
        pillars: list[PrismPillar],
        player_spawn: tuple[float, float] = (WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5),
        seed: int | None = None,
    ) -> None:
        """Genera una sola vez el suelo pixel art (o procedural de respaldo), árboles, perímetro, niebla y luciérnagas."""
        self.assets = get_sprite_assets()
        rng = random.Random(seed)
        self.interior_trees = self._generate_interior_trees(rng, pillars, player_spawn)
        self.perimeter_trees, self.perimeter_bushes = self._generate_perimeter(rng)
        self.all_trees = self.interior_trees + self.perimeter_trees
        self.all_trees.sort(key=lambda t: t.y)

        if self.assets.has_floor_tiles:
            self.forest_floor = self._prerender_pixel_floor(rng, pillars)
        else:
            self.forest_floor = self._prerender_floor(rng, pillars)
        self.fog_banks = [FogBank(rng) for _ in range(max(0, FOG_COUNT))]
        self.fireflies = [Firefly(rng) for _ in range(max(0, FIREFLY_COUNT))]

    def _is_valid_tree_spot(
        self,
        x: float,
        y: float,
        trunk_r: float,
        trees: list[Tree],
        pillars: list[PrismPillar],
        player_spawn: tuple[float, float],
        cx: float,
        cy: float,
    ) -> bool:
        # 1. Claro central despejado para el jefe
        if math.hypot(x - cx, y - cy) < CENTER_CLEARING_RADIUS + trunk_r + 14.0:
            return False

        # 2. Distancia segura respecto al punto de inicio del jugador
        if math.hypot(x - player_spawn[0], y - player_spawn[1]) < 150.0 + trunk_r:
            return False

        # 3. Distancia segura respecto a los 6 pilares prismáticos
        for pillar in pillars:
            if math.hypot(x - pillar.x, y - pillar.y) < pillar.radius + trunk_r + 102.0:
                return False

        # 4. Separación amplia entre árboles decorativos para mantener el bosque despejado
        for other in trees:
            min_gap = trunk_r + other.trunk_radius + 170.0
            if (x - other.x) ** 2 + (y - other.y) ** 2 < min_gap * min_gap:
                return False

        return True

    def _pick_tree_variant(self, rng: random.Random) -> dict[str, object] | None:
        if self.assets is not None and self.assets.has_trees:
            return rng.choice(self.assets.tree_variants)
        return None

    def _generate_interior_trees(
        self,
        rng: random.Random,
        pillars: list[PrismPillar],
        player_spawn: tuple[float, float],
    ) -> list[Tree]:
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        trees: list[Tree] = []
        pad_x = 112.0
        pad_y = 104.0

        # Anillo intermedio envolvente rodeando el claro central sin invadir pilares ni el spawn
        ring_sectors = max(0, min(TREE_INNER_RING_COUNT, TREE_COUNT))
        ring_base_ang = rng.uniform(0.0, math.tau)
        for idx in range(ring_sectors):
            sector_ang = ring_base_ang + idx * (math.tau / max(1, ring_sectors))
            for _ in range(28):
                trunk_r = rng.uniform(TREE_TRUNK_RADIUS_MIN, TREE_TRUNK_RADIUS_MAX)
                canopy_r = rng.uniform(TREE_CANOPY_RADIUS_MIN, TREE_CANOPY_RADIUS_MAX)
                ang = sector_ang + rng.uniform(-0.34, 0.34)
                dist = rng.uniform(
                    CENTER_CLEARING_RADIUS + trunk_r + 22.0,
                    CENTER_CLEARING_RADIUS + 135.0,
                )
                x = cx + math.cos(ang) * dist
                y = cy + math.sin(ang) * dist
                if not (ARENA_LEFT + pad_x <= x <= ARENA_RIGHT - pad_x):
                    continue
                if not (ARENA_TOP + pad_y <= y <= ARENA_BOTTOM - pad_y):
                    continue
                if self._is_valid_tree_spot(x, y, trunk_r, trees, pillars, player_spawn, cx, cy):
                    trees.append(
                        Tree(
                            x,
                            y,
                            trunk_r,
                            canopy_r,
                            is_perimeter=False,
                            seed=rng.randint(0, 10**9),
                            sprite_variant=self._pick_tree_variant(rng),
                        )
                    )
                    break

        attempts = 0
        max_attempts = max(500, TREE_COUNT * 50)
        while len(trees) < TREE_COUNT and attempts < max_attempts:
            attempts += 1
            trunk_r = rng.uniform(TREE_TRUNK_RADIUS_MIN, TREE_TRUNK_RADIUS_MAX)
            canopy_r = rng.uniform(TREE_CANOPY_RADIUS_MIN, TREE_CANOPY_RADIUS_MAX)
            x = rng.uniform(ARENA_LEFT + pad_x, ARENA_RIGHT - pad_x)
            y = rng.uniform(ARENA_TOP + pad_y, ARENA_BOTTOM - pad_y)

            if self._is_valid_tree_spot(x, y, trunk_r, trees, pillars, player_spawn, cx, cy):
                trees.append(
                    Tree(
                        x,
                        y,
                        trunk_r,
                        canopy_r,
                        is_perimeter=False,
                        seed=rng.randint(0, 10**9),
                        sprite_variant=self._pick_tree_variant(rng),
                    )
                )

        return trees

    def _build_bush_surface(self, rng: random.Random, radius: int) -> pygame.Surface:
        size = radius * 3 + 12
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        tint = rng.randint(-3, 4)
        dark = _clamp_rgb(14 + tint, 34 + tint, 24 + tint)
        mid = _clamp_rgb(22 + tint, 50 + tint, 35 + tint)
        rim = _clamp_rgb(36 + tint, 74 + tint, 50 + tint)

        lobes = rng.randint(4, 6)
        base_a = rng.uniform(0.0, math.tau)
        for i in range(lobes):
            ang = base_a + i * (math.tau / lobes) + rng.uniform(-0.3, 0.3)
            dist = radius * rng.uniform(0.28, 0.56)
            lx = int(c + math.cos(ang) * dist)
            ly = int(c + math.sin(ang) * dist)
            lr = max(6, int(radius * rng.uniform(0.45, 0.68)))
            pygame.draw.circle(surf, (*dark, 235), (lx + 1, ly + 2), lr + 1)
            pygame.draw.circle(surf, (*mid, 240), (lx, ly), lr)
            pygame.draw.circle(surf, (*rim, 130), (lx, ly), lr, 1)
        pygame.draw.circle(surf, (*mid, 245), (c, c), max(6, int(radius * 0.58)))
        pygame.draw.circle(surf, (*rim, 145), (c - 2, c - 2), max(4, int(radius * 0.35)), 1)
        return surf

    def _generate_perimeter(
        self,
        rng: random.Random,
    ) -> tuple[list[Tree], list[tuple[float, float, pygame.Surface, int]]]:
        """Genera un anillo denso e irregular de árboles y arbustos en todo el borde de 1800x1200."""
        p_trees: list[Tree] = []
        bushes: list[tuple[float, float, pygame.Surface, int]] = []
        use_px_bushes = bool(self.assets is not None and len(self.assets.bushes) > 0)

        def _make_bush() -> tuple[pygame.Surface, int]:
            if use_px_bushes and self.assets is not None:
                bsurf = rng.choice(self.assets.bushes)
                return bsurf, bsurf.get_width() // 2
            bsurf = self._build_bush_surface(rng, rng.randint(18, 28))
            return bsurf, bsurf.get_width() // 2

        # Arbustos bajos superpuestos a lo largo de los 4 bordes
        bush_step = 56 if use_px_bushes else 46
        for x in range(0, WORLD_WIDTH + 1, bush_step):
            for edge_y, inward in ((10.0, 1.0), (float(WORLD_HEIGHT - 8), -1.0)):
                bx = x + rng.uniform(-16.0, 16.0)
                by = edge_y + inward * rng.uniform(-4.0, 14.0)
                bsurf, bhalf = _make_bush()
                bushes.append((bx, by, bsurf, bhalf))

        for y in range(bush_step, WORLD_HEIGHT - bush_step + 1, bush_step):
            for edge_x, inward in ((10.0, 1.0), (float(WORLD_WIDTH - 10), -1.0)):
                bx = edge_x + inward * rng.uniform(-4.0, 14.0)
                by = y + rng.uniform(-16.0, 16.0)
                bsurf, bhalf = _make_bush()
                bushes.append((bx, by, bsurf, bhalf))

        # Anillo irregular de árboles altos en todo el perímetro (bordes superior, inferior, izquierdo, derecho)
        tree_step = 76 if (self.assets is not None and self.assets.has_trees) else 68
        for x in range(-12, WORLD_WIDTH + 16, tree_step):
            for edge_y, inward in ((18.0, 1.0), (float(WORLD_HEIGHT + 6), -1.0)):
                tx = x + rng.uniform(-18.0, 18.0)
                ty = edge_y + inward * rng.uniform(-6.0, 18.0)
                tr = rng.uniform(17.0, 24.0)
                cr = rng.uniform(54.0, 78.0)
                p_trees.append(
                    Tree(
                        tx,
                        ty,
                        tr,
                        cr,
                        is_perimeter=True,
                        seed=rng.randint(0, 10**9),
                        sprite_variant=self._pick_tree_variant(rng),
                    )
                )

        for y in range(tree_step - 12, WORLD_HEIGHT - tree_step + 24, tree_step):
            for edge_x, inward in ((8.0, 1.0), (float(WORLD_WIDTH - 8), -1.0)):
                tx = edge_x + inward * rng.uniform(-6.0, 18.0)
                ty = y + rng.uniform(-18.0, 18.0)
                tr = rng.uniform(17.0, 24.0)
                cr = rng.uniform(54.0, 78.0)
                p_trees.append(
                    Tree(
                        tx,
                        ty,
                        tr,
                        cr,
                        is_perimeter=True,
                        seed=rng.randint(0, 10**9),
                        sprite_variant=self._pick_tree_variant(rng),
                    )
                )

        # Esquinas extra densas para redondear orgánicamente los 4 vértices
        corners = (
            (22.0, 28.0),
            (WORLD_WIDTH - 22.0, 28.0),
            (22.0, WORLD_HEIGHT - 12.0),
            (WORLD_WIDTH - 22.0, WORLD_HEIGHT - 12.0),
        )
        for cx, cy in corners:
            for _ in range(2):
                tx = cx + rng.uniform(-14.0, 14.0)
                ty = cy + rng.uniform(-14.0, 14.0)
                p_trees.append(
                    Tree(
                        tx,
                        ty,
                        rng.uniform(18.0, 24.0),
                        rng.uniform(64.0, 84.0),
                        is_perimeter=True,
                        seed=rng.randint(0, 10**9),
                        sprite_variant=self._pick_tree_variant(rng),
                    )
                )

        return p_trees, bushes

    def _draw_organic_patch(
        self,
        target: pygame.Surface,
        rng: random.Random,
        cx: int,
        cy: int,
        rx: int,
        ry: int,
        color: tuple[int, int, int],
        alpha: int,
    ) -> None:
        """Dibuja un parche elíptico irregular semitransparente sobre el suelo pre-renderizado."""
        w = rx * 2 + 28
        h = ry * 2 + 28
        patch = pygame.Surface((w, h), pygame.SRCALPHA)
        pcx, pcy = w // 2, h // 2
        pygame.draw.ellipse(patch, (*color, alpha), pygame.Rect(pcx - rx, pcy - ry, rx * 2, ry * 2))

        # 2 sub-lóbulos desplazados para romper la simetría perfecta
        for _ in range(2):
            ox = rng.randint(-rx // 3, rx // 3)
            oy = rng.randint(-ry // 3, ry // 3)
            srx = max(12, int(rx * rng.uniform(0.45, 0.75)))
            sry = max(10, int(ry * rng.uniform(0.45, 0.75)))
            pygame.draw.ellipse(
                patch,
                (*color, max(18, int(alpha * 0.75))),
                pygame.Rect(pcx + ox - srx, pcy + oy - sry, srx * 2, sry * 2),
            )
        target.blit(patch, (cx - pcx, cy - pcy))

    def _draw_clearing_ring(
        self,
        target: pygame.Surface,
        rng: random.Random,
        cx: int,
        cy: int,
        radius: int,
        is_central: bool = False,
    ) -> None:
        """Dibuja un claro circular de tierra y piedra antigua (centro del mapa o base de monolito)."""
        size = radius * 2 + 40
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        # Tierra compactada en capas suaves
        pygame.draw.circle(surf, (32, 29, 23, 82), (c, c), radius)
        pygame.draw.circle(surf, (38, 34, 27, 92), (c, c), int(radius * 0.78))
        pygame.draw.circle(surf, (34, 37, 34, 70), (c, c), int(radius * 0.52))

        # Lajas de piedra antiguas dispersas formando un círculo orgánico
        stone_count = 26 if is_central else 11
        ring_r = radius * (0.86 if is_central else 0.76)
        for i in range(stone_count):
            ang = i * (math.tau / stone_count) + rng.uniform(-0.14, 0.14)
            dist = ring_r + rng.uniform(-radius * 0.12, radius * 0.08)
            sx = int(c + math.cos(ang) * dist)
            sy = int(c + math.sin(ang) * dist)
            sw = rng.randint(12, 26) if is_central else rng.randint(7, 13)
            sh = rng.randint(8, 17) if is_central else rng.randint(5, 10)
            tone = rng.randint(-6, 8)
            st_col = _clamp_rgb(56 + tone, 62 + tone, 60 + tone)
            pygame.draw.ellipse(surf, (12, 16, 15, 120), (sx - sw // 2 + 2, sy - sh // 2 + 2, sw, sh))
            pygame.draw.ellipse(surf, (*st_col, 175), (sx - sw // 2, sy - sh // 2, sw, sh))
            pygame.draw.ellipse(surf, (88, 98, 94, 110), (sx - sw // 2, sy - sh // 2, sw, sh), 1)

        if is_central:
            # Sutil círculo rúnico desgastado en el claro central del jefe
            pygame.draw.circle(surf, (52, 66, 62, 75), (c, c), int(radius * 0.64), 2)
            pygame.draw.circle(surf, (44, 58, 54, 62), (c, c), int(radius * 0.38), 1)
            for i in range(3):
                ang = -math.pi * 0.5 + i * (math.tau / 3.0)
                ax = int(c + math.cos(ang) * radius * 0.62)
                ay = int(c + math.sin(ang) * radius * 0.62)
                bx = int(c + math.cos(ang + math.tau / 3.0) * radius * 0.62)
                by = int(c + math.sin(ang + math.tau / 3.0) * radius * 0.62)
                pygame.draw.line(surf, (48, 62, 58, 58), (ax, ay), (bx, by), 1)

        target.blit(surf, (cx - c, cy - c))

    def _sample_spline(
        self,
        waypoints: list[tuple[float, float]],
        steps_per_seg: int = 24,
    ) -> list[tuple[float, float]]:
        """Interpolación Catmull-Rom suave para senderos sinuosos naturales."""
        if len(waypoints) < 2:
            return list(waypoints)
        pts = [waypoints[0]] + list(waypoints) + [waypoints[-1]]
        sampled: list[tuple[float, float]] = []
        for i in range(1, len(pts) - 2):
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
            for s in range(steps_per_seg):
                t = s / float(steps_per_seg)
                t2 = t * t
                t3 = t2 * t
                x = 0.5 * (
                    (2.0 * p1[0])
                    + (-p0[0] + p2[0]) * t
                    + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                    + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
                )
                y = 0.5 * (
                    (2.0 * p1[1])
                    + (-p0[1] + p2[1]) * t
                    + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                    + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
                )
                sampled.append((x, y))
        sampled.append(waypoints[-1])
        return sampled

    def _draw_winding_paths(
        self,
        target: pygame.Surface,
        rng: random.Random,
        pillars: list[PrismPillar],
    ) -> None:
        """Traza 3 senderos orgánicos de tierra húmeda que cruzan el claro central y conectan espejos."""
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        path_layer = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)

        # 1. Sendero principal Oeste <-> Este pasando por el claro central y flancos de espejos
        w_e_pts = [
            (ARENA_LEFT + 28.0, cy + rng.uniform(-70.0, 70.0)),
            (cx - 655.0, cy + rng.uniform(-22.0, 22.0)),
            (cx - 320.0, cy - 115.0 + rng.uniform(-28.0, 28.0)),
            (cx, cy + rng.uniform(-16.0, 16.0)),
            (cx + 320.0, cy + 115.0 + rng.uniform(-28.0, 28.0)),
            (cx + 655.0, cy + rng.uniform(-22.0, 22.0)),
            (ARENA_RIGHT - 28.0, cy + rng.uniform(-70.0, 70.0)),
        ]
        # 2. Sendero Norte <-> Sur conectando claros norte/sur de espejos con el centro
        n_s_pts = [
            (cx - 180.0 + rng.uniform(-45.0, 45.0), ARENA_TOP + 26.0),
            (cx - 340.0, cy - 395.0),
            (cx - 140.0 + rng.uniform(-35.0, 35.0), cy - 180.0),
            (cx, cy),
            (cx + 150.0 + rng.uniform(-35.0, 35.0), cy + 190.0),
            (cx + 345.0, cy + 395.0),
            (cx + 210.0 + rng.uniform(-45.0, 45.0), ARENA_BOTTOM - 26.0),
        ]
        # 3. Sendero diagonal secundario enlazando espejos noreste y suroeste
        diag_pts = [
            (cx + 365.0, cy - 410.0),
            (cx + 310.0, cy - 195.0),
            (cx + 95.0, cy - 45.0),
            (cx - 125.0, cy + 65.0),
            (cx - 315.0, cy + 205.0),
            (cx - 365.0, cy + 410.0),
        ]

        specs = (
            (w_e_pts, 34, 1.0),
            (n_s_pts, 28, 0.92),
            (diag_pts, 22, 0.82),
        )
        for waypoints, half_w, strength in specs:
            samples = self._sample_spline(waypoints, steps_per_seg=22)
            # Capa externa húmeda oscura
            outer_a = int(68 * strength)
            mid_a = int(102 * strength)
            core_a = int(62 * strength)
            for idx, (px, py) in enumerate(samples):
                wob = math.sin(idx * 0.45) * 4.5
                r_out = max(10, int(half_w + wob))
                r_mid = max(7, int(r_out * 0.72))
                r_core = max(4, int(r_out * 0.42))
                ix, iy = int(px), int(py)
                pygame.draw.circle(path_layer, (24, 22, 17, outer_a), (ix, iy), r_out)
                pygame.draw.circle(path_layer, (34, 28, 21, mid_a), (ix, iy), r_mid)
                if idx % 2 == 0:
                    pygame.draw.circle(path_layer, (42, 35, 26, core_a), (ix + 1, iy), r_core)
                # Piedras planas hundidas ocasionales marcando el camino
                if idx % 14 == 5 and rng.random() < 0.65:
                    ox = rng.randint(-r_mid // 2, r_mid // 2)
                    oy = rng.randint(-r_mid // 2, r_mid // 2)
                    sw = rng.randint(8, 15)
                    sh = rng.randint(6, 11)
                    pygame.draw.ellipse(path_layer, (44, 46, 42, 118), (ix + ox - sw // 2, iy + oy - sh // 2, sw, sh))

        # Sutiles ramales cortos hacia los espejos cercanos que queden al margen
        for pillar in pillars:
            ang = math.atan2(cy - pillar.y, cx - pillar.x)
            for step in range(1, 5):
                dist = 52.0 + step * 18.0
                sx = int(pillar.x + math.cos(ang) * dist)
                sy = int(pillar.y + math.sin(ang) * dist)
                pygame.draw.circle(path_layer, (32, 27, 21, 52), (sx, sy), max(8, 22 - step * 3))

        target.blit(path_layer, (0, 0))

    def _draw_tree_roots(self, target: pygame.Surface, rng: random.Random) -> None:
        """Dibuja raíces ramificadas en el suelo alrededor de los árboles interiores decorativos."""
        root_layer = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)
        for tree in self.interior_trees:
            root_count = rng.randint(4, 6)
            base_ang = rng.uniform(0.0, math.tau)
            for i in range(root_count):
                ang = base_ang + i * (math.tau / root_count) + rng.uniform(-0.28, 0.28)
                length = tree.trunk_radius + rng.uniform(24.0, 52.0)
                cur_x = tree.x + math.cos(ang) * (tree.trunk_radius * 0.55)
                cur_y = tree.y + math.sin(ang) * (tree.trunk_radius * 0.55)
                segs = 4
                cur_ang = ang
                for seg in range(segs):
                    step_len = length / segs
                    cur_ang += rng.uniform(-0.34, 0.34)
                    nx = cur_x + math.cos(cur_ang) * step_len
                    ny = cur_y + math.sin(cur_ang) * step_len
                    w = max(2, int(6 - seg * 1.2))
                    # Sombra de raíz y corteza oscura
                    pygame.draw.line(root_layer, (8, 12, 10, 130), (int(cur_x + 2), int(cur_y + 2)), (int(nx + 2), int(ny + 2)), w + 1)
                    pygame.draw.line(root_layer, (38, 27, 20, 210), (int(cur_x), int(cur_y)), (int(nx), int(ny)), w)
                    if seg == 1:
                        pygame.draw.line(root_layer, (34, 48, 30, 145), (int(cur_x), int(cur_y - 1)), (int(nx), int(ny - 1)), max(1, w - 2))
                    # Pequeña bifurcación secundaria
                    if seg in (1, 2) and rng.random() < 0.65:
                        sub_ang = cur_ang + rng.choice((-0.65, 0.65))
                        sub_len = step_len * rng.uniform(0.75, 1.15)
                        sx = nx + math.cos(sub_ang) * sub_len
                        sy = ny + math.sin(sub_ang) * sub_len
                        pygame.draw.line(root_layer, (34, 24, 18, 175), (int(nx), int(ny)), (int(sx), int(sy)), max(1, w - 2))
                    cur_x, cur_y = nx, ny
        target.blit(root_layer, (0, 0))

    def _draw_fallen_logs_and_stumps(
        self,
        target: pygame.Surface,
        rng: random.Random,
        pillars: list[PrismPillar],
    ) -> list[tuple[float, float]]:
        """Dibuja troncos caídos y tocones detallados (sin colisión) en el suelo."""
        prop_layer = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)
        placed: list[tuple[float, float]] = []
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5

        def _valid_prop_pos(x: float, y: float, min_pad: float) -> bool:
            if math.hypot(x - cx, y - cy) < 165.0:
                return False
            for pillar in pillars:
                if math.hypot(x - pillar.x, y - pillar.y) < pillar.radius + min_pad + 38.0:
                    return False
            for tree in self.interior_trees:
                if math.hypot(x - tree.x, y - tree.y) < tree.trunk_radius + min_pad + 34.0:
                    return False
            for ox, oy in placed:
                if math.hypot(x - ox, y - oy) < min_pad * 2.4 + 45.0:
                    return False
            return True

        # 6 troncos caídos con corteza, vetas y musgo oliva oscuro
        log_target = 6
        for _ in range(90):
            if len(placed) >= log_target:
                break
            lx = rng.uniform(ARENA_LEFT + 110.0, ARENA_RIGHT - 110.0)
            ly = rng.uniform(ARENA_TOP + 100.0, ARENA_BOTTOM - 100.0)
            if not _valid_prop_pos(lx, ly, 42.0):
                continue
            placed.append((lx, ly))
            ang = rng.uniform(0.0, math.tau)
            half_len = rng.uniform(28.0, 44.0)
            half_w = rng.uniform(8.0, 11.5)
            ax, ay = math.cos(ang), math.sin(ang)
            nx, ny = -ay, ax

            # Sombra proyectada en el suelo
            sh_pts = [
                (int(lx - ax * half_len - nx * half_w + 4), int(ly - ay * half_len - ny * half_w + 5)),
                (int(lx + ax * half_len - nx * half_w + 4), int(ly + ay * half_len - ny * half_w + 5)),
                (int(lx + ax * half_len + nx * half_w + 4), int(ly + ay * half_len + ny * half_w + 5)),
                (int(lx - ax * half_len + nx * half_w + 4), int(ly - ay * half_len + ny * half_w + 5)),
            ]
            pygame.draw.polygon(prop_layer, (7, 11, 10, 128), sh_pts)

            # Cuerpo de corteza oscura
            body_pts = [
                (int(lx - ax * half_len - nx * half_w), int(ly - ay * half_len - ny * half_w)),
                (int(lx + ax * half_len - nx * half_w), int(ly + ay * half_len - ny * half_w)),
                (int(lx + ax * half_len + nx * half_w), int(ly + ay * half_len + ny * half_w)),
                (int(lx - ax * half_len + nx * half_w), int(ly - ay * half_len + ny * half_w)),
            ]
            pygame.draw.polygon(prop_layer, (44, 31, 22, 232), body_pts)
            pygame.draw.polygon(prop_layer, (26, 18, 13, 235), body_pts, 2)

            # Vetas longitudinales de corteza
            for off in (-0.42, 0.05, 0.45):
                p0 = (int(lx - ax * (half_len * 0.85) + nx * (half_w * off)), int(ly - ay * (half_len * 0.85) + ny * (half_w * off)))
                p1 = (int(lx + ax * (half_len * 0.85) + nx * (half_w * off)), int(ly + ay * (half_len * 0.85) + ny * (half_w * off)))
                vcol = (56, 41, 29, 175) if off < 0 else (30, 21, 15, 195)
                pygame.draw.line(prop_layer, vcol, p0, p1, 1)

            # Extremos cortados con madera desaturada y anillo central
            for sign in (-1.0, 1.0):
                ex = int(lx + ax * half_len * sign)
                ey = int(ly + ay * half_len * sign)
                er = max(5, int(half_w * 0.92))
                pygame.draw.circle(prop_layer, (30, 21, 15, 235), (ex, ey), er)
                pygame.draw.circle(prop_layer, (66, 52, 36, 225), (ex, ey), max(3, er - 2))
                pygame.draw.circle(prop_layer, (48, 36, 25, 190), (ex, ey), max(2, er // 2), 1)

            # Parches sutiles de musgo oliva oscuro sobre el tronco
            for _m in range(rng.randint(2, 4)):
                u = rng.uniform(-half_len * 0.65, half_len * 0.65)
                v = rng.uniform(-half_w * 0.75, half_w * 0.35)
                mx = int(lx + ax * u + nx * v)
                my = int(ly + ay * u + ny * v)
                mr = rng.randint(4, 7)
                pygame.draw.circle(prop_layer, (34, 52, 30, 185), (mx, my), mr)
                pygame.draw.circle(prop_layer, (46, 66, 38, 130), (mx - 1, my - 1), max(2, mr - 2))

        # 7 tocones antiguos con anillos concéntricos, grietas y musgo
        stump_target = len(placed) + 7
        for _ in range(95):
            if len(placed) >= stump_target:
                break
            sx = rng.uniform(ARENA_LEFT + 95.0, ARENA_RIGHT - 95.0)
            sy = rng.uniform(ARENA_TOP + 90.0, ARENA_BOTTOM - 90.0)
            if not _valid_prop_pos(sx, sy, 24.0):
                continue
            placed.append((sx, sy))
            r = rng.randint(12, 18)
            ix, iy = int(sx), int(sy)

            # Sombra del tocón y pequeñas raíces
            pygame.draw.ellipse(prop_layer, (7, 11, 10, 128), (ix - r + 2, iy - int(r * 0.75) + 4, r * 2 + 4, int(r * 1.7)))
            for k in range(4):
                ra = k * (math.tau / 4.0) + rng.uniform(-0.35, 0.35)
                rx = int(ix + math.cos(ra) * (r + rng.randint(4, 9)))
                ry = int(iy + math.sin(ra) * (r + rng.randint(4, 9)))
                pygame.draw.line(prop_layer, (36, 26, 19, 215), (ix, iy), (rx, ry), 4)

            # Corteza y superficie cortada con anillos
            pygame.draw.circle(prop_layer, (34, 24, 17, 242), (ix, iy), r)
            pygame.draw.circle(prop_layer, (68, 54, 38, 232), (ix, iy), max(4, r - 3))
            pygame.draw.circle(prop_layer, (50, 38, 26, 195), (ix, iy), max(3, int(r * 0.62)), 1)
            pygame.draw.circle(prop_layer, (46, 34, 24, 175), (ix, iy), max(2, int(r * 0.34)), 1)
            # Grieta radial
            cr_ang = rng.uniform(0.0, math.tau)
            pygame.draw.line(
                prop_layer,
                (28, 20, 14, 210),
                (ix, iy),
                (int(ix + math.cos(cr_ang) * (r - 2)), int(iy + math.sin(cr_ang) * (r - 2))),
                1,
            )
            # Toque de musgo en un costado del tocón
            ma = cr_ang + math.pi * 0.85
            mx = int(ix + math.cos(ma) * (r * 0.72))
            my = int(iy + math.sin(ma) * (r * 0.72))
            pygame.draw.circle(prop_layer, (36, 54, 32, 185), (mx, my), rng.randint(4, 6))

        target.blit(prop_layer, (0, 0))
        return placed

    def _draw_mossy_rocks_and_leaves(
        self,
        target: pygame.Surface,
        rng: random.Random,
        pillars: list[PrismPillar],
        prop_anchors: list[tuple[float, float]],
    ) -> None:
        """Dibuja grupos de rocas con musgo y hojarasca en tonos desaturados sin competir con RGB."""
        detail_layer = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5

        # 18 grupos de rocas musgosas (2 a 4 rocas por grupo)
        rock_clusters = 18
        drawn = 0
        for _ in range(110):
            if drawn >= rock_clusters:
                break
            rx = rng.uniform(ARENA_LEFT + 70.0, ARENA_RIGHT - 70.0)
            ry = rng.uniform(ARENA_TOP + 70.0, ARENA_BOTTOM - 70.0)
            if math.hypot(rx - cx, ry - cy) < 155.0:
                continue
            if any(math.hypot(rx - p.x, ry - p.y) < p.radius + 55.0 for p in pillars):
                continue
            drawn += 1
            count = rng.randint(2, 4)
            for j in range(count):
                ox = rng.uniform(-18.0, 18.0) if j > 0 else 0.0
                oy = rng.uniform(-14.0, 14.0) if j > 0 else 0.0
                bx = int(rx + ox)
                by = int(ry + oy)
                rw = rng.randint(12, 22) if j == 0 else rng.randint(7, 15)
                rh = rng.randint(9, 16) if j == 0 else rng.randint(6, 12)
                shade = rng.randint(44, 64)
                rock_col = (shade, shade + 3, shade + 1, 225)
                hi_col = (shade + 14, shade + 16, shade + 13, 155)
                pygame.draw.ellipse(detail_layer, (8, 12, 11, 125), (bx - rw // 2 + 2, by - rh // 2 + 3, rw, rh))
                pygame.draw.ellipse(detail_layer, rock_col, (bx - rw // 2, by - rh // 2, rw, rh))
                pygame.draw.ellipse(detail_layer, (26, 30, 28, 195), (bx - rw // 2, by - rh // 2, rw, rh), 1)
                pygame.draw.ellipse(detail_layer, hi_col, (bx - rw // 3, by - rh // 3, max(3, rw // 2), max(2, rh // 3)))
                # Parche de musgo verde oliva oscuro en el borde superior
                if j == 0 or rng.random() < 0.6:
                    mw = max(4, int(rw * 0.56))
                    mh = max(3, int(rh * 0.42))
                    pygame.draw.ellipse(detail_layer, (34, 52, 30, 185), (bx - mw // 2 - 1, by - rh // 2, mw, mh))

        # Hojarasca dispersa en tonos desaturados (ocres apagados, marrones lodosos y verde oliva oscuro)
        leaf_palette = (
            (68, 54, 30, 155),   # Ocre apagado
            (58, 44, 26, 150),   # Marrón ocre seco
            (50, 36, 23, 158),   # Marrón lodoso
            (38, 48, 27, 150),   # Verde oliva oscuro
            (46, 52, 30, 142),   # Hoja musgosa apagada
        )
        # Anclas naturales cerca de árboles, troncos y zonas aleatorias del bosque
        leaf_anchors: list[tuple[float, float]] = [
            (t.x + rng.uniform(-65.0, 65.0), t.y + rng.uniform(-65.0, 65.0))
            for t in self.interior_trees
            for _ in range(3)
        ] + [
            (ax + rng.uniform(-48.0, 48.0), ay + rng.uniform(-48.0, 48.0))
            for ax, ay in prop_anchors
            for _ in range(2)
        ]
        for _ in range(95):
            leaf_anchors.append((rng.uniform(46.0, WORLD_WIDTH - 46.0), rng.uniform(46.0, WORLD_HEIGHT - 46.0)))

        for ax, ay in leaf_anchors:
            leaves_here = rng.randint(2, 4)
            for _ in range(leaves_here):
                lx = int(max(36.0, min(WORLD_WIDTH - 36.0, ax + rng.uniform(-22.0, 22.0))))
                ly = int(max(36.0, min(WORLD_HEIGHT - 36.0, ay + rng.uniform(-18.0, 18.0))))
                col = rng.choice(leaf_palette)
                ang = rng.uniform(0.0, math.tau)
                r_len = rng.uniform(3.2, 5.4)
                r_wid = r_len * 0.55
                ca, sa = math.cos(ang), math.sin(ang)
                pts = [
                    (int(lx + ca * r_len), int(ly + sa * r_len)),
                    (int(lx - sa * r_wid), int(ly + ca * r_wid)),
                    (int(lx - ca * r_len), int(ly - sa * r_len)),
                    (int(lx + sa * r_wid), int(ly - ca * r_wid)),
                ]
                pygame.draw.polygon(detail_layer, col, pts)

        target.blit(detail_layer, (0, 0))

    def _prerender_pixel_floor(
        self,
        rng: random.Random,
        pillars: list[PrismPillar],
    ) -> pygame.Surface:
        """Pre-renderiza el suelo 1800x1200 con tileset pixel art Mystic Woods (una sola vez)."""
        assert self.assets is not None and self.assets.grass_tile is not None
        assets = self.assets
        tile_sz = assets.tile_size
        cols = math.ceil(WORLD_WIDTH / tile_sz)
        rows = math.ceil(WORLD_HEIGHT / tile_sz)

        floor = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))

        # 1. Fondo base: repetir tilesets/grass.png escalado y teñido de noche
        grass_tile = assets.grass_tile
        for r in range(rows):
            ry = r * tile_sz
            for c in range(cols):
                floor.blit(grass_tile, (c * tile_sz, ry))

        # 2. Mapa lógico de tierra (claro central + caminos sinuosos + bases de espejos)
        dirt_grid: list[list[bool]] = [[False] * cols for _ in range(rows)]
        cx_w = WORLD_WIDTH * 0.5
        cy_w = WORLD_HEIGHT * 0.5

        # 2a. Claro central natural para el Jefe Final
        clearing_r = 178.0
        for r in range(1, rows - 1):
            ty = (r + 0.5) * tile_sz
            for c in range(1, cols - 1):
                tx = (c + 0.5) * tile_sz
                ang = math.atan2(ty - cy_w, tx - cx_w)
                wobble = 14.0 * math.sin(ang * 3.0 + 0.6) + 8.0 * math.cos(ang * 5.0)
                if math.hypot(tx - cx_w, ty - cy_w) <= clearing_r + wobble:
                    dirt_grid[r][c] = True

        # 2b. Sendero sinuoso Oeste <-> Este y sendero Norte <-> Sur enlazando zonas de espejos
        def _carve_spline(waypoints: list[tuple[float, float]], half_tiles: float) -> None:
            pts = self._sample_spline(waypoints, steps_per_seg=18)
            rad_px = half_tiles * tile_sz
            for px, py in pts:
                c0 = max(1, int((px - rad_px) // tile_sz))
                c1 = min(cols - 2, int((px + rad_px) // tile_sz))
                r0 = max(1, int((py - rad_px) // tile_sz))
                r1 = min(rows - 2, int((py + rad_px) // tile_sz))
                for rr in range(r0, r1 + 1):
                    ty = (rr + 0.5) * tile_sz
                    for cc in range(c0, c1 + 1):
                        tx = (cc + 0.5) * tile_sz
                        if math.hypot(tx - px, ty - py) <= rad_px:
                            dirt_grid[rr][cc] = True

        w_e_pts = [
            (ARENA_LEFT + 70.0, cy_w + rng.uniform(-55.0, 55.0)),
            (cx_w - 655.0, cy_w + rng.uniform(-24.0, 24.0)),
            (cx_w - 320.0, cy_w - 135.0 + rng.uniform(-24.0, 24.0)),
            (cx_w, cy_w),
            (cx_w + 320.0, cy_w + 135.0 + rng.uniform(-24.0, 24.0)),
            (cx_w + 655.0, cy_w + rng.uniform(-24.0, 24.0)),
            (ARENA_RIGHT - 70.0, cy_w + rng.uniform(-55.0, 55.0)),
        ]
        n_s_pts = [
            (cx_w - 280.0, ARENA_TOP + 68.0),
            (cx_w - 355.0, cy_w - 395.0),
            (cx_w - 170.0, cy_w - 185.0),
            (cx_w, cy_w),
            (cx_w + 175.0, cy_w + 185.0),
            (cx_w + 355.0, cy_w + 395.0),
            (cx_w + 280.0, ARENA_BOTTOM - 68.0),
        ]
        diag_pts = [
            (cx_w + 365.0, cy_w - 410.0),
            (cx_w + 310.0, cy_w - 205.0),
            (cx_w, cy_w),
            (cx_w - 310.0, cy_w + 205.0),
            (cx_w - 365.0, cy_w + 410.0),
        ]
        _carve_spline(w_e_pts, 0.92)
        _carve_spline(n_s_pts, 0.80)
        _carve_spline(diag_pts, 0.68)

        # Pequeñas bases de tierra bajo los espejos prismáticos
        for pillar in pillars:
            pc = max(1, min(cols - 2, int(pillar.x // tile_sz)))
            pr = max(1, min(rows - 2, int(pillar.y // tile_sz)))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = pr + dr, pc + dc
                    if 1 <= rr < rows - 1 and 1 <= cc < cols - 1:
                        tx = (cc + 0.5) * tile_sz
                        ty = (rr + 0.5) * tile_sz
                        if math.hypot(tx - pillar.x, ty - pillar.y) <= tile_sz * 1.15:
                            dirt_grid[rr][cc] = True

        # 2c. Estampar autotiles exactos de plains.png (bitmask 4-bits + esquinas internas)
        if assets.dirt_tiles:
            def _is_dirt(rr: int, cc: int) -> bool:
                if 0 <= rr < rows and 0 <= cc < cols:
                    return dirt_grid[rr][cc]
                return False

            for r in range(rows):
                ry = r * tile_sz
                for c in range(cols):
                    if not dirt_grid[r][c]:
                        continue
                    mask = 0
                    if _is_dirt(r - 1, c):
                        mask |= 1  # N
                    if _is_dirt(r, c + 1):
                        mask |= 2  # E
                    if _is_dirt(r + 1, c):
                        mask |= 4  # S
                    if _is_dirt(r, c - 1):
                        mask |= 8  # W

                    tile_surf = assets.dirt_tiles.get(mask, assets.dirt_tiles[15])
                    if mask == 15 and assets.dirt_inner_corners:
                        missing_diags = []
                        if not _is_dirt(r + 1, c + 1):
                            missing_diags.append("se")
                        if not _is_dirt(r + 1, c - 1):
                            missing_diags.append("sw")
                        if not _is_dirt(r - 1, c + 1):
                            missing_diags.append("ne")
                        if not _is_dirt(r - 1, c - 1):
                            missing_diags.append("nw")
                        if len(missing_diags) == 1 and missing_diags[0] in assets.dirt_inner_corners:
                            tile_surf = assets.dirt_inner_corners[missing_diags[0]]

                    floor.blit(tile_surf, (c * tile_sz, ry))

        # 3. Decoración de suelo sin colisión: pasto (decor_16x16 / decor_8x8) y piedritas en tierra
        if assets.grass_decors:
            for _ in range(175):
                gx = rng.randint(56, WORLD_WIDTH - 56)
                gy = rng.randint(56, WORLD_HEIGHT - 56)
                gc = min(cols - 1, gx // tile_sz)
                gr = min(rows - 1, gy // tile_sz)
                if dirt_grid[gr][gc]:
                    continue
                if any(math.hypot(gx - p.x, gy - p.y) < p.radius + 32.0 for p in pillars):
                    continue
                spr = rng.choice(assets.grass_decors)
                floor.blit(spr, (gx - spr.get_width() // 2, gy - spr.get_height() // 2))

        if assets.dirt_pebbles:
            for _ in range(85):
                px = rng.randint(60, WORLD_WIDTH - 60)
                py = rng.randint(60, WORLD_HEIGHT - 60)
                pc = min(cols - 1, px // tile_sz)
                pr = min(rows - 1, py // tile_sz)
                if not dirt_grid[pr][pc] and rng.random() > 0.22:
                    continue
                if any(math.hypot(px - p.x, py - p.y) < p.radius + 26.0 for p in pillars):
                    continue
                spr = rng.choice(assets.dirt_pebbles)
                floor.blit(spr, (px - spr.get_width() // 2, py - spr.get_height() // 2))

        # 4. Props decorativos sin colisión: tocones, rocas, fragmentos de cercas y señal de bosque
        placed_props: list[tuple[float, float]] = []

        def _valid_prop(x: float, y: float, min_gap: float) -> bool:
            if math.hypot(x - cx_w, y - cy_w) < CENTER_CLEARING_RADIUS - 20.0:
                return False
            for pillar in pillars:
                if math.hypot(x - pillar.x, y - pillar.y) < pillar.radius + min_gap + 42.0:
                    return False
            for tree in self.interior_trees:
                if math.hypot(x - tree.x, y - tree.y) < tree.trunk_radius + min_gap + 38.0:
                    return False
            for ox, oy in placed_props:
                if math.hypot(x - ox, y - oy) < min_gap * 2.2 + 38.0:
                    return False
            return True

        def _scatter_sprites(sprites: list[pygame.Surface], target_count: int, min_gap: float, prefer_grass: bool = True) -> None:
            if not sprites:
                return
            placed = 0
            for _ in range(target_count * 18):
                if placed >= target_count:
                    break
                sx = rng.uniform(ARENA_LEFT + 88.0, ARENA_RIGHT - 88.0)
                sy = rng.uniform(ARENA_TOP + 86.0, ARENA_BOTTOM - 86.0)
                sc = min(cols - 1, int(sx // tile_sz))
                sr = min(rows - 1, int(sy // tile_sz))
                if prefer_grass and dirt_grid[sr][sc]:
                    continue
                if not _valid_prop(sx, sy, min_gap):
                    continue
                spr = rng.choice(sprites)
                floor.blit(spr, (int(sx) - spr.get_width() // 2, int(sy) - spr.get_height() // 2))
                placed_props.append((sx, sy))
                placed += 1

        _scatter_sprites(assets.stumps, target_count=7, min_gap=32.0, prefer_grass=True)
        _scatter_sprites(assets.rocks, target_count=14, min_gap=22.0, prefer_grass=False)
        _scatter_sprites(assets.fence_pieces, target_count=5, min_gap=44.0, prefer_grass=True)
        _scatter_sprites(assets.signs, target_count=2, min_gap=42.0, prefer_grass=True)

        # Sutil círculo rúnico desgastado en el centro del claro del Jefe
        rune_surf = pygame.Surface((320, 320), pygame.SRCALPHA)
        pygame.draw.circle(rune_surf, (46, 62, 74, 62), (160, 160), 118, 2)
        pygame.draw.circle(rune_surf, (40, 56, 68, 48), (160, 160), 74, 1)
        floor.blit(rune_surf, (int(cx_w) - 160, int(cy_w) - 160))

        # Sombra envolvente suave bajo el anillo arbolado del perímetro
        edge_surf = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)
        for thickness, alpha in ((58, 38), (34, 62), (18, 96)):
            pygame.draw.rect(
                edge_surf,
                (5, 9, 14, alpha),
                pygame.Rect(0, 0, WORLD_WIDTH, WORLD_HEIGHT),
                thickness,
            )
        floor.blit(edge_surf, (0, 0))

        return floor.convert()

    def _prerender_floor(
        self,
        rng: random.Random,
        pillars: list[PrismPillar],
    ) -> pygame.Surface:
        """Pre-renderiza una única superficie de 1800x1200 con suelo de bosque orgánico."""
        floor = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))
        floor.fill(FOREST_FLOOR_BASE_COLOR)

        # 50-60 elipses irregulares semitransparentes (tierra y musgo profundo)
        for i in range(FOREST_FLOOR_PATCH_COUNT):
            px = rng.randint(40, WORLD_WIDTH - 40)
            py = rng.randint(40, WORLD_HEIGHT - 40)
            rx = rng.randint(55, 165)
            ry = rng.randint(42, 125)
            if i % 2 == 0:
                tone = rng.randint(-4, 5)
                col = _clamp_rgb(30 + tone, 26 + tone, 20 + tone)
                alpha = rng.randint(52, 92)
            else:
                tone = rng.randint(-3, 5)
                col = _clamp_rgb(14 + tone, 34 + tone, 24 + tone)
                alpha = rng.randint(60, 105)
            self._draw_organic_patch(floor, rng, px, py, rx, ry, col, alpha)

        # Senderos sinuosos de tierra húmeda enlazando el claro central y espejos
        self._draw_winding_paths(floor, rng, pillars)

        # Claros circulares de tierra/piedra en el centro y alrededor de los monolitos
        self._draw_clearing_ring(floor, rng, WORLD_WIDTH // 2, WORLD_HEIGHT // 2, 175, is_central=True)
        for pillar in pillars:
            self._draw_clearing_ring(floor, rng, int(pillar.x), int(pillar.y), 74, is_central=False)

        # Raíces ramificadas alrededor de los árboles interiores decorativos
        self._draw_tree_roots(floor, rng)

        # Troncos caídos, tocones, grupos de rocas con musgo y hojarasca desaturada (sin colisión)
        prop_anchors = self._draw_fallen_logs_and_stumps(floor, rng, pillars)
        self._draw_mossy_rocks_and_leaves(floor, rng, pillars, prop_anchors)

        # Grupos pequeños de briznas de pasto (líneas cortas en "V")
        grass_clusters = 210
        for _ in range(grass_clusters):
            gx = rng.randint(42, WORLD_WIDTH - 42)
            gy = rng.randint(42, WORLD_HEIGHT - 42)
            blade_count = rng.randint(2, 4)
            for _b in range(blade_count):
                bx = gx + rng.randint(-12, 12)
                by = gy + rng.randint(-9, 9)
                h = rng.randint(5, 9)
                spread = rng.randint(3, 6)
                g_col = _clamp_rgb(
                    rng.randint(24, 38),
                    rng.randint(44, 64),
                    rng.randint(30, 44),
                )
                pygame.draw.line(floor, g_col, (bx, by), (bx - spread, by - h), 1)
                pygame.draw.line(floor, g_col, (bx, by), (bx + spread, by - h + rng.randint(-1, 1)), 1)

        # Piedritas grises dispersas
        pebble_count = 135
        for _ in range(pebble_count):
            px = rng.randint(40, WORLD_WIDTH - 40)
            py = rng.randint(40, WORLD_HEIGHT - 40)
            pw = rng.randint(3, 7)
            ph = rng.randint(2, 5)
            shade = rng.randint(52, 78)
            pygame.draw.ellipse(floor, (11, 16, 14), (px + 1, py + 1, pw, ph))
            pygame.draw.ellipse(floor, (shade, shade + 4, shade + 6), (px, py, pw, ph))

        # Ramitas cortas en el suelo
        twig_count = 75
        for _ in range(twig_count):
            tx = rng.randint(48, WORLD_WIDTH - 48)
            ty = rng.randint(48, WORLD_HEIGHT - 48)
            ang = rng.uniform(0.0, math.tau)
            length = rng.uniform(10.0, 20.0)
            ex = int(tx + math.cos(ang) * length)
            ey = int(ty + math.sin(ang) * length)
            t_col = _clamp_rgb(rng.randint(44, 58), rng.randint(30, 40), rng.randint(20, 28))
            pygame.draw.line(floor, t_col, (tx, ty), (ex, ey), 1)
            # Pequeña bifurcación
            mid_x = int(tx + math.cos(ang) * (length * 0.55))
            mid_y = int(ty + math.sin(ang) * (length * 0.55))
            f_ang = ang + rng.choice((-0.65, 0.65))
            fx = int(mid_x + math.cos(f_ang) * (length * 0.36))
            fy = int(mid_y + math.sin(f_ang) * (length * 0.36))
            pygame.draw.line(floor, t_col, (mid_x, mid_y), (fx, fy), 1)

        # Sombra orgánica bajo el perímetro arbolado para enmarcar naturalmente la arena
        edge_surf = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT), pygame.SRCALPHA)
        for thickness, alpha in ((56, 36), (34, 58), (18, 92)):
            pygame.draw.rect(
                edge_surf,
                (6, 12, 11, alpha),
                pygame.Rect(0, 0, WORLD_WIDTH, WORLD_HEIGHT),
                thickness,
            )
        floor.blit(edge_surf, (0, 0))

        return floor.convert()

    def is_clear_of_trees(self, x: float, y: float, radius: float, extra_pad: float = 14.0) -> bool:
        if not INTERIOR_TREES_COLLIDE:
            return True
        for tree in self.interior_trees:
            min_d = tree.trunk_radius + radius + extra_pad
            if (x - tree.x) ** 2 + (y - tree.y) ** 2 < min_d * min_d:
                return False
        return True

    def update(self, dt: float, elapsed_time: float, player_x: float, player_y: float, player_radius: float) -> None:
        for tree in self.all_trees:
            tree.update(dt, player_x, player_y, player_radius)
        for fog in self.fog_banks:
            fog.update(dt, elapsed_time)
        for firefly in self.fireflies:
            firefly.update(elapsed_time)

    def draw_floor(self, surface: pygame.Surface, cam_offset: tuple[float, float]) -> None:
        """Capa 1: Dibuja solo el recorte visible del suelo pre-renderizado."""
        surface.fill((6, 12, 11))
        if self.forest_floor is None:
            return
        cam_x, cam_y = int(cam_offset[0]), int(cam_offset[1])
        sw, sh = surface.get_size()

        src_x = max(0, cam_x)
        src_y = max(0, cam_y)
        src_r = min(WORLD_WIDTH, cam_x + sw)
        src_b = min(WORLD_HEIGHT, cam_y + sh)
        if src_r > src_x and src_b > src_y:
            src_rect = pygame.Rect(src_x, src_y, src_r - src_x, src_b - src_y)
            surface.blit(self.forest_floor, (src_x - cam_x, src_y - cam_y), src_rect)

    def draw_shadows(self, surface: pygame.Surface, cam_offset: tuple[float, float]) -> None:
        """Capa 2 (parte de sombras): Dibuja sombras proyectadas de todos los árboles visibles."""
        cam_x, cam_y = cam_offset
        sw, sh = surface.get_size()
        for tree in self.all_trees:
            tree.draw_shadow(surface, cam_x, cam_y, sw, sh)

    def draw_trunks_and_bushes(self, surface: pygame.Surface, cam_offset: tuple[float, float]) -> None:
        """Capa 3 (árboles): Dibuja arbustos del perímetro y troncos con culling."""
        cam_x, cam_y = cam_offset
        sw, sh = surface.get_size()

        for bx, by, bsurf, half in self.perimeter_bushes:
            sx = int(bx - cam_x)
            sy = int(by - cam_y)
            if sx + half < 0 or sx - half > sw or sy + half < 0 or sy - half > sh:
                continue
            surface.blit(bsurf, (sx - half, sy - half))

        for tree in self.all_trees:
            tree.draw_trunk(surface, cam_x, cam_y, sw, sh)

    def draw_canopies_and_fog(self, surface: pygame.Surface, cam_offset: tuple[float, float]) -> None:
        """Capa 5: Dibuja copas 2.5D con paralaje + transparencia dinámica y bancos de niebla."""
        cam_x, cam_y = cam_offset
        sw, sh = surface.get_size()
        view_cx = SCREEN_WIDTH * 0.5
        view_cy = HUD_HEIGHT + (SCREEN_HEIGHT - HUD_HEIGHT) * 0.5

        for tree in self.all_trees:
            tree.draw_canopy(surface, cam_x, cam_y, sw, sh, view_cx, view_cy)

        for fog in self.fog_banks:
            fog.draw(surface, cam_x, cam_y, sw, sh)

    def draw_fireflies(self, surface: pygame.Surface, cam_offset: tuple[float, float]) -> None:
        """Dibuja las luciérnagas ambientales (2 px) con parpadeo tenue tras la penumbra."""
        cam_x, cam_y = cam_offset
        sw, sh = surface.get_size()
        max_idx = len(self._firefly_glow_cache) - 1

        for ff in self.fireflies:
            if ff.brightness < 0.08:
                continue
            sx = int(ff.x - cam_x)
            sy = int(ff.y - cam_y)
            if sx < -8 or sx > sw + 8 or sy < -8 or sy > sh + 8:
                continue
            idx = min(max_idx, int(ff.brightness * max_idx))
            sprite = self._firefly_glow_cache[idx]
            surface.blit(sprite, (sx - 6, sy - 6))
