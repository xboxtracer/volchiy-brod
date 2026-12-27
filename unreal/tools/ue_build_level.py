"""Собрать уровень UE из данных генератора мира.

Читает `unreal/Data/world.json` (его пишет `unreal/tools/world_gen.py`, порт
процедурной генерации Godot), создаёт карту `/Game/Maps/Main`: рельеф
(`AVolchiyTerrain`), лес/валуны/костёр из импортированных мешей, небо и свет.

Запуск (headless):

  UnrealEditor-Cmd.exe <Project>.uproject -run=PythonScript \
      -script=unreal/tools/ue_build_level.py -unattended -nopause -nosplash -nullrhi -stdout

Параметры через переменные среды:
  VB_WORLD_JSON  путь к world.json (по умолчанию <repo>/unreal/Data/world.json)
  VB_MAP_PATH    путь карты (по умолчанию /Game/Maps/Main)
  VB_REPORT      путь отчёта JSON (по умолчанию %TEMP%/ue_build_level.json)
"""

import json
import os

import unreal

REPO_UNREAL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_JSON = os.environ.get(
    "VB_WORLD_JSON", os.path.join(REPO_UNREAL_DIR, "Data", "world.json")
)
MAP_PATH = os.environ.get("VB_MAP_PATH", "/Game/Maps/Main")
REPORT_PATH = os.environ.get(
    "VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_build_level.json")
)

MODELS_ROOT = "/Game/Models"
TERRAIN_MATERIAL_DIR = "/Game/World"
TERRAIN_MATERIAL_NAME = "M_TerrainVertexColor"

report = {"map": MAP_PATH, "world_json": WORLD_JSON, "steps": [], "counts": {}, "errors": []}


def log(message):
    unreal.log("[ue_level] " + message)
    report["steps"].append(message)


# --- world.json -------------------------------------------------------------

def load_world():
    with open(WORLD_JSON, "r", encoding="utf-8") as handle:
        return json.load(handle)


def godot_to_ue(position):
    """Godot (x, y=вверх, z) -> UE (X=x, Y=z, Z=y)."""
    gx, gy, gz = position
    return unreal.Vector(gx, gz, gy)


# --- материалы --------------------------------------------------------------

def ensure_terrain_material():
    path = TERRAIN_MATERIAL_DIR + "/" + TERRAIN_MATERIAL_NAME
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        factory = unreal.MaterialFactoryNew()
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            TERRAIN_MATERIAL_NAME, TERRAIN_MATERIAL_DIR, unreal.Material, factory
        )
        vertex_color = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionVertexColor, -420, 0
        )
        unreal.MaterialEditingLibrary.connect_material_property(
            vertex_color, "RGB", unreal.MaterialProperty.MP_BASE_COLOR
        )
        roughness = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionConstant, -420, 180
        )
        roughness.set_editor_property("r", 0.96)
        unreal.MaterialEditingLibrary.connect_material_property(
            roughness, "", unreal.MaterialProperty.MP_ROUGHNESS
        )
        unreal.MaterialEditingLibrary.recompile_material(material)
        unreal.EditorAssetLibrary.save_loaded_asset(material)
        log("создан материал рельефа " + path)
    # Первый проход: двусторонний, чтобы исключить вопрос об обходе вершин.
    material.set_editor_property("two_sided", True)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)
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


def resolve_prop_meshes(source):
    key = asset_key_from_source(source)
    folder = "%s/%s/StaticMeshes" % (MODELS_ROOT, key)
    return static_meshes_in_folder(folder)


# --- уровень ----------------------------------------------------------------

def build():
    world = load_world()
    log("world.json: seed=%s quality=%s props=%d"
        % (world.get("seed"), world.get("quality"), len(world.get("props", []))))

    # Новая карта вместо старой.
    unreal.EditorLoadingAndSavingUtils.new_blank_map(True)

    terrain_material = ensure_terrain_material()

    # Рельеф.
    terrain = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.VolchiyTerrain, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    terrain.set_editor_property("terrain_material", terrain_material)
    terrain.set_editor_property("world_json_path", WORLD_JSON)
    ok = terrain.rebuild_from_world_json()
    report["counts"]["terrain_vertices"] = terrain.get_editor_property("vertex_count")
    log("рельеф: %s, вершин %s" % (ok, report["counts"]["terrain_vertices"]))

    # Свет и небо.
    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(-38.0, -32.0, 0.0)
    )
    sun.light_component.set_editor_property("intensity", 4.0)
    sun.light_component.set_editor_property(
        "light_color", unreal.Color(r=255, g=227, b=194, a=255)
    )
    unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0)
    )
    unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    log("свет: DirectionalLight + SkyLight + SkyAtmosphere + HeightFog")

    # Растительность, валуны, костёр.
    mesh_cache = {}
    unknown_sources = set()
    spawned = 0
    for prop in world.get("props", []):
        source = prop.get("source", "")
        if source not in mesh_cache:
            mesh_cache[source] = resolve_prop_meshes(source)
            if not mesh_cache[source]:
                unknown_sources.add(source)
        meshes = mesh_cache[source]
        if not meshes:
            continue
        location = godot_to_ue(prop["position"])
        yaw = -float(prop.get("yaw", 0.0))
        scale = float(prop.get("scale", 1.0))
        for mesh in meshes:
            actor = unreal.EditorLevelLibrary.spawn_actor_from_object(
                mesh, location, unreal.Rotator(0.0, yaw, 0.0)
            )
            if actor is not None:
                actor.set_actor_label("%s_%d" % (asset_key_from_source(source), spawned))
                actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
                spawned += 1
    report["counts"]["prop_actors"] = spawned
    if unknown_sources:
        report["errors"].append("нет мешей для источников: %s" % sorted(unknown_sources))
    log("объектов размещено: %d" % spawned)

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
