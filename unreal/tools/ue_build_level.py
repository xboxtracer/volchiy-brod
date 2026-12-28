"""Собрать уровень UE из данных генератора мира.

Читает `unreal/Data/world.json` (его пишет `unreal/tools/world_gen.py`, порт
процедурной генерации Godot), создаёт карту `/Game/Maps/Main`: рельеф
(`AVolchiyTerrain`), лес/валуны/костёр из импортированных мешей, небо и свет.

Запуск (headless):

  UnrealEditor-Cmd.exe <Project>.uproject -run=PythonScript \
      -script=unreal/tools/ue_build_level.py -unattended -nopause -nosplash -nullrhi -stdout

Параметры через переменные среды:
  VB_WORLD_JSON  путь к world.json (по умолчанию <repo>/unreal/Data/world.json)
  VB_FOLIAGE_JSON путь к foliage.json (по умолчанию <repo>/unreal/Data/foliage.json)
  VB_MAP_PATH    путь карты (по умолчанию /Game/Maps/Main)
  VB_REPORT      путь отчёта JSON (по умолчанию %TEMP%/ue_build_level.json)
"""

import json
import math
import os

import unreal

REPO_UNREAL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_JSON = os.environ.get(
    "VB_WORLD_JSON", os.path.join(REPO_UNREAL_DIR, "Data", "world.json")
)
FOLIAGE_JSON = os.environ.get(
    "VB_FOLIAGE_JSON", os.path.join(REPO_UNREAL_DIR, "Data", "foliage.json")
)
MAP_PATH = os.environ.get("VB_MAP_PATH", "/Game/Maps/Main")
REPORT_PATH = os.environ.get(
    "VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_build_level.json")
)

MODELS_ROOT = "/Game/Models"
TERRAIN_MATERIAL_DIR = "/Game/World"
TERRAIN_MATERIAL_NAME = "M_TerrainVertexColor"
# Godot-мир задан в метрах; UE работает в сантиметрах.
UE_UNITS_PER_METER = 100.0

# Свет/экспозиция (этап 5). Godot задаёт свет «энергией» (1.25 у солнца) и линейным
# тонмаппером с exposure 1.0; в UE свет в люксах и есть авто-экспозиция. Значения
# подобраны сравнением кадров с эталоном (unreal/tools/ue_tune_look.py) и отчётом
# ue_build_level; переопределяются переменными среды для экспериментов без правки файла.
#
# Экспозиция ЗАФИКСИРОВАНА (min == max): у UE по умолчанию авто-экспозиция по
# гистограмме, и на «нефизическом» солнце (3 лк) она уходила в светлый край диапазона
# и выбеливала кадр. Фиксированный EV 1.0 совпал с эталонной яркостью.
# Цветокоррекция компенсирует плёночный тонмаппер UE (ACES): он обесцвечивает и
# уводит кадр в тепло относительно линейного тонмаппера Godot, поэтому насыщенность
# слегка поднята, а усиление смещено в холод.
SUN_INTENSITY_LUX = float(os.environ.get("VB_SUN_INTENSITY", "3.0"))
EXPOSURE_MIN_EV = float(os.environ.get("VB_EXPOSURE_MIN", "1.0"))
EXPOSURE_MAX_EV = float(os.environ.get("VB_EXPOSURE_MAX", "1.0"))
EXPOSURE_BIAS_EV = float(os.environ.get("VB_EXPOSURE_BIAS", "0.0"))
COLOR_SATURATION = float(os.environ.get("VB_COLOR_SATURATION", "1.15"))
COLOR_CONTRAST = float(os.environ.get("VB_COLOR_CONTRAST", "1.0"))
COLOR_GAIN = [
    float(x) for x in os.environ.get("VB_COLOR_GAIN", "0.93,1.04,1.05").split(",")
]

report = {"map": MAP_PATH, "world_json": WORLD_JSON, "foliage_json": FOLIAGE_JSON,
          "steps": [], "counts": {}, "errors": []}


def log(message):
    unreal.log("[ue_level] " + message)
    report["steps"].append(message)


# --- world.json -------------------------------------------------------------

def load_world():
    with open(WORLD_JSON, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_foliage():
    """Детализация профиля «high» (tree/detail/grass/fern). Нет файла — пусто."""
    if not os.path.isfile(FOLIAGE_JSON):
        return {"props": []}
    with open(FOLIAGE_JSON, "r", encoding="utf-8") as handle:
        return json.load(handle)


def godot_to_ue(position):
    """Godot (x, y=вверх, z) метры -> UE (X=-z, Y=x, Z=y) сантиметры.

    Сохраняет правостороннюю ориентацию Godot: «вперёд» (-Z) становится
    UE-«вперёд» (+X), «вправо» (+X) — UE-«вправо» (+Y).
    """
    gx, gy, gz = position
    return unreal.Vector(
        -gz * UE_UNITS_PER_METER,
        gx * UE_UNITS_PER_METER,
        gy * UE_UNITS_PER_METER,
    )


# --- материалы --------------------------------------------------------------

def find_terrain_material():
    """Материал рельефа ищем, но не создаём: компиляция требует RHI.

    Создаёт и компилирует его `unreal/tools/ue_finalize_level.py` в редакторе.
    """
    path = TERRAIN_MATERIAL_DIR + "/" + TERRAIN_MATERIAL_NAME
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        log("материала %s ещё нет — создаст ue_finalize_level.py в редакторе" % path)
    return material


# --- ассеты -----------------------------------------------------------------

def static_meshes_in_folder(folder):
    result = []
    for asset_path in unreal.EditorAssetLibrary.list_assets(folder, recursive=True):
        data = unreal.EditorAssetLibrary.find_asset_data(asset_path)
        if data and str(data.asset_class_path.asset_name) == "StaticMesh":
            mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
            if mesh is not None:
                result.append(mesh)
    return result


def asset_key_from_source(source):
    """'res://assets/models/fir.glb' или 'assets/models/fir.glb' -> 'fir'."""
    name = os.path.basename(str(source).replace("\\", "/"))
    return os.path.splitext(name)[0]


def resolve_prop_meshes(kind, source):
    if source:
        key = asset_key_from_source(source)
        folder = "%s/%s/StaticMeshes" % (MODELS_ROOT, key)
        meshes = static_meshes_in_folder(folder)
        if meshes:
            return meshes
    if kind == "ridge":
        # Дальние хребты в Godot — процедурные призмы; в UE пока конус-заглушка.
        cone = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cone")
        if cone is not None:
            return [cone]
    return []


def first_mesh_for_kind(props, kind):
    """Первый меш, найденный по источнику пропа данного вида (для ISM-листвы)."""
    for prop in props:
        if prop.get("kind") != kind:
            continue
        meshes = resolve_prop_meshes(kind, prop.get("source") or "")
        if meshes:
            return meshes[0]
    return None


def godot_light_rotation(rot_deg):
    """Godot DirectionalLight3D.rotation (градусы, порядок YXZ) -> Rotator UE.

    Свет светит вдоль -Z узла; оси переводим тем же отображением, что и рельеф:
    UE (X, Y, Z) = (-godot z, godot x, godot y).
    """
    x, y, _z = [math.radians(float(v)) for v in rot_deg]
    vy = math.sin(x)
    vz = -math.cos(x)
    c2, s2 = math.cos(y), math.sin(y)
    wx = vz * s2
    wz = vz * c2
    ux, uy, uz = -wz, wx, vy
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, uz))))
    yaw = math.degrees(math.atan2(uy, ux))
    return unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0)


def _tint(color, alpha=1.0):
    """[0..1]x3 Godot -> unreal.Color 8 бит."""
    return unreal.Color(
        r=int(round(float(color[0]) * 255)),
        g=int(round(float(color[1]) * 255)),
        b=int(round(float(color[2]) * 255)),
        a=int(round(alpha * 255)),
    )


def _build_environment(actor_subsystem, env):
    """Свет, небо, туман и постеффекты UE из блока `environment` world.json.

    Порт `world_chunk.gd:_build_environment` (DirectionalLight + Sky + Environment):
      * солнце — направление и цвет из Godot, помечено «солнцем атмосферы»
        (SkyAtmosphere считает по нему рассеяние и диск);
      * SkyLight — realtime-захват неба, яркость = ambient_light_energy (0.85);
      * SkyAtmosphere — рассеяние Rayleigh/Mie;
      * ExponentialHeightFog — плотность и цвет рассеяния из Godot;
      * PostProcessVolume (unbound) — Lumen GI + отражения явно, свечение выключено
        (в Godot glow не включён), экспозиция зафиксирована по bias/диапазону.
    """
    sun_cfg = env.get("sun") or {}
    sun_rot = godot_light_rotation(sun_cfg.get("rotation_degrees", [-38.0, -32.0, 0.0]))
    sun = actor_subsystem.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0, 0, 3000), sun_rot
    )
    sun.set_actor_label("Sun")
    lc = sun_cfg.get("light_color", [1.0, 0.89, 0.76])
    sun.light_component.set_editor_property("intensity", SUN_INTENSITY_LUX)
    sun.light_component.set_editor_property("light_color", _tint(lc))
    try:
        sun.light_component.set_atmosphere_sun_light(True)
        sun.light_component.set_editor_property("atmosphere_sun_light_index", 0)
        sun.light_component.set_editor_property("cast_shadows_on_atmosphere", True)
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("atmosphere sun: %s" % exc)
    try:
        sun.light_component.set_editor_property("cast_shadows", bool(sun_cfg.get("shadow_enabled", True)))
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("sun shadows: %s" % exc)
    log("солнце: rot=%s (pitch=%.1f yaw=%.1f) energy=%.2f -> intensity=%.1f, atmosphere-sun" % (
        sun_cfg.get("rotation_degrees"), sun_rot.pitch, sun_rot.yaw,
        float(sun_cfg.get("light_energy", 1.25)), SUN_INTENSITY_LUX))

    ambient = float(env.get("ambient_light_energy", 0.85))
    sky = actor_subsystem.spawn_actor_from_class(
        unreal.SkyLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0)
    )
    sky.set_actor_label("SkyLight")
    try:
        sky.light_component.set_editor_property("real_time_capture", True)
        sky.light_component.set_intensity(ambient)
        sky.light_component.set_editor_property("lower_hemisphere_is_black", False)
        sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("skylight: %s" % exc)
    log("небо: SkyLight realtime-захват, ambient=%.2f" % ambient)

    actor_subsystem.spawn_actor_from_class(
        unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    ).set_actor_label("SkyAtmosphere")

    fog_cfg = env.get("fog") or {}
    fog = actor_subsystem.spawn_actor_from_class(
        unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    fog.set_actor_label("HeightFog")
    flc = fog_cfg.get("light_color", [0.55, 0.62, 0.67])
    try:
        fog.component.set_editor_property("fog_density", float(fog_cfg.get("density", 0.011)))
        fog.component.set_editor_property("fog_height_falloff", 0.0)
        fog.component.set_fog_inscattering_color(
            unreal.LinearColor(float(flc[0]), float(flc[1]), float(flc[2]), 1.0)
        )
        fog.component.set_directional_inscattering_color(
            unreal.LinearColor(float(flc[0]), float(flc[1]), float(flc[2]), 1.0)
        )
        log("туман: density=%.4f inscattering=%s" % (float(fog_cfg.get("density", 0.011)), list(flc)))
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("fog: %s" % exc)

    # Постеффекты: Lumen GI и отражения выставлены явно на уровне (в дополнение к
    # DefaultEngine.ini), свечение выключено (Godot glow не включает), экспозиция
    # зафиксирована (min == max, авто по гистограмме выбеливала кадр), плюс лёгкая
    # цветокоррекция против обесцвечивания плёночным тонмаппером UE.
    pp = actor_subsystem.spawn_actor_from_class(
        unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    pp.set_actor_label("VolchiyPostProcess")
    pp.set_editor_property("unbound", True)
    settings = pp.get_editor_property("settings")
    applied = 0
    entries = (
        ("override_dynamic_global_illumination_method", True),
        ("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN),
        ("override_reflection_method", True),
        ("reflection_method", unreal.ReflectionMethod.LUMEN),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.0),
        ("override_auto_exposure_min_brightness", True),
        ("auto_exposure_min_brightness", EXPOSURE_MIN_EV),
        ("override_auto_exposure_max_brightness", True),
        ("auto_exposure_max_brightness", EXPOSURE_MAX_EV),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", EXPOSURE_BIAS_EV),
    )
    if COLOR_SATURATION != 1.0:
        entries += (
            ("override_color_saturation", True),
            ("color_saturation", unreal.Vector4(
                COLOR_SATURATION, COLOR_SATURATION, COLOR_SATURATION, 1.0)),
        )
    if COLOR_CONTRAST != 1.0:
        entries += (
            ("override_color_contrast", True),
            ("color_contrast", unreal.Vector4(
                COLOR_CONTRAST, COLOR_CONTRAST, COLOR_CONTRAST, 1.0)),
        )
    if COLOR_GAIN != [1.0, 1.0, 1.0]:
        entries += (
            ("override_color_gain", True),
            ("color_gain", unreal.Vector4(COLOR_GAIN[0], COLOR_GAIN[1], COLOR_GAIN[2], 1.0)),
        )
    for prop, value in entries:
        try:
            settings.set_editor_property(prop, value)
            applied += 1
        except Exception as exc:  # noqa: BLE001
            report["errors"].append("pp.%s: %s" % (prop, exc))
    pp.set_editor_property("settings", settings)
    log("постеффекты: unbound PostProcessVolume, Lumen GI+отражения, glow off, "
        "экспозиция EV100[%.0f..%.0f] bias=%.1f sat=%.2f contrast=%.2f gain=%s (применено %d/%d)" % (
            EXPOSURE_MIN_EV, EXPOSURE_MAX_EV, EXPOSURE_BIAS_EV, COLOR_SATURATION,
            COLOR_CONTRAST, COLOR_GAIN, applied, len(entries)))
    report["environment"] = {
        "sun_intensity": SUN_INTENSITY_LUX,
        "exposure_min_ev": EXPOSURE_MIN_EV,
        "exposure_max_ev": EXPOSURE_MAX_EV,
        "exposure_bias_ev": EXPOSURE_BIAS_EV,
        "color_saturation": COLOR_SATURATION,
        "color_contrast": COLOR_CONTRAST,
        "color_gain": COLOR_GAIN,
        "ambient": ambient,
        "fog_density": float(fog_cfg.get("density", 0.011)),
    }


# --- уровень ----------------------------------------------------------------

def build():
    world = load_world()
    log("world.json: seed=%s quality=%s props=%d"
        % (world.get("seed"), world.get("quality"), len(world.get("props", []))))

    # Карта: если уже существует — открываем её и чистим; иначе создаём пустую.
    # new_blank_map поверх уже загруженной Main конфликтует по имени пакета и
    # сохраняет пустую карту (проверено ue_probe_map.py: total=0).
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH):
        unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
        for existing in actor_subsystem.get_all_level_actors():
            actor_subsystem.destroy_actor(existing)
        log("карта открыта и очищена: %s" % MAP_PATH)
    else:
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        log("карта создана заново: %s" % MAP_PATH)

    terrain_material = find_terrain_material()

    # Рельеф.
    terrain = actor_subsystem.spawn_actor_from_class(
        unreal.VolchiyTerrain, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    terrain.set_actor_label("VolchiyTerrain")
    if terrain_material is not None:
        terrain.set_editor_property("terrain_material", terrain_material)
    terrain.set_editor_property("world_json_path", WORLD_JSON)
    ok = terrain.rebuild_from_world_json()
    report["counts"]["terrain_vertices"] = terrain.get_editor_property("vertex_count")
    log("рельеф: %s, вершин %s" % (ok, report["counts"]["terrain_vertices"]))

    # Реальные коллайдеры мира (этап «физика»): каждый круг препятствия из
    # world.json становится невидимой капсулой, граница участка — стенками.
    # Столкновения ведёт движок (CharacterMovement), а не расчёт в данных.
    blockers = actor_subsystem.spawn_actor_from_class(
        unreal.VolchiyBlockers, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    if blockers is not None:
        blockers.set_actor_label("VolchiyBlockers")
        blockers.set_editor_property("world_json_path", WORLD_JSON)
        blockers_ok = blockers.rebuild_from_world_json()
        report["counts"]["physics_blockers"] = blockers.get_blocker_count()
        report["counts"]["boundary_walls"] = blockers.get_wall_count()
        log("коллайдеры: %s — капсул %d, стенок %d" % (
            blockers_ok, blockers.get_blocker_count(), blockers.get_wall_count()))
    else:
        report["errors"].append("не создался VolchiyBlockers")

    # Дальняя земля (Godot: плоскость size x size на высоте y).
    far = world.get("far_ground") or {}
    if far:
        plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
        if plane is not None:
            size_cm = float(far.get("size", 420.0)) * UE_UNITS_PER_METER
            z_cm = float(far.get("y", 0.0)) * UE_UNITS_PER_METER
            ground = actor_subsystem.spawn_actor_from_class(
                unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, z_cm), unreal.Rotator(0, 0, 0)
            )
            ground.set_actor_label("FarGround")
            ground.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            ground.static_mesh_component.set_static_mesh(plane)
            ground.set_actor_scale3d(unreal.Vector(size_cm / 100.0, size_cm / 100.0, 1.0))
            ground.static_mesh_component.set_cast_shadow(False)
            # Материал дальней земли, если он уже создан (иначе — финализация в редакторе).
            ground_material = unreal.EditorAssetLibrary.load_asset("/Game/World/M_FarGround")
            if ground_material is not None:
                ground.static_mesh_component.set_material(0, ground_material)
            log("дальняя земля: %.0f x %.0f м на Z=%.1f м" % (
                float(far.get("size", 420.0)), float(far.get("size", 420.0)),
                float(far.get("y", 0.0))))

    # Свет, небо, туман и постеффекты — параметры берём из world.json (Godot Environment).
    _build_environment(actor_subsystem, world.get("environment") or {})

    # Растительность, валуны, костёр. Плюс детализация профиля «high» из foliage.json
    # (высокодетальные ели/валуны — tree/detail; трава и папоротник идут в отдельный
    # ISM-актёр ниже, а не отдельными статик-меш-актёрами).
    base_props = world.get("props", [])
    foliage_props = load_foliage().get("props", [])
    log("world.json: seed=%s quality=%s props=%d; foliage: props=%d"
        % (world.get("seed"), world.get("quality"), len(base_props), len(foliage_props)))

    mesh_cache = {}
    unknown_sources = set()
    spawn_errors = []
    spawned = 0
    for prop in list(base_props) + list(foliage_props):
        kind = prop.get("kind", "")
        if kind in ("grass", "fern"):
            continue  # листва — в AVolchiyFoliage (Instanced Static Mesh)
        source = prop.get("source") or ""
        cache_key = (kind, source)
        if cache_key not in mesh_cache:
            mesh_cache[cache_key] = resolve_prop_meshes(kind, source)
            if not mesh_cache[cache_key]:
                unknown_sources.add("%s/%s" % (kind, source or "-"))
        meshes = mesh_cache[cache_key]
        if not meshes:
            continue
        location = godot_to_ue(prop["position"])
        yaw = -float(prop.get("yaw", 0.0))
        if kind == "ridge":
            # Конус движка: база radius 50, высота 100, центр на середине высоты.
            h_cm = float(prop.get("height", 1.0)) * UE_UNITS_PER_METER
            r_cm = float(prop.get("base_radius", 1.0)) * UE_UNITS_PER_METER
            scale3d = unreal.Vector(r_cm / 50.0, r_cm / 50.0, h_cm / 100.0)
            location = unreal.Vector(location.x, location.y, location.z + h_cm / 2.0)
        else:
            scale = float(prop.get("scale", 1.0))
            scale3d = unreal.Vector(scale, scale, scale)
        for mesh in meshes:
            try:
                actor = actor_subsystem.spawn_actor_from_class(
                    # Только именованные аргументы: позиционный порядок Rotator
                    # в Python-биндинге не (roll, pitch, yaw), и поворот молча
                    # уходил в pitch (проверено ue_probe_level.py).
                    unreal.StaticMeshActor, location, unreal.Rotator(yaw=yaw)
                )
            except Exception as exc:  # noqa: BLE001
                spawn_errors.append("%s: %s" % (kind, exc))
                continue
            if actor is None:
                spawn_errors.append("%s: spawn вернул None" % kind)
                continue
            component = actor.static_mesh_component
            component.set_mobility(unreal.ComponentMobility.MOVABLE)
            component.set_static_mesh(mesh)
            actor.set_actor_label("%s_%d" % (kind or "prop", spawned))
            actor.set_actor_scale3d(scale3d)
            spawned += 1
    report["counts"]["prop_actors"] = spawned
    report["counts"]["mesh_sources"] = {
        "%s/%s" % key: len(value) for key, value in mesh_cache.items()
    }
    if unknown_sources:
        report["errors"].append("нет мешей для источников: %s" % sorted(unknown_sources))
    if spawn_errors:
        report["errors"].append("ошибки спавна: %s" % spawn_errors[:8])
    log("объектов размещено: %d" % spawned)

    # Листва профиля «high» — трава и папоротник одним Instanced Static Mesh актёром
    # (в Godot это два MultiMeshInstance3D, 620 и 140 инстансов).
    foliage = actor_subsystem.spawn_actor_from_class(
        unreal.VolchiyFoliage, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    foliage.set_actor_label("VolchiyFoliage")
    foliage.set_editor_property("world_json_path", FOLIAGE_JSON)
    for kind, prop_name in (("grass", "grass_mesh"), ("fern", "fern_mesh")):
        mesh = first_mesh_for_kind(foliage_props, kind)
        if mesh is not None:
            foliage.set_editor_property(prop_name, mesh)
    foliage_ok = foliage.rebuild_from_world_json()
    report["counts"]["foliage_grass"] = foliage.get_grass_count()
    report["counts"]["foliage_fern"] = foliage.get_fern_count()
    log("листва: %s — трава %d, папоротник %d"
        % (foliage_ok, report["counts"]["foliage_grass"], report["counts"]["foliage_fern"]))

    # Стартовая точка героя (godot starts.player -> PlayerStart).
    starts = world.get("starts") or {}
    player_start = starts.get("player")
    if player_start:
        px, pz = float(player_start[0]), float(player_start[1])
        start_loc = godot_to_ue([px, 0.0, pz])
        start_loc.z = terrain.height_at(start_loc.x, start_loc.y)
        player_start_actor = actor_subsystem.spawn_actor_from_class(
            unreal.PlayerStart, start_loc, unreal.Rotator(yaw=0.0)
        )
        player_start_actor.set_actor_label("PlayerStart")
        log("PlayerStart: godot(%.2f, %.2f) -> UE(%.0f, %.0f, %.0f)" % (
            px, pz, start_loc.x, start_loc.y, start_loc.z))
    else:
        report["errors"].append("в world.json нет starts.player")

    # Сохранить карту.
    saved = unreal.EditorLoadingAndSavingUtils.save_map(
        unreal.EditorLevelLibrary.get_editor_world(), MAP_PATH
    )
    log("карта сохранена: %s -> %s" % (MAP_PATH, saved))
    report["counts"]["level_actors"] = len(unreal.EditorLevelLibrary.get_all_level_actors())


build()

with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False)
print(json.dumps(report, ensure_ascii=False)[:3000])
