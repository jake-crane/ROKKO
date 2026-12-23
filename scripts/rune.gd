extends Area3D
## A collectible spell rune. Each needs a unique id so it stays collected.

@export var id: StringName

var _t := randf() * TAU
var _taken := false

@onready var spin: Node3D = $Spin
@onready var light: OmniLight3D = $Light

func _ready() -> void:
	if GameState.has_rune(id):
		queue_free()
		return
	body_entered.connect(_on_body)

func _process(dt: float) -> void:
	_t += dt
	spin.rotation.y += dt * 1.7
	if not _taken:
		spin.position.y = 0.12 * sin(_t * 2.1)
	light.light_energy = 1.7 + 0.35 * sin(_t * 3.0)

func _on_body(b: Node3D) -> void:
	if _taken or not b is Player:
		return
	_taken = true
	set_deferred("monitoring", false)
	Sfx.play("rune", -3.0)
	GameState.collect(id)
	$Burst.restart()
	$Motes.emitting = false
	var from := spin.global_position
	var t := create_tween()
	t.tween_method(func(k: float) -> void:
		spin.global_position = from.lerp(b.global_position + Vector3.UP * (1.0 + 1.5 * sin(k * PI)), k)
		spin.scale = Vector3.ONE * (1.0 - k * k * 0.95)
		spin.rotation.y += k * 0.5, 0.0, 1.0, 0.5)
	t.tween_callback(spin.hide)
	t.tween_property(light, "omni_range", 0.1, 0.4)
	t.tween_interval(1.0)
	t.tween_callback(queue_free)
