"""Снять скриншоты уровня /Game/Maps/Main в полноценном редакторе (с RHI).

В UE 5.9 нет `-ExecutePythonScript`, поэтому сценарий запускается хостом
`Content/Python/init_unreal.py`, а путь задаётся переменной `VB_CAPTURE_SCRIPT`::

  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_capture.py
  $env:VB_SHOT_DIR       = <куда класть снимки>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1600 -ResY=900

Скрипт ждёт готовности вьюпорта, достраивает материалы (`ue_finalize_level`),
выключает сетку/пол вьюпорта редактора, ставит камеру по нескольким ракурсам,
делает HighRes-скриншоты и закрывает редактор.

Переменные среды:
  VB_CAPTURE_SCRIPT  путь к этому файлу (читает init_unreal.py)
  VB_WORLD_JSON      world.json (по умолчанию <repo>/unreal/Data/world.json)
  VB_SHOT_DIR        каталог для снимков (по умолчанию %TEMP%/ue_shots)
"""

import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ue_finalize_level  # noqa: E402  (модуль-сосед, достраивает материалы)
WORLD_JSON = os.environ.get(
    "VB_WORLD_JSON", os.path.join(os.path.dirname(HERE), "Data", "world.json")
)
SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)

REPORT = {"shots": [], "errors": [], "camera": []}

with open(WORLD_JSON, "r", encoding="utf-8") as _fh:
    WORLD = json.load(_fh)


def ground_height(x, z):
    """Высота рельефа в сантиметрах по сетке world.json (godot x, z в метрах)."""
    t = WORLD["terrain"]
    row, step, x0, z0 = t["row"], t["step"], t["x0"], t["z0"]
    heights = t["heights"]
    fx = (x - x0) / step
    fz = (z - z0) / step
    ix = max(0, min(row - 2, int(math.floor(fx))))
    iz = max(0, min(row - 2, int(math.floor(fz))))
    tx = max(0.0, min(1.0, fx - ix))
    tz = max(0.0, min(1.0, fz - iz))

    def h(i, j):
        return heights[j * row + i]

    top = h(ix, iz) * (1 - tx) + h(ix + 1, iz) * tx
    bot = h(ix, iz + 1) * (1 - tx) + h(ix + 1, iz + 1) * tx
    return (top * (1 - tz) + bot * tz) * 100.0


def build_shots():
    starts = WORLD["starts"]
    px, pz = starts["player"]
    wx, wz = starts["wolf"]
    cf = next(p for p in WORLD["props"] if p.get("kind") == "campfire")
    cgx, _cgy, cgz = cf["position"]

    player_ue = (-pz * 100.0, px * 100.0)
    wolf_ue = (-wz * 100.0, wx * 100.0)
    camp_ue = (-cgz * 100.0, cgx * 100.0, ground_height(cgx, cgz))

    shots = []

    # 1) обзор всей площадки 64x64 м сверху и с юго-запада
    shots.append(("overview", (-4200.0, -4200.0, 5200.0), (0.0, 0.0, 100.0)))

    # 2) вид «от игрока» вдоль тракта в сторону костра
    shots.append(
        (
            "trail_player",
            (player_ue[0], player_ue[1], ground_height(px, pz) + 200.0),
            (camp_ue[0], camp_ue[1], camp_ue[2] + 80.0),
        )
    )

    # 3) костёр и волк крупным планом
    shots.append(
        (
            "campfire",
            (camp_ue[0] - 900.0, camp_ue[1] - 900.0, ground_height(cgx, cgz) + 320.0),
            (camp_ue[0], camp_ue[1], camp_ue[2] + 60.0),
        )
    )

    # 4) лес с высоты птичьего полёта вдоль тракта
    shots.append(
        (
            "forest_air",
            (player_ue[0] - 600.0, player_ue[1], ground_height(px, pz) + 1400.0),
            (wolf_ue[0] + 1500.0, wolf_ue[1], 0.0),
        )
    )

    return shots


SHOTS = build_shots()

_phase = {"state": "warmup", "n": 0, "i": 0, "wait": 0}
_handle = {"value": None}


def set_camera(location, target):
    subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    loc = unreal.Vector(x=location[0], y=location[1], z=location[2])
    aim = unreal.Vector(x=target[0], y=target[1], z=target[2])
    rot = unreal.MathLibrary.find_look_at_rotation(loc, aim)
    try:
        subsystem.set_level_viewport_camera_info(loc, rot)
    except TypeError:
        subsystem.set_level_viewport_camera_info(loc, rot, "LevelEditorViewport")
    entry = {"loc": list(location), "aim": list(target), "pitch": rot.pitch, "yaw": rot.yaw}
    REPORT["camera"].append(entry)
    unreal.log("[ue_shot] камера %s" % entry)


def take_shot(name, path):
    lib = getattr(unreal, "AutomationLibrary", None) or getattr(
        unreal, "AutomationBlueprintFunctionLibrary", None
    )
    if lib is None:
        raise RuntimeError("нет AutomationLibrary в этом движке")
    # Только именованные параметры: comparison_tolerance — enum, позиционно ломается.
    lib.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )


def finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    out = os.path.join(SHOT_DIR, "ue_capture.json")
    try:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        pass
    unreal.log("[ue_shot] готово: %s" % json.dumps(REPORT, ensure_ascii=False)[:2000])
    unreal.SystemLibrary.quit_editor()


def hide_editor_grid():
    """Выключить сетку/пол вьюпорта редактора: в игре их нет.

    Иначе сетка уровня рисовалась поверх земли и попадала на снимки
    (проверено `ue_diag_floor.py`: `ShowFlag.Floor`/`ShowFlag.Grid`).
    """
    for command in ("ShowFlag.Floor 0", "ShowFlag.Grid 0"):
        try:
            unreal.SystemLibrary.execute_console_command(
                unreal.EditorLevelLibrary.get_editor_world(), command
            )
            REPORT.setdefault("console", []).append(command)
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append("console %s: %s" % (command, exc))


def tick(_delta):
    _phase["n"] += 1
    state = _phase["state"]

    if state == "warmup":
        # Дать редактору прогреться, затем собрать материалы (нужен RHI).
        if _phase["n"] >= 90:
            try:
                REPORT["finalize"] = ue_finalize_level.run()
            except Exception as exc:  # noqa: BLE001
                REPORT["errors"].append("finalize: %s" % exc)
                unreal.log_error("[ue_shot] finalize: %s" % exc)
            hide_editor_grid()
            _phase["state"] = "postwrap"
            _phase["wait"] = 60
        return

    if state == "postwrap":
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        _phase["state"] = "shoot"
        return

    if state == "shoot":
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        if _phase["i"] < len(SHOTS):
            name, location, target = SHOTS[_phase["i"]]
            _phase["i"] += 1
            set_camera(location, target)
            path = os.path.join(SHOT_DIR, "ue_%s.png" % name)
            try:
                take_shot(name, path)
                REPORT["shots"].append(path)
                unreal.log("[ue_shot] снято %s -> %s" % (name, path))
            except Exception as exc:  # noqa: BLE001
                REPORT["errors"].append("%s: %s" % (name, exc))
                unreal.log_error("[ue_shot] %s: %s" % (name, exc))
            _phase["wait"] = 30
            return
        _phase["state"] = "settle"
        _phase["wait"] = 240
        return

    # settle: все ракурсы сняты, дать записать PNG и выйти.
    if _phase["wait"] > 0:
        _phase["wait"] -= 1
        return
    finish()


_handle["value"] = unreal.register_slate_post_tick_callback(tick)
unreal.log("[ue_shot] ждём вьюпорт, ракурсов: %d" % len(SHOTS))
