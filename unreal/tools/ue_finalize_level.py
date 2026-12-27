"""Финальная отделка уровня в редакторе: материалы и их компиляция.

Компиляция материалов требует RHI, поэтому в headless-сборке
(`unreal/tools/ue_build_level.py`) материалы не создаются. Этот шаг достраивает
их в полноценном редакторе: создаёт/ремонтирует материалы рельефа и дальней
земли, назначает их актёрам карты и сохраняет ассеты и карту.

Запускать в редакторе (через `Content/Python/init_unreal.py` и переменную
`VB_CAPTURE_SCRIPT`) или вызывать `run()` из `ue_capture.py`.

Переменные среды:
  VB_WORLD_JSON  world.json (по умолчанию <repo>/unreal/Data/world.json)
  VB_MAP_PATH    путь карты (по умолчанию /Game/Maps/Main)
"""

import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD_JSON = os.environ.get(
    "VB_WORLD_JSON", os.path.join(os.path.dirname(HERE), "Data", "world.json")
)
MAP_PATH = os.environ.get("VB_MAP_PATH", "/Game/Maps/Main")
WORLD_DIR = "/Game/World"

TERRAIN_MATERIAL = "M_TerrainVertexColor"
GROUND_MATERIAL = "M_FarGround"
FOLIAGE_MATERIAL = "M_Foliage"
TERRAIN_LABEL = "VolchiyTerrain"
FAR_GROUND_LABEL = "FarGround"
FOLIAGE_LABEL = "VolchiyFoliage"


def _log(message):
    unreal.log("[ue_finalize] " + message)


def _average_ground_color():
    """Цвет дальней земли: albedo из world.json (иначе средний цвет рельефа)."""
    try:
        with open(WORLD_JSON, "r", encoding="utf-8") as handle:
            world = json.load(handle)
        albedo = world.get("environment", {}).get("far_ground", {}).get("albedo")
        if albedo:
            return tuple(round(float(v), 4) for v in albedo[:3])
    except Exception:  # noqa: BLE001
        pass
    try:
        with open(WORLD_JSON, "r", encoding="utf-8") as handle:
            colors = json.load(handle)["terrain"]["colors"]
    except Exception:  # noqa: BLE001
        return (0.28, 0.32, 0.26)
    if not colors:
        return (0.28, 0.32, 0.26)
    n = len(colors)
    sums = [0.0, 0.0, 0.0]
    for rgb in colors:
        for i in range(3):
            sums[i] += float(rgb[i])
    return tuple(round(s / n, 4) for s in sums)


def _load_or_create(name):
    path = WORLD_DIR + "/" + name
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is not None:
        return material, False
    factory = unreal.MaterialFactoryNew()
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, WORLD_DIR, unreal.Material, factory
    )
    return material, True


def _connect_roughness(material, value, x=380, y=0):
    rough = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant, x, y
    )
    rough.set_editor_property("r", value)
    unreal.MaterialEditingLibrary.connect_material_property(
        rough, "", unreal.MaterialProperty.MP_ROUGHNESS
    )


def ensure_terrain_material():
    """Вершинные цвета -> BaseColor (рельеф и растительность)."""
    material, created = _load_or_create(TERRAIN_MATERIAL)
    if created:
        vertex_color = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionVertexColor, -400, 0
        )
        unreal.MaterialEditingLibrary.connect_material_property(
            vertex_color, "RGB", unreal.MaterialProperty.MP_BASE_COLOR
        )
        _connect_roughness(material, 0.95)
        material.set_editor_property("two_sided", True)
        unreal.MaterialEditingLibrary.recompile_material(material)
        unreal.EditorAssetLibrary.save_loaded_asset(material)
        _log("материал рельефа создан и скомпилирован: %s/%s" % (WORLD_DIR, TERRAIN_MATERIAL))
    else:
        # Существующий материал не трогаем: перекомпиляция сбрасывает кэш
        # шейдеров, и кадр до готовности покажет дефолтный WorldGridMaterial.
        _log("материал рельефа уже есть: %s/%s" % (WORLD_DIR, TERRAIN_MATERIAL))
    return material


def ensure_ground_material(color):
    """Ровный цвет для дальней земли."""
    material, created = _load_or_create(GROUND_MATERIAL)
    if created:
        constant = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionConstant3Vector, -400, 0
        )
        constant.set_editor_property(
            "constant", unreal.LinearColor(color[0], color[1], color[2], 1.0)
        )
        unreal.MaterialEditingLibrary.connect_material_property(
            constant, "", unreal.MaterialProperty.MP_BASE_COLOR
        )
        _connect_roughness(material, 0.98)
        unreal.MaterialEditingLibrary.recompile_material(material)
        unreal.EditorAssetLibrary.save_loaded_asset(material)
        _log("материал дальней земли создан и скомпилирован: %s/%s цвет=%s"
             % (WORLD_DIR, GROUND_MATERIAL, str(color)))
    else:
        _log("материал дальней земли уже есть: %s/%s" % (WORLD_DIR, GROUND_MATERIAL))
    return material


def ensure_foliage_material():
    """Двусторонний материал листвы (порт foliage.gdshader: base_color->tip_color).

    Шейдер в Godot смешивает base/tip по высоте травинки; здесь для простоты берём
    усреднённый зелёный цвет — градиент по высоте в один материал-константу не влезает.
    """
    material, created = _load_or_create(FOLIAGE_MATERIAL)
    if created:
        constant = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionConstant3Vector, -400, 0
        )
        # Среднее base_color (0.13,0.27,0.17) и tip_color (0.35,0.52,0.23).
        constant.set_editor_property(
            "constant", unreal.LinearColor(0.22, 0.38, 0.20, 1.0)
        )
        unreal.MaterialEditingLibrary.connect_material_property(
            constant, "", unreal.MaterialProperty.MP_BASE_COLOR
        )
        _connect_roughness(material, 0.96)
        material.set_editor_property("two_sided", True)
        unreal.MaterialEditingLibrary.recompile_material(material)
        unreal.EditorAssetLibrary.save_loaded_asset(material)
        _log("материал листвы создан и скомпилирован: %s/%s" % (WORLD_DIR, FOLIAGE_MATERIAL))
    else:
        _log("материал листвы уже есть: %s/%s" % (WORLD_DIR, FOLIAGE_MATERIAL))
    return material


def _find_actor(label):
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if actor.get_actor_label() == label:
            return actor
    return None


NANITE_MODELS = ("fir", "fir_variant1", "fir_variant2", "rock",
                 "rock_variant1", "rock_variant2")


def ensure_nanite():
    """Включить Nanite у статики леса и валунов (этап 5).

    Godot-эталон Nanite не использует — это улучшение UE: плотная геометрия рисуется
    без LOD и поп-ина. Скелетные меши (герой/волк/рыцарь) и листва (grass/fern — ISM)
    пропускаются. Требует полноценный редактор (StaticMeshEditorSubsystem).
    """
    subsystem = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if subsystem is None:
        return ["нет StaticMeshEditorSubsystem — нужен полноценный редактор"]
    done = []
    for key in NANITE_MODELS:
        folder = "/Game/Models/%s/StaticMeshes" % key
        for asset_path in unreal.EditorAssetLibrary.list_assets(folder, recursive=False):
            data = unreal.EditorAssetLibrary.find_asset_data(asset_path)
            if not data or str(data.asset_class_path.asset_name) != "StaticMesh":
                continue
            mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
            if mesh is None:
                continue
            try:
                if bool(mesh.has_valid_nanite_data()):
                    done.append("%s(уже)" % key)
                    continue
                settings = subsystem.get_nanite_settings(mesh)
                settings.set_editor_property("enabled", True)
                subsystem.set_nanite_settings(mesh, settings, True)
                unreal.EditorAssetLibrary.save_loaded_asset(mesh)
                if have_nanite(mesh):
                    done.append("%s(вкл)" % key)
                else:
                    done.append("%s(не собралось)" % key)
            except Exception as exc:  # noqa: BLE001
                done.append("%s!%s" % (key, exc))
    return done


def have_nanite(mesh):
    try:
        return bool(mesh.has_valid_nanite_data())
    except Exception:  # noqa: BLE001
        return False


def run():
    """Создать материалы, назначить их актёрам и сохранить карту."""
    report = {"materials": [], "assigned": [], "errors": []}

    ground_color = _average_ground_color()
    try:
        terrain_material = ensure_terrain_material()
        report["materials"].append(TERRAIN_MATERIAL)
    except Exception as exc:  # noqa: BLE001
        terrain_material = None
        report["errors"].append("terrain material: %s" % exc)
    try:
        ground_material = ensure_ground_material(ground_color)
        report["materials"].append(GROUND_MATERIAL)
    except Exception as exc:  # noqa: BLE001
        ground_material = None
        report["errors"].append("ground material: %s" % exc)
    try:
        foliage_material = ensure_foliage_material()
        report["materials"].append(FOLIAGE_MATERIAL)
    except Exception as exc:  # noqa: BLE001
        foliage_material = None
        report["errors"].append("foliage material: %s" % exc)

    terrain = _find_actor(TERRAIN_LABEL)
    if terrain is not None and terrain_material is not None:
        try:
            terrain.set_editor_property("terrain_material", terrain_material)
            ok = terrain.rebuild_from_world_json()
            report["assigned"].append("terrain(rebuild=%s)" % ok)
        except Exception as exc:  # noqa: BLE001
            report["errors"].append("terrain assign: %s" % exc)
    elif terrain is None:
        report["errors"].append("нет актёра %s" % TERRAIN_LABEL)

    ground = _find_actor(FAR_GROUND_LABEL)
    if ground is not None and ground_material is not None:
        try:
            ground.static_mesh_component.set_material(0, ground_material)
            report["assigned"].append("far_ground")
        except Exception as exc:  # noqa: BLE001
            report["errors"].append("far ground assign: %s" % exc)
    elif ground is None:
        report["errors"].append("нет актёра %s" % FAR_GROUND_LABEL)

    # Дальние хребты — заглушки-конусы: тем же материалом, что и дальняя земля,
    # чтобы силуэт не выделялся чёрным.
    if ground_material is not None:
        ridges = 0
        for actor in unreal.EditorLevelLibrary.get_all_level_actors():
            if str(actor.get_actor_label()).startswith("ridge"):
                try:
                    actor.static_mesh_component.set_material(0, ground_material)
                    ridges += 1
                except Exception:  # noqa: BLE001
                    pass
        report["assigned"].append("ridges:%d" % ridges)

    # Материал листвы — на ISM-актёр травы/папоротника.
    foliage = _find_actor(FOLIAGE_LABEL)
    if foliage is not None and foliage_material is not None:
        try:
            foliage.set_editor_property("foliage_material", foliage_material)
            foliage.apply_foliage_material()
            report["assigned"].append("foliage(grass=%d,fern=%d)"
                                      % (foliage.get_grass_count(), foliage.get_fern_count()))
        except Exception as exc:  # noqa: BLE001
            report["errors"].append("foliage assign: %s" % exc)
    elif foliage is None:
        report["errors"].append("нет актёра %s" % FOLIAGE_LABEL)

    # Nanite у статики леса/валунов (этап 5).
    try:
        report["nanite"] = ensure_nanite()
        _log("Nanite: %s" % ", ".join(report["nanite"]))
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("nanite: %s" % exc)

    # Защита: без открытой карты save_map затрёт Main пустым миром
    # (в headless-режиме карта не загружается автоматически). Не сохраняем,
    # если не нашли рельеф — пусть лучше упадёт понятной ошибкой.
    if terrain is None:
        report["errors"].append(
            "нет актёра %s: карта не открыта, сохранение пропущено" % TERRAIN_LABEL
        )
        _log("итог: %s" % json.dumps(report, ensure_ascii=False))
        return report

    try:
        world = unreal.EditorLevelLibrary.get_editor_world()
        saved = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH)
        report["saved"] = bool(saved)
    except Exception as exc:  # noqa: BLE001
        report["errors"].append("save map: %s" % exc)

    _log("итог: %s" % json.dumps(report, ensure_ascii=False))
    return report


if __name__ == "__main__":
    run()
