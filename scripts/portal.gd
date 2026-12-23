extends Node3D
## Doorway to a level. Faces +Z: ROKKO walks in from, and returns to, that side.

@export var id: StringName
@export var level_name := "Unknown Realm"
@export var tint := Color(0.16, 1.0, 0.5)
@export_file("*.tscn") var destination := "res://scenes/coming_soon.tscn"

func _ready() -> void:
	for n in find_children("*", "MeshInstance3D", true, false):
		if n.name.begins_with("portal_surface") or n.name.begins_with("portal_glyph"):
			n.set_instance_shader_parameter("tint", tint)
			n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	$Light.light_color = tint
	$Motes.process_material = $Motes.process_material.duplicate()
	$Motes.process_material.color = Color(tint.r * 3.0, tint.g * 3.0, tint.b * 3.0)
	$Hum.stream = Sfx.stream("portal_loop", true)
	$Hum.play()
	$Enter.body_entered.connect(_on_enter)
	$Near.body_entered.connect(func(b: Node3D) -> void: if b is Player: Hud.show_place(level_name, tint))
	$Near.body_exited.connect(func(b: Node3D) -> void: if b is Player: Hud.hide_place())

func exit_transform() -> Transform3D:
	# Face away from the portal; ROKKO's forward is -Z.
	return Transform3D(global_basis.rotated(Vector3.UP, PI).orthonormalized(), $Exit.global_position)

func _on_enter(b: Node3D) -> void:
	if not b is Player or GameState.travelling:
		return
	b.lock(true)
	Sfx.play("portal_enter", -3.0)
	Hud.hide_place()
	if destination == GameState.HOME:
		pass
	else:
		GameState.return_portal = id
		GameState.level_name = level_name
		GameState.level_tint = tint
	GameState.travel(destination)
