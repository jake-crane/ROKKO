extends SceneTree
## Screenshots of the home world from fixed viewpoints.
##   godot --path . --script res://tests/shots.gd -- [view ...]
## Images go to tests/out. "chase:x,y,z,yaw" uses the real player camera at that spot;
## "look:x,y,z,x,y,z" looks from the first point to the second.

const VIEWS := {
	"overview": [Vector3(46, 40, 70), Vector3(0, 4, -14), 60.0],
	"approach": [Vector3(5, 4.2, 30), Vector3(0, 7, -20), 66.0],
	"plaza": [Vector3(-9, 3.2, 15), Vector3(3, 5.5, -16), 66.0],
	"nave": [Vector3(0, 5.6, -32.5), Vector3(0, 7.5, -60), 70.0],
	"tower": [Vector3(-40, 14, -12), Vector3(-19, 16, -33), 66.0],
	"tower_top": [Vector3(-27, 28.6, -26), Vector3(6, 14, -40), 66.0],
	"crypt": [Vector3(-29, 4.5, 2), Vector3(-42, 3, -5), 62.0],
	"graves": [Vector3(-12, 4.0, 42), Vector3(18, 2.5, 38), 62.0],
	"west_portal": [Vector3(-24, 4, 24), Vector3(-37, 3.6, 26.5), 62.0],
	"east": [Vector3(52, 7, -4), Vector3(92, 6, -11), 62.0],
}

func _initialize() -> void: run()

func act(what: String, p) -> void:
	var gs := root.get_node("GameState")
	match what:
		"front":
			p.teleport(Transform3D(Basis(Vector3.UP, 2.6), Vector3(3.4, 0.4, 14))); p.cam.yaw = -0.15; p.cam.pitch = -0.08; p.cam.distance = 3.4
			for i in 110: await process_frame
			p.cam.distance = 7.2
		"run":
			p.teleport(Transform3D(Basis(Vector3.UP, 0.3), Vector3(1, 0.6, 26))); Input.action_press("move_forward"); p.cam.yaw = 0.9
			for i in 45: await process_frame
		"charge":
			p.teleport(Transform3D(Basis(Vector3.UP, 1.6), Vector3(-20, 1.5, -3))); p.cam.yaw = 0.7; await create_timer(0.5).timeout
			Input.action_press("charge"); 
			for i in 22: await process_frame
		"glide":
			p.teleport(Transform3D(Basis(Vector3.UP, -2.2), Vector3(-6, 24, -22))); Input.action_press("move_forward")
			for i in 16: await process_frame
			Input.action_press("jump")
			for i in 80: await process_frame
		"dive":
			p.teleport(Transform3D(Basis(Vector3.UP, -2.2), Vector3(-6, 34, -22))); Input.action_press("move_forward")
			for i in 10: await process_frame
			Input.action_press("jump")
			for i in 40: await process_frame
			Input.action_release("move_forward"); Input.action_press("charge"); p.cam.yaw += 1.35; p.cam._idle = -9.0; p.cam.distance = 3.0
			for i in 45: await process_frame
			p.cam.distance = 7.2
		"altar":
			for n in current_scene.find_children("Rune_*", "Area3D", true, false): gs.collect(n.id)
			p.teleport(Transform3D(Basis(), Vector3(0, 0.6, 12))); Input.action_press("move_forward")
			for i in 80: await process_frame
			Input.action_release("move_forward")
			for i in 60: await process_frame
		"title":
			p.teleport(current_scene.get_node("Start").global_transform); root.get_node("Hud").show_title()
			for i in 210: await process_frame
		"soon":
			gs.level_name = "Ember Catacombs"; gs.level_tint = Color(1.0, 0.42, 0.10); gs.travelling = false
			change_scene_to_file("res://scenes/coming_soon.tscn"); await scene_changed
			for i in 100: await process_frame

func run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty(): args = PackedStringArray(VIEWS.keys())
	DirAccess.make_dir_recursive_absolute("res://tests/out")
	await process_frame
	var hud := root.get_node("Hud"); hud.set_meta("no_autopause", true)
	root.get_node("GameState").intro_seen = true
	change_scene_to_file("res://scenes/home_world.tscn")
	await scene_changed
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var player = current_scene.get_node("Player")
	var cam := Camera3D.new(); cam.far = 400; current_scene.add_child(cam)
	cam.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	hud.set_paused(false); Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	for i in 60: await process_frame
	for v in args:
		if v.begins_with("chase:"):
			var n := v.trim_prefix("chase:").split_floats(",")
			player.get_node("CameraRig/Arm/Camera").make_current()
			player.teleport(Transform3D(Basis(Vector3.UP, deg_to_rad(n[3])), Vector3(n[0], n[1], n[2])))
			v = "chase_%d_%d" % [n[0], n[2]]
		elif v.begins_with("look:"):      # look:from x,y,z,to x,y,z
			var n := v.trim_prefix("look:").split_floats(",")
			cam.look_at_from_position(Vector3(n[0], n[1], n[2]), Vector3(n[3], n[4], n[5])); cam.fov = 50; cam.make_current()
			v = "look_%d_%d" % [n[3], n[5]]
		elif v.begins_with("do:"):
			v = v.trim_prefix("do:")
			player.get_node("CameraRig/Arm/Camera").make_current()
			await act(v, player)
			root.get_texture().get_image().save_png("res://tests/out/%s.png" % v)
			for a in ["move_forward", "jump", "charge"]: Input.action_release(a)
			print("action ", v, "")
			continue
		else:
			var d: Array = VIEWS[v]
			cam.look_at_from_position(d[0], d[1]); cam.fov = d[2]; cam.make_current()
		for i in 70: await process_frame
		var t0 := Time.get_ticks_usec(); var gpu := 0.0
		RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
		for i in 20:
			await process_frame
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(root.get_viewport_rid())
		print("%-14s gpu %.1f ms  frame %.1f ms  draws %d  tris %dk" % [v, gpu / 20, (Time.get_ticks_usec() - t0) / 20000.0, Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1000])
		root.get_texture().get_image().save_png("res://tests/out/%s.png" % v)
	quit()
