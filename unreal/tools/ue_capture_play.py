"""Съёмка игрового вида: запуск PIE и ракурсы вокруг героя.

Отличие от ue_capture.py: там снимался редакторский вьюпорт (участок без героя),
здесь запускается Play-In-Editor, GameMode спавнит `AVolchiyHero` на PlayerStart,
и кадры берутся из игрового вида (`force_game_view=True`) при разных yaw камеры.

Запуск (полноценный редактор, нужен RHI):
  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_capture_play.py
  $env:VB_SHOT_DIR       = <куда класть снимки>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1600 -ResY=900
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)

# yaw камеры (радианы) и подпись: камера стоит там, куда указывает +sin/+cos.
SHOTS = (
    (0.0, "behind"),
    (1.5707963, "right"),
    (3.1415927, "front"),
    (4.7123890, "left"),
)

REPORT = {"shots": [], "errors": [], "hero": {}, "world": {}}
_phase = {"state": "warmup", "n": 0, "wait": 0, "index": 0}
_handle = {"value": None}


def _subsystem():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _pie_world():
    worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
    return worlds[0] if worlds else None


def _hero():
    world = _pie_world()
    if world is None:
        return None
    pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    return pawn


def _wolf():
    world = _pie_world()
    if world is None:
        return None
    actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyWolf)
    return actors[0] if actors else None


def _place_duel():
    """Поставить волка перед камерой героя и заморозить — для проверки ориентации."""
    hero = _hero()
    wolf = _wolf()
    if hero is None or wolf is None:
        return False
    wolf.set_actor_tick_enabled(False)
    hero.set_camera_yaw(0.0)
    loc = hero.get_actor_location()
    # Камера при yaw=0 стоит «за» героем и смотрит в +X.
    wolf.set_actor_location(unreal.Vector(loc.x + 520.0, loc.y, loc.z), False, False)
    return True


def _shot(name):
    path = os.path.join(SHOT_DIR, "play_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=True
    )
    REPORT["shots"].append(path)
    unreal.log("[ue_play] кадр %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    try:
        if _subsystem().is_in_play_in_editor():
            _subsystem().editor_request_end_play()
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("end_play: %s" % exc)
    try:
        with open(os.path.join(SHOT_DIR, "ue_capture_play.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_play] итог: %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:2500])
    unreal.SystemLibrary.quit_editor()


def _describe_hero():
    try:
        hero = _hero()
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("pawn: %s" % exc)
        return
    if hero is None:
        REPORT["errors"].append("нет Pawn в PIE")
        return
    loc = hero.get_actor_location()
    rot = hero.get_actor_rotation()
    REPORT["world"]["pie_worlds"] = len(unreal.EditorLevelLibrary.get_pie_worlds(False))
    REPORT["hero"] = {
        "class": hero.get_class().get_name(),
        "loc": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)],
        "rot": [round(rot.roll, 2), round(rot.pitch, 2), round(rot.yaw, 2)],
        "godot_xz": [round(loc.y * 0.01, 3), round(-loc.x * 0.01, 3)],
        "camera_distance": round(hero.get_camera_distance(), 3) if hasattr(hero, "get_camera_distance") else None,
    }


def tick(_delta):
    _phase["n"] += 1
    if _phase["n"] > 4000:
        REPORT["errors"].append("watchdog: сценарий не завершился за 4000 кадров")
        _finish()
        return
    try:
        _tick_body()
    except Exception as exc:  # noqa: BLE001
        import traceback
        REPORT["errors"].append("tick: %s" % traceback.format_exc())
        unreal.log_error("[ue_play] %s" % exc)
        _finish()


def _tick_body():
    if _phase["wait"] > 0:
        _phase["wait"] -= 1
        return
    state = _phase["state"]

    if state == "warmup":
        if _phase["n"] < 90:
            return
        unreal.log("[ue_play] запускаю PIE")
        _subsystem().editor_request_begin_play()
        _phase["state"] = "start"
        _phase["wait"] = 60
        return
    if state == "start":
        if not _subsystem().is_in_play_in_editor():
            return
        _describe_hero()
        _phase["state"] = "settle"
        _phase["wait"] = 180
        return
    if state == "settle":
        hero = _hero()
        if hero is not None and _phase["index"] < len(SHOTS):
            yaw, label = SHOTS[_phase["index"]]
            hero.set_camera_yaw(yaw)
            _shot(label)
            _phase["index"] += 1
            _phase["wait"] = 45
            return
        if hero is not None:
            _describe_hero()
        # Дополнительно: волк перед камерой в четырёх разворотах (ориентация меша).
        if _place_duel():
            _phase["state"] = "duel"
            _phase["index"] = 0
            _phase["wait"] = 30
        else:
            REPORT["errors"].append("duel: нет волка или героя")
            _phase["state"] = "done"
            _phase["wait"] = 60
        return
    if state == "duel":
        if _phase["index"] < 4:
            wolf = _wolf()
            if wolf is not None:
                wolf.set_actor_rotation(unreal.Rotator(yaw=_phase["index"] * 90.0), False)
            _shot("duel_%d" % _phase["index"])
            _phase["index"] += 1
            _phase["wait"] = 30
            return
        _phase["state"] = "done"
        _phase["wait"] = 60
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(tick)
unreal.log("[ue_play] старт съёмки игрового вида")
