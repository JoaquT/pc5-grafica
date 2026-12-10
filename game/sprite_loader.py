"""Cargador y caché de sprites pixel art (Mystic Woods) con escalado nítido y tinte nocturno.

Todas las imágenes se cargan, recortan, escalan con `pygame.transform.scale()` (entero, sin
desenfoque) y tiñen con `BLEND_RGB_MULT` una única vez al iniciar para sostener 60 FPS constantes.
Incluye tolerancia total a fallos (`try / except`) para degradar suavemente al render procedural.
"""

from __future__ import annotations

from pathlib import Path
import json
import numpy as np
import pygame

from game.settings import (
    CHARACTER_NIGHT_TINT,
    MYSTIC_WOODS_DIR,
    NIGHT_TINT,
    PIXEL_SCALE,
    compute_additive_color,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# =============================================================================
# HOJAS DE SPRITES PERSONALIZADAS LIMPIAS Y CONSTANTES DE ESCALA EN PANTALLA
# (Ajusta estos valores en píxeles para cambiar el tamaño en juego al instante)
# =============================================================================
CUSTOM_CLEAN_DIR = "assets/sprites/custom_clean"

PLAYER_SPRITE_HEIGHT = 58          # Recomendado: ~52–58 px
SHADOW_GHOST_SPRITE_HEIGHT = 64    # Fantasma común perseguidor (agrandado para máxima legibilidad)
SHADOW_SHOOTER_SPRITE_HEIGHT = 76  # Fantasma tirador / "Voz" (más alto y estilizado)
MINI_ECO_SPRITE_SIZE = 44          # Mini-Eco (agrandado para lectura rápida de sus 2 colores)
ECO_VIRAL_SPRITE_SIZE = 74         # Eco Viral (agrandado manteniendo silueta flotante nítida)
HELL_KNIGHT_SPRITE_HEIGHT = 114    # Hell Knight tanque (presencia imponente)
BOSS_TIGER_SPRITE_SIZE = 154       # Tigre de Sombras (Jefe Final imponente)
ILLUSION_TIGER_SPRITE_SIZE = 112   # Copias de "Los 3 Tigres" (~73% del jefe)

# Color clave exacto del fondo de pasto y tierra en Mystic Woods Free 2.2
_MW_GRASS_KEY = (80, 155, 102)
_MW_DIRT_KEY = (157, 118, 88)

# 8 combinaciones RGB posibles + color de castigo por repetición
RGB_STATE_KEYS: tuple[tuple[bool, bool, bool], ...] = (
    (False, False, False),
    (True, False, False),
    (False, True, False),
    (False, False, True),
    (True, True, False),
    (True, False, True),
    (False, True, True),
    (True, True, True),
)

# Color oscuro para enemigos pixel art sin canales RGB activos (legible sobre el suelo nocturno)
DARK_SHADOW_SPRITE_TINT = (62, 66, 88)
REPEAT_FLASH_SPRITE_TINT = (225, 58, 125)
INTANGIBLE_BOSS_TINT = (156, 78, 245)
INTANGIBLE_BOSS_ALPHA = 148
WRONG_ORDER_BOSS_TINT = (255, 64, 116)
CUSTOM_PLAYER_TINT = (232, 236, 248)


def _scale_nearest(surface: pygame.Surface, scale: int) -> pygame.Surface:
    """Escala pixel art nítido usando exclusivamente factor entero y pygame.transform.scale."""
    s = max(1, int(scale))
    if s == 1:
        return surface.copy()
    w, h = surface.get_size()
    return pygame.transform.scale(surface, (w * s, h * s))


def _apply_tint(surface: pygame.Surface, tint: tuple[int, int, int]) -> pygame.Surface:
    """Devuelve una copia teñida mediante BLEND_RGB_MULT preservando el canal alpha."""
    out = surface.copy()
    out.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return out


def _key_out_color(surface: pygame.Surface, key_rgb: tuple[int, int, int], tol: int = 3) -> pygame.Surface:
    """Convierte a transparente un color de fondo uniforme (ej. pasto o tierra en decor_*)."""
    w, h = surface.get_size()
    out = surface.copy()
    kr, kg, kb = key_rgb
    for y in range(h):
        for x in range(w):
            c = out.get_at((x, y))
            if c.a > 0 and abs(c.r - kr) <= tol and abs(c.g - kg) <= tol and abs(c.b - kb) <= tol:
                out.set_at((x, y), (0, 0, 0, 0))
    return out


def _scale_nearest_size(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Escala pixel art nítido a un tamaño exacto con pygame.transform.scale (nearest)."""
    tw = max(1, int(size[0]))
    th = max(1, int(size[1]))
    if surface.get_size() == (tw, th):
        return surface.copy()
    return pygame.transform.scale(surface, (tw, th))


def _boost_native_readability(
    surface: pygame.Surface,
    gain: float = 1.24,
    lift: float = 14.0,
    gamma: float = 0.86,
) -> pygame.Surface:
    """Realza suavemente brillo y medios tonos del pixel art nativo para destacar en la penumbra nocturna.

    Se ejecuta una sola vez al cargar la hoja (vectorizado con numpy, 0 impacto en FPS) y preserva
    los contornos más oscuros junto con los colores originales (lava, ojos cian, magia violeta).
    """
    rgb = pygame.surfarray.array3d(surface).astype(np.float32)
    alpha = pygame.surfarray.array_alpha(surface)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    # Curva suave: conserva negros de contorno (< 22) y levanta medios tonos y luces
    norm = np.clip(rgb / 255.0, 0.0, 1.0)
    curved = (norm ** gamma) * 255.0 * gain + lift
    outline_mask = (lum < 22.0)[:, :, None]
    boosted = np.where(outline_mask, np.clip(rgb * 1.08 + 4.0, 0.0, 255.0), np.clip(curved, 0.0, 255.0))
    val = boosted.astype(np.uint8)

    out = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    out_rgb = pygame.surfarray.pixels3d(out)
    out_rgb[:, :, :] = val
    del out_rgb
    out_a = pygame.surfarray.pixels_alpha(out)
    out_a[:, :] = alpha
    del out_a
    return out.convert_alpha()


def _to_bright_grayscale(surface: pygame.Surface, boost_dark: bool = False) -> pygame.Surface:
    """Convierte un sprite/hoja a escala de grises de alto contraste (vectorizado con numpy).

    Eleva la luminancia del cuerpo para que tintes G/B/Cian/Amarillo/Blanco brillen con claridad
    incluso sobre sprites originalmente rojo lava (Hell Knight) o índigo oscuro (Tigre / Eco).
    """
    rgb = pygame.surfarray.array3d(surface).astype(np.float32)
    alpha = pygame.surfarray.array_alpha(surface)
    visible = alpha > 0

    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    if boost_dark and np.any(visible):
        # Estiramiento de contraste robusto para sprites oscuros o saturados en un solo canal
        vis_lum = lum[visible]
        hi = float(np.percentile(vis_lum, 95))
        lo = float(np.percentile(vis_lum, 10))
        span = max(24.0, hi - lo)
        norm = np.clip((lum - lo) / span, 0.0, 1.0)
        # Curva gamma < 1 para elevar medios tonos y mantener contornos nítidos
        lifted = np.where(lum < max(22.0, lo * 0.85), np.clip(lum * 0.78, 18.0, 48.0), 92.0 + 163.0 * (norm ** 0.66))
        val = np.clip(lifted, 0.0, 255.0).astype(np.uint8)
    else:
        val = np.where(
            lum < 46.0,
            np.clip(lum * 0.72, 14.0, 255.0),
            np.clip(lum * 1.48 + 46.0, 0.0, 255.0),
        ).astype(np.uint8)

    out = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    out_rgb = pygame.surfarray.pixels3d(out)
    out_rgb[:, :, 0] = val
    out_rgb[:, :, 1] = val
    out_rgb[:, :, 2] = val
    del out_rgb
    out_a = pygame.surfarray.pixels_alpha(out)
    out_a[:, :] = alpha
    del out_a
    return out.convert_alpha()


def _is_unlocked_region(sheet: pygame.Surface, rect: pygame.Rect) -> bool:
    """Verifica que una región de Mystic Woods Free no esté bloqueada con el sello 'Premium Version!'."""
    sw, sh = sheet.get_size()
    if rect.x < 0 or rect.y < 0 or rect.right > sw or rect.bottom > sh:
        return False
    sub = sheet.subsurface(rect)
    # Las regiones desbloqueadas tienen fondo transparente (alpha == 0) en las esquinas
    corners = (
        sub.get_at((0, 0)).a,
        sub.get_at((rect.w - 1, 0)).a,
        sub.get_at((0, rect.h - 1)).a,
        sub.get_at((rect.w - 1, rect.h - 1)).a,
    )
    if sum(1 for a in corners if a == 0) < 2:
        return False
    # Descarta cualquier región que contenga el texto naranja del sello Premium
    for y in range(0, rect.h, 2):
        for x in range(0, rect.w, 2):
            c = sub.get_at((x, y))
            if c.a > 0 and c.r > 180 and c.g > 90 and c.b < 40:
                return False
    return True


def _extract_tight_sprite(
    sheet: pygame.Surface,
    region: tuple[int, int, int, int],
) -> tuple[pygame.Surface, pygame.Rect] | None:
    """Recorta una región verificando transparencia y ajustando a la bounding box exacta."""
    rect = pygame.Rect(*region)
    if not _is_unlocked_region(sheet, rect):
        return None
    sub = sheet.subsurface(rect)
    bb = sub.get_bounding_rect()
    if bb.w <= 0 or bb.h <= 0:
        return None
    abs_rect = pygame.Rect(rect.x + bb.x, rect.y + bb.y, bb.w, bb.h)
    return sheet.subsurface(abs_rect).copy(), abs_rect


class SpriteAssets:
    """Contenedor cacheado de todos los sprites pixel art cargados de Mystic Woods."""

    def __init__(
        self,
        base_dir: Path | None = None,
        pixel_scale: int = PIXEL_SCALE,
        night_tint: tuple[int, int, int] = NIGHT_TINT,
    ) -> None:
        self.base_dir = base_dir if base_dir is not None else (PROJECT_ROOT / MYSTIC_WOODS_DIR)
        self.pixel_scale = max(1, int(pixel_scale))
        self.night_tint = night_tint
        self.tile_size = 16 * self.pixel_scale

        # Metadatos de recorte (útiles para depuración y verificación)
        self.object_bboxes: dict[str, tuple[int, int, int, int]] = {}
        self.player_cell_size: tuple[int, int] = (48, 48)
        self.loaded_files: list[str] = []

        # Entorno (suelo, caminos, decoración, árboles, arbustos)
        self.grass_tile: pygame.Surface | None = None
        self.dirt_tiles: dict[int, pygame.Surface] = {}
        self.dirt_inner_corners: dict[str, pygame.Surface] = {}
        self.grass_decors: list[pygame.Surface] = []
        self.dirt_pebbles: list[pygame.Surface] = []
        self.fence_pieces: list[pygame.Surface] = []
        self.rocks: list[pygame.Surface] = []
        self.stumps: list[pygame.Surface] = []
        self.signs: list[pygame.Surface] = []
        self.bushes: list[pygame.Surface] = []
        # Árboles en 2 capas (tronco inferior + copa superior para transparencia dinámica)
        # Cada entrada: {"full": Surf, "trunk": Surf, "canopy": Surf, "trunk_y_offset": int, "canopy_y_offset": int, "width": int, "height": int}
        self.tree_variants: list[dict[str, object]] = []

        # Partículas de polvo (Dash y aterrizaje de Hell Knight)
        self.dust_frames_dash: list[pygame.Surface] = []
        self.dust_frames_slam: list[pygame.Surface] = []

        # Personajes pixel art (Mystic Woods + hojas personalizadas limpias)
        self.custom_dir = PROJECT_ROOT / CUSTOM_CLEAN_DIR
        self.custom_meta: dict[str, dict[str, object]] = {}
        self.using_custom_player = False

        self.player_anims: dict[str, dict[str, list[pygame.Surface]]] = {}
        self.player_dash_ghosts: dict[str, dict[str, pygame.Surface]] = {}
        # slime_rgb_cache[scale][state_key][direction] -> list[pygame.Surface]
        self.slime_rgb_cache: dict[int, dict[object, dict[str, list[pygame.Surface]]]] = {}

        # Caches pre-generados de las 4 hojas personalizadas (0 impacto en FPS):
        # hell_knight_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.hell_knight_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        # eco_viral_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.eco_viral_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        # eco_viral_split_frames[dir_lr] -> list[pygame.Surface] (animación de ruptura fila 2)
        self.eco_viral_split_frames: dict[str, list[pygame.Surface]] = {}
        # mini_eco_cache[state_key][dir_lr] -> list[pygame.Surface] (fila 3: 4 sombras / 4 colores)
        self.mini_eco_cache: dict[object, dict[str, list[pygame.Surface]]] = {}
        # boss_tiger_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.boss_tiger_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        # illusion_tiger_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.illusion_tiger_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        # shadow_ghost_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.shadow_ghost_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        self.shadow_ghost_death_frames: dict[str, list[pygame.Surface]] = {}
        # shadow_shooter_cache[state_key][row_idx][dir_lr] -> list[pygame.Surface]
        self.shadow_shooter_cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        self.shadow_shooter_death_frames: dict[str, list[pygame.Surface]] = {}

        self._load_all()

    @property
    def has_floor_tiles(self) -> bool:
        return self.grass_tile is not None

    @property
    def has_trees(self) -> bool:
        return len(self.tree_variants) > 0

    @property
    def has_player(self) -> bool:
        return "idle" in self.player_anims and "walk" in self.player_anims

    @property
    def has_custom_player(self) -> bool:
        return self.using_custom_player and "dash" in self.player_anims and "shoot" in self.player_anims

    @property
    def has_slime(self) -> bool:
        return self.pixel_scale in self.slime_rgb_cache

    @property
    def has_hell_knight(self) -> bool:
        return (False, False, False) in self.hell_knight_cache

    @property
    def has_eco_viral(self) -> bool:
        return (False, False, False) in self.eco_viral_cache

    @property
    def has_mini_eco(self) -> bool:
        return (False, False, False) in self.mini_eco_cache

    @property
    def has_boss_tiger(self) -> bool:
        return (False, False, False) in self.boss_tiger_cache

    @property
    def has_illusion_tiger(self) -> bool:
        return (False, False, False) in self.illusion_tiger_cache

    @property
    def has_shadow_ghost(self) -> bool:
        return (False, False, False) in self.shadow_ghost_cache

    @property
    def has_shadow_shooter(self) -> bool:
        return (False, False, False) in self.shadow_shooter_cache

    @property
    def has_dust(self) -> bool:
        return len(self.dust_frames_dash) > 0

    def _load_image(self, rel_path: str) -> pygame.Surface | None:
        path = self.base_dir / rel_path
        if not path.is_file():
            return None
        try:
            surf = pygame.image.load(str(path)).convert_alpha()
            self.loaded_files.append(rel_path)
            return surf
        except (pygame.error, OSError):
            return None

    def _prep_world_sprite(
        self,
        raw: pygame.Surface,
        scale: int | None = None,
        tint: tuple[int, int, int] | None = None,
    ) -> pygame.Surface:
        sc = self.pixel_scale if scale is None else scale
        tn = self.night_tint if tint is None else tint
        scaled = _scale_nearest(raw, sc)
        return _apply_tint(scaled, tn)

    def _load_all(self) -> None:
        if self.base_dir.is_dir():
            self._load_floor_and_decor()
            self._load_objects()
            self._load_dust()
            self._load_player()
            self._load_slime()
        # Cargar las hojas personalizadas limpias (con tolerancia a fallos sobre Mystic Woods)
        self._load_custom_metadata()
        self._load_custom_player()
        self._load_custom_hell_knight()
        self._load_custom_eco_viral()
        self._load_custom_mini_eco()
        self._load_custom_boss_tiger()
        self._load_custom_shadow_ghost()
        self._load_custom_shadow_shooter()

    def _load_floor_and_decor(self) -> None:
        # 1. Pasto base (16x16 -> 48x48)
        grass_raw = self._load_image("tilesets/grass.png")
        if grass_raw is not None:
            self.grass_tile = self._prep_world_sprite(grass_raw).convert()

        # 2. Caminos y claros de tierra (top 96x64 desbloqueado de plains.png)
        plains_raw = self._load_image("tilesets/plains.png")
        if plains_raw is not None and plains_raw.get_width() >= 96 and plains_raw.get_height() >= 64:
            # Mapa bitmask cardinal 4-bits: N=1, E=2, S=4, W=8 (vecino también es tierra)
            mask_to_cell: dict[int, tuple[int, int]] = {
                0: (0, 3),   # Aislado
                1: (0, 2),   # Solo N
                4: (0, 0),   # Solo S
                5: (0, 1),   # N | S (vertical)
                2: (1, 3),   # Solo E
                8: (3, 3),   # Solo W
                10: (2, 3),  # E | W (horizontal)
                6: (1, 0),   # S | E (esquina superior izquierda)
                14: (2, 0),  # S | E | W (borde superior)
                12: (3, 0),  # S | W (esquina superior derecha)
                7: (1, 1),   # N | S | E (borde izquierdo)
                15: (2, 1),  # N | E | S | W (tierra central sólida)
                13: (3, 1),  # N | S | W (borde derecho)
                3: (1, 2),   # N | E (esquina inferior izquierda)
                11: (2, 2),  # N | E | W (borde inferior)
                9: (3, 2),   # N | W (esquina inferior derecha)
            }
            for mask, (cx, cy) in mask_to_cell.items():
                tile = plains_raw.subsurface(pygame.Rect(cx * 16, cy * 16, 16, 16)).copy()
                self.dirt_tiles[mask] = self._prep_world_sprite(tile).convert()

            # Esquinas interiores (cuando las 4 cardinales son tierra pero una diagonal es pasto)
            inner_cells = {
                "se": (4, 0),
                "sw": (5, 0),
                "ne": (4, 1),
                "nw": (5, 1),
            }
            for key, (cx, cy) in inner_cells.items():
                tile = plains_raw.subsurface(pygame.Rect(cx * 16, cy * 16, 16, 16)).copy()
                self.dirt_inner_corners[key] = self._prep_world_sprite(tile).convert()

        # 3. Decoración de pasto y piedritas (solo filas desbloqueadas de decor_16x16 y decor_8x8)
        d16 = self._load_image("tilesets/decor_16x16.png")
        if d16 is not None and d16.get_width() >= 64 and d16.get_height() >= 80:
            # Fila 0 (y=0): 4 mechones/hojas sobre fondo verde de pasto
            for col in range(4):
                sub = d16.subsurface(pygame.Rect(col * 16, 0, 16, 16)).copy()
                clean = _key_out_color(sub, _MW_GRASS_KEY)
                self.grass_decors.append(self._prep_world_sprite(clean))
            # Fila 4 (y=64): 4 grupos de piedritas ya sobre fondo transparente
            for col in range(4):
                sub = d16.subsurface(pygame.Rect(col * 16, 64, 16, 16)).copy()
                self.dirt_pebbles.append(self._prep_world_sprite(sub))

        d8 = self._load_image("tilesets/decor_8x8.png")
        if d8 is not None and d8.get_width() >= 32 and d8.get_height() >= 32:
            # Fila 1 (y=8): 4 pequeños mechones sobre fondo verde de pasto
            for col in range(4):
                sub = d8.subsurface(pygame.Rect(col * 8, 8, 8, 8)).copy()
                clean = _key_out_color(sub, _MW_GRASS_KEY)
                self.grass_decors.append(self._prep_world_sprite(clean))
            # Fila 3 (y=24): 4 pequeñas piedritas sobre fondo tierra
            for col in range(4):
                sub = d8.subsurface(pygame.Rect(col * 8, 24, 8, 8)).copy()
                clean = _key_out_color(sub, _MW_DIRT_KEY)
                self.dirt_pebbles.append(self._prep_world_sprite(clean))

        # 4. Fragmentos decorativos de cercas de madera (fences.png 64x64, totalmente desbloqueada)
        fences = self._load_image("tilesets/fences.png")
        if fences is not None and fences.get_width() >= 64 and fences.get_height() >= 64:
            # Poste suelto (0, 48, 16, 16), tramo horizontal de 2 postes (16, 48, 32, 16) y de 3 postes (16, 48, 48, 16)
            fence_rects = (
                (0, 48, 16, 16),
                (16, 48, 32, 16),
                (16, 48, 48, 16),
                (0, 0, 16, 32),
            )
            for fx, fy, fw, fh in fence_rects:
                piece = fences.subsurface(pygame.Rect(fx, fy, fw, fh)).copy()
                self.fence_pieces.append(self._prep_world_sprite(piece))

    def _load_objects(self) -> None:
        sheet = self._load_image("objects/objects.png")
        if sheet is None:
            return

        # Regiones desbloqueadas y verificadas por transparencia en Mystic Woods Free 2.2
        candidates = {
            "sign": (0, 0, 16, 16),
            "rock": (0, 16, 16, 16),
            "big_tree": (0, 80, 48, 64),
            "bush": (96, 112, 32, 32),
            "tall_tree": (128, 96, 32, 48),
            "stump": (160, 112, 32, 32),
        }

        extracted: dict[str, pygame.Surface] = {}
        for name, region in candidates.items():
            res = _extract_tight_sprite(sheet, region)
            if res is not None:
                surf, bbox = res
                extracted[name] = surf
                self.object_bboxes[name] = (bbox.x, bbox.y, bbox.w, bbox.h)

        # Tinte ligeramente más claro para objetos verticales (árboles/rocas) para leer volumen en penumbra
        obj_tint = (
            min(255, self.night_tint[0] + 12),
            min(255, self.night_tint[1] + 14),
            min(255, self.night_tint[2] + 12),
        )

        if "rock" in extracted:
            self.rocks.append(self._prep_world_sprite(extracted["rock"], tint=obj_tint))
        if "stump" in extracted:
            self.stumps.append(self._prep_world_sprite(extracted["stump"], tint=obj_tint))
        if "sign" in extracted:
            self.signs.append(self._prep_world_sprite(extracted["sign"], tint=obj_tint))
        if "bush" in extracted:
            bush_surf = self._prep_world_sprite(extracted["bush"], tint=obj_tint)
            self.bushes.append(bush_surf)
            self.bushes.append(pygame.transform.flip(bush_surf, True, False))

        # Árboles en 2 capas (tronco inferior + copa superior con transparencia dinámica)
        # big_tree (45x64): follaje termina en y=45, tronco+sombra en y=44..64
        # tall_tree (23x42): follaje termina en y=35, tronco+sombra en y=34..42
        tree_specs = (
            ("big_tree", 45, 55, 22),
            ("tall_tree", 35, 38, 12),
        )
        for key, split_y, anchor_y, trunk_r_px in tree_specs:
            raw = extracted.get(key)
            if raw is None:
                continue
            rw, rh = raw.get_size()
            sy = max(4, min(rh - 4, split_y))
            canopy_raw = raw.subsurface(pygame.Rect(0, 0, rw, min(rh, sy + 1))).copy()
            trunk_raw = raw.subsurface(pygame.Rect(0, max(0, sy - 1), rw, rh - max(0, sy - 1))).copy()

            full_s = self._prep_world_sprite(raw, tint=obj_tint)
            canopy_s = self._prep_world_sprite(canopy_raw, tint=obj_tint)
            trunk_s = self._prep_world_sprite(trunk_raw, tint=obj_tint)

            variant = {
                "name": key,
                "full": full_s,
                "canopy": canopy_s,
                "trunk": trunk_s,
                "width": full_s.get_width(),
                "height": full_s.get_height(),
                "anchor_y": anchor_y * self.pixel_scale,
                "trunk_top": max(0, sy - 1) * self.pixel_scale,
                "trunk_radius": float(trunk_r_px * self.pixel_scale * 0.42),
                "canopy_radius": float(full_s.get_width() * 0.48),
            }
            self.tree_variants.append(variant)
            # Variante espejada horizontalmente para romper repetición visual en el bosque
            self.tree_variants.append(
                {
                    **variant,
                    "name": f"{key}_flip",
                    "full": pygame.transform.flip(full_s, True, False),
                    "canopy": pygame.transform.flip(canopy_s, True, False),
                    "trunk": pygame.transform.flip(trunk_s, True, False),
                }
            )

    def _load_dust(self) -> None:
        sheet = self._load_image("particles/dust_particles_01.png")
        if sheet is None:
            return
        w, h = sheet.get_size()
        cw = 12
        count = w // cw
        dash_tint = (176, 198, 226)
        slam_tint = (224, 174, 168)
        for col in range(count):
            sub = sheet.subsurface(pygame.Rect(col * cw, 0, cw, h)).copy()
            bb = sub.get_bounding_rect()
            if bb.w <= 0 or bb.h <= 0:
                continue
            scaled = _scale_nearest(sub, self.pixel_scale)
            self.dust_frames_dash.append(_apply_tint(scaled, dash_tint))
            self.dust_frames_slam.append(_apply_tint(scaled, slam_tint))

    def _load_player(self) -> None:
        sheet = self._load_image("characters/player.png")
        if sheet is None:
            return
        cw, ch = 48, 48
        if sheet.get_width() < cw * 6 or sheet.get_height() < ch * 6:
            return

        # Recortamos una caja común generosa (24x28 alrededor del personaje dentro del 48x48)
        # En player.png, idle/walk viven en x=17..32, y=20..43 -> crop (12, 16, 24, 28)
        crop_x, crop_y, crop_w, crop_h = 12, 16, 24, 28
        self.player_cell_size = (cw, ch)

        def _extract_row(row_idx: int, n_frames: int) -> list[pygame.Surface]:
            frames: list[pygame.Surface] = []
            for col in range(n_frames):
                cell = sheet.subsurface(pygame.Rect(col * cw + crop_x, row_idx * ch + crop_y, crop_w, crop_h)).copy()
                scaled = _scale_nearest(cell, self.pixel_scale)
                frames.append(_apply_tint(scaled, CHARACTER_NIGHT_TINT))
            return frames

        idle_down = _extract_row(0, 6)
        idle_right = _extract_row(1, 6)
        idle_up = _extract_row(2, 6)
        idle_left = [pygame.transform.flip(f, True, False) for f in idle_right]

        walk_down = _extract_row(3, 6)
        walk_right = _extract_row(4, 6)
        walk_up = _extract_row(5, 6)
        walk_left = [pygame.transform.flip(f, True, False) for f in walk_right]

        self.player_anims = {
            "idle": {"down": idle_down, "right": idle_right, "left": idle_left, "up": idle_up},
            "walk": {"down": walk_down, "right": walk_right, "left": walk_left, "up": walk_up},
        }

        # Pre-renderizar siluetas de estela del Dash en R, G, B por dirección (cero fill por frame)
        channel_tints = {
            "r": (255, 80, 80),
            "g": (72, 245, 128),
            "b": (88, 162, 255),
        }
        for direction, frames in self.player_anims["walk"].items():
            # Frame de zancada dinámica (índice 1) convertido a gris luminoso y teñido R/G/B
            base_gray = _to_bright_grayscale(frames[1])
            self.player_dash_ghosts[direction] = {
                ch_key: _apply_tint(base_gray, col)
                for ch_key, col in channel_tints.items()
            }

    def _load_slime(self) -> None:
        sheet = self._load_image("characters/slime.png")
        if sheet is None:
            return
        cw, ch = 32, 32
        if sheet.get_width() < cw * 6 or sheet.get_height() < ch * 6:
            return

        # Filas 3..5 = move (6 frames: down, right, up), caja ajustada (4, 4, 24, 22)
        crop_x, crop_y, crop_w, crop_h = 4, 4, 24, 22
        raw_gray_by_dir: dict[str, list[pygame.Surface]] = {}
        row_map = (("down", 3), ("right", 4), ("up", 5))
        for dir_name, row_idx in row_map:
            grays: list[pygame.Surface] = []
            for col in range(6):
                cell = sheet.subsurface(pygame.Rect(col * cw + crop_x, row_idx * ch + crop_y, crop_w, crop_h)).copy()
                grays.append(_to_bright_grayscale(cell))
            raw_gray_by_dir[dir_name] = grays
        raw_gray_by_dir["left"] = [pygame.transform.flip(f, True, False) for f in raw_gray_by_dir["right"]]

        # Pre-cachear todas las combinaciones RGB + dark_flash en escala normal (PIXEL_SCALE) y mini (PIXEL_SCALE-1)
        scales = sorted({self.pixel_scale, max(1, self.pixel_scale - 1)})
        for sc in scales:
            by_state: dict[object, dict[str, list[pygame.Surface]]] = {}
            scaled_gray: dict[str, list[pygame.Surface]] = {
                d: [_scale_nearest(f, sc) for f in flist]
                for d, flist in raw_gray_by_dir.items()
            }
            for rgb_key in RGB_STATE_KEYS:
                r_on, g_on, b_on = rgb_key
                tint = (
                    DARK_SHADOW_SPRITE_TINT
                    if not (r_on or g_on or b_on)
                    else compute_additive_color(r_on, g_on, b_on)
                )
                by_state[rgb_key] = {
                    d: [_apply_tint(f, tint) for f in flist]
                    for d, flist in scaled_gray.items()
                }
            by_state["dark_flash"] = {
                d: [_apply_tint(f, REPEAT_FLASH_SPRITE_TINT) for f in flist]
                for d, flist in scaled_gray.items()
            }
            self.slime_rgb_cache[sc] = by_state

    def _load_custom_metadata(self) -> None:
        meta_path = self.custom_dir / "metadata.json"
        if not meta_path.is_file():
            return
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            sheets = data.get("sheets")
            if isinstance(sheets, dict):
                self.custom_meta = sheets
        except (OSError, ValueError, TypeError):
            self.custom_meta = {}

    def _load_custom_image(self, filename: str) -> pygame.Surface | None:
        path = self.custom_dir / filename
        if not path.is_file():
            return None
        try:
            surf = pygame.image.load(str(path)).convert_alpha()
            self.loaded_files.append(f"{CUSTOM_CLEAN_DIR}/{filename}")
            return surf
        except (pygame.error, OSError):
            return None

    def _slice_custom_grid(
        self,
        sheet: pygame.Surface,
        rows: int,
        cols: int,
        cell_w: int,
        cell_h: int,
        target_scale: float = 1.0,
    ) -> list[list[pygame.Surface]]:
        sw, sh = sheet.get_size()
        if cell_w <= 0 or cell_h <= 0 or sw < cols * cell_w or sh < rows * cell_h:
            return []
        need_scale = abs(target_scale - 1.0) > 0.015
        out_w = max(1, int(round(cell_w * target_scale)))
        out_h = max(1, int(round(cell_h * target_scale)))
        grid: list[list[pygame.Surface]] = []
        for r in range(rows):
            row_frames: list[pygame.Surface] = []
            for c in range(cols):
                frame = sheet.subsurface(pygame.Rect(c * cell_w, r * cell_h, cell_w, cell_h)).copy()
                if need_scale:
                    frame = _scale_nearest_size(frame, (out_w, out_h))
                row_frames.append(frame)
            grid.append(row_frames)
        return grid

    def _sheet_scale_ratio(self, key: str, target_px: int, fallback_canonical: int) -> tuple[int, int, int, int, float]:
        info = self.custom_meta.get(key, {})
        rows = int(info.get("rows", 4))
        cols = int(info.get("cols", 4))
        cell_w = int(info.get("cell_w", 0))
        cell_h = int(info.get("cell_h", 0))
        canon = int(info.get("canonical_body_px", fallback_canonical))
        scale = float(target_px) / float(max(1, canon))
        return rows, cols, cell_w, cell_h, scale

    def _build_rgb_row_cache(
        self,
        native_rows: list[list[pygame.Surface]],
        gray_rows: list[list[pygame.Surface]],
        extra_tints: dict[str, tuple[int, int, int]] | None = None,
        intangible_alpha: int | None = None,
    ) -> dict[object, dict[int, dict[str, list[pygame.Surface]]]]:
        """Pre-genera todas las combinaciones RGB + variantes especiales (izq/der) una sola vez."""
        cache: dict[object, dict[int, dict[str, list[pygame.Surface]]]] = {}
        n_rows = len(native_rows)

        # Estado sin color RGB activo: conserva el pixel art original (con ligero balance nocturno)
        native_by_row: dict[int, dict[str, list[pygame.Surface]]] = {}
        for r in range(n_rows):
            right_list = native_rows[r]
            left_list = [pygame.transform.flip(f, True, False) for f in right_list]
            native_by_row[r] = {"right": right_list, "left": left_list}
        cache[(False, False, False)] = native_by_row

        # Pre-espejar la base en escala de grises de alto contraste una vez
        gray_lr: dict[int, dict[str, list[pygame.Surface]]] = {}
        for r in range(n_rows):
            g_right = gray_rows[r]
            g_left = [pygame.transform.flip(f, True, False) for f in g_right]
            gray_lr[r] = {"right": g_right, "left": g_left}

        # Combinaciones RGB activas (R, G, B, Amarillo, Cian, Magenta, Blanco)
        for rgb_key in RGB_STATE_KEYS:
            if rgb_key == (False, False, False):
                continue
            r_on, g_on, b_on = rgb_key
            tint = compute_additive_color(r_on, g_on, b_on)
            by_row: dict[int, dict[str, list[pygame.Surface]]] = {}
            for r in range(n_rows):
                by_row[r] = {
                    "right": [_apply_tint(f, tint) for f in gray_lr[r]["right"]],
                    "left": [_apply_tint(f, tint) for f in gray_lr[r]["left"]],
                }
            cache[rgb_key] = by_row

        # Variantes especiales (castigo por repetición, destello blanco, intangible, etc.)
        if extra_tints:
            for state_name, tint in extra_tints.items():
                by_row = {}
                for r in range(n_rows):
                    r_frames = [_apply_tint(f, tint) for f in gray_lr[r]["right"]]
                    l_frames = [_apply_tint(f, tint) for f in gray_lr[r]["left"]]
                    if state_name == "intangible" and intangible_alpha is not None:
                        for surf in r_frames:
                            surf.set_alpha(intangible_alpha)
                        for surf in l_frames:
                            surf.set_alpha(intangible_alpha)
                    by_row[r] = {"right": r_frames, "left": l_frames}
                cache[state_name] = by_row

        return cache

    def _load_custom_player(self) -> None:
        sheet = self._load_custom_image("player.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("player", PLAYER_SPRITE_HEIGHT, 56)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        grid = self._slice_custom_grid(sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(grid) < 4:
            return

        row_keys = ("idle", "walk", "dash", "shoot")
        anims: dict[str, dict[str, list[pygame.Surface]]] = {}
        for r_idx, anim_name in enumerate(row_keys):
            right_frames = [_apply_tint(f, CUSTOM_PLAYER_TINT) for f in grid[r_idx]]
            left_frames = [pygame.transform.flip(f, True, False) for f in right_frames]
            anims[anim_name] = {
                "right": right_frames,
                "left": left_frames,
                "down": right_frames,
                "up": right_frames,
            }

        self.player_anims = anims
        self.player_cell_size = right_frames[0].get_size()
        self.using_custom_player = True

        # Estelas translúcidas R/G/B del Dash usando el frame dinámico de la fila 2 (dash)
        channel_tints = {
            "r": (255, 80, 80),
            "g": (72, 245, 128),
            "b": (88, 162, 255),
        }
        self.player_dash_ghosts = {}
        for direction in ("right", "left"):
            dash_frame = anims["dash"][direction][min(1, len(anims["dash"][direction]) - 1)]
            base_gray = _to_bright_grayscale(dash_frame, boost_dark=True)
            self.player_dash_ghosts[direction] = {
                ch_key: _apply_tint(base_gray, col)
                for ch_key, col in channel_tints.items()
            }
        self.player_dash_ghosts["down"] = self.player_dash_ghosts["right"]
        self.player_dash_ghosts["up"] = self.player_dash_ghosts["right"]

    def _load_custom_hell_knight(self) -> None:
        sheet = self._load_custom_image("hell_knight.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("hell_knight", HELL_KNIGHT_SPRITE_HEIGHT, 92)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.22, lift=12.0, gamma=0.88)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)
        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(native_grid) < 4:
            return
        self.hell_knight_cache = self._build_rgb_row_cache(
            native_grid,
            gray_grid,
            extra_tints={
                "dark_flash": REPEAT_FLASH_SPRITE_TINT,
                "white_flash": (255, 255, 255),
            },
        )

    def _load_custom_eco_viral(self) -> None:
        sheet = self._load_custom_image("eco_viral.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("eco_viral", ECO_VIRAL_SPRITE_SIZE, 60)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.24, lift=16.0, gamma=0.84)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)
        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(native_grid) < 3:
            return
        self.eco_viral_cache = self._build_rgb_row_cache(
            native_grid,
            gray_grid,
            extra_tints={
                "dark_flash": REPEAT_FLASH_SPRITE_TINT,
                "white_flash": (255, 255, 255),
            },
        )
        # Frames de ruptura/división (fila 2) listos para reproducir al nacer los 2 Mini-Ecos
        split_right = native_grid[2]
        split_left = [pygame.transform.flip(f, True, False) for f in split_right]
        self.eco_viral_split_frames = {"right": split_right, "left": split_left}

    def _load_custom_mini_eco(self) -> None:
        sheet = self._load_custom_image("mini_eco.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("mini_eco", MINI_ECO_SPRITE_SIZE, 34)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.28, lift=18.0, gamma=0.82)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)
        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if not native_grid or len(native_grid[0]) < 8:
            return

        # 0..3: 4 sombras pequeñas animadas (estado sin canales RGB)
        shadow_right = native_grid[0][:4]
        shadow_left = [pygame.transform.flip(f, True, False) for f in shadow_right]

        # 4..7: 4 Mini-Ecos brillantes en escala de grises de alto contraste para teñido RGB nítido
        colored_gray_right = gray_grid[0][4:8]
        colored_gray_left = [pygame.transform.flip(f, True, False) for f in colored_gray_right]

        cache: dict[object, dict[str, list[pygame.Surface]]] = {
            (False, False, False): {"right": shadow_right, "left": shadow_left},
        }
        for rgb_key in RGB_STATE_KEYS:
            if rgb_key == (False, False, False):
                continue
            r_on, g_on, b_on = rgb_key
            tint = compute_additive_color(r_on, g_on, b_on)
            cache[rgb_key] = {
                "right": [_apply_tint(f, tint) for f in colored_gray_right],
                "left": [_apply_tint(f, tint) for f in colored_gray_left],
            }
        cache["dark_flash"] = {
            "right": [_apply_tint(f, REPEAT_FLASH_SPRITE_TINT) for f in colored_gray_right],
            "left": [_apply_tint(f, REPEAT_FLASH_SPRITE_TINT) for f in colored_gray_left],
        }
        self.mini_eco_cache = cache

    def _load_custom_boss_tiger(self) -> None:
        sheet = self._load_custom_image("boss_tiger.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("boss_tiger", BOSS_TIGER_SPRITE_SIZE, 126)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.34, lift=18.0, gamma=0.80)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)

        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(native_grid) < 4:
            return

        self.boss_tiger_cache = self._build_rgb_row_cache(
            native_grid,
            gray_grid,
            extra_tints={
                "white_flash": (255, 255, 255),
                "wrong_flash": WRONG_ORDER_BOSS_TINT,
                "intangible": INTANGIBLE_BOSS_TINT,
                "death_r": (255, 76, 76),
                "death_g": (68, 245, 118),
                "death_b": (82, 152, 255),
            },
            intangible_alpha=INTANGIBLE_BOSS_ALPHA,
        )

        # Pre-cachear copias a menor escala para la fase "Los 3 Tigres" (solo filas 0..2 necesarias)
        _, _, _, _, ill_scale = self._sheet_scale_ratio("boss_tiger", ILLUSION_TIGER_SPRITE_SIZE, 126)
        ill_native = self._slice_custom_grid(bright_native, 3, cols, cell_w, cell_h, target_scale=ill_scale)
        ill_gray = self._slice_custom_grid(gray_sheet, 3, cols, cell_w, cell_h, target_scale=ill_scale)
        if len(ill_native) >= 3:
            self.illusion_tiger_cache = self._build_rgb_row_cache(
                ill_native,
                ill_gray,
                extra_tints={"white_flash": (255, 255, 255)},
            )

    def _load_custom_shadow_ghost(self) -> None:
        sheet = self._load_custom_image("shadow_ghost.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("shadow_ghost", SHADOW_GHOST_SPRITE_HEIGHT, 50)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.34, lift=20.0, gamma=0.80)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)
        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(native_grid) < 4 or len(native_grid[3]) < 4:
            return
        self.shadow_ghost_cache = self._build_rgb_row_cache(
            native_grid,
            gray_grid,
            extra_tints={
                "dark_flash": REPEAT_FLASH_SPRITE_TINT,
                "white_flash": (255, 255, 255),
            },
        )
        # Frames 1..3 de la fila 3 para la disolución en humo oscuro al ser purificado
        death_right = native_grid[3][1:4]
        death_left = [pygame.transform.flip(f, True, False) for f in death_right]
        self.shadow_ghost_death_frames = {"right": death_right, "left": death_left}

    def _load_custom_shadow_shooter(self) -> None:
        sheet = self._load_custom_image("shadow_shooter.png")
        if sheet is None:
            return
        rows, cols, cell_w, cell_h, scale = self._sheet_scale_ratio("shadow_shooter", SHADOW_SHOOTER_SPRITE_HEIGHT, 60)
        if cell_w <= 0 or cell_h <= 0:
            cell_w = sheet.get_width() // max(1, cols)
            cell_h = sheet.get_height() // max(1, rows)
        bright_native = _boost_native_readability(sheet, gain=1.32, lift=18.0, gamma=0.82)
        gray_sheet = _to_bright_grayscale(sheet, boost_dark=True)
        native_grid = self._slice_custom_grid(bright_native, rows, cols, cell_w, cell_h, target_scale=scale)
        gray_grid = self._slice_custom_grid(gray_sheet, rows, cols, cell_w, cell_h, target_scale=scale)
        if len(native_grid) < 4 or len(native_grid[3]) < 4:
            return
        self.shadow_shooter_cache = self._build_rgb_row_cache(
            native_grid,
            gray_grid,
            extra_tints={
                "dark_flash": REPEAT_FLASH_SPRITE_TINT,
                "white_flash": (255, 255, 255),
            },
        )
        # Frames 1..3 de la fila 3 para la dispersión en humo arcano al morir
        death_right = native_grid[3][1:4]
        death_left = [pygame.transform.flip(f, True, False) for f in death_right]
        self.shadow_shooter_death_frames = {"right": death_right, "left": death_left}

    def get_shadow_ghost_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.shadow_ghost_cache.get(state_key) or self.shadow_ghost_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_shadow_ghost_death_frames(self, facing_right: bool) -> list[pygame.Surface]:
        return self.shadow_ghost_death_frames.get("right" if facing_right else "left", [])

    def get_shadow_shooter_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.shadow_shooter_cache.get(state_key) or self.shadow_shooter_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_shadow_shooter_death_frames(self, facing_right: bool) -> list[pygame.Surface]:
        return self.shadow_shooter_death_frames.get("right" if facing_right else "left", [])

    def get_hell_knight_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.hell_knight_cache.get(state_key) or self.hell_knight_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_eco_viral_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.eco_viral_cache.get(state_key) or self.eco_viral_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_eco_viral_split_frames(self, facing_right: bool) -> list[pygame.Surface]:
        return self.eco_viral_split_frames.get("right" if facing_right else "left", [])

    def get_mini_eco_frame(
        self,
        state_key: object,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_dir = self.mini_eco_cache.get(state_key) or self.mini_eco_cache.get((False, False, False))
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_boss_tiger_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.boss_tiger_cache.get(state_key) or self.boss_tiger_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_illusion_tiger_frame(
        self,
        state_key: object,
        row: int,
        facing_right: bool,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_row = self.illusion_tiger_cache.get(state_key) or self.illusion_tiger_cache.get((False, False, False))
        if not by_row:
            return None
        by_dir = by_row.get(row) or by_row.get(0)
        if not by_dir:
            return None
        frames = by_dir["right" if facing_right else "left"]
        return frames[frame_index % len(frames)] if frames else None

    def get_slime_frame(
        self,
        scale: int,
        rgb_key: object,
        direction: str,
        frame_index: int,
    ) -> pygame.Surface | None:
        by_state = self.slime_rgb_cache.get(scale)
        if by_state is None:
            by_state = self.slime_rgb_cache.get(self.pixel_scale)
        if by_state is None:
            return None
        by_dir = by_state.get(rgb_key) or by_state.get((False, False, False))
        if not by_dir:
            return None
        frames = by_dir.get(direction) or by_dir.get("down")
        if not frames:
            return None
        return frames[frame_index % len(frames)]


_CACHED_ASSETS: SpriteAssets | None = None


def get_sprite_assets(force_reload: bool = False) -> SpriteAssets:
    """Devuelve la instancia única cacheada de SpriteAssets (carga perezosa única tras pygame.init)."""
    global _CACHED_ASSETS
    if _CACHED_ASSETS is None or force_reload:
        _CACHED_ASSETS = SpriteAssets()
    return _CACHED_ASSETS
