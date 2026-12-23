extends CanvasLayer
## Rune counter, messages, fades, title card and pause menu. Built in code; one per game.

const GREEN := Color(0.36, 1.0, 0.62)
var _font: SystemFont
var _count: Label
var _counter: Control
var _say: Label
var _place: Label
var _place_sub: Label
var _fade: ColorRect
var _title: Control
var _pause: Control
var _resume: Button
var _say_tween: Tween
var _place_tween: Tween
var _count_tween: Tween

func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font = SystemFont.new()
	_font.font_names = PackedStringArray(["Palatino Linotype", "Book Antiqua", "Georgia", "serif"])
	_font.font_weight = 700
	_build()
	GameState.rune_collected.connect(_on_rune)
	refresh()

func _label(size: int, color := Color(0.90, 0.95, 0.97)) -> Label:
	var l := Label.new()
	l.add_theme_font_override("font", _font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0.01, 0.03, 0.04, 0.9))
	l.add_theme_constant_override("outline_size", maxi(6, size / 5))
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

func _rect(c: Control, l: float, t: float, r: float, b: float, ol := 0.0, ot := 0.0, orr := 0.0, ob := 0.0) -> void:
	c.anchor_left = l; c.anchor_top = t; c.anchor_right = r; c.anchor_bottom = b
	c.offset_left = ol; c.offset_top = ot; c.offset_right = orr; c.offset_bottom = ob
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE

func _build() -> void:
	_counter = Control.new()
	_rect(_counter, 0, 0, 0, 0, 48, 36, 300, 116)
	add_child(_counter)
	var icon := RuneIcon.new()
	icon.position = Vector2(0, 0); icon.size = Vector2(76, 76)
	_counter.add_child(icon)
	_count = _label(46)
	_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_count.position = Vector2(92, 8)
	_counter.add_child(_count)

	_say = _label(32)
	_rect(_say, 0.15, 0.80, 0.85, 0.92)
	_say.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_say.modulate.a = 0.0
	add_child(_say)

	_place = _label(56)
	_rect(_place, 0, 0.13, 1, 0.13, 0, 0, 0, 74)
	_place_sub = _label(25, Color(0.72, 0.80, 0.84))
	_rect(_place_sub, 0, 0.13, 1, 0.13, 0, 76, 0, 120)
	_place_sub.text = "Step through the portal"
	add_child(_place); add_child(_place_sub)
	_place.modulate.a = 0.0; _place_sub.modulate.a = 0.0

	_title = Control.new()
	_rect(_title, 0, 0, 1, 1)
	var t := _label(170, GREEN)
	_rect(t, 0, 0.12, 1, 0.12, 0, 0, 0, 210)
	t.text = "ROKKO"
	var s := _label(36)
	_rect(s, 0, 0.12, 1, 0.12, 0, 204, 0, 260)
	s.text = "The Last Gargoyle"
	var c := _label(25, Color(0.80, 0.87, 0.90))
	_rect(c, 0, 1, 1, 1, 0, -150, 0, -50)
	c.text = "WASD / Left Stick  Move        Mouse / Right Stick  Look        Space / A  Jump, again in the air to Glide\nShift / X  Horn Charge        E or Left Click / B  Ground Pound        Esc / Start  Pause"
	for n in [t, s, c]: _title.add_child(n)
	_title.modulate.a = 0.0
	add_child(_title)

	_fade = ColorRect.new()
	_fade.color = Color(0.005, 0.01, 0.015)
	_rect(_fade, 0, 0, 1, 1)
	add_child(_fade)
	fade.call_deferred(0.0, 1.6)

	_pause = Control.new()
	_rect(_pause, 0, 0, 1, 1)
	_pause.mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0.0, 0.02, 0.03, 0.72)
	_rect(dim, 0, 0, 1, 1)
	_pause.add_child(dim)
	var box := VBoxContainer.new()
	_rect(box, 0.5, 0.5, 0.5, 0.5, -210, -220, 210, 220)
	box.add_theme_constant_override("separation", 18)
	var h := _label(64, GREEN); h.text = "Paused"
	box.add_child(h)
	_resume = _button("Resume", func() -> void: set_paused(false))
	box.add_child(_resume)
	box.add_child(_button("Restart from the beginning", func() -> void:
		set_paused(false)
		GameState.reset()
		GameState.travel(GameState.HOME)))
	box.add_child(_button("Toggle fullscreen", func() -> void:
		var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)))
	box.add_child(_button("Quit", func() -> void: get_tree().quit()))
	_pause.add_child(box)
	_pause.visible = false
	add_child(_pause)

func _button(text: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_override("font", _font)
	b.add_theme_font_size_override("font_size", 28)
	b.custom_minimum_size.y = 58
	b.pressed.connect(action)
	return b

func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("pause") and not GameState.travelling:
		set_paused(not get_tree().paused)
	elif e is InputEventMouseButton and e.pressed and not get_tree().paused:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and _pause and not OS.has_feature("movie") and not get_meta("no_autopause", false):
		set_paused(true)

func set_paused(on: bool) -> void:
	get_tree().paused = on
	_pause.visible = on
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if on else Input.MOUSE_MODE_CAPTURED
	if on:
		_resume.grab_focus()

func refresh() -> void:
	_count.text = "%d / %d" % [GameState.rune_count(), GameState.HOME_RUNES]

func _on_rune(_id: StringName, n: int) -> void:
	refresh()
	if _count_tween: _count_tween.kill()
	_count_tween = create_tween()
	_counter.pivot_offset = Vector2(38, 38)
	_count_tween.tween_property(_counter, "scale", Vector2.ONE * 1.28, 0.12)
	_count_tween.tween_property(_counter, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if n == 1:
		say("A spell rune! A stone at the altar begins to glow.")
	elif n == GameState.HOME_RUNES:
		say("That is every rune in the graveyard. Return to the altar!", 6.0)

func say(text: String, time := 4.0) -> void:
	_say.text = text
	if _say_tween: _say_tween.kill()
	_say_tween = create_tween()
	_say_tween.tween_property(_say, "modulate:a", 1.0, 0.3)
	_say_tween.tween_interval(time)
	_say_tween.tween_property(_say, "modulate:a", 0.0, 0.8)

func show_place(text: String, tint: Color) -> void:
	_place.text = text
	_place.add_theme_color_override("font_color", tint.lerp(Color.WHITE, 0.45))
	_fade_place(1.0)

func hide_place() -> void:
	_fade_place(0.0)

func _fade_place(a: float) -> void:
	if _place_tween: _place_tween.kill()
	_place_tween = create_tween().set_parallel()
	_place_tween.tween_property(_place, "modulate:a", a, 0.35)
	_place_tween.tween_property(_place_sub, "modulate:a", a, 0.35)

func show_title() -> void:
	var t := create_tween()
	t.tween_interval(0.8)
	t.tween_property(_title, "modulate:a", 1.0, 1.2)
	t.tween_interval(5.5)
	t.tween_property(_title, "modulate:a", 0.0, 1.2)

func show_counter(on: bool) -> void:
	_counter.visible = on

func fade(to: float, time: float) -> void:
	var t := create_tween()
	t.tween_property(_fade, "color:a", to, time)
	await t.finished


class RuneIcon extends Control:
	const PTS := [Vector2(.92, -.92), Vector2(-.92, -.92), Vector2(-.92, .92), Vector2(.92, .92), Vector2(.92, -.22), Vector2(-.18, -.22), Vector2(-.18, .30), Vector2(.34, .30)]
	func _draw() -> void:
		var c := size / 2.0
		var hex := PackedVector2Array()
		for i in 6: hex.append(c + Vector2.from_angle(i * TAU / 6.0) * size.x * 0.5)
		draw_colored_polygon(hex, Color(0.09, 0.11, 0.15, 0.92))
		hex.append(hex[0])
		draw_polyline(hex, Color(0.42, 0.50, 0.58), 3.0, true)
		for i in PTS.size() - 1:
			var a: Vector2 = c + PTS[i] * size.x * 0.23
			var b: Vector2 = c + PTS[i + 1] * size.x * 0.23
			var r := Rect2(a.min(b), (b - a).abs()).grow(2.8)
			draw_rect(r, HudGreen)
	const HudGreen := Color(0.36, 1.0, 0.62)
