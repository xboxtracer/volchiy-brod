extends Node3D
## Воин от третьего лица: движение относительно камеры, один удар с дугой и
## окном перезарядки, получение урона. Анимация — скелетные клипы из GLB
## (Idle/Walk/Run/Attack/Hurt/Death); если AnimationPlayer в модели нет,
## работает прежний запасной вариант на Tween (SwordPivot или корень модели).

signal attack_started
signal attack_hit(target, amount)
signal attack_missed
signal damaged(amount, remaining_hp)
signal died
signal health_changed(hp)

const Balance = preload("res://scripts/balance.gd")
const ModelLibrary = preload("res://scripts/model_library.gd")
const CharacterAnim = preload("res://scripts/character_anim.gd")

const BODY_RADIUS: float = 0.4
const TURN_RATE: float = 11.0
const FLASH_TIME: float = 0.16
const HURT_TIME: float = 0.4
const WOLF_MIN_DISTANCE: float = 0.95

var world: Node3D = null
var camera_rig: Node3D = null
var enemy: Node3D = null

var max_hp: int = Balance.WARRIOR_MAX_HP
var hp: int = Balance.WARRIOR_MAX_HP
var dead: bool = false
var model_source: String = "none"
var visual: Node3D = null
var sword_pivot: Node3D = null
var has_sword_pivot: bool = false
var anim: CharacterAnim = CharacterAnim.new()

var attack_cooldown: float = 0.0
var attack_active: bool = false
var attack_elapsed: float = 0.0
var attack_hit_done: bool = false

var _swing_target: Node3D = null
var _sword_rest: Vector3 = Vector3.ZERO
var _visual_rest: Vector3 = Vector3.ZERO
var _swing_tween: Tween = null
var _moving: bool = false
var _sprinting: bool = false
var _hurt_left: float = 0.0

var _flash_material: StandardMaterial3D = null
var _flash_meshes: Array[MeshInstance3D] = []
var _flash_left: float = 0.0
var _flashing: bool = false


func _ready() -> void:
    var made: Dictionary = ModelLibrary.create_model("warrior")
    visual = made["node"]
    model_source = made["source"]
    add_child(visual)
    _visual_rest = visual.rotation
    sword_pivot = visual.find_child("SwordPivot", true, false) as Node3D
    has_sword_pivot = sword_pivot != null
    if sword_pivot != null:
        _sword_rest = sword_pivot.rotation
    anim.attach(visual)
    _snap_to_ground()


func _process(delta: float) -> void:
    advance(delta)


func _unhandled_input(event: InputEvent) -> void:
    if not event.is_action_pressed("attack"):
        return
    # Клик без захваченного указателя сначала возвращает захват (это делает game.gd),
    # а не начинает удар. J работает и без захвата мыши.
    if event is InputEventMouseButton and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
        return
    if try_attack():
        get_viewport().set_input_as_handled()


## Поставить героя в точку XZ (с учётом препятствий и высоты рельефа).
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


## Сбросить героя в живое состояние с заданным здоровьем (новый поход/загрузка).
func reset_state(new_hp: int) -> void:
    _stop_swing_tween()
    _clear_flash()
    attack_active = false
    attack_cooldown = 0.0
    attack_elapsed = 0.0
    attack_hit_done = false
    dead = false
    hp = clampi(new_hp, 1, max_hp)
    _restore_swing_pose()
    _moving = false
    _sprinting = false
    _hurt_left = 0.0
    _update_animation()
    health_changed.emit(hp)


## Попытка удара. Один удар за окно ATTACK_COOLDOWN; true — удар начался.
func try_attack() -> bool:
    if dead or attack_cooldown > 0.0 or attack_active:
        return false
    attack_active = true
    attack_cooldown = Balance.ATTACK_COOLDOWN
    attack_elapsed = 0.0
    attack_hit_done = false
    _aim_attack()
    _play_swing_animation()
    attack_started.emit()
    return true


func advance(delta: float) -> void:
    _update_flash(delta)
    _hurt_left = maxf(0.0, _hurt_left - delta)
    if dead:
        _update_animation()
        return
    attack_cooldown = maxf(0.0, attack_cooldown - delta)
    if attack_active:
        attack_elapsed += delta
        if not attack_hit_done and attack_elapsed >= Balance.ATTACK_ACTIVE_TIME:
            attack_hit_done = true
            _resolve_hit()
        if attack_elapsed >= Balance.ATTACK_TOTAL_TIME:
            attack_active = false
    _apply_movement(delta)
    _update_animation()


func take_damage(amount: int) -> void:
    if dead or amount <= 0:
        return
    hp = maxi(0, hp - amount)
    health_changed.emit(hp)
    _start_flash()
    damaged.emit(amount, hp)
    if hp <= 0:
        dead = true
        attack_active = false
        _stop_swing_tween()
        _restore_swing_pose()
        _update_animation()
        died.emit()
    else:
        # Короткая отдача: клип Hurt перебивает покой и шаг, но не удар.
        _hurt_left = HURT_TIME
        anim.play(CharacterAnim.HURT, 0.06, 1.0, true)


func _aim_attack() -> void:
    var camera_forward: Vector3 = Vector3(0.0, 0.0, -1.0)
    if camera_rig != null:
        camera_forward = camera_rig.get_forward()
    var face_yaw: float = atan2(camera_forward.x, camera_forward.z)
    if enemy != null and is_instance_valid(enemy) and not bool(enemy.get("dead")):
        var to_enemy: Vector3 = enemy.global_position - global_position
        var flat: Vector2 = Vector2(to_enemy.x, to_enemy.z)
        var dist: float = flat.length()
        if dist > 0.001 and dist <= Balance.ATTACK_RANGE + Balance.ATTACK_AIM_ASSIST_RANGE:
            var direction: Vector3 = Vector3(flat.x, 0.0, flat.y) / dist
            var dot_limit: float = cos(deg_to_rad(Balance.ATTACK_AIM_ASSIST_ANGLE_DEG))
            if camera_forward.dot(direction) >= dot_limit:
                face_yaw = atan2(flat.x, flat.y)
    rotation.y = face_yaw


func _resolve_hit() -> void:
    var hit: bool = false
    if enemy != null and is_instance_valid(enemy) and not bool(enemy.get("dead")):
        if _target_in_arc(enemy):
            var amount: int = Balance.damage(Balance.WARRIOR_ATTACK, int(enemy.get("defense")))
            enemy.call("take_damage", amount)
            attack_hit.emit(enemy, amount)
            hit = true
    if not hit:
        attack_missed.emit()


func _target_in_arc(target_node: Node3D) -> bool:
    var to_target: Vector3 = target_node.global_position - global_position
    var flat: Vector2 = Vector2(to_target.x, to_target.z)
    var dist: float = flat.length()
    if dist > Balance.ATTACK_RANGE:
        return false
    if absf(to_target.y) > Balance.ATTACK_VERTICAL_TOLERANCE:
        return false
    if dist < 0.001:
        return true
    var facing: Vector3 = Vector3(sin(rotation.y), 0.0, cos(rotation.y))
    var direction: Vector3 = Vector3(flat.x, 0.0, flat.y) / dist
    return facing.dot(direction) >= cos(deg_to_rad(Balance.ATTACK_HALF_ARC_DEG))


func _apply_movement(delta: float) -> void:
    _moving = false
    _sprinting = false
    if world == null:
        return
    var move_x: float = Input.get_action_strength("move_right") - Input.get_action_strength("move_left")
    var move_z: float = Input.get_action_strength("move_forward") - Input.get_action_strength("move_back")
    if absf(move_x) < 0.01 and absf(move_z) < 0.01:
        return
    var cam_yaw: float = 0.0
    if camera_rig != null:
        cam_yaw = float(camera_rig.get_yaw())
    var forward: Vector3 = Vector3(-sin(cam_yaw), 0.0, -cos(cam_yaw))
    var right: Vector3 = Vector3(cos(cam_yaw), 0.0, -sin(cam_yaw))
    var direction: Vector3 = right * move_x + forward * move_z
    if direction.length_squared() < 0.0001:
        return
    direction = direction.normalized()
    _moving = true

    var sprinting: bool = Input.is_action_pressed("sprint")
    _sprinting = sprinting
    var speed: float = Balance.WARRIOR_SPRINT_SPEED if sprinting else Balance.WARRIOR_WALK_SPEED
    if attack_active:
        speed *= Balance.ATTACK_MOVE_FACTOR
    var next: Vector3 = global_position + direction * speed * delta
    var xz: Vector2 = world.resolve_position(Vector2(next.x, next.z), BODY_RADIUS)

    # Не проходить сквозь живого волка.
    if enemy != null and is_instance_valid(enemy) and not bool(enemy.get("dead")):
        var enemy_xz: Vector2 = Vector2(enemy.global_position.x, enemy.global_position.z)
        var away: Vector2 = xz - enemy_xz
        if away.length() < WOLF_MIN_DISTANCE:
            if away.length() < 0.001:
                away = Vector2(-direction.x, -direction.z) * WOLF_MIN_DISTANCE
            xz = world.resolve_position(enemy_xz + away.normalized() * WOLF_MIN_DISTANCE, BODY_RADIUS)

    global_position = Vector3(xz.x, world.height_at(xz.x, xz.y), xz.y)
    var target_yaw: float = atan2(direction.x, direction.z)
    rotation.y = lerp_angle(rotation.y, target_yaw, clampf(TURN_RATE * delta, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Анимация и вспышка
# ---------------------------------------------------------------------------

func _stop_swing_tween() -> void:
    if _swing_tween != null and _swing_tween.is_valid():
        _swing_tween.kill()
    _swing_tween = null


func _restore_swing_pose() -> void:
    if _swing_target == null:
        return
    if _swing_target == sword_pivot and sword_pivot != null:
        sword_pivot.rotation = _sword_rest
    elif _swing_target == visual and visual != null:
        visual.rotation = _visual_rest


func _play_swing_animation() -> void:
    _stop_swing_tween()
    if anim.attached:
        # Скелетный клип удара: замах, рубящая дуга, возврат стойки.
        anim.play(CharacterAnim.ATTACK, 0.08, 1.0, true)
        return
    if sword_pivot != null:
        _swing_target = sword_pivot
        sword_pivot.rotation = _sword_rest
        _swing_tween = create_tween()
        _swing_tween.tween_property(sword_pivot, "rotation", _sword_rest + Vector3(-0.45, -0.55, -0.35), Balance.ATTACK_WINDUP).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
        _swing_tween.tween_property(sword_pivot, "rotation", _sword_rest + Vector3(0.85, 0.75, 0.5), Balance.ATTACK_SWING_TIME).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
        _swing_tween.tween_property(sword_pivot, "rotation", _sword_rest + Vector3(0.45, 0.4, 0.3), Balance.ATTACK_RECOVER_TIME).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
        _swing_tween.tween_property(sword_pivot, "rotation", _sword_rest, Balance.ATTACK_RETURN_TIME).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    elif visual != null:
        # Запасной вариант, если в модели нет SwordPivot: наклон и разворот корня модели.
        _swing_target = visual
        visual.rotation = _visual_rest
        _swing_tween = create_tween()
        _swing_tween.tween_property(visual, "rotation", _visual_rest + Vector3(-0.12, 0.25, -0.2), Balance.ATTACK_WINDUP).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
        _swing_tween.tween_property(visual, "rotation", _visual_rest + Vector3(0.2, -0.2, 0.25), Balance.ATTACK_SWING_TIME).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
        _swing_tween.tween_property(visual, "rotation", _visual_rest + Vector3(0.08, -0.08, 0.1), Balance.ATTACK_RECOVER_TIME).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
        _swing_tween.tween_property(visual, "rotation", _visual_rest, Balance.ATTACK_RETURN_TIME).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## Клип по состоянию: смерть → удар → отдача → шаг/бег → покой.
func _update_animation() -> void:
    if not anim.attached:
        return
    if dead:
        anim.play(CharacterAnim.DEATH, 0.12)
    elif attack_active:
        anim.play(CharacterAnim.ATTACK, 0.08)
    elif _hurt_left > 0.0:
        anim.play(CharacterAnim.HURT, 0.06)
    elif _moving:
        anim.play(CharacterAnim.RUN if _sprinting else CharacterAnim.WALK)
    else:
        anim.play(CharacterAnim.IDLE)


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
        _flash_material.albedo_color = Color(1.0, 0.82, 0.7, 0.65)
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
