"""Процедурная генерация мира 64x64 м «Волчий брод — Северный тракт».

Порт godot/scripts/world_chunk.gd (+ world_constants.gd) на чистый Python:
рельеф и цвета вершин, осевая линия тропы, ели, валуны, костёр, дальние гряды,
детализация профиля «high», стартовые точки, препятствия, resolve_position/is_free.

Числа намеренно повторяют движок:
  * арифметика GDScript (sin/cos/sqrt и обычные выражения) — 64-битная (double);
  * randf()/randf_range() и все vector2/Vector3/Color — 32-битные (real_t = float),
    то есть округление до single там же, где это делает Godot;
  * порядок вызовов RNG — строка в строку как в world_chunk.gd.

CLI:
  python unreal/tools/world_gen.py --out <path.json> [--quality high|default] [--seed 1337]
  python unreal/tools/world_gen.py --out w.json --probe 4.5 -11.25 [--probe-radius 0.35]
  python unreal/tools/world_gen.py --out world.json --foliage-out foliage.json  # детализация high отдельно
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from godot_rng import TAU, GodotRNG, f32  # noqa: E402

GENERATOR_ID = "unreal/tools/world_gen.py"
GODOT_SOURCE = "godot/scripts/world_chunk.gd"

# ---------------------------------------------------------------------------
# Константы (world_constants.gd, world_chunk.gd)
# ---------------------------------------------------------------------------

HALF_EXTENT = 32.0
WALK_LIMIT = 29.2
PATH_CLEAR_RADIUS = 4.6
CAMPFIRE_Z = 6.0
CAMPFIRE_PATH_OFFSET = 3.6
PLAYER_START_Z = 15.0
WOLF_START_Z = 2.0
WOLF_START_SIDE_OFFSET = 0.6

GRID_CELLS = 96
FIR_COUNT = 38
ROCK_COUNT = 16
FIR_SPACING = 2.5
ROCK_SPACING = 1.8
FIR_MIN_OFFSET = PATH_CLEAR_RADIUS
FIR_SCALE_MIN = 0.82
FIR_SCALE_MAX = 1.28
ROCK_SCALE_MIN = 0.55
ROCK_SCALE_MAX = 1.35
FIR_OBSTACLE_RADIUS = 0.34
ROCK_OBSTACLE_RADIUS = 0.72
CAMPFIRE_OBSTACLE_RADIUS = 0.8
HIGH_GRASS_COUNT = 620
HIGH_FERN_COUNT = 140
HIGH_FOLIAGE_MIN_Z = -21.0
HIGH_FOLIAGE_MAX_Z = 19.0
HIGH_FOLIAGE_X_LIMIT = 21.0
HIGH_TREE_COUNT = 8
HIGH_ROCK_COUNT = 6
HIGH_DETAIL_MIN_Z = -25.0
HIGH_DETAIL_MAX_Z = 12.0
HIGH_DETAIL_X_LIMIT = 20.0

FAR_RIDGE_COUNT = 10

# --- окружение (_build_environment): значения свойств движка, то есть real_t ---
FIRE_BASE_ENERGY = f32(2.2)
ENVIRONMENT = {
    "sky": {
        "sky_top_color": [f32(0.19), f32(0.27), f32(0.38)],
        "sky_horizon_color": [f32(0.62), f32(0.64), f32(0.64)],
        "ground_bottom_color": [f32(0.10), f32(0.13), f32(0.14)],
        "ground_horizon_color": [f32(0.44), f32(0.49), f32(0.48)],
        "sky_curve": f32(0.18),
        "ground_curve": f32(0.08),
        "sun_angle_max": f32(18.0),
        "sun_curve": f32(0.1),
        "sky_energy_multiplier": f32(1.0),
        "ground_energy_multiplier": f32(1.0),
    },
    "background_energy_multiplier": f32(0.9),
    "ambient_light_energy": f32(0.85),
    "ambient_light_sky_contribution": f32(1.0),
    "fog": {
        "light_color": [f32(0.55), f32(0.62), f32(0.67)],
        "light_energy": f32(0.85),
        "sun_scatter": f32(0.15),
        "density": f32(0.011),
        "aerial_perspective": f32(0.3),
        "sky_affect": f32(0.45),
    },
    "sun": {
        "rotation_degrees": [f32(-38.0), f32(-32.0), f32(0.0)],
        "light_color": [f32(1.0), f32(0.89), f32(0.76)],
        "light_energy": f32(1.25),
        "shadow_enabled": True,
        "directional_shadow_mode": "parallel_2_splits",
        "directional_shadow_max_distance": f32(58.0),
        "directional_shadow_split_1": f32(0.28),
        "shadow_bias": f32(0.05),
        "shadow_normal_bias": f32(1.4),
    },
    "fire_light": {
        "offset_y": f32(1.1),
        "light_color": [f32(1.0), f32(0.56), f32(0.25)],
        "light_energy": FIRE_BASE_ENERGY,
        "omni_range": f32(10.0),
        "omni_attenuation": f32(1.35),
        "shadow_enabled": False,
        "light_specular": f32(0.3),
        "flicker_formula": "0.86 + 0.09*sin(t*11.0) + 0.05*sin(t*17.3 + 1.7)",
    },
    "far_ground": {"size": 420.0, "y": -2.6, "albedo": [f32(0.15), f32(0.19), f32(0.16)]},
    "terrain_material": {
        "vertex_color_use_as_albedo": True,
        "vertex_color_is_srgb": True,
        "roughness": f32(0.96),
        "metallic": f32(0.0),
        "cast_shadow": False,
    },
}

# Цвета — Color(float, float, float) в Godot, то есть уже 32-битные компоненты.
def _color(r, g, b):
    return (f32(r), f32(g), f32(b))


GRASS_A = _color(0.20, 0.26, 0.22)
GRASS_B = _color(0.36, 0.34, 0.24)
DIRT = _color(0.40, 0.32, 0.23)
MUD = _color(0.25, 0.21, 0.16)
FROST = _color(0.62, 0.67, 0.70)

MODEL_PATHS = {
    "fir": "res://assets/models/fir.glb",
    "rock": "res://assets/models/rock.glb",
    "campfire": "res://assets/models/campfire.glb",
}
HIGH_GRASS_PATH = "res://assets/high/grass.glb"
HIGH_FERN_PATH = "res://assets/high/fern.glb"
# Порядок семейств детализации как в _build_high_detail_models().
HIGH_DETAIL_LIBRARY = (
    ("tree", (
        "res://assets/high/fir_variant1.glb",
        "res://assets/high/fir_variant2.glb",
        "res://assets/models/fir.glb",
    )),
    ("detail", (
        "res://assets/models/rock.glb",
        "res://assets/high/rock_variant1.glb",
        "res://assets/high/rock_variant2.glb",
    )),
)

# Виды профиля «high» (порядок как в build(): высокодетальные ели/валуны, затем трава/папоротник).
# Их расположение зависит только от seed, поэтому выносятся в отдельный foliage.json,
# чтобы основной world.json (профиль default: 96x96) не разрастался вдвое.
FOLIAGE_KINDS = ("tree", "detail", "grass", "fern")


# ---------------------------------------------------------------------------
# Скалярные помощники (повторяют Math:: из Godot, всё в double)
# ---------------------------------------------------------------------------

def clamp(value, low, high):
    return low if value < low else (high if value > high else value)


def smoothstep(p_from, p_to, value):
    if p_from == p_to:
        return 0.0 if value <= p_from else 1.0
    s = clamp((value - p_from) / (p_to - p_from), 0.0, 1.0)
    return s * s * (3.0 - 2.0 * s)


def signf(value):
    if value > 0.0:
        return 1.0
    if value < 0.0:
        return -1.0
    return 0.0


# ---------------------------------------------------------------------------
# Vector2 в 32-битной точности (real_t = float), как Godot
# ---------------------------------------------------------------------------

def vec2(x, z):
    return (f32(x), f32(z))


def _v2_length(vx, vy):
    # Math::sqrt(x * x + y * y) в real_t
    return f32(math.sqrt(f32(f32(vx * vx) + f32(vy * vy))))


def v2_distance(a, b):
    # (p_to - *this).length()
    return _v2_length(f32(a[0] - b[0]), f32(a[1] - b[1]))


def v2_add_scaled(center, direction, scale):
    # center + direction * scale, где scale приводится к real_t
    s = f32(scale)
    return (f32(center[0] + f32(direction[0] * s)), f32(center[1] + f32(direction[1] * s)))


# ---------------------------------------------------------------------------
# Фазы шума: rng.seed = seed + 7919, восемь randf_range(0, TAU)
# ---------------------------------------------------------------------------

class Phases:
    __slots__ = ("a", "b", "c", "d", "e", "f", "g", "h")

    def __init__(self, values):
        self.a, self.b, self.c, self.d, self.e, self.f, self.g, self.h = values

    def as_dict(self):
        return {"a": self.a, "b": self.b, "c": self.c, "d": self.d,
                "e": self.e, "f": self.f, "g": self.g, "h": self.h}


def init_phases(seed_value):
    rng = GodotRNG(seed_value + 7919)
    return Phases([rng.randf_range(0.0, TAU) for _ in range(8)])


# ---------------------------------------------------------------------------
# Рельеф, тропа, цвет вершины
# ---------------------------------------------------------------------------

def path_x(z, ph):
    """Осевая линия тропы: x как функция z (север — это -Z)."""
    return 2.4 * math.sin(z * 0.105 + ph.a) + 0.7 * math.sin(z * 0.23 + ph.b)


def path_profile(z, ph):
    return 0.3 * math.sin(z * 0.09 + ph.c) - 0.03 * z


def height_at(x, z, ph):
    """Высота поверхности; чистая функция от seed и (x, z)."""
    off_path = abs(x - path_x(z, ph))
    blend = smoothstep(2.4, 7.5, off_path)
    hills = (
        0.9 * math.sin(x * 0.17 + ph.d) * math.cos(z * 0.14 + ph.e)
        + 0.45 * math.sin((x + z) * 0.21 + ph.f)
        + 0.18 * math.sin(x * 0.47 + ph.g) * math.sin(z * 0.39 + ph.h)
    )
    rim_x = smoothstep(23.0, 32.0, abs(x))
    rim_z = smoothstep(25.0, 32.0, abs(z))
    rim = rim_x if rim_x > rim_z else rim_z
    return path_profile(z, ph) + hills * blend + rim * rim * (2.6 + 0.6 * math.sin(x * 0.31 + ph.d))


def slope_at(x, z, ph):
    """Модуль градиента высоты (шаг 0.5 м) — фильтр склонов для леса и валунов."""
    e = 0.5
    gx = (height_at(x + e, z, ph) - height_at(x - e, z, ph)) / (2.0 * e)
    gz = (height_at(x, z + e, ph) - height_at(x, z - e, ph)) / (2.0 * e)
    return math.sqrt(gx * gx + gz * gz)


def _color_lerp(a, b, weight):
    """Color.lerp: компоненты real_t, вес приводится к float."""
    w = f32(weight)
    return tuple(f32(a[i] + f32(f32(b[i] - a[i]) * w)) for i in range(3))


def ground_color(x, z, h, ph):
    """Цвет вершины (линейные 0..1, тот же порядок операций, что в _ground_color)."""
    off_path = abs(x - path_x(z, ph))
    wobble = 0.5 + 0.5 * math.sin(x * 0.41 + ph.g) * math.cos(z * 0.33 + ph.h)
    grass = _color_lerp(GRASS_A, GRASS_B, clamp(wobble, 0.0, 1.0))
    dirt_edge = 1.0 - smoothstep(1.35, 2.45, off_path)
    color = _color_lerp(grass, DIRT, dirt_edge)
    rut = 1.0 - smoothstep(0.0, 0.7, off_path)
    color = _color_lerp(color, MUD, rut * 0.55)
    frost = smoothstep(2.6, 4.4, h) * 0.35
    return _color_lerp(color, FROST, clamp(frost, 0.0, 0.35))


# ---------------------------------------------------------------------------
# Мир
# ---------------------------------------------------------------------------

class World:
    def __init__(self, seed_value=1337, quality="default"):
        self.seed = int(seed_value)
        self.quality = quality
        self.detailed = (quality == "high")
        self.phases = init_phases(self.seed)
        self.props = []
        # (x, z, radius): как Vector3 в world_chunk.gd, x/z — real_t, radius — double
        self.obstacles = []
        self.obstacle_kinds = []
        self.warnings = []
        self.terrain = None
        self.build()

    # --- стартовые точки -------------------------------------------------

    def player_start_xz(self):
        return vec2(path_x(PLAYER_START_Z, self.phases), PLAYER_START_Z)

    def wolf_start_xz(self):
        return vec2(path_x(WOLF_START_Z, self.phases) + WOLF_START_SIDE_OFFSET, WOLF_START_Z)

    def campfire_xz(self):
        return vec2(path_x(CAMPFIRE_Z, self.phases) + CAMPFIRE_PATH_OFFSET, CAMPFIRE_Z)

    def campfire_position(self):
        p = self.campfire_xz()
        return [p[0], height_at(p[0], p[1], self.phases), p[1]]

    # --- сборка ---------------------------------------------------------

    def build(self):
        self.terrain = self.build_terrain()
        self.build_far_ridges()
        self.build_forest()
        if self.detailed:
            self.build_high_detail_models()
            self.build_high_foliage()
        self.build_campfire()
        self.check_assets()

    def add_prop(self, kind, source, position, yaw_rad, scale, **extra):
        prop = {
            "kind": kind,
            "source": source,
            "position": [position[0], position[1], position[2]],
            "yaw": math.degrees(yaw_rad),
            "scale": scale,
        }
        prop.update(extra)
        self.props.append(prop)
        return prop

    def add_obstacle(self, x, z, radius, kind):
        self.obstacles.append((f32(x), f32(z), radius))
        self.obstacle_kinds.append(kind)

    # --- рельеф ---------------------------------------------------------

    def build_terrain(self):
        cells = GRID_CELLS * 2 if self.detailed else GRID_CELLS
        row = cells + 1
        step = (HALF_EXTENT * 2.0) / float(cells)
        heights = []
        colors = []
        for iz in range(row):
            z = -HALF_EXTENT + float(iz) * step
            for ix in range(row):
                x = -HALF_EXTENT + float(ix) * step
                h = height_at(x, z, self.phases)
                heights.append(h)
                colors.append(ground_color(x, z, h, self.phases))
        return {
            "row": row,
            "cells": cells,
            "step": step,
            "x0": -HALF_EXTENT,
            "z0": -HALF_EXTENT,
            "heights": heights,
            "colors": colors,
        }

    # --- дальние гряды (rng.seed = seed + 31337) -------------------------

    def build_far_ridges(self):
        rng = GodotRNG(self.seed + 31337)
        for i in range(FAR_RIDGE_COUNT):
            angle = TAU * float(i) / float(FAR_RIDGE_COUNT) + rng.randf_range(-0.15, 0.15)
            dist = rng.randf_range(82.0, 108.0)
            radius = rng.randf_range(16.0, 27.0)
            height = rng.randf_range(15.0, 28.0)
            yaw = rng.randf_range(0.0, TAU)
            position = [math.cos(angle) * dist, height * 0.5 - 4.0, math.sin(angle) * dist]
            self.add_prop("ridge", None, position, yaw, 1.0,
                          base_radius=radius, height=height, angle=angle)

    # --- ели и валуны (rng.seed = seed * 7919 + 17) ----------------------

    def build_forest(self):
        rng = GodotRNG(self.seed * 7919 + 17)

        # Ели: 38 штук, минимум 4.6 м от тропы, 2.5 м друг от друга, уклон <= 0.55.
        placed = []
        attempts = 0
        fir_count = 0
        while fir_count < FIR_COUNT and attempts < FIR_COUNT * 60:
            attempts += 1
            x = rng.randf_range(-WALK_LIMIT + 0.6, WALK_LIMIT - 0.6)
            z = rng.randf_range(-WALK_LIMIT + 0.6, WALK_LIMIT - 0.6)
            point = vec2(x, z)
            if abs(x - path_x(z, self.phases)) < FIR_MIN_OFFSET:
                continue
            if v2_distance(point, self.player_start_xz()) < 4.5:
                continue
            if v2_distance(point, self.campfire_xz()) < 3.2:
                continue
            if self._too_close(placed, point, FIR_SPACING):
                continue
            if slope_at(x, z, self.phases) > 0.55:
                continue
            scale = rng.randf_range(FIR_SCALE_MIN, FIR_SCALE_MAX)
            self.add_prop("fir", MODEL_PATHS["fir"],
                          [x, height_at(x, z, self.phases), z],
                          rng.randf_range(0.0, TAU), scale)
            placed.append(point)
            self.add_obstacle(x, z, FIR_OBSTACLE_RADIUS * f32(scale), "fir")
            fir_count += 1

        # Валуны: 16 штук, минимум 2.3 м от тропы, 1.8 м друг от друга, уклон <= 0.65,
        # и не ближе своего радиуса к уже занятым кругам препятствий.
        placed = []
        attempts = 0
        rock_count = 0
        while rock_count < ROCK_COUNT and attempts < ROCK_COUNT * 60:
            attempts += 1
            x = rng.randf_range(-WALK_LIMIT + 0.4, WALK_LIMIT - 0.4)
            z = rng.randf_range(-WALK_LIMIT + 0.4, WALK_LIMIT - 0.4)
            point = vec2(x, z)
            if abs(x - path_x(z, self.phases)) < 2.3:
                continue
            if v2_distance(point, self.player_start_xz()) < 2.5:
                continue
            if v2_distance(point, self.campfire_xz()) < 2.2:
                continue
            if v2_distance(point, self.wolf_start_xz()) < 2.5:
                continue
            if self._too_close(placed, point, ROCK_SPACING):
                continue
            if slope_at(x, z, self.phases) > 0.65:
                continue
            scale = rng.randf_range(ROCK_SCALE_MIN, ROCK_SCALE_MAX)
            radius = ROCK_OBSTACLE_RADIUS * scale
            blocked = False
            for obstacle in self.obstacles:
                center = (obstacle[0], obstacle[1])
                if v2_distance(center, point) < obstacle[2] + radius + 0.5:
                    blocked = True
                    break
            if blocked:
                continue
            self.add_prop("rock", MODEL_PATHS["rock"],
                          [x, height_at(x, z, self.phases), z],
                          rng.randf_range(0.0, TAU), scale)
            placed.append(point)
            self.add_obstacle(x, z, f32(radius), "rock")
            rock_count += 1

    def _too_close(self, points, point, min_distance):
        for other in points:
            if v2_distance(other, point) < min_distance:
                return True
        return False

    # --- детализация «high» (rng.seed = seed * 130363 + 8191) ------------

    def build_high_detail_models(self):
        rng = GodotRNG(self.seed * 130363 + 8191)
        families = (
            # kind, count, path_clear, spacing, slope_limit, scale_min, scale_max
            (0, HIGH_TREE_COUNT, 4.8, 2.3, 0.55, 0.84, 1.04),
            (1, HIGH_ROCK_COUNT, 2.8, 1.1, 0.65, 0.68, 1.05),
        )
        self.detail_variants = {"tree": [], "detail": []}
        for family, count, path_clear, spacing, slope_limit, s_min, s_max in families:
            kind, paths = HIGH_DETAIL_LIBRARY[family]
            self._place_detail_family(paths, kind, count, path_clear, spacing,
                                      slope_limit, s_min, s_max, rng)

    def _place_detail_family(self, paths, kind, count, path_clear, spacing,
                             slope_limit, scale_min, scale_max, rng):
        # В Godot семейство не ставится вовсе, если хотя бы одна модель не загрузилась.
        missing = [p for p in paths if not asset_exists(p)]
        if missing:
            self.warnings.append("high %s: нет модели %s — семейство не ставится" % (kind, ", ".join(missing)))
            return
        placed = []
        attempts = 0
        side_counts = [0, 0]
        while len(placed) < count and attempts < count * 100:
            attempts += 1
            side = 0 if side_counts[0] <= side_counts[1] else 1
            x = rng.randf_range(-HIGH_DETAIL_X_LIMIT, -5.5) if side == 0 else rng.randf_range(5.5, HIGH_DETAIL_X_LIMIT)
            z = rng.randf_range(HIGH_DETAIL_MIN_Z, HIGH_DETAIL_MAX_Z)
            point = vec2(x, z)
            path_side = x - path_x(z, self.phases)
            if abs(path_side) < path_clear or signf(path_side) != (-1.0 if side == 0 else 1.0):
                continue
            if (v2_distance(point, self.player_start_xz()) < 10.0
                    or v2_distance(point, self.wolf_start_xz()) < 7.0
                    or v2_distance(point, self.campfire_xz()) < 7.0):
                continue
            if slope_at(x, z, self.phases) > slope_limit or self._too_close(placed, point, spacing):
                continue
            variant = rng.randi_range(0, len(paths) - 1)
            scale = rng.randf_range(scale_min, scale_max)
            self.add_prop(kind, paths[variant],
                          [x, height_at(x, z, self.phases), z],
                          rng.randf_range(0, TAU), scale, variant=variant, side=side)
            placed.append(point)
            side_counts[side] += 1
            self.detail_variants[kind].append(variant)
        if side_counts[0] == 0 or side_counts[1] == 0:
            self.warnings.append("high %s: заполнена не вся пара сторон %s" % (kind, side_counts))

    # --- трава и папоротник «high» (rng.seed = seed * 104729 + 2718) -----

    def build_high_foliage(self):
        rng = GodotRNG(self.seed * 104729 + 2718)
        families = (
            ("grass", HIGH_GRASS_PATH, HIGH_GRASS_COUNT, 0.16, 0.30, 0.42),
            ("fern", HIGH_FERN_PATH, HIGH_FERN_COUNT, 0.72, 1.18, 0.86),
        )
        for kind, path, count, s_min, s_max, separation in families:
            if not asset_exists(path):
                self.warnings.append("high %s: нет модели %s — мультимеш не создаётся" % (kind, path))
                continue
            self._add_foliage_family(kind, path, count, s_min, s_max, separation, rng)

    def _add_foliage_family(self, kind, path, count, s_min, s_max, separation, rng):
        placed = []
        attempts = 0
        index = 0
        while index < count and attempts < count * 80:
            attempts += 1
            x = rng.randf_range(-HIGH_FOLIAGE_X_LIMIT, HIGH_FOLIAGE_X_LIMIT)
            z = rng.randf_range(HIGH_FOLIAGE_MIN_Z, HIGH_FOLIAGE_MAX_Z)
            point = vec2(x, z)
            if abs(x - path_x(z, self.phases)) < 4.8:
                continue
            if (v2_distance(point, self.player_start_xz()) < 4.6
                    or v2_distance(point, self.wolf_start_xz()) < 3.0
                    or v2_distance(point, self.campfire_xz()) < 3.0):
                continue
            if self._too_close(placed, point, separation):
                continue
            scale = rng.randf_range(s_min, s_max)
            rotation = rng.randf_range(0.0, TAU)
            self.add_prop(kind, path, [x, height_at(x, z, self.phases), z], rotation, scale,
                          instance=index)
            placed.append(point)
            index += 1

    # --- костёр ---------------------------------------------------------

    def build_campfire(self):
        camp_xz = self.campfire_xz()
        position = [camp_xz[0], height_at(camp_xz[0], camp_xz[1], self.phases), camp_xz[1]]
        self.add_prop("campfire", MODEL_PATHS["campfire"], position, -0.5, 1.0)
        self.add_obstacle(camp_xz[0], camp_xz[1], CAMPFIRE_OBSTACLE_RADIUS, "campfire")

    # --- круг препятствий и границы чанка -------------------------------

    def resolve_position(self, point, radius):
        """Убирает точку из кругов препятствий (2 прохода) и ограничивает чанк."""
        result = (f32(clamp(point[0], -WALK_LIMIT, WALK_LIMIT)),
                  f32(clamp(point[1], -WALK_LIMIT, WALK_LIMIT)))
        for _ in range(2):
            for obstacle in self.obstacles:
                center = (obstacle[0], obstacle[1])
                min_distance = obstacle[2] + radius
                offset = (f32(result[0] - center[0]), f32(result[1] - center[1]))
                dist = _v2_length(offset[0], offset[1])
                if dist < min_distance:
                    if dist < 0.0001:
                        result = (f32(center[0] + min_distance), f32(center[1] + 0.0))
                    else:
                        result = v2_add_scaled(center, offset, min_distance / dist)
            result = (f32(clamp(result[0], -WALK_LIMIT, WALK_LIMIT)),
                      f32(clamp(result[1], -WALK_LIMIT, WALK_LIMIT)))
        return result

    def is_free(self, point, radius):
        point = vec2(point[0], point[1])
        if abs(point[0]) > WALK_LIMIT or abs(point[1]) > WALK_LIMIT:
            return False
        for obstacle in self.obstacles:
            if v2_distance(point, (obstacle[0], obstacle[1])) < obstacle[2] + radius:
                return False
        return True

    # --- служебное -------------------------------------------------------

    def path_points(self, samples=None):
        """Точки осевой линии тропы; шаг по z как у сетки профиля «default» (97 точек)."""
        count = samples if samples else GRID_CELLS + 1
        step = (HALF_EXTENT * 2.0) / float(count - 1)
        points = []
        for i in range(count):
            z = -HALF_EXTENT + float(i) * step
            points.append([path_x(z, self.phases), z])
        return points

    def check_assets(self):
        used = sorted({p["source"] for p in self.props if p["source"]})
        missing = [p for p in used if not asset_exists(p)]
        for path in missing:
            self.warnings.append("нет ассета %s (в Godot использовался бы fallback-силуэт)" % path)

    def counts(self):
        result = {}
        for prop in self.props:
            result[prop["kind"]] = result.get(prop["kind"], 0) + 1
        return result

    def props_bbox(self):
        xs = [p["position"][0] for p in self.props]
        ys = [p["position"][1] for p in self.props]
        zs = [p["position"][2] for p in self.props]
        return {
            "x": [min(xs), max(xs)],
            "y": [min(ys), max(ys)],
            "z": [min(zs), max(zs)],
        }

    def height_range(self):
        heights = self.terrain["heights"]
        return (min(heights), max(heights))

    def to_dict(self):
        terrain = self.terrain
        player = self.player_start_xz()
        wolf = self.wolf_start_xz()
        return {
            "generator": GENERATOR_ID,
            "godot_source": GODOT_SOURCE,
            "seed": self.seed,
            "quality": self.quality,
            "half_extent": HALF_EXTENT,
            "walk_limit": WALK_LIMIT,
            "grid_cells": terrain["cells"],
            "phases": self.phases.as_dict(),
            "terrain": {
                "row": terrain["row"],
                "step": terrain["step"],
                "x0": terrain["x0"],
                "z0": terrain["z0"],
                "heights": terrain["heights"],
                "colors": [list(c) for c in terrain["colors"]],
            },
            "path": self.path_points(),
            "props": self.props,
            "starts": {"player": [player[0], player[1]], "wolf": [wolf[0], wolf[1]]},
            "starts_y": {
                "player": height_at(player[0], player[1], self.phases),
                "wolf": height_at(wolf[0], wolf[1], self.phases),
            },
            "obstacles": [[o[0], o[1]] for o in self.obstacles],
            "obstacle_radii": [o[2] for o in self.obstacles],
            "obstacle_kinds": self.obstacle_kinds,
            "environment": ENVIRONMENT,
            "far_ground": {"size": 420.0, "y": -2.6},
            "constants": constants_table(),
            "stats": {
                "prop_counts": self.counts(),
                "props_bbox": self.props_bbox(),
                "height_min": self.height_range()[0],
                "height_max": self.height_range()[1],
                "obstacle_count": len(self.obstacles),
            },
            "warnings": self.warnings,
        }


def constants_table():
    """Значения констант для UE-бейкера (число в число)."""
    return {
        "HALF_EXTENT": HALF_EXTENT,
        "WALK_LIMIT": WALK_LIMIT,
        "PATH_CLEAR_RADIUS": PATH_CLEAR_RADIUS,
        "CAMPFIRE_Z": CAMPFIRE_Z,
        "CAMPFIRE_PATH_OFFSET": CAMPFIRE_PATH_OFFSET,
        "CAMPFIRE_ROTATION_Y_RAD": -0.5,
        "CAMPFIRE_OBSTACLE_RADIUS": CAMPFIRE_OBSTACLE_RADIUS,
        "PLAYER_START_Z": PLAYER_START_Z,
        "WOLF_START_Z": WOLF_START_Z,
        "WOLF_START_SIDE_OFFSET": WOLF_START_SIDE_OFFSET,
        "GRID_CELLS": GRID_CELLS,
        "FIR_COUNT": FIR_COUNT,
        "ROCK_COUNT": ROCK_COUNT,
        "FIR_SPACING": FIR_SPACING,
        "ROCK_SPACING": ROCK_SPACING,
        "FIR_MIN_OFFSET": FIR_MIN_OFFSET,
        "FIR_SCALE_MIN": FIR_SCALE_MIN,
        "FIR_SCALE_MAX": FIR_SCALE_MAX,
        "ROCK_SCALE_MIN": ROCK_SCALE_MIN,
        "ROCK_SCALE_MAX": ROCK_SCALE_MAX,
        "FIR_OBSTACLE_RADIUS": FIR_OBSTACLE_RADIUS,
        "ROCK_OBSTACLE_RADIUS": ROCK_OBSTACLE_RADIUS,
        "HIGH_GRASS_COUNT": HIGH_GRASS_COUNT,
        "HIGH_FERN_COUNT": HIGH_FERN_COUNT,
        "HIGH_FOLIAGE_MIN_Z": HIGH_FOLIAGE_MIN_Z,
        "HIGH_FOLIAGE_MAX_Z": HIGH_FOLIAGE_MAX_Z,
        "HIGH_FOLIAGE_X_LIMIT": HIGH_FOLIAGE_X_LIMIT,
        "HIGH_TREE_COUNT": HIGH_TREE_COUNT,
        "HIGH_ROCK_COUNT": HIGH_ROCK_COUNT,
        "HIGH_DETAIL_MIN_Z": HIGH_DETAIL_MIN_Z,
        "HIGH_DETAIL_MAX_Z": HIGH_DETAIL_MAX_Z,
        "HIGH_DETAIL_X_LIMIT": HIGH_DETAIL_X_LIMIT,
        "FAR_RIDGE_COUNT": FAR_RIDGE_COUNT,
    }


def asset_exists(res_path):
    """Есть ли файл res://… в замороженном godot/ (только для предупреждений)."""
    if not res_path.startswith("res://"):
        return True
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.exists(os.path.join(root, "godot", res_path[len("res://"):].replace("/", os.sep)))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_world(seed, quality):
    return World(seed, quality)


def foliage_payload(seed):
    """Детализация профиля «high»: только высокодетальные ели/валуны и трава/папоротник.

    Основной `world.json` остаётся профилем «default» (рельеф 96x96, базовый лес).
    Эти объекты зависят только от seed и констант, поэтому выносятся отдельным файлом,
    который UE-уровень добавляет поверх базы (и показывает лишь на качестве «high»).
    """
    detailed = World(seed, "high")
    props = [p for p in detailed.props if p.get("kind") in FOLIAGE_KINDS]
    return {
        "generator": GENERATOR_ID,
        "godot_source": GODOT_SOURCE,
        "seed": int(seed),
        "quality": "high",
        "note": ("детализация профиля high: высокодетальные ели/валуны (tree/detail) "
                 "и трава/папоротник (grass/fern)"),
        "props": props,
    }


def summarize(world, out_path, size_bytes):
    counts = world.counts()
    order = ["fir", "rock", "campfire", "ridge", "tree", "detail", "grass", "fern"]
    rendered = ", ".join("%s=%d" % (kind, counts[kind]) for kind in order if kind in counts)
    extra = [k for k in counts if k not in order]
    if extra:
        rendered += ", " + ", ".join("%s=%d" % (k, counts[k]) for k in sorted(extra))
    bbox = world.props_bbox()
    near = [p for p in world.props if p["kind"] != "ridge"]
    if near:
        near_bbox = {
            "x": [min(p["position"][0] for p in near), max(p["position"][0] for p in near)],
            "z": [min(p["position"][2] for p in near), max(p["position"][2] for p in near)],
        }
    h_min, h_max = world.height_range()
    player = world.player_start_xz()
    wolf = world.wolf_start_xz()
    campfire = world.campfire_xz()
    print("world_gen: seed=%d quality=%s grid=%dx%d row=%d step=%.6f"
          % (world.seed, world.quality, world.terrain["cells"], world.terrain["cells"],
             world.terrain["row"], world.terrain["step"]))
    print("props: %s" % (rendered if rendered else "нет"))
    print("props bbox: x[%.3f,%.3f] y[%.3f,%.3f] z[%.3f,%.3f]"
          % (bbox["x"][0], bbox["x"][1], bbox["y"][0], bbox["y"][1], bbox["z"][0], bbox["z"][1]))
    if near:
        print("props bbox без дальних гряд: x[%.3f,%.3f] z[%.3f,%.3f]"
              % (near_bbox["x"][0], near_bbox["x"][1], near_bbox["z"][0], near_bbox["z"][1]))
    print("height: min=%.6f max=%.6f (перепад %.6f)" % (h_min, h_max, h_max - h_min))
    print("obstacles: %d" % len(world.obstacles))
    print("starts: player=(%.4f,%.4f) wolf=(%.4f,%.4f) campfire=(%.4f,%.4f)"
          % (player[0], player[1], wolf[0], wolf[1], campfire[0], campfire[1]))
    for note in world.warnings:
        print("warning: %s" % note)
    print("world.json: %s (%d байт)" % (out_path, size_bytes))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Генератор мира 64x64 м (порт world_chunk.gd)")
    parser.add_argument("--out", required=True, help="путь для world.json")
    parser.add_argument("--quality", default="default",
                        choices=["default", "low", "medium", "high"],
                        help="профиль: high добавляет детализацию сцены, как в Godot")
    parser.add_argument("--seed", type=int, default=1337, help="seed мира (по умолчанию 1337)")
    parser.add_argument("--pretty", action="store_true", help="JSON с отступами")
    parser.add_argument("--foliage-out", default=None,
                        help="записать детализацию профиля high (tree/detail/grass/fern) в этот файл")
    parser.add_argument("--probe", nargs=2, type=float, metavar=("X", "Z"),
                        help="напечатать высоту/resolve_position/is_free для точки")
    parser.add_argument("--probe-radius", type=float, default=0.35,
                        help="радиус для --probe (по умолчанию 0.35)")
    args = parser.parse_args(argv)

    world = build_world(args.seed, args.quality)

    if args.probe:
        x, z = args.probe
        point = vec2(x, z)
        resolved = world.resolve_position(point, args.probe_radius)
        print("probe: x=%.6f z=%.6f radius=%.3f" % (x, z, args.probe_radius))
        print("  height_at=%.6f" % height_at(x, z, world.phases))
        print("  is_free=%s" % world.is_free(point, args.probe_radius))
        print("  resolve_position=(%.6f, %.6f)" % (resolved[0], resolved[1]))

    payload = world.to_dict()
    out_path = os.path.abspath(args.out)
    _write_json(out_path, payload, args.pretty)
    summarize(world, out_path, os.path.getsize(out_path))

    if args.foliage_out:
        foliage_path = os.path.abspath(args.foliage_out)
        _write_json(foliage_path, foliage_payload(args.seed), args.pretty)
        counts = {}
        for prop in foliage_payload(args.seed)["props"]:
            counts[prop["kind"]] = counts.get(prop["kind"], 0) + 1
        rendered = ", ".join("%s=%d" % (k, counts[k]) for k in FOLIAGE_KINDS if k in counts)
        print("foliage.json: %s (%d байт) — %s"
              % (foliage_path, os.path.getsize(foliage_path), rendered or "пусто"))

    return 0


def _write_json(path, payload, pretty):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        if pretty:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        else:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")


if __name__ == "__main__":
    sys.exit(main())
