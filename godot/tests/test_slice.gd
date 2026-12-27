extends SceneTree
## Интеграционный тест вертикального среза (headless, временные слоты).
## Запуск: godot --headless --path godot --script res://tests/test_slice.gd
## Реальные сохранения не читаются и не изменяются: используются только
## user://test_saves/...; после теста каталог удаляется.

const TestSupport = preload("res://tests/test_support.gd")
const Balance = preload("res://scripts/balance.gd")
const SaveSystem = preload("res://scripts/save_system.gd")
const WorldChunkScript = preload("res://scripts/world_chunk.gd")
const CharacterAnim = preload("res://scripts/character_anim.gd")

const SLOT_FILE: String = "slice_slot.json"
const AUTO_FILE: String = "slice_auto.json"

var _game = null
var _failures: Array = []
var _checks: int = 0
var _orphans_baseline: int = 0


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
    _release_all_actions()
    if paused:
        paused = false
    TestSupport.clean_test_dir()
    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("TEST_SLICE ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_SLICE FAIL")
        quit(1)


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    print("=== test_slice: вертикальный срез ===")
    _orphans_baseline = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

    var packed: PackedScene = load("res://scenes/main.tscn")
    _check(packed != null, "main.tscn загружается")
    if packed == null:
        _finish()
        return

    _game = packed.instantiate()
    _game.save_path = TestSupport.TEST_DIR.path_join(SLOT_FILE)
    _game.autosave_path = TestSupport.TEST_DIR.path_join(AUTO_FILE)
    _game.settings_path = TestSupport.TEST_DIR.path_join("slice_settings.cfg")
    root.add_child(_game)
    await process_frame
    await process_frame

    _check_actions()
    _check_structure()
    await _check_fps_toggle()
    await _test_movement_frames()

    # Дальше бой и пауза проверяются детерминированно, без зависимости от частоты кадров.
    _game.process_mode = Node.PROCESS_MODE_DISABLED
    await process_frame
    await process_frame

    _test_manual_movement()
    _check_skeletal_animation()
    _test_combat()
    await _test_save_load()
    _test_wolf_ai()
    _test_hero_death()
    await _test_pause()

    _release_all_actions()
    if paused:
        paused = false
    _game.queue_free()
    _game = null
    await process_frame
    await process_frame
    await process_frame
    var orphans_now: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
    _check(orphans_now <= _orphans_baseline, "осиротевших узлов не больше базового уровня (%d → %d)" % [_orphans_baseline, orphans_now])
    _finish()


# ---------------------------------------------------------------------------
# Ввод и структура
# ---------------------------------------------------------------------------

func _release_all_actions() -> void:
    for action in ["move_forward", "move_back", "move_left", "move_right", "sprint"]:
        Input.action_release(action)


func _action_has_key(action: String, keycode: int) -> bool:
    if not InputMap.has_action(action):
        return false
    for event in InputMap.action_get_events(action):
        if event is InputEventKey and (event.physical_keycode == keycode or event.keycode == keycode):
            return true
    return false


func _action_has_mouse_left(action: String) -> bool:
    if not InputMap.has_action(action):
        return false
    for event in InputMap.action_get_events(action):
        if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
            return true
    return false


func _check_actions() -> void:
    print("--- действия ввода (project.godot + runtime-гарантия) ---")
    for action in ["move_forward", "move_back", "move_left", "move_right", "sprint", "attack", "quick_save", "quick_load", "restart", "toggle_fps", "pause"]:
        _check(InputMap.has_action(action) and InputMap.action_get_events(action).size() > 0, "действие есть: " + action)
    _check(_action_has_key("move_forward", KEY_W), "move_forward → W")
    _check(_action_has_key("move_back", KEY_S), "move_back → S")
    _check(_action_has_key("move_left", KEY_A), "move_left → A")
    _check(_action_has_key("move_right", KEY_D), "move_right → D")
    _check(_action_has_key("sprint", KEY_SHIFT), "sprint → Shift")
    _check(_action_has_key("attack", KEY_J) and _action_has_mouse_left("attack"), "attack → J и ЛКМ")
    _check(_action_has_key("quick_save", KEY_F5), "quick_save → F5")
    _check(_action_has_key("quick_load", KEY_F9), "quick_load → F9")
    _check(_action_has_key("restart", KEY_R), "restart → R")
    _check(_action_has_key("toggle_fps", KEY_F3), "toggle_fps → F3")
    _check(_action_has_key("pause", KEY_ESCAPE), "pause → Esc")


func _check_structure() -> void:
    print("--- узлы, чанк, модели, старт ---")
    _check(_game.world != null and _game.player != null and _game.wolf != null, "мир, герой и волк созданы")
    _check(_game.camera_rig != null and _game.camera_rig.camera != null and _game.camera_rig.camera.current, "Camera3D активна")
    _check(_game.hud != null and _game.hud.built, "HUD построен")
    _check(_game.audio_director != null, "AudioDirector создан")
    _check(String(_game.save_path).begins_with("user://test_saves/") and String(_game.autosave_path).begins_with("user://test_saves/"), "используются только временные пути сохранений")

    var world = _game.world
    _check(int(world.seed_value) == int(_game.world_seed), "seed чанка совпадает с game.world_seed")
    var height_sample: float = world.height_at(4.5, -11.25)
    _check(is_equal_approx(height_sample, world.height_at(4.5, -11.25)), "height_at детерминирована при повторном вызове")
    var same_chunk = WorldChunkScript.new(int(world.seed_value))
    _check(is_equal_approx(height_sample, same_chunk.height_at(4.5, -11.25)), "тот же seed даёт ту же высоту")
    var other_chunk = WorldChunkScript.new(int(world.seed_value) + 1)
    var differs: bool = false
    for point_value in [Vector2(4.5, -11.25), Vector2(-12.0, 7.0), Vector2(17.0, -3.0)]:
        var point: Vector2 = point_value
        if absf(other_chunk.height_at(point.x, point.y) - world.height_at(point.x, point.y)) > 0.001:
            differs = true
    _check(differs, "другой seed меняет рельеф")
    same_chunk.free()
    other_chunk.free()

    _check(world.terrain_mesh != null and world.terrain_mesh.get_surface_count() >= 1, "меш рельефа создан")
    _check(world.terrain_vertex_count == 97 * 97, "сетка рельефа 97×97 вершин")
    if world.terrain_mesh != null:
        var arrays: Array = world.terrain_mesh.surface_get_arrays(0)
        var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
        var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
        var colors: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
        var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
        _check(verts.size() == world.terrain_vertex_count and normals.size() == verts.size() and colors.size() == verts.size(), "вершины, нормали и цвета на месте")
        _check(indices.size() > 0 and indices.size() % 3 == 0, "индексы треугольников корректны")
        var normals_up: bool = true
        for i in range(0, normals.size(), 257):
            if normals[i].y <= 0.0:
                normals_up = false
        _check(normals_up, "нормали рельефа смотрят вверх")
        if indices.size() >= 3:
            var v0: Vector3 = verts[indices[0]]
            var v1: Vector3 = verts[indices[1]]
            var v2: Vector3 = verts[indices[2]]
            var cross_y: float = (v1 - v0).cross(v2 - v0).y
            _check(cross_y < 0.0, "лицевая сторона треугольников — по часовой стрелке сверху (cross.y=%.4f)" % cross_y)
        _check(colors.size() > 1 and colors[0] != colors[colors.size() - 1], "цвета вершин различаются (трава/тропа)")

    _check(world.environment != null and world.environment.fog_enabled and world.environment.sky != null, "небо и туман включены")
    _check(world.sun != null and world.sun.visible and world.sun.light_energy > 0.0 and world.sun.shadow_enabled, "солнце светит и отбрасывает тени")
    _check(world.fire_light != null and world.fire_light.visible and world.fire_light.light_energy > 0.0, "костёр освещает поляну")

    _check(String(world.model_sources.get("fir", "")) == "glb", "ели загружены из fir.glb (source=%s)" % str(world.model_sources.get("fir", "")))
    _check(String(world.model_sources.get("rock", "")) == "glb", "валуны загружены из rock.glb (source=%s)" % str(world.model_sources.get("rock", "")))
    _check(String(world.model_sources.get("campfire", "")) == "glb", "костёр загружен из campfire.glb (source=%s)" % str(world.model_sources.get("campfire", "")))
    _check(world.fir_instances.size() >= 20, "елей на чанке: %d" % world.fir_instances.size())
    _check(world.rock_instances.size() >= 8, "валунов на чанке: %d" % world.rock_instances.size())
    if not world.fir_instances.is_empty():
        var fir = world.fir_instances[0]
        _check(String(fir.name) == "Fir", "корень ели называется Fir")
        _check(fir.scene_file_path.ends_with("fir.glb"), "экземпляр ели — сцена fir.glb")
        var fir_tris: int = 0
        var fir_top: float = 0.0
        for node in fir.find_children("*", "MeshInstance3D", true, false):
            var mi := node as MeshInstance3D
            if mi == null or mi.mesh == null:
                continue
            fir_tris += mi.mesh.get_faces().size() / 3
            fir_top = maxf(fir_top, (mi.transform * mi.mesh.get_aabb()).end.y)
        _check(fir_tris >= 4000, "ель TRELLIS.2: треугольников %d >= 4000" % fir_tris)
        _check(fir_top > 5.5 and fir_top < 7.5, "ель ростом %.2f м в игровом масштабе" % fir_top)
    if not world.rock_instances.is_empty():
        var rock = world.rock_instances[0]
        _check(String(rock.name) == "Rock", "корень валуна называется Rock")
        _check(rock.scene_file_path.ends_with("rock.glb"), "экземпляр валуна — сцена rock.glb")
    _check(world.campfire_instance != null and String(world.campfire_instance.name) == "Campfire", "костёр — узел Campfire")
    if world.campfire_instance != null:
        _check(world.campfire_instance.scene_file_path.ends_with("campfire.glb"), "костёр — сцена campfire.glb")
    _check(world.obstacles.size() > 0, "препятствия для движения зарегистрированы")

    var player = _game.player
    var wolf = _game.wolf
    _check(player.visual != null and String(player.visual.name) == "Warrior", "модель воина — корень Warrior")
    _check(String(player.model_source) == "glb" and player.visual.scene_file_path.ends_with("warrior.glb"), "воин загружен из warrior.glb")
    _check(wolf.visual != null and String(wolf.visual.name) == "Wolf", "модель волка — корень Wolf")
    _check(String(wolf.model_source) == "glb" and wolf.visual.scene_file_path.ends_with("wolf.glb"), "волк загружен из wolf.glb")
    print("  SwordPivot: " + ("есть — запасная анимация через SwordPivot/Tween" if player.has_sword_pivot else "нет"))
    print("  Скелетная анимация: " + ("воин и волк — из GLB" if player.anim.attached and wolf.anim.attached else "НЕТ — запасные силуэты или старые GLB"))

    _check(absf(player.global_position.y - world.height_at(player.global_position.x, player.global_position.z)) < 0.001, "герой стоит на высоте рельефа")
    _check(absf(wolf.global_position.y - world.height_at(wolf.global_position.x, wolf.global_position.z)) < 0.001, "волк стоит на высоте рельефа")
    _check(absf(player.global_position.x - world.path_x(player.global_position.z)) < 0.05, "герой стартует на тропе")
    _check(absf(wrapf(player.rotation.y - PI, -PI, PI)) < 0.01, "герой смотрит на север")
    _check(absf(_game.camera_rig.get_yaw()) < 0.001, "камера смотрит на север (yaw 0)")
    var to_wolf: Vector3 = wolf.global_position - player.global_position
    var to_wolf_flat: Vector3 = Vector3(to_wolf.x, 0.0, to_wolf.z)
    _check(to_wolf_flat.length() >= 8.0 and to_wolf_flat.length() <= 20.0, "волк впереди в пределах видимости (%.1f м)" % to_wolf_flat.length())
    _check(to_wolf_flat.normalized().dot(_game.camera_rig.get_forward()) > 0.9, "волк в поле зрения камеры")
    _check(player.hp == Balance.WARRIOR_MAX_HP and wolf.hp == Balance.WOLF_MAX_HP, "старт с полным здоровьем")
    _check(not player.dead and not wolf.dead and _game.kills == 0 and not _game.is_game_over(), "старт: новый живой поход")

    _check(int(_game.hud.player_bar.value) == Balance.WARRIOR_MAX_HP and int(_game.hud.wolf_bar.value) == Balance.WOLF_MAX_HP, "HUD показывает здоровье героя и волка")
    _check(_game.hud.player_value_label.text == "%d / %d" % [Balance.WARRIOR_MAX_HP, Balance.WARRIOR_MAX_HP], "HUD: числовое здоровье героя")
    _check(_game.hud.wolf_value_label.text == "%d / %d" % [Balance.WOLF_MAX_HP, Balance.WOLF_MAX_HP], "HUD: числовое здоровье волка")
    _check(_game.hud.controls_label.text.contains("WASD") and _game.hud.controls_label.text.contains("ЛКМ"), "HUD: подсказка управления на русском")
    _check(not _game.hud.is_pause_menu_open() and not _game.hud.banner_root.visible, "HUD: пауза и баннер скрыты на старте")
    _check(_game.hud.status_label.text.length() > 0, "HUD: стартовая подсказка-статус есть")


func _check_fps_toggle() -> void:
    var shown: bool = _game.toggle_fps_panel()
    _check(shown and _game.hud.fps_label.visible, "F3 включает панель FPS")
    await process_frame
    await process_frame
    _check(_game.hud.fps_label.text.contains("FPS") and _game.hud.fps_label.text.contains("кадр"), "панель FPS содержит счётчик: " + _game.hud.fps_label.text)
    _game.toggle_fps_panel()
    _check(not _game.hud.fps_label.visible, "повторный F3 скрывает панель FPS")


func _test_movement_frames() -> void:
    print("--- движение через Input.action_press и process-кадры ---")
    var player = _game.player
    var start_z: float = player.global_position.z
    Input.action_press("move_forward")
    var moved: bool = false
    for i in range(1200):
        await process_frame
        if player.global_position.z < start_z - 0.05:
            moved = true
            break
    Input.action_release("move_forward")
    await process_frame
    _check(moved, "WASD: move_forward двигает героя на север через process-кадры")


# ---------------------------------------------------------------------------
# Детерминированные проверки при отключённом _process (ручные advance)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Скелетная анимация (ручной advance: _process у игры отключён)
# ---------------------------------------------------------------------------

func _check_skeletal_animation() -> void:
    print("--- скелетная анимация воина и волка из GLB ---")
    var player = _game.player
    var wolf = _game.wolf
    var world = _game.world
    _release_all_actions()

    var expected: Array = ["Attack", "Death", "Hurt", "Idle", "Run", "Walk"]
    _check(player.anim.attached and player.anim.clip_names() == expected,
        "воин: AnimationPlayer с шестью клипами (%s)" % str(player.anim.clip_names()))
    _check(wolf.anim.attached and wolf.anim.clip_names() == expected,
        "волк: AnimationPlayer с шестью клипами (%s)" % str(wolf.anim.clip_names()))

    var player_skeletons: Array = player.visual.find_children("*", "Skeleton3D", true, false)
    var wolf_skeletons: Array = wolf.visual.find_children("*", "Skeleton3D", true, false)
    _check(player_skeletons.size() == 1, "воин: в модели один Skeleton3D")
    _check(wolf_skeletons.size() == 1, "волк: в модели один Skeleton3D")
    if player_skeletons.is_empty() or wolf_skeletons.is_empty():
        return
    var player_skeleton: Skeleton3D = player_skeletons[0]
    var wolf_skeleton: Skeleton3D = wolf_skeletons[0]
    _check(player_skeleton.get_bone_count() == 21 and player_skeleton.find_bone("hand.R") >= 0,
        "воин: 21 кость, есть hand.R")
    _check(player_skeleton.find_bone("clavicle.L") >= 0 and player_skeleton.find_bone("clavicle.R") >= 0
        and player_skeleton.find_bone("toe.L") >= 0 and player_skeleton.find_bone("toe.R") >= 0,
        "воин: есть ключицы и пальцы стоп (clavicle.L/R, toe.L/R)")
    _check(wolf_skeleton.get_bone_count() == 19 and wolf_skeleton.find_bone("tail.tip") >= 0,
        "волк: 19 костей, есть tail.tip")

    # Новый ГГ — многовидовая реконструкция TRELLIS.2 без оружия: проверяем, что
    # тело реально скинено к костям, а узлов меча и SwordPivot в модели нет.
    var hero_meshes: Array = player.visual.find_children("*", "MeshInstance3D", true, false)
    var skinned: int = 0
    for node in hero_meshes:
        if (node as MeshInstance3D).skin != null:
            skinned += 1
    _check(skinned >= 1, "герой: тело скинено к костям (skin != null)")
    _check(player.visual.find_child("Sword", true, false) == null, "герой без оружия: узла Sword в модели нет")
    _check(player.visual.find_child("SwordPivot", true, false) == null and not player.has_sword_pivot,
        "воин: прежней статичной SwordPivot в модели больше нет")

    for clip in CharacterAnim.LOOPED:
        _check(player.anim.loop_mode(clip) == Animation.LOOP_LINEAR, "воин: %s зациклен" % clip)
    for clip in CharacterAnim.ONE_SHOT:
        _check(player.anim.loop_mode(clip) == Animation.LOOP_NONE, "воин: %s одноразовый" % clip)
    _check(absf(player.anim.length(CharacterAnim.ATTACK) - Balance.ATTACK_TOTAL_TIME) < 0.05,
        "клип удара (%.2f с) совпадает с ATTACK_TOTAL_TIME (%.2f с)" % [
            player.anim.length(CharacterAnim.ATTACK), Balance.ATTACK_TOTAL_TIME,
        ])
    _check(absf(wolf.anim.length(CharacterAnim.ATTACK) - (Balance.WOLF_WINDUP + Balance.WOLF_ATTACK_RECOVER_TIME)) < 0.05,
        "клип удара волка (%.2f с) совпадает с замахом и восстановлением (%.2f с)" % [
            wolf.anim.length(CharacterAnim.ATTACK), Balance.WOLF_WINDUP + Balance.WOLF_ATTACK_RECOVER_TIME,
        ])

    # Кости двигаются по-настоящему: пути треков AnimationPlayer разрешаются.
    _game.new_campaign()
    var chest: int = player_skeleton.find_bone("chest")
    var hips: int = player_skeleton.find_bone("hips")
    player.advance(0.02)
    _check(player.anim.current == CharacterAnim.IDLE, "без ввода воин играет Idle (сейчас %s)" % player.anim.current)
    var idle_pose: Quaternion = player_skeleton.get_bone_pose_rotation(chest)
    player.anim.player.advance(0.5)
    _check(player_skeleton.get_bone_pose_rotation(chest) != idle_pose, "клип Idle меняет позу кости chest")

    # Шаг и бег по вводу.
    Input.action_press("move_forward")
    player.advance(0.1)
    _check(player.anim.current == CharacterAnim.WALK, "шаг вперёд играет Walk (сейчас %s)" % player.anim.current)
    Input.action_press("sprint")
    player.advance(0.1)
    _check(player.anim.current == CharacterAnim.RUN, "Shift-бег играет Run (сейчас %s)" % player.anim.current)
    _release_all_actions()
    player.advance(0.1)
    _check(player.anim.current == CharacterAnim.IDLE, "после остановки воин возвращается в Idle")

    # Удар: клип Attack, затем возврат стойки.
    _game.new_campaign()
    player.place_at(world.path_x(8.0), 8.0)
    _check(player.try_attack() and player.anim.current == CharacterAnim.ATTACK, "удар играет клип Attack")
    player.advance(Balance.ATTACK_TOTAL_TIME + 0.05)
    _check(player.anim.current == CharacterAnim.IDLE and not player.attack_active, "после удара воин возвращается в Idle")

    # Урон: клип Hurt, затем возврат стойки.
    _game.new_campaign()
    player.take_damage(5)
    _check(player.anim.current == CharacterAnim.HURT, "полученный урон играет клип Hurt")
    player.advance(0.5)
    _check(player.anim.current == CharacterAnim.IDLE, "после отдачи воин возвращается в Idle")

    # Смерть: клип Death доигрывает и держит последнюю позу.
    _game.new_campaign()
    player.take_damage(Balance.WARRIOR_MAX_HP + 10)
    _check(player.dead and player.anim.current == CharacterAnim.DEATH, "смерть воина играет клип Death")
    player.anim.player.advance(2.0)
    _check(player_skeleton.get_bone_pose_rotation(hips) != Quaternion.IDENTITY,
        "клип Death держит упавшего воина, а не возвращает стойку")
    player.advance(0.05)
    _check(player.anim.current == CharacterAnim.DEATH, "после смерти клип Death не перезапускается и не сбрасывается")

    # Волк: покой → преследование (Run) → замах (Attack) → восстановление → смерть.
    _game.new_campaign()
    var px: float = world.path_x(8.0)
    player.place_at(px, 8.0)
    wolf.place_at(px, 14.0)
    wolf.advance(0.02)
    _check(wolf.state == "chase", "волк замечает героя (state=%s)" % wolf.state)
    wolf.advance(0.2)
    _check(wolf.anim.current == CharacterAnim.RUN, "бегущий волк играет Run (сейчас %s)" % wolf.anim.current)

    wolf.place_at(px, 9.0)
    player.place_at(px, 8.0)
    wolf.advance(0.02)
    _check(wolf.state == "windup" and wolf.anim.current == CharacterAnim.ATTACK,
        "в замахе волк играет Attack (state=%s)" % wolf.state)
    wolf.advance(Balance.WOLF_WINDUP + 0.02)
    _check(wolf.state == "recover" and wolf.anim.current == CharacterAnim.ATTACK, "клип Attack держится всё восстановление")
    wolf.advance(Balance.WOLF_ATTACK_RECOVER_TIME + 0.02)
    _check(wolf.state == "chase", "после восстановления волк снова преследует")

    var wolf_hips: int = wolf_skeleton.find_bone("hips")
    wolf.take_damage(Balance.WOLF_MAX_HP + 10)
    _check(wolf.dead and wolf.anim.current == CharacterAnim.DEATH, "смерть волка играет клип Death")
    wolf.anim.player.advance(2.0)
    _check(wolf_skeleton.get_bone_pose_rotation(wolf_hips) != Quaternion.IDENTITY,
        "клип Death держит завалившегося волка")

    # Загруженное состояние «мёртв» ставится сразу в конец клипа Death.
    wolf.reset_state(px, 12.0, 0, false)
    _check(bool(wolf.dead) and wolf.anim.current == CharacterAnim.DEATH,
        "загруженный мёртвый волк сразу в клипе Death")
    _check(wolf_skeleton.get_bone_pose_rotation(wolf_hips) != Quaternion.IDENTITY,
        "поза конца клипа Death выставлена мгновенно")
    _game.new_campaign()


func _test_manual_movement() -> void:
    print("--- шаг и бег вручную (автопроцесс отключён) ---")
    var player = _game.player
    _release_all_actions()
    _game.new_campaign()
    var start: Vector2 = _game.get_player_start_xz()
    Input.action_press("move_forward")
    player.advance(0.1)
    var walk_delta: float = start.y - player.global_position.z
    Input.action_release("move_forward")
    _check(walk_delta > 0.2, "шаг вперёд двигает на север (%.3f м за 0.1 с)" % walk_delta)
    _check(absf(player.global_position.y - _game.world.height_at(player.global_position.x, player.global_position.z)) < 0.001, "высота героя следует рельефу после шага")
    _game.new_campaign()
    Input.action_press("move_forward")
    Input.action_press("sprint")
    player.advance(0.1)
    var sprint_delta: float = start.y - player.global_position.z
    Input.action_release("move_forward")
    Input.action_release("sprint")
    _check(sprint_delta > walk_delta * 1.2, "Shift-бег быстрее шага (%.3f > %.3f)" % [sprint_delta, walk_delta])
    _game.new_campaign()


func _test_combat() -> void:
    print("--- бой: дуга, окно перезарядки, 3 удара, автосейв ---")
    var player = _game.player
    var wolf = _game.wolf
    var world = _game.world
    _release_all_actions()
    _game.new_campaign()
    _game.camera_rig.set_yaw(0.0, true)

    # Дуга: волк за спиной не должен быть задет.
    var px: float = world.path_x(8.0)
    player.place_at(px, 8.0)
    player.rotation.y = PI
    wolf.reset_state(px, 10.4, Balance.WOLF_MAX_HP, true)
    _check(player.try_attack(), "удар начинается")
    _check(not player.try_attack(), "повторный удар в окне перезарядки отклонён")
    player.advance(Balance.ATTACK_ACTIVE_TIME + 0.02)
    _check(int(wolf.hp) == Balance.WOLF_MAX_HP, "дуга: волк за спиной не ранен")
    player.advance(Balance.ATTACK_COOLDOWN)
    _check(player.attack_cooldown <= 0.0 and not player.attack_active, "окно перезарядки завершилось")

    # Волк впереди: 3 удара по формуле.
    _game.new_campaign()
    _game.camera_rig.set_yaw(0.0, true)
    player.place_at(px, 8.0)
    wolf.reset_state(px, 5.8, Balance.WOLF_MAX_HP, true)
    var hp0: int = int(wolf.hp)
    _check(player.try_attack(), "удар 1 начат")
    _check(int(wolf.hp) == hp0, "урон не наносится до активной фазы удара")
    player.advance(Balance.ATTACK_ACTIVE_TIME + 0.02)
    _check(int(wolf.hp) == hp0 - Balance.warrior_damage(), "удар 1 наносит урон по формуле (%d)" % Balance.warrior_damage())
    var hp_after_first: int = int(wolf.hp)
    player.advance(Balance.ATTACK_COOLDOWN)
    _check(int(wolf.hp) == hp_after_first, "один удар — ровно один раз урона")
    _check(player.try_attack(), "удар 2 начат")
    player.advance(Balance.ATTACK_ACTIVE_TIME + 0.02)
    _check(int(wolf.hp) == Balance.WOLF_MAX_HP - 2 * Balance.warrior_damage() and not bool(wolf.dead), "после 2 ударов волк ещё жив")
    player.advance(Balance.ATTACK_COOLDOWN)
    _check(player.try_attack(), "удар 3 начат")
    player.advance(Balance.ATTACK_ACTIVE_TIME + 0.02)
    _check(bool(wolf.dead) and int(wolf.hp) == 0, "волк погибает за 3 удара")

    _check(_game.kills == 1, "счётчик kills = 1 после победы")
    _check(_game.is_victory() and _game.is_game_over(), "победа зафиксирована")
    _check(FileAccess.file_exists(_game.autosave_path), "автосейв создан в отдельном слоте")
    _check(not FileAccess.file_exists(_game.save_path), "победа не пишет ручной слот 1")
    var auto_result: Dictionary = SaveSystem.load_file(_game.autosave_path)
    _check(auto_result["ok"] and auto_result["data"]["wolf"]["state"] == "dead" and int(auto_result["data"]["kills"]) == 1, "автосейв содержит победу и kills=1")
    _check(_game.hud.banner_root.visible and _game.hud.banner_title.text == "Волк повержен", "HUD показывает победу")
    _check(_game.hud.banner_subtitle.text.contains("Автосейв"), "HUD сообщает об автосейве")


func _test_save_load() -> void:
    print("--- сохранение и загрузка через игру (временные слоты) ---")
    var player = _game.player
    var wolf = _game.wolf
    _release_all_actions()
    player.take_damage(7)
    _check(player.hp == Balance.WARRIOR_MAX_HP - 7, "герой ранен на 7 для проверки сохранения")
    _check(_game.quick_save(), "quick_save (F5) записывает слот 1")
    _check(FileAccess.file_exists(_game.save_path), "файл слота 1 создан")
    var saved_pos: Vector3 = player.global_position
    var saved_hp: int = int(player.hp)

    _game.new_campaign()
    await process_frame
    _check(_game.kills == 0 and not _game.is_game_over() and not bool(wolf.dead) and int(wolf.hp) == Balance.WOLF_MAX_HP, "новый поход сбрасывает победу и волка")
    _check(player.hp == Balance.WARRIOR_MAX_HP and not bool(player.dead), "новый поход лечит героя")
    _check(int(_game.hud.wolf_bar.value) == Balance.WOLF_MAX_HP, "HUD обновил здоровье волка после нового похода")
    _check(not _game.hud.banner_root.visible, "баннер победы скрыт после нового похода")

    var px: float = _game.world.path_x(11.0)
    player.place_at(px, 11.0)
    player.take_damage(11)
    _check(_game.quick_load(), "quick_load (F9) загружает самый свежий валидный слот")
    _check(_game.kills == 1 and _game.is_victory() and bool(wolf.dead), "загрузка вернула победу и kills = 1")
    _check(int(player.hp) == saved_hp, "загрузка вернула HP героя (%d)" % int(player.hp))
    _check(player.global_position.distance_to(saved_pos) < 0.01, "загрузка вернула XZ-позицию героя")
    _check(int(wolf.hp) == 0 and String(wolf.state) == "dead", "загрузка вернула состояние волка (dead, hp 0)")
    _check(_game.hud.banner_root.visible and _game.hud.banner_title.text == "Волк повержен", "HUD показывает победу после загрузки")
    _check(_game.hud.last_message.begins_with("Загружено: слот 1"), "статус загрузки называет слот 1: " + _game.hud.last_message)

    _game.new_campaign()
    _check(_game.load_game_from(_game.autosave_path), "загрузка автосейва по пути")
    _check(bool(wolf.dead) and _game.is_victory() and _game.kills == 1, "автосейв: волк мёртв, kills = 1")
    _game.new_campaign()
    await process_frame


func _test_wolf_ai() -> void:
    print("--- волк: агрессия, преследование, удар, промах ---")
    var player = _game.player
    var wolf = _game.wolf
    _release_all_actions()
    _game.new_campaign()
    var hp_before: int = int(player.hp)
    var states_seen: Dictionary = {}
    var struck: bool = false
    for i in range(500):
        wolf.advance(0.05)
        states_seen[String(wolf.state)] = true
        if int(player.hp) < hp_before:
            struck = true
            break
    _check(struck, "волк догнал героя и ударил (500 шагов по 0.05 с, без зависания)")
    _check(struck and hp_before - int(player.hp) == Balance.wolf_damage(), "удар волка наносит урон по формуле (%d)" % Balance.wolf_damage())
    _check(states_seen.has("chase") and states_seen.has("windup"), "волк прошёл chase → windup")
    _check(struck and String(wolf.state) == "recover", "после удара волк восстанавливается")
    var dist_after_hit: float = Vector2(player.global_position.x - wolf.global_position.x, player.global_position.z - wolf.global_position.z).length()
    _check(dist_after_hit <= Balance.WOLF_ATTACK_REACH + 0.3, "удар нанесён в ближнем бою (%.2f м)" % dist_after_hit)

    # Удар не проходит по цели, ушедшей за время замаха.
    _game.new_campaign()
    var px: float = _game.world.path_x(8.0)
    player.place_at(px, 8.0)
    wolf.reset_state(px, 5.9, Balance.WOLF_MAX_HP, true)
    wolf.advance(0.01)
    wolf.advance(0.01)
    _check(String(wolf.state) == "windup", "волк начал замах на дистанции удара")
    var hp_before_miss: int = int(player.hp)
    player.place_at(px, 14.0)
    wolf.advance(Balance.WOLF_WINDUP + 0.02)
    _check(int(player.hp) == hp_before_miss, "удар не проходит по ушедшей цели (дистанция проверяется в момент удара)")
    _check(String(wolf.state) == "recover", "после промаха волк переходит в recover")
    _game.new_campaign()


func _test_hero_death() -> void:
    print("--- гибель героя и новый поход ---")
    var player = _game.player
    var wolf = _game.wolf
    _release_all_actions()
    _game.new_campaign()
    for i in range(5):
        player.take_damage(Balance.wolf_damage())
    _check(not bool(player.dead) and int(player.hp) > 0, "после 5 ударов волка герой ещё жив (HP %d)" % int(player.hp))
    _check(not _game.is_game_over(), "после 5 ударов игра ещё идёт")
    player.take_damage(Balance.wolf_damage())
    _check(bool(player.dead) and int(player.hp) == 0, "шестой удар волка убивает героя")
    _check(_game.is_game_over() and not _game.is_victory(), "смерть героя — game over без победы")
    _check(_game.hud.banner_root.visible and _game.hud.banner_title.text == "Вы пали", "HUD показывает «Вы пали»")
    var slot_existed: bool = FileAccess.file_exists(_game.save_path)
    var save_result: bool = _game.quick_save()
    _check(not save_result, "погибшему герою сохранить нельзя")
    _check(FileAccess.file_exists(_game.save_path) == slot_existed, "неудачное сохранение не создало и не удалило слот")
    _game.new_campaign()
    _check(not bool(player.dead) and int(player.hp) == Balance.WARRIOR_MAX_HP and not bool(wolf.dead) and not _game.is_game_over(), "новый поход после гибели возрождает героя и волка")
    _check(not _game.hud.banner_root.visible, "баннер скрыт после нового похода")


func _pause_event() -> InputEventAction:
    var event: InputEventAction = InputEventAction.new()
    event.action = "pause"
    event.pressed = true
    return event


func _test_pause() -> void:
    print("--- пауза, кнопки, Esc, возврат управления ---")
    var player = _game.player
    _release_all_actions()
    _game.new_campaign()
    _game.process_mode = Node.PROCESS_MODE_INHERIT
    await process_frame

    _game.toggle_pause()
    _check(_game.is_paused() and paused, "пауза включает tree.paused")
    _check(_game.hud.is_pause_menu_open(), "меню паузы открыто")
    _check(_game.hud.resume_button != null and _game.hud.save_button != null and _game.hud.load_button != null, "в паузе есть кнопки Продолжить/Сохранить/Загрузить")

    var paused_z: float = player.global_position.z
    Input.action_press("move_forward")
    for i in range(4):
        await process_frame
    Input.action_release("move_forward")
    _check(absf(player.global_position.z - paused_z) < 0.001, "на паузе герой не двигается")

    _game.hud.save_button.pressed.emit()
    _check(FileAccess.file_exists(_game.save_path) and _game.is_paused(), "кнопка «Сохранить» пишет слот и не снимает паузу")

    _game.hud.resume_button.pressed.emit()
    _check(not _game.is_paused() and not paused, "кнопка «Продолжить» снимает паузу")
    _check(not _game.hud.is_pause_menu_open(), "меню паузы закрыто")

    var start_z: float = player.global_position.z
    Input.action_press("move_forward")
    var moved_after_resume: bool = false
    for i in range(1200):
        await process_frame
        if player.global_position.z < start_z - 0.05:
            moved_after_resume = true
            break
    Input.action_release("move_forward")
    _check(moved_after_resume, "после закрытия паузы управление не заблокировано (движение возобновилось)")

    # Esc через действие pause (тот же путь, что и у клавиши Esc в InputMap).
    Input.parse_input_event(_pause_event())
    await process_frame
    await process_frame
    _check(_game.is_paused() and paused, "Esc (действие pause) открывает паузу")
    Input.parse_input_event(_pause_event())
    await process_frame
    await process_frame
    _check(not _game.is_paused() and not paused, "повторный Esc снимает паузу")

    if _game.is_paused():
        _game.resume_game()
    if paused:
        paused = false
    await process_frame
