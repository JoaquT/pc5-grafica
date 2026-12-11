"""Controlador secuencial del Tutorial Interactivo (8 pasos jugables en la arena).

Reutiliza las entidades reales de `game/entities.py` dentro del bucle asíncrono
principal de `Game` (100% compatible con escritorio y WebAssembly / pygbag).
"""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame

from game.effects import FloatingText, Shockwave, spawn_burst
from game.entities import Boss, Enemy, JumperEnemy, PrismPillar, RainbowOrb
from game.settings import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    CHANNEL_COLORS,
    COLOR_PURE_WHITE,
    COLOR_VICTORY,
    COLOR_WARNING,
    JUMPER_SPEED,
    PRISM_PILLAR_RADIUS,
    ROUND1_CARRIER_SPEED,
    ROUND1_SHADOW_SPEED,
    ROUND1_VIRAL_SPEED,
    ROUND1_VOICE_SPEED,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)

if TYPE_CHECKING:
    from game.engine import Game

TOTAL_TUTORIAL_STEPS = 8
STEP_COMPLETE_DELAY = 1.05
STEP7_POWERUP_SEQUENCE: tuple[str, ...] = ("rainbow", "overcharge", "white_pulse")
STEP7_POWERUP_NAMES: dict[str, str] = {
    "rainbow": "Arcoíris",
    "overcharge": "Sobrecarga",
    "white_pulse": "Pulso Blanco",
}
STEP7_ROUND_TRANSITION_DELAY = 0.65

TUTORIAL_STEP_TITLES: tuple[str, ...] = (
    "Movimiento y Dash",
    "Mezcla RGB y Purificación",
    "Anti-Spam y Combos",
    "Voz y Espejos",
    "Eco Viral y Mini-Ecos",
    "Estruendo",
    "Portador de Orbe y Power-ups",
    "Jefe Final: El Tigre de Sombras",
)

TUTORIAL_STEP_DESCRIPTIONS: tuple[tuple[str, str], ...] = (
    (
        "Muévete con WASD / Flechas y apunta tu linterna con el Mouse.",
        "Pulsa Espacio o Shift para hacer un Dash prismático que esquiva ataques.",
    ),
    (
        "Cambia de luz con 1/2/3, Rueda o Clic Der. y dispara con Clic Izq.",
        "Mezcla 3 colores distintos sobre una sombra para crear Luz Blanca y purificarla.",
    ),
    (
        "Repetir color lanza ¡REPETIDO! (la sombra embiste), pero NO rompe tu Combo.",
        "Solo recibir daño o tardar demasiado sin bajar enemigos reinicia el multiplicador.",
    ),
    (
        "Los Espejos mutan tus rayos (R→G→B) al rebotar y devuelven 1 vez balas enemigas.",
        "Esquiva los disparos de Voz y purifícala con RGB, al morir dejan charcos que ralentizan al pasar",
    ),
    (
        "El Eco Viral se divide en 2 Mini-Ecos pre-cargados con 2 colores al purificarlo.",
        "Mira su color y remátalos con 1 solo disparo del color complementario faltante.",
    ),
    (
        "El Estruendo salta con impacto y lanza ondas sónicas desde lejos: crúzalas con Dash!",
        "Es un tanque pesado que requiere 2 ciclos RGB completos para ser purificado.",
    ),
    (
        "El Portador dorado suelta 1 de 3 Power-ups al caer: probarás los 3 en 3 rondas.",
        "Derrota al Portador, recoge el Orbe y purifica las 3 sombras de cada ronda.",
    ),
    (
        "El Tigre de Sombras exige disparar en el ORDEN EXACTO de los 3 círculos superiores.",
        "Esquiva sus trampas y no gastes energía durante FURIA INTANGIBLE.",
    ),
)


class TutorialManager:
    """Máquina de estados secuencial de 8 pasos con checklists vivos y protección anti-atasco."""

    def __init__(self) -> None:
        self.step_index: int = 0  # 0..7
        self.completed: bool = False
        self.completion_menu_index: int = 0  # 0: Jugar Ronda 1, 1: Volver al menú

        self.step_done_timer: float = 0.0
        self.step_elapsed: float = 0.0
        self.regen_hp_timer: float = 0.0

        # Zona objetivo del Paso 1 (en coordenadas del mundo)
        self.target_zone_pos: tuple[float, float] | None = None
        self.target_zone_radius: float = 54.0

        # Checklist dinámico del paso actual: list[(texto, completado)]
        self.checklist: list[list[object]] = []

        # Contadores auxiliares por paso
        self._viral_split_done: bool = False
        self._mini_echo_kills: int = 0
        self._post_viral_grace: float = 0.0
        self._carrier_defeated: bool = False
        self._orb_picked_up: bool = False
        self._support_spawned: bool = False
        self._support_kills: int = 0
        self._step3_respawn_cd: float = 0.0
        self._step7_orb_respawn_cd: float = 0.0
        self._step7_stage: int = 0
        self._step7_next_round_timer: float = 0.0

    @property
    def step_number(self) -> int:
        return min(TOTAL_TUTORIAL_STEPS, self.step_index + 1)

    @property
    def step_title(self) -> str:
        idx = max(0, min(TOTAL_TUTORIAL_STEPS - 1, self.step_index))
        return TUTORIAL_STEP_TITLES[idx]

    @property
    def step_description(self) -> tuple[str, str]:
        idx = max(0, min(TOTAL_TUTORIAL_STEPS - 1, self.step_index))
        return TUTORIAL_STEP_DESCRIPTIONS[idx]

    @property
    def show_rgb_guide(self) -> bool:
        return self.step_index == 1

    @property
    def show_powerup_legend(self) -> bool:
        return self.step_index == 6

    def get_forced_carrier_orb_type(self) -> str | None:
        """En el Paso 7 garantiza mostrar los 3 Power-ups en orden, sin aleatoriedad."""
        if self.completed or self.step_index != 6:
            return None
        if 0 <= self._step7_stage < len(STEP7_POWERUP_SEQUENCE):
            return STEP7_POWERUP_SEQUENCE[self._step7_stage]
        return None

    def get_checklist_items(self) -> list[tuple[str, bool]]:
        return [(str(item[0]), bool(item[1])) for item in self.checklist]

    def _set_checklist(self, labels: list[str]) -> None:
        self.checklist = [[lbl, False] for lbl in labels]

    def _mark(self, idx: int) -> None:
        if 0 <= idx < len(self.checklist) and not self.checklist[idx][1]:
            self.checklist[idx][1] = True

    def _all_done(self) -> bool:
        return bool(self.checklist) and all(bool(item[1]) for item in self.checklist)

    def start(self, game: Game) -> None:
        """Inicializa el tutorial desde el Paso 1 en el claro despejado del bosque."""
        self.step_index = 0
        self.completed = False
        self.completion_menu_index = 0
        self.step_done_timer = 0.0
        self.regen_hp_timer = 0.0
        self._setup_step(game, 0)

    def retry_step(self, game: Game) -> None:
        """Reintenta limpiamente el paso actual."""
        if self.completed:
            return
        self.step_done_timer = 0.0
        self._setup_step(game, self.step_index)

    def prev_step(self, game: Game) -> None:
        """Retrocede inmediatamente al paso anterior (si no está en el Paso 1)."""
        if self.completed or self.step_index <= 0:
            return
        self.step_done_timer = 0.0
        self._setup_step(game, self.step_index - 1)

    def skip_step(self, game: Game) -> None:
        """Avanza inmediatamente al siguiente paso (o finaliza si está en el Paso 8)."""
        if self.completed:
            return
        self.step_done_timer = 0.0
        if self.step_index + 1 >= TOTAL_TUTORIAL_STEPS:
            self._finish_tutorial(game)
        else:
            self._setup_step(game, self.step_index + 1)

    def _finish_tutorial(self, game: Game) -> None:
        self.completed = True
        self.completion_menu_index = 0
        self.target_zone_pos = None
        game.enemies.clear()
        game.boss = None
        game.bullets.clear()
        game.enemy_bullets.clear()
        game.sonic_waves.clear()
        game.spike_zones.clear()
        game.barriers.clear()
        game.puddles.clear()
        game.rainbow_orbs.clear()
        game.sound.play("victory")

    def _clear_arena(self, game: Game, keep_mirror: PrismPillar | None = None) -> None:
        """Limpia entidades, proyectiles y efectos residuales entre pasos del tutorial."""
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        game.player.x = cx - 120.0 if self.step_index != 0 else cx - 150.0
        game.player.y = cy
        game.player.vx = 0.0
        game.player.vy = 0.0
        game.player.hp = game.player.max_hp
        game.player.invuln_timer = 0.0
        game.player.energy = game.player.max_energy
        game.player.overheat_timer = 0.0
        game.player.switch_cooldown = 0.0
        game.player.dash_timer = 0.0
        game.player.dash_cooldown = 0.0
        game.player.dash_ghosts.clear()
        game.player.rainbow_timer = 0.0
        game.player.rainbow_invuln_timer = 0.0
        game.player.rainbow_trail.clear()
        game.player.overcharge_timer = 0.0
        game.player.white_pulse_aura_timer = 0.0
        game.player.in_puddle = False

        game.bullets.clear()
        game.enemy_bullets.clear()
        game.sonic_waves.clear()
        game.enemies.clear()
        game.puddles.clear()
        game.rainbow_orbs.clear()
        game.spike_zones.clear()
        game.barriers.clear()
        game.boss = None
        game.particles.clear()
        game.shockwaves.clear()
        game.floating_texts.clear()
        game.light_flares.clear()

        game.combo_kills = 0
        game.combo_timer = 0.0
        game.score = 0
        game.round_num = 1
        game.phase_name = f"Tutorial · Paso {self.step_number}/{TOTAL_TUTORIAL_STEPS}"

        game.pillars = [keep_mirror] if keep_mirror is not None else []
        game.camera.center_on(cx, cy)

    def _setup_step(self, game: Game, idx: int) -> None:
        self.step_index = max(0, min(TOTAL_TUTORIAL_STEPS - 1, idx))
        self.step_elapsed = 0.0
        self.step_done_timer = 0.0
        self.regen_hp_timer = 0.0
        self.target_zone_pos = None

        self._viral_split_done = False
        self._mini_echo_kills = 0
        self._post_viral_grace = 0.0
        self._carrier_defeated = False
        self._orb_picked_up = False
        self._support_spawned = False
        self._support_kills = 0
        self._step3_respawn_cd = 0.0
        self._step7_orb_respawn_cd = 0.0
        self._step7_stage = 0
        self._step7_next_round_timer = 0.0

        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5

        if self.step_index == 0:
            # Paso 1: Movimiento y Dash
            self._clear_arena(game)
            self.target_zone_pos = (cx + 155.0, cy - 15.0)
            self._set_checklist([
                "Muévete a la zona iluminada (WASD / Flechas)",
                "Realiza un Dash (Espacio / Shift)",
            ])

        elif self.step_index == 1:
            # Paso 2: Mezcla RGB y Purificación (1 Fantasma Común lento)
            self._clear_arena(game)
            self._set_checklist([
                "Aplica 3 colores distintos al Fantasma Común para purificarlo",
            ])
            ghost = Enemy(cx + 175.0, cy, speed=ROUND1_SHADOW_SPEED * 0.58, behavior="chase")
            game.enemies.append(ghost)
            game.shockwaves.append(Shockwave(ghost.x, ghost.y, 6, 46, (130, 170, 240), lifetime=0.35, width=2))

        elif self.step_index == 2:
            # Paso 3: Anti-Spam y Combos (activar Combo x2)
            self._clear_arena(game)
            self._set_checklist([
                "Purifica sombras seguidas hasta activar Combo x2",
            ])
            for ox, oy in ((170.0, -75.0), (195.0, 75.0)):
                g = Enemy(cx + ox, cy + oy, speed=ROUND1_SHADOW_SPEED * 0.64, behavior="chase")
                game.enemies.append(g)
                game.shockwaves.append(Shockwave(g.x, g.y, 6, 42, (130, 170, 240), lifetime=0.32, width=2))

        elif self.step_index == 3:
            # Paso 4: Tirador ("Voz") y Espejo Prismático
            mirror = PrismPillar(cx + 20.0, cy - 95.0, radius=PRISM_PILLAR_RADIUS, rotation=0.0)
            self._clear_arena(game, keep_mirror=mirror)
            self._set_checklist([
                "Esquiva sus proyectiles y purifica a la Voz",
            ])
            voice = Enemy(cx + 210.0, cy - 20.0, speed=ROUND1_VOICE_SPEED * 0.72, behavior="voice")
            voice.shoot_timer = 1.15
            game.enemies.append(voice)
            game.shockwaves.append(Shockwave(voice.x, voice.y, 6, 48, (205, 110, 250), lifetime=0.36, width=2))

        elif self.step_index == 4:
            # Paso 5: Eco Viral y Mini-Ecos
            self._clear_arena(game)
            self._set_checklist([
                "Purifica al Eco Viral para dividirlo",
                "Purifica a los 2 Mini-Ecos con su color faltante",
            ])
            viral = Enemy(cx + 185.0, cy, speed=ROUND1_VIRAL_SPEED * 0.64, behavior="viral")
            game.enemies.append(viral)
            game.shockwaves.append(Shockwave(viral.x, viral.y, 6, 52, (108, 250, 212), lifetime=0.36, width=2))

        elif self.step_index == 5:
            # Paso 6: Estruendo
            self._clear_arena(game)
            self._set_checklist([
                "Completa el 1er ciclo RGB (rompe su armadura)",
                "Purifica al Estruendo (2do ciclo RGB)",
            ])
            estruendo = JumperEnemy(cx + 215.0, cy, speed=JUMPER_SPEED * 0.76)
            estruendo.leap_cooldown = 2.0
            game.enemies.append(estruendo)
            game.shockwaves.append(Shockwave(estruendo.x, estruendo.y, 8, 60, (195, 110, 255), lifetime=0.38, width=3))

        elif self.step_index == 6:
            # Paso 7: Portador de Orbe y Power-ups (3 rondas secuenciales: Arcoíris, Sobrecarga y Pulso Blanco)
            self._clear_arena(game)
            self._step7_stage = 0
            self._step7_next_round_timer = 0.0
            self._refresh_step7_checklist()
            self._spawn_step7_carrier(game, first_round=True)

        elif self.step_index == 7:
            # Paso 8: Jefe Final — El Tigre de Sombras (entrenamiento de 1 bloque)
            self._clear_arena(game)
            self._set_checklist([
                "Rompe el bloque siguiendo el orden exacto de la secuencia",
            ])
            boss = Boss(cx + 215.0, cy)
            boss.hp = 1
            boss.max_hp = 1
            boss.required_sequence = ["r", "g", "b"]
            boss.sequence_progress = 0
            boss.shoot_timer = 1.9
            boss.spike_attack_timer = 3.2
            boss.wall_attack_timer = 99.0
            boss.intangible_cooldown_timer = 8.5
            game.boss = boss
            game.shockwaves.append(Shockwave(boss.x, boss.y, 12, 92, (195, 95, 245), lifetime=0.42, width=4))

    def _trigger_step_complete(self, game: Game) -> None:
        if self.step_done_timer > 0.0 or self.completed:
            return
        self.step_done_timer = STEP_COMPLETE_DELAY
        game.sound.play("combo_up")
        game.shockwaves.append(
            Shockwave(game.player.x, game.player.y, 14, 96, COLOR_VICTORY, lifetime=0.45, width=4, fill_alpha=65)
        )
        spawn_burst(
            game.particles,
            game.player.x,
            game.player.y,
            [COLOR_VICTORY, COLOR_PURE_WHITE, (255, 232, 110)],
            count=20,
            speed_range=(85.0, 230.0),
            radius_range=(2.2, 4.8),
            lifetime_range=(0.24, 0.52),
        )
        game.floating_texts.append(
            FloatingText(game.player.x, game.player.y - 46, "¡PASO COMPLETADO!", COLOR_VICTORY, lifetime=1.0)
        )

    # ------------------------------------------------------------------
    # Eventos desde Game (hooks no bloqueantes)
    # ------------------------------------------------------------------
    def on_player_dash(self, game: Game) -> None:
        if self.completed or self.step_done_timer > 0.0:
            return
        if self.step_index == 0:
            self._mark(1)

    def on_player_damaged(self, game: Game) -> None:
        """Inmortalidad didáctica: avisa sin permitir Game Over y regenera tras 1 s."""
        if game.player.hp < 1:
            game.player.hp = 1
        self.regen_hp_timer = 1.0
        

    def on_jumper_armor_break(self, game: Game) -> None:
        if self.completed or self.step_done_timer > 0.0:
            return
        if self.step_index == 5:
            self._mark(0)

    def on_orb_picked_up(self, game: Game, orb_type: str) -> None:
        if self.completed or self.step_done_timer > 0.0:
            return
        if self.step_index == 6 and self._step7_stage < len(STEP7_POWERUP_SEQUENCE):
            self._orb_picked_up = True
            self._refresh_step7_checklist()
            # Si ya no quedaban sombras vivas (ej. murieron antes de recoger el orbe), completar la ronda
            if self._support_spawned and not any(e.alive for e in game.enemies):
                self._complete_step7_round(game)

    def on_enemy_purified(self, game: Game, enemy: Enemy, killed_by_rainbow: bool = False) -> None:
        if self.completed or self.step_done_timer > 0.0:
            return

        if self.step_index == 1 and enemy.behavior == "chase":
            self._mark(0)

        elif self.step_index == 2:
            if game.get_combo_multiplier() >= 2:
                self._mark(0)

        elif self.step_index == 3 and enemy.behavior == "voice":
            self._mark(0)

        elif self.step_index == 4:
            if enemy.behavior == "viral":
                self._viral_split_done = True
                self._post_viral_grace = 0.35
                self._mark(0)
            elif enemy.behavior == "mini_echo":
                self._mini_echo_kills += 1
                self._mark(0)
                if self._mini_echo_kills >= 2:
                    self._mark(1)

        elif self.step_index == 5 and enemy.behavior == "jumper":
            self._mark(0)
            self._mark(1)

        elif self.step_index == 6:
            if self._step7_stage >= len(STEP7_POWERUP_SEQUENCE) or self._step7_next_round_timer > 0.0:
                return
            if enemy.behavior == "carrier":
                self._carrier_defeated = True
                # Prolongar vida útil del orbe en entrenamiento para que no desaparezca rápido
                for orb in game.rainbow_orbs:
                    orb.lifetime = max(orb.lifetime, 18.0)
                    orb.max_lifetime = max(orb.max_lifetime, 18.0)
                # Generar 3 Fantasmas Comunes de apoyo alrededor de donde cayó el orbe
                if not self._support_spawned:
                    self._support_spawned = True
                    self._spawn_step7_support(game, enemy.x, enemy.y)
                self._refresh_step7_checklist()
            elif enemy.behavior in ("chase", "zigzag"):
                self._support_kills = min(3, self._support_kills + 1)
                self._refresh_step7_checklist()
                if self._orb_picked_up and (self._support_kills >= 3 or not any(e.alive for e in game.enemies)):
                    self._complete_step7_round(game)

    def on_boss_block_broken(self, game: Game) -> None:
        if self.completed or self.step_done_timer > 0.0:
            return
        if self.step_index == 7:
            self._mark(0)
            if game.boss is not None:
                game.boss.alive = False
                game.boss.dying = False
                game.enemy_bullets.clear()
                game.spike_zones.clear()
                game.barriers.clear()
                game.puddles.clear()
                game.shockwaves.append(
                    Shockwave(game.boss.x, game.boss.y, 18, 195, COLOR_PURE_WHITE, lifetime=0.50, width=6, fill_alpha=150)
                )
                spawn_burst(
                    game.particles,
                    game.boss.x,
                    game.boss.y,
                    [COLOR_PURE_WHITE, CHANNEL_COLORS["r"], CHANNEL_COLORS["g"], CHANNEL_COLORS["b"]],
                    count=48,
                    speed_range=(110.0, 340.0),
                    radius_range=(2.8, 6.5),
                    lifetime_range=(0.30, 0.72),
                )

    def _refresh_step7_checklist(self) -> None:
        items: list[list[object]] = []
        for i, orb_type in enumerate(STEP7_POWERUP_SEQUENCE):
            name = STEP7_POWERUP_NAMES[orb_type]
            done = i < self._step7_stage
            if done:
                label = f"Ronda {i + 1} · {name}: completada (3/3 sombras)"
            elif i == self._step7_stage:
                if self._step7_next_round_timer > 0.0:
                    label = f"Ronda {i + 1} · {name}: preparando Portador dorado..."
                elif not self._carrier_defeated:
                    label = f"Ronda {i + 1} · {name}: derrota al Portador dorado"
                elif not self._orb_picked_up and self._support_kills >= 3:
                    label = f"Ronda {i + 1} · {name}: ¡recoge el Orbe en el suelo!"
                elif not self._orb_picked_up:
                    label = f"Ronda {i + 1} · {name}: recoge el Orbe y purifica 3 sombras ({self._support_kills}/3)"
                else:
                    label = f"Ronda {i + 1} · {name}: purifica las sombras con tu ventaja ({self._support_kills}/3)"
            else:
                label = f"Ronda {i + 1} · {name}: Portador, Orbe y 3 sombras"
            items.append([label, done])
        self.checklist = items

    def _complete_step7_round(self, game: Game) -> None:
        if self._step7_stage >= len(STEP7_POWERUP_SEQUENCE) or self._step7_next_round_timer > 0.0:
            return
        finished_round = self._step7_stage + 1
        self._step7_stage += 1
        self._carrier_defeated = False
        self._orb_picked_up = False
        self._support_spawned = False
        self._support_kills = 0
        self._step7_orb_respawn_cd = 0.0
        if self._step7_stage < len(STEP7_POWERUP_SEQUENCE):
            self._step7_next_round_timer = STEP7_ROUND_TRANSITION_DELAY
            game.sound.play("combo_up")
            game.floating_texts.append(
                FloatingText(
                    game.player.x,
                    game.player.y - 42,
                    f"¡RONDA {finished_round}/3 COMPLETA!",
                    COLOR_VICTORY,
                    lifetime=0.95,
                )
            )
        self._refresh_step7_checklist()

    def _spawn_step7_carrier(self, game: Game, first_round: bool = False) -> None:
        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5
        if first_round:
            sx, sy = cx + 185.0, cy - 15.0
        else:
            dx = cx - game.player.x
            dy = cy - game.player.y
            dist_c = math.hypot(dx, dy)
            if dist_c > 40.0:
                ux, uy = dx / dist_c, dy / dist_c
            else:
                ang = random.uniform(0.0, math.tau)
                ux, uy = math.cos(ang), math.sin(ang)
            sx = max(ARENA_LEFT + 90.0, min(ARENA_RIGHT - 90.0, game.player.x + ux * 225.0))
            sy = max(ARENA_TOP + 90.0, min(ARENA_BOTTOM - 90.0, game.player.y + uy * 225.0))
        carrier = Enemy(sx, sy, speed=ROUND1_CARRIER_SPEED * 0.66, behavior="carrier")
        game.enemies.append(carrier)
        game.shockwaves.append(Shockwave(sx, sy, 8, 56, (255, 224, 86), lifetime=0.38, width=3))

    def _spawn_step7_support(self, game: Game, anchor_x: float | None = None, anchor_y: float | None = None) -> None:
        ax = WORLD_WIDTH * 0.5 if anchor_x is None else anchor_x
        ay = WORLD_HEIGHT * 0.5 if anchor_y is None else anchor_y
        # Triángulo equilátero alrededor del Orbe (siempre dentro del alcance de Pulso Blanco y lejos del jugador)
        base_ang = math.atan2(game.player.y - ay, game.player.x - ax) + math.pi
        radius = 190.0
        for i in range(3):
            ang = base_ang + i * (math.tau / 3.0)
            gx = max(ARENA_LEFT + 60.0, min(ARENA_RIGHT - 60.0, ax + math.cos(ang) * radius))
            gy = max(ARENA_TOP + 60.0, min(ARENA_BOTTOM - 60.0, ay + math.sin(ang) * radius))
            # Evitar contacto inmediato si el Portador cayó pegado a una esquina
            pdx = gx - game.player.x
            pdy = gy - game.player.y
            pdist = math.hypot(pdx, pdy)
            if pdist < 120.0:
                ux, uy = (pdx / pdist, pdy / pdist) if pdist > 1e-3 else (math.cos(ang), math.sin(ang))
                gx = max(ARENA_LEFT + 60.0, min(ARENA_RIGHT - 60.0, game.player.x + ux * 135.0))
                gy = max(ARENA_TOP + 60.0, min(ARENA_BOTTOM - 60.0, game.player.y + uy * 135.0))
            g = Enemy(gx, gy, speed=ROUND1_SHADOW_SPEED * 0.62, behavior="chase")
            game.enemies.append(g)
            game.shockwaves.append(Shockwave(gx, gy, 6, 40, (140, 180, 240), lifetime=0.30, width=2))

    # ------------------------------------------------------------------
    # Actualización por fotograma (sin bucles bloqueantes)
    # ------------------------------------------------------------------
    def update(self, game: Game, dt: float) -> None:
        if self.completed:
            return

        self.step_elapsed += dt

        # Regeneración automática de corazones en entrenamiento
        if self.regen_hp_timer > 0.0:
            self.regen_hp_timer = max(0.0, self.regen_hp_timer - dt)
            if self.regen_hp_timer <= 0.0 and game.player.hp < game.player.max_hp:
                game.player.hp = game.player.max_hp

        # Transición breve tras completar el paso actual
        if self.step_done_timer > 0.0:
            self.step_done_timer = max(0.0, self.step_done_timer - dt)
            if self.step_done_timer <= 0.0:
                if self.step_index + 1 >= TOTAL_TUTORIAL_STEPS:
                    self._finish_tutorial(game)
                else:
                    self._setup_step(game, self.step_index + 1)
            return

        cx = WORLD_WIDTH * 0.5
        cy = WORLD_HEIGHT * 0.5

        # Lógica específica + salvaguardas anti-atasco por paso
        if self.step_index == 0:
            if self.target_zone_pos is not None:
                zx, zy = self.target_zone_pos
                if math.hypot(game.player.x - zx, game.player.y - zy) <= self.target_zone_radius + 8.0:
                    self._mark(0)

        elif self.step_index == 1:
            if not game.enemies and not self.checklist[0][1]:
                g = Enemy(cx + 175.0, cy, speed=ROUND1_SHADOW_SPEED * 0.58, behavior="chase")
                game.enemies.append(g)

        elif self.step_index == 2:
            if game.get_combo_multiplier() >= 2:
                self._mark(0)
            else:
                alive_cnt = sum(1 for e in game.enemies if e.alive and not e.purifying)
                if alive_cnt < 2:
                    self._step3_respawn_cd -= dt
                    if self._step3_respawn_cd <= 0.0:
                        ang = random.uniform(0.0, math.tau)
                        dist = random.uniform(195.0, 255.0)
                        gx = max(ARENA_LEFT + 70.0, min(ARENA_RIGHT - 70.0, game.player.x + math.cos(ang) * dist))
                        gy = max(ARENA_TOP + 70.0, min(ARENA_BOTTOM - 70.0, game.player.y + math.sin(ang) * dist))
                        g = Enemy(gx, gy, speed=ROUND1_SHADOW_SPEED * 0.64, behavior="chase")
                        game.enemies.append(g)
                        game.shockwaves.append(Shockwave(gx, gy, 5, 36, (130, 170, 240), lifetime=0.28, width=2))
                        self._step3_respawn_cd = 0.45

        elif self.step_index == 3:
            if not game.enemies and not self.checklist[0][1]:
                voice = Enemy(cx + 210.0, cy - 20.0, speed=ROUND1_VOICE_SPEED * 0.72, behavior="voice")
                voice.shoot_timer = 1.2
                game.enemies.append(voice)

        elif self.step_index == 4:
            if self._viral_split_done:
                if self._post_viral_grace > 0.0:
                    self._post_viral_grace = max(0.0, self._post_viral_grace - dt)
                elif not any(e.alive for e in game.enemies):
                    # Anti-atasco: si ambos Mini-Ecos ya fueron eliminados (incluso en el mismo frame)
                    self._mark(1)
            elif not game.enemies and not self.checklist[0][1]:
                viral = Enemy(cx + 185.0, cy, speed=ROUND1_VIRAL_SPEED * 0.64, behavior="viral")
                game.enemies.append(viral)

        elif self.step_index == 5:
            if not game.enemies and not self._all_done():
                self._mark(0)
                self._mark(1)

        elif self.step_index == 6:
            if self._step7_stage >= len(STEP7_POWERUP_SEQUENCE):
                pass
            elif self._step7_next_round_timer > 0.0:
                self._step7_next_round_timer = max(0.0, self._step7_next_round_timer - dt)
                if self._step7_next_round_timer <= 0.0:
                    # Limpiar ventajas residuales para probar limpiamente el siguiente Power-up
                    game.player.rainbow_timer = 0.0
                    game.player.rainbow_invuln_timer = 0.0
                    game.player.rainbow_trail.clear()
                    game.player.overcharge_timer = 0.0
                    game.player.energy = game.player.max_energy
                    game.player.overheat_timer = 0.0
                    game.rainbow_orbs.clear()
                    self._spawn_step7_carrier(game, first_round=False)
                    orb_key = STEP7_POWERUP_SEQUENCE[self._step7_stage]
                    next_name = STEP7_POWERUP_NAMES[orb_key]
                    game.floating_texts.append(
                        FloatingText(
                            game.player.x,
                            game.player.y - 42,
                            f"RONDA {self._step7_stage + 1}/3 · {next_name.upper()}",
                            (255, 232, 108),
                            lifetime=1.2,
                        )
                    )
                    self._refresh_step7_checklist()
            elif self._carrier_defeated:
                # Si el orbe expiró antes de recogerlo, generar uno nuevo del Power-up de esta ronda
                if not self._orb_picked_up and not any(o.alive for o in game.rainbow_orbs):
                    self._step7_orb_respawn_cd -= dt
                    if self._step7_orb_respawn_cd <= 0.0:
                        orb_type = STEP7_POWERUP_SEQUENCE[self._step7_stage]
                        orb = RainbowOrb(cx, cy, orb_type=orb_type, lifetime=18.0)
                        game.rainbow_orbs.append(orb)
                        game.shockwaves.append(Shockwave(cx, cy, 8, 52, (255, 224, 96), lifetime=0.35, width=3))
                        self._step7_orb_respawn_cd = 0.5
                # Sincronizar y completar ronda cuando ya se recogió el orbe y cayeron las 3 sombras
                if self._support_spawned and not any(e.alive for e in game.enemies):
                    if self._support_kills < 3:
                        self._support_kills = 3
                        self._refresh_step7_checklist()
                    if self._orb_picked_up:
                        self._complete_step7_round(game)
            elif not game.enemies:
                self._spawn_step7_carrier(game, first_round=False)

        elif self.step_index == 7:
            if game.boss is None or (not game.boss.alive and not game.boss.dying):
                self._mark(0)
            elif game.boss.hp <= 0:
                self.on_boss_block_broken(game)

        if self._all_done():
            self._trigger_step_complete(game)

    # ------------------------------------------------------------------
    # Dibujado en el mundo (zona objetivo del Paso 1)
    # ------------------------------------------------------------------
    def draw_world_overlay(
        self,
        surface: pygame.Surface,
        elapsed_time: float,
        cam_offset: tuple[float, float],
    ) -> None:
        if self.completed or self.step_index != 0 or self.target_zone_pos is None:
            return
        cam_x, cam_y = cam_offset
        sx = int(self.target_zone_pos[0] - cam_x)
        sy = int(self.target_zone_pos[1] - cam_y)
        r = int(self.target_zone_radius)
        done = bool(self.checklist and self.checklist[0][1])

        pulse = 0.5 + 0.5 * math.sin(elapsed_time * 5.2)
        col = COLOR_VICTORY if done else (112, 245, 228)
        size = (r + 14) * 2
        ring = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        pygame.draw.circle(ring, (*col, int(34 + 26 * pulse)), (c, c), r)
        pygame.draw.circle(ring, (*col, int(195 + 55 * pulse)), (c, c), r, 3)
        inner_r = int(r * (0.48 + 0.14 * pulse))
        pygame.draw.circle(ring, (255, 255, 255, int(130 + 70 * pulse)), (c, c), inner_r, 1)
        surface.blit(ring, (sx - c, sy - c))

        # Flecha flotante sobre la zona objetivo si aún no se alcanzó
        if not done:
            bob = int(math.sin(elapsed_time * 6.0) * 6.0)
            ay = sy - r - 18 + bob
            arrow = [(sx, ay + 12), (sx - 10, ay), (sx + 10, ay)]
            pygame.draw.polygon(surface, col, arrow)
            pygame.draw.polygon(surface, COLOR_PURE_WHITE, arrow, 1)
