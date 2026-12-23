extends Node3D
## Stand-in for levels that do not exist yet.

func _ready() -> void:
	Hud.show_counter(false)
	$Portal/Light.light_color = GameState.level_tint
	$Sign.text = "%s\n\nComing soon" % GameState.level_name
	$Sign.modulate = GameState.level_tint.lerp(Color.WHITE, 0.5)
	$Ambience.stream = Sfx.stream("ambience", true)
	$Ambience.play()
	$Player.teleport($Start.global_transform)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
