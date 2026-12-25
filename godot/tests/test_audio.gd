extends SceneTree
## Проверки звука: шины, квадратичная кривая, маршрутизация плееров, WAV/PCM.
## Запуск: godot --headless --path godot --script res://tests/test_audio.gd
## В headless используется фиктивный аудиодрайвер: проверяется программная часть,
## а не слышимость и не громкость в LUFS.

const TestSupport = preload("res://tests/test_support.gd")
const AudioDirectorScript = preload("res://scripts/audio_director.gd")
const BUS_NAMES: Array = ["Master", "Music", "SFX", "Ambience", "UI"]

var _failures: Array = []
var _checks: int = 0
var _game = null


func _initialize() -> void:
    _run.call_deferred()


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _finish() -> void:
    TestSupport.clean_test_dir()
    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("TEST_AUDIO ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_AUDIO FAIL")
        quit(1)


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    print("=== test_audio: шины, кривая, маршрутизация, WAV ===")

    _check_wav_files()

    var packed: PackedScene = load("res://scenes/main.tscn")
    _check(packed != null, "main.tscn загружается")
    if packed == null:
        _finish()
        return
    _game = packed.instantiate()
    _game.save_path = TestSupport.TEST_DIR.path_join("audio_slot.json")
    _game.autosave_path = TestSupport.TEST_DIR.path_join("audio_auto.json")
    _game.settings_path = TestSupport.TEST_DIR.path_join("audio_settings.cfg")
    root.add_child(_game)
    await process_frame
    await process_frame

    var audio = _game.audio_director
    _check(audio != null, "AudioDirector создан после инициализации игры")
    if audio != null:
        _test_buses()
        _test_routing(audio)
        _test_sliders(audio)
        _test_cues(audio)

    _game.queue_free()
    _game = null
    await process_frame
    await process_frame
    _finish()


func _test_buses() -> void:
    print("--- шины ---")
    for bus_name in BUS_NAMES:
        _check(AudioServer.get_bus_index(String(bus_name)) >= 0, "шина существует: " + String(bus_name))
    for bus_name in ["Music", "SFX", "Ambience", "UI"]:
        var index: int = AudioServer.get_bus_index(bus_name)
        _check(index >= 0 and String(AudioServer.get_bus_send(index)) == "Master", "%s → Master" % bus_name)


func _test_routing(audio) -> void:
    print("--- маршрутизация плееров ---")
    var allowed: Array = ["Music", "SFX", "Ambience", "UI"]
    var players: Array = _game.find_children("*", "AudioStreamPlayer", true, false)
    _check(players.size() > 0, "в сцене есть AudioStreamPlayer")
    var counts: Dictionary = {"Music": 0, "SFX": 0, "Ambience": 0, "UI": 0}
    var all_named: bool = true
    var all_not_master: bool = true
    var loop_streams_loaded: bool = true
    for node in players:
        var player: AudioStreamPlayer = node
        var bus_name: String = String(player.bus)
        if not allowed.has(bus_name):
            all_named = false
        if bus_name == "Master":
            all_not_master = false
        # SFX/UI-пулы получают поток при первом play_cue; на старте поток обязателен у петель.
        if (bus_name == "Music" or bus_name == "Ambience") and player.stream == null:
            loop_streams_loaded = false
        if counts.has(bus_name):
            counts[bus_name] = int(counts[bus_name]) + 1
    _check(all_named, "каждый плеер направлен в Music/SFX/Ambience/UI")
    _check(all_not_master, "ни один плеер не остался на Master")
    _check(loop_streams_loaded, "у петель Music и Ambience загружен поток")
    _check(int(counts["Music"]) == 1, "один Music-плеер")
    _check(int(counts["Ambience"]) == 1, "один Ambience-плеер")
    _check(int(counts["SFX"]) == AudioDirectorScript.MAX_SFX_ONESHOTS, "SFX-пул = MAX_SFX_ONESHOTS (%d)" % AudioDirectorScript.MAX_SFX_ONESHOTS)
    _check(int(counts["UI"]) == AudioDirectorScript.MAX_UI_ONESHOTS, "UI-пул = MAX_UI_ONESHOTS (%d)" % AudioDirectorScript.MAX_UI_ONESHOTS)
    _check(audio.music_stream != null and audio.ambience_stream != null, "петли music и wind загружены")
    if audio.music_stream is AudioStreamWAV:
        _check(audio.music_stream.loop_mode == AudioStreamWAV.LOOP_FORWARD, "музыка зациклена (LOOP_FORWARD)")
    if audio.ambience_stream is AudioStreamWAV:
        _check(audio.ambience_stream.loop_mode == AudioStreamWAV.LOOP_FORWARD, "ветер зациклен (LOOP_FORWARD)")
    _check(audio.music_player != null and String(audio.music_player.bus) == "Music", "music_player на шине Music")
    _check(audio.ambience_player != null and String(audio.ambience_player.bus) == "Ambience", "ambience_player на шине Ambience")
    _check(is_zero_approx(audio.music_player.volume_db) and is_zero_approx(audio.ambience_player.volume_db), "базовая громкость петель 0 дБ (управляет шина)")


func _test_sliders(audio) -> void:
    print("--- кривая ползунков 0 → mute, 0.5 → 0.25, 1 → 1 ---")
    for bus_value in BUS_NAMES:
        var bus_name: String = String(bus_value)
        var index: int = AudioServer.get_bus_index(bus_name)
        var original: float = audio.get_bus_slider(bus_name)
        _check(index >= 0, "шина для ползунка есть: " + bus_name)
        _check(original > 0.0, "исходный ползунок %s > 0" % bus_name)

        audio.set_bus_slider(bus_name, 0.0)
        _check(AudioServer.is_bus_mute(index), "%s: 0 → mute" % bus_name)
        _check(AudioServer.get_bus_volume_db(index) <= -80.0 and db_to_linear(AudioServer.get_bus_volume_db(index)) <= 0.00011, "%s: 0 → −80 дБ (линейный ноль при mute)" % bus_name)

        audio.set_bus_slider(bus_name, 0.5)
        _check(not AudioServer.is_bus_mute(index), "%s: 0.5 → не mute" % bus_name)
        var gain_half: float = db_to_linear(AudioServer.get_bus_volume_db(index))
        _check(absf(gain_half - 0.25) < 0.001, "%s: 0.5 → 0.25 (получено %.4f)" % [bus_name, gain_half])
        _check(absf(AudioServer.get_bus_volume_db(index) - linear_to_db(0.25)) < 0.01, "%s: 0.5 → linear_to_db(0.25)" % bus_name)
        _check(is_equal_approx(audio.get_bus_gain(bus_name), 0.25), "%s: get_bus_gain(0.5) = 0.25" % bus_name)

        audio.set_bus_slider(bus_name, 1.0)
        var gain_one: float = db_to_linear(AudioServer.get_bus_volume_db(index))
        _check(not AudioServer.is_bus_mute(index) and absf(gain_one - 1.0) < 0.001, "%s: 1.0 → 1.0 (получено %.4f)" % [bus_name, gain_one])
        _check(absf(AudioServer.get_bus_volume_db(index)) < 0.001, "%s: 1.0 → 0 дБ" % bus_name)

        audio.set_bus_slider(bus_name, original)
        var restored: float = db_to_linear(AudioServer.get_bus_volume_db(index))
        _check(not AudioServer.is_bus_mute(index) and absf(restored - original * original) < 0.001, "%s: громкость восстановлена (%.4f)" % [bus_name, restored])

    print("--- ползунок HUD связан с шиной ---")
    var slider: HSlider = _game.hud.get_volume_slider("Music")
    _check(slider != null, "HUD: ползунок Music существует")
    if slider != null:
        var music_index: int = AudioServer.get_bus_index("Music")
        var before: float = audio.get_bus_slider("Music")
        _check(slider.min_value == 0.0 and slider.max_value == 1.0 and is_equal_approx(slider.step, 0.01), "HUD: ползунок Music в диапазоне 0..1 с шагом 0.01")
        slider.value = 0.5
        var gain_hud: float = db_to_linear(AudioServer.get_bus_volume_db(music_index))
        _check(absf(gain_hud - 0.25) < 0.001, "HUD-ползунок Music=0.5 → шина 0.25 (%.4f)" % gain_hud)
        slider.value = before
        var gain_back: float = db_to_linear(AudioServer.get_bus_volume_db(music_index))
        _check(absf(gain_back - before * before) < 0.001, "HUD-ползунок Music возвращён, шина восстановлена")
    for bus_value in BUS_NAMES:
        _check(_game.hud.get_volume_slider(String(bus_value)) != null, "HUD: есть ползунок " + String(bus_value))
    audio.reset_sliders()


func _test_cues(audio) -> void:
    print("--- пулы, варианты, лимит one-shot ---")
    for cue_value in AudioDirectorScript.CUE_DEFS.keys():
        var cue_name: String = String(cue_value)
        var variants: int = audio.cue_variants(cue_name)
        _check(variants > 0, "событие %s: загружено вариантов %d" % [cue_name, variants])
    _check(audio.cue_variants("swing") >= 3, "у удара ≥ 3 вариации")
    _check(audio.cue_variants("hit") >= 2, "у попадания ≥ 2 вариации")

    var started: bool = audio.play_cue("swing")
    _check(started, "play_cue('swing') возвращает true")
    if started and audio.last_played != null:
        var swing_player: AudioStreamPlayer = audio.last_played
        _check(swing_player.playing, "удар поставлен в AudioStreamPlayer")
        _check(swing_player.pitch_scale >= 0.93 - 0.001 and swing_player.pitch_scale <= 1.07 + 0.001, "pitch удара в пределах небольшого разброса")
        _check(absf(swing_player.volume_db) <= 1.501, "volume_db удара — только небольшой разброс (±1.5 дБ)")
        _check(String(swing_player.bus) == "SFX", "удар играет на шине SFX")

    var limit_ok: bool = true
    for i in range(60):
        audio.play_cue("hit")
        audio.play_cue("wolf_growl")
        if audio.active_sfx_oneshots() > AudioDirectorScript.MAX_SFX_ONESHOTS:
            limit_ok = false
    _check(limit_ok, "одновременных SFX one-shot не больше %d" % AudioDirectorScript.MAX_SFX_ONESHOTS)
    _check(audio.sfx_players.size() == AudioDirectorScript.MAX_SFX_ONESHOTS, "SFX-пул физически ограничен размером пула")

    var ui_started: bool = audio.play_cue("ui_click")
    _check(ui_started, "play_cue('ui_click') ставит UI-звук")
    if ui_started and audio.last_played != null:
        _check(String(audio.last_played.bus) == "UI", "UI-звук играет на шине UI")
        _check(is_zero_approx(audio.last_played.volume_db) and is_zero_approx(audio.last_played.pitch_scale - 1.0), "UI-звук без случайного разброса")
    _check(not audio.play_cue("нет_такого_события"), "неизвестное событие не играет")


func _check_wav_files() -> void:
    print("--- WAV: заголовок, PCM, не-тишина ---")
    var expected: Array = [AudioDirectorScript.MUSIC_FILE, AudioDirectorScript.AMBIENCE_FILE]
    for cue_value in AudioDirectorScript.CUE_DEFS.keys():
        var definition: Dictionary = AudioDirectorScript.CUE_DEFS[cue_value]
        for file_value in definition["files"]:
            expected.append(String(file_value))
    var checked_files: int = 0
    for file_value in expected:
        var file_name: String = String(file_value)
        var path: String = AudioDirectorScript.AUDIO_DIR + file_name
        _check(FileAccess.file_exists(path), "WAV существует: " + file_name)
        if not FileAccess.file_exists(path):
            continue
        var info: Dictionary = _inspect_wav(path)
        _check(info["ok"], "%s: корректный PCM WAV (%s)" % [file_name, str(info.get("error", ""))])
        _check(int(info.get("format", 0)) == 1 and int(info.get("bits", 0)) == 16 and int(info.get("rate", 0)) == 44100, "%s: PCM 16 бит, 44100 Гц" % file_name)
        _check(int(info.get("channels", 0)) == 1 or int(info.get("channels", 0)) == 2, "%s: моно или стерео" % file_name)
        _check(float(info.get("duration", 0.0)) > 0.03, "%s: длительность %.2f с" % [file_name, float(info.get("duration", 0.0))])
        _check(float(info.get("peak", 0.0)) > 0.02 and float(info.get("rms", 0.0)) > 0.001, "%s: не тишина (peak %.3f, rms %.4f)" % [file_name, float(info.get("peak", 0.0)), float(info.get("rms", 0.0))])
        _check(int(info.get("non_zero", 0)) > 0, "%s: ненулевые сэмплы присутствуют" % file_name)
        print("  WAV %s: %.2f с, ch=%d, %d Гц, %d бит, peak=%.3f, rms=%.4f, ненулевых=%d" % [
            file_name, float(info.get("duration", 0.0)), int(info.get("channels", 0)), int(info.get("rate", 0)),
            int(info.get("bits", 0)), float(info.get("peak", 0.0)), float(info.get("rms", 0.0)), int(info.get("non_zero", 0)),
        ])
        checked_files += 1
    _check(checked_files >= 20, "проверено WAV-файлов: %d (ожидается ≥ 20)" % checked_files)


## Минимальный разбор RIFF/WAVE: fmt, data и статистика 16-битного PCM.
func _inspect_wav(path: String) -> Dictionary:
    var bytes: PackedByteArray = FileAccess.get_file_as_bytes(path)
    var result: Dictionary = {
        "ok": false, "error": "", "format": 0, "channels": 0, "rate": 0, "bits": 0,
        "duration": 0.0, "peak": 0.0, "rms": 0.0, "non_zero": 0,
    }
    if bytes.size() < 44:
        result["error"] = "файл короче 44 байт"
        return result
    if bytes.slice(0, 4).get_string_from_ascii() != "RIFF" or bytes.slice(8, 12).get_string_from_ascii() != "WAVE":
        result["error"] = "нет сигнатуры RIFF/WAVE"
        return result

    var format: int = 0
    var channels: int = 0
    var rate: int = 0
    var bits: int = 0
    var data_offset: int = -1
    var data_size: int = 0
    var found_format: bool = false
    var offset: int = 12
    while offset + 8 <= bytes.size():
        var chunk_id: String = bytes.slice(offset, offset + 4).get_string_from_ascii()
        var chunk_size: int = bytes.decode_u32(offset + 4)
        if chunk_id == "fmt " and offset + 24 <= bytes.size():
            format = bytes.decode_u16(offset + 8)
            channels = bytes.decode_u16(offset + 10)
            rate = bytes.decode_u32(offset + 12)
            bits = bytes.decode_u16(offset + 22)
            found_format = true
        elif chunk_id == "data":
            data_offset = offset + 8
            data_size = mini(chunk_size, bytes.size() - data_offset)
        offset += 8 + chunk_size + (chunk_size % 2)

    result["format"] = format
    result["channels"] = channels
    result["rate"] = rate
    result["bits"] = bits
    if not found_format or data_offset < 0 or data_size <= 0:
        result["error"] = "нет chunk fmt/data"
        return result
    if format != 1 or bits != 16 or channels < 1:
        result["error"] = "ожидается PCM 16 бит"
        return result

    var frame_bytes: int = channels * 2
    var sample_count: int = data_size / 2
    var peak: float = 0.0
    var sum_squares: float = 0.0
    var non_zero: int = 0
    for i in range(sample_count):
        var sample: float = float(bytes.decode_s16(data_offset + i * 2)) / 32768.0
        var magnitude: float = absf(sample)
        if magnitude > peak:
            peak = magnitude
        sum_squares += sample * sample
        if magnitude > 0.0001:
            non_zero += 1
    result["duration"] = float(data_size) / float(rate * frame_bytes)
    result["peak"] = peak
    result["rms"] = sqrt(sum_squares / float(maxi(1, sample_count)))
    result["non_zero"] = non_zero
    result["ok"] = peak > 0.0 and non_zero > 0
    if not result["ok"]:
        result["error"] = "тишина"
    return result
