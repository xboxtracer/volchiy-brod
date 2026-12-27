# Мир 64×64 м для UE-порта: спецификация генератора

Источник истины — `godot/scripts/world_chunk.gd` (+ `world_constants.gd`, `quality.gd`).
Порт: `unreal/tools/world_gen.py` (генерация `world.json`) и `unreal/tools/godot_rng.py`
(RNG Godot 4.8 в чистом Python). Константы и порядок вызовов RNG повторяются строка в строку,
поэтому мир воспроизводится бит-в-бит.

Проверка:

```powershell
python unreal/tools/godot_rng.py                                        # RNG_SELFTEST_OK
python unreal/tools/world_gen.py --out <path>\world.json                # default, 97x97 вершин
python unreal/tools/world_gen.py --out <path>\world-high.json --quality high   # 193x193
python unreal/tools/world_gen.py --out w.json --probe 4.5 -11.25        # высота/resolve/is_free
```

## 1. Константы

| Константа | Значение | Откуда |
|---|---|---|
| `HALF_EXTENT` | 32.0 м | world_constants.gd |
| `WALK_LIMIT` | 29.2 м | world_constants.gd |
| `PATH_CLEAR_RADIUS` | 4.6 м (= `FIR_MIN_OFFSET`) | world_constants.gd |
| `CAMPFIRE_Z` / `CAMPFIRE_PATH_OFFSET` | 6.0 / 3.6 м | world_constants.gd |
| `PLAYER_START_Z` / `WOLF_START_Z` / `WOLF_START_SIDE_OFFSET` | 15.0 / 2.0 / 0.6 м | world_constants.gd |
| `GRID_CELLS` | 96 (default) или ×2 = 192 (high) | world_chunk.gd |
| `row` / `step` | 97 / 0.6666666666666666 (high: 193 / 0.3333333333333333) | 64 / cells |
| `FIR_COUNT` / `ROCK_COUNT` | 38 / 16 | world_chunk.gd |
| `FIR_SPACING` / `ROCK_SPACING` | 2.5 / 1.8 м | world_chunk.gd |
| `FIR_SCALE_MIN/MAX` | 0.82 / 1.28 | world_chunk.gd |
| `ROCK_SCALE_MIN/MAX` | 0.55 / 1.35 | world_chunk.gd |
| радиус ели / валуна / костра | `0.34·scale` / `0.72·scale` / `0.8` м | `_build_forest`, `_build_campfire` |
| фильтр уклона ели / валуна | 0.55 / 0.65 | world_chunk.gd |
| `HIGH_GRASS_COUNT` / `HIGH_FERN_COUNT` | 620 / 140 | world_chunk.gd |
| трава/папоротник: z, x | −21…19, −21…21 | HIGH_FOLIAGE_* |
| шаг травы / папоротника | 0.42 / 0.86 м, масштаб 0.16–0.30 / 0.72–1.18 | `_build_high_foliage` |
| `HIGH_TREE_COUNT` / `HIGH_ROCK_COUNT` | 8 / 6 | world_chunk.gd |
| детализация: z, x по сторонам | −25…12, −20…−5.5 и 5.5…20 | HIGH_DETAIL_* |
| ель: отступ от тропы / шаг / уклон / масштаб | 4.8 / 2.3 м / 0.55 / 0.84–1.04 | `_build_high_detail_models` |
| камень: отступ / шаг / уклон / масштаб | 2.8 / 1.1 м / 0.65 / 0.68–1.05 | `_build_high_detail_models` |
| дальние гряды | 10 шт., dist 82–108, radius 16–27, height 15–28, y = h/2−4 | `_build_far_ridges` |

Цвета вершин (Color, уже 32-битные): `GRASS_A (0.20,0.26,0.22)`, `GRASS_B (0.36,0.34,0.24)`,
`DIRT (0.40,0.32,0.23)`, `MUD (0.25,0.21,0.16)`, `FROST (0.62,0.67,0.70)`.

## 2. Формулы (все скалярные выражения — double, как в GDScript)

```
path_x(z)      = 2.4*sin(z*0.105 + a) + 0.7*sin(z*0.23 + b)
_path_profile  = 0.3*sin(z*0.09 + c) - 0.03*z
off_path       = abs(x - path_x(z))
blend          = smoothstep(2.4, 7.5, off_path)
hills          = 0.9*sin(x*0.17 + d)*cos(z*0.14 + e)
               + 0.45*sin((x + z)*0.21 + f)
               + 0.18*sin(x*0.47 + g)*sin(z*0.39 + h)
rim            = max(smoothstep(23, 32, abs(x)), smoothstep(25, 32, abs(z)))
height_at      = _path_profile(z) + hills*blend + rim*rim*(2.6 + 0.6*sin(x*0.31 + d))
```

`smoothstep(from, to, s) = t*t*(3 − 2*t)`, где `t = clamp((s − from)/(to − from), 0, 1)`.

`_slope_at(x, z)`: шаг `e = 0.5`, `gx = (h(x+e) − h(x−e))/(2e)`, `gz = (h(z+e) − h(z−e))/(2e)`,
результат `sqrt(gx² + gz²)` (double). `_normal_at` (шаг `e = 0.22`) в JSON не выводится —
UE считает нормали сам; для меша: `normalize(h(x−e) − h(x+e), 2e, h(z−e) − h(z+e))`.

Сетка рельефа: `z = −32 + iz*step`, `x = −32 + ix*step`, индекс `iz*row + ix`, `step = 64/cells`.
Треугольники (как в Godot, лицевая сторона по часовой стрелке, вид сверху):
`a = iz*row+ix, b = a+1, c = a+row, d = c+1` → `(a,b,c)` и `(b,d,c)`.
Профиль «high» использует шейдер грунта: `uv = (x − path_x(z), z)`, слои gravel/moss.

Цвет вершины `_ground_color(x, z, h)` — четыре lerp'а Color (вес приводится к float):

```
wobble = clamp(0.5 + 0.5*sin(x*0.41 + g)*cos(z*0.33 + h), 0, 1)
c      = GRASS_A.lerp(GRASS_B, wobble)
c      = c.lerp(DIRT, 1 − smoothstep(1.35, 2.45, off_path))
c      = c.lerp(MUD, (1 − smoothstep(0.0, 0.7, off_path)) * 0.55)
c      = c.lerp(FROST, clamp(smoothstep(2.6, 4.4, h)*0.35, 0, 0.35))
```

## 3. Порядок вызовов RNG (это и есть «тот же мир»)

| Поток | seed | Что берёт из него |
|---|---|---|
| Фазы `_phase_a.._phase_h` | `seed + 7919` | 8 × `randf_range(0, TAU)` |
| Дальние гряды | `seed + 31337` | на каждую: angle(−0.15…0.15), dist(82…108), radius(16…27), height(15…28), yaw(0…TAU) |
| Лес (ели, затем валуны, один RNG) | `seed*7919 + 17` | ель: x, z, [фильтры], scale, yaw; валун: x, z, [фильтры], scale, yaw |
| Детализация «high» (tree, затем detail, один RNG) | `seed*130363 + 8191` | x, z, [фильтры], variant(randi_range), scale, yaw |
| Растительность «high» (трава, затем папоротник, один RNG) | `seed*104729 + 2718` | x, z, [фильтры], scale, rotation |

Ключевые детали, которые легко потерять:

- отброшенная попытка тратит только вытянутые `x` и `z` — `scale`/`yaw` идут после всех проверок;
- лимиты попыток: ели/валуны `count*60`, детализация `count*100`, растительность `count*80`
  (при исчерпании мир короче — в Godot так же);
- валуны проверяются ещё и против **всех уже стоящих** кругов (`obstacles`: сначала ели, потом валуны)
  по правилу `dist < obstacle.z + radius + 0.5`;
- костёр строится **после** леса и добавляет круг 0.8; порядок `obstacles` = ели → валуны → костёр;
- детализация «high» дополняет базу, не меняя её: `obstacles` и стартовые точки у
  default/medium/low/high совпадают (проверка `test_quality.gd`).

RNG (`godot_rng.py`): PCG32 (`Multiplier = 6364136223846793005`, `inc = (1442695040888963407<<1)|1`),
`randi()` — один вызов pcg32; `randf()` — 2 вызова (proto, потом `sig|0x80000001`) и
`ldexpf(f32(sig), −32 − clz32(proto))`; `randf_range(a,b) = randf()*(b−a)+a`;
`randi_range(a,b)` — `pcg32_boundedrand_r` с порогом `(2³²−bound) % bound`.
Самопроверка сверяет с живым Godot 4.8: `randi()[0..7]`, `randf()[0..7]` при seed 1337 и
8 фаз `randf_range(0, TAU)` при seed 9256 (совпадение точное — эталонные строки живого Godot
являются усечённой записью 32-битных чисел).

## 4. Точность: где double, где float

- `real_t = float`: официальные сборки Godot 4 — однократная точность. Отсюда
  `randf()/randf_range()` возвращают 32-битные значения, `Color`, `Vector2`, `Vector3`,
  `Transform3D` хранят 32-битные компоненты, а `Vector2.distance_to()` и `Color.lerp()`
  считают в float. Именно поэтому `world_gen.py` округляет до single (`f32`) фазы,
  позиции на входе `resolve_position/is_free`, расстояния, радиусы кругов и компоненты цвета.
- Арифметика GDScript (`sin`, `cos`, `sqrt`, сложение/умножение в выражениях) — 64-битная,
  как `Vector3`-обёртки не участвуют. `height_at`, `path_x`, `_slope_at`, `_ground_color`
  считаются в double; в JSON высоты и координаты попадают как double (в меше Godot они
  затем усекаются до float — для UE разницы нет).
- `sqrt` для 32-битного аргумента: `f32(math.sqrt(v))` совпадает с `sqrtf(v)` (двойное
  округление безопасно, т.к. double даёт ≥ 2p+2 бит), так что расстояние и радиусы точны.
- Тригонометрия: Python на Windows и сборка Godot под MSVC используют один и тот же
  UCRT `sin/cos` — значения поразрядно совпадают.

## 5. `world.json`

Схема (порядок и имена фиксированы, `world_gen.py` добавляет только перечисленные ниже поля):

```json
{
  "seed": 1337, "quality": "default", "half_extent": 32.0, "walk_limit": 29.2, "grid_cells": 96,
  "phases": {"a":..,"b":..,"c":..,"d":..,"e":..,"f":..,"g":..,"h":..},
  "terrain": {"row": 97, "step": 0.6666666666666666, "x0": -32.0, "z0": -32.0,
              "heights": [ 9409 ], "colors": [ [r,g,b] x 9409 ]},
  "path": [[x,z] x 97],
  "props": [{"kind":"fir|rock|campfire|grass|fern|tree|detail|ridge","source":"res://…|null",
             "position":[x,y,z],"yaw":градусы,"scale":число, "variant"/"side"/"instance"/…}],
  "starts": {"player":[x,z], "wolf":[x,z]},
  "obstacles": [[x,z] …], "obstacle_radii": [ … ], "obstacle_kinds": ["fir|rock|campfire" …],
  "stats": {"prop_counts":{…},"props_bbox":{…},"height_min":..,"height_max":..,"obstacle_count":..},
  "constants": { … }, "environment": { … }, "far_ground": {"size":420,"y":-2.6},
  "warnings": [ … ], "generator": "unreal/tools/world_gen.py", "godot_source": "scripts/world_chunk.gd"
}
```

Дополнения к схеме и их смысл:

- `obstacle_radii` — радиус круга (в схеме `obstacles` его нет, а `resolve_position`/`is_free`
  без него не воспроизвести); `obstacle_kinds` — для отладки и отсева.
- `props[].kind`: `fir`/`rock`/`campfire` — база; `tree` — 8 крупных елей профиля «high»
  (источники `fir_variant1/2.glb`, `fir.glb`), `detail` — 6 крупных валунов
  (`rock.glb`, `rock_variant1/2.glb`), `grass`/`fern` — экземпляры MultiMesh,
  `ridge` — дальние гряды (+`base_radius`, `height`, `angle`).
- `props[].yaw` — градусы из `rotation.y` Godot (костёр: −0.5 рад → −28.6478898°).
- `starts_y` — высота поверхности в стартовых точках (`place_at` в game.gd сажает актёров на неё).
- `path` — 97 точек осевой линии (шаг `64/96`, не зависит от профиля) для отрисовки/проверки.
- `environment` — небо/туман/солнце/свет костра и материал рельефа из `_build_environment`
  (значения свойств движка, то есть уже `real_t`); туман и тени по профилям — в `quality.gd`.
- Ассеты: `source` — путь `res://` из `model_library.gd` / `assets/high`. Если файла нет
  (как может быть в свежем срезе), в `warnings` попадает запись; `high`-семейство при
  отсутствии модели не ставится вообще — как в Godot.
- Файл компактный, один массив высот и цветов в порядке `iz*row+ix`; 97×97 ≈ 0.8 МБ,
  193×193 ≈ 3 МБ.

Оси и перевод в UE (проверить визуально один раз, дальше не трогать):

- JSON — в системе Godot: X вправо, Y вверх, Z на юг (север — это −Z).
- UE: X вперёд (север), Y вправо, Z вверх, сантиметры:
  `X_UE = −z_G·100`, `Y_UE = x_G·100`, `Z_UE = y_G·100`, `Yaw_UE = −yaw_G`.
- Масштабы моделей (`scale`) и радиусы кругов уже в метрах, как у Godot.

## 6. Границы и известные допущения

- В JSON нет нормалей, индексов, UV и `MultiMesh`-структур: их UE строит сам из `heights`
  и формулы `uv` (см. §2). Треугольная сетка и лицевая сторона — там же.
- `resolve_position`/`is_free` — не физика, а та же аналитика по кругам (`obstacles`), что и
  в Godot: два прохода, порядок кругов = порядок в JSON, входные координаты усекаются до
  float (как `Vector2` в Godot).
- Фоновая земля (`far_ground`: плоскость 420×420 м на y = −2.6) и окружение в UE
  (Lumen/Sky) строятся по блокам `environment`/`far_ground`; в Godot это `PlaneMesh` и
  `WorldEnvironment`.
- Возможные расхождения в последнем разряде: компилятор MSVC может сливать `a*b+c` в FMA
  внутри float-математики `Vector2`/`Color` — тогда расстояние/цвет отличается на ~1 ulp.
  На всех проверенных seed это не меняет ни одного решения генератора (счётчики и круги
  совпадают с ожиданиями `godot/tests`).
- Проверялось по исходникам Godot 4.4 (`variant_utility.cpp`, `math_funcs.h`, `color.h`,
  `random_pcg.*`): привязки `sin/cos/sqrt/smoothstep/lerp` и RNG в 4.4…4.8 не менялись.
