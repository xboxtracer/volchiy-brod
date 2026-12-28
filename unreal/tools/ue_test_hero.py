"""Паритетный тест героя в PIE: движение, спринт, граница участка, удар, урон.

Запуск (полноценный редактор, нужен RHI):
  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_test_hero.py
  $env:VB_SHOT_DIR       = <каталог для отчёта>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1280 -ResY=720

Тест пишет `ue_test_hero.json` со списком проверок (name/ok/detail) и кодом
выхода 0/1; проверки сравнивают поведение UE-героя с числами godot balance.json
(скорости 4.2/6.6 м, walk_limit 29.2 м, урон 30 из 100) и проверяют физику этапа 8:
крейсерские скорости, упор в капсулу волка, стенку границы участка.
"""

import json
import os
import re

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)
OUT = os.path.join(SHOT_DIR, "ue_test_hero.json")

WALK_LIMIT = 29.2
WALK_SPEED = 4.2
SPRINT_SPEED = 6.6

CHECKS = []
CTX = {}
STATE = {"n": 0, "wait": 0, "idx": 0, "sub": "enter", "started": False}
HANDLE = {"value": None}


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log("[ue_test] %s: %s%s" % (name, "OK" if ok else "FAIL",
                                       "" if not detail else " (%s)" % detail))


def hero():
    world = _pie_world()
    if world is None:
        return None
    return unreal.GameplayStatics.get_player_pawn(world, 0)


def terrain():
    world = _pie_world()
    if world is None:
        return None
    actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyTerrain)
    return actors[0] if actors else None


def godot_xz(actor):
    # Начало координат актёра-персонажа — центр капсулы; для паритетных проверок
    # нужны «ступни» (низ капсулы), как в godot-эталоне.
    loc = actor.get_feet_location()
    return (loc.y * 0.01, -loc.x * 0.01, loc.z * 0.01)


def clip_of(actor):
    text = actor.debug_state()
    match = re.search(r"clip=(\S+)", text)
    return match.group(1) if match else "?"


def state_field(actor, key):
    text = actor.debug_state()
    match = re.search(r"%s=([^\s]+)" % key, text)
    return match.group(1) if match else "?"


def _subsystem():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _pie_world():
    worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
    return worlds[0] if worlds else None


# ---------------------------------------------------------------------------
# Шаги: (имя, на входе -> сколько кадров ждать, проверка после ожидания)
# ---------------------------------------------------------------------------

def enter_pawn(_):
    CTX["hero"] = hero()
    CTX["terrain"] = terrain()
    # Волка из GameMode-спавна останавливаем: тест героя не должен получать урон.
    world = _pie_world()
    if world is not None:
        for w in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyWolf):
            w.set_target(None)
            w.set_actor_tick_enabled(False)
    check("pawn существует", CTX["hero"] is not None)
    check("рельеф найден", CTX["terrain"] is not None)
    if CTX["hero"] is not None:
        gx, gz, gy = godot_xz(CTX["hero"])
        CTX["start"] = (gx, gz)
        check("старт = godot(1.257, 15.0)", abs(gx - 1.257) < 0.6 and abs(gz - 15.0) < 0.6,
              "%.3f/%.3f" % (gx, gz))
        check("высота героя на рельефе",
              abs(gy - CTX["terrain"].height_at_godot(gx, gz)) < 0.05, "%.3f" % gy)
    return 5


def verify_pawn(_):
    pass


def enter_idle(_):
    CTX["hero"].debug_set_move(0.0, 0.0)
    return 30


def verify_idle(_):
    check("покой: клип Idle", clip_of(CTX["hero"]) == "Idle", clip_of(CTX["hero"]))
    check("покой: не движется", state_field(CTX["hero"], "moving") == "0")


def enter_walk(_):
    hero_ = CTX["hero"]
    hero_.set_camera_yaw(0.0)
    CTX["walk_from"] = godot_xz(hero_)
    hero_.debug_set_move(1.0, 0.0)
    return 120


def verify_walk(_):
    hero_ = CTX["hero"]
    gx, gz, gy = godot_xz(hero_)
    fx, fz, _ = CTX["walk_from"]
    moved = ((gx - fx) ** 2 + (gz - fz) ** 2) ** 0.5
    check("шаг: сдвинулся", moved > 0.8, "%.2f м" % moved)
    # yaw=0 -> godot forward (0, -1): Z убывает, X почти не меняется.
    check("шаг: направление вперёд", gz < fz - 0.5 and abs(gx - fx) < 1.0,
          "dx=%.2f dz=%.2f" % (gx - fx, gz - fz))
    check("шаг: клип Walk", clip_of(hero_) == "Walk", clip_of(hero_))
    check("шаг: высота на рельефе",
          abs(gy - CTX["terrain"].height_at_godot(gx, gz)) < 0.05, "%.3f" % gy)
    # Ориентация меша: носок должен смотреть вперёд (по +forward), а не вбок/назад.
    face = hero_.debug_facing_vector()
    fwd = hero_.get_actor_forward_vector()
    right = hero_.get_actor_right_vector()
    fdot = face.x * fwd.x + face.y * fwd.y + face.z * fwd.z
    rdot = face.x * right.x + face.y * right.y + face.z * right.z
    check("шаг: меш смотрит вперёд (носок впереди)",
          fdot > 0.0 and abs(fdot) > abs(rdot),
          "fwd=%.1f right=%.1f см" % (fdot, rdot))
    # Этап «физика»: разгон/торможение ведёт CharacterMovement, но крейсерская
    # скорость обязана совпасть с godot balance.json (4.2 м/с).
    speed = hero_.get_current_speed()
    check("шаг: крейсерская скорость 4.2 м/с", abs(speed - WALK_SPEED) < 0.4, "%.2f м/с" % speed)
    CTX["walk_dist"] = moved
    CTX["hero"].debug_set_move(0.0, 0.0)


def enter_sprint(_):
    hero_ = CTX["hero"]
    hero_.set_camera_yaw(0.0)
    CTX["sprint_from"] = godot_xz(hero_)
    hero_.debug_set_sprint(True)
    hero_.debug_set_move(1.0, 0.0)
    return 120


def verify_sprint(_):
    hero_ = CTX["hero"]
    gx, gz, _ = godot_xz(hero_)
    fx, fz, _ = CTX["sprint_from"]
    moved = ((gx - fx) ** 2 + (gz - fz) ** 2) ** 0.5
    check("спринт: дальше шага", moved > CTX.get("walk_dist", 0.0) * 1.15,
          "%.2f > %.2f" % (moved, CTX.get("walk_dist", 0.0)))
    check("спринт: клип Run", clip_of(hero_) == "Run", clip_of(hero_))
    speed = hero_.get_current_speed()
    check("спринт: скорость 6.6 м/с", abs(speed - SPRINT_SPEED) < 0.5, "%.2f м/с" % speed)
    hero_.debug_set_sprint(False)
    hero_.debug_set_move(0.0, 0.0)


def enter_block(_):
    # Этап «физика»: ставим стоящего волка (тик выключен) прямо по ходу героя —
    # капсулы должны столкнуться, а не пройти друг сквозь друга.
    hero_ = CTX["hero"]
    world = _pie_world()
    wolves = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyWolf)
    if not wolves:
        CTX["wolf"] = None
        return 0
    CTX["wolf"] = wolves[0]
    hero_.set_camera_yaw(0.0)
    gx, gz, _ = godot_xz(hero_)
    # yaw=0 -> godot forward (0, -1): волк в 1.2 м впереди по ходу движения.
    CTX["wolf"].reset_state(gx, gz - 1.2, 60, True)
    hero_.debug_set_move(1.0, 0.0)
    return 150


def verify_block(_):
    hero_ = CTX["hero"]
    wolf = CTX.get("wolf")
    check("физика: волк для упора найден", wolf is not None)
    if wolf is None:
        hero_.debug_set_move(0.0, 0.0)
        return
    hx, hz, _ = godot_xz(hero_)
    wx, wz, _ = godot_xz(wolf)
    dist = ((hx - wx) ** 2 + (hz - wz) ** 2) ** 0.5
    # Капсулы: герой r0.4 + волк r0.45 = 0.85 м — ближе коллизия не пускает.
    check("физика: герой упирается в волка (0.85 м)", 0.6 <= dist <= 1.3, "%.2f м" % dist)
    speed = hero_.get_current_speed()
    check("физика: у препятствия скорость падает", speed < 0.8, "%.2f м/с" % speed)
    hero_.debug_set_move(0.0, 0.0)


def enter_limit(_):
    hero_ = CTX["hero"]
    # Ставим героя у самой границы и идём в неё: невидимая стенка должна остановить.
    hero_.place_at(0.0, 26.0)
    hero_.set_camera_yaw(3.14159265)
    hero_.debug_set_sprint(True)
    hero_.debug_set_move(1.0, 0.0)
    return 300


def verify_limit(_):
    hero_ = CTX["hero"]
    gx, gz, _ = godot_xz(hero_)
    check("граница участка не пройдена", abs(gx) <= WALK_LIMIT + 0.25 and abs(gz) <= WALK_LIMIT + 0.25,
          "%.2f/%.2f" % (gx, gz))
    # Спринт в стенку: герой должен упереться чуть ближе границы (радиус капсулы).
    check("герой упёрся в стенку границы", gz >= WALK_LIMIT - 0.8, "z=%.2f" % gz)
    hero_.debug_set_sprint(False)
    hero_.debug_set_move(0.0, 0.0)


def enter_attack(_):
    hero_ = CTX["hero"]
    CTX["attack_ok"] = hero_.debug_attack()
    CTX["attack_again"] = hero_.debug_attack()
    return 5


def verify_attack(_):
    CTX["attack_state"] = CTX["hero"].debug_state()
    check("удар: начался", CTX["attack_ok"] is True)
    check("удар: второй подряд отклонён", CTX["attack_again"] is False)
    check("удар: клип Attack", "clip=Attack" in CTX["attack_state"], CTX["attack_state"])
    check("удар: attack=1", "attack=1" in CTX["attack_state"], CTX["attack_state"])


def enter_rest(_):
    # Дать удару доиграть (attack_total 0.62 с), чтобы урон шёл в покой.
    return 90


def verify_rest(_):
    state = CTX["hero"].debug_state()
    check("после удара: attack=0", "attack=0" in state, state)
    check("после удара: клип Idle", clip_of(CTX["hero"]) == "Idle", clip_of(CTX["hero"]))


def enter_damage(_):
    hero_ = CTX["hero"]
    hero_.apply_incoming_damage(30)
    CTX["hp_after_30"] = state_field(hero_, "hp")
    CTX["hurt_clip"] = clip_of(hero_)
    hero_.apply_incoming_damage(200)
    CTX["hp_after_dead"] = state_field(hero_, "hp")
    CTX["dead_flag"] = state_field(hero_, "dead")
    CTX["attack_when_dead"] = hero_.debug_attack()
    return 5


def verify_damage(_):
    check("урон 30: hp=70", CTX["hp_after_30"] == "70", CTX["hp_after_30"])
    check("урон: клип Hurt", CTX["hurt_clip"] == "Hurt", CTX["hurt_clip"])
    check("смертельный урон: hp=0", CTX["hp_after_dead"] == "0", CTX["hp_after_dead"])
    check("смерть: dead=1", CTX["dead_flag"] == "1", CTX["dead_flag"])
    check("мёртвый не бьёт", CTX["attack_when_dead"] is False)


STEPS = [
    ("pawn", enter_pawn, verify_pawn),
    ("idle", enter_idle, verify_idle),
    ("walk", enter_walk, verify_walk),
    ("sprint", enter_sprint, verify_sprint),
    ("block", enter_block, verify_block),
    ("limit", enter_limit, verify_limit),
    ("attack", enter_attack, verify_attack),
    ("rest", enter_rest, verify_rest),
    ("damage", enter_damage, verify_damage),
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
    report = {
        "checks": CHECKS,
        "passed": len(CHECKS) - len(failed),
        "failed": len(failed),
        "constants": {"walk_limit": WALK_LIMIT, "walk": WALK_SPEED, "sprint": SPRINT_SPEED},
    }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    unreal.log("[ue_test] ИТОГ: %d/%d ок%s" % (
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
        unreal.log("[ue_test] запускаю PIE")
        _subsystem().editor_request_begin_play()
        STATE["started"] = True
        STATE["wait"] = 60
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
unreal.log("[ue_test] старт проверок героя")
