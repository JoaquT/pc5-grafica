"""Interfaz de usuario: HUD, mira RGB, menús y pantallas de pausa/fin."""

from __future__ import annotations

import math
import random
import pygame

from game.camera import Camera
from game.entities import Boss, Enemy, Player, PrismPillar, RainbowOrb, hsv_color
from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    CENTER_CLEARING_RADIUS,
    CHANNEL_COLORS,
    CHANNEL_LABELS,
    CHANNEL_ORDER,
    COLOR_DANGER,
    COLOR_HEART_EMPTY,
    COLOR_HEART_FULL,
    COLOR_HUD_BG,
    COLOR_HUD_BORDER,
    COLOR_PURE_WHITE,
    COLOR_SWITCH_COOLDOWN,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    COLOR_VICTORY,
    COLOR_WARNING,
    COMBO_DECAY_TIME,
    DAMAGE_VIGNETTE_DURATION,
    HUD_HEIGHT,
    IS_WEB,
    MAX_GAME_TIME,
    MINIMAP_HEIGHT,
    MINIMAP_WIDTH,
    NIGHT_TINT_COLOR,
    PLAYER_MAX_HP,
    RANK_A_THRESHOLD,
    RANK_B_THRESHOLD,
    RANK_S_THRESHOLD,
    ROUND1_TARGET_SCORE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)

MAIN_MENU_OPTIONS = ("Jugar", "Tutorial", "Instrucciones", "Controles")
PAUSE_MENU_OPTIONS = ("Reanudar", "Instrucciones", "Reiniciar", "Menú principal")
TUTORIAL_COMPLETE_OPTIONS = ("JUGAR RONDA 1", "VOLVER AL MENÚ")


def format_timer(seconds: float, show_tenths: bool = False) -> str:
    clamped = max(0.0, seconds)
    mins = int(clamped // 60)
    secs = int(clamped % 60)
    if show_tenths:
        tenths = int((clamped - int(clamped)) * 10)
        return f"{mins:02d}:{secs:02d}.{tenths}"
    return f"{mins:02d}:{secs:02d}"


def draw_heart(
    surface: pygame.Surface,
    cx: int,
    cy: int,
    size: int,
    filled: bool,
) -> None:
    color = COLOR_HEART_FULL if filled else COLOR_HEART_EMPTY
    outline = (255, 168, 182) if filled else (96, 80, 92)

    r = max(4, size // 3)
    left_c = (cx - r + 1, cy - r // 2)
    right_c = (cx + r - 1, cy - r // 2)
    bottom_pt = (cx, cy + int(size * 0.62))
    left_pt = (cx - r * 2 + 1, cy - r // 6)
    right_pt = (cx + r * 2 - 1, cy - r // 6)

    pygame.draw.circle(surface, color, left_c, r)
    pygame.draw.circle(surface, color, right_c, r)
    pygame.draw.polygon(surface, color, [left_pt, right_pt, bottom_pt])

    pygame.draw.circle(surface, outline, left_c, r, 1)
    pygame.draw.circle(surface, outline, right_c, r, 1)
    pygame.draw.lines(surface, outline, False, [left_pt, bottom_pt, right_pt], 1)

    if filled:
        pygame.draw.circle(surface, (255, 206, 216), (left_c[0] - 2, left_c[1] - 2), max(1, r // 3))


def compute_victory_rank(
    player_hp: int,
    time_remaining: float,
    score: int,
    max_combo_mult: int,
    max_combo_kills: int = 0,
) -> tuple[str, float, str]:
    """Calcula el Rango Final Arcade (S/A/B/C) combinando vidas, tiempo, puntaje y combo máximo.

    Puntuación compuesta (0..100):
    - Vidas restantes: hasta 30 pts (7.5 pts por corazón).
    - Tiempo restante: hasta 30 pts (30 pts si sobran >= 02:20).
    - Puntaje Ronda 1: hasta 20 pts (16 pts por meta + hasta 4 pts por excedente).
    - Combo máximo: hasta 20 pts (x1=2, x2=8, x3=14, x4=18 + hasta 2 pts extra por racha > 13).
    """
    hp_pts = max(0.0, min(30.0, (player_hp / float(max(1, PLAYER_MAX_HP))) * 30.0))
    time_pts = max(0.0, min(30.0, (max(0.0, time_remaining) / 140.0) * 30.0))
    score_base = min(16.0, (max(0, score) / float(max(1, ROUND1_TARGET_SCORE))) * 16.0)
    score_over = min(4.0, (max(0, score - ROUND1_TARGET_SCORE) / 300.0) * 4.0)
    score_pts = score_base + score_over
    combo_base = {1: 2.0, 2: 8.0, 3: 14.0, 4: 18.0}.get(max_combo_mult, 18.0 if max_combo_mult >= 4 else 2.0)
    combo_bonus = min(2.0, max(0, max_combo_kills - 13) * 0.25)
    combo_pts = combo_base + combo_bonus

    total = max(0.0, min(100.0, hp_pts + time_pts + score_pts + combo_pts))
    if total >= RANK_S_THRESHOLD:
        return "S", total, "PRISMA SUPREMO"
    if total >= RANK_A_THRESHOLD:
        return "A", total, "MAESTRO DE LA LUZ"
    if total >= RANK_B_THRESHOLD:
        return "B", total, "CAZADOR PRISMÁTICO"
    return "C", total, "SOBREVIVIENTE"


def _load_ui_font(
    names: str,
    size: int,
    bold: bool = False,
    italic: bool = False,
) -> pygame.font.Font:
    """Carga fuente del sistema en escritorio con respaldo seguro a Font(None, size) en WebAssembly."""
    if not IS_WEB:
        try:
            font = pygame.font.SysFont(names, size, bold=bold, italic=italic)
            if font is not None:
                return font
        except (pygame.error, OSError):
            pass
    # En WebAssembly/pygbag la fuente integrada evita dependencias de fuentes del sistema
    fallback_size = max(12, int(round(size * 1.18)))
    font = pygame.font.Font(None, fallback_size)
    font.set_bold(bold)
    font.set_italic(italic)
    return font


class UIRenderer:
    def __init__(self) -> None:
        font_stack = "segoeui,arial,dejavusans"
        self.font_title = _load_ui_font(font_stack, 50, bold=True)
        self.font_rank = _load_ui_font(font_stack, 84, bold=True)
        self.font_subtitle = _load_ui_font(font_stack, 19, italic=True)
        self.font_heading = _load_ui_font(font_stack, 22, bold=True)
        self.font_timer = _load_ui_font("consolas,couriernew,monospace", 27, bold=True)
        self.font_body = _load_ui_font(font_stack, 16)
        self.font_small = _load_ui_font(font_stack, 14, bold=True)
        self.font_tiny = _load_ui_font(font_stack, 13)
        self.font_floating = _load_ui_font(font_stack, 16, bold=True)

        self._rgb_diagram = self._build_rgb_venn_surface()
        self._menu_backdrop = self._build_menu_backdrop()
        self._damage_vignette = self._build_damage_vignette()
        self._last_vignette_alpha: int = -1
        self._menu_fogs = self._build_menu_fogs()
        self._menu_firefly_sprites = self._build_menu_firefly_sprites()
        rng = random.Random(2026)
        self._menu_fireflies = [
            (
                rng.uniform(42.0, SCREEN_WIDTH - 42.0),
                rng.uniform(46.0, SCREEN_HEIGHT - 54.0),
                rng.uniform(12.0, 32.0),
                rng.uniform(8.0, 22.0),
                rng.uniform(0.35, 0.72),
                rng.uniform(0.28, 0.62),
                rng.uniform(0.0, math.tau),
                rng.uniform(1.1, 2.3),
            )
            for _ in range(26)
        ]

    @staticmethod
    def _build_menu_firefly_sprites() -> list[pygame.Surface]:
        sprites: list[pygame.Surface] = []
        for lvl in range(8):
            ratio = (lvl + 1) / 8.0
            surf = pygame.Surface((14, 14), pygame.SRCALPHA)
            pygame.draw.circle(surf, (224, 232, 138, int(38 * ratio)), (7, 7), 6)
            pygame.draw.circle(surf, (244, 246, 184, int(165 * ratio)), (7, 7), 2)
            sprites.append(surf)
        return sprites

    @staticmethod
    def _build_menu_fogs() -> list[tuple[pygame.Surface, float, float, float]]:
        specs = (
            (520, 165, SCREEN_WIDTH * 0.14, SCREEN_HEIGHT * 0.77, 11.0, 22),
            (600, 185, SCREEN_WIDTH * 0.62, SCREEN_HEIGHT * 0.84, -8.5, 20),
            (460, 150, SCREEN_WIDTH * 0.35, SCREEN_HEIGHT * 0.30, 7.0, 15),
        )
        fogs: list[tuple[pygame.Surface, float, float, float]] = []
        for w, h, x0, y0, vx, alpha in specs:
            surf = pygame.Surface((w, h), pygame.SRCALPHA)
            col = (108, 142, 168)
            pygame.draw.ellipse(surf, (*col, max(4, int(alpha * 0.40))), pygame.Rect(0, 0, w, h))
            pygame.draw.ellipse(
                surf,
                (*col, max(4, int(alpha * 0.36))),
                pygame.Rect(int(w * 0.16), int(h * 0.16), int(w * 0.68), int(h * 0.68)),
            )
            fogs.append((surf, x0, y0, vx))
        return fogs

    @staticmethod
    def _draw_pine_silhouette(
        surface: pygame.Surface,
        cx: int,
        base_y: int,
        height: int,
        width: int,
        color: tuple[int, int, int],
        rim_color: tuple[int, int, int] | None = None,
    ) -> None:
        # Tronco
        trunk_w = max(5, width // 7)
        trunk_h = max(16, height // 5)
        pygame.draw.rect(
            surface,
            (max(4, color[0] + 6), max(4, color[1] - 4), max(4, color[2] - 4)),
            (cx - trunk_w // 2, base_y - trunk_h, trunk_w, trunk_h + 12),
        )
        # 4 niveles escalonados de copa de pino
        tiers = 4
        for i in range(tiers):
            frac = i / tiers
            tier_top = int(base_y - height + frac * (height * 0.56))
            tier_bot = int(tier_top + height * (0.28 + frac * 0.08))
            half_w = int((width * 0.5) * (0.42 + frac * 0.62))
            pts = [(cx, tier_top), (cx - half_w, tier_bot), (cx + half_w, tier_bot)]
            pygame.draw.polygon(surface, color, pts)
            if rim_color is not None:
                pygame.draw.line(surface, rim_color, (cx, tier_top), (cx - half_w, tier_bot), 1)
                pygame.draw.line(surface, rim_color, (cx, tier_top), (cx + half_w, tier_bot), 1)

    def _build_menu_backdrop(self) -> pygame.Surface:
        """Pre-renderiza un fondo de bosque oscuro nocturno con niebla, pinos y monolitos."""
        bg = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        top_c = NIGHT_TINT_COLOR
        bot_c = (15, 29, 25)
        for y in range(SCREEN_HEIGHT):
            t = y / max(1, SCREEN_HEIGHT - 1)
            col = (
                int(top_c[0] + (bot_c[0] - top_c[0]) * t),
                int(top_c[1] + (bot_c[1] - top_c[1]) * t),
                int(top_c[2] + (bot_c[2] - top_c[2]) * t),
            )
            pygame.draw.line(bg, col, (0, y), (SCREEN_WIDTH, y))

        # Resplandor lunar azulado + destellos sutiles RGB filtrándose entre el follaje
        ambient_lights = (
            (SCREEN_WIDTH // 2, 125, 310, (18, 42, 54)),
            (140, 150, 230, (38, 14, 22)),
            (SCREEN_WIDTH - 140, 165, 240, (14, 42, 30)),
            (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 80, 320, (14, 30, 52)),
        )
        for lx, ly, rad, col in ambient_lights:
            glow = pygame.Surface((rad * 2, rad * 2))
            glow.fill((0, 0, 0))
            steps = 48
            for s in range(steps, 0, -1):
                frac = s / steps
                strength = (1.0 - frac + 1.0 / steps) ** 1.85
                c = tuple(min(255, int(v * strength)) for v in col)
                pygame.draw.circle(glow, c, (rad, rad), max(1, int(rad * frac)))
            bg.blit(glow, (lx - rad, ly - rad), special_flags=pygame.BLEND_RGB_ADD)

        # Estrellas muy tenues en el cielo nocturno superior
        rng = random.Random(77)
        for _ in range(36):
            sx = rng.randint(28, SCREEN_WIDTH - 28)
            sy = rng.randint(28, 250)
            shade = rng.randint(65, 130)
            bg.set_at((sx, sy), (shade, shade + 18, shade + 30))

        # Siluetas lejanas de bosque (capa trasera)
        far_ridge_col = (9, 20, 20)
        for px in range(-20, SCREEN_WIDTH + 40, 54):
            h = rng.randint(150, 240)
            w = rng.randint(68, 108)
            self._draw_pine_silhouette(bg, px + rng.randint(-12, 12), SCREEN_HEIGHT - 16, h, w, far_ridge_col)

        # Dos monolitos rúnicos distantes asomando en los laterales
        for mx, my, scale in (
            (int(SCREEN_WIDTH * 0.15), SCREEN_HEIGHT - 122, 1.05),
            (int(SCREEN_WIDTH * 0.85), SCREEN_HEIGHT - 128, 1.0),
        ):
            pts = [
                (mx, int(my - 76 * scale)),
                (int(mx - 22 * scale), int(my - 18 * scale)),
                (int(mx - 18 * scale), int(my + 36 * scale)),
                (int(mx + 18 * scale), int(my + 36 * scale)),
                (int(mx + 22 * scale), int(my - 18 * scale)),
            ]
            pygame.draw.polygon(bg, (18, 32, 34), pts)
            pygame.draw.polygon(bg, (48, 86, 86), pts, 1)
            pygame.draw.line(bg, (76, 178, 172), (mx, int(my - 52 * scale)), (mx, int(my + 8 * scale)), 1)
            pygame.draw.circle(bg, (108, 215, 208), (mx, int(my - 28 * scale)), 2)
            pygame.draw.circle(bg, (108, 215, 208), (mx, int(my - 10 * scale)), 2)

        # Pinos cercanos enmarcando izquierda y derecha
        near_trees = (
            (22, SCREEN_HEIGHT + 12, 430, 172),
            (92, SCREEN_HEIGHT + 16, 330, 138),
            (SCREEN_WIDTH - 22, SCREEN_HEIGHT + 12, 435, 176),
            (SCREEN_WIDTH - 96, SCREEN_HEIGHT + 16, 325, 136),
        )
        for tx, ty, th, tw in near_trees:
            self._draw_pine_silhouette(bg, tx, ty, th, tw, (8, 18, 16), rim_color=(20, 44, 34))

        # Suelo musgoso y arbustos oscuros en el borde inferior
        pygame.draw.rect(bg, (10, 20, 17), (0, SCREEN_HEIGHT - 36, SCREEN_WIDTH, 36))
        for bx in range(0, SCREEN_WIDTH + 30, 38):
            br = rng.randint(20, 34)
            pygame.draw.circle(bg, (9, 22, 17), (bx, SCREEN_HEIGHT - 8), br)
            pygame.draw.circle(bg, (18, 40, 30), (bx, SCREEN_HEIGHT - 8), br, 1)

        # Marco decorativo rúnico del bosque
        frame = pygame.Rect(22, 22, SCREEN_WIDTH - 44, SCREEN_HEIGHT - 44)
        pygame.draw.rect(bg, (38, 64, 58), frame, 1, border_radius=16)
        # Detalles sutiles en las 4 esquinas del marco
        c_col = (74, 126, 114)
        for cx0, cy0, dx, dy in (
            (frame.left + 10, frame.top + 10, 1, 1),
            (frame.right - 10, frame.top + 10, -1, 1),
            (frame.left + 10, frame.bottom - 10, 1, -1),
            (frame.right - 10, frame.bottom - 10, -1, -1),
        ):
            pygame.draw.line(bg, c_col, (cx0, cy0), (cx0 + 18 * dx, cy0), 2)
            pygame.draw.line(bg, c_col, (cx0, cy0), (cx0, cy0 + 18 * dy), 2)
        return bg

    @staticmethod
    def _build_damage_vignette() -> pygame.Surface:
        """Pre-renderiza una sola vez la viñeta roja translúcida en los bordes de 960x640."""
        vignette = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        depth = 76
        step = 2
        for inset in range(0, depth, step):
            progress = inset / float(depth)
            falloff = (1.0 - progress) ** 2.1
            alpha = int(178 * falloff)
            if alpha <= 0:
                continue
            red = int(235 - 35 * progress)
            green = int(28 + 10 * progress)
            blue = int(42 + 12 * progress)
            rect = pygame.Rect(
                inset,
                inset,
                SCREEN_WIDTH - inset * 2,
                SCREEN_HEIGHT - inset * 2,
            )
            pygame.draw.rect(vignette, (red, green, blue, alpha), rect, step)

        # Refuerzo sutil en las 4 esquinas para una viñeta envolvente
        corner_r = 128
        corner_surf = pygame.Surface((corner_r * 2, corner_r * 2), pygame.SRCALPHA)
        for i in range(18, 0, -1):
            frac = i / 18.0
            rad = max(2, int(corner_r * frac))
            a = int(16 * ((1.0 - frac + 1.0 / 18.0) ** 1.6))
            pygame.draw.circle(corner_surf, (220, 22, 38, a), (corner_r, corner_r), rad)
        for cx, cy in (
            (0, 0),
            (SCREEN_WIDTH, 0),
            (0, SCREEN_HEIGHT),
            (SCREEN_WIDTH, SCREEN_HEIGHT),
        ):
            vignette.blit(corner_surf, (cx - corner_r, cy - corner_r))
        return vignette

    def draw_damage_vignette(
        self,
        surface: pygame.Surface,
        timer: float,
        duration: float = DAMAGE_VIGNETTE_DURATION,
    ) -> None:
        """Dibuja la viñeta roja de daño ajustando únicamente su alpha."""
        if timer <= 0.0:
            return
        ratio = max(0.0, min(1.0, timer / max(0.01, duration)))
        alpha = max(0, min(255, int(255 * (ratio ** 1.25))))
        if alpha <= 0:
            return
        if alpha != self._last_vignette_alpha:
            self._damage_vignette.set_alpha(alpha)
            self._last_vignette_alpha = alpha
        surface.blit(self._damage_vignette, (0, 0))

    def get_main_menu_rects(self) -> list[pygame.Rect]:
        btn_w, btn_h = 320, 46
        gap = 12
        start_y = SCREEN_HEIGHT // 2 + 6
        cx = SCREEN_WIDTH // 2
        rects: list[pygame.Rect] = []
        for idx in range(len(MAIN_MENU_OPTIONS)):
            rect = pygame.Rect(0, 0, btn_w, btn_h)
            rect.midtop = (cx, start_y + idx * (btn_h + gap))
            rects.append(rect)
        return rects

    def get_tutorial_nav_rects(self) -> dict[str, pygame.Rect]:
        """Botones discretos de navegación del tutorial en la esquina superior derecha bajo el HUD."""
        y = HUD_HEIGHT + 12
        h = 28
        skip_r = pygame.Rect(SCREEN_WIDTH - 152, y, 134, h)
        retry_r = pygame.Rect(skip_r.x - 122, y, 112, h)
        menu_r = pygame.Rect(retry_r.x - 108, y, 98, h)
        return {"skip": skip_r, "retry": retry_r, "pause": menu_r}

    def get_tutorial_complete_rects(self) -> list[pygame.Rect]:
        btn_w, btn_h = 280, 48
        gap = 14
        cx = SCREEN_WIDTH // 2
        start_y = SCREEN_HEIGHT // 2 + 12
        rects: list[pygame.Rect] = []
        for idx in range(len(TUTORIAL_COMPLETE_OPTIONS)):
            rect = pygame.Rect(0, 0, btn_w, btn_h)
            rect.midtop = (cx, start_y + idx * (btn_h + gap))
            rects.append(rect)
        return rects

    def get_back_button_rect(self) -> pygame.Rect:
        rect = pygame.Rect(0, 0, 260, 46)
        rect.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 74)
        return rect

    def get_pause_menu_rects(self) -> list[pygame.Rect]:
        btn_w, btn_h = 266, 44
        gap = 12
        card_cy = SCREEN_HEIGHT // 2
        start_y = card_cy - 86
        cx = SCREEN_WIDTH // 2
        rects: list[pygame.Rect] = []
        for idx in range(len(PAUSE_MENU_OPTIONS)):
            rect = pygame.Rect(0, 0, btn_w, btn_h)
            rect.midtop = (cx, start_y + idx * (btn_h + gap))
            rects.append(rect)
        return rects

    def get_hud_pause_button_rect(self) -> pygame.Rect:
        return pygame.Rect(150, 20, 96, 28)

    def get_sfx_badge_rect(self) -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH - 148, SCREEN_HEIGHT - 42, 124, 24)

    def _draw_menu_fireflies(self, surface: pygame.Surface, elapsed_time: float, intensity: float = 1.0) -> None:
        max_idx = len(self._menu_firefly_sprites) - 1
        for ax, ay, ampx, ampy, fx, fy, ph, bfreq in self._menu_fireflies:
            wave = 0.5 + 0.5 * math.sin(elapsed_time * bfreq + ph)
            brightness = wave * wave * intensity
            if brightness < 0.08:
                continue
            x = int(ax + math.sin(elapsed_time * fx + ph) * ampx)
            y = int(ay + math.cos(elapsed_time * fy + ph * 0.7) * ampy)
            idx = min(max_idx, int(brightness * max_idx))
            surface.blit(self._menu_firefly_sprites[idx], (x - 7, y - 7))

    def _draw_menu_background(self, surface: pygame.Surface, elapsed_time: float) -> None:
        surface.blit(self._menu_backdrop, (0, 0))
        # Bancos de niebla desplazándose lentamente por el menú
        for fsurf, x0, y0, vx in self._menu_fogs:
            fw = fsurf.get_width()
            span = SCREEN_WIDTH + fw + 80
            fx = ((x0 + elapsed_time * vx + fw * 0.5) % span) - fw * 0.5
            fy = y0 + math.sin(elapsed_time * 0.25 + x0 * 0.01) * 14.0
            surface.blit(fsurf, (int(fx) - fw // 2, int(fy) - fsurf.get_height() // 2))
        self._draw_menu_fireflies(surface, elapsed_time)

    def _draw_menu_button(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        selected: bool,
        elapsed_time: float,
        accent_color: tuple[int, int, int] = (120, 212, 198),
    ) -> None:
        btn_surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        if selected:
            pulse = 0.65 + 0.35 * math.sin(elapsed_time * 4.5)
            bg_col = (22, 40, 36, 236)
            border_col = tuple(min(255, int(c * (0.72 + 0.28 * pulse))) for c in accent_color)
            border_w = 2
            text_col = COLOR_PURE_WHITE
        else:
            bg_col = (12, 22, 21, 215)
            border_col = (46, 72, 64)
            border_w = 1
            text_col = COLOR_TEXT_MUTED

        pygame.draw.rect(btn_surf, bg_col, btn_surf.get_rect(), border_radius=12)
        pygame.draw.rect(btn_surf, border_col, btn_surf.get_rect(), border_w, border_radius=12)
        surface.blit(btn_surf, rect.topleft)

        if selected:
            dx = rect.x + 22
            dy = rect.centery
            diamond = [(dx, dy - 6), (dx + 6, dy), (dx, dy + 6), (dx - 6, dy)]
            pygame.draw.polygon(surface, accent_color, diamond)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, diamond, 1)

        txt = self.font_heading.render(label, True, text_col)
        surface.blit(txt, txt.get_rect(center=rect.center))

    def _build_rgb_venn_surface(self) -> pygame.Surface:
        w, h = 216, 150
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))

        base = pygame.Surface((w, h))
        base.fill((11, 20, 19))

        radius = 40
        centers = {
            "r": (w // 2 - 23, h // 2 + 13),
            "g": (w // 2 + 23, h // 2 + 13),
            "b": (w // 2, h // 2 - 21),
        }
        pure_cols = {
            "r": (232, 38, 42),
            "g": (38, 228, 66),
            "b": (48, 102, 242),
        }

        for ch in CHANNEL_ORDER:
            layer = pygame.Surface((w, h))
            layer.fill((0, 0, 0))
            pygame.draw.circle(layer, pure_cols[ch], centers[ch], radius)
            base.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        lbl_offsets = {
            "r": (centers["r"][0] - 18, centers["r"][1] + 10),
            "g": (centers["g"][0] + 18, centers["g"][1] + 10),
            "b": (centers["b"][0], centers["b"][1] - 18),
        }
        for ch in CHANNEL_ORDER:
            txt = self.font_small.render(CHANNEL_LABELS[ch], True, COLOR_PURE_WHITE)
            base.blit(txt, txt.get_rect(center=lbl_offsets[ch]))

        center_lbl = self.font_tiny.render("LUZ", True, (14, 22, 20))
        base.blit(center_lbl, center_lbl.get_rect(center=(w // 2, h // 2 + 2)))

        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=14)
        surf.blit(base, (0, 0))
        surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pygame.draw.rect(surf, (58, 92, 82, 228), surf.get_rect(), 1, border_radius=14)
        return surf

    def draw_sfx_indicator(
        self,
        surface: pygame.Surface,
        sfx_enabled: bool,
        sfx_muted: bool,
        hovered: bool = False,
    ) -> None:
        """Indicador compacto [M] AUDIO: ON / OFF en la esquina inferior derecha."""
        rect = self.get_sfx_badge_rect()
        pill = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)

        is_on = sfx_enabled and not sfx_muted
        if not sfx_enabled:
            label = "[M] AUDIO: --"
            dot_col = (95, 100, 118)
            txt_col = (120, 128, 150)
        elif is_on:
            label = "[M] AUDIO: ON"
            dot_col = COLOR_VICTORY
            txt_col = COLOR_TEXT_PRIMARY
        else:
            label = "[M] AUDIO: OFF"
            dot_col = COLOR_WARNING
            txt_col = COLOR_TEXT_MUTED

        bg_alpha = 215 if hovered else 175
        border_col = COLOR_PURE_WHITE if hovered else (54, 84, 76)
        pygame.draw.rect(pill, (10, 18, 18, bg_alpha), pill.get_rect(), border_radius=7)
        pygame.draw.rect(pill, (*border_col, 220), pill.get_rect(), 1, border_radius=7)
        surface.blit(pill, rect.topleft)

        pygame.draw.circle(surface, dot_col, (rect.x + 12, rect.centery), 3)
        txt = self.font_tiny.render(label, True, txt_col)
        surface.blit(txt, txt.get_rect(midleft=(rect.x + 21, rect.centery)))

    def draw_crosshair(
        self,
        surface: pygame.Surface,
        mouse_pos: tuple[int, int],
        color: tuple[int, int, int],
        elapsed_time: float,
        overheated: bool = False,
    ) -> None:
        mx, my = mouse_pos
        pulse = int(1.5 * math.sin(elapsed_time * 8.0))
        r = 11 + pulse

        if overheated:
            col = COLOR_DANGER if int(elapsed_time * 14) % 2 == 0 else COLOR_WARNING
            pygame.draw.circle(surface, col, (mx, my), r, 2)
            pygame.draw.line(surface, col, (mx - 6, my - 6), (mx + 6, my + 6), 2)
            pygame.draw.line(surface, col, (mx + 6, my - 6), (mx - 6, my + 6), 2)
            return

        pygame.draw.circle(surface, color, (mx, my), r, 2)
        pygame.draw.circle(surface, COLOR_PURE_WHITE, (mx, my), 2)

        gap = r - 3
        ext = r + 6
        pygame.draw.line(surface, color, (mx - ext, my), (mx - gap, my), 2)
        pygame.draw.line(surface, color, (mx + gap, my), (mx + ext, my), 2)
        pygame.draw.line(surface, color, (mx, my - ext), (mx, my - gap), 2)
        pygame.draw.line(surface, color, (mx, my + gap), (mx, my + ext), 2)

    def draw_hud(
        self,
        surface: pygame.Surface,
        player: Player,
        time_remaining: float,
        round_num: int,
        phase_name: str,
        score: int,
        target_score: int,
        boss: Boss | None,
        elapsed_time: float,
        pause_hovered: bool = False,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
        combo_kills: int = 0,
        combo_mult: int = 1,
        combo_timer: float = 0.0,
        combo_max_time: float = COMBO_DECAY_TIME,
    ) -> None:
        hud_rect = pygame.Rect(0, 0, SCREEN_WIDTH, HUD_HEIGHT)
        pygame.draw.rect(surface, COLOR_HUD_BG, hud_rect)
        pygame.draw.line(surface, COLOR_HUD_BORDER, (0, HUD_HEIGHT - 1), (SCREEN_WIDTH, HUD_HEIGHT - 1), 2)

        # Izquierda: vidas, pausa y dash
        label_hp = self.font_tiny.render("VIDAS", True, COLOR_TEXT_MUTED)
        surface.blit(label_hp, (22, 8))
        for i in range(player.max_hp):
            hx = 36 + i * 34
            hy = 39
            filled = i < player.hp
            size = 17
            if filled and player.hp == 1 and int(elapsed_time * 8) % 2 == 0:
                size = 19
            draw_heart(surface, hx, hy, size, filled)

        pause_rect = self.get_hud_pause_button_rect()
        p_bg = (24, 42, 38) if pause_hovered else (14, 24, 24)
        p_border = COLOR_PURE_WHITE if pause_hovered else (50, 78, 70)
        p_text_col = COLOR_PURE_WHITE if pause_hovered else COLOR_TEXT_MUTED
        pygame.draw.rect(surface, p_bg, pause_rect, border_radius=7)
        pygame.draw.rect(surface, p_border, pause_rect, 1, border_radius=7)

        bar_x = pause_rect.x + 12
        bar_y = pause_rect.y + 8
        pygame.draw.rect(surface, p_text_col, (bar_x, bar_y, 3, 12), border_radius=1)
        pygame.draw.rect(surface, p_text_col, (bar_x + 6, bar_y, 3, 12), border_radius=1)
        p_lbl = self.font_small.render("Pausa", True, p_text_col)
        surface.blit(p_lbl, p_lbl.get_rect(midleft=(bar_x + 16, pause_rect.centery)))

        # Indicador compacto de recarga del Dash prismático
        dash_rect = pygame.Rect(pause_rect.right + 10, 20, 102, 28)
        pygame.draw.rect(surface, (14, 24, 24), dash_rect, border_radius=7)
        d_border = (132, 232, 218) if player.dash_ready else (48, 74, 68)
        pygame.draw.rect(surface, d_border, dash_rect, 1, border_radius=7)
        d_fill_max = dash_rect.w - 8
        d_fill_w = int(d_fill_max * player.dash_cooldown_ratio)
        if d_fill_w > 0:
            d_bar_col = (120, 230, 216) if player.dash_ready else (74, 118, 112)
            pygame.draw.rect(surface, d_bar_col, (dash_rect.x + 4, dash_rect.bottom - 5, d_fill_w, 2), border_radius=1)
        d_txt_col = COLOR_PURE_WHITE if player.dash_ready else COLOR_TEXT_MUTED
        d_lbl = self.font_tiny.render("DASH · Esp", True, d_txt_col)
        surface.blit(d_lbl, d_lbl.get_rect(center=(dash_rect.centerx, dash_rect.centery - 2)))

        # Centro: reloj + progreso de Ronda 1 (puntaje) o encabezado de Ronda 2 (Jefe)
        cx = SCREEN_WIDTH // 2
        if time_remaining <= 30.0:
            timer_col = COLOR_DANGER if int(elapsed_time * 6) % 2 == 0 else COLOR_PURE_WHITE
        elif time_remaining <= 60.0:
            timer_col = COLOR_WARNING
        else:
            timer_col = COLOR_TEXT_PRIMARY

        timer_surf = self.font_timer.render(format_timer(time_remaining), True, timer_col)
        surface.blit(timer_surf, timer_surf.get_rect(center=(cx, 19)))

        if round_num == 1:
            score_txt = f"Ronda 1 — Puntaje: {score} / {target_score}"
            phase_surf = self.font_small.render(score_txt, True, COLOR_TEXT_PRIMARY)
            surface.blit(phase_surf, phase_surf.get_rect(center=(cx, 41)))

            # Barra de progreso hacia Ronda 2
            prog_w, prog_h = 264, 7
            prog_x = cx - prog_w // 2
            prog_y = 54
            pygame.draw.rect(surface, (18, 30, 28), (prog_x, prog_y, prog_w, prog_h), border_radius=4)
            ratio = max(0.0, min(1.0, score / max(1, target_score)))
            fill_w = int(prog_w * ratio)
            if fill_w > 0:
                bar_col = COLOR_VICTORY if ratio >= 0.85 else (112, 224, 212)
                pygame.draw.rect(surface, bar_col, (prog_x, prog_y, fill_w, prog_h), border_radius=4)
            pygame.draw.rect(surface, (58, 96, 88), (prog_x, prog_y, prog_w, prog_h), 1, border_radius=4)
        else:
            header_col = (255, 165, 200) if (boss is not None and boss.enraged) else (225, 185, 255)
            phase_surf = self.font_small.render(phase_name, True, header_col)
            surface.blit(phase_surf, phase_surf.get_rect(center=(cx, 48)))

        # Derecha: selector RGB (+ indicador de Combo en Ronda 1)
        if round_num == 1:
            self._draw_combo_widget(
                surface,
                combo_kills=combo_kills,
                combo_mult=combo_mult,
                combo_timer=combo_timer,
                combo_max_time=combo_max_time,
                elapsed_time=elapsed_time,
            )

        if player.is_overcharged:
            oc_col = (92, 250, 255) if int(elapsed_time * 12) % 2 == 0 else COLOR_PURE_WHITE
            selector_label = self.font_tiny.render("SOBRECARGA · ∞ ENERGÍA", True, oc_col)
        elif player.is_overheated:
            lbl_col = COLOR_DANGER if int(elapsed_time * 12) % 2 == 0 else COLOR_WARNING
            selector_label = self.font_tiny.render("PRISMA SOBRECALENTADO", True, lbl_col)
        else:
            selector_label = self.font_tiny.render("LUZ ACTIVA", True, COLOR_TEXT_MUTED)
        surface.blit(selector_label, selector_label.get_rect(midtop=(SCREEN_WIDTH - 125, 8)))

        box_w, box_h = 64, 29
        start_x = SCREEN_WIDTH - 230
        box_y = 28
        for idx, ch in enumerate(CHANNEL_ORDER):
            bx = start_x + idx * (box_w + 8)
            rect = pygame.Rect(bx, box_y, box_w, box_h)
            is_selected = idx == player.selected_index
            ch_color = CHANNEL_COLORS[ch]

            bg = (22, 38, 35) if is_selected else (14, 24, 23)
            pygame.draw.rect(surface, bg, rect, border_radius=7)
            border_col = ch_color if is_selected else (46, 72, 65)
            if is_selected and player.switch_cooldown > 0.0:
                border_col = COLOR_WARNING
            pygame.draw.rect(surface, border_col, rect, 2 if is_selected else 1, border_radius=7)

            if is_selected and player.switch_cooldown > 0.0:
                cd_ratio = min(1.0, player.switch_cooldown / max(0.01, COLOR_SWITCH_COOLDOWN))
                cd_w = max(2, int((box_w - 8) * cd_ratio))
                pygame.draw.rect(surface, COLOR_WARNING, (bx + 4, box_y + box_h - 4, cd_w, 2), border_radius=1)

            pygame.draw.circle(surface, ch_color, (bx + 15, box_y + box_h // 2), 6 if is_selected else 5)
            if is_selected:
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (bx + 15, box_y + box_h // 2), 2)
            txt = self.font_small.render(
                f"{idx + 1}·{CHANNEL_LABELS[ch]}",
                True,
                COLOR_TEXT_PRIMARY if is_selected else COLOR_TEXT_MUTED,
            )
            surface.blit(txt, txt.get_rect(midleft=(bx + 26, box_y + box_h // 2)))

        # Indicadores de Power-ups activos justo debajo del HUD superior
        active_bar_y = HUD_HEIGHT + 12
        if player.is_rainbow:
            self._draw_rainbow_bar(surface, player, elapsed_time, y=active_bar_y)
            active_bar_y += 44
        if player.is_overcharged:
            self._draw_overcharge_bar(surface, player, elapsed_time, y=active_bar_y)

        if boss is not None and boss.alive:
            self._draw_boss_bar(surface, boss, elapsed_time)

        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def _draw_combo_widget(
        self,
        surface: pygame.Surface,
        combo_kills: int,
        combo_mult: int,
        combo_timer: float,
        combo_max_time: float,
        elapsed_time: float,
    ) -> None:
        rect = pygame.Rect(806, 9, 206, 50)
        ratio = max(0.0, min(1.0, combo_timer / max(0.01, combo_max_time))) if combo_kills > 0 else 0.0

        if combo_mult >= 4:
            accent = hsv_color((elapsed_time * 1.4) % 1.0, 0.85, 1.0)
            bg_col = (28, 16, 36)
        elif combo_mult == 3:
            accent = (255, 218, 76)
            bg_col = (28, 24, 14)
        elif combo_mult == 2:
            accent = (88, 242, 198)
            bg_col = (14, 28, 26)
        else:
            accent = (96, 138, 130)
            bg_col = (13, 22, 22)

        border_w = 2 if combo_mult >= 2 else 1
        pygame.draw.rect(surface, bg_col, rect, border_radius=9)
        pygame.draw.rect(surface, accent, rect, border_w, border_radius=9)

        # Insignia llamativa del multiplicador (x1..x4)
        mult_col = COLOR_PURE_WHITE if (combo_mult >= 4 and int(elapsed_time * 10) % 2 == 0) else accent
        mult_txt = self.font_heading.render(f"x{combo_mult}", True, mult_col)
        surface.blit(mult_txt, mult_txt.get_rect(midleft=(rect.x + 12, rect.y + 19)))

        # Racha y etiqueta COMBO
        lbl_str = f"COMBO · {combo_kills} bajas" if combo_kills != 1 else "COMBO · 1 baja"
        lbl_col = COLOR_TEXT_PRIMARY if combo_mult >= 2 else COLOR_TEXT_MUTED
        lbl_surf = self.font_tiny.render(lbl_str, True, lbl_col)
        surface.blit(lbl_surf, lbl_surf.get_rect(midleft=(rect.x + 54, rect.y + 19)))

        # Barra de tiempo de decaimiento (5.5 s)
        bar_x = rect.x + 12
        bar_y = rect.bottom - 11
        bar_w = rect.w - 24
        bar_h = 5
        pygame.draw.rect(surface, (20, 26, 32), (bar_x, bar_y, bar_w, bar_h), border_radius=3)
        fill_w = int(bar_w * ratio)
        if fill_w > 0:
            bar_col = COLOR_DANGER if (combo_timer < 1.3 and int(elapsed_time * 12) % 2 == 0) else accent
            pygame.draw.rect(surface, bar_col, (bar_x, bar_y, fill_w, bar_h), border_radius=3)

    def _draw_rainbow_bar(
        self,
        surface: pygame.Surface,
        player: Player,
        elapsed_time: float,
        y: int = HUD_HEIGHT + 12,
    ) -> None:
        bar_w = 306
        bar_h = 10
        cx = SCREEN_WIDTH // 2
        has_shield = player.is_rainbow_invulnerable

        panel = pygame.Surface((bar_w + 28, 38), pygame.SRCALPHA)
        rainbow_col = hsv_color((elapsed_time * 1.4) % 1.0, 0.9, 1.0)
        border_col = (255, 232, 128) if has_shield else rainbow_col
        pygame.draw.rect(panel, (10, 16, 20, 218), panel.get_rect(), border_radius=9)
        pygame.draw.rect(panel, (*border_col, 240), panel.get_rect(), 2 if has_shield else 1, border_radius=9)
        surface.blit(panel, (cx - bar_w // 2 - 14, y - 4))

        if has_shield:
            lbl_str = f"ESCUDO INVULNERABLE {player.rainbow_invuln_timer:.1f}s  ·  ARCOÍRIS {player.rainbow_timer:.1f}s"
            lbl_col = (255, 244, 170)
        else:
            lbl_str = f"MODO ARCOÍRIS  ·  {player.rainbow_timer:.1f}s"
            lbl_col = COLOR_PURE_WHITE
        lbl = self.font_tiny.render(lbl_str, True, lbl_col)
        surface.blit(lbl, lbl.get_rect(midtop=(cx, y - 1)))

        bx = cx - bar_w // 2
        by = y + 17
        pygame.draw.rect(surface, (22, 26, 36), (bx, by, bar_w, bar_h), border_radius=5)
        fill_w = int(bar_w * player.rainbow_ratio)
        if fill_w > 2:
            segs = 18
            seg_w = max(2, bar_w // segs)
            for i in range(segs):
                sx = bx + i * seg_w
                if sx >= bx + fill_w:
                    break
                w = min(seg_w + 1, bx + fill_w - sx)
                col = hsv_color((elapsed_time * 1.6 + i / float(segs)) % 1.0, 0.92, 1.0)
                pygame.draw.rect(surface, col, (sx, by, w, bar_h), border_radius=3)

        # Indicador brillante del tramo de escudo blanco-dorado restante sobre la barra
        if has_shield:
            sh_w = int(bar_w * player.rainbow_invuln_ratio)
            if sh_w > 2:
                pygame.draw.rect(surface, (255, 246, 185), (bx, by, sh_w, 3), border_radius=2)

        pygame.draw.rect(surface, border_col, (bx, by, bar_w, bar_h), 1, border_radius=5)

    def _draw_overcharge_bar(
        self,
        surface: pygame.Surface,
        player: Player,
        elapsed_time: float,
        y: int = HUD_HEIGHT + 12,
    ) -> None:
        bar_w = 306
        bar_h = 10
        cx = SCREEN_WIDTH // 2
        pulse = 0.5 + 0.5 * math.sin(elapsed_time * 12.0)
        border_col = (int(68 + 90 * pulse), 246, 255)

        panel = pygame.Surface((bar_w + 28, 38), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 20, 26, 218), panel.get_rect(), border_radius=9)
        pygame.draw.rect(panel, (*border_col, 240), panel.get_rect(), 2, border_radius=9)
        surface.blit(panel, (cx - bar_w // 2 - 14, y - 4))

        lbl_str = f"SOBRECARGA PRISMÁTICA · ∞ ENERGÍA +25% VEL  ·  {player.overcharge_timer:.1f}s"
        lbl = self.font_tiny.render(lbl_str, True, (185, 252, 255))
        surface.blit(lbl, lbl.get_rect(midtop=(cx, y - 1)))

        bx = cx - bar_w // 2
        by = y + 17
        pygame.draw.rect(surface, (18, 28, 38), (bx, by, bar_w, bar_h), border_radius=5)
        fill_w = int(bar_w * player.overcharge_ratio)
        if fill_w > 2:
            pygame.draw.rect(surface, (52, 236, 255), (bx, by, fill_w, bar_h), border_radius=4)
            pygame.draw.rect(surface, COLOR_PURE_WHITE, (bx, by + 1, fill_w, 3), border_radius=2)
        pygame.draw.rect(surface, border_col, (bx, by, bar_w, bar_h), 1, border_radius=5)

    def _draw_boss_bar(self, surface: pygame.Surface, boss: Boss, elapsed_time: float = 0.0) -> None:
        bar_w = 456
        bar_h = 18
        bar_x = (SCREEN_WIDTH - bar_w) // 2
        bar_y = SCREEN_HEIGHT - 58

        panel = pygame.Surface((bar_w + 30, 58), pygame.SRCALPHA)
        if boss.is_intangible:
            border_col = (210, 95, 255, 240)
        elif boss.enraged:
            border_col = (230, 75, 130, 235)
        else:
            border_col = (96, 152, 140, 225)
        pygame.draw.rect(panel, (10, 18, 18, 220), panel.get_rect(), border_radius=10)
        pygame.draw.rect(panel, border_col, panel.get_rect(), 1, border_radius=10)
        surface.blit(panel, (bar_x - 15, bar_y - 23))

        if boss.in_illusion_phase:
            stage_tag = " II" if boss.illusion_stage >= 2 else ""
            title_str = f"LOS 3 TIGRES{stage_tag} · Un color en cada uno  ({boss.hp}/{boss.max_hp})"
            title_col = (255, 215, 110)
        elif boss.is_intangible:
            title_str = f"FURIA INTANGIBLE · ¡ESQUIVA! {boss.intangible_timer:.1f}s  ({boss.hp}/{boss.max_hp})"
            title_col = (235, 155, 255)
        else:
            seq_str = " → ".join(CHANNEL_LABELS[ch] for ch in boss.required_sequence)
            if boss.enraged:
                title_str = f"TIGRE FURIOSO · Orden {seq_str}  ({boss.hp}/{boss.max_hp})"
                title_col = (255, 135, 165)
            else:
                title_str = f"EL TIGRE DE SOMBRAS · Orden {seq_str}  ({boss.hp}/{boss.max_hp})"
                title_col = COLOR_TEXT_PRIMARY

        title = self.font_small.render(title_str, True, title_col)
        surface.blit(title, title.get_rect(midtop=(SCREEN_WIDTH // 2, bar_y - 20)))

        gap = 5
        seg_w = (bar_w - gap * (boss.max_hp - 1)) // max(1, boss.max_hp)
        total_segs_w = seg_w * boss.max_hp + gap * (boss.max_hp - 1)
        seg_start_x = (SCREEN_WIDTH - total_segs_w) // 2
        for i in range(boss.max_hp):
            sx = seg_start_x + i * (seg_w + gap)
            seg_rect = pygame.Rect(sx, bar_y + 2, seg_w, bar_h - 4)
            if i < boss.hp:
                if boss.flash_timer > 0.0:
                    fill_col = COLOR_PURE_WHITE
                elif boss.is_intangible:
                    p = 0.5 + 0.5 * math.sin(elapsed_time * 12.0 + i * 0.4)
                    fill_col = (int(115 + 55 * p), 38, int(175 + 55 * p))
                elif boss.enraged:
                    fill_col = (235, 52, 96)
                else:
                    fill_col = (210, 60, 145)
                pygame.draw.rect(surface, fill_col, seg_rect, border_radius=4)
                pygame.draw.rect(surface, (255, 195, 230), seg_rect, 1, border_radius=4)
            else:
                pygame.draw.rect(surface, (36, 32, 46), seg_rect, border_radius=4)
                pygame.draw.rect(surface, (74, 66, 92), seg_rect, 1, border_radius=4)

        mini_w = 110
        mini_h = 6
        total_mini_w = mini_w * 3 + 24
        mini_start_x = (SCREEN_WIDTH - total_mini_w) // 2
        mini_y = bar_y + 22
        for idx, ch in enumerate(CHANNEL_ORDER):
            mx = mini_start_x + idx * (mini_w + 12)
            bg_rect = pygame.Rect(mx, mini_y, mini_w, mini_h)
            pygame.draw.rect(surface, (38, 42, 58), bg_rect, border_radius=3)
            if boss.in_illusion_phase:
                matching = [t.color_ratio for t in boss.illusion_tigers if t.active_channel == ch]
                ratio = max(matching) if matching else 0.0
            else:
                ratio = boss.rgb.ratio(ch)
            if ratio > 0.0:
                fill_rect = pygame.Rect(mx, mini_y, max(2, int(mini_w * ratio)), mini_h)
                pygame.draw.rect(surface, CHANNEL_COLORS[ch], fill_rect, border_radius=3)

    def draw_phase_banner(
        self,
        surface: pygame.Surface,
        title: str,
        subtitle: str,
        timer: float,
        duration: float,
    ) -> None:
        if timer <= 0.0:
            return
        progress = 1.0 - (timer / max(0.01, duration))
        if progress < 0.12:
            alpha = int(255 * max(0.15, progress / 0.12))
        elif progress > 0.78:
            alpha = int(255 * max(0.0, (1.0 - progress) / 0.22))
        else:
            alpha = 255

        w, h = 580, 68
        banner = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(banner, (10, 19, 19, 228), banner.get_rect(), border_radius=12)
        pygame.draw.rect(banner, (112, 176, 162, 235), banner.get_rect(), 1, border_radius=12)

        t_surf = self.font_heading.render(title, True, COLOR_PURE_WHITE)
        s_surf = self.font_body.render(subtitle, True, COLOR_TEXT_MUTED)
        banner.blit(t_surf, t_surf.get_rect(center=(w // 2, 23)))
        banner.blit(s_surf, s_surf.get_rect(center=(w // 2, 48)))

        if alpha < 255:
            banner.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)

        surface.blit(banner, banner.get_rect(center=(SCREEN_WIDTH // 2, HUD_HEIGHT + 76)))

    def draw_minimap(
        self,
        surface: pygame.Surface,
        player: Player,
        pillars: list[PrismPillar],
        enemies: list[Enemy],
        boss: Boss | None,
        camera: Camera,
        elapsed_time: float,
        rainbow_orbs: list[RainbowOrb] | None = None,
    ) -> None:
        """Minimapa compacto y semitransparente en la esquina inferior izquierda."""
        mm_w = MINIMAP_WIDTH
        mm_h = MINIMAP_HEIGHT
        mm_x = 18
        mm_y = SCREEN_HEIGHT - mm_h - 18

        panel = pygame.Surface((mm_w, mm_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 18, 16, 196), panel.get_rect(), border_radius=8)

        sx = mm_w / float(WORLD_WIDTH)
        sy = mm_h / float(WORLD_HEIGHT)

        # Borde natural del bosque y referencia sutil del claro central
        arena_r = pygame.Rect(
            int(ARENA_LEFT * sx),
            int(ARENA_TOP * sy),
            max(4, int((ARENA_RIGHT - ARENA_LEFT) * sx)),
            max(4, int((ARENA_BOTTOM - ARENA_TOP) * sy)),
        )
        pygame.draw.rect(panel, (18, 34, 26, 155), arena_r, border_radius=4)
        pygame.draw.rect(panel, (46, 82, 66, 195), arena_r, 1, border_radius=4)

        clearing_r = max(4, int(CENTER_CLEARING_RADIUS * min(sx, sy)))
        pygame.draw.circle(panel, (34, 52, 42, 115), (mm_w // 2, mm_h // 2), clearing_r)
        pygame.draw.circle(panel, (62, 92, 78, 110), (mm_w // 2, mm_h // 2), clearing_r, 1)

        # Área visible actual de la cámara
        vis = camera.visible_world_rect()
        vis_r = pygame.Rect(
            int(vis.x * sx),
            int(vis.y * sy),
            max(4, int(vis.w * sx)),
            max(4, int(vis.h * sy)),
        )
        pygame.draw.rect(panel, (152, 202, 188, 76), vis_r, 1)

        # Espejos prismáticos orientados según su ángulo
        for pillar in pillars:
            px = pillar.x * sx
            py = pillar.y * sy
            ax, ay = pillar.mirror_axis
            p0 = (int(px - ax * 4.2), int(py - ay * 4.2))
            p1 = (int(px + ax * 4.2), int(py + ay * 4.2))
            pygame.draw.line(panel, (124, 232, 228, 235), p0, p1, 2)

        # Orbes de Power-up en el suelo (punto brillante parpadeante con su color temático)
        if rainbow_orbs:
            blink_on = int(elapsed_time * 8.0) % 2 == 0
            for orb in rainbow_orbs:
                if not orb.alive:
                    continue
                orb_col = orb.current_color(elapsed_time)
                ox = int(orb.x * sx)
                oy = int(orb.y * sy)
                halo_r = 6 if blink_on else 4
                core_r = 4 if blink_on else 3
                pygame.draw.circle(panel, (*orb_col, 105 if blink_on else 65), (ox, oy), halo_r)
                pygame.draw.circle(panel, (*orb_col, 255), (ox, oy), core_r)
                pygame.draw.circle(panel, (255, 255, 255, 245), (ox, oy), 2 if blink_on else 1)

        # Enemigos activos (marca especial para Portador dorado y Saltador tanque)
        for enemy in enemies:
            if not enemy.alive:
                continue
            ex = int(enemy.x * sx)
            ey = int(enemy.y * sy)
            if enemy.behavior == "carrier":
                pulse_r = 4 if int(elapsed_time * 8) % 2 == 0 else 3
                pts = [(ex, ey - pulse_r), (ex + pulse_r, ey), (ex, ey + pulse_r), (ex - pulse_r, ey)]
                pygame.draw.polygon(panel, (255, 224, 72, 255), pts)
                pygame.draw.polygon(panel, (255, 255, 255, 220), pts, 1)
            elif enemy.behavior == "jumper":
                pygame.draw.circle(panel, (255, 102, 112, 245), (ex, ey), 3)
                pygame.draw.circle(panel, (255, 220, 170, 210), (ex, ey), 3, 1)
            elif enemy.behavior == "viral":
                pygame.draw.polygon(panel, (108, 250, 212, 245), [(ex, ey - 3), (ex + 3, ey), (ex, ey + 3), (ex - 3, ey)])
            elif enemy.behavior == "mini_echo":
                col = enemy.rgb.get_color()
                pygame.draw.circle(panel, (*col, 245), (ex, ey), 2)
            elif enemy.purifying or enemy.rgb.active_count() > 0:
                col = COLOR_PURE_WHITE if enemy.purifying else enemy.rgb.get_color()
                pygame.draw.circle(panel, (*col, 240), (ex, ey), 2)
            else:
                pygame.draw.circle(panel, (155, 118, 185, 165), (ex, ey), 2)

        # Jefe Final o Los 3 Tigres
        if boss is not None and boss.alive:
            pulse = 1 if int(elapsed_time * 6) % 2 == 0 else 0
            if boss.in_illusion_phase:
                for tiger in boss.illusion_tigers:
                    tx = int(tiger.x * sx)
                    ty = int(tiger.y * sy)
                    t_col = tiger.display_color if tiger.active_channel is not None else (210, 115, 255)
                    r = 3 + pulse
                    pygame.draw.polygon(panel, (*t_col, 245), [(tx, ty - r), (tx + r, ty), (tx, ty + r), (tx - r, ty)])
            else:
                bx = int(boss.x * sx)
                by = int(boss.y * sy)
                b_col = (255, 88, 155) if boss.enraged else (215, 95, 245)
                r = 4 + pulse
                pygame.draw.polygon(panel, (*b_col, 250), [(bx, by - r), (bx + r, by), (bx, by + r), (bx - r, by)])
                pygame.draw.polygon(panel, (255, 255, 255, 210), [(bx, by - r), (bx + r, by), (bx, by + r), (bx - r, by)], 1)

        # Jugador + dirección de mira
        plx = int(player.x * sx)
        ply = int(player.y * sy)
        aim_x = int(plx + math.cos(player.aim_angle) * 6)
        aim_y = int(ply + math.sin(player.aim_angle) * 6)
        pygame.draw.line(panel, (*player.selected_color, 210), (plx, ply), (aim_x, aim_y), 1)
        pygame.draw.circle(panel, (255, 255, 255, 250), (plx, ply), 3)
        pygame.draw.circle(panel, (*player.selected_color, 255), (plx, ply), 2)

        pygame.draw.rect(panel, (62, 102, 88, 225), panel.get_rect(), 1, border_radius=8)
        surface.blit(panel, (mm_x, mm_y))

    def draw_boss_offscreen_arrows(
        self,
        surface: pygame.Surface,
        boss: Boss | None,
        camera: Camera,
        elapsed_time: float,
    ) -> None:
        """Dibuja una flecha discreta en el borde cuando el Jefe (o un Tigre) está fuera de vista."""
        if boss is None or not boss.alive:
            return

        targets: list[tuple[float, float, tuple[int, int, int]]] = []
        if boss.in_illusion_phase:
            for tiger in boss.illusion_tigers:
                col = tiger.display_color if tiger.active_channel is not None else (215, 115, 255)
                targets.append((tiger.x, tiger.y, col))
        else:
            col = (255, 92, 148) if boss.enraged else (215, 105, 245)
            targets.append((boss.x, boss.y, col))

        view_cx = SCREEN_WIDTH * 0.5
        view_cy = HUD_HEIGHT + (SCREEN_HEIGHT - HUD_HEIGHT) * 0.5
        pad_x = 26.0
        pad_top = HUD_HEIGHT + 24.0
        pad_bottom = SCREEN_HEIGHT - 26.0
        half_w = view_cx - pad_x
        half_h = (pad_bottom - pad_top) * 0.5
        mid_y = (pad_top + pad_bottom) * 0.5
        pulse = 0.75 + 0.25 * math.sin(elapsed_time * 7.5)

        for wx, wy, color in targets:
            sx, sy = camera.world_to_screen(wx, wy)
            # Solo mostrar flecha si está fuera del viewport visible
            if 10 <= sx <= SCREEN_WIDTH - 10 and HUD_HEIGHT + 6 <= sy <= SCREEN_HEIGHT - 10:
                continue

            dx = sx - view_cx
            dy = sy - mid_y
            if abs(dx) < 1e-4 and abs(dy) < 1e-4:
                continue

            scale_x = half_w / abs(dx) if abs(dx) > 1e-4 else 1e9
            scale_y = half_h / abs(dy) if abs(dy) > 1e-4 else 1e9
            t = min(scale_x, scale_y)
            ax = view_cx + dx * t
            ay = mid_y + dy * t
            ang = math.atan2(dy, dx)

            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            size = 11.0 * (0.92 + 0.14 * pulse)
            local = [
                (size * 1.15, 0.0),
                (-size * 0.75, -size * 0.72),
                (-size * 0.35, 0.0),
                (-size * 0.75, size * 0.72),
            ]
            pts = [
                (int(ax + px * cos_a - py * sin_a), int(ay + px * sin_a + py * cos_a))
                for px, py in local
            ]
            pygame.draw.polygon(surface, color, pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, pts, 1)

    def draw_orb_offscreen_indicators(
        self,
        surface: pygame.Surface,
        rainbow_orbs: list[RainbowOrb] | None,
        camera: Camera,
        elapsed_time: float,
    ) -> None:
        """Indicador direccional sutil en el borde cuando un orbe de Power-up está fuera de cámara."""
        if not rainbow_orbs:
            return

        view_cx = SCREEN_WIDTH * 0.5
        pad_x = 26.0
        pad_top = HUD_HEIGHT + 24.0
        pad_bottom = SCREEN_HEIGHT - 26.0
        half_w = view_cx - pad_x
        half_h = (pad_bottom - pad_top) * 0.5
        mid_y = (pad_top + pad_bottom) * 0.5

        for orb in rainbow_orbs:
            if not orb.alive:
                continue
            sx, sy = camera.world_to_screen(orb.x, orb.y)
            # Ocultar automáticamente si el orbe ya está dentro del rectángulo visible de cámara
            if 10 <= sx <= SCREEN_WIDTH - 10 and HUD_HEIGHT + 6 <= sy <= SCREEN_HEIGHT - 10:
                continue

            dx = sx - view_cx
            dy = sy - mid_y
            if abs(dx) < 1e-4 and abs(dy) < 1e-4:
                continue

            scale_x = half_w / abs(dx) if abs(dx) > 1e-4 else 1e9
            scale_y = half_h / abs(dy) if abs(dy) > 1e-4 else 1e9
            t = min(scale_x, scale_y)
            ax = view_cx + dx * t
            ay = mid_y + dy * t
            ang = math.atan2(dy, dx)
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)

            color = orb.current_color(elapsed_time)
            pulse = 0.5 + 0.5 * math.sin(elapsed_time * 9.0 + orb.age * 2.0)

            # Halo suave pulsante alrededor del indicador
            halo_r = int(12 + 3 * pulse)
            halo = pygame.Surface((halo_r * 2 + 4, halo_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*color, int(72 + 48 * pulse)), (halo_r + 2, halo_r + 2), halo_r)
            surface.blit(halo, (int(ax) - halo_r - 2, int(ay) - halo_r - 2))

            # Rombo/flecha sutil apuntando hacia el orbe
            size = 8.5 + 1.8 * pulse
            local = [
                (size * 1.25, 0.0),
                (0.0, -size * 0.68),
                (-size * 0.90, 0.0),
                (0.0, size * 0.68),
            ]
            pts = [
                (int(ax + px * cos_a - py * sin_a), int(ay + px * sin_a + py * cos_a))
                for px, py in local
            ]
            pygame.draw.polygon(surface, color, pts)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, pts, 1)
            pygame.draw.circle(surface, COLOR_PURE_WHITE, (int(ax), int(ay)), 2)

    def draw_start_screen(
        self,
        surface: pygame.Surface,
        selected_index: int,
        elapsed_time: float,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        self._draw_menu_background(surface, elapsed_time)

        # Título con halo prismático sutil
        cx = SCREEN_WIDTH // 2
        title_y = 92
        echo_r = self.font_title.render("Light in the shadow", True, (115, 32, 42))
        echo_b = self.font_title.render("Light in the shadow", True, (34, 62, 130))
        title = self.font_title.render("Light in the shadow", True, COLOR_PURE_WHITE)
        surface.blit(echo_r, echo_r.get_rect(center=(cx - 2, title_y + 1)))
        surface.blit(echo_b, echo_b.get_rect(center=(cx + 2, title_y - 1)))
        surface.blit(title, title.get_rect(center=(cx, title_y)))

        pygame.draw.line(surface, (52, 92, 82), (cx - 142, 134), (cx - 12, 134), 1)
        pygame.draw.line(surface, (52, 92, 82), (cx + 12, 134), (cx + 142, 134), 1)
        pygame.draw.polygon(
            surface,
            (110, 214, 200),
            [(cx, 129), (cx + 6, 134), (cx, 139), (cx - 6, 134)],
        )

        surface.blit(self._rgb_diagram, self._rgb_diagram.get_rect(center=(cx, 240)))

        accents = (CHANNEL_COLORS["r"], (108, 245, 224), CHANNEL_COLORS["g"], CHANNEL_COLORS["b"])
        rects = self.get_main_menu_rects()
        for idx, (label, rect) in enumerate(zip(MAIN_MENU_OPTIONS, rects)):
            self._draw_menu_button(
                surface,
                rect,
                label,
                selected=(idx == selected_index),
                elapsed_time=elapsed_time,
                accent_color=accents[idx % len(accents)],
            )

        hint = self.font_tiny.render(
            "WASD: Mover  ·  Espacio / Shift: Dash  ·  F11: Pantalla completa  ·  Enter o Clic: Elegir",
            True,
            COLOR_TEXT_MUTED,
        )
        surface.blit(hint, hint.get_rect(center=(cx, SCREEN_HEIGHT - 46)))
        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_instructions_screen(
        self,
        surface: pygame.Surface,
        back_hovered: bool,
        elapsed_time: float,
        from_pause: bool = False,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        self._draw_menu_background(surface, elapsed_time)

        title = self.font_title.render("Instrucciones", True, COLOR_PURE_WHITE)
        subtitle = self.font_subtitle.render(
            "Mezcla las tres luces primarias para disipar las sombras del bosque",
            True,
            (156, 194, 182),
        )
        surface.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 62)))
        surface.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 104)))

        card = pygame.Rect(0, 0, 940, 444)
        card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 8)
        card_surf = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        pygame.draw.rect(card_surf, (11, 20, 19, 232), card_surf.get_rect(), border_radius=16)
        pygame.draw.rect(card_surf, (54, 88, 78, 235), card_surf.get_rect(), 1, border_radius=16)
        surface.blit(card_surf, card.topleft)

        # Izquierda: diagrama RGB y reacciones
        left_cx = card.x + 152
        surface.blit(self._rgb_diagram, self._rgb_diagram.get_rect(center=(left_cx, card.y + 114)))

        combos = [
            ("R + G", "Amarillo · Ilumina el bosque", (255, 242, 52)),
            ("R + B", "Magenta · Atrae sombras cercanas", (252, 62, 242)),
            ("G + B", "Cian · Congela por un instante", (48, 242, 255)),
            ("R + G + B", "Blanco · Purifica y libera chispas", COLOR_PURE_WHITE),
        ]
        for i, (pair, result, col) in enumerate(combos):
            cy = card.y + 216 + i * 48
            pygame.draw.circle(surface, col, (card.x + 30, cy + 9), 5)
            pygame.draw.circle(surface, (230, 236, 248), (card.x + 30, cy + 9), 5, 1)
            txt_p = self.font_small.render(pair, True, col)
            txt_r = self.font_tiny.render(result, True, COLOR_TEXT_PRIMARY if i == 3 else COLOR_TEXT_MUTED)
            surface.blit(txt_p, (card.x + 44, cy))
            surface.blit(txt_r, (card.x + 44, cy + 17))

        div_x = card.x + 306
        pygame.draw.line(surface, (42, 68, 60), (div_x, card.y + 26), (div_x, card.bottom - 26), 1)

        # Derecha: reglas actualizadas para las 2 Rondas
        right_x = div_x + 26
        h_rules = self.font_heading.render("Cómo jugar (2 Rondas)", True, COLOR_PURE_WHITE)
        surface.blit(h_rules, (right_x, card.y + 22))

        rules_lines = [
            ("• Rojo empuja, Verde frena y Azul atraviesa y rebota en bordes.", COLOR_TEXT_PRIMARY),
            ("• No repitas un color ya encendido o la sombra se abalanzará hacia ti.", COLOR_DANGER),
            (f"• Ronda 1: alcanza {ROUND1_TARGET_SCORE} pts encadenando bajas con Combo (x1 a x4).", COLOR_VICTORY),
            ("• Eco Viral se divide en 2 Mini-Ecos pre-cargados con 2 colores (¡1 tiro los remata!).", (112, 250, 214)),
            ("• El Portador suelta 3 orbes: Arcoíris, Sobrecarga Prismática (∞ energía) o Pulso Blanco.", (255, 228, 105)),
            ("• Los espejos prismáticos mutan tus rayos y rebotan 1 vez balas enemigas.", (148, 232, 228)),
            ("• Usa Espacio/Shift (Dash) para cruzar charcos y muros. ¡Al pasar a Ronda 2 curas +1 vida!", COLOR_TEXT_MUTED),
        ]
        for i, (line, col) in enumerate(rules_lines):
            txt = self.font_body.render(line, True, col)
            surface.blit(txt, (right_x, card.y + 62 + i * 44))

        back_rect = self.get_back_button_rect()
        back_label = "Volver a la pausa" if from_pause else "Volver al menú"
        self._draw_menu_button(
            surface,
            back_rect,
            back_label,
            selected=back_hovered,
            elapsed_time=elapsed_time,
            accent_color=CHANNEL_COLORS["g"],
        )
        hint_text = "ESC para volver a la partida pausada" if from_pause else "ESC para regresar"
        hint = self.font_tiny.render(hint_text, True, COLOR_TEXT_MUTED)
        surface.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 28)))
        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_controls_screen(
        self,
        surface: pygame.Surface,
        back_hovered: bool,
        elapsed_time: float,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        self._draw_menu_background(surface, elapsed_time)

        title = self.font_title.render("Controles", True, COLOR_PURE_WHITE)
        surface.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 66)))

        card = pygame.Rect(0, 0, 740, 410)
        card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 6)
        card_surf = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        pygame.draw.rect(card_surf, (11, 20, 19, 232), card_surf.get_rect(), border_radius=16)
        pygame.draw.rect(card_surf, (54, 88, 78, 235), card_surf.get_rect(), 1, border_radius=16)
        surface.blit(card_surf, card.topleft)

        controls = [
            ("WASD / Flechas", "Moverse por el bosque"),
            ("Mouse", "Apuntar la linterna direccional"),
            ("Clic Izquierdo", "Disparar un rayo de luz"),
            ("Espacio / Shift", "Dash prismático"),
            ("1/2/3 · Rueda · Clic Der.", "Cambiar entre Rojo, Verde y Azul"),
            ("F11", "Alternar pantalla completa"),
            ("M", "Silenciar o activar el sonido"),
            ("P / ESC", "Pausar o reanudar la partida"),
        ]

        start_y = card.y + 18
        row_h = 46
        for i, (key_txt, desc_txt) in enumerate(controls):
            y = start_y + i * row_h
            badge = pygame.Rect(card.x + 30, y, 224, 32)
            pygame.draw.rect(surface, (18, 32, 30), badge, border_radius=8)
            border_c = (104, 208, 196) if key_txt in ("P / ESC", "M", "F11", "Espacio / Shift") else (62, 102, 90)
            pygame.draw.rect(surface, border_c, badge, 1, border_radius=8)

            k_surf = self.font_small.render(key_txt, True, COLOR_TEXT_PRIMARY)
            d_surf = self.font_body.render(desc_txt, True, COLOR_TEXT_MUTED)
            surface.blit(k_surf, k_surf.get_rect(center=badge.center))
            surface.blit(d_surf, d_surf.get_rect(midleft=(badge.right + 22, badge.centery)))

            if i < len(controls) - 1:
                sep_y = y + row_h - 11
                pygame.draw.line(surface, (30, 50, 44), (card.x + 36, sep_y), (card.right - 36, sep_y), 1)

        back_rect = self.get_back_button_rect()
        self._draw_menu_button(
            surface,
            back_rect,
            "Volver al menú",
            selected=back_hovered,
            elapsed_time=elapsed_time,
            accent_color=CHANNEL_COLORS["b"],
        )
        hint = self.font_tiny.render("ESC para regresar", True, COLOR_TEXT_MUTED)
        surface.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 28)))
        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_pause_screen(
        self,
        surface: pygame.Surface,
        selected_index: int,
        phase_name: str,
        time_remaining: float,
        elapsed_time: float,
        score: int = 0,
        round_num: int = 1,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        """Menú de pausa con atmósfera de bosque nocturno sobre la partida congelada."""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((*NIGHT_TINT_COLOR, 202))
        surface.blit(overlay, (0, 0))
        self._draw_menu_fireflies(surface, elapsed_time, intensity=0.85)

        card = pygame.Rect(0, 0, 420, 388)
        card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        card_surf = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        pygame.draw.rect(card_surf, (11, 20, 19, 242), card_surf.get_rect(), border_radius=16)
        pygame.draw.rect(card_surf, (74, 134, 120, 235), card_surf.get_rect(), 2, border_radius=16)
        surface.blit(card_surf, card.topleft)
        pygame.draw.line(surface, (46, 82, 74), (card.x + 42, card.y + 102), (card.right - 42, card.y + 102), 1)

        heading = self.font_title.render("Pausa", True, COLOR_PURE_WHITE)
        surface.blit(heading, heading.get_rect(center=(card.centerx, card.y + 44)))

        if round_num == 1:
            status_txt = f"Ronda 1 · {score}/{ROUND1_TARGET_SCORE} pts · {format_timer(time_remaining)}"
        else:
            status_txt = f"{phase_name} · {format_timer(time_remaining)}"
        status = self.font_tiny.render(status_txt, True, COLOR_TEXT_MUTED)
        surface.blit(status, status.get_rect(center=(card.centerx, card.y + 84)))

        accents = (
            CHANNEL_COLORS["g"],
            (155, 220, 255),
            CHANNEL_COLORS["b"],
            CHANNEL_COLORS["r"],
        )
        rects = self.get_pause_menu_rects()
        for idx, (label, rect) in enumerate(zip(PAUSE_MENU_OPTIONS, rects)):
            self._draw_menu_button(
                surface,
                rect,
                label,
                selected=(idx == selected_index),
                elapsed_time=elapsed_time,
                accent_color=accents[idx % len(accents)],
            )

        hint = self.font_tiny.render("F11: Pantalla completa  ·  Espacio: Dash  ·  P / ESC: Continuar", True, COLOR_TEXT_MUTED)
        surface.blit(hint, hint.get_rect(center=(card.centerx, card.bottom - 22)))
        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_end_screen(
        self,
        surface: pygame.Surface,
        victory: bool,
        time_remaining: float,
        reason: str,
        phase_name: str,
        purified_count: int,
        player_hp: int,
        elapsed_time: float,
        score: int = 0,
        max_combo_mult: int = 1,
        max_combo_kills: int = 0,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((*NIGHT_TINT_COLOR, 214))
        surface.blit(overlay, (0, 0))
        self._draw_menu_fireflies(surface, elapsed_time, intensity=1.0 if victory else 0.55)

        card_w = 720 if victory else 620
        card_h = 406 if victory else 386
        card = pygame.Rect(0, 0, card_w, card_h)
        card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        accent = COLOR_VICTORY if victory else COLOR_DANGER
        card_surf = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        pygame.draw.rect(card_surf, (11, 20, 19, 244), card_surf.get_rect(), border_radius=16)
        pygame.draw.rect(card_surf, (*accent, 238), card_surf.get_rect(), 2, border_radius=16)
        surface.blit(card_surf, card.topleft)
        pygame.draw.line(surface, (44, 76, 68), (card.x + 42, card.y + 122), (card.right - 42, card.y + 122), 1)

        heading_txt = "¡Victoria!" if victory else "Derrota"
        heading = self.font_title.render(heading_txt, True, accent)
        surface.blit(heading, heading.get_rect(center=(card.centerx, card.y + 52)))

        sub_surf = self.font_body.render(reason, True, COLOR_TEXT_PRIMARY)
        surface.blit(sub_surf, sub_surf.get_rect(center=(card.centerx, card.y + 100)))

        time_used = MAX_GAME_TIME - max(0.0, time_remaining)
        if victory:
            # Columna izquierda: estadísticas detalladas
            left_x = card.x + 44
            stats_rows = [
                ("Tiempo restante", f"{format_timer(time_remaining, show_tenths=True)}  (Duración: {format_timer(time_used, show_tenths=True)})", COLOR_PURE_WHITE),
                ("Puntaje Ronda 1", f"{score} pts", (142, 238, 224)),
                ("Sombras purificadas", f"{purified_count}", COLOR_TEXT_PRIMARY),
                ("Combo máximo", f"x{max_combo_mult}  ({max_combo_kills} bajas en racha)", (255, 224, 108) if max_combo_mult >= 2 else COLOR_TEXT_MUTED),
                ("Vidas restantes", f"{player_hp} / {PLAYER_MAX_HP}", COLOR_VICTORY if player_hp == PLAYER_MAX_HP else COLOR_TEXT_PRIMARY),
            ]
            for i, (k_txt, v_txt, v_col) in enumerate(stats_rows):
                ry = card.y + 146 + i * 32
                k_surf = self.font_small.render(f"{k_txt}:", True, COLOR_TEXT_MUTED)
                v_surf = self.font_body.render(v_txt, True, v_col)
                surface.blit(k_surf, (left_x, ry))
                surface.blit(v_surf, (left_x + 158, ry - 1))

            # Columna derecha: Medallón de Rango Final Arcade (S / A / B / C)
            rank_letter, rank_rating, rank_title = compute_victory_rank(
                player_hp=player_hp,
                time_remaining=time_remaining,
                score=score,
                max_combo_mult=max_combo_mult,
                max_combo_kills=max_combo_kills,
            )
            box = pygame.Rect(card.right - 222, card.y + 138, 178, 178)
            box_surf = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
            if rank_letter == "S":
                rainbow_col = hsv_color((elapsed_time * 0.9) % 1.0, 0.85, 1.0)
                rank_col = (255, 226, 92) if int(elapsed_time * 6) % 2 == 0 else rainbow_col
                border_col = rainbow_col
                glow_col = (255, 214, 78)
                bg_rgba = (30, 24, 14, 225)
            elif rank_letter == "A":
                rank_col = (72, 244, 255)
                border_col = (64, 228, 255)
                glow_col = (48, 215, 255)
                bg_rgba = (12, 28, 34, 225)
            elif rank_letter == "B":
                rank_col = (98, 244, 156)
                border_col = (84, 228, 144)
                glow_col = (72, 212, 132)
                bg_rgba = (12, 28, 22, 225)
            else:
                rank_col = COLOR_PURE_WHITE
                border_col = (185, 198, 212)
                glow_col = (175, 190, 210)
                bg_rgba = (18, 24, 28, 220)

            pygame.draw.rect(box_surf, bg_rgba, box_surf.get_rect(), border_radius=14)
            pygame.draw.rect(box_surf, (*border_col, 240), box_surf.get_rect(), 2, border_radius=14)
            # Halo radial interno detrás de la letra de rango
            pulse = 0.72 + 0.28 * math.sin(elapsed_time * 5.0)
            pygame.draw.circle(box_surf, (*glow_col, int(48 * pulse)), (box.w // 2, box.h // 2 - 2), 56)
            pygame.draw.circle(box_surf, (*border_col, int(92 * pulse)), (box.w // 2, box.h // 2 - 2), 44, 1)
            surface.blit(box_surf, box.topleft)

            hdr = self.font_tiny.render("RANGO FINAL", True, COLOR_TEXT_MUTED)
            surface.blit(hdr, hdr.get_rect(midtop=(box.centerx, box.y + 10)))

            # Letra grande del rango con sombra
            letter_shadow = self.font_rank.render(rank_letter, True, (8, 12, 16))
            letter_surf = self.font_rank.render(rank_letter, True, rank_col)
            surface.blit(letter_shadow, letter_shadow.get_rect(center=(box.centerx + 3, box.centery - 2)))
            surface.blit(letter_surf, letter_surf.get_rect(center=(box.centerx, box.centery - 5)))

            # Título del rango y puntuación compuesta
            rt_surf = self.font_tiny.render(rank_title, True, rank_col)
            rp_surf = self.font_tiny.render(f"Nota: {int(round(rank_rating))}/100", True, COLOR_TEXT_MUTED)
            surface.blit(rt_surf, rt_surf.get_rect(midbottom=(box.centerx, box.bottom - 22)))
            surface.blit(rp_surf, rp_surf.get_rect(midbottom=(box.centerx, box.bottom - 7)))

            # Destellos giratorios alrededor de la insignia en rango S
            if rank_letter == "S":
                for k in range(4):
                    ang = elapsed_time * 2.2 + k * (math.tau / 4.0)
                    sx = int(box.centerx + math.cos(ang) * 62)
                    sy = int(box.centery - 4 + math.sin(ang) * 52)
                    scol = hsv_color((elapsed_time * 1.2 + k * 0.25) % 1.0, 0.9, 1.0)
                    pygame.draw.polygon(surface, scol, [(sx, sy - 4), (sx + 4, sy), (sx, sy + 4), (sx - 4, sy)])
        else:
            stats = [
                f"Tiempo restante:  {format_timer(time_remaining, show_tenths=True)}   ·   Duración:  {format_timer(time_used, show_tenths=True)}",
                f"Ronda alcanzada:  {phase_name}",
                f"Puntaje Ronda 1:  {score} pts   ·   Sombras purificadas:  {purified_count}",
                f"Combo máximo:  x{max_combo_mult}  ({max_combo_kills} bajas en racha)",
                f"Vidas restantes:  {player_hp}/{PLAYER_MAX_HP}",
            ]
            for i, line in enumerate(stats):
                col = (255, 224, 108) if i == 3 and max_combo_mult >= 2 else COLOR_TEXT_MUTED
                s_txt = self.font_body.render(line, True, col)
                surface.blit(s_txt, s_txt.get_rect(center=(card.centerx, card.y + 148 + i * 28)))

        pulse = 0.65 + 0.35 * math.sin(elapsed_time * 4.5)
        prompt_col = (int(200 + 55 * pulse), int(215 + 40 * pulse), 255)
        restart_txt = self.font_heading.render("Pulsa R para jugar de nuevo", True, prompt_col)
        menu_txt = self.font_tiny.render("o ESC para volver al inicio", True, COLOR_TEXT_MUTED)
        surface.blit(restart_txt, restart_txt.get_rect(center=(card.centerx, card.bottom - 52)))
        surface.blit(menu_txt, menu_txt.get_rect(center=(card.centerx, card.bottom - 24)))
        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_tutorial_hud(
        self,
        surface: pygame.Surface,
        player: Player,
        step_number: int,
        total_steps: int,
        step_title: str,
        step_desc: tuple[str, str],
        checklist: list[tuple[str, bool]],
        show_rgb_guide: bool,
        show_complementary_guide: bool,
        show_powerup_legend: bool,
        step_done_timer: float,
        combo_mult: int,
        combo_kills: int,
        elapsed_time: float,
        mouse_pos: tuple[int, int] = (-100, -100),
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        """HUD interactivo del Tutorial: barra superior limpia, panel inferior y navegación."""
        # 1) Barra superior compacta (misma altura que el HUD principal)
        pygame.draw.rect(surface, COLOR_HUD_BG, (0, 0, SCREEN_WIDTH, HUD_HEIGHT))
        pygame.draw.line(surface, COLOR_HUD_BORDER, (0, HUD_HEIGHT - 1), (SCREEN_WIDTH, HUD_HEIGHT - 1), 2)

        # Corazones + etiqueta entrenamiento (izquierda)
        lbl_hp = self.font_tiny.render("ENTRENAMIENTO", True, (112, 242, 224))
        surface.blit(lbl_hp, (18, 8))
        for i in range(player.max_hp):
            draw_heart(surface, 32 + i * 34, 42, 17, filled=(i < player.hp))

        # Indicador de Dash compacto
        dash_rect = pygame.Rect(172, 22, 102, 26)
        pygame.draw.rect(surface, (16, 26, 28), dash_rect, border_radius=7)
        d_col = (128, 240, 232) if player.dash_ready else (62, 86, 98)
        pygame.draw.rect(surface, d_col, dash_rect, 1, border_radius=7)
        d_txt = self.font_tiny.render("DASH · Esp", True, COLOR_TEXT_PRIMARY if player.dash_ready else COLOR_TEXT_MUTED)
        surface.blit(d_txt, d_txt.get_rect(center=dash_rect.center))

        # Centro superior: Paso actual + Combo (útil en Paso 3)
        hdr = self.font_heading.render(f"TUTORIAL  ·  Paso {step_number} / {total_steps}", True, COLOR_PURE_WHITE)
        surface.blit(hdr, hdr.get_rect(center=(SCREEN_WIDTH // 2, 24)))
        if combo_mult >= 2 or combo_kills > 0:
            c_col = (255, 228, 92) if combo_mult >= 2 else (142, 192, 184)
            c_lbl = self.font_tiny.render(f"COMBO x{combo_mult}  ({combo_kills} bajas seguidas)", True, c_col)
            surface.blit(c_lbl, c_lbl.get_rect(center=(SCREEN_WIDTH // 2, 50)))
        else:
            sub_h = self.font_tiny.render(step_title, True, (132, 218, 206))
            surface.blit(sub_h, sub_h.get_rect(center=(SCREEN_WIDTH // 2, 50)))

        # Derecha superior: selector visual de luz activa (1·R, 2·G, 3·B)
        sel_hdr = self.font_tiny.render("LUZ ACTIVA (1/2/3 · Rueda · Clic Der.)", True, COLOR_TEXT_MUTED)
        surface.blit(sel_hdr, sel_hdr.get_rect(topright=(SCREEN_WIDTH - 20, 7)))
        pill_w, pill_h, pill_gap = 68, 30, 8
        start_x = SCREEN_WIDTH - 20 - (pill_w * 3 + pill_gap * 2)
        for idx, ch in enumerate(CHANNEL_ORDER):
            px = start_x + idx * (pill_w + pill_gap)
            rect = pygame.Rect(px, 28, pill_w, pill_h)
            col = CHANNEL_COLORS[ch]
            active = player.selected_channel == ch
            pygame.draw.rect(surface, (20, 28, 34) if active else (12, 17, 22), rect, border_radius=8)
            pygame.draw.rect(surface, col if active else (46, 56, 72), rect, 2 if active else 1, border_radius=8)
            pygame.draw.circle(surface, col, (rect.x + 15, rect.centery), 5)
            t_lbl = self.font_small.render(f"{idx + 1}·{CHANNEL_LABELS[ch]}", True, COLOR_PURE_WHITE if active else COLOR_TEXT_MUTED)
            surface.blit(t_lbl, t_lbl.get_rect(midleft=(rect.x + 25, rect.centery)))

        # 2) Botones discretos de navegación del tutorial (esquina superior derecha bajo el HUD)
        nav_rects = self.get_tutorial_nav_rects()
        nav_specs = (
            ("pause", "ESC · Pausa", (130, 170, 178)),
            ("retry", "R · Reintentar", (255, 204, 96)),
            ("skip", "Siguiente · TAB >", (110, 245, 205)),
        )
        for key, label, accent in nav_specs:
            r = nav_rects[key]
            hovered = r.collidepoint(mouse_pos)
            pill = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
            bg_a = 228 if hovered else 188
            pygame.draw.rect(pill, (14, 24, 24, bg_a), pill.get_rect(), border_radius=8)
            pygame.draw.rect(pill, (*accent, 235 if hovered else 150), pill.get_rect(), 1, border_radius=8)
            surface.blit(pill, r.topleft)
            txt = self.font_tiny.render(label, True, COLOR_PURE_WHITE if hovered else accent)
            surface.blit(txt, txt.get_rect(center=r.center))

        # 3) Panel inferior semitransparente con descripción, checklist vivo y micro-guías
        has_extra = show_rgb_guide or show_powerup_legend
        card_w = 780
        card_h = 122 + len(checklist) * 22 + (30 if has_extra else 0)
        card_h = min(192, card_h)
        card = pygame.Rect(0, 0, card_w, card_h)
        card.midbottom = (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 14)

        panel = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        done_flash = step_done_timer > 0.0
        border_col = COLOR_VICTORY if done_flash else (74, 146, 136)
        pygame.draw.rect(panel, (10, 18, 19, 224), panel.get_rect(), border_radius=14)
        pygame.draw.rect(panel, (*border_col, 238), panel.get_rect(), 2, border_radius=14)
        surface.blit(panel, card.topleft)

        # Cabecera del panel: Título + barra de progreso de 8 segmentos
        title_col = COLOR_VICTORY if done_flash else COLOR_PURE_WHITE
        title_txt = "¡PASO COMPLETADO!" if done_flash else f"Paso {step_number}/{total_steps} — {step_title}"
        t_surf = self.font_heading.render(title_txt, True, title_col)
        surface.blit(t_surf, (card.x + 20, card.y + 11))

        # Barra discreta de 8 segmentos a la derecha
        seg_w, seg_h, seg_gap = 20, 7, 5
        total_prog_w = total_steps * seg_w + (total_steps - 1) * seg_gap
        prog_x = card.right - 20 - total_prog_w
        prog_y = card.y + 19
        for i in range(total_steps):
            sx = prog_x + i * (seg_w + seg_gap)
            if i < step_number - 1 or (i == step_number - 1 and done_flash):
                scol = COLOR_VICTORY
            elif i == step_number - 1:
                scol = (110, 232, 238)
            else:
                scol = (36, 52, 54)
            pygame.draw.rect(surface, scol, (sx, prog_y, seg_w, seg_h), border_radius=3)

        pygame.draw.line(surface, (36, 62, 58), (card.x + 18, card.y + 40), (card.right - 18, card.y + 40), 1)

        # Descripción concisa (máximo 2 líneas)
        y_cursor = card.y + 47
        for line in step_desc:
            d_surf = self.font_small.render(line, True, COLOR_TEXT_PRIMARY)
            surface.blit(d_surf, (card.x + 20, y_cursor))
            y_cursor += 19

        # Checklist en vivo con íconos ✓ en verde
        y_cursor += 4
        for item_text, is_done in checklist:
            box = pygame.Rect(card.x + 22, y_cursor + 1, 15, 15)
            if is_done:
                pygame.draw.rect(surface, (28, 96, 62), box, border_radius=4)
                pygame.draw.rect(surface, COLOR_VICTORY, box, 1, border_radius=4)
                # Marca de verificación ✓
                check_pts = [(box.x + 3, box.y + 8), (box.x + 6, box.y + 11), (box.x + 12, box.y + 4)]
                pygame.draw.lines(surface, COLOR_PURE_WHITE, False, check_pts, 2)
                lbl = self.font_small.render(item_text, True, COLOR_VICTORY)
            else:
                pygame.draw.rect(surface, (18, 28, 32), box, border_radius=4)
                pygame.draw.rect(surface, (96, 134, 132), box, 1, border_radius=4)
                lbl = self.font_small.render(item_text, True, (226, 236, 234))
            surface.blit(lbl, (box.right + 10, y_cursor))
            y_cursor += 21

        # Micro-guía visual de Combinaciones RGB (Pasos 2 y 5)
        if show_rgb_guide:
            y_cursor += 3
            strip_rect = pygame.Rect(card.x + 18, y_cursor, card.w - 36, 24)
            pygame.draw.rect(surface, (16, 28, 30), strip_rect, border_radius=6)
            pygame.draw.rect(surface, (46, 82, 78), strip_rect, 1, border_radius=6)

            if show_complementary_guide:
                entries = (
                    ((255, 242, 52), "Amarillo → falta 3·Azul", CHANNEL_COLORS["b"]),
                    ((48, 242, 255), "Cian → falta 1·Rojo", CHANNEL_COLORS["r"]),
                    ((252, 62, 242), "Magenta → falta 2·Verde", CHANNEL_COLORS["g"]),
                )
                step_x = strip_rect.w // len(entries)
                for i, (src_col, label, need_col) in enumerate(entries):
                    ex = strip_rect.x + 16 + i * step_x
                    cy = strip_rect.centery
                    pygame.draw.circle(surface, src_col, (ex, cy), 5)
                    pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex, cy), 5, 1)
                    txt = self.font_tiny.render(label, True, need_col)
                    surface.blit(txt, txt.get_rect(midleft=(ex + 10, cy)))
            else:
                entries_rgb = (
                    ((255, 242, 52), "R+G = Amarillo"),
                    ((48, 242, 255), "G+B = Cian"),
                    ((252, 62, 242), "R+B = Magenta"),
                    (COLOR_PURE_WHITE, "R+G+B = Blanco (Purifica)"),
                )
                cx_draw = strip_rect.x + 16
                cy = strip_rect.centery
                for res_col, label in entries_rgb:
                    pygame.draw.circle(surface, res_col, (cx_draw, cy), 5)
                    pygame.draw.circle(surface, (220, 230, 240), (cx_draw, cy), 5, 1)
                    txt = self.font_tiny.render(label, True, res_col)
                    tr = txt.get_rect(midleft=(cx_draw + 9, cy))
                    surface.blit(txt, tr)
                    cx_draw = tr.right + 22

        # Micro-leyenda visual de los 3 Power-ups (Paso 7)
        elif show_powerup_legend:
            y_cursor += 3
            strip_rect = pygame.Rect(card.x + 18, y_cursor, card.w - 36, 24)
            pygame.draw.rect(surface, (16, 28, 30), strip_rect, border_radius=6)
            pygame.draw.rect(surface, (76, 98, 72), strip_rect, 1, border_radius=6)
            rb_col = hsv_color((elapsed_time * 0.9) % 1.0, 0.9, 1.0)
            pu_entries = (
                (rb_col, "Arcoíris: prismático + escudo 3s"),
                ((64, 246, 255), "Sobrecarga: ∞ energía + vel."),
                ((255, 236, 130), "Pulso Blanco: onda 2 colores"),
            )
            step_x = strip_rect.w // len(pu_entries)
            for i, (pcol, label) in enumerate(pu_entries):
                ex = strip_rect.x + 16 + i * step_x
                cy = strip_rect.centery
                pygame.draw.circle(surface, pcol, (ex, cy), 5)
                pygame.draw.circle(surface, COLOR_PURE_WHITE, (ex, cy), 5, 1)
                txt = self.font_tiny.render(label, True, pcol)
                surface.blit(txt, txt.get_rect(midleft=(ex + 10, cy)))

        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)

    def draw_tutorial_complete_screen(
        self,
        surface: pygame.Surface,
        selected_index: int,
        elapsed_time: float,
        sfx_enabled: bool = True,
        sfx_muted: bool = False,
        sfx_hovered: bool = False,
    ) -> None:
        """Panel final del tutorial con botones JUGAR RONDA 1 y VOLVER AL MENÚ."""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((*NIGHT_TINT_COLOR, 206))
        surface.blit(overlay, (0, 0))
        self._draw_menu_fireflies(surface, elapsed_time, intensity=1.0)

        card = pygame.Rect(0, 0, 560, 320)
        card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        card_surf = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
        pygame.draw.rect(card_surf, (11, 20, 19, 244), card_surf.get_rect(), border_radius=16)
        pygame.draw.rect(card_surf, (*COLOR_VICTORY, 238), card_surf.get_rect(), 2, border_radius=16)
        surface.blit(card_surf, card.topleft)

        heading = self.font_title.render("¡ENTRENAMIENTO COMPLETADO!", True, COLOR_VICTORY)
        # Escalar ligeramente si el título es muy ancho
        if heading.get_width() > card.w - 36:
            heading = self.font_heading.render("¡ENTRENAMIENTO COMPLETADO!", True, COLOR_VICTORY)
        surface.blit(heading, heading.get_rect(center=(card.centerx, card.y + 54)))

        sub1 = self.font_body.render(
            "Ya dominas la mezcla RGB, espejos, enemigos, power-ups y el Jefe Final.",
            True,
            COLOR_TEXT_PRIMARY,
        )
        sub2 = self.font_tiny.render(
            "¿Listo para purificar el bosque y enfrentar al Tigre de Sombras?",
            True,
            COLOR_TEXT_MUTED,
        )
        surface.blit(sub1, sub1.get_rect(center=(card.centerx, card.y + 104)))
        surface.blit(sub2, sub2.get_rect(center=(card.centerx, card.y + 130)))
        pygame.draw.line(surface, (44, 78, 70), (card.x + 42, card.y + 150), (card.right - 42, card.y + 150), 1)

        accents = (COLOR_VICTORY, (140, 210, 245))
        rects = self.get_tutorial_complete_rects()
        for idx, (label, rect) in enumerate(zip(TUTORIAL_COMPLETE_OPTIONS, rects)):
            self._draw_menu_button(
                surface,
                rect,
                label,
                selected=(idx == selected_index),
                elapsed_time=elapsed_time,
                accent_color=accents[idx % len(accents)],
            )

        self.draw_sfx_indicator(surface, sfx_enabled, sfx_muted, hovered=sfx_hovered)
