extends Node3D
## Entry logic for the home world: where ROKKO appears, title card, ambience.

@onready var player: Player = $Player

func _ready() -> void:
	$Ambience.stream = Sfx.stream("ambience", true)
	$Ambience.play()
	Hud.show_counter(true)
	var start: Transform3D = $Start.global_transform
	if GameState.return_portal != &"":
		for p in get_tree().get_nodes_in_group("portals"):
			if p.id == GameState.return_portal:
				start = p.exit_transform()
	player.teleport(start)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if not GameState.intro_seen:
		GameState.intro_seen = true
		Hud.show_title()
