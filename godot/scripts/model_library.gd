extends RefCounted
## Загрузка согласованных GLB-моделей и простые запасные силуэты.
##
## Модели создаёт отдельный субагент: assets/models/{fir,rock,campfire,warrior,wolf}.glb.
## Деревья — ель TRELLIS.2 (по пайплайну проекта); сосновые pine*.glb больше не используются.
## Пока файла нет (или он не импортирован), игра не падает, а показывает
## примитивный силуэт и сообщает source == "fallback". После слияния godot-art
## и импорта должны использоваться все GLB: source == "glb".

const MODELS: Dictionary = {
    "fir": "res://assets/models/fir.glb",
    "rock": "res://assets/models/rock.glb",
    "campfire": "res://assets/models/campfire.glb",
    "warrior": "res://assets/models/warrior.glb",
    "wolf": "res://assets/models/wolf.glb",
}

## glTF-сцены из Blender приходят с общим корнем NorthTractAssets. Для игры
## приводим имя корня к контрактному имени ассета (Fir, Rock, ...).
const ROOT_NAMES: Dictionary = {
    "fir": "Fir",
    "rock": "Rock",
    "campfire": "Campfire",
    "warrior": "Warrior",
    "wolf": "Wolf",
}


## Возвращает {node: Node3D, source: "glb" | "fallback"}.
static func create_model(kind: String) -> Dictionary:
    var path: String = String(MODELS.get(kind, ""))
    if path != "":
        var packed: PackedScene = _load_scene(path)
        if packed != null:
            var instance: Node = packed.instantiate()
            if instance is Node3D:
                instance.name = String(ROOT_NAMES.get(kind, kind.capitalize()))
                return {"node": instance, "source": "glb"}
            if instance != null:
                instance.free()
    return {"node": make_fallback(kind), "source": "fallback"}


static func _load_scene(path: String) -> PackedScene:
    if not ResourceLoader.exists(path):
        return null
    var resource: Resource = load(path)
    if resource is PackedScene:
        return resource
    return null


static func _mat(color: Color, roughness: float = 0.9, emission: Color = Color(0.0, 0.0, 0.0, 0.0)) -> StandardMaterial3D:
    var material: StandardMaterial3D = StandardMaterial3D.new()
    material.albedo_color = color
    material.roughness = roughness
    material.metallic = 0.0
    if emission.a > 0.0:
        material.emission_enabled = true
        material.emission = Color(emission.r, emission.g, emission.b)
        material.emission_energy_multiplier = 1.6
    return material


static func _add_part(parent: Node3D, part_name: String, mesh: Mesh, pos: Vector3, color: Color, rot_deg: Vector3 = Vector3.ZERO, scale_value: Vector3 = Vector3.ONE, emission: Color = Color(0.0, 0.0, 0.0, 0.0)) -> MeshInstance3D:
    var part: MeshInstance3D = MeshInstance3D.new()
    part.name = part_name
    part.mesh = mesh
    part.material_override = _mat(color, 0.9, emission)
    part.position = pos
    part.rotation_degrees = rot_deg
    part.scale = scale_value
    parent.add_child(part)
    return part


static func _box(size: Vector3) -> BoxMesh:
    var mesh: BoxMesh = BoxMesh.new()
    mesh.size = size
    return mesh


static func _capsule(radius: float, height: float) -> CapsuleMesh:
    var mesh: CapsuleMesh = CapsuleMesh.new()
    mesh.radius = radius
    mesh.height = height
    mesh.radial_segments = 10
    mesh.rings = 4
    return mesh


static func _sphere(radius: float, height: float) -> SphereMesh:
    var mesh: SphereMesh = SphereMesh.new()
    mesh.radius = radius
    mesh.height = height
    mesh.radial_segments = 10
    mesh.rings = 5
    return mesh


static func _cylinder(top_radius: float, bottom_radius: float, height: float, segments: int = 8) -> CylinderMesh:
    var mesh: CylinderMesh = CylinderMesh.new()
    mesh.top_radius = top_radius
    mesh.bottom_radius = bottom_radius
    mesh.height = height
    mesh.radial_segments = segments
    mesh.rings = 1
    return mesh


## Запасные силуэты, только если GLB ещё не импортирован.
static func make_fallback(kind: String) -> Node3D:
    match kind:
        "fir":
            return _fallback_fir()
        "rock":
            return _fallback_rock()
        "campfire":
            return _fallback_campfire()
        "warrior":
            return _fallback_warrior()
        "wolf":
            return _fallback_wolf()
        _:
            var empty: Node3D = Node3D.new()
            empty.name = "Fallback"
            return empty


static func _fallback_fir() -> Node3D:
    var root: Node3D = Node3D.new()
    root.name = "Fir"
    _add_part(root, "Trunk", _cylinder(0.14, 0.24, 5.0, 6), Vector3(0.0, 2.5, 0.0), Color(0.24, 0.18, 0.13))
    _add_part(root, "CrownLow", _cylinder(0.0, 1.55, 2.4, 7), Vector3(0.0, 3.3, 0.0), Color(0.13, 0.22, 0.19))
    _add_part(root, "CrownMid", _cylinder(0.0, 1.2, 2.2, 7), Vector3(0.0, 4.5, 0.0), Color(0.15, 0.25, 0.21))
    _add_part(root, "CrownTop", _cylinder(0.0, 0.85, 2.0, 7), Vector3(0.0, 5.6, 0.0), Color(0.17, 0.28, 0.23))
    return root


static func _fallback_rock() -> Node3D:
    var root: Node3D = Node3D.new()
    root.name = "Rock"
    _add_part(root, "Boulder", _sphere(0.8, 1.15), Vector3(0.0, 0.28, 0.0), Color(0.34, 0.35, 0.36), Vector3.ZERO, Vector3(1.1, 0.82, 0.9))
    _add_part(root, "StoneA", _sphere(0.38, 0.55), Vector3(0.55, 0.18, 0.25), Color(0.31, 0.32, 0.33))
    _add_part(root, "StoneB", _sphere(0.25, 0.36), Vector3(-0.45, 0.13, 0.2), Color(0.3, 0.31, 0.32))
    return root


static func _fallback_campfire() -> Node3D:
    var root: Node3D = Node3D.new()
    root.name = "Campfire"
    for i in range(6):
        var angle: float = TAU * float(i) / 6.0
        _add_part(
            root, "Stone%d" % i, _sphere(0.14, 0.22),
            Vector3(cos(angle) * 0.62, 0.08, sin(angle) * 0.62),
            Color(0.32, 0.33, 0.34)
        )
    _add_part(root, "LogA", _box(Vector3(0.95, 0.12, 0.14)), Vector3(0.0, 0.16, 0.0), Color(0.24, 0.16, 0.1), Vector3(0.0, 15.0, 0.0))
    _add_part(root, "LogB", _box(Vector3(0.95, 0.12, 0.14)), Vector3(0.0, 0.18, 0.0), Color(0.21, 0.14, 0.09), Vector3(0.0, 75.0, 0.0))
    _add_part(root, "LogC", _box(Vector3(0.95, 0.12, 0.14)), Vector3(0.0, 0.2, 0.0), Color(0.23, 0.15, 0.1), Vector3(0.0, 135.0, 0.0))
    _add_part(root, "FlameLow", _cylinder(0.0, 0.22, 0.5, 6), Vector3(0.0, 0.45, 0.0), Color(1.0, 0.55, 0.18), Vector3.ZERO, Vector3.ONE, Color(1.0, 0.45, 0.1, 1.0))
    _add_part(root, "FlameHigh", _cylinder(0.0, 0.13, 0.45, 6), Vector3(0.05, 0.64, 0.0), Color(1.0, 0.72, 0.3), Vector3.ZERO, Vector3.ONE, Color(1.0, 0.55, 0.15, 1.0))
    return root


static func _fallback_warrior() -> Node3D:
    var root: Node3D = Node3D.new()
    root.name = "Warrior"
    _add_part(root, "LegLeft", _box(Vector3(0.17, 0.62, 0.2)), Vector3(-0.14, 0.31, 0.0), Color(0.17, 0.16, 0.15))
    _add_part(root, "LegRight", _box(Vector3(0.17, 0.62, 0.2)), Vector3(0.14, 0.31, 0.0), Color(0.17, 0.16, 0.15))
    _add_part(root, "Torso", _capsule(0.29, 0.9), Vector3(0.0, 1.15, 0.0), Color(0.3, 0.25, 0.2))
    _add_part(root, "Belt", _box(Vector3(0.52, 0.09, 0.32)), Vector3(0.0, 0.96, 0.0), Color(0.15, 0.12, 0.1))
    _add_part(root, "Shoulders", _box(Vector3(0.72, 0.16, 0.3)), Vector3(0.0, 1.52, 0.0), Color(0.36, 0.37, 0.38))
    _add_part(root, "Head", _sphere(0.17, 0.36), Vector3(0.0, 1.78, 0.0), Color(0.62, 0.5, 0.4))
    _add_part(root, "Shield", _box(Vector3(0.08, 0.55, 0.42)), Vector3(-0.44, 1.15, 0.12), Color(0.22, 0.28, 0.32), Vector3(0.0, 0.0, 8.0))

    var pivot: Node3D = Node3D.new()
    pivot.name = "SwordPivot"
    pivot.position = Vector3(0.46, 1.36, 0.06)
    pivot.rotation_degrees = Vector3(12.0, 0.0, -14.0)
    root.add_child(pivot)
    _add_part(pivot, "Blade", _box(Vector3(0.065, 0.95, 0.035)), Vector3(0.0, 0.52, 0.04), Color(0.66, 0.68, 0.7))
    _add_part(pivot, "Guard", _box(Vector3(0.26, 0.055, 0.07)), Vector3(0.0, 0.06, 0.04), Color(0.36, 0.28, 0.15))
    _add_part(pivot, "Grip", _box(Vector3(0.05, 0.2, 0.05)), Vector3(0.0, -0.05, 0.04), Color(0.2, 0.14, 0.1))
    return root


static func _fallback_wolf() -> Node3D:
    var root: Node3D = Node3D.new()
    root.name = "Wolf"
    var fur: Color = Color(0.31, 0.32, 0.34)
    var dark: Color = Color(0.22, 0.22, 0.24)
    _add_part(root, "Body", _capsule(0.26, 1.05), Vector3(0.0, 0.64, 0.0), fur, Vector3(90.0, 0.0, 0.0))
    _add_part(root, "Chest", _sphere(0.28, 0.5), Vector3(0.0, 0.66, 0.28), fur, Vector3.ZERO, Vector3(0.95, 0.9, 1.0))
    _add_part(root, "Head", _sphere(0.2, 0.37), Vector3(0.0, 0.86, 0.55), Color(0.35, 0.36, 0.38))
    _add_part(root, "Snout", _box(Vector3(0.15, 0.13, 0.24)), Vector3(0.0, 0.78, 0.77), Color(0.28, 0.28, 0.3))
    _add_part(root, "EarLeft", _cylinder(0.0, 0.065, 0.18, 5), Vector3(-0.11, 1.04, 0.48), fur)
    _add_part(root, "EarRight", _cylinder(0.0, 0.065, 0.18, 5), Vector3(0.11, 1.04, 0.48), fur)
    _add_part(root, "LegFrontLeft", _box(Vector3(0.1, 0.52, 0.12)), Vector3(-0.15, 0.26, 0.26), dark)
    _add_part(root, "LegFrontRight", _box(Vector3(0.1, 0.52, 0.12)), Vector3(0.15, 0.26, 0.26), dark)
    _add_part(root, "LegBackLeft", _box(Vector3(0.1, 0.52, 0.12)), Vector3(-0.15, 0.26, -0.28), dark)
    _add_part(root, "LegBackRight", _box(Vector3(0.1, 0.52, 0.12)), Vector3(0.15, 0.26, -0.28), dark)
    _add_part(root, "Tail", _box(Vector3(0.11, 0.12, 0.55)), Vector3(0.0, 0.76, -0.62), dark, Vector3(-25.0, 0.0, 0.0))
    _add_part(root, "EyeLeft", _sphere(0.024, 0.05), Vector3(-0.09, 0.93, 0.72), Color(1.0, 0.78, 0.3), Vector3.ZERO, Vector3.ONE, Color(1.0, 0.6, 0.15, 1.0))
    _add_part(root, "EyeRight", _sphere(0.024, 0.05), Vector3(0.09, 0.93, 0.72), Color(1.0, 0.78, 0.3), Vector3.ZERO, Vector3.ONE, Color(1.0, 0.6, 0.15, 1.0))
    return root
