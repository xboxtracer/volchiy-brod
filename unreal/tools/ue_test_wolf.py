"""Паритетный тест волка в PIE: агро, преследование, остановка, удар, смерть.

Запуск (полноценный редактор, нужен RHI):
  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_test_wolf.py
  $env:VB_SHOT_DIR       = <каталог для отчёта>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1280 -ResY=720

Числа — из godot balance.gd: агро 20 м, стоп 1,9 м, удар волка 18, кулдаун 1,15 с,
wolf hp 60 (три удара героя по 20).
"""

import json
import os
import re

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)
OUT = os.path.join(SHOT_DIR, "ue_test_wolf.json")

AGGRO_RANGE = 20.0
STOP_DISTANCE = 1.9
WOLF_DAMAGE = 18
WOLF_HP = 60
HERO_DAMAGE = 20

CHECKS = []
CTX = {}
STATE = {"n": 0, "wait": 0, "idx": 0, "sub": "enter", "started": False}
HANDLE = {"value": None}


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log("[ue_test_wolf] %s: %s%s" % (name, "OK" if ok else "FAIL",
                                            "" if not detail else " (%s)" % detail))


def _subsystem():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _pie_world():
    worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
    return worlds[0] if worlds else None


def hero():
    world = _pie_world()
    return unreal.GameplayStatics.get_player_pawn(world, 0) if world else None


def wolf():
    world = _pie_world()
    if world is None:
        return None
    actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyWolf)
    return actors[0] if actors else None


def gxz(actor):
    loc = actor.get_feet_location()
    return (loc.y * 0.01, -loc.x * 0.01, loc.z * 0.01)


def distance():
    h = gxz(CTX["hero"])
    w = gxz(CTX["wolf"])
    return ((h[0] - w[0]) ** 2 + (h[1] - w[1]) ** 2) ** 0.5


def state_field(actor, key):
    match = re.search(r"%s=([^\s]+)" % key, actor.debug_state())
    return match.group(1) if match else "?"


def hero_hp():
    match = re.search(r"hp=(\d+)", CTX["hero"].debug_state())
    return int(match.group(1)) if match else -1


# ---------------------------------------------------------------------------

def enter_spawn(_):
    CTX["hero"] = hero()
    CTX["wolf"] = wolf()
    check("волк существует", CTX["wolf"] is not None)
    check("герой существует", CTX["hero"] is not None)
    if CTX["wolf"] is not None:
        start = CTX["wolf"].debug_start_godot()
        check("старт волка = godot(2.83, 2.0)",
              abs(start.x - 2.83) < 0.05 and abs(start.y - 2.0) < 0.05,
              "%.3f/%.3f" % (start.x, start.y))
        wx, wz, _wy = gxz(CTX["wolf"])
        check("волк стартовал в радиусе агро (godot старта)",
              ((wx - 2.83) ** 2 + (wz - 2.0) ** 2) ** 0.5 <= 3.0,
              "%.3f/%.3f" % (wx, wz))
        CTX["start_dist"] = distance()
        check("волк в радиусе агро", CTX["start_dist"] <= AGGRO_RANGE,
              "%.2f м" % CTX["start_dist"])
    return 5


def verify_spawn(_):
    pass


def enter_aggro(_):
    return 360


def verify_aggro(_):
    state = state_field(CTX["wolf"], "state")
    check("волк перешёл в chase/windup/recover",
          state in ("chase", "windup", "recover"), state)
    dist = distance()
    check("волк сократил дистанцию", dist < CTX["start_dist"] - 3.0,
          "%.2f -> %.2f" % (CTX["start_dist"], dist))
    check("волк близко к цели (стоп ~1.9 м)", dist <= STOP_DISTANCE + 0.9, "%.2f м" % dist)
    # Ориентация меша: морда должна смотреть на цель (вперёд по ходу движения).
    face = CTX["wolf"].debug_facing_vector()
    fwd = CTX["wolf"].get_actor_forward_vector()
    right = CTX["wolf"].get_actor_right_vector()
    fdot = face.x * fwd.x + face.y * fwd.y + face.z * fwd.z
    rdot = face.x * right.x + face.y * right.y + face.z * right.z
    check("волк: меш смотрит на цель (морда впереди)",
          fdot > 0.0 and abs(fdot) > abs(rdot), "fwd=%.1f right=%.1f см" % (fdot, rdot))
    CTX["hp_after_chase"] = hero_hp()
    check("герой получил удар волка", CTX["hp_after_chase"] == 100 - WOLF_DAMAGE,
          "hp=%d" % CTX["hp_after_chase"])


def enter_agro_hold(_):
    return 60


def verify_agro_hold(_):
    state = state_field(CTX["wolf"], "state")
    check("волк остаётся в бою", state in ("chase", "windup", "recover"), state)
    # Кулдаун 1,15 с: за 60 кадров (~1 с) второй удар обычно ещё не прошёл.
    check("волк не бьёт чаще кулдауна", hero_hp() >= 100 - 2 * WOLF_DAMAGE,
          "hp=%d" % hero_hp())


def enter_kill(_):
    wolf_ = CTX["wolf"]
    CTX["wolf_hp"] = []
    for _ in range(3):
        wolf_.take_damage_from(HERO_DAMAGE)
        CTX["wolf_hp"].append(state_field(wolf_, "hp"))
    CTX["kill_state"] = state_field(wolf_, "state")
    CTX["kill_dead"] = state_field(wolf_, "dead")
    return 20


def verify_kill(_):
    check("урон героя: hp 40/20/0", CTX["wolf_hp"] == ["40", "20", "0"], str(CTX["wolf_hp"]))
    check("смерть волка: state=dead", CTX["kill_state"] == "dead", CTX["kill_state"])
    check("смерть волка: dead=1", CTX["kill_dead"] == "1", CTX["kill_dead"])
    check("клип Death", state_field(CTX["wolf"], "clip") == "Death",
          state_field(CTX["wolf"], "clip"))


def enter_after_death(_):
    CTX["hp_on_death"] = hero_hp()
    CTX["wolf_pos"] = gxz(CTX["wolf"])
    return 150


def verify_after_death(_):
    check("мёртвый волк не бьёт героя", hero_hp() == CTX["hp_on_death"],
          "%d -> %d" % (CTX["hp_on_death"], hero_hp()))
    # Мёртвый волк стоит на месте (X/Z; высота может чуть «осесть» на физике).
    wx, wz, _ = gxz(CTX["wolf"])
    px, pz, _ = CTX["wolf_pos"]
    moved = ((wx - px) ** 2 + (wz - pz) ** 2) ** 0.5
    check("мёртвый волк не двигается", moved < 0.05,
          "%.3f м (%.2f/%.2f)" % (moved, wx, wz))
    check("волк не цель для героя", state_field(CTX["wolf"], "dead") == "1")


STEPS = [
    ("spawn", enter_spawn, verify_spawn),
    ("aggro", enter_aggro, verify_aggro),
    ("aggro_hold", enter_agro_hold, verify_agro_hold),
    ("kill", enter_kill, verify_kill),
    ("after_death", enter_after_death, verify_after_death),
]


def finish():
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
    unreal.log("[ue_test_wolf] ИТОГ: %d/%d ок%s" % (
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
        unreal.log("[ue_test_wolf] запускаю PIE")
        _subsystem().editor_request_begin_play()
        STATE["started"] = True
        # Мало кадров: меряем старт волка до того, как он успеет подойти.
        STATE["wait"] = 6
        return
    if not _subsystem().is_in_play_in_editor():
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
unreal.log("[ue_test_wolf] старт проверок волка")
