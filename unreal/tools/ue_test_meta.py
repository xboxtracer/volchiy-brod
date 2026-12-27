"""Паритетный тест мета-систем (этап 4) в PIE: звук, HUD/пауза, сейв, настройки.

Запуск (полноценный редактор, нужен RHI):
  $env:VB_CAPTURE_SCRIPT = <repo>/unreal/tools/ue_test_meta.py
  $env:VB_SHOT_DIR       = <каталог для отчёта>
  UnrealEditor.exe <Project>.uproject -nosplash -windowed -ResX=1280 -ResY=720

Числа — из godot: audio_director.gd (шины, slider², пулы 6/2), hud.gd (тексты,
цвета, состояния волка), quality.gd (пресеты), save_system.gd (формат v1).

Тест ничего не пишет в реальные слоты `slot_1.json` и `autosave.json`: сохранение
идёт по test-пути, автосохранение на время прогона выключается и возвращается.
"""

import json
import os
import re

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
os.makedirs(SHOT_DIR, exist_ok=True)
OUT = os.path.join(SHOT_DIR, "ue_test_meta.json")

SAVED_DIR = unreal.Paths.project_saved_dir().replace("\\", "/")
TEST_DIR = "%s/SaveGames/test_saves" % SAVED_DIR.rstrip("/")
TEST_SLOT = "%s/meta_test.json" % TEST_DIR
TEST_BAD = "%s/meta_bad.json" % TEST_DIR

BUS_DEFAULTS = {"Master": 0.0, "Music": -0.1938, "SFX": 0.0, "Ambience": -0.1249, "UI": -0.0915}
KNOWN_WOLF_STATES = {"настороже", "преследует", "готовит бросок", "переводит дух", "повержен"}

CHECKS = []
CTX = {}
STATE = {"n": 0, "wait": 0, "idx": 0, "sub": "enter", "started": False, "frozen": False}
HANDLE = {"value": None}


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log("[ue_test_meta] %s: %s%s" % (name, "OK" if ok else "FAIL",
                                            "" if not detail else " (%s)" % detail))


def _subsystem():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _pie_world():
    worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
    return worlds[0] if worlds else None


def gm():
    world = _pie_world()
    return unreal.GameplayStatics.get_game_mode(world) if world else None


def pc():
    world = _pie_world()
    return unreal.GameplayStatics.get_player_controller(world, 0) if world else None


def hero():
    world = _pie_world()
    return unreal.GameplayStatics.get_player_pawn(world, 0) if world else None


def wolf():
    world = _pie_world()
    if world is None:
        return None
    actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.VolchiyWolf)
    return actors[0] if actors else None


def meta_field(key):
    """Поле из GameMode.DebugMeta()."""
    match = re.search(r"%s=([^\s]+)" % key, gm().debug_meta())
    return match.group(1) if match else "?"


def bus_gains():
    """{'Master': 1.0, ...} из DebugBusState()."""
    out = {}
    for name, value in re.findall(r"([A-Za-z]+)=([\d.]+)", CTX["audio"].debug_bus_state()):
        out[name] = float(value)
    return out


def hero_hp():
    match = re.search(r"hp=(\d+)", hero().debug_state())
    return int(match.group(1)) if match else -1


def wolf_field(key):
    match = re.search(r"%s=([^\s]+)" % key, wolf().debug_state())
    return match.group(1) if match else "?"


# ---------------------------------------------------------------------------
# шаги
# ---------------------------------------------------------------------------

def enter_startup(_):
    CTX["gm"] = gm()
    CTX["pc"] = pc()
    CTX["hero"] = hero()
    CTX["wolf"] = wolf()
    CTX["audio"] = CTX["gm"].get_audio() if CTX["gm"] else None
    CTX["hud"] = CTX["pc"].debug_hud() if CTX["pc"] else None
    check("GameMode найден", CTX["gm"] is not None)
    check("PlayerController найден", CTX["pc"] is not None)
    check("звуковой режиссёр создан", CTX["audio"] is not None)
    check("HUD создан", CTX["hud"] is not None)
    if CTX["hud"] is not None:
        check("HUD построен", "built=1" in CTX["hud"].debug_hud_state(),
              CTX["hud"].debug_hud_state())
        check("HUD скрыт волк-строка только при волке",
              CTX["hud"].debug_wolf_row_visible() == (CTX["wolf"] is not None))
    # Автосохранение уже выключено в body() при заморозке мира.
    CTX["quality_was"] = meta_field("quality")
    check("пауза: мир заморожен на время проверок", meta_field("paused") == "1",
          meta_field("paused"))
    return 6


def verify_startup(_):
    audio = CTX["audio"]
    check("звук: 3 варианта удара-замаха", audio.debug_cue_variants("swing") == 3,
          audio.debug_cue_variants("swing"))
    check("звук: 3 варианта попадания", audio.debug_cue_variants("hit") == 3)
    check("звук: 1 вариант UI-клика", audio.debug_cue_variants("ui_click") == 1)
    check("звук: неизвестного события нет", audio.debug_cue_variants("nope") == 0)
    gains = bus_gains()
    for bus, expected in (("Master", 1.0), ("Music", 0.64), ("SFX", 1.0),
                          ("Ambience", 0.7225), ("UI", 0.81)):
        check("звук: gain %s = slider² (%.4f)" % (bus, expected),
              abs(gains.get(bus, -1.0) - expected) < 0.002, "%.4f" % gains.get(bus, -1.0))
    check("звук: музыка играет (петля)", audio.debug_loop_playing("music"))
    check("звук: ветер играет (петля)", audio.debug_loop_playing("ambience"))
    applied = CTX["gm"].debug_quality_applied()
    check("качество: пресет применён при старте", "id=" in applied, applied)
    check("качество: id совпадает с настройкой",
          "id=%s" % meta_field("quality") in applied, applied)
    check("качество: туман применён к актёру погоды",
          "fog_actors=1" in applied, applied)
    check("HUD: строка статуса на старте не пуста",
          len(CTX["hud"].debug_status_text()) > 0, CTX["hud"].debug_status_text())


def enter_audio(_):
    audio = CTX["audio"]
    CTX["play_before"] = audio.debug_played_count("swing")
    CTX["accepted"] = sum(1 for _ in range(10) if audio.play_cue("swing"))
    CTX["active_sfx"] = audio.debug_active_sfx()
    CTX["play_after"] = audio.debug_played_count("swing")
    return 5


def verify_audio(_):
    audio = CTX["audio"]
    check("звук: событие пошло в плеер (счётчик растёт)",
          CTX["play_after"] > CTX["play_before"],
          "%d -> %d" % (CTX["play_before"], CTX["play_after"]))
    check("звук: пул SFX ограничен 6 плеерами",
          1 <= CTX["accepted"] <= 6, "принято %d из 10" % CTX["accepted"])
    check("звук: при заполненном пуле событие пропускается",
          CTX["accepted"] < 10, "принято %d из 10" % CTX["accepted"])
    check("звук: активных SFX не больше 6", CTX["active_sfx"] <= 6, CTX["active_sfx"])
    check("звук: неизвестное событие не играет",
          audio.play_cue("nope") is False)


def enter_hud(_):
    CTX["gm"].toggle_fps()
    return 30


def verify_hud(_):
    check("пауза: bPaused=true", meta_field("paused") == "1", meta_field("paused"))
    check("пауза: меню показано в HUD", CTX["hud"].debug_pause_visible())
    check("FPS: включён F3", meta_field("fps") == "1", meta_field("fps"))
    check("FPS: строка обновляется (текст содержит FPS)",
          "FPS:" in CTX["hud"].debug_hud_state(), CTX["hud"].debug_hud_state())
    state = CTX["hud"].debug_wolf_state_text()
    check("HUD: состояние волка — русский текст", state in KNOWN_WOLF_STATES, state)
    gains = bus_gains()
    for bus in ("Master", "Music", "SFX", "Ambience", "UI"):
        slider = CTX["hud"].debug_bus_slider(bus)
        check("пауза: ползунок %s = значение шины" % bus,
              abs(slider - gains.get(bus, -1.0) ** 0.5) < 0.02,
              "ползунок %.3f" % slider)


def enter_volume(_):
    CTX["hud"].debug_set_bus_slider("Music", 0.5)
    return 5


def verify_volume(_):
    gains = bus_gains()
    check("пауза: ползунок Music 0.5 → gain 0.25",
          abs(gains.get("Music", -1.0) - 0.25) < 0.002, "%.4f" % gains.get("Music", -1.0))
    CTX["hud"].debug_set_bus_slider("Music", 0.8)


def enter_resume(_):
    CTX["hud"].debug_press_resume()
    return 5


def verify_resume(_):
    check("пауза: кнопка «Продолжить» снимает паузу", meta_field("paused") == "0",
          meta_field("paused"))
    check("пауза: меню скрыто", not CTX["hud"].debug_pause_visible())
    CTX["gm"].toggle_fps()  # вернуть FPS-строку в исходное состояние
    CTX["gm"].set_paused(True, False)  # снова заморозить мир для сейв-проверок


def enter_save(_):
    os.makedirs(TEST_DIR, exist_ok=True)
    check("сейв: запись по test-пути удалась", CTX["gm"].debug_save_to(TEST_SLOT),
          CTX["gm"].debug_last_save_note())
    CTX["hero_hp_at_save"] = hero_hp()
    CTX["snapshot"] = CTX["gm"].debug_snapshot_json()
    # Портим состояние, чтобы загрузка была заметна.
    CTX["hero"].apply_incoming_damage(30)
    CTX["hero_hp_after_damage"] = hero_hp()
    return 5


def verify_save(_):
    check("сейв: файл создан", os.path.exists(TEST_SLOT), TEST_SLOT)
    text = open(TEST_SLOT, encoding="utf-8").read()
    try:
        doc = json.loads(text)
    except ValueError as exc:  # noqa: BLE001
        check("сейв: файл — валидный JSON", False, str(exc))
        return
    check("сейв: version = 1", doc.get("version") == 1, doc.get("version"))
    check("сейв: есть seed", isinstance(doc.get("seed"), int), doc.get("seed"))
    check("сейв: есть секция player с hp",
          isinstance(doc.get("player", {}).get("hp"), int), doc.get("player"))
    check("сейв: есть секция wolf со состоянием",
          doc.get("wolf", {}).get("state") in ("alive", "dead"), doc.get("wolf"))
    check("сейв: hp героя в снимке = %d" % CTX["hero_hp_at_save"],
          doc.get("player", {}).get("hp") == CTX["hero_hp_at_save"])
    check("урон героя применился (состояние изменилось)",
          CTX["hero_hp_after_damage"] < CTX["hero_hp_at_save"],
          "%d -> %d" % (CTX["hero_hp_at_save"], CTX["hero_hp_after_damage"]))
    check("сейв: загрузка из test-пути удалась", CTX["gm"].load_from_path(TEST_SLOT))
    check("сейв: hp героя восстановлен после загрузки",
          hero_hp() == CTX["hero_hp_at_save"], hero_hp())


def enter_bad_save(_):
    # Берём валидный документ и ломаем его тремя способами.
    doc = json.loads(open(TEST_SLOT, encoding="utf-8").read())
    broken = dict(doc)
    broken.pop("player", None)
    _write_json(TEST_BAD, broken)
    CTX["load_missing"] = CTX["gm"].load_from_path(TEST_BAD)
    CTX["status_missing"] = CTX["gm"].debug_meta()

    newer = dict(doc)
    newer["version"] = 99
    newer_path = os.path.join(TEST_DIR, "meta_newer.json")
    _write_json(newer_path, newer)
    CTX["load_newer"] = CTX["gm"].load_from_path(newer_path)

    bad_values = dict(doc)
    bad_values["seed"] = -5
    bad_path = os.path.join(TEST_DIR, "meta_badseed.json")
    _write_json(bad_path, bad_values)
    CTX["load_badseed"] = CTX["gm"].load_from_path(bad_path)
    CTX["status_after_fail"] = CTX["gm"].debug_meta()
    CTX["kills_before"] = meta_field("kills")
    return 5


def _write_json(path, doc):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False)


def verify_bad_save(_):
    check("сейв: без секции player — отказ", CTX["load_missing"] is False)
    check("сейв: version 99 — отказ (не новее)", CTX["load_newer"] is False)
    check("сейв: seed = -5 — отказ (вне диапазона)", CTX["load_badseed"] is False)
    status = CTX["status_after_fail"]
    check("сейв: отказ показал сообщение об ошибке",
          "status=" in status and "status= " not in status, status)
    check("сейв: отказ не выдал «Поход загружен»", "Поход загружен" not in status, status)
    check("сейв: отказы не изменили счёт побед", meta_field("kills") == CTX["kills_before"])
    check("сейв: первый отказ — тоже сообщение об ошибке", "status=" in CTX["status_missing"])


def enter_quality(_):
    CTX["gm"].set_quality("low", False)
    CTX["low"] = CTX["gm"].debug_quality_applied()
    CTX["gm"].set_quality("high", False)
    CTX["high"] = CTX["gm"].debug_quality_applied()
    CTX["gm"].set_quality(CTX["quality_was"], False)  # вернуть исходное


def verify_quality(_):
    check("качество: low применён", "id=low" in CTX["low"], CTX["low"])
    check("качество: low — масштаб 0.80", "scale=0.80" in CTX["low"], CTX["low"])
    check("качество: low — тени 1024/2/42", "atlas=1024" in CTX["low"]
          and "splits=2" in CTX["low"] and "dist=42" in CTX["low"], CTX["low"])
    check("качество: high применён", "id=high" in CTX["high"], CTX["high"])
    check("качество: high — MSAA 2 и тени 4096/4/96", "msaa=2" in CTX["high"]
          and "atlas=4096" in CTX["high"] and "splits=4" in CTX["high"]
          and "dist=96" in CTX["high"], CTX["high"])


STEPS = [
    ("startup", enter_startup, verify_startup),
    ("audio", enter_audio, verify_audio),
    ("hud", enter_hud, verify_hud),
    ("volume", enter_volume, verify_volume),
    ("resume", enter_resume, verify_resume),
    ("save", enter_save, verify_save),
    ("bad_save", enter_bad_save, verify_bad_save),
    ("quality", enter_quality, verify_quality),
]


def restore():
    """Вернуть настройки пользователя и убрать test-файлы."""
    try:
        if CTX.get("gm") is not None and CTX.get("autosave_was") is not None:
            CTX["gm"].set_autosave_enabled(CTX["autosave_was"])
    except Exception:  # noqa: BLE001
        pass
    for name in ("meta_test.json", "meta_bad.json", "meta_newer.json", "meta_badseed.json"):
        path = os.path.join(TEST_DIR, name)
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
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
    unreal.log("[ue_test_meta] ИТОГ: %d/%d ок%s" % (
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
        unreal.log("[ue_test_meta] запускаю PIE")
        _subsystem().editor_request_begin_play()
        STATE["started"] = True
        STATE["wait"] = 6
        return
    if not _subsystem().is_in_play_in_editor():
        return
    if not STATE["frozen"]:
        # Сразу после старта замораживаем мир паузой: редактор на первых кадрах
        # идёт ~3 FPS, волк успевает дойти и убить героя в реальном времени.
        if gm() is None:
            return
        STATE["frozen"] = True
        CTX["autosave_was"] = (meta_field("autosave") == "1")
        gm().set_autosave_enabled(False)  # не трогаем реальный слот автосейва
        gm().set_paused(True, False)      # тихая пауза: без UI-клика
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
unreal.log("[ue_test_meta] старт проверок мета-систем")
