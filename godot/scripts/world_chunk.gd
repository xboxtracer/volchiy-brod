extends Node3D
## Детерминированный чанк северного тракта 64×64 м.
##
## Рельеф, тропа, цвета вершин, ели, валуны, костёр, свет, небо и туман
## строятся кодом по seed. Физического движка нет: высота берётся из height_at(),
## препятствия — круги в obstacles (x, z, радиус). GLB-модели загружаются из
## res://assets/models/; если файла ещё нет, используется примитивный силуэт.

const ModelLibrary = preload("res://scripts/model_library.gd")
const WC = preload("res://scripts/world_constants.gd")
const Quality = preload("res://scripts/quality.gd")

const HALF_EXTENT: float = WC.HALF_EXTENT
const WALK_LIMIT: float = WC.WALK_LIMIT
const GRID_CELLS: int = 96
const PINE_COUNT: int = 38
const ROCK_COUNT: int = 16
const PINE_SPACING: float = 2.5
const ROCK_SPACING: float = 1.8
const PINE_MIN_OFFSET: float = WC.PATH_CLEAR_RADIUS
const PINE_SCALE_MIN: float = 0.82
const PINE_SCALE_MAX: float = 1.28
const ROCK_SCALE_MIN: float = 0.55
const ROCK_SCALE_MAX: float = 1.35
const HIGH_GRASS_COUNT: int = 620
const HIGH_FERN_COUNT: int = 140
const HIGH_FOLIAGE_MIN_Z: float = -21.0
const HIGH_FOLIAGE_MAX_Z: float = 19.0
const HIGH_FOLIAGE_X_LIMIT: float = 21.0
const HIGH_TREE_COUNT: int = 8
const HIGH_ROCK_COUNT: int = 6
const HIGH_DETAIL_MIN_Z: float = -25.0
const HIGH_DETAIL_MAX_Z: float = 12.0
const HIGH_DETAIL_X_LIMIT: float = 20.0

const GRASS_A: Color = Color(0.20, 0.26, 0.22)
const GRASS_B: Color = Color(0.36, 0.34, 0.24)
const DIRT: Color = Color(0.40, 0.32, 0.23)
const MUD: Color = Color(0.25, 0.21, 0.16)
const FROST: Color = Color(0.62, 0.67, 0.70)

var seed_value: int = 1337
var quality_id: String = Quality.DEFAULT_PRESET
## (x, z, радиус) круговых препятствий для актёров.
var obstacles: Array[Vector3] = []
## "pine"/"rock"/"campfire" → "glb" | "fallback" | "none".
var model_sources: Dictionary = {}
var pine_instances: Array[Node3D] = []
var rock_instances: Array[Node3D] = []
var foliage_instances: Array[MultiMeshInstance3D] = []
var detail_model_sources: Dictionary = {}
var campfire_instance: Node3D = null
var campfire_position: Vector3 = Vector3.ZERO

var terrain_mesh: ArrayMesh = null
var terrain_vertex_count: int = 0
var environment: Environment = null
var environment_node: WorldEnvironment = null
var sun: DirectionalLight3D = null
var fire_light: OmniLight3D = null

var _built: bool = false
var _time: float = 0.0
var _fire_base_energy: float = 2.2

# Фазы детерминированного шума (зависят только от seed).
var _phase_a: float = 0.0
var _phase_b: float = 0.0
var _phase_c: float = 0.0
var _phase_d: float = 0.0
var _phase_e: float = 0.0
var _phase_f: float = 0.0
var _phase_g: float = 0.0
var _phase_h: float = 0.0


func _init(p_seed: int = 1337) -> void:
    seed_value = p_seed
    _init_phases(p_seed)


func _ready() -> void:
    if not _built:
        rebuild()


func _process(delta: float) -> void:
    _time += delta
    if fire_light != null and is_instance_valid(fire_light):
        var flicker: float = 0.86 + 0.09 * sin(_time * 11.0) + 0.05 * sin(_time * 17.3 + 1.7)
        fire_light.light_energy = _fire_base_energy * flicker


func _init_phases(p_seed: int) -> void:
    var rng: RandomNumberGenerator = RandomNumberGenerator.new()
    rng.seed = p_seed + 7919
    _phase_a = rng.randf_range(0.0, TAU)
    _phase_b = rng.randf_range(0.0, TAU)
    _phase_c = rng.randf_range(0.0, TAU)
    _phase_d = rng.randf_range(0.0, TAU)
    _phase_e = rng.randf_range(0.0, TAU)
    _phase_f = rng.randf_range(0.0, TAU)
    _phase_g = rng.randf_range(0.0, TAU)
    _phase_h = rng.randf_range(0.0, TAU)


## Сменить seed. Если чанк уже построен, он перестраивается детерминированно.
func set_seed(p_seed: int) -> void:
    if p_seed == seed_value and _built:
        return
    seed_value = p_seed
    _init_phases(p_seed)
    if _built:
        rebuild()


func set_quality(preset_id: String) -> void:
    var change_detail := (quality_id == "high") != (preset_id == "high")
    quality_id = preset_id
    if change_detail and _built:
        rebuild()
    else:
        Quality.apply_world(quality_id, self)


## Полная (пере)сборка содержимого чанка.
func rebuild() -> void:
    _built = true
    for child in get_children():
        remove_child(child)
        child.queue_free()
    obstacles.clear()
    pine_instances.clear()
    rock_instances.clear()
    foliage_instances.clear()
    detail_model_sources.clear()
    campfire_instance = null
    model_sources.clear()
    terrain_mesh = null
    terrain_vertex_count = 0
    environment = null
    environment_node = null
    sun = null
    fire_light = null

    _build_environment()
    _build_terrain()
    _build_far_ground()
    _build_far_ridges()
    _build_forest()
    if quality_id == "high":
        _build_high_detail_models()
        _build_high_foliage()
    _build_campfire()
    Quality.apply_world(quality_id, self)


# ---------------------------------------------------------------------------
# Рельеф и тропа
# ---------------------------------------------------------------------------

## Осевая линия тропы: x как функция z (север — это -Z).
func path_x(z: float) -> float:
    return 2.4 * sin(z * 0.105 + _phase_a) + 0.7 * sin(z * 0.23 + _phase_b)


func _path_profile(z: float) -> float:
    return 0.3 * sin(z * 0.09 + _phase_c) - 0.03 * z


## Высота поверхности в мировых координатах. Чистая функция от seed и (x, z).
func height_at(x: float, z: float) -> float:
    var off_path: float = absf(x - path_x(z))
    var blend: float = smoothstep(2.4, 7.5, off_path)
    var hills: float = (
        0.9 * sin(x * 0.17 + _phase_d) * cos(z * 0.14 + _phase_e)
        + 0.45 * sin((x + z) * 0.21 + _phase_f)
        + 0.18 * sin(x * 0.47 + _phase_g) * sin(z * 0.39 + _phase_h)
    )
    var rim_x: float = smoothstep(23.0, 32.0, absf(x))
    var rim_z: float = smoothstep(25.0, 32.0, absf(z))
    var rim: float = maxf(rim_x, rim_z)
    return _path_profile(z) + hills * blend + rim * rim * (2.6 + 0.6 * sin(x * 0.31 + _phase_d))


func _normal_at(x: float, z: float) -> Vector3:
    var e: float = 0.22
    var h_left: float = height_at(x - e, z)
    var h_right: float = height_at(x + e, z)
    var h_north: float = height_at(x, z - e)
    var h_south: float = height_at(x, z + e)
    return Vector3(h_left - h_right, 2.0 * e, h_north - h_south).normalized()


func _slope_at(x: float, z: float) -> float:
    var e: float = 0.5
    var gx: float = (height_at(x + e, z) - height_at(x - e, z)) / (2.0 * e)
    var gz: float = (height_at(x, z + e) - height_at(x, z - e)) / (2.0 * e)
    return sqrt(gx * gx + gz * gz)


func _ground_color(x: float, z: float, h: float) -> Color:
    var off_path: float = absf(x - path_x(z))
    var wobble: float = 0.5 + 0.5 * sin(x * 0.41 + _phase_g) * cos(z * 0.33 + _phase_h)
    var grass: Color = GRASS_A.lerp(GRASS_B, clampf(wobble, 0.0, 1.0))
    var dirt_edge: float = 1.0 - smoothstep(1.35, 2.45, off_path)
    var color: Color = grass.lerp(DIRT, dirt_edge)
    var rut: float = 1.0 - smoothstep(0.0, 0.7, off_path)
    color = color.lerp(MUD, rut * 0.55)
    var frost: float = smoothstep(2.6, 4.4, h) * 0.35
    color = color.lerp(FROST, clampf(frost, 0.0, 0.35))
    color.a = 1.0
    return color


# ---------------------------------------------------------------------------
# Небо, туман, свет
# ---------------------------------------------------------------------------

func _build_environment() -> void:
    var env: Environment = Environment.new()
    env.background_mode = Environment.BG_SKY
    var sky: Sky = Sky.new()
    var sky_mat: ProceduralSkyMaterial = ProceduralSkyMaterial.new()
    sky_mat.sky_top_color = Color(0.19, 0.27, 0.38)
    sky_mat.sky_horizon_color = Color(0.62, 0.64, 0.64)
    sky_mat.ground_bottom_color = Color(0.10, 0.13, 0.14)
    sky_mat.ground_horizon_color = Color(0.44, 0.49, 0.48)
    sky_mat.sky_curve = 0.18
    sky_mat.ground_curve = 0.08
    sky_mat.sun_angle_max = 18.0
    sky_mat.sun_curve = 0.1
    sky_mat.sky_energy_multiplier = 1.0
    sky_mat.ground_energy_multiplier = 1.0
    sky.sky_material = sky_mat
    env.sky = sky
    env.background_energy_multiplier = 0.9
    env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
    env.ambient_light_sky_contribution = 1.0
    env.ambient_light_energy = 0.85
    env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
    env.fog_enabled = true
    env.fog_light_color = Color(0.55, 0.62, 0.67)
    env.fog_light_energy = 0.85
    env.fog_sun_scatter = 0.15
    env.fog_density = 0.011
    env.fog_aerial_perspective = 0.3
    env.fog_sky_affect = 0.45
    environment = env

    var world_env: WorldEnvironment = WorldEnvironment.new()
    world_env.name = "Environment"
    world_env.environment = env
    add_child(world_env)
    environment_node = world_env

    var light: DirectionalLight3D = DirectionalLight3D.new()
    light.name = "Sun"
    light.rotation_degrees = Vector3(-38.0, -32.0, 0.0)
    light.light_color = Color(1.0, 0.89, 0.76)
    light.light_energy = 1.25
    light.shadow_enabled = true
    light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
    light.directional_shadow_max_distance = 58.0
    light.directional_shadow_split_1 = 0.28
    light.shadow_bias = 0.05
    light.shadow_normal_bias = 1.4
    add_child(light)
    sun = light


func _build_terrain() -> void:
    var detailed := quality_id == "high"
    var cells: int = GRID_CELLS * 2 if detailed else GRID_CELLS
    var row: int = cells + 1
    var verts: PackedVector3Array = PackedVector3Array()
    var normals: PackedVector3Array = PackedVector3Array()
    var colors: PackedColorArray = PackedColorArray()
    var uv := PackedVector2Array()
    if detailed:
        uv.resize(row * row)
    var indices: PackedInt32Array = PackedInt32Array()
    verts.resize(row * row)
    normals.resize(row * row)
    colors.resize(row * row)
    var step: float = (HALF_EXTENT * 2.0) / float(cells)
    for iz in range(row):
        var z: float = -HALF_EXTENT + float(iz) * step
        var centre := path_x(z)
        for ix in range(row):
            var x: float = -HALF_EXTENT + float(ix) * step
            var index: int = iz * row + ix
            var h: float = height_at(x, z)
            verts[index] = Vector3(x, h, z)
            normals[index] = _normal_at(x, z)
            colors[index] = _ground_color(x, z, h)
            if detailed:
                uv[index] = Vector2(x - centre, z)
    for iz in range(cells):
        for ix in range(cells):
            var a: int = iz * row + ix
            var b: int = a + 1
            var c: int = a + row
            var d: int = c + 1
            # Godot считает лицевой стороной обход по часовой стрелке.
            # Вид сверху: a (СЗ) → b (СВ) → c (ЮЗ), затем b → d → c.
            indices.append(a)
            indices.append(b)
            indices.append(c)
            indices.append(b)
            indices.append(d)
            indices.append(c)

    var arrays: Array = []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = verts
    arrays[Mesh.ARRAY_NORMAL] = normals
    arrays[Mesh.ARRAY_COLOR] = colors
    if detailed:
        arrays[Mesh.ARRAY_TEX_UV] = uv
    arrays[Mesh.ARRAY_INDEX] = indices
    var mesh: ArrayMesh = ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)

    var material: StandardMaterial3D = StandardMaterial3D.new()
    material.vertex_color_use_as_albedo = true
    material.vertex_color_is_srgb = true
    material.roughness = 0.96
    material.metallic = 0.0

    var terrain: MeshInstance3D = MeshInstance3D.new()
    terrain.name = "Terrain"
    terrain.mesh = mesh
    terrain.material_override = material
    if detailed:
        var ground := ShaderMaterial.new()
        ground.shader = load("res://assets/high/ground.gdshader")
        for layer in ["gravel", "moss"]:
            ground.set_shader_parameter(layer, load("res://assets/high/%s.png" % layer))
        terrain.material_override = ground
    terrain.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(terrain)
    terrain_mesh = mesh
    terrain_vertex_count = row * row


func _build_far_ground() -> void:
    var plane: PlaneMesh = PlaneMesh.new()
    plane.size = Vector2(420.0, 420.0)
    plane.subdivide_width = 0
    plane.subdivide_depth = 0
    var material: StandardMaterial3D = StandardMaterial3D.new()
    material.albedo_color = Color(0.15, 0.19, 0.16)
    material.roughness = 1.0
    plane.material = material
    var ground: MeshInstance3D = MeshInstance3D.new()
    ground.name = "FarGround"
    ground.mesh = plane
    ground.position = Vector3(0.0, -2.6, 0.0)
    ground.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(ground)


func _build_far_ridges() -> void:
    var rng: RandomNumberGenerator = RandomNumberGenerator.new()
    rng.seed = seed_value + 31337
    var ridge_material: StandardMaterial3D = StandardMaterial3D.new()
    ridge_material.albedo_color = Color(0.27, 0.33, 0.38)
    ridge_material.roughness = 1.0
    var container: Node3D = Node3D.new()
    container.name = "FarRidges"
    add_child(container)
    var count: int = 10
    for i in range(count):
        var angle: float = TAU * float(i) / float(count) + rng.randf_range(-0.15, 0.15)
        var dist: float = rng.randf_range(82.0, 108.0)
        var radius: float = rng.randf_range(16.0, 27.0)
        var height: float = rng.randf_range(15.0, 28.0)
        var cone: CylinderMesh = CylinderMesh.new()
        cone.top_radius = 0.0
        cone.bottom_radius = radius
        cone.height = height
        cone.radial_segments = 7
        cone.rings = 1
        var ridge: MeshInstance3D = MeshInstance3D.new()
        ridge.name = "Ridge%d" % i
        ridge.mesh = cone
        ridge.material_override = ridge_material
        ridge.position = Vector3(cos(angle) * dist, height * 0.5 - 4.0, sin(angle) * dist)
        ridge.rotation.y = rng.randf_range(0.0, TAU)
        ridge.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        container.add_child(ridge)


# ---------------------------------------------------------------------------
# Ели, валуны, костёр
# ---------------------------------------------------------------------------

func _player_start_xz() -> Vector2:
    return Vector2(path_x(WC.PLAYER_START_Z), WC.PLAYER_START_Z)


func _wolf_start_xz() -> Vector2:
    return Vector2(path_x(WC.WOLF_START_Z) + WC.WOLF_START_SIDE_OFFSET, WC.WOLF_START_Z)


func _campfire_xz() -> Vector2:
    return Vector2(path_x(WC.CAMPFIRE_Z) + WC.CAMPFIRE_PATH_OFFSET, WC.CAMPFIRE_Z)


func _too_close(points: Array, point: Vector2, min_distance: float) -> bool:
    for other in points:
        var other_point: Vector2 = other
        if other_point.distance_to(point) < min_distance:
            return true
    return false


func _record_source(kind: String, source: String) -> void:
    if not model_sources.has(kind) or source != "glb":
        model_sources[kind] = source


func _build_forest() -> void:
    var rng: RandomNumberGenerator = RandomNumberGenerator.new()
    rng.seed = seed_value * 7919 + 17

    var forest: Node3D = Node3D.new()
    forest.name = "Forest"
    add_child(forest)
    var placed: Array = []
    var attempts: int = 0
    while pine_instances.size() < PINE_COUNT and attempts < PINE_COUNT * 60:
        attempts += 1
        var x: float = rng.randf_range(-WALK_LIMIT + 0.6, WALK_LIMIT - 0.6)
        var z: float = rng.randf_range(-WALK_LIMIT + 0.6, WALK_LIMIT - 0.6)
        var point: Vector2 = Vector2(x, z)
        if absf(x - path_x(z)) < PINE_MIN_OFFSET:
            continue
        if point.distance_to(_player_start_xz()) < 4.5:
            continue
        if point.distance_to(_campfire_xz()) < 3.2:
            continue
        if _too_close(placed, point, PINE_SPACING):
            continue
        if _slope_at(x, z) > 0.55:
            continue
        var scale_factor: float = rng.randf_range(PINE_SCALE_MIN, PINE_SCALE_MAX)
        var made: Dictionary = ModelLibrary.create_model("pine")
        var pine: Node3D = made["node"]
        pine.position = Vector3(x, height_at(x, z), z)
        pine.rotation.y = rng.randf_range(0.0, TAU)
        pine.scale = Vector3.ONE * scale_factor
        forest.add_child(pine)
        pine_instances.append(pine)
        placed.append(point)
        obstacles.append(Vector3(x, z, 0.34 * scale_factor))
        _record_source("pine", made["source"])
    if not model_sources.has("pine"):
        model_sources["pine"] = "none"

    var rocks: Node3D = Node3D.new()
    rocks.name = "Rocks"
    add_child(rocks)
    placed.clear()
    attempts = 0
    while rock_instances.size() < ROCK_COUNT and attempts < ROCK_COUNT * 60:
        attempts += 1
        var x: float = rng.randf_range(-WALK_LIMIT + 0.4, WALK_LIMIT - 0.4)
        var z: float = rng.randf_range(-WALK_LIMIT + 0.4, WALK_LIMIT - 0.4)
        var point: Vector2 = Vector2(x, z)
        if absf(x - path_x(z)) < 2.3:
            continue
        if point.distance_to(_player_start_xz()) < 2.5:
            continue
        if point.distance_to(_campfire_xz()) < 2.2:
            continue
        if point.distance_to(_wolf_start_xz()) < 2.5:
            continue
        if _too_close(placed, point, ROCK_SPACING):
            continue
        if _slope_at(x, z) > 0.65:
            continue
        var scale_factor: float = rng.randf_range(ROCK_SCALE_MIN, ROCK_SCALE_MAX)
        var radius: float = 0.72 * scale_factor
        var blocked: bool = false
        for existing in obstacles:
            var existing_center: Vector2 = Vector2(existing.x, existing.y)
            if existing_center.distance_to(point) < existing.z + radius + 0.5:
                blocked = true
                break
        if blocked:
            continue
        var made: Dictionary = ModelLibrary.create_model("rock")
        var rock: Node3D = made["node"]
        rock.position = Vector3(x, height_at(x, z), z)
        rock.rotation.y = rng.randf_range(0.0, TAU)
        rock.scale = Vector3.ONE * scale_factor
        rocks.add_child(rock)
        rock_instances.append(rock)
        placed.append(point)
        obstacles.append(Vector3(x, z, radius))
        _record_source("rock", made["source"])
    if not model_sources.has("rock"):
        model_sources["rock"] = "none"


func _build_campfire() -> void:
    var made: Dictionary = ModelLibrary.create_model("campfire")
    var campfire: Node3D = made["node"]
    _record_source("campfire", made["source"])
    var camp_xz: Vector2 = _campfire_xz()
    campfire_position = Vector3(camp_xz.x, height_at(camp_xz.x, camp_xz.y), camp_xz.y)
    campfire.position = campfire_position
    campfire.rotation.y = -0.5
    var site: Node3D = Node3D.new()
    site.name = "CampfireSite"
    add_child(site)
    site.add_child(campfire)
    campfire_instance = campfire
    obstacles.append(Vector3(camp_xz.x, camp_xz.y, 0.8))

    fire_light = OmniLight3D.new()
    fire_light.name = "FireLight"
    fire_light.position = campfire_position + Vector3(0.0, 1.1, 0.0)
    fire_light.light_color = Color(1.0, 0.56, 0.25)
    fire_light.light_energy = _fire_base_energy
    fire_light.omni_range = 10.0
    fire_light.omni_attenuation = 1.35
    fire_light.shadow_enabled = false
    fire_light.light_specular = 0.3
    add_child(fire_light)


func _find_mesh(node: Node) -> Mesh:
    if node is MeshInstance3D:
        return (node as MeshInstance3D).mesh
    for child in node.get_children():
        var found: Mesh = _find_mesh(child)
        if found != null:
            return found
    return null


func _load_high_foliage_mesh(path: String) -> Mesh:
    var packed: PackedScene = load(path)
    if packed == null:
        return null
    var instance: Node = packed.instantiate()
    var mesh: Mesh = _find_mesh(instance)
    instance.free()
    return mesh


func _foliage_material(kind: String) -> ShaderMaterial:
    var material := ShaderMaterial.new()
    material.shader = load("res://assets/high/foliage.gdshader")
    if kind == "fern":
        material.set_shader_parameter("base_color", Color(0.16, 0.30, 0.19, 1.0))
        material.set_shader_parameter("tip_color", Color(0.38, 0.55, 0.26, 1.0))
    else:
        material.set_shader_parameter("base_color", Color(0.13, 0.27, 0.17, 1.0))
        material.set_shader_parameter("tip_color", Color(0.35, 0.52, 0.23, 1.0))
    return material


func _build_high_foliage() -> void:
    var grass_mesh: Mesh = _load_high_foliage_mesh("res://assets/high/grass.glb")
    var fern_mesh: Mesh = _load_high_foliage_mesh("res://assets/high/fern.glb")
    if grass_mesh == null or fern_mesh == null:
        push_warning("High foliage meshes are unavailable")
        return

    var foliage_root := Node3D.new()
    foliage_root.name = "HighFoliage"
    add_child(foliage_root)
    var rng := RandomNumberGenerator.new()
    rng.seed = seed_value * 104729 + 2718
    _add_foliage_multimesh(foliage_root, "GrassMultiMesh", grass_mesh, _foliage_material("grass"), HIGH_GRASS_COUNT, rng, 0.16, 0.30, 0.42)
    _add_foliage_multimesh(foliage_root, "FernMultiMesh", fern_mesh, _foliage_material("fern"), HIGH_FERN_COUNT, rng, 0.72, 1.18, 0.86)


func _build_high_detail_models() -> void:
    var library: Array[Array] = [
        ["res://assets/models/pine.glb", "res://assets/high/pine_variant1.glb", "res://assets/high/pine_variant2.glb"],
        ["res://assets/models/rock.glb", "res://assets/high/rock_variant1.glb", "res://assets/high/rock_variant2.glb"],
    ]
    var containers: Array[Node3D] = []
    for name in ["HighPines", "HighRocks"]:
        var container := Node3D.new()
        container.name = name
        add_child(container)
        containers.append(container)
    var rng := RandomNumberGenerator.new()
    rng.seed = seed_value * 130363 + 8191
    detail_model_sources = {"pine": [], "rock": []}
    _place_detail_family(containers[0], library[0], "pine", HIGH_TREE_COUNT, 4.8, 2.3, rng)
    _place_detail_family(containers[1], library[1], "rock", HIGH_ROCK_COUNT, 2.8, 1.1, rng)


func _place_detail_family(parent: Node3D, paths: Array, kind: String, count: int, path_clear: float, spacing: float, rng: RandomNumberGenerator) -> void:
    var scenes: Array[PackedScene] = []
    for path in paths:
        var scene: PackedScene = load(String(path))
        if scene == null:
            push_warning("High detail model missing: " + String(path))
            return
        scenes.append(scene)
    var placed: Array = []
    var attempts := 0
    var side_counts := [0, 0]
    while placed.size() < count and attempts < count * 100:
        attempts += 1
        var side := 0 if side_counts[0] <= side_counts[1] else 1
        var x := rng.randf_range(-HIGH_DETAIL_X_LIMIT, -5.5) if side == 0 else rng.randf_range(5.5, HIGH_DETAIL_X_LIMIT)
        var z := rng.randf_range(HIGH_DETAIL_MIN_Z, HIGH_DETAIL_MAX_Z)
        var point := Vector2(x, z)
        var path_side := x - path_x(z)
        if absf(path_side) < path_clear or signf(path_side) != (-1.0 if side == 0 else 1.0): continue
        if point.distance_to(_player_start_xz()) < 10.0 or point.distance_to(_wolf_start_xz()) < 7.0 or point.distance_to(_campfire_xz()) < 7.0:
            continue
        if _slope_at(x, z) > (0.55 if kind == "pine" else 0.65) or _too_close(placed, point, spacing):
            continue
        var variant := rng.randi_range(0, scenes.size()-1)
        var model := scenes[variant].instantiate() as Node3D
        var scale_factor := rng.randf_range(0.84, 1.04) if kind == "pine" else rng.randf_range(0.68, 1.05)
        model.position = Vector3(x, height_at(x, z), z)
        model.rotation.y = rng.randf_range(0, TAU)
        model.scale = Vector3.ONE * scale_factor
        parent.add_child(model)
        placed.append(point)
        side_counts[side] += 1
        detail_model_sources[kind].append(variant)
    if side_counts[0] == 0 or side_counts[1] == 0:
        push_warning("High %s layout did not populate both sides: %s" % [kind, side_counts])


func _add_foliage_multimesh(parent: Node3D, node_name: String, mesh: Mesh, material: ShaderMaterial, count: int, rng: RandomNumberGenerator, min_scale: float, max_scale: float, separation: float) -> void:
    var multimesh := MultiMesh.new()
    multimesh.transform_format = MultiMesh.TRANSFORM_3D
    multimesh.mesh = mesh
    multimesh.instance_count = count
    var placed: Array = []
    var attempts := 0
    var index := 0
    while index < count and attempts < count * 80:
        attempts += 1
        var x := rng.randf_range(-HIGH_FOLIAGE_X_LIMIT, HIGH_FOLIAGE_X_LIMIT)
        var z := rng.randf_range(HIGH_FOLIAGE_MIN_Z, HIGH_FOLIAGE_MAX_Z)
        var point := Vector2(x, z)
        if absf(x - path_x(z)) < 4.8:
            continue
        if point.distance_to(_player_start_xz()) < 4.6 or point.distance_to(_wolf_start_xz()) < 3.0 or point.distance_to(_campfire_xz()) < 3.0:
            continue
        if _too_close(placed, point, separation):
            continue
        var scale_factor := rng.randf_range(min_scale, max_scale)
        var rotation := rng.randf_range(0.0, TAU)
        var basis := Basis(Vector3.UP, rotation).scaled(Vector3.ONE * scale_factor)
        multimesh.set_instance_transform(index, Transform3D(basis, Vector3(x, height_at(x, z), z)))
        placed.append(point)
        index += 1
    if index < count:
        multimesh.instance_count = index
    var instance := MultiMeshInstance3D.new()
    instance.name = node_name
    instance.multimesh = multimesh
    instance.material_override = material
    instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    parent.add_child(instance)
    foliage_instances.append(instance)


# ---------------------------------------------------------------------------
# Движение по земле без физического движка
# ---------------------------------------------------------------------------

## Убирает точку из кругов препятствий и ограничивает границей чанка.
func resolve_position(point: Vector2, radius: float) -> Vector2:
    var result: Vector2 = Vector2(clampf(point.x, -WALK_LIMIT, WALK_LIMIT), clampf(point.y, -WALK_LIMIT, WALK_LIMIT))
    for _pass in range(2):
        for obstacle in obstacles:
            var center: Vector2 = Vector2(obstacle.x, obstacle.y)
            var min_distance: float = obstacle.z + radius
            var offset: Vector2 = result - center
            var dist: float = offset.length()
            if dist < min_distance:
                if dist < 0.0001:
                    result = center + Vector2(min_distance, 0.0)
                else:
                    result = center + offset * (min_distance / dist)
        result.x = clampf(result.x, -WALK_LIMIT, WALK_LIMIT)
        result.y = clampf(result.y, -WALK_LIMIT, WALK_LIMIT)
    return result


func is_free(point: Vector2, radius: float) -> bool:
    if absf(point.x) > WALK_LIMIT or absf(point.y) > WALK_LIMIT:
        return false
    for obstacle in obstacles:
        if point.distance_to(Vector2(obstacle.x, obstacle.y)) < obstacle.z + radius:
            return false
    return true
