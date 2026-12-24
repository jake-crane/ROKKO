@tool
extends EditorScenePostImport
## Swaps Blender's placeholder materials for the ones in res://materials (matched by name)
## and marks the looping animation clips.

const LOOPING := ["idle", "walk", "run", "charge", "fall", "glide", "dive"]

func _post_import(scene: Node) -> Object:
	_visit(scene)
	return scene

func _visit(n: Node) -> void:
	if n is MeshInstance3D and n.mesh:
		for i in n.mesh.get_surface_count():
			var mat: Material = n.mesh.surface_get_material(i)
			var path := "res://materials/%s.tres" % (mat.resource_name if mat else "")
			if ResourceLoader.exists(path):
				n.mesh.surface_set_material(i, load(path))
			else:
				push_warning("No material for '%s' in %s" % [path, get_source_file()])
	if n is AnimationPlayer:
		for a in n.get_animation_list():
			if a in LOOPING:
				n.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	for c in n.get_children():
		_visit(c)
