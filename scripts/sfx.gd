extends Node
## Pooled one-shot sounds: Sfx.play("rune"), Sfx.play_at("smash", position).

const DIR := "res://assets/audio/%s.wav"
var _cache := {}
var _flat: Array[AudioStreamPlayer] = []
var _spatial: Array[AudioStreamPlayer3D] = []
var _i := 0
var _j := 0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in 8:
		var p := AudioStreamPlayer.new()
		add_child(p); _flat.append(p)
	for i in 10:
		var p := AudioStreamPlayer3D.new()
		p.unit_size = 9.0; p.max_distance = 60.0
		add_child(p); _spatial.append(p)

func stream(sound: String, loop := false) -> AudioStream:
	var key := sound + ("@loop" if loop else "")
	if not _cache.has(key):
		var s: AudioStreamWAV = load(DIR % sound)
		if loop:
			s = s.duplicate()
			s.loop_mode = AudioStreamWAV.LOOP_FORWARD
			s.loop_end = int(s.get_length() * s.mix_rate)
		_cache[key] = s
	return _cache[key]

func play(sound: String, volume_db := 0.0, pitch := 1.0) -> void:
	var p := _flat[_i]
	_i = (_i + 1) % _flat.size()
	p.stream = stream(sound); p.volume_db = volume_db; p.pitch_scale = pitch
	p.play()

func play_at(sound: String, at: Vector3, volume_db := 0.0, pitch := 1.0) -> void:
	var p := _spatial[_j]
	_j = (_j + 1) % _spatial.size()
	p.global_position = at
	p.stream = stream(sound); p.volume_db = volume_db; p.pitch_scale = pitch
	p.play()
