"""Cámara 2D suave con seguimiento por interpolación, límites del mundo y screen shake."""

from __future__ import annotations

import math
import random
import pygame

from game.settings import (
    CAMERA_LERP_SPEED,
    HUD_HEIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)


class Camera:
    """Gestiona el desplazamiento (cam_x, cam_y) entre coordenadas del mundo y pantalla."""

    def __init__(
        self,
        world_width: int = WORLD_WIDTH,
        world_height: int = WORLD_HEIGHT,
        screen_width: int = SCREEN_WIDTH,
        screen_height: int = SCREEN_HEIGHT,
        hud_height: int = HUD_HEIGHT,
        lerp_speed: float = CAMERA_LERP_SPEED,
    ) -> None:
        self.world_width = world_width
        self.world_height = world_height
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.hud_height = hud_height
        self.lerp_speed = lerp_speed

        self.x: float = 0.0
        self.y: float = float(-hud_height)

        self.shake_timer: float = 0.0
        self.shake_duration: float = 0.35
        self.shake_intensity: float = 0.0
        self.shake_offset_x: float = 0.0
        self.shake_offset_y: float = 0.0

    @property
    def min_x(self) -> float:
        return 0.0

    @property
    def max_x(self) -> float:
        return float(max(0, self.world_width - self.screen_width))

    @property
    def min_y(self) -> float:
        # Permite que el borde superior del mundo (y=0) quede justo debajo del HUD
        return float(-self.hud_height)

    @property
    def max_y(self) -> float:
        return float(max(-self.hud_height, self.world_height - self.screen_height))

    @property
    def render_x(self) -> float:
        return self.x + self.shake_offset_x

    @property
    def render_y(self) -> float:
        return self.y + self.shake_offset_y

    @property
    def render_offset(self) -> tuple[float, float]:
        return (self.render_x, self.render_y)

    def _desired_pos(self, target_x: float, target_y: float) -> tuple[float, float]:
        view_center_x = self.screen_width * 0.5
        view_center_y = self.hud_height + (self.screen_height - self.hud_height) * 0.5
        tx = max(self.min_x, min(self.max_x, target_x - view_center_x))
        ty = max(self.min_y, min(self.max_y, target_y - view_center_y))
        return tx, ty

    def center_on(self, target_x: float, target_y: float) -> None:
        self.x, self.y = self._desired_pos(target_x, target_y)
        self.reset_shake()

    def reset_shake(self) -> None:
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.shake_offset_x = 0.0
        self.shake_offset_y = 0.0

    def trigger_shake(self, duration: float, intensity: float) -> None:
        if duration >= self.shake_timer or intensity >= self.shake_intensity:
            self.shake_duration = max(0.05, duration)
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def update(self, dt: float, target_x: float, target_y: float) -> None:
        tx, ty = self._desired_pos(target_x, target_y)
        alpha = 1.0 - math.exp(-self.lerp_speed * dt)
        self.x += (tx - self.x) * alpha
        self.y += (ty - self.y) * alpha
        self.x = max(self.min_x, min(self.max_x, self.x))
        self.y = max(self.min_y, min(self.max_y, self.y))

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            ratio = self.shake_timer / max(0.05, self.shake_duration)
            mag = self.shake_intensity * ratio
            self.shake_offset_x = random.uniform(-mag, mag)
            self.shake_offset_y = random.uniform(-mag, mag)
        else:
            self.shake_offset_x = 0.0
            self.shake_offset_y = 0.0

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        return (wx - self.render_x, wy - self.render_y)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Convierte coordenadas de pantalla (mouse) a coordenadas del mundo."""
        return (sx + self.x, sy + self.y)

    def visible_world_rect(self) -> pygame.Rect:
        """Rectángulo del área del mundo actualmente visible debajo del HUD."""
        return pygame.Rect(
            int(self.x),
            int(self.y + self.hud_height),
            self.screen_width,
            self.screen_height - self.hud_height,
        )
