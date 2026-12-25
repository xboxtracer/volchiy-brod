extends Node
## Звуковой режиссёр вертикального среза.
##
## Шины: Master ← Music, SFX, Ambience, UI. Громкость ползунка 0..1:
##   gain = slider * slider; 0 → mute; иначе linear_to_db(gain).
## Все AudioStreamPlayer назначены на именованные шины; базовая громкость клипов
## 0 дБ — громкостью управляют только шины. Небольшой случайный разброс pitch и
## volume_db (в пределах ±1.5 дБ) есть только у боевых повторов, не у UI и петель.
## Файлы оригинальные, синтезированы tools/gen_audio.mjs; чужие сэмплы не используются.
## Громкость в LUFS не измерялась и на слух микс не проверялся.

const AUDIO_DIR: String = "res://assets/audio/"
const BUS_NAMES: Array = ["Master", "Music", "SFX", "Ambience", "UI"]
const CHILD_BUSES: Array = ["Music", "SFX", "Ambience", "UI"]
const DEFAULT_SLIDERS: Dictionary = {
    "Master": 1.0,
    "Music": 0.8,
    "SFX": 1.0,
    "Ambience": 0.85,
    "UI": 0.9,
}
const MAX_SFX_ONESHOTS: int = 6
const MAX_UI_ONESHOTS: int = 2
const MUSIC_FILE: String = "music.wav"
const AMBIENCE_FILE: String = "wind.wav"

## files — варианты одного события; bus — шина; pitch/volume_db — разброс повтора.
const CUE_DEFS: Dictionary = {
    "swing": {
        "bus": "SFX",
        "files": ["swing_1.wav", "swing_2.wav", "swing_3.wav"],
        "pitch": 0.07, "volume_db": 1.5,
    },
    "hit": {
        "bus": "SFX",
        "files": ["hit_1.wav", "hit_2.wav", "hit_3.wav"],
        "pitch": 0.05, "volume_db": 1.0,
    },
    "wolf_growl": {
        "bus": "SFX",
        "files": ["wolf_growl_1.wav", "wolf_growl_2.wav"],
        "pitch": 0.04, "volume_db": 1.0,
    },
    "wolf_hurt": {
        "bus": "SFX",
        "files": ["wolf_hurt_1.wav", "wolf_hurt_2.wav"],
        "pitch": 0.05, "volume_db": 1.0,
    },
    "wolf_death": {
        "bus": "SFX",
        "files": ["wolf_death_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
    "player_hurt": {
        "bus": "SFX",
        "files": ["player_hurt_1.wav", "player_hurt_2.wav"],
        "pitch": 0.04, "volume_db": 1.0,
    },
    "victory": {
        "bus": "UI",
        "files": ["victory_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
    "defeat": {
        "bus": "UI",
        "files": ["defeat_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
    "ui_click": {
        "bus": "UI",
        "files": ["ui_click_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
    "ui_confirm": {
        "bus": "UI",
        "files": ["ui_confirm_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
    "ui_deny": {
        "bus": "UI",
        "files": ["ui_deny_1.wav"],
        "pitch": 0.0, "volume_db": 0.0,
    },
}

var sliders: Dictionary = {}
var music_player: AudioStreamPlayer = null
var ambience_player: AudioStreamPlayer = null
var sfx_players: Array[AudioStreamPlayer] = []
var ui_players: Array[AudioStreamPlayer] = []
## Последний плеер, которому play_cue назначил событие (для тестов и отладки).
var last_played: AudioStreamPlayer = null
## имя события → Array[AudioStream] (реально загруженные варианты).
var loaded_streams: Dictionary = {}
var music_stream: AudioStream = null
var ambience_stream: AudioStream = null

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _last_variant: Dictionary = {}
var _bus_ready: bool = false


func _enter_tree() -> void:
    _ensure_buses()


func _ready() -> void:
    _ensure_buses()
    _rng.randomize()
    sliders = DEFAULT_SLIDERS.duplicate()
    for bus_name in BUS_NAMES:
        _apply_bus_volume(bus_name, float(sliders[bus_name]))
    _create_players()
    _load_streams()
    _start_loops()


# ---------------------------------------------------------------------------
# Шины и кривая громкости
# ---------------------------------------------------------------------------

func _ensure_buses() -> void:
    if _bus_ready:
        return
    for bus_name in CHILD_BUSES:
        if AudioServer.get_bus_index(bus_name) == -1:
            AudioServer.add_bus()
            var new_index: int = AudioServer.get_bus_count() - 1
            AudioServer.set_bus_name(new_index, bus_name)
            AudioServer.set_bus_send(new_index, "Master")
        else:
            var existing_index: int = AudioServer.get_bus_index(bus_name)
            AudioServer.set_bus_send(existing_index, "Master")
    _bus_ready = true


## Квадратичная кривая: 0 → mute; иначе linear_to_db(slider * slider).
func _apply_bus_volume(bus_name: String, value: float) -> void:
    var index: int = AudioServer.get_bus_index(bus_name)
    if index < 0:
        return
    if value <= 0.0:
        AudioServer.set_bus_mute(index, true)
        AudioServer.set_bus_volume_db(index, -80.0)
        return
    AudioServer.set_bus_volume_db(index, linear_to_db(value * value))
    AudioServer.set_bus_mute(index, false)


func set_bus_slider(bus_name: String, value: float) -> void:
    if not BUS_NAMES.has(bus_name):
        return
    var clamped: float = clampf(value, 0.0, 1.0)
    sliders[bus_name] = clamped
    _apply_bus_volume(bus_name, clamped)


func get_bus_slider(bus_name: String) -> float:
    return float(sliders.get(bus_name, 1.0))


## Линейный коэффициент (slider²), соответствующий положению ползунка.
func get_bus_gain(bus_name: String) -> float:
    var value: float = get_bus_slider(bus_name)
    return value * value


## Восстановить заводские значения всех шин (например, при новом походе не требуется,
## но полезно тестам и настройке по умолчанию).
func reset_sliders() -> void:
    for bus_name in BUS_NAMES:
        set_bus_slider(bus_name, float(DEFAULT_SLIDERS[bus_name]))


# ---------------------------------------------------------------------------
# Плееры
# ---------------------------------------------------------------------------

func _new_player(player_name: String, bus_name: String) -> AudioStreamPlayer:
    var player: AudioStreamPlayer = AudioStreamPlayer.new()
    player.name = player_name
    player.bus = bus_name
    player.volume_db = 0.0
    add_child(player)
    return player


func _create_players() -> void:
    music_player = _new_player("MusicPlayer", "Music")
    ambience_player = _new_player("AmbiencePlayer", "Ambience")
    for i in range(MAX_SFX_ONESHOTS):
        sfx_players.append(_new_player("SfxPlayer%d" % (i + 1), "SFX"))
    for i in range(MAX_UI_ONESHOTS):
        ui_players.append(_new_player("UiPlayer%d" % (i + 1), "UI"))


func _load_stream(path: String) -> AudioStream:
    if not ResourceLoader.exists(path):
        push_warning("AudioDirector: файл не найден: " + path)
        return null
    var resource: Resource = load(path)
    if resource is AudioStream:
        return resource
    push_warning("AudioDirector: это не AudioStream: " + path)
    return null


func _make_looping_stream(path: String) -> AudioStream:
    var stream: AudioStream = _load_stream(path)
    if stream == null:
        return null
    if stream is AudioStreamWAV:
        var wav: AudioStreamWAV = stream.duplicate()
        wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
        wav.loop_begin = 0
        wav.loop_end = maxi(1, int(wav.get_length() * float(wav.mix_rate)))
        return wav
    if stream is AudioStreamOggVorbis:
        stream.loop = true
    elif stream is AudioStreamMP3:
        stream.loop = true
    return stream


func _load_streams() -> void:
    loaded_streams.clear()
    for cue_name in CUE_DEFS.keys():
        var definition: Dictionary = CUE_DEFS[cue_name]
        var streams: Array = []
        for file_name in definition["files"]:
            var stream: AudioStream = _load_stream(AUDIO_DIR + String(file_name))
            if stream != null:
                streams.append(stream)
        loaded_streams[cue_name] = streams
    music_stream = _make_looping_stream(AUDIO_DIR + MUSIC_FILE)
    ambience_stream = _make_looping_stream(AUDIO_DIR + AMBIENCE_FILE)


func _start_loops() -> void:
    if music_player != null:
        music_player.stream = music_stream
        music_player.volume_db = 0.0
        if music_stream != null:
            music_player.play()
    if ambience_player != null:
        ambience_player.stream = ambience_stream
        ambience_player.volume_db = 0.0
        if ambience_stream != null:
            ambience_player.play()


# ---------------------------------------------------------------------------
# One-shot пул
# ---------------------------------------------------------------------------

## Число загруженных вариантов события (0 — файлы не найдены).
func cue_variants(cue_name: String) -> int:
    if not loaded_streams.has(cue_name):
        return 0
    var streams: Array = loaded_streams[cue_name]
    return streams.size()


## Сколько SFX-плееров сейчас занято.
func active_sfx_oneshots() -> int:
    var count: int = 0
    for player in sfx_players:
        if player.playing:
            count += 1
    return count


func _pick_variant(cue_name: String, count: int) -> int:
    if count <= 1:
        return 0
    var last: int = int(_last_variant.get(cue_name, 0))
    var candidate: int = _rng.randi_range(0, count - 2)
    if candidate >= last:
        candidate += 1
    _last_variant[cue_name] = candidate
    return candidate


## Проиграть событие из пула. false — событие неизвестно, нет файлов или все
## плееры его пула заняты (лимит одновременных one-shot).
func play_cue(cue_name: String) -> bool:
    if not loaded_streams.has(cue_name):
        return false
    var streams: Array = loaded_streams[cue_name]
    if streams.is_empty():
        return false
    var definition: Dictionary = CUE_DEFS[cue_name]
    var bus_name: String = String(definition["bus"])
    var pool: Array = ui_players if bus_name == "UI" else sfx_players
    var player: AudioStreamPlayer = null
    for candidate in pool:
        var candidate_player: AudioStreamPlayer = candidate
        if not candidate_player.playing:
            player = candidate_player
            break
    if player == null:
        return false

    last_played = player
    var index: int = _pick_variant(cue_name, streams.size())
    var pitch_jitter: float = float(definition.get("pitch", 0.0))
    var volume_jitter: float = float(definition.get("volume_db", 0.0))
    player.stream = streams[index]
    player.pitch_scale = 1.0 + _rng.randf_range(-pitch_jitter, pitch_jitter)
    player.volume_db = _rng.randf_range(-volume_jitter, volume_jitter) if volume_jitter > 0.0 else 0.0
    player.play()
    return true
