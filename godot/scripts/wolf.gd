extends Node3D
## Один волк: покой → агрессия → преследование → замах → удар → восстановление → смерть.
## Удар засчитывается только если в момент удара цель в пределах WOLF_ATTACK_REACH:
## сквозь стены/по ушедшей цели урон не проходит. Без физического движка волк
## обходит круговые препятствия локальными пробами и не застревает на прямой.
## Анимация — скелетные клипы из GLB; если AnimationPlayer в модели нет,
## работают прежние запасные подпрыгивание и заваливание через Tween.

signal state_changed(state)
signal aggro
signal damaged(amount, remaining_hp)
signal died
signal attack_started
signal attack_hit(amount)
signal attack_missed
signal health_changed(hp)

const Balance = preload("res://scripts/balance.gd")
const ModelLibrary = preload("res://scripts/model_library.gd")
const CharacterAnim = preload("res://scripts/character_anim.gd")

const BODY_RADIUS: float = 0.45
const TURN_RATE: float = 8.0
const FLASH_TIME: float = 0.16
const HURT_TIME: float = 0.4
const BOB_SPEED: float = 10.0
const BOB_HEIGHT: float = 0.035
const DEATH_TILT_DEG: float = 72.0
const DEATH_LIFT: float = 0.2
const MIN_SEPARATION: float = 1.15
const AVOID_ANGLES: Array = [0.55, -0.55, 1.05, -1.05, 1.55, -1.55]

var world: Node3D = null
var target: Node3D = null

var max_hp: int = Balance.WOLF_MAX_HP
var hp: int = Balance.WOLF_MAX_HP
var defense: int = Balance.WOLF_DEFENSE
var dead: bool = false
## idle | chase | windup | recover | dead
var state: String = "idle"
var model_source: String = "none"
var visual: Node3D = null
var anim: CharacterAnim = CharacterAnim.new()

var _state_time: float = 0.0
var _attack_cooldown: float = 0.0
var _bob_time: float = 0.0
var _moving: bool = false
var _hurt_left: float = 0.0
var _death_tween: Tween = null
var _visual_rest_rotation: Vector3 = Vector3.ZERO
var _visual_rest_position: Vector3 = Vector3.ZERO

var _flash_material: StandardMaterial3D = null
var _flash_meshes: Array[MeshInstance3D] = []
var _flash_left: float = 0.0
var _flashing: bool = false


func _ready() -> void:
    var made: Dictionary = ModelLibrary.create_model("wolf")
    visual = made["node"]
    model_source = made["source"]
    add_child(visual)
    _visual_rest_rotation = visual.rotation
    _visual_rest_position = visual.position
    anim.attach(visual)
    _snap_to_ground()


func _process(delta: float) -> void:
    advance(delta)


func place_at(x: float, z: float) -> void:
    var xz: Vector2 = Vector2(x, z)
    if world != null:
        xz = world.resolve_position(xz, BODY_RADIUS)
    var y: float = 0.0
    if world != null:
        y = world.height_at(xz.x, xz.y)
    global_position = Vector3(xz.x, y, xz.y)


func _snap_to_ground() -> void:
    if world != null:
        global_position.y = world.height_at(global_position.x, global_position.z)


## Полный сброс к сохранённому/новому состоянию: позиция, HP, alive/dead.
func reset_state(x: float, z: float, new_hp: int, alive: bool) -> void:
    _stop_death_tween()
    _clear_flash()
    _attack_cooldown = 0.0
    _state_time = 0.0
    _bob_time = 0.0
    _moving = false
    _hurt_left = 0.0
    dead = not alive
    hp = 0 if dead else clampi(new_hp, 1, max_hp)
    state = "dead" if dead else "idle"
    _reset_visual_pose()
    place_at(x, z)
    if dead:
        _apply_dead_pose_instant()
    elif target != null and is_instance_valid(target):
        var to_target: Vector3 = target.global_position - global_position
        if Vector2(to_target.x, to_target.z).length() > 0.01:
            rotation.y = atan2(to_target.x, to_target.z)
    _update_animation()
    state_changed.emit(state)
    health_changed.emit(hp)


func advance(delta: float) -> void:
    _moving = false
    _step(delta)
    _update_animation()


func _step(delta: float) -> void:
    _update_flash(delta)
    _hurt_left = maxf(0.0, _hurt_left - delta)
    if dead:
        return
    _attack_cooldown = maxf(0.0, _attack_cooldown - delta)
    _state_time += delta
    if target == null or not is_instance_valid(target):
        _settle_visual(delta)
        return

    var to_target: Vector3 = target.global_position - global_position
    var dxz: Vector2 = Vector2(to_target.x, to_target.z)
    var dist: float = dxz.length()

    if state == "idle":
        _settle_visual(delta)
        if not bool(target.get("dead")) and dist <= Balance.WOLF_AGGRO_RANGE:
            _set_state("chase")
            aggro.emit()
    elif state == "chase":
        if bool(target.get("dead")):
            _set_state("idle")
            return
        if _attack_cooldown <= 0.0 and dist <= Balance.WOLF_ATTACK_RANGE:
            _attack_cooldown = Balance.WOLF_ATTACK_COOLDOWN
            _set_state("windup")
            attack_started.emit()
            return
        _chase(delta, dxz, dist)
    elif state == "windup":
        _face_target(delta, dxz)
        _settle_visual(delta)
        if _state_time >= Balance.WOLF_WINDUP:
            _strike()
    elif state == "recover":
        _settle_visual(delta)
        if _state_time >= Balance.WOLF_ATTACK_RECOVER_TIME:
            _set_state("chase")


func take_damage(amount: int) -> void:
    if dead or amount <= 0:
        return
    hp = maxi(0, hp - amount)
    health_changed.emit(hp)
    _start_flash()
    damaged.emit(amount, hp)
    if hp <= 0:
        dead = true
        _set_state("dead")
        _play_death_tween()
        _update_animation()
        died.emit()
    elif state == "idle":
        _set_state("chase")
    else:
        # Короткая отдача: клип Hurt перебивает покой и бег, но не замах.
        _hurt_left = HURT_TIME
        anim.play(CharacterAnim.HURT, 0.06, 1.0, true)


func _set_state(new_state: String) -> void:
    if state == new_state:
        return
    state = new_state
    _state_time = 0.0
    if state == "windup":
        # Каждый замах начинается с начала клипа, даже если прошлый доиграл.
        anim.play(CharacterAnim.ATTACK, 0.1, 1.0, true)
    state_changed.emit(state)


func _face_target(delta: float, dxz: Vector2) -> void:
    if dxz.length_squared() < 0.0001:
        return
    rotation.y = lerp_angle(rotation.y, atan2(dxz.x, dxz.y), clampf(TURN_RATE * delta, 0.0, 1.0))


func _chase(delta: float, dxz: Vector2, dist: float) -> void:
    if dist < 0.001:
        _settle_visual(delta)
        return
    var direction: Vector2 = dxz / dist
    _face_target(delta, dxz)
    var move_len: float = minf(Balance.WOLF_SPEED * delta, maxf(0.0, dist - Balance.WOLF_STOP_DISTANCE))
    var moved: bool = false
    if move_len > 0.00001 and world != null:
        var from_xz: Vector2 = Vector2(global_position.x, global_position.z)
        var candidate: Vector2 = from_xz + direction * move_len
        var has_step: bool = false
        var step_target: Vector2 = from_xz
        if world.is_free(candidate, BODY_RADIUS):
            step_target = candidate
            has_step = true
        else:
            for angle in AVOID_ANGLES:
                var rotated: Vector2 = direction.rotated(float(angle))
                var alternative: Vector2 = from_xz + rotated * move_len
                if world.is_free(alternative, BODY_RADIUS):
                    step_target = alternative
                    has_step = true
                    break
        if has_step:
            var resolved: Vector2 = world.resolve_position(step_target, BODY_RADIUS)
            # Не наступать на героя: мягкое расталкивание.
            if target != null and is_instance_valid(target):
                var target_xz: Vector2 = Vector2(target.global_position.x, target.global_position.z)
                var separation: Vector2 = resolved - target_xz
                if separation.length() < MIN_SEPARATION:
                    if separation.length() < 0.001:
                        separation = -direction * MIN_SEPARATION
                    resolved = world.resolve_position(target_xz + separation.normalized() * MIN_SEPARATION, BODY_RADIUS)
            var new_position: Vector3 = Vector3(resolved.x, world.height_at(resolved.x, resolved.y), resolved.y)
            moved = new_position.distance_to(global_position) > 0.0005
            global_position = new_position
    _moving = moved
    _update_bob(delta, moved)


func _strike() -> void:
    var landed: bool = false
    if target != null and is_instance_valid(target) and not bool(target.get("dead")):
        var to_target: Vector3 = target.global_position - global_position
        var dist: float = Vector2(to_target.x, to_target.z).length()
        if dist <= Balance.WOLF_ATTACK_REACH and absf(to_target.y) <= Balance.WOLF_ATTACK_VERTICAL_TOLERANCE:
            var amount: int = Balance.wolf_damage()
            target.call("take_damage", amount)
            landed = true
            attack_hit.emit(amount)
    if not landed:
        attack_missed.emit()
    _set_state("recover")


# ---------------------------------------------------------------------------
# Анимация и вспышка (скелетные клипы GLB; при их отсутствии — Tween)
# ---------------------------------------------------------------------------

## Клип по состоянию: смерть → замах/восстановление → отдача → бег → покой.
func _update_animation() -> void:
    if not anim.attached:
        return
    if dead:
        anim.play(CharacterAnim.DEATH, 0.12)
    elif state == "windup" or state == "recover":
        anim.play(CharacterAnim.ATTACK)
    elif _hurt_left > 0.0:
        anim.play(CharacterAnim.HURT, 0.06)
    elif state == "chase" and _moving:
        anim.play(CharacterAnim.RUN)
    else:
        anim.play(CharacterAnim.IDLE)


func _reset_visual_pose() -> void:
    if visual == null:
        return
    visual.rotation = _visual_rest_rotation
    visual.position = _visual_rest_position


func _apply_dead_pose_instant() -> void:
    if visual == null:
        return
    if anim.attached:
        anim.play_to_end(CharacterAnim.DEATH)
        return
    visual.rotation = _visual_rest_rotation + Vector3(deg_to_rad(DEATH_TILT_DEG), 0.0, 0.0)
    visual.position = _visual_rest_position + Vector3(0.0, DEATH_LIFT, 0.0)


func _stop_death_tween() -> void:
    if _death_tween != null and _death_tween.is_valid():
        _death_tween.kill()
    _death_tween = null


func _play_death_tween() -> void:
    if visual == null:
        return
    _stop_death_tween()
    if anim.attached:
        # Заваливание рисует клип Death; твин остаётся запасным путём.
        return
    _death_tween = create_tween().set_parallel(true)
    _death_tween.tween_property(
        visual, "rotation",
        _visual_rest_rotation + Vector3(deg_to_rad(DEATH_TILT_DEG), 0.0, 0.0), 0.5
    ).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    _death_tween.tween_property(
        visual, "position",
        _visual_rest_position + Vector3(0.0, DEATH_LIFT, 0.0), 0.3
    ).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _update_bob(delta: float, moving: bool) -> void:
    if visual == null or dead:
        return
    if anim.attached:
        # Покачивание корпуса на бегу рисует клип Run.
        visual.position = _visual_rest_position
        return
    if moving:
        _bob_time += delta * BOB_SPEED
        visual.position = _visual_rest_position + Vector3(0.0, absf(sin(_bob_time)) * BOB_HEIGHT, 0.0)
        visual.rotation = _visual_rest_rotation + Vector3(0.0, 0.0, sin(_bob_time * 0.5) * 0.03)
    else:
        _settle_visual(delta)


func _settle_visual(delta: float) -> void:
    if visual == null or dead:
        return
    visual.position = visual.position.move_toward(_visual_rest_position, delta * 0.4)
    visual.rotation = visual.rotation.move_toward(_visual_rest_rotation, delta * 1.5)


func _collect_meshes(node: Node, out: Array[MeshInstance3D]) -> void:
    if node is MeshInstance3D:
        out.append(node as MeshInstance3D)
    for child in node.get_children():
        _collect_meshes(child, out)


func _start_flash() -> void:
    if _flash_meshes.is_empty() and visual != null:
        _collect_meshes(visual, _flash_meshes)
    if _flash_material == null:
        _flash_material = StandardMaterial3D.new()
        _flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
        _flash_material.albedo_color = Color(1.0, 0.78, 0.64, 0.65)
        _flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    for mesh_instance in _flash_meshes:
        if is_instance_valid(mesh_instance):
            mesh_instance.material_overlay = _flash_material
    _flashing = true
    _flash_left = FLASH_TIME


func _update_flash(delta: float) -> void:
    if not _flashing:
        return
    _flash_left -= delta
    if _flash_left <= 0.0:
        _clear_flash()


func _clear_flash() -> void:
    for mesh_instance in _flash_meshes:
        if is_instance_valid(mesh_instance):
            mesh_instance.material_overlay = null
    _flashing = false
    _flash_left = 0.0
