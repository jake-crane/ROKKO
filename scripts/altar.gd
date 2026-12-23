extends Node3D
## The spell altar. One standing stone lights for each rune ROKKO has found.

var _lit := -1
@onready var glyphs: Array[Node] = find_children("monolith_glyph*", "MeshInstance3D", true, false)
@onready var beam: MeshInstance3D = $Beam
@onready var light: OmniLight3D = $Light

func _ready() -> void:
	glyphs.sort_custom(func(a: Node, b: Node) -> bool: return str(get_path_to(a)) < str(get_path_to(b)))
	for g in glyphs:
		g.set_instance_shader_parameter("power", 0.0)
	_refresh(false)
	GameState.rune_collected.connect(func(_id: StringName, _n: int) -> void: _refresh(true))
	$Near.body_entered.connect(_on_near)
	if GameState.altar_woken:
		_beam_on(0.01)

func _refresh(animate: bool) -> void:
	var n := mini(GameState.rune_count(), glyphs.size())
	for i in glyphs.size():
		if i < n and i >= _lit:
			var g: Node = glyphs[i]
			create_tween().tween_method(func(v: float) -> void: g.set_instance_shader_parameter("power", v), 0.0, 1.0, 1.2 if animate else 0.01)
	_lit = n
	light.light_energy = 0.5 + 0.35 * n

func _on_near(b: Node3D) -> void:
	if not b is Player:
		return
	if GameState.altar_woken:
		return
	if GameState.rune_count() < GameState.HOME_RUNES:
		var left := GameState.HOME_RUNES - GameState.rune_count()
		Hud.say("The spell altar sleeps. %d rune%s still missing." % [left, "" if left == 1 else "s"])
		return
	GameState.altar_woken = true
	Sfx.play("altar")
	b.cheer()
	b.cam.shake(0.6)
	_beam_on(2.2)
	Hud.say("The altar wakes! The stone spell weakens... the portals hold the rest of the runes.", 7.0)

func _beam_on(time: float) -> void:
	beam.visible = true
	create_tween().tween_method(func(v: float) -> void: beam.set_instance_shader_parameter("strength", v), 0.0, 1.3, time)
	create_tween().tween_property(light, "light_energy", 7.0, time)
