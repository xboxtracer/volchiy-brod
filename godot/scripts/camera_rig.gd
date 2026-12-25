extends Node3D
## Орбитальная камера от третьего лица.
##
## yaw = 0 — камера позади героя и смотрит на север (-Z).
## Мышь вращает камеру только при захваченном указателе; колесо меняет дистанцию
## в пределах DISTANCE_MIN..DISTANCE_MAX. Наклон ограничен PITCH_MIN_DEG..PITCH_MAX_DEG.

const LOOK_SENS_X: float = 0.0026
const LOOK_SENS_Y: float = 0.0019
const PITCH_MIN_DEG: float = -10.0
const PITCH_MAX_DEG: float = 62.0
const PITCH_DEFAULT_DEG: float = 16.0
const DISTANCE_MIN: float = 3.6
const DISTANCE_MAX: float = 10.5
const DISTANCE_DEFAULT: float = 7.4
const ZOOM_STEP: float = 0.65
const TARGET_HEIGHT: float = 1.55
const LOOK_TARGET_RISE: float = 0.15
const CAMERA_FOV: float = 62.0
const CAMERA_NEAR: float = 0.08
const CAMERA_FAR: float = 180.0
const GROUND_CLEARANCE: float = 0.45
const SHAKE_FREQ: float = 38.0

var player: Node3D = null
var world: Node3D = null
var camera: Camera3D = null
var yaw: float = 0.0
var pitch_deg: float = PITCH_DEFAULT_DEG
var distance: float = DISTANCE_DEFAULT
var enabled: bool = true

var _shake_time: float = 0.0
var _shake_duration: float = 0.0
var _shake_strength: float = 0.0
var _shake_phase: float = 0.0


func _ready() -> void:
    process_priority = 10
    camera = Camera3D.new()
    camera.name = "Camera"
    camera.fov = CAMERA_FOV
    camera.near = CAMERA_NEAR
    camera.far = CAMERA_FAR
    add_child(camera)
    camera.current = true
    update_camera()


func _process(delta: float) -> void:
    _update_shake(delta)
    update_camera()


func _unhandled_input(event: InputEvent) -> void:
    if not enabled:
        return
    if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
        add_look(event.relative)
    elif event is InputEventMouseButton and event.pressed and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
        if event.button_index == MOUSE_BUTTON_WHEEL_UP:
            distance = clampf(distance - ZOOM_STEP, DISTANCE_MIN, DISTANCE_MAX)
        elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
            distance = clampf(distance + ZOOM_STEP, DISTANCE_MIN, DISTANCE_MAX)


func _update_shake(delta: float) -> void:
    if _shake_time > 0.0:
        _shake_time = maxf(0.0, _shake_time - delta)
        _shake_phase += delta * SHAKE_FREQ
        if _shake_time <= 0.0:
            _shake_strength = 0.0


## Поворот камеры на delta в пикселях мыши (или синтетически из benchmark).
func add_look(relative: Vector2) -> void:
    yaw = wrapf(yaw - relative.x * LOOK_SENS_X, -PI, PI)
    pitch_deg = clampf(pitch_deg + rad_to_deg(relative.y * LOOK_SENS_Y), PITCH_MIN_DEG, PITCH_MAX_DEG)


func set_yaw(value: float, immediate: bool = false) -> void:
    yaw = wrapf(value, -PI, PI)
    if immediate:
        update_camera()


func get_yaw() -> float:
    return yaw


## Горизонтальное направление взгляда камеры (единичный вектор).
func get_forward() -> Vector3:
    return Vector3(-sin(yaw), 0.0, -cos(yaw))


func reset_view() -> void:
    yaw = 0.0
    pitch_deg = PITCH_DEFAULT_DEG
    distance = DISTANCE_DEFAULT
    _shake_time = 0.0
    _shake_strength = 0.0
    update_camera()


func snap() -> void:
    update_camera()


func update_camera() -> void:
    if camera == null:
        return
    if player == null or not is_instance_valid(player):
        return
    var target: Vector3 = player.global_position + Vector3(0.0, TARGET_HEIGHT, 0.0)
    var yaw_rad: float = yaw
    var pitch_rad: float = deg_to_rad(pitch_deg)
    var offset: Vector3 = Vector3(
        sin(yaw_rad) * cos(pitch_rad),
        sin(pitch_rad),
        cos(yaw_rad) * cos(pitch_rad)
    ) * distance
    var camera_pos: Vector3 = target + offset
    if world != null:
        var ground: float = world.height_at(camera_pos.x, camera_pos.z)
        if camera_pos.y < ground + GROUND_CLEARANCE:
            camera_pos.y = ground + GROUND_CLEARANCE
    camera.global_position = camera_pos
    camera.look_at(target + Vector3(0.0, LOOK_TARGET_RISE, 0.0), Vector3.UP)
    if _shake_time > 0.0:
        var fade: float = _shake_time / maxf(_shake_duration, 0.0001)
        var shake_offset: Vector3 = Vector3(
            sin(_shake_phase * 1.31),
            cos(_shake_phase * 1.73),
            sin(_shake_phase * 0.77)
        ) * _shake_strength * fade
        camera.global_position += shake_offset


func shake(strength: float, duration: float) -> void:
    _shake_strength = maxf(_shake_strength, strength)
    _shake_duration = maxf(duration, 0.01)
    _shake_time = maxf(_shake_time, duration)
