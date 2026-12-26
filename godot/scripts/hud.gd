extends CanvasLayer
## HUD и пауза. Строится кодом, чтобы не зависеть от редактора и работать в headless.
## CanvasLayer работает всегда (PROCESS_MODE_ALWAYS), пока мир и актёры стоят на паузе:
## так Esc/кнопки/ползунки продолжают работать, а после закрытия паузы управление
## возвращается без «залипшего» ввода.

const BUS_ORDER: Array = ["Master", "Music", "SFX", "Ambience", "UI"]
const Quality = preload("res://scripts/quality.gd")
const Display = preload("res://scripts/display.gd")
const BUS_LABELS: Dictionary = {
    "Master": "Общая",
    "Music": "Музыка",
    "SFX": "Звуки боя",
    "Ambience": "Окружение",
    "UI": "Интерфейс",
}
const TEXT_COLOR: Color = Color(0.93, 0.92, 0.88)
const MUTED_COLOR: Color = Color(0.72, 0.75, 0.77)
const PLAYER_BAR_COLOR: Color = Color(0.68, 0.22, 0.18)
const WOLF_BAR_COLOR: Color = Color(0.76, 0.46, 0.18)
const MESSAGE_FADE: float = 0.6
const FPS_REFRESH: float = 0.25
const CONTROLS_HINT: String = "WASD — идти · Shift — бежать · мышь — камера · колесо — обзор\nЛКМ / J — удар · F5 — сохранить · F9 — загрузить · F3 — FPS · Esc — пауза"

var game = null
var built: bool = false

var root: Control = null
var player_bar: ProgressBar = null
var wolf_bar: ProgressBar = null
var player_value_label: Label = null
var wolf_value_label: Label = null
var wolf_state_label: Label = null
var controls_label: Label = null
var status_label: Label = null
var fps_label: Label = null
var banner_title: Label = null
var banner_subtitle: Label = null
var banner_root: Control = null
var pause_root: Control = null
var pause_panel: PanelContainer = null
var resume_button: Button = null
var save_button: Button = null
var load_button: Button = null
var quality_option: OptionButton = null
var quality_note_label: Label = null
var fullscreen_check: CheckBox = null
var resolution_option: OptionButton = null
var display_note_label: Label = null
var autosave_check: CheckBox = null
var autosave_note_label: Label = null
var quit_button: Button = null
var sliders: Dictionary = {}
var percent_labels: Dictionary = {}

var fps_visible: bool = false
var last_message: String = ""

var _message_left: float = 0.0
var _fps_timer: float = 0.0


func setup(p_game) -> void:
    game = p_game
    process_mode = Node.PROCESS_MODE_ALWAYS
    layer = 10
    if not built:
        _build()
    _refresh_bars()


func _process(delta: float) -> void:
    if not built or game == null:
        return
    if _message_left > 0.0:
        _message_left = maxf(0.0, _message_left - delta)
        if _message_left <= 0.0:
            status_label.modulate.a = 0.0
        elif _message_left < MESSAGE_FADE:
            status_label.modulate.a = _message_left / MESSAGE_FADE
    _refresh_bars()
    if fps_visible:
        _fps_timer -= delta
        if _fps_timer <= 0.0:
            _fps_timer = FPS_REFRESH
            _update_fps_label()


# ---------------------------------------------------------------------------
# Ввод: Esc открывает/закрывает паузу; в паузе работают F5/F9/R
# ---------------------------------------------------------------------------

func _unhandled_input(event: InputEvent) -> void:
    if game == null:
        return
    if event.is_action_pressed("pause") and not event.is_echo():
        game.toggle_pause()
        get_viewport().set_input_as_handled()
        return
    if game.is_paused():
        if event.is_action_pressed("quick_save"):
            game.quick_save()
            get_viewport().set_input_as_handled()
        elif event.is_action_pressed("quick_load"):
            game.quick_load()
            get_viewport().set_input_as_handled()
        elif event.is_action_pressed("restart") and game.is_game_over():
            game.new_campaign()
            get_viewport().set_input_as_handled()


# ---------------------------------------------------------------------------
# Публичные операции HUD
# ---------------------------------------------------------------------------

func show_status(text: String, seconds: float = 4.0) -> void:
    last_message = text
    if not built:
        return
    status_label.text = text
    status_label.modulate.a = 1.0
    _message_left = maxf(seconds, 0.1)


func show_pause(open: bool) -> void:
    if not built:
        return
    pause_root.visible = open
    if open:
        _sync_sliders()
        sync_quality_ui()
        sync_display_ui()
        sync_autosave_ui()
        if resume_button != null:
            resume_button.grab_focus()


func show_banner(title_text: String, subtitle_text: String) -> void:
    if not built:
        return
    banner_title.text = title_text
    banner_subtitle.text = subtitle_text
    banner_root.visible = true


func hide_banner() -> void:
    if not built:
        return
    banner_root.visible = false


func toggle_fps() -> bool:
    set_fps_visible(not fps_visible)
    return fps_visible


func set_fps_visible(value: bool) -> void:
    fps_visible = value
    if fps_label != null:
        fps_label.visible = value
        if value:
            _fps_timer = 0.0
            _update_fps_label()


func get_volume_slider(bus_name: String) -> HSlider:
    return sliders.get(bus_name, null)


func is_pause_menu_open() -> bool:
    return built and pause_root != null and pause_root.visible


# ---------------------------------------------------------------------------
# Построение интерфейса
# ---------------------------------------------------------------------------

func _build() -> void:
    if built:
        return
    built = true
    layer = 10

    root = Control.new()
    root.name = "HudRoot"
    root.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(root)
    root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    _build_stats_panel()
    _build_controls_hint()
    _build_banner()
    _build_pause_menu()
    _build_status_label()
    _build_fps_label()

    banner_root.visible = false
    pause_root.visible = false
    fps_label.visible = false


func _build_stats_panel() -> void:
    var top_left: PanelContainer = PanelContainer.new()
    top_left.name = "TopLeft"
    top_left.mouse_filter = Control.MOUSE_FILTER_IGNORE
    top_left.position = Vector2(18.0, 16.0)
    top_left.custom_minimum_size = Vector2(398.0, 0.0)
    top_left.add_theme_stylebox_override("panel", _flat_style(Color(0.04, 0.055, 0.065, 0.72), Color(0.75, 0.78, 0.76, 0.16), 8, 1, 12))
    root.add_child(top_left)

    var top_box: VBoxContainer = VBoxContainer.new()
    top_box.name = "Stats"
    top_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
    top_box.add_theme_constant_override("separation", 6)
    top_left.add_child(top_box)

    var player_row: Dictionary = _add_health_row(top_box, "Здоровье", PLAYER_BAR_COLOR)
    player_bar = player_row["bar"]
    player_value_label = player_row["value"]
    var wolf_row: Dictionary = _add_health_row(top_box, "Волк", WOLF_BAR_COLOR)
    wolf_bar = wolf_row["bar"]
    wolf_value_label = wolf_row["value"]

    wolf_state_label = _make_label("Волк: настороже", 13, MUTED_COLOR)
    wolf_state_label.name = "WolfState"
    top_box.add_child(wolf_state_label)


func _add_health_row(parent: VBoxContainer, title: String, bar_color: Color) -> Dictionary:
    var row: HBoxContainer = HBoxContainer.new()
    row.name = "Row_" + title
    row.mouse_filter = Control.MOUSE_FILTER_IGNORE
    row.add_theme_constant_override("separation", 8)
    parent.add_child(row)

    var name_label: Label = _make_label(title, 15, TEXT_COLOR)
    name_label.custom_minimum_size = Vector2(88.0, 0.0)
    row.add_child(name_label)

    var bar: ProgressBar = ProgressBar.new()
    bar.name = "Bar_" + title
    bar.show_percentage = false
    bar.min_value = 0.0
    bar.max_value = 100.0
    bar.step = 1.0
    bar.value = 100.0
    bar.custom_minimum_size = Vector2(170.0, 18.0)
    bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
    bar.add_theme_stylebox_override("background", _flat_style(Color(0.02, 0.03, 0.035, 0.85), Color(0.8, 0.8, 0.75, 0.2), 4, 1, 0))
    bar.add_theme_stylebox_override("fill", _flat_style(bar_color, Color(0.0, 0.0, 0.0, 0.0), 4, 0, 0))
    row.add_child(bar)

    var value_label: Label = _make_label("100 / 100", 15, TEXT_COLOR)
    value_label.custom_minimum_size = Vector2(76.0, 0.0)
    value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    row.add_child(value_label)
    return {"bar": bar, "value": value_label}


func _build_controls_hint() -> void:
    var hint_panel: PanelContainer = PanelContainer.new()
    hint_panel.name = "ControlsHint"
    hint_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hint_panel.anchor_left = 0.0
    hint_panel.anchor_top = 1.0
    hint_panel.anchor_right = 0.0
    hint_panel.anchor_bottom = 1.0
    hint_panel.offset_left = 18.0
    hint_panel.offset_top = -92.0
    hint_panel.offset_right = 900.0
    hint_panel.offset_bottom = -16.0
    hint_panel.add_theme_stylebox_override("panel", _flat_style(Color(0.04, 0.055, 0.065, 0.62), Color(0.75, 0.78, 0.76, 0.12), 8, 1, 10))
    root.add_child(hint_panel)

    controls_label = _make_label(CONTROLS_HINT, 13, Color(0.86, 0.86, 0.82))
    controls_label.name = "ControlsLabel"
    controls_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    hint_panel.add_child(controls_label)


func _build_banner() -> void:
    banner_root = CenterContainer.new()
    banner_root.name = "Banner"
    banner_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
    root.add_child(banner_root)
    banner_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var banner_box: VBoxContainer = VBoxContainer.new()
    banner_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
    banner_box.alignment = BoxContainer.ALIGNMENT_CENTER
    banner_box.add_theme_constant_override("separation", 6)
    banner_root.add_child(banner_box)

    banner_title = _make_label("", 44, Color(0.96, 0.92, 0.84))
    banner_title.name = "BannerTitle"
    banner_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    _add_outline(banner_title, 8)
    banner_box.add_child(banner_title)

    banner_subtitle = _make_label("", 19, Color(0.93, 0.9, 0.84))
    banner_subtitle.name = "BannerSubtitle"
    banner_subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    _add_outline(banner_subtitle, 6)
    banner_box.add_child(banner_subtitle)


func _build_pause_menu() -> void:
    pause_root = Control.new()
    pause_root.name = "PauseRoot"
    pause_root.mouse_filter = Control.MOUSE_FILTER_STOP
    root.add_child(pause_root)
    pause_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var dim: ColorRect = ColorRect.new()
    dim.name = "Dim"
    dim.color = Color(0.02, 0.03, 0.04, 0.78)
    dim.mouse_filter = Control.MOUSE_FILTER_STOP
    pause_root.add_child(dim)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var center: CenterContainer = CenterContainer.new()
    center.name = "Center"
    center.mouse_filter = Control.MOUSE_FILTER_PASS
    pause_root.add_child(center)
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    pause_panel = PanelContainer.new()
    pause_panel.name = "PausePanel"
    pause_panel.custom_minimum_size = Vector2(600.0, 0.0)
    pause_panel.add_theme_stylebox_override("panel", _flat_style(Color(0.065, 0.085, 0.105, 0.97), Color(0.78, 0.8, 0.76, 0.25), 10, 1, 22))
    center.add_child(pause_panel)

    var pause_box: VBoxContainer = VBoxContainer.new()
    pause_box.name = "PauseBox"
    pause_box.add_theme_constant_override("separation", 10)
    pause_panel.add_child(pause_box)

    var title: Label = _make_label("Пауза", 32, TEXT_COLOR)
    title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    pause_box.add_child(title)

    var caption: Label = _make_label("Громкость", 14, MUTED_COLOR)
    pause_box.add_child(caption)

    for bus_name in BUS_ORDER:
        _add_volume_row(pause_box, String(bus_name))

    pause_box.add_child(HSeparator.new())

    var quality_row: HBoxContainer = HBoxContainer.new()
    quality_row.name = "QualityRow"
    quality_row.add_theme_constant_override("separation", 10)
    pause_box.add_child(quality_row)

    var quality_label: Label = _make_label("Качество", 15, TEXT_COLOR)
    quality_label.custom_minimum_size = Vector2(142.0, 0.0)
    quality_row.add_child(quality_label)

    quality_option = OptionButton.new()
    quality_option.name = "QualityOption"
    quality_option.custom_minimum_size = Vector2(0.0, 32.0)
    quality_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    quality_option.add_theme_font_size_override("font_size", 15)
    quality_option.focus_mode = Control.FOCUS_ALL
    for preset_value in Quality.ORDER:
        var preset_id: String = String(preset_value)
        var item_index: int = quality_option.item_count
        quality_option.add_item(Quality.title_of(preset_id))
        quality_option.set_item_metadata(item_index, preset_id)
    quality_option.item_selected.connect(_on_quality_selected)
    quality_row.add_child(quality_option)

    quality_note_label = _make_label("", 13, MUTED_COLOR)
    quality_note_label.name = "QualityNote"
    quality_note_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    pause_box.add_child(quality_note_label)
    sync_quality_ui()

    pause_box.add_child(HSeparator.new())

    var fullscreen_row: HBoxContainer = HBoxContainer.new()
    fullscreen_row.name = "FullscreenRow"
    fullscreen_row.add_theme_constant_override("separation", 10)
    pause_box.add_child(fullscreen_row)

    var fullscreen_label: Label = _make_label("Полный экран", 15, TEXT_COLOR)
    fullscreen_label.custom_minimum_size = Vector2(142.0, 0.0)
    fullscreen_row.add_child(fullscreen_label)

    fullscreen_check = _make_check("Включить")
    fullscreen_check.name = "FullscreenCheck"
    fullscreen_check.toggled.connect(_on_fullscreen_toggled)
    fullscreen_row.add_child(fullscreen_check)

    var resolution_row: HBoxContainer = HBoxContainer.new()
    resolution_row.name = "ResolutionRow"
    resolution_row.add_theme_constant_override("separation", 10)
    pause_box.add_child(resolution_row)

    var resolution_label: Label = _make_label("Разрешение", 15, TEXT_COLOR)
    resolution_label.custom_minimum_size = Vector2(142.0, 0.0)
    resolution_row.add_child(resolution_label)

    resolution_option = OptionButton.new()
    resolution_option.name = "ResolutionOption"
    resolution_option.custom_minimum_size = Vector2(0.0, 32.0)
    resolution_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    resolution_option.add_theme_font_size_override("font_size", 15)
    resolution_option.focus_mode = Control.FOCUS_ALL
    resolution_option.item_selected.connect(_on_resolution_selected)
    resolution_row.add_child(resolution_option)

    display_note_label = _make_label("", 13, MUTED_COLOR)
    display_note_label.name = "DisplayNote"
    display_note_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    pause_box.add_child(display_note_label)
    sync_display_ui()

    pause_box.add_child(HSeparator.new())

    var autosave_row: HBoxContainer = HBoxContainer.new()
    autosave_row.name = "AutosaveRow"
    autosave_row.add_theme_constant_override("separation", 10)
    pause_box.add_child(autosave_row)

    var autosave_label: Label = _make_label("Автосохранение", 15, TEXT_COLOR)
    autosave_label.custom_minimum_size = Vector2(142.0, 0.0)
    autosave_row.add_child(autosave_label)

    autosave_check = _make_check("Включить")
    autosave_check.name = "AutosaveCheck"
    autosave_check.toggled.connect(_on_autosave_toggled)
    autosave_row.add_child(autosave_check)

    autosave_note_label = _make_label("", 13, MUTED_COLOR)
    autosave_note_label.name = "AutosaveNote"
    autosave_note_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    pause_box.add_child(autosave_note_label)
    sync_autosave_ui()

    pause_box.add_child(HSeparator.new())

    var buttons: HBoxContainer = HBoxContainer.new()
    buttons.name = "PauseButtons"
    buttons.add_theme_constant_override("separation", 10)
    pause_box.add_child(buttons)

    resume_button = _make_button("Продолжить")
    save_button = _make_button("Сохранить")
    load_button = _make_button("Загрузить")
    buttons.add_child(resume_button)
    buttons.add_child(save_button)
    buttons.add_child(load_button)
    resume_button.pressed.connect(_on_resume_pressed)
    save_button.pressed.connect(_on_save_pressed)
    load_button.pressed.connect(_on_load_pressed)

    quit_button = _make_button("Выйти из игры")
    quit_button.name = "QuitButton"
    quit_button.pressed.connect(_on_quit_pressed)
    pause_box.add_child(quit_button)

    var footer: Label = _make_label("Esc — вернуться в игру. F5 и F9 работают и в паузе.", 13, MUTED_COLOR)
    footer.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    pause_box.add_child(footer)


func _add_volume_row(parent: VBoxContainer, bus_name: String) -> void:
    var row: HBoxContainer = HBoxContainer.new()
    row.name = "VolumeRow_" + bus_name
    row.add_theme_constant_override("separation", 10)
    parent.add_child(row)

    var label: Label = _make_label(String(BUS_LABELS.get(bus_name, bus_name)), 15, TEXT_COLOR)
    label.custom_minimum_size = Vector2(142.0, 0.0)
    row.add_child(label)

    var slider: HSlider = HSlider.new()
    slider.name = "Slider_" + bus_name
    slider.min_value = 0.0
    slider.max_value = 1.0
    slider.step = 0.01
    var initial_value: float = 1.0
    if game != null and game.audio_director != null:
        initial_value = float(game.audio_director.get_bus_slider(bus_name))
    slider.value = initial_value
    slider.custom_minimum_size = Vector2(260.0, 24.0)
    slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    slider.focus_mode = Control.FOCUS_ALL
    row.add_child(slider)

    var percent: Label = _make_label("%d%%" % int(round(initial_value * 100.0)), 15, TEXT_COLOR)
    percent.custom_minimum_size = Vector2(56.0, 0.0)
    percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    row.add_child(percent)

    sliders[bus_name] = slider
    percent_labels[bus_name] = percent
    slider.value_changed.connect(_on_volume_changed.bind(bus_name))


func _build_status_label() -> void:
    status_label = _make_label("", 16, TEXT_COLOR)
    status_label.name = "StatusLabel"
    status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    status_label.anchor_left = 0.5
    status_label.anchor_right = 0.5
    status_label.anchor_top = 0.0
    status_label.anchor_bottom = 0.0
    status_label.offset_left = -380.0
    status_label.offset_right = 380.0
    status_label.offset_top = 138.0
    status_label.offset_bottom = 170.0
    status_label.modulate.a = 0.0
    _add_outline(status_label, 5)
    root.add_child(status_label)


func _build_fps_label() -> void:
    fps_label = _make_label("", 14, Color(0.88, 0.9, 0.86))
    fps_label.name = "FpsLabel"
    fps_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    fps_label.anchor_left = 1.0
    fps_label.anchor_right = 1.0
    fps_label.anchor_top = 0.0
    fps_label.anchor_bottom = 0.0
    fps_label.offset_left = -470.0
    fps_label.offset_right = -18.0
    fps_label.offset_top = 16.0
    fps_label.offset_bottom = 42.0
    _add_outline(fps_label, 4)
    root.add_child(fps_label)


# ---------------------------------------------------------------------------
# Вспомогательные элементы
# ---------------------------------------------------------------------------

func _flat_style(bg: Color, border: Color, radius: int, border_width: int, margin: int) -> StyleBoxFlat:
    var style: StyleBoxFlat = StyleBoxFlat.new()
    style.bg_color = bg
    style.border_color = border
    style.border_width_left = border_width
    style.border_width_top = border_width
    style.border_width_right = border_width
    style.border_width_bottom = border_width
    style.corner_radius_top_left = radius
    style.corner_radius_top_right = radius
    style.corner_radius_bottom_left = radius
    style.corner_radius_bottom_right = radius
    style.content_margin_left = float(margin)
    style.content_margin_top = float(margin)
    style.content_margin_right = float(margin)
    style.content_margin_bottom = float(margin)
    return style


func _make_label(text_value: String, font_size: int, color: Color) -> Label:
    var label: Label = Label.new()
    label.text = text_value
    label.add_theme_font_size_override("font_size", font_size)
    label.add_theme_color_override("font_color", color)
    label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return label


func _add_outline(label: Label, size: int) -> void:
    label.add_theme_color_override("font_outline_color", Color(0.02, 0.025, 0.03, 0.9))
    label.add_theme_constant_override("outline_size", size)


func _make_button(text_value: String) -> Button:
    var button: Button = Button.new()
    button.text = text_value
    button.custom_minimum_size = Vector2(0.0, 40.0)
    button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    button.add_theme_font_size_override("font_size", 16)
    button.focus_mode = Control.FOCUS_ALL
    return button


## Галочка со своими светлыми иконками (штатная иконка тёмной темы не видна).
func _make_check(text_value: String) -> CheckBox:
    var check: CheckBox = CheckBox.new()
    check.text = text_value
    check.focus_mode = Control.FOCUS_ALL
    check.add_theme_font_size_override("font_size", 15)
    check.add_theme_icon_override("checked", _check_icon(true))
    check.add_theme_icon_override("unchecked", _check_icon(false))
    check.add_theme_icon_override("checked_disabled", _check_icon(true))
    check.add_theme_icon_override("unchecked_disabled", _check_icon(false))
    return check


## Светлая иконка галочки: тёмная тема рисует штатную иконку почти чёрной, на
## тёмной панели её не видно. Своя иконка — рамка, включённая заливается акцентом.
func _check_icon(pressed: bool) -> ImageTexture:
    var side: int = 18
    var img: Image = Image.create(side, side, false, Image.FORMAT_RGBA8)
    img.fill(Color(0, 0, 0, 0))
    var border: Color = Color(0.9, 0.9, 0.86, 0.95)
    for x in range(2, side - 2):
        img.set_pixel(x, 2, border)
        img.set_pixel(x, side - 3, border)
    for y in range(2, side - 2):
        img.set_pixel(2, y, border)
        img.set_pixel(side - 3, y, border)
    if pressed:
        var accent: Color = Color(0.4, 0.58, 0.42, 0.98)
        for y in range(3, side - 3):
            for x in range(3, side - 3):
                img.set_pixel(x, y, accent)
        var check: Color = Color(0.97, 0.98, 0.95, 1.0)
        _draw_pixel_line(img, Vector2i(5, 9), Vector2i(8, 12), check)
        _draw_pixel_line(img, Vector2i(8, 12), Vector2i(13, 5), check)
    return ImageTexture.create_from_image(img)


func _draw_pixel_line(img: Image, from: Vector2i, to: Vector2i, color: Color) -> void:
    var steps: int = maxi(absi(to.x - from.x), absi(to.y - from.y))
    if steps == 0:
        img.set_pixel(from.x, from.y, color)
        return
    for i in range(steps + 1):
        var t: float = float(i) / float(steps)
        var x: int = int(round(lerpf(float(from.x), float(to.x), t)))
        var y: int = int(round(lerpf(float(from.y), float(to.y), t)))
        img.set_pixel(x, y, color)
        if x + 1 < img.get_width():
            img.set_pixel(x + 1, y, color)


# ---------------------------------------------------------------------------
# Обновление и обработчики
# ---------------------------------------------------------------------------

func _refresh_bars() -> void:
    if game == null or not built:
        return
    var player = game.player
    if player != null and is_instance_valid(player):
        _set_bar(player_bar, int(player.hp), int(player.max_hp))
        player_value_label.text = "%d / %d" % [int(player.hp), int(player.max_hp)]
    var wolf = game.wolf
    var wolf_alive: bool = wolf != null and is_instance_valid(wolf)
    # На тестовом полигоне волка нет — прячем его строку из панели состояния.
    var wolf_row: Node = wolf_bar.get_parent()
    if wolf_row != null:
        wolf_row.visible = wolf_alive
    wolf_state_label.visible = wolf_alive
    if wolf_alive:
        _set_bar(wolf_bar, int(wolf.hp), int(wolf.max_hp))
        wolf_value_label.text = "%d / %d" % [int(wolf.hp), int(wolf.max_hp)]
        wolf_state_label.text = "Волк: " + _wolf_state_text(String(wolf.state))


func _set_bar(bar: ProgressBar, value: int, max_value: int) -> void:
    bar.max_value = maxf(1.0, float(max_value))
    bar.value = float(clampi(value, 0, max_value))


func _wolf_state_text(state_name: String) -> String:
    match state_name:
        "idle":
            return "настороже"
        "chase":
            return "преследует"
        "windup":
            return "готовит бросок"
        "recover":
            return "переводит дух"
        "dead":
            return "повержен"
        _:
            return "—"


func _update_fps_label() -> void:
    if fps_label == null:
        return
    var fps: float = Engine.get_frames_per_second()
    var frame_ms: float = 1000.0 / fps if fps > 0.0 else 0.0
    var view_size: Vector2 = get_viewport().get_visible_rect().size
    fps_label.text = "FPS: %d · кадр: %.1f мс · %d×%d · %s" % [
        int(round(fps)), frame_ms, int(view_size.x), int(view_size.y),
        RenderingServer.get_current_rendering_method(),
    ]


func _sync_sliders() -> void:
    if game == null or game.audio_director == null:
        return
    for bus_name in BUS_ORDER:
        if not sliders.has(bus_name):
            continue
        var slider: HSlider = sliders[bus_name]
        var value: float = float(game.audio_director.get_bus_slider(bus_name))
        slider.set_value_no_signal(value)
        var percent: Label = percent_labels[bus_name]
        percent.text = "%d%%" % int(round(value * 100.0))


func _on_volume_changed(value: float, bus_name: String) -> void:
    var percent: Label = percent_labels.get(bus_name, null)
    if percent != null:
        percent.text = "%d%%" % int(round(value * 100.0))
    if game != null:
        game.set_bus_volume(bus_name, value)


func _on_resume_pressed() -> void:
    if game != null:
        game.resume_game()


func _on_save_pressed() -> void:
    if game != null:
        game.quick_save()


func _on_load_pressed() -> void:
    if game != null:
        game.quick_load()


func sync_quality_ui(preset_id: String = "") -> void:
    if not built or quality_option == null:
        return
    var id: String = preset_id
    if id == "" and game != null:
        id = game.get_quality_id()
    id = Quality.normalize(id)
    var index: int = Quality.ORDER.find(id)
    if index >= 0:
        quality_option.select(index)
    if quality_note_label != null:
        quality_note_label.text = String(Quality.get_preset(id).get("note", ""))


func _on_quality_selected(index: int) -> void:
    if game == null or quality_option == null:
        return
    var preset_id: String = String(quality_option.get_item_metadata(index))
    if not game.set_quality(preset_id, true):
        sync_quality_ui()


func sync_display_ui() -> void:
    if not built:
        return
    if game == null:
        return
    if fullscreen_check != null:
        fullscreen_check.set_pressed_no_signal(game.is_fullscreen())
    if resolution_option != null:
        var current: Vector2i = game.get_resolution()
        var options: Array = game.get_resolution_options()
        resolution_option.clear()
        var selected_index: int = 0
        for i in range(options.size()):
            var size: Vector2i = options[i]
            resolution_option.add_item(Display.label_of(size), i)
            resolution_option.set_item_metadata(i, size)
            if size == current:
                selected_index = i
        if resolution_option.item_count > 0:
            resolution_option.select(selected_index)
    if display_note_label != null:
        display_note_label.text = "Оконный режим: окно равно разрешению %s. Полный экран: разрешение задаёт размер отрисовки (viewport)." % Display.label_of(game.get_resolution())


func _on_fullscreen_toggled(pressed: bool) -> void:
    if game == null:
        return
    game.set_fullscreen(pressed, true)


func _on_resolution_selected(index: int) -> void:
    if game == null or resolution_option == null:
        return
    var size: Vector2i = resolution_option.get_item_metadata(index)
    if not game.set_resolution(size, true):
        sync_display_ui()


func sync_autosave_ui() -> void:
    if not built or autosave_check == null:
        return
    if game == null:
        return
    var enabled: bool = game.is_autosave_enabled()
    autosave_check.set_pressed_no_signal(enabled)
    if autosave_note_label != null:
        if enabled:
            autosave_note_label.text = "Пишет только отдельный слот автосейва — при победе и при выходе. Ручной слот (F5) не трогает."
        else:
            autosave_note_label.text = "Автосохранение выключено: слот автосейва не записывается. Ручной слот (F5) работает."


func _on_autosave_toggled(pressed: bool) -> void:
    if game == null:
        return
    game.set_autosave(pressed, true)


func _on_quit_pressed() -> void:
    if game == null:
        return
    game.quit_game()
