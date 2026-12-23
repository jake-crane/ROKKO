extends OmniLight3D
## Candle flicker.

@export var strength := 0.22
var _base: float
var _t := randf() * 100.0

func _ready() -> void:
	_base = light_energy

func _process(dt: float) -> void:
	_t += dt
	light_energy = _base * (1.0 + strength * (0.6 * sin(_t * 9.1) * sin(_t * 5.3 + 1.0) + 0.4 * sin(_t * 17.0)))
