extends SceneTree
## Тест полигона с моделями TRELLIS.2 (headless).
## Проверяет, что сцена showcase.tscn: игрового волка не создаёт, выставляет модели
## вдоль тропы, что каждая модель ростом, как задано (рыцарь — ровно 2.0 м,
## волк — в игровом размере 0.935 м), и не меньше 50 000 треугольников. Запуск:
## godot --headless --path godot --script res://tests/test_showcase.gd
## Реальные сохранения не читаются и не изменяются.

const TestSupport = preload("res://tests/test_support.gd")
const GameScript = preload("res://scripts/game.gd")
const CharacterAnim = preload("res://scripts/character_anim.gd")

const HEIGHT: float = 2.0
const HEIGHT_TOL: float = 0.03
const MIN_TRIS: int = 50000
const WOLF_PATH: String = "res://assets/models/wolf_trellis2_anim.glb"
const KNIGHT_PATH: String = "res://assets/models/knight_trellis2_anim.glb"
const KNIGHT_BONES: int = 21

var _failures: Array = []
var _checks: int = 0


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
        print("TEST_SHOWCASE ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  - " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_SHOWCASE FAIL")
        quit(1)


func _run() -> void:
    print("=== test_showcase: полигон с моделями ===")
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()

    var models: Array[String] = GameScript.SHOWCASE_MODELS
    _check(models.size() >= 2, "задано не меньше двух фигур TRELLIS.2 (%d)" % models.size())

    # 1. Каждая модель: грузится, рост как задано, не меньше 50k треугольников.
    var heights: Array[float] = []
    var expected_heights: Array[float] = []
    var tri_counts: Array[int] = []
    for i in models.size():
        var path: String = models[i]
        var expected: float = HEIGHT
        if i < GameScript.SHOWCASE_HEIGHTS.size():
            expected = GameScript.SHOWCASE_HEIGHTS[i]
        expected_heights.append(expected)
        _check(ResourceLoader.exists(path), "модель существует: " + path)
        if not ResourceLoader.exists(path):
            continue
        var packed: PackedScene = load(path)
        _check(packed != null, "модель загружается как сцена: " + path)
        if packed == null:
            continue
        var inst: Node = packed.instantiate()
        root.add_child(inst)
        await process_frame
        var tris: int = 0
        var bounds := AABB()
        var has_bounds: bool = false
        for mi in _find_meshes(inst):
            var mesh: Mesh = mi.mesh
            if mesh == null:
                continue
            tris += mesh.get_faces().size() / 3
            var box: AABB = mi.global_transform * mesh.get_aabb()
            if has_bounds:
                bounds = bounds.merge(box)
            else:
                bounds = box
                has_bounds = true
        inst.queue_free()
        await process_frame

        var name: String = path.get_file()
        heights.append(bounds.size.y)
        tri_counts.append(tris)
        _check(tris >= MIN_TRIS, "%s: треугольников %d >= %d" % [name, tris, MIN_TRIS])
        _check(absf(bounds.size.y - expected) <= HEIGHT_TOL,
                "%s: высота %.3f м ≈ %.3f" % [name, bounds.size.y, expected])

    # 1a. Рыцарь с ригом: тот же метод, что у героя — 21 кость и шесть клипов.
    _check(ResourceLoader.exists(KNIGHT_PATH), "анимированный рыцарь существует")
    if ResourceLoader.exists(KNIGHT_PATH):
        var kpacked: PackedScene = load(KNIGHT_PATH)
        var kinst: Node = kpacked.instantiate()
        root.add_child(kinst)
        await process_frame
        var kap: AnimationPlayer = CharacterAnim.find_player(kinst)
        _check(kap != null, "у рыцаря есть AnimationPlayer")
        if kap != null:
            for clip in CharacterAnim.ALL_CLIPS:
                _check(kap.has_animation(clip), "у рыцаря клип " + clip)
        var kskinned: bool = false
        for kmi in _find_meshes(kinst):
            if kmi.skin != null:
                kskinned = true
        _check(kskinned, "меш рыцаря скинен")
        var kskel: Skeleton3D = null
        for ks in kinst.find_children("*", "Skeleton3D", true, false):
            kskel = ks
            break
        var kbones: int = kskel.get_bone_count() if kskel != null else 0
        _check(kbones == KNIGHT_BONES, "скелет рыцаря: костей %d == %d" % [kbones, KNIGHT_BONES])
        if kskel != null:
            for bone in ["hips", "head", "hand.R", "clavicle.L", "toe.R", "foot.L"]:
                _check(kskel.find_bone(bone) >= 0, "у рыцаря есть кость " + bone)
        kinst.queue_free()
        await process_frame

    # 1b. Волк с ригом: скелет, скин и шесть канонических клипов.
    _check(ResourceLoader.exists(WOLF_PATH), "анимированный волк существует")
    if ResourceLoader.exists(WOLF_PATH):
        var wpacked: PackedScene = load(WOLF_PATH)
        var winst: Node = wpacked.instantiate()
        root.add_child(winst)
        await process_frame
        var wap: AnimationPlayer = CharacterAnim.find_player(winst)
        _check(wap != null, "у волка есть AnimationPlayer")
        if wap != null:
            for clip in CharacterAnim.ALL_CLIPS:
                _check(wap.has_animation(clip), "у волка клип " + clip)
        var wskinned: bool = false
        for mi in _find_meshes(winst):
            if mi.skin != null:
                wskinned = true
        _check(wskinned, "меш волка скинен")
        var wskel: Skeleton3D = null
        for s in winst.find_children("*", "Skeleton3D", true, false):
            wskel = s
            break
        var bones: int = wskel.get_bone_count() if wskel != null else 0
        _check(bones >= 19, "скелет волка: костей %d >= 19" % bones)
        winst.queue_free()
        await process_frame

    # 2. Список ожидаемых высот выставлен для каждой фигуры и совпал с моделью.
    _check(GameScript.SHOWCASE_HEIGHTS.size() == models.size(),
            "задана высота для каждой фигуры: %d" % GameScript.SHOWCASE_HEIGHTS.size())
    _check(heights.size() == models.size(),
            "измерены все фигуры: %d из %d" % [heights.size(), models.size()])

    # 3. Сцена полигона: игрового волка нет, фигуры выставлены вдоль тропы.
    var packed_scene: PackedScene = load("res://scenes/showcase.tscn")
    _check(packed_scene != null, "showcase.tscn загружается")
    if packed_scene == null:
        _finish()
        return
    var game: Node3D = packed_scene.instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("showcase_slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("showcase_auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("showcase_settings.cfg")
    root.add_child(game)
    await process_frame
    await process_frame

    _check(game.showcase_knights, "в сцене включён режим полигона")
    _check(game.wolf == null, "игровой волк на полигоне не создан (волк стоит фигурой)")
    var showcase: Node = game.get_node_or_null("KnightShowcase")
    _check(showcase != null, "группа KnightShowcase создана")
    if showcase != null:
        _check(showcase.get_child_count() == models.size(),
                "выставлено моделей: %d" % showcase.get_child_count())
        _check(GameScript.SHOWCASE_LABELS.size() == models.size(),
                "задано подписей: %d" % GameScript.SHOWCASE_LABELS.size())
        for i in showcase.get_child_count():
            var child: Node = showcase.get_child(i)
            var pos: Vector3 = child.global_position
            _check(absf(child.global_position.y - float(game.world.height_at(pos.x, pos.z))) < 0.05,
                    "%s стоит на земле" % child.name)
            var label: Label3D = _find_label(child)
            _check(label != null, "%s подписан" % child.name)
            if label != null and i < GameScript.SHOWCASE_LABELS.size():
                _check(label.text == GameScript.SHOWCASE_LABELS[i],
                        "%s: подпись «%s»" % [child.name, label.text])

        # Последняя фигура (волк) оживает: AnimationPlayer играет Idle в цикле.
        var wolf_figure: Node = showcase.get_child(showcase.get_child_count() - 1)
        var fap: AnimationPlayer = CharacterAnim.find_player(wolf_figure)
        _check(fap != null, "фигура волка имеет AnimationPlayer")
        if fap != null:
            _check(fap.get_animation_list().size() == CharacterAnim.ALL_CLIPS.size(),
                    "у фигуры волка клипов: %d" % fap.get_animation_list().size())
            _check(fap.is_playing() and String(fap.current_animation).ends_with("Idle"),
                    "волк на полигоне играет Idle (текущий «%s»)" % fap.current_animation)

    # 4. Панель состояния на полигоне: строка волка спрятана (волка ведь нет).
    var hud: Node = game.hud
    _check(hud != null, "HUD создан")
    if hud != null and hud.wolf_bar != null:
        _check(not hud.wolf_bar.get_parent().visible, "строка волка в HUD скрыта на полигоне")
        _check(not hud.wolf_state_label.visible, "подпись состояния волка скрыта на полигоне")

    game.queue_free()
    await process_frame
    await process_frame

    # 5. Свободная поляна (clearing.tscn): волка нет, а мир и герой на месте.
    var clearing_packed: PackedScene = load("res://scenes/clearing.tscn")
    _check(clearing_packed != null, "clearing.tscn загружается")
    if clearing_packed != null:
        var clearing: Node3D = clearing_packed.instantiate()
        clearing.save_path = TestSupport.TEST_DIR.path_join("clearing_slot.json")
        clearing.autosave_path = TestSupport.TEST_DIR.path_join("clearing_auto.json")
        clearing.settings_path = TestSupport.TEST_DIR.path_join("clearing_settings.cfg")
        root.add_child(clearing)
        await process_frame
        await process_frame
        _check(not clearing.spawn_wolf, "на поляне волк выключен (spawn_wolf = false)")
        _check(clearing.wolf == null, "на поляне игровой волк не создан")
        _check(clearing.world != null and clearing.player != null, "на поляне есть мир и герой")
        var clearing_hud: Node = clearing.hud
        if clearing_hud != null and clearing_hud.wolf_bar != null:
            _check(not clearing_hud.wolf_bar.get_parent().visible, "на поляне строка волка в HUD скрыта")
        clearing.queue_free()
        await process_frame
        await process_frame

    _finish()


func _find_meshes(node: Node) -> Array[MeshInstance3D]:
    var out: Array[MeshInstance3D] = []
    if node is MeshInstance3D:
        out.append(node)
    for child in node.get_children():
        out.append_array(_find_meshes(child))
    return out


func _find_label(node: Node) -> Label3D:
    for child in node.get_children():
        if child is Label3D:
            return child
    return null
