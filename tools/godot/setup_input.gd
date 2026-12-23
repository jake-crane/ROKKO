extends SceneTree
## Writes the input map into project.godot. Run: godot --headless --script res://tools/godot/setup_input.gd

func k(code: Key) -> InputEventKey:
	var e := InputEventKey.new(); e.physical_keycode = code; e.device = -1; return e

func m(b: MouseButton) -> InputEventMouseButton:
	var e := InputEventMouseButton.new(); e.button_index = b; e.device = -1; return e

func j(b: JoyButton) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new(); e.button_index = b; e.device = -1; return e

func a(axis: JoyAxis, v: float) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new(); e.axis = axis; e.axis_value = v; e.device = -1; return e

func _init() -> void:
	var map := {
		"move_forward": [k(KEY_W), k(KEY_UP), a(JOY_AXIS_LEFT_Y, -1), j(JOY_BUTTON_DPAD_UP)],
		"move_back": [k(KEY_S), k(KEY_DOWN), a(JOY_AXIS_LEFT_Y, 1), j(JOY_BUTTON_DPAD_DOWN)],
		"move_left": [k(KEY_A), k(KEY_LEFT), a(JOY_AXIS_LEFT_X, -1), j(JOY_BUTTON_DPAD_LEFT)],
		"move_right": [k(KEY_D), k(KEY_RIGHT), a(JOY_AXIS_LEFT_X, 1), j(JOY_BUTTON_DPAD_RIGHT)],
		"look_up": [a(JOY_AXIS_RIGHT_Y, -1)], "look_down": [a(JOY_AXIS_RIGHT_Y, 1)],
		"look_left": [a(JOY_AXIS_RIGHT_X, -1)], "look_right": [a(JOY_AXIS_RIGHT_X, 1)],
		"jump": [k(KEY_SPACE), j(JOY_BUTTON_A)],
		"charge": [k(KEY_SHIFT), m(MOUSE_BUTTON_RIGHT), j(JOY_BUTTON_X), a(JOY_AXIS_TRIGGER_RIGHT, 1)],
		"pound": [k(KEY_E), m(MOUSE_BUTTON_LEFT), j(JOY_BUTTON_B)],
		"pause": [k(KEY_ESCAPE), j(JOY_BUTTON_START)],
	}
	for n in map:
		ProjectSettings.set_setting("input/" + n, {"deadzone": 0.2 if n.begins_with("look") or n.begins_with("move") else 0.5, "events": map[n]})
	print("save: ", error_string(ProjectSettings.save()))
	quit()
