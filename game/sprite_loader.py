"""Cargador y caché de sprites pixel art (Mystic Woods) con escalado nítido y tinte nocturno.

Todas las imágenes se cargan, recortan, escalan con `pygame.transform.scale()` (entero, sin
desenfoque) y tiñen con `BLEND_RGB_MULT` una única vez al iniciar para sostener 60 FPS constantes.
Incluye tolerancia total a fallos (`try / except`) para degradar suavemente al render procedural.
"""

from __future__ import annotations

from pathlib import Path
import pygame

from game.settings import (
    CHARACTER_NIGHT_TINT,
    MYSTIC_WOODS_DIR,
    NIGHT_TINT,
    PIXEL_SCALE,
    compute_additive_color,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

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


def _to_bright_grayscale(surface: pygame.Surface) -> pygame.Surface:
    """Convierte un sprite pequeño a escala de grises luminosa para multiplicar por colores RGB vivos."""
    w, h = surface.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            c = surface.get_at((x, y))
            if c.a == 0:
                continue
            lum = int(0.299 * c.r + 0.587 * c.g + 0.114 * c.b)
            # Preserva contornos oscuros nítidos y eleva el cuerpo para que R/G/B/Blanco vibren
            if lum < 46:
                v = max(14, int(lum * 0.72))
            else:
                v = min(255, int(lum * 1.48 + 46))
            out.set_at((x, y), (v, v, v, c.a))
    return out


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

        # Personajes pixel art
        self.player_anims: dict[str, dict[str, list[pygame.Surface]]] = {}
        self.player_dash_ghosts: dict[str, dict[str, pygame.Surface]] = {}
        # slime_rgb_cache[scale][state_key][direction] -> list[pygame.Surface]
        self.slime_rgb_cache: dict[int, dict[object, dict[str, list[pygame.Surface]]]] = {}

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
    def has_slime(self) -> bool:
        return self.pixel_scale in self.slime_rgb_cache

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
        if not self.base_dir.is_dir():
            return
        self._load_floor_and_decor()
        self._load_objects()
        self._load_dust()
        self._load_player()
        self._load_slime()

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
