extends RefCounted
## Скелетная анимация моделей воина и волка.
##
## Клипы приходят из GLB: экспорт Blender кладёт в узел AnimationPlayer шесть
## действий по 30 кадров/с — Idle, Walk, Run, Attack, Hurt, Death. Импортёр
## Godot оставляет все клипы незацикленными, поэтому циклические переводятся
## в LOOP_LINEAR, а одноразовые (Attack, Hurt, Death) остаются LOOP_NONE и
## доигрывают до последней позы.
##
## Если AnimationPlayer в модели нет (GLB ещё не собран или показан запасной
## силуэт), attached == false, и вызывающий код пользуется прежним
## процедурным запасным вариантом на Tween.

const IDLE: String = "Idle"
const WALK: String = "Walk"
const RUN: String = "Run"
const ATTACK: String = "Attack"
const HURT: String = "Hurt"
const DEATH: String = "Death"

const LOOPED: PackedStringArray = [IDLE, WALK, RUN]
const ONE_SHOT: PackedStringArray = [ATTACK, HURT, DEATH]
const ALL_CLIPS: PackedStringArray = [ATTACK, DEATH, HURT, IDLE, RUN, WALK]

## Есть ли в модели AnimationPlayer со всеми шестью клипами.
var attached: bool = false
var player: AnimationPlayer = null
## Каноническое имя клипа, который играет сейчас ("" — ничего).
var current: String = ""

var _clips: Dictionary = {}


## Первый AnimationPlayer в поддереве модели.
static func find_player(root: Node) -> AnimationPlayer:
    if root == null:
        return null
    if root is AnimationPlayer:
        return root as AnimationPlayer
    for node in root.find_children("*", "AnimationPlayer", true, false):
        return node as AnimationPlayer
    return null


## Найти AnimationPlayer, запомнить клипы и настроить зацикливание.
func attach(root: Node) -> bool:
    player = find_player(root)
    attached = false
    current = ""
    _clips.clear()
    if player == null:
        return false
    for name in player.get_animation_list():
        # Импортёр может дать имя вида "WarriorSkeleton/Idle" — берём хвост.
        var key: String = String(name)
        var slash: int = key.rfind("/")
        if slash >= 0:
            key = key.substr(slash + 1)
        if not _clips.has(key):
            _clips[key] = name
    for clip in LOOPED:
        _set_loop(clip, Animation.LOOP_LINEAR)
    for clip in ONE_SHOT:
        _set_loop(clip, Animation.LOOP_NONE)
    player.playback_default_blend_time = 0.15
    for clip in ALL_CLIPS:
        if not _clips.has(clip):
            return false
    attached = true
    return attached


func has(clip: String) -> bool:
    return _clips.has(clip)


## Имена клипов модели по алфавиту (для тестов и отчётов).
func clip_names() -> Array:
    var names: Array = _clips.keys()
    names.sort()
    return names


func loop_mode(clip: String) -> int:
    if not _clips.has(clip):
        return -1
    return player.get_animation(_clips[clip]).loop_mode


func length(clip: String) -> float:
    if not _clips.has(clip):
        return 0.0
    return player.get_animation(_clips[clip]).length


## Проиграть клип. Повторный вызов того же клипа ничего не меняет, поэтому
## метод можно звать каждый кадр; restart = true перезапускает клип с начала.
func play(clip: String, blend: float = 0.15, speed: float = 1.0, restart: bool = false) -> void:
    if not attached or not _clips.has(clip):
        return
    if current == clip and not restart:
        return
    current = clip
    player.play(_clips[clip], blend, speed)


## Поставить одноразовый клип на последнюю позу и остановить: так выглядит
## загруженное состояние «мёртв», без проигрывания падения заново.
func play_to_end(clip: String) -> void:
    if not attached or not _clips.has(clip):
        return
    current = clip
    var name: StringName = _clips[clip]
    player.play(name)
    player.seek(player.get_animation(name).length, true)
    player.pause()


func _set_loop(clip: String, mode: int) -> void:
    if not _clips.has(clip):
        return
    var animation: Animation = player.get_animation(_clips[clip])
    if animation == null:
        return
    animation.loop_mode = mode
