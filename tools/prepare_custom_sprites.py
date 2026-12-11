"""Preprocesamiento único de las hojas de sprites pixel art (.webp -> .png limpias).

Convierte y limpia las hojas de alta resolución del Jugador, Tigre de Sombras,
Estruendo, Eco Viral + Mini-Ecos y Fantasmas mediante flood-fill (BFS) desde
bordes/esquinas, recorte exacto por fila/columna, alineación sin temblor (jitter)
y reescalado nítido con Image.NEAREST.

Exporta archivos PNG transparentes + metadata.json en `assets/sprites/custom_clean/`
para que `game/sprite_loader.py` los cargue en milisegundos al iniciar el juego.
"""

from __future__ import annotations

from collections import deque
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEARCH_DIRS = (
    PROJECT_ROOT / "assets" / "sprites",
    PROJECT_ROOT / "assets" / "sprites" / "custom_clean",
    PROJECT_ROOT / "assets" / "music" / "sprites",
)
OUTPUT_DIR = PROJECT_ROOT / "assets" / "sprites" / "custom_clean"

# Tolerancia RGB para eliminar fondo blanco/gris y artefactos/halos de compresión .webp
BG_FLOOD_TOLERANCE = 40
LOW_ALPHA_CUTOFF = 18


def find_source_sheet(stem: str) -> Path:
    """Busca la hoja fuente (.webp prioritario, luego .png) en las carpetas de sprites."""
    for ext in (".webp", ".png"):
        for directory in SEARCH_DIRS:
            # Evitar confundir salidas ya procesadas en custom_clean/*.png con una fuente original
            if ext == ".png" and directory == OUTPUT_DIR:
                continue
            candidate = directory / f"{stem}{ext}"
            if candidate.is_file():
                return candidate
    searched = ", ".join(str(d) for d in SEARCH_DIRS)
    raise FileNotFoundError(f"No se encontró '{stem}.webp/.png' en: {searched}")


def _contiguous_segments(indices: np.ndarray, max_gap: int = 10) -> list[tuple[int, int]]:
    if indices.size == 0:
        return []
    splits = np.where(np.diff(indices) > max_gap)[0] + 1
    return [(int(seg[0]), int(seg[-1])) for seg in np.split(indices, splits)]


def _bfs_remove_background(
    rgba: np.ndarray,
    bg_rgb: np.ndarray | None,
    tolerance: int = BG_FLOOD_TOLERANCE,
    seed_transparent: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Flood-fill BFS desde los 4 bordes para limpiar fondo y halos de compresión."""
    out = rgba.copy()
    h, w = out.shape[:2]
    alpha = out[:, :, 3]

    if bg_rgb is not None:
        diff = np.max(np.abs(out[:, :, :3].astype(np.int16) - bg_rgb.astype(np.int16)), axis=2)
        bg_match = (alpha <= LOW_ALPHA_CUTOFF) | (diff <= tolerance)
    else:
        bg_match = alpha <= LOW_ALPHA_CUTOFF

    visited = np.zeros((h, w), dtype=bool)
    queue: deque[tuple[int, int]] = deque()

    def _try_seed(y: int, x: int) -> None:
        if not visited[y, x] and (bg_match[y, x] or (seed_transparent and alpha[y, x] <= LOW_ALPHA_CUTOFF)):
            visited[y, x] = True
            queue.append((y, x))

    for x in range(w):
        _try_seed(0, x)
        _try_seed(h - 1, x)
    for y in range(h):
        _try_seed(y, 0)
        _try_seed(y, w - 1)

    while queue:
        cy, cx = queue.popleft()
        if cy > 0 and not visited[cy - 1, cx] and bg_match[cy - 1, cx]:
            visited[cy - 1, cx] = True
            queue.append((cy - 1, cx))
        if cy + 1 < h and not visited[cy + 1, cx] and bg_match[cy + 1, cx]:
            visited[cy + 1, cx] = True
            queue.append((cy + 1, cx))
        if cx > 0 and not visited[cy, cx - 1] and bg_match[cy, cx - 1]:
            visited[cy, cx - 1] = True
            queue.append((cy, cx - 1))
        if cx + 1 < w and not visited[cy, cx + 1] and bg_match[cy, cx + 1]:
            visited[cy, cx + 1] = True
            queue.append((cy, cx + 1))

    out[visited] = 0
    return out, visited


def _clean_outer_sheet(rgba: np.ndarray, tolerance: int = BG_FLOOD_TOLERANCE) -> np.ndarray:
    """Limpia fondo externo blanco/uniforme (si existe) y ruido de compresión .webp de baja opacidad."""
    h, w = rgba.shape[:2]
    corners = np.array([
        rgba[0, 0],
        rgba[0, w - 1],
        rgba[h - 1, 0],
        rgba[h - 1, w - 1],
    ])
    opaque_corners = corners[corners[:, 3] > 200]
    bg_rgb = np.median(opaque_corners[:, :3], axis=0) if len(opaque_corners) >= 2 else None
    cleaned, _ = _bfs_remove_background(rgba, bg_rgb=bg_rgb, tolerance=tolerance)
    # Limpiar restos de ruido de compresión .webp con alpha casi nulo (< 14) en zonas sueltas
    cleaned[cleaned[:, :, 3] < 14] = 0
    return cleaned


def _clean_player_box(cell: np.ndarray, tolerance: int = 24) -> np.ndarray:
    """Elimina el recuadro gris claro interno de cada celda 4x4 del Jugador sin dañar capa ni prisma."""
    h, w = cell.shape[:2]
    pad = min(8, max(2, min(h, w) // 40))
    corner_samples = np.array([
        cell[pad, pad, :3],
        cell[pad, w - 1 - pad, :3],
        cell[h - 1 - pad, pad, :3],
        cell[h - 1 - pad, w - 1 - pad, :3],
    ])
    bg_rgb = np.median(corner_samples, axis=0)
    cleaned, removed = _bfs_remove_background(cell, bg_rgb=bg_rgb, tolerance=tolerance)

    # Pasada suave de 1 px sobre el borde adyacente al fondo eliminado para quitar halos gris claro
    # de compresión .webp sin tocar el contorno oscuro, la bufanda ni el destello del prisma.
    adj = np.zeros((h, w), dtype=bool)
    adj[1:, :] |= removed[:-1, :]
    adj[:-1, :] |= removed[1:, :]
    adj[:, 1:] |= removed[:, :-1]
    adj[:, :-1] |= removed[:, 1:]
    border = adj & (~removed) & (cleaned[:, :, 3] > 0)

    rgb = cleaned[:, :, :3].astype(np.int16)
    diff = np.max(np.abs(rgb - bg_rgb.astype(np.int16)), axis=2)
    sat = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    lum = np.mean(rgb, axis=2)
    fringe = border & (diff <= tolerance + 20) & (sat <= 16) & (lum >= 190)
    cleaned[fringe] = 0

    # Eliminar motas aisladas de halo semi-transparente muy tenue alrededor de la caja
    cleaned[cleaned[:, :, 3] < 24] = 0
    return cleaned


def _tight_crop(cell: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Recorta una celda a la caja delimitadora real del contenido visible."""
    ys, xs = np.where(cell[:, :, 3] > alpha_thresh)
    if xs.size == 0 or ys.size == 0:
        return np.zeros((1, 1, 4), dtype=np.uint8)
    return cell[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1].copy()


def _strip_detached_bottom_shadow(cell: np.ndarray, min_gap: int = 16) -> np.ndarray:
    """Elimina sombras elípticas desprendidas bajo los pies/túnica en frames aéreos."""
    out = cell.copy()
    row_has = np.where((out[:, :, 3] > 24).any(axis=1))[0]
    segs = _contiguous_segments(row_has, max_gap=min_gap)
    if len(segs) >= 2:
        # Si el último segmento inferior es pequeño respecto al cuerpo principal, lo descartamos
        main_y0, main_y1 = max(segs, key=lambda s: s[1] - s[0])
        for y0, y1 in segs:
            if y0 > main_y1 and (y1 - y0) < (main_y1 - main_y0) * 0.30:
                out[y0 : y1 + 1, :, :] = 0
    return out


def _place_scaled_frame(
    crop: np.ndarray,
    scale: float,
    cell_w: int,
    cell_h: int,
    align_bottom: bool,
    bottom_pad: int = 2,
) -> Image.Image:
    """Reescala un frame con Image.NEAREST y lo coloca centrado/alineado en su celda final."""
    src = Image.fromarray(crop)
    new_w = max(1, min(cell_w, int(round(src.width * scale))))
    new_h = max(1, min(cell_h - (bottom_pad if align_bottom else 0), int(round(src.height * scale))))
    resized = src.resize((new_w, new_h), Image.Resampling.NEAREST)

    canvas = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    px = (cell_w - new_w) // 2
    if align_bottom:
        py = max(0, cell_h - bottom_pad - new_h)
    else:
        py = (cell_h - new_h) // 2
    canvas.paste(resized, (px, py), resized)
    return canvas


def _build_sheet(
    rows_crops: list[list[np.ndarray]],
    scale: float,
    cell_w: int,
    cell_h: int,
    row_align_bottom: list[bool],
    bottom_pad: int = 2,
) -> Image.Image:
    """Ensambla una hoja PNG limpia de filas × columnas con tamaño de celda uniforme."""
    n_rows = len(rows_crops)
    n_cols = max(len(r) for r in rows_crops)
    sheet = Image.new("RGBA", (n_cols * cell_w, n_rows * cell_h), (0, 0, 0, 0))
    for r_idx, row in enumerate(rows_crops):
        align_b = row_align_bottom[r_idx]
        for c_idx, crop in enumerate(row):
            frame_img = _place_scaled_frame(
                crop,
                scale=scale,
                cell_w=cell_w,
                cell_h=cell_h,
                align_bottom=align_b,
                bottom_pad=bottom_pad,
            )
            sheet.paste(frame_img, (c_idx * cell_w, r_idx * cell_h))
    return sheet


def process_player(src_path: Path, out_dir: Path) -> dict[str, object]:
    """Procesa player.webp (4x4 con recuadros gris azulado claro por pose)."""
    rgba = np.array(Image.open(src_path).convert("RGBA"))
    rgba = _clean_outer_sheet(rgba)

    # Detectar las 4 bandas horizontales y 4 columnas de los recuadros grises
    mask = rgba[:, :, 3] > 30
    row_bands = _contiguous_segments(np.where(mask.any(axis=1))[0], max_gap=12)
    if len(row_bands) != 4:
        raise RuntimeError(f"player: se esperaban 4 filas de cajas, encontradas {len(row_bands)}")

    rows_crops: list[list[np.ndarray]] = []
    for r_idx, (y0, y1) in enumerate(row_bands):
        col_bands = _contiguous_segments(np.where(mask[y0 : y1 + 1, :].any(axis=0))[0], max_gap=12)
        if len(col_bands) != 4:
            raise RuntimeError(f"player fila {r_idx}: se esperaban 4 columnas, encontradas {len(col_bands)}")
        row_list: list[np.ndarray] = []
        for x0, x1 in col_bands:
            box = rgba[y0 : y1 + 1, x0 : x1 + 1]
            cleaned = _clean_player_box(box)
            row_list.append(_tight_crop(cleaned, alpha_thresh=28))
        rows_crops.append(row_list)

    # Escala unificada basada en la altura canónica de pie (filas 0 y 1 -> ~56 px)
    standing_heights = [c.shape[0] for r in rows_crops[:2] for c in r]
    canon_h = float(np.median(standing_heights))
    target_body_h = 56.0
    scale = target_body_h / canon_h

    max_w = max(c.shape[1] for r in rows_crops for c in r)
    max_h = max(c.shape[0] for r in rows_crops for c in r)
    cell_w = int(np.ceil(max_w * scale)) + 4
    cell_h = int(np.ceil(max_h * scale)) + 4
    # Hacer dimensiones pares para centrado exacto
    cell_w += cell_w % 2
    cell_h += cell_h % 2

    sheet = _build_sheet(
        rows_crops,
        scale=scale,
        cell_w=cell_w,
        cell_h=cell_h,
        row_align_bottom=[True, True, True, True],
        bottom_pad=2,
    )
    out_path = out_dir / "player.png"
    sheet.save(out_path, optimize=True)
    return {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(out_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 4,
        "cols": 4,
        "frames": 16,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "canonical_body_px": int(round(target_body_h)),
        "align": "bottom",
        "row_names": ["idle", "walk", "dash", "shoot"],
    }


def process_estruendo(src_path: Path, out_dir: Path) -> dict[str, object]:
    """Procesa estruendo.webp (4x4, alineado por base y sin sombras elípticas desprendidas en frames aéreos)."""
    rgba = _clean_outer_sheet(np.array(Image.open(src_path).convert("RGBA")))
    h, w = rgba.shape[:2]
    ch, cw = h // 4, w // 4

    # Frames aéreos que incluyen una sombra elíptica separada debajo del cuerpo
    detached_shadow_cells = {(1, 1), (1, 2), (1, 3), (2, 0)}

    rows_crops: list[list[np.ndarray]] = []
    for r in range(4):
        row_list: list[np.ndarray] = []
        for c in range(4):
            cell = rgba[r * ch : (r + 1) * ch, c * cw : (c + 1) * cw].copy()
            if (r, c) in detached_shadow_cells:
                cell = _strip_detached_bottom_shadow(cell, min_gap=10)
            row_list.append(_tight_crop(cell, alpha_thresh=20))
        rows_crops.append(row_list)

    # Escala unificada: altura canónica en avance (fila 0, frames 0-1) -> ~96 px
    walk_heights = [c.shape[0] for c in rows_crops[0][:2]]
    canon_h = float(np.median(walk_heights))
    target_body_h = 96.0
    scale = target_body_h / max(1.0, canon_h)

    max_w = max(c.shape[1] for r in rows_crops for c in r)
    max_h = max(c.shape[0] for r in rows_crops for c in r)
    cell_w = int(np.ceil(max_w * scale)) + 4
    cell_h = int(np.ceil(max_h * scale)) + 4
    cell_w += cell_w % 2
    cell_h += cell_h % 2

    sheet = _build_sheet(
        rows_crops,
        scale=scale,
        cell_w=cell_w,
        cell_h=cell_h,
        row_align_bottom=[True, False, True, True],
        bottom_pad=2,
    )
    out_path = out_dir / "estruendo.png"
    sheet.save(out_path, optimize=True)
    return {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(out_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 4,
        "cols": 4,
        "frames": 16,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "canonical_body_px": int(round(target_body_h)),
        "align": "bottom",
        "row_names": ["walk_prep", "jump_air", "land_slam", "stun_damage"],
    }


def process_boss_tiger(src_path: Path, out_dir: Path) -> dict[str, object]:
    """Procesa boss_tiger.webp (4x4, normalizando dirección de fila 1 col 0 hacia la derecha)."""
    rgba = _clean_outer_sheet(np.array(Image.open(src_path).convert("RGBA")))
    h, w = rgba.shape[:2]
    ch, cw = h // 4, w // 4

    rows_crops: list[list[np.ndarray]] = []
    for r in range(4):
        row_list: list[np.ndarray] = []
        for c in range(4):
            cell = rgba[r * ch : (r + 1) * ch, c * cw : (c + 1) * cw].copy()
            crop = _tight_crop(cell, alpha_thresh=20)
            # En boss_tiger.webp, fila 1 col 0 mira a la izquierda mientras cols 1..3 miran a la derecha.
            if r == 1 and c == 0:
                crop = np.ascontiguousarray(crop[:, ::-1, :])
            row_list.append(crop)
        rows_crops.append(row_list)

    # Escala unificada: ancho principal del tigre (fila 1..2 ~450 px) -> ~126 px (rango 115-135 px)
    prowl_widths = [c.shape[1] for c in rows_crops[1] + rows_crops[2]]
    canon_w = float(np.median(prowl_widths))
    target_w = 126.0
    scale = target_w / canon_w

    max_w = max(c.shape[1] for r in rows_crops for c in r)
    max_h = max(c.shape[0] for r in rows_crops for c in r)
    cell_w = int(np.ceil(max_w * scale)) + 4
    cell_h = int(np.ceil(max_h * scale)) + 4
    cell_w += cell_w % 2
    cell_h += cell_h % 2

    sheet = _build_sheet(
        rows_crops,
        scale=scale,
        cell_w=cell_w,
        cell_h=cell_h,
        row_align_bottom=[True, True, True, False],
        bottom_pad=2,
    )
    out_path = out_dir / "boss_tiger.png"
    sheet.save(out_path, optimize=True)
    return {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(out_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 4,
        "cols": 4,
        "frames": 16,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "canonical_body_px": int(round(target_w)),
        "align": "bottom",
        "row_names": ["idle_front", "prowl_walk", "attack_slash", "hurt_death"],
    }


def process_eco_viral_and_minis(src_path: Path, out_dir: Path) -> tuple[dict[str, object], dict[str, object]]:
    """Procesa eco_viral.webp (layout mixto: filas 0-2 = 4 grandes, fila 3 = 8 Mini-Ecos)."""
    rgba = _clean_outer_sheet(np.array(Image.open(src_path).convert("RGBA")))
    h, w = rgba.shape[:2]
    ch = h // 4

    # 1) Eco Viral: filas 0, 1, 2 (4 columnas exactas por fila)
    cw_large = w // 4
    viral_rows: list[list[np.ndarray]] = []
    for r in range(3):
        row_list: list[np.ndarray] = []
        for c in range(4):
            cell = rgba[r * ch : (r + 1) * ch, c * cw_large : (c + 1) * cw_large].copy()
            crop = _tight_crop(cell, alpha_thresh=20)
            # En fila 1 col 0 la estela apunta a la derecha (mira a la izq.); alinear con cols 1..3
            if r == 1 and c == 0:
                crop = np.ascontiguousarray(crop[:, ::-1, :])
            row_list.append(crop)
        viral_rows.append(row_list)

    canon_h = float(np.median([c.shape[0] for c in viral_rows[0]]))
    target_viral_px = 60.0  # rango recomendado 56-64 px
    scale_v = target_viral_px / canon_h

    v_max_w = max(c.shape[1] for r in viral_rows for c in r)
    v_max_h = max(c.shape[0] for r in viral_rows for c in r)
    v_cell_w = int(np.ceil(v_max_w * scale_v)) + 4
    v_cell_h = int(np.ceil(v_max_h * scale_v)) + 4
    v_cell_w += v_cell_w % 2
    v_cell_h += v_cell_h % 2

    viral_sheet = _build_sheet(
        viral_rows,
        scale=scale_v,
        cell_w=v_cell_w,
        cell_h=v_cell_h,
        row_align_bottom=[False, False, False],
    )
    viral_out = out_dir / "eco_viral.png"
    viral_sheet.save(viral_out, optimize=True)

    # 2) Mini-Ecos: fila 3 (8 columnas exactas -> 4 sombras pequeñas + 4 Mini-Ecos de colores)
    cw_mini = w // 8
    mini_crops: list[np.ndarray] = []
    for c in range(8):
        cell = rgba[3 * ch : h, c * cw_mini : (c + 1) * cw_mini].copy()
        crop = _tight_crop(cell, alpha_thresh=20)
        mini_crops.append(crop)

    # Normalizar ambos subgrupos (4 sombras y 4 gotas) a ~32-34 px dentro de una celda uniforme 36x36
    m_cell_w, m_cell_h = 36, 36
    mini_sheet = Image.new("RGBA", (8 * m_cell_w, m_cell_h), (0, 0, 0, 0))
    wisp_max = float(max(max(c.shape[0], c.shape[1]) for c in mini_crops[:4]))
    drop_max = float(max(max(c.shape[0], c.shape[1]) for c in mini_crops[4:]))
    scale_wisp = 34.0 / wisp_max
    scale_drop = 30.0 / drop_max

    for c_idx, crop in enumerate(mini_crops):
        sc = scale_wisp if c_idx < 4 else scale_drop
        frame_img = _place_scaled_frame(
            crop,
            scale=sc,
            cell_w=m_cell_w,
            cell_h=m_cell_h,
            align_bottom=False,
        )
        mini_sheet.paste(frame_img, (c_idx * m_cell_w, 0))

    mini_out = out_dir / "mini_eco.png"
    mini_sheet.save(mini_out, optimize=True)

    viral_meta = {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(viral_out.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 3,
        "cols": 4,
        "frames": 12,
        "cell_w": v_cell_w,
        "cell_h": v_cell_h,
        "canonical_body_px": int(round(target_viral_px)),
        "align": "center",
        "row_names": ["float_idle", "fast_move", "split_rupture"],
    }
    mini_meta = {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(mini_out.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 1,
        "cols": 8,
        "frames": 8,
        "cell_w": m_cell_w,
        "cell_h": m_cell_h,
        "canonical_body_px": 34,
        "align": "center",
        "groups": {"shadow_wisps": [0, 1, 2, 3], "colored_minis": [4, 5, 6, 7]},
    }
    return viral_meta, mini_meta


def process_grid_4x4_floating(
    src_path: Path,
    out_dir: Path,
    out_stem: str,
    target_body_h: float,
    row_names: list[str],
) -> dict[str, object]:
    """Procesa una hoja 4x4 flotante (shadow_ghost, shadow_shooter) con limpieza BFS y centrado uniforme."""
    rgba = _clean_outer_sheet(np.array(Image.open(src_path).convert("RGBA")))
    h, w = rgba.shape[:2]
    ch, cw = h // 4, w // 4

    rows_crops: list[list[np.ndarray]] = []
    for r in range(4):
        row_list: list[np.ndarray] = []
        for c in range(4):
            cell = rgba[r * ch : (r + 1) * ch, c * cw : (c + 1) * cw].copy()
            # Umbral suave (18) para conservar el humo oscuro semitransparente de muerte/capa
            row_list.append(_tight_crop(cell, alpha_thresh=18))
        rows_crops.append(row_list)

    # Escala unificada basada en la altura canónica en reposo (fila 0) para 0 jitter entre filas
    idle_heights = [c.shape[0] for c in rows_crops[0]]
    canon_h = float(np.median(idle_heights))
    scale = target_body_h / max(1.0, canon_h)

    max_w = max(c.shape[1] for r in rows_crops for c in r)
    max_h = max(c.shape[0] for r in rows_crops for c in r)
    cell_w = int(np.ceil(max_w * scale)) + 4
    cell_h = int(np.ceil(max_h * scale)) + 4
    cell_w += cell_w % 2
    cell_h += cell_h % 2

    sheet = _build_sheet(
        rows_crops,
        scale=scale,
        cell_w=cell_w,
        cell_h=cell_h,
        row_align_bottom=[False, False, False, False],
    )
    out_path = out_dir / f"{out_stem}.png"
    sheet.save(out_path, optimize=True)
    return {
        "source": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "output": str(out_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "rows": 4,
        "cols": 4,
        "frames": 16,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "canonical_body_px": int(round(target_body_h)),
        "align": "center",
        "row_names": row_names,
    }


def process_shadow_ghost(src_path: Path, out_dir: Path) -> dict[str, object]:
    """Procesa shadow_ghost.webp (4x4, altura canónica ~50 px, rango 46-52 px)."""
    return process_grid_4x4_floating(
        src_path=src_path,
        out_dir=out_dir,
        out_stem="shadow_ghost",
        target_body_h=50.0,
        row_names=["idle", "chase", "lunge", "hit_death"],
    )


def process_shadow_shooter(src_path: Path, out_dir: Path) -> dict[str, object]:
    """Procesa shadow_shooter.webp (4x4, altura canónica ~60 px, rango 56-62 px)."""
    return process_grid_4x4_floating(
        src_path=src_path,
        out_dir=out_dir,
        out_stem="shadow_shooter",
        target_body_h=60.0,
        row_names=["idle", "move", "shoot", "hit_death"],
    )


def _find_optional_source(stem: str) -> Path | None:
    try:
        return find_source_sheet(stem)
    except FileNotFoundError:
        return None


def main() -> None:
    t0 = time.perf_counter()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    meta_path = OUTPUT_DIR / "metadata.json"
    existing_sheets: dict[str, object] = {}
    if meta_path.is_file():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("sheets"), dict):
                existing_sheets = dict(loaded["sheets"])
        except (OSError, ValueError):
            existing_sheets = {}

    metadata: dict[str, object] = {
        "generated_by": "tools/prepare_custom_sprites.py",
        "sheets": {},
    }
    sheets: dict[str, object] = {}

    single_processors = (
        ("player", process_player),
        ("boss_tiger", process_boss_tiger),
        ("estruendo", process_estruendo),
        ("shadow_ghost", process_shadow_ghost),
        ("shadow_shooter", process_shadow_shooter),
    )

    processed_keys: list[str] = []
    for key, proc_fn in single_processors:
        src = _find_optional_source(key)
        if src is not None:
            sheets[key] = proc_fn(src, OUTPUT_DIR)
            processed_keys.append(key)
        elif key in existing_sheets and (OUTPUT_DIR / f"{key}.png").is_file():
            sheets[key] = existing_sheets[key]

    eco_src = _find_optional_source("eco_viral")
    if eco_src is not None:
        viral_meta, mini_meta = process_eco_viral_and_minis(eco_src, OUTPUT_DIR)
        sheets["eco_viral"] = viral_meta
        sheets["mini_eco"] = mini_meta
        processed_keys.extend(["eco_viral", "mini_eco"])
    else:
        for k in ("eco_viral", "mini_eco"):
            if k in existing_sheets and (OUTPUT_DIR / f"{k}.png").is_file():
                sheets[k] = existing_sheets[k]

    # Orden estable en metadata.json
    ordered_keys = ["player", "boss_tiger", "estruendo", "eco_viral", "mini_eco", "shadow_ghost", "shadow_shooter"]
    metadata["sheets"] = {k: sheets[k] for k in ordered_keys if k in sheets}

    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

    elapsed = time.perf_counter() - t0
    print(f"Preprocesamiento completado en {elapsed:.2f}s -> {OUTPUT_DIR} (procesados: {processed_keys})")
    for key, info in metadata["sheets"].items():
        tag = "NUEVO" if key in processed_keys else "CONSERVADO"
        print(
            f"  [{key}] ({tag}) {info['source']} -> {info['output']} | "
            f"{info['frames']} frames ({info['rows']}x{info['cols']}), "
            f"celda {info['cell_w']}x{info['cell_h']} px"
        )


if __name__ == "__main__":
    main()
