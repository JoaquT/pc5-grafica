"""Partículas, ondas expansivas, textos flotantes e iluminación dinámica."""

from __future__ import annotations

import math
import random
import pygame


class Particle:
    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color: tuple[int, int, int],
        radius: float,
        lifetime: float,
        drag: float = 3.2,
        shrink: bool = True,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.initial_radius = radius
        self.radius = radius
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.drag = drag
        self.shrink = shrink

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            return
        damping = max(0.0, 1.0 - self.drag * dt)
        self.vx *= damping
        self.vy *= damping
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.shrink:
            ratio = max(0.0, self.lifetime / self.max_lifetime)
            self.radius = max(1.0, self.initial_radius * ratio)

    def draw(
        self,
        surface: pygame.Surface,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_offset[0])
        sy = int(self.y - cam_offset[1])
        r = max(1, int(self.radius))
        sw, sh = surface.get_size()
        if sx + r < 0 or sx - r > sw or sy + r < 0 or sy - r > sh:
            return
        ratio = max(0.0, min(1.0, self.lifetime / self.max_lifetime))
        alpha = int(255 * ratio)
        size = r * 2 + 2
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.color, alpha), (r + 1, r + 1), r)
        surface.blit(glow, (sx - r - 1, sy - r - 1))


class SpriteParticle:
    """Partícula animada pixel art (ej. frames pre-escalados de dust_particles_01.png)."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        frames: list[pygame.Surface],
        lifetime: float = 0.34,
        drag: float = 4.2,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.frames = frames
        self.lifetime = max(0.05, lifetime)
        self.max_lifetime = self.lifetime
        self.drag = drag

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0 and len(self.frames) > 0

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            return
        damping = max(0.0, 1.0 - self.drag * dt)
        self.vx *= damping
        self.vy *= damping
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(
        self,
        surface: pygame.Surface,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        progress = 1.0 - max(0.0, min(1.0, self.lifetime / self.max_lifetime))
        idx = min(len(self.frames) - 1, int(progress * len(self.frames)))
        frame = self.frames[idx]
        fw, fh = frame.get_size()
        sx = int(self.x - cam_offset[0]) - fw // 2
        sy = int(self.y - cam_offset[1]) - fh // 2
        sw, sh = surface.get_size()
        if sx + fw < 0 or sx > sw or sy + fh < 0 or sy > sh:
            return
        surface.blit(frame, (sx, sy))


def spawn_dust_puff(
    particles: list[object],
    x: float,
    y: float,
    frames: list[pygame.Surface],
    count: int = 4,
    speed_range: tuple[float, float] = (35.0, 115.0),
    lifetime_range: tuple[float, float] = (0.24, 0.42),
    spread_radius: float = 10.0,
) -> None:
    """Genera nubes animadas de polvo pixel art usando frames ya cacheados."""
    if not frames:
        return
    for _ in range(count):
        ang = random.uniform(0.0, math.tau)
        spd = random.uniform(*speed_range)
        ox = math.cos(ang) * random.uniform(0.0, spread_radius)
        oy = math.sin(ang) * random.uniform(0.0, spread_radius)
        particles.append(
            SpriteParticle(
                x + ox,
                y + oy,
                math.cos(ang) * spd,
                math.sin(ang) * spd,
                frames=frames,
                lifetime=random.uniform(*lifetime_range),
            )
        )


class Shockwave:
    def __init__(
        self,
        x: float,
        y: float,
        start_radius: float,
        end_radius: float,
        color: tuple[int, int, int],
        lifetime: float = 0.35,
        width: int = 4,
        fill_alpha: int = 0,
    ) -> None:
        self.x = x
        self.y = y
        self.start_radius = start_radius
        self.end_radius = end_radius
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.width = width
        self.fill_alpha = fill_alpha

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0

    def update(self, dt: float) -> None:
        self.lifetime -= dt

    def draw(
        self,
        surface: pygame.Surface,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        progress = 1.0 - max(0.0, self.lifetime / self.max_lifetime)
        eased = 1.0 - (1.0 - progress) ** 3
        radius = int(self.start_radius + (self.end_radius - self.start_radius) * eased)
        if radius <= 1:
            return
        sx = int(self.x - cam_offset[0])
        sy = int(self.y - cam_offset[1])
        sw, sh = surface.get_size()
        if sx + radius + 6 < 0 or sx - radius - 6 > sw or sy + radius + 6 < 0 or sy - radius - 6 > sh:
            return
        alpha = int(255 * (1.0 - progress))
        size = radius * 2 + 6
        ring = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (radius + 3, radius + 3)

        if self.fill_alpha > 0:
            fa = int(self.fill_alpha * (1.0 - progress))
            pygame.draw.circle(ring, (*self.color, fa), center, radius)

        line_w = max(1, int(self.width * (1.0 - progress * 0.6)))
        pygame.draw.circle(ring, (*self.color, alpha), center, radius, line_w)
        surface.blit(ring, (sx - center[0], sy - center[1]))


class FloatingText:
    def __init__(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int],
        lifetime: float = 0.85,
        vy: float = -42.0,
    ) -> None:
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.vy = vy

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        self.y += self.vy * dt

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_offset[0])
        sy = int(self.y - cam_offset[1])
        sw, sh = surface.get_size()
        if sx < -120 or sx > sw + 120 or sy < -40 or sy > sh + 40:
            return
        ratio = max(0.0, min(1.0, self.lifetime / self.max_lifetime))
        alpha = int(255 * ratio)
        shadow = font.render(self.text, True, (8, 10, 16))
        shadow.set_alpha(int(alpha * 0.85))
        rendered = font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        rect = rendered.get_rect(center=(sx, sy))
        surface.blit(shadow, rect.move(1, 2))
        surface.blit(rendered, rect)


class LightFlare:
    def __init__(
        self,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int],
        lifetime: float,
        intensity: float = 1.0,
    ) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)
        self.intensity = intensity

    @property
    def alive(self) -> bool:
        return self.lifetime > 0.0

    @property
    def ratio(self) -> float:
        return max(0.0, min(1.0, self.lifetime / self.max_lifetime))

    def update(self, dt: float) -> None:
        self.lifetime -= dt


class LightingSystem:
    """Mapa de luz aditivo sobre el viewport visible (960x640)."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.lightmap = pygame.Surface((width, height))
        self._night_tint_surface = pygame.Surface((width, height))
        self._cached_night_tint: tuple[int, int, int] | None = None
        self._glow_cache: dict[tuple[int, int, int, int], pygame.Surface] = {}

    def _get_glow_surface(self, radius: int, color: tuple[int, int, int]) -> pygame.Surface:
        q_r = max(12, ((radius + 4) // 8) * 8)
        q_c = (
            min(255, (color[0] // 16) * 16),
            min(255, (color[1] // 16) * 16),
            min(255, (color[2] // 16) * 16),
        )
        key = (q_r, q_c[0], q_c[1], q_c[2])
        cached = self._glow_cache.get(key)
        if cached is not None:
            return cached

        size = q_r * 2
        surf = pygame.Surface((size, size))
        surf.fill((0, 0, 0))
        steps = 16
        for i in range(steps, 0, -1):
            frac = i / steps
            r = max(1, int(q_r * frac))
            strength = (1.0 - frac + (1.0 / steps)) ** 1.75
            col = (
                min(255, int(q_c[0] * strength)),
                min(255, int(q_c[1] * strength)),
                min(255, int(q_c[2] * strength)),
            )
            pygame.draw.circle(surf, col, (q_r, q_r), r)

        if len(self._glow_cache) > 128:
            self._glow_cache.clear()
        self._glow_cache[key] = surf
        return surf

    def begin_frame(self, ambient_color: tuple[int, int, int]) -> None:
        self.lightmap.fill(ambient_color)

    def add_light(
        self,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int] = (255, 255, 255),
        intensity: float = 1.0,
    ) -> None:
        if radius < 8 or intensity <= 0.02:
            return
        if (
            x + radius < 0
            or x - radius > self.width
            or y + radius < 0
            or y - radius > self.height
        ):
            return
        scaled_col = (
            min(255, int(color[0] * intensity)),
            min(255, int(color[1] * intensity)),
            min(255, int(color[2] * intensity)),
        )
        glow = self._get_glow_surface(int(radius), scaled_col)
        half = glow.get_width() // 2
        self.lightmap.blit(glow, (int(x) - half, int(y) - half), special_flags=pygame.BLEND_RGB_ADD)

    def add_cone_light(
        self,
        x: float,
        y: float,
        angle: float,
        length: float,
        half_angle: float,
        color: tuple[int, int, int] = (255, 255, 255),
        intensity: float = 0.85,
    ) -> None:
        """Proyecta un cono de linterna direccional reutilizando halos radiales en caché."""
        if length < 32 or intensity <= 0.02:
            return
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        tan_half = math.tan(max(0.12, min(0.85, half_angle)))
        steps = 6
        for i in range(1, steps + 1):
            frac = i / steps
            dist = 24.0 + length * (frac * 0.88)
            rad = max(34.0, dist * tan_half * 1.15)
            falloff = (1.0 - frac * 0.68) ** 1.25
            lx = x + cos_a * dist
            ly = y + sin_a * dist
            self.add_light(lx, ly, rad, color, intensity=intensity * falloff)

    def apply(
        self,
        target_surface: pygame.Surface,
        night_tint: tuple[int, int, int] | None = None,
    ) -> None:
        target_surface.blit(self.lightmap, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        if night_tint is not None and (night_tint[0] > 0 or night_tint[1] > 0 or night_tint[2] > 0):
            if self._cached_night_tint != night_tint:
                self._night_tint_surface.fill(night_tint)
                self._cached_night_tint = night_tint
            target_surface.blit(self._night_tint_surface, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


def spawn_burst(
    particles: list[Particle],
    x: float,
    y: float,
    colors: list[tuple[int, int, int]],
    count: int = 18,
    speed_range: tuple[float, float] = (80.0, 260.0),
    radius_range: tuple[float, float] = (2.5, 6.0),
    lifetime_range: tuple[float, float] = (0.28, 0.65),
) -> None:
    for _ in range(count):
        angle = random.uniform(0.0, math.tau)
        speed = random.uniform(*speed_range)
        vx = math.cos(angle) * speed
        vy = math.sin(angle) * speed
        color = random.choice(colors)
        radius = random.uniform(*radius_range)
        lifetime = random.uniform(*lifetime_range)
        particles.append(Particle(x, y, vx, vy, color, radius, lifetime))
