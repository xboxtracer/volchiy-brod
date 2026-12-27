"""Паритетный тест подачи сцены (этап 5) в PIE: листва ISM, качество, уровень.

Запуск (полноценный редактор, нужен RHI):
  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_test_render.py
  $env:VB_SHOT_DIR       = <каталог для отчёта>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1280 -ResY=720

Числа — из godot world_chunk.gd (HIGH_GRASS_COUNT=620, HIGH_FERN_COUNT=140;
детализация только при качестве «high») и из собранного уровня (рельеф 96x96,
пропы базового мира + high detail из foliage.json).

Тест ничего не меняет в проекте: только читает уровень и переключает качество,
возвращая исходное значение в конце.
"""

import json
import os
import re

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)
OUT = os.path.join(SHOT_DIR, "ue_test_render.json")

EXPECTED_GRASS = 620
EXPECTED_FERN = 140
EXPECTED_TERRAIN_VERTS = 9409  # 97 x 97 (профиль default)

CHECKS = []
CTX = {}
STATE = {"n": 0, "wait": 0, "idx": 0, "sub": "enter", "started": False, "frozen": False}
HANDLE = {"value": None}


def check(name, ok, detail=""):
    if isinstance(detail, (tuple, list)):
        detail = ", ".join(str(x) for x in detail)
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log("[ue_test_render] %s: %s%s" % (name, "OK" if ok else "FAIL",
                                              "" if not detail else " (%s)" % detail))


def _subsystem():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _pie_world():
    worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
    return worlds[0] if worlds else None


def gm():
    world = _pie_world()
    return unreal.GameplayStatics.get_game_mode(world) if world else None


def _actors(cls):
    world = _pie_world()
    if world is None:
        return []
    return list(unreal.GameplayStatics.get_all_actors_of_class(world, cls))


def meta_field(key):
    match = re.search(r"%s=([^\s]+)" % key, gm().debug_meta())
    return match.group(1) if match else "?"


# ---------------------------------------------------------------------------
# шаги
# ---------------------------------------------------------------------------

def enter_startup(_):
    CTX["gm"] = gm()
    check("GameMode найден", CTX["gm"] is not None)
    terrain = _actors(unreal.VolchiyTerrain)
    foliage = _actors(unreal.VolchiyFoliage)
    CTX["terrain"] = terrain[0] if terrain else None
    CTX["foliage"] = foliage[0] if foliage else None
    check("актёр рельефа один", len(terrain) == 1, len(terrain))
    check("актёр листвы один", len(foliage) == 1, len(foliage))
    if CTX["terrain"] is not None:
        verts = CTX["terrain"].get_editor_property("vertex_count")
        check("рельеф 96x96: %d вершин" % EXPECTED_TERRAIN_VERTS,
              verts == EXPECTED_TERRAIN_VERTS, verts)
    if CTX["foliage"] is not None:
        check("листва: травы %d" % EXPECTED_GRASS,
              CTX["foliage"].get_grass_count() == EXPECTED_GRASS,
              CTX["foliage"].get_grass_count())
        check("листва: папоротников %d" % EXPECTED_FERN,
              CTX["foliage"].get_fern_count() == EXPECTED_FERN,
              CTX["foliage"].get_fern_count())
        check("листва: материал задан",
              CTX["foliage"].get_editor_property("foliage_material") is not None)
    props = _actors(unreal.StaticMeshActor)
    CTX["prop_count"] = len(props)
    check("пропы мира и high detail размещены (>= 70)",
          len(props) >= 70, len(props))

    # Свет, небо, туман, постеффекты (этап 5).
    suns = _actors(unreal.DirectionalLight)
    skylights = _actors(unreal.SkyLight)
    skies = _actors(unreal.SkyAtmosphere)
    fogs = _actors(unreal.ExponentialHeightFog)
    volumes = _actors(unreal.PostProcessVolume)
    check("солнце одно", len(suns) == 1, len(suns))
    check("SkyLight один", len(skylights) == 1, len(skylights))
    check("SkyAtmosphere одна", len(skies) == 1, len(skies))
    check("туман один", len(fogs) == 1, len(fogs))
    check("постэффекты: одна unbound-сфера", len(volumes) == 1, len(volumes))
    if suns:
        sunny = bool(suns[0].light_component.get_editor_property("atmosphere_sun_light"))
        check("солнце помечено как солнце атмосферы", sunny)
    if skylights:
        rtc = bool(skylights[0].light_component.get_editor_property("real_time_capture"))
        check("SkyLight: realtime-захват неба", rtc)
    if volumes:
        volume = volumes[0]
        check("PostProcessVolume unbound", bool(volume.get_editor_property("unbound")))
        pp = volume.get_editor_property("settings")
        check("постэффекты: Lumen GI",
              pp.get_editor_property("dynamic_global_illumination_method")
              == unreal.DynamicGlobalIlluminationMethod.LUMEN,
              pp.get_editor_property("dynamic_global_illumination_method"))
        check("постэффекты: Lumen отражения",
              pp.get_editor_property("reflection_method") == unreal.ReflectionMethod.LUMEN,
              pp.get_editor_property("reflection_method"))
        check("постэффекты: свечение выключено (как в Godot)",
              abs(float(pp.get_editor_property("bloom_intensity"))) < 1e-4,
              pp.get_editor_property("bloom_intensity"))
        # Тон: экспозиция зафиксирована (min == max), а не авто по гистограмме — иначе
        # кадр выбеливается относительно линейного тонмаппера Godot.
        exp_min = float(pp.get_editor_property("auto_exposure_min_brightness"))
        exp_max = float(pp.get_editor_property("auto_exposure_max_brightness"))
        check("постэффекты: экспозиция зафиксирована (min == max)",
              abs(exp_min - exp_max) < 1e-3, (exp_min, exp_max))
        check("постэффекты: экспозиция задана override-флагами",
              bool(pp.get_editor_property("override_auto_exposure_min_brightness"))
              and bool(pp.get_editor_property("override_auto_exposure_max_brightness")))
        sat = pp.get_editor_property("color_saturation")
        check("постэффекты: насыщенность восстановлена (>= 1.0)",
              bool(pp.get_editor_property("override_color_saturation"))
              and float(sat.x) >= 1.0, float(sat.x))
    if fogs:
        density = float(fogs[0].component.get_editor_property("fog_density"))
        check("туман: плотность из пресета (0.009..0.013)",
              0.008 < density < 0.014, density)

    # Nanite у статики (лес, валуны) — проверяем по мешам, назначенным актёрам уровня
    # (они уже загружены; прямой load_asset сразу после старта редактора гоняется с
    # реестром ассетов и может вернуть None).
    nanite_names = []
    for actor in props:
        try:
            mesh = actor.static_mesh_component.get_editor_property("static_mesh")
        except Exception:  # noqa: BLE001
            mesh = None
        if mesh is None:
            continue
        name = str(mesh.get_name())
        if name not in nanite_names and bool(mesh.has_valid_nanite_data()):
            nanite_names.append(name)
    check("Nanite включён у статики леса/валунов (>= 2)",
          len(nanite_names) >= 2, ",".join(sorted(nanite_names)))

    mat = None
    if CTX["foliage"] is not None:
        mat = CTX["foliage"].get_editor_property("foliage_material")
    check("материал листвы назначен (M_Foliage)",
          mat is not None and "M_Foliage" in str(mat.get_name()),
          mat.get_name() if mat is not None else "нет")
    if mat is not None:
        check("материал листвы двусторонний",
              bool(mat.get_editor_property("two_sided")))
    CTX["quality_was"] = meta_field("quality")
    # Автосейв выключаем и морозим мир: редактор на первых кадрах ~3 FPS,
    # волк в реальном времени успевает дойти и убить героя.
    CTX["autosave_was"] = (meta_field("autosave") == "1")
    CTX["gm"].set_autosave_enabled(False)
    return 3


def verify_startup(_):
    pass


def enter_medium(_):
    CTX["gm"].set_quality("medium", False)
    CTX["medium_visible"] = CTX["foliage"].is_detail_visible()
    CTX["medium_applied"] = CTX["gm"].debug_quality_applied()


def verify_medium(_):
    check("качество medium: листва скрыта", CTX["medium_visible"] is False)
    check("качество medium: отчёт foliage=0/1",
          "foliage=0/1" in CTX["medium_applied"], CTX["medium_applied"])
    check("качество medium: масштабируемость sg=1",
          "sg=1" in CTX["medium_applied"], CTX["medium_applied"])


def enter_low(_):
    CTX["gm"].set_quality("low", False)
    CTX["low_visible"] = CTX["foliage"].is_detail_visible()
    CTX["low_applied"] = CTX["gm"].debug_quality_applied()


def verify_low(_):
    check("качество low: листва тоже скрыта", CTX["low_visible"] is False)
    check("качество low: масштабируемость sg=0",
          "sg=0" in CTX["low_applied"], CTX["low_applied"])
    check("качество low: масштаб 0.80", "scale=0.80" in CTX["low_applied"],
          CTX["low_applied"])


def enter_high(_):
    CTX["gm"].set_quality("high", False)
    CTX["high_visible"] = CTX["foliage"].is_detail_visible()
    CTX["high_applied"] = CTX["gm"].debug_quality_applied()
    CTX["high_grass"] = CTX["foliage"].get_grass_count()


def verify_high(_):
    check("качество high: листва показана", CTX["high_visible"] is True)
    check("качество high: отчёт foliage=1/1",
          "foliage=1/1" in CTX["high_applied"], CTX["high_applied"])
    check("качество high: число травинок не изменилось",
          CTX["high_grass"] == EXPECTED_GRASS, CTX["high_grass"])
    check("качество high: масштаб 1.0 (preset high)",
          "scale=1.00" in CTX["high_applied"], CTX["high_applied"])
    check("качество high: масштабируемость sg=3",
          "sg=3" in CTX["high_applied"], CTX["high_applied"])


def enter_restore(_):
    CTX["gm"].set_quality(CTX["quality_was"], False)
    CTX["restored"] = CTX["gm"].debug_quality_applied()


def verify_restore(_):
    check("качество вернулось к исходному (%s)" % CTX["quality_was"],
          "id=%s" % CTX["quality_was"] in CTX["restored"], CTX["restored"])
    check("листва: видимость совпадает с профилем %s" % CTX["quality_was"],
          CTX["foliage"].is_detail_visible() == (CTX["quality_was"] == "high"))


STEPS = [
    ("startup", enter_startup, verify_startup),
    ("medium", enter_medium, verify_medium),
    ("low", enter_low, verify_low),
    ("high", enter_high, verify_high),
    ("restore", enter_restore, verify_restore),
]


def restore():
    try:
        if CTX.get("gm") is not None and CTX.get("autosave_was") is not None:
            CTX["gm"].set_autosave_enabled(CTX["autosave_was"])
    except Exception:  # noqa: BLE001
        pass


def finish():
    restore()
    if HANDLE["value"] is not None:
        unreal.unregister_slate_post_tick_callback(HANDLE["value"])
        HANDLE["value"] = None
    try:
        if _subsystem().is_in_play_in_editor():
            _subsystem().editor_request_end_play()
    except Exception as exc:  # noqa: BLE001
        CHECKS.append({"name": "end_play", "ok": False, "detail": str(exc)})
    failed = [c for c in CHECKS if not c["ok"]]
    report = {"checks": CHECKS, "passed": len(CHECKS) - len(failed), "failed": len(failed)}
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    unreal.log("[ue_test_render] ИТОГ: %d/%d ок%s" % (
        report["passed"], len(CHECKS),
        "" if not failed else "; провалы: " + ", ".join(c["name"] for c in failed)))
    unreal.SystemLibrary.quit_editor()


def tick(_delta):
    STATE["n"] += 1
    if STATE["n"] > 6000:
        CHECKS.append({"name": "watchdog", "ok": False, "detail": "не завершился за 6000 кадров"})
        finish()
        return
    try:
        body()
    except Exception:  # noqa: BLE001
        import traceback
        CHECKS.append({"name": "exception", "ok": False, "detail": traceback.format_exc()})
        finish()


def body():
    if not STATE["started"]:
        if STATE["n"] < 90:
            return
        unreal.log("[ue_test_render] запускаю PIE")
        _subsystem().editor_request_begin_play()
        STATE["started"] = True
        STATE["wait"] = 6
        return
    if not _subsystem().is_in_play_in_editor():
        return
    if not STATE["frozen"]:
        if gm() is None:
            return
        STATE["frozen"] = True
        gm().set_paused(True, False)  # тихая пауза, чтобы волк не убил героя
        STATE["wait"] = 2
        return
    if STATE["wait"] > 0:
        STATE["wait"] -= 1
        return
    if STATE["idx"] >= len(STEPS):
        finish()
        return
    _, enter, verify = STEPS[STATE["idx"]]
    if STATE["sub"] == "enter":
        STATE["wait"] = enter(CTX) or 0
        STATE["sub"] = "verify"
        return
    verify(CTX)
    STATE["idx"] += 1
    STATE["sub"] = "enter"


HANDLE["value"] = unreal.register_slate_post_tick_callback(tick)
unreal.log("[ue_test_render] старт проверок подачи сцены")
