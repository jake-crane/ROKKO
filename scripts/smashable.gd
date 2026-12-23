class_name Smashable
extends StaticBody3D
## Breaks apart when ROKKO charges into it or pounds next to it.

@export var chunks := 9
@export var size := Vector3(0.7, 1.0, 0.7)
@export var chunk_scale := 0.7

const DEBRIS := preload("res://assets/models/debris.glb")
var _broken := false

func smash(dir: Vector3) -> void:
	if _broken:
		return
	_broken = true
	Sfx.play_at("smash", global_position, 2.0, randf_range(0.9, 1.1))
	var source := DEBRIS.instantiate()
	var meshes: Array[Node] = source.find_children("*", "MeshInstance3D", true, false)
	for i in chunks:
		var b := RigidBody3D.new()
		b.collision_layer = 0; b.collision_mask = 1; b.mass = 2.0
		var mi := MeshInstance3D.new()
		mi.mesh = meshes[i % meshes.size()].mesh
		var s := chunk_scale * randf_range(0.7, 1.25)
		mi.scale = Vector3.ONE * s
		var cs := CollisionShape3D.new()
		var sh := SphereShape3D.new(); sh.radius = 0.2 * s
		cs.shape = sh
		b.add_child(mi); b.add_child(cs)
		get_parent().add_child(b)
		var local := Vector3(randf_range(-0.5, 0.5), randf_range(0.1, 1.0), randf_range(-0.5, 0.5)) * size
		b.global_position = global_transform * local
		b.linear_velocity = dir * randf_range(3, 8) + Vector3(randf_range(-2, 2), randf_range(2, 6), randf_range(-2, 2))
		b.angular_velocity = Vector3(randf_range(-9, 9), randf_range(-9, 9), randf_range(-9, 9))
		var t := b.create_tween()
		t.tween_interval(randf_range(1.8, 3.0))
		t.tween_property(mi, "scale", Vector3.ONE * 0.01, 0.5)
		t.tween_callback(b.queue_free)
	source.free()
	queue_free()
