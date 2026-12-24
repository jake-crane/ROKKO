extends SceneTree
## Generates the prefabs and the home world from the kit in assets/models.
##   godot --path . --script res://tools/godot/build_scenes.gd
## The saved .tscn files are ordinary scenes and can be edited by hand; running this
## again overwrites them, so stop using it once you start hand-placing things.

const M := "res://assets/models/%s.glb"
const GREEN := Color(0.16, 1.0, 0.5)
const SIZE := 200          # terrain width in metres, one sample per metre
const CZ := -8.0           # island centre
var rng := RandomNumberGenerator.new()
var noise := FastNoiseLite.new()
var heights := PackedFloat32Array()
var world: Node3D
var cache := {}

func _initialize() -> void:
	rng.seed = 616
	noise.seed = 5
	noise.frequency = 0.02
	noise.fractal_octaves = 4
	DirAccess.make_dir_recursive_absolute("res://assets/generated")
	build_player()
	build_rune()
	build_portal()
	build_coming_soon()
	build_home()
	quit()

# ------------------------------------------------------------------ helpers
func own(n: Node, r: Node) -> void:
	for c in n.get_children():
		if c.owner == null:
			c.owner = r
		if c.scene_file_path == "":
			own(c, r)

func save(r: Node, path: String) -> void:
	own(r, r)
	var ps := PackedScene.new()
	var e := ps.pack(r)
	if e == OK:
		e = ResourceSaver.save(ps, path)
	print("scene ", path, ": ", error_string(e))
	r.free()

func add(parent: Node, n: Node, name := "") -> Node:
	if name != "": n.name = name
	parent.add_child(n, true)
	return n

func scene(path: String) -> Node3D:
	if not cache.has(path): cache[path] = load(path)
	return cache[path].instantiate()

func piece(model: String, pos: Vector3, yaw := 0.0, scl := 1.0, parent: Node = null, tilt := Vector2.ZERO) -> Node3D:
	var n := scene(M % model)
	n.name = model
	n.transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(tilt.x), deg_to_rad(yaw), deg_to_rad(tilt.y))).scaled(Vector3.ONE * scl), pos)
	(parent if parent else world).add_child(n, true)
	return n

func shape(s: Shape3D, pos := Vector3.ZERO, rot := Vector3.ZERO) -> CollisionShape3D:
	var c := CollisionShape3D.new()
	c.shape = s; c.position = pos; c.rotation = rot
	return c

func box(x: float, y: float, z: float) -> BoxShape3D:
	var b := BoxShape3D.new(); b.size = Vector3(x, y, z); return b

func cyl(r: float, h: float) -> CylinderShape3D:
	var c := CylinderShape3D.new(); c.radius = r; c.height = h; return c

func sphere(r: float) -> SphereShape3D:
	var s := SphereShape3D.new(); s.radius = r; return s

func area(parent: Node, name: String, s: Shape3D, pos: Vector3) -> Area3D:
	var a := Area3D.new()
	a.collision_layer = 8; a.collision_mask = 2; a.monitorable = false
	add(parent, a, name); a.position = pos
	a.add_child(shape(s))
	return a

func omni(parent: Node, name: String, pos: Vector3, color: Color, energy: float, range_m: float, fog := 1.0, shadow := false) -> OmniLight3D:
	var l := OmniLight3D.new()
	add(parent, l, name)
	l.position = pos; l.light_color = color; l.light_energy = energy; l.omni_range = range_m
	l.light_volumetric_fog_energy = fog; l.shadow_enabled = shadow; l.omni_attenuation = 1.3
	l.distance_fade_enabled = true; l.distance_fade_begin = 55.0; l.distance_fade_length = 15.0
	return l

func glow_dot(size: float) -> QuadMesh:
	var q := QuadMesh.new(); q.size = Vector2(size, size)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	var g := Gradient.new(); g.set_color(0, Color.WHITE); g.set_color(1, Color(1, 1, 1, 0))
	var t := GradientTexture2D.new(); t.gradient = g; t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5); t.fill_to = Vector2(0.5, 0.0); t.width = 32; t.height = 32
	m.albedo_texture = t
	q.material = m
	return q

func particles(parent: Node, name: String, amount: int, life: float, mesh: Mesh, setup: Callable) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	add(parent, p, name)
	p.amount = amount; p.lifetime = life; p.draw_pass_1 = mesh
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := ParticleProcessMaterial.new()
	m.gravity = Vector3.ZERO
	var fade := Gradient.new()
	fade.offsets = PackedFloat32Array([0.0, 0.2, 0.7, 1.0])
	fade.colors = PackedColorArray([Color(1, 1, 1, 0), Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	var gt := GradientTexture1D.new(); gt.gradient = fade
	m.color_ramp = gt
	p.process_material = m
	p.fixed_fps = 0
	setup.call(p, m)
	return p

# ------------------------------------------------------------------ prefabs
func build_player() -> void:
	var p := CharacterBody3D.new()
	p.name = "Player"
	p.set_script(load("res://scripts/player.gd"))
	p.collision_layer = 2; p.collision_mask = 1 | 4
	p.floor_snap_length = 0.45; p.floor_max_angle = deg_to_rad(52); p.floor_constant_speed = true
	var cap := CapsuleShape3D.new(); cap.radius = 0.42; cap.height = 1.1
	add(p, shape(cap, Vector3(0, 0.55, 0)), "Collision")
	var vis: Node3D = add(p, Node3D.new(), "Visual")
	var pivot: Node3D = scene(M % "rokko")
	add(vis, pivot, "Model")
	pivot.rotation.y = PI       # the model faces +Z, the game treats -Z as forward
	for s in [-1, 1]:
		particles(vis, "TrailL" if s < 0 else "TrailR", 110, 0.5, glow_dot(0.10), func(g: GPUParticles3D, m: ParticleProcessMaterial) -> void:
			g.position = Vector3(1.05 * s, 1.0, 0.25); g.emitting = false
			m.color = Color(0.25, 0.62, 0.48, 0.35); m.initial_velocity_max = 0.2; m.scale_min = 0.5)
	particles(p, "Dust", 18, 0.7, glow_dot(0.7), func(g: GPUParticles3D, m: ParticleProcessMaterial) -> void:
		g.emitting = false; g.one_shot = true; g.explosiveness = 0.95; g.position.y = 0.1
		m.direction = Vector3(0, 0.25, 0); m.spread = 90; m.flatness = 0.8
		m.initial_velocity_min = 1.0; m.initial_velocity_max = 2.6; m.damping_min = 3; m.damping_max = 4
		m.color = Color(0.20, 0.23, 0.27, 0.28))
	var ring := MeshInstance3D.new()
	var tm := CylinderMesh.new(); tm.top_radius = 1.0; tm.bottom_radius = 1.0; tm.height = 0.35; tm.cap_top = false; tm.cap_bottom = false
	tm.material = load("res://materials/beam.tres")
	ring.mesh = tm; ring.visible = false; ring.top_level = true
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.set_instance_shader_parameter("band", 1.0)
	add(p, ring, "ShockRing")
	# A soft fill so ROKKO never disappears into the dark.
	var l := omni(p, "Fill", Vector3(0, 2.4, 0.6), Color(0.62, 0.78, 1.0), 0.8, 6.0, 0.0)
	l.light_specular = 0.2
	add(p, AudioStreamPlayer.new(), "GlideAudio")
	var rig := Node3D.new()
	rig.set_script(load("res://scripts/camera_rig.gd"))
	rig.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	add(p, rig, "CameraRig")
	var arm := SpringArm3D.new()
	arm.shape = sphere(0.28); arm.collision_mask = 1 | 16; arm.spring_length = 7.2; arm.margin = 0.05
	add(rig, arm, "Arm")
	var cam := Camera3D.new(); cam.current = true; cam.fov = 66; cam.near = 0.08; cam.far = 400
	add(arm, cam, "Camera")
	save(p, "res://scenes/player.tscn")

func build_rune() -> void:
	var a := Area3D.new()
	a.name = "Rune"
	a.set_script(load("res://scripts/rune.gd"))
	a.collision_layer = 8; a.collision_mask = 2
	add(a, shape(sphere(0.95), Vector3(0, 0.1, 0)), "Collision")
	var spin: Node3D = add(a, Node3D.new(), "Spin")
	var m := piece("rune", Vector3.ZERO, 0, 1.15, spin)
	m.rotation.x = deg_to_rad(8)
	omni(a, "Light", Vector3(0, 0.3, 0), GREEN, 1.7, 6.0, 2.0)
	particles(a, "Motes", 14, 1.8, glow_dot(0.10), func(_g: GPUParticles3D, pm: ParticleProcessMaterial) -> void:
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE; pm.emission_sphere_radius = 0.6
		pm.direction = Vector3.UP; pm.spread = 25; pm.initial_velocity_min = 0.3; pm.initial_velocity_max = 0.9
		pm.color = Color(0.4, 2.6, 1.3))
	particles(a, "Burst", 40, 0.9, glow_dot(0.16), func(g: GPUParticles3D, pm: ParticleProcessMaterial) -> void:
		g.emitting = false; g.one_shot = true; g.explosiveness = 1.0
		pm.spread = 180; pm.initial_velocity_min = 2; pm.initial_velocity_max = 6; pm.damping_min = 5; pm.damping_max = 7
		pm.color = Color(0.5, 3.2, 1.6))
	save(a, "res://scenes/rune.tscn")

func build_portal() -> void:
	var p := Node3D.new()
	p.name = "Portal"
	p.set_script(load("res://scripts/portal.gd"))
	p.add_to_group("portals", true)
	piece("portal", Vector3.ZERO, 0, 1.0, p)
	omni(p, "Light", Vector3(0, 2.4, 1.4), GREEN, 3.4, 13.0, 2.2)
	particles(p, "Motes", 36, 2.6, glow_dot(0.12), func(g: GPUParticles3D, m: ParticleProcessMaterial) -> void:
		g.position = Vector3(0, 2.3, 0.2)
		m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; m.emission_box_extents = Vector3(1.6, 2.1, 0.1)
		m.direction = Vector3(0, 0.3, 1); m.spread = 30; m.initial_velocity_min = 0.3; m.initial_velocity_max = 1.3
		m.color = Color(0.5, 3.0, 1.5))
	var hum := AudioStreamPlayer3D.new()
	hum.unit_size = 4.0; hum.max_distance = 26.0; hum.volume_db = -5.0; hum.position.y = 2.0
	add(p, hum, "Hum")
	area(p, "Enter", box(3.0, 4.0, 0.5), Vector3(0, 2.0, 0.0))
	area(p, "Near", sphere(7.5), Vector3(0, 1, 3.0))
	# only the camera collides with this, so it never ends up behind the portal
	var cb := StaticBody3D.new(); cb.collision_layer = 16; cb.collision_mask = 0
	cb.add_child(shape(box(4.6, 6.0, 0.2), Vector3(0, 3, 0.35))); add(p, cb, "CameraBlocker")
	var e := Marker3D.new(); e.position = Vector3(0, 0.6, 5.8)
	add(p, e, "Exit")
	save(p, "res://scenes/portal.tscn")

func environment(r: Node, energy := 1.0) -> void:
	var env := Environment.new()
	var sky := Sky.new(); sky.sky_material = load("res://materials/sky.tres"); sky.radiance_size = Sky.RADIANCE_SIZE_128
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.background_mode = Environment.BG_SKY; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.36, 0.50, 0.74); env.ambient_light_energy = 0.50 * energy
	env.ambient_light_sky_contribution = 0.3
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.3
	env.ssao_enabled = true; env.ssao_radius = 1.4; env.ssao_intensity = 2.2
	env.ssil_enabled = true; env.ssil_intensity = 0.8
	env.ssr_enabled = true; env.ssr_max_steps = 32
	env.sdfgi_enabled = true; env.sdfgi_cascades = 4; env.sdfgi_min_cell_size = 0.4; env.sdfgi_energy = 1.7; env.sdfgi_use_occlusion = true
	env.sdfgi_bounce_feedback = 0.4; env.sdfgi_read_sky_light = true
	env.glow_enabled = true; env.glow_intensity = 0.55; env.glow_bloom = 0.04; env.glow_hdr_threshold = 1.1
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE
	env.fog_enabled = true; env.fog_light_color = Color(0.055, 0.095, 0.135); env.fog_light_energy = 0.75
	env.fog_density = 0.0028; env.fog_sky_affect = 0.0; env.fog_aerial_perspective = 0.3
	env.fog_height = -7.0; env.fog_height_density = 0.11
	env.volumetric_fog_enabled = true; env.volumetric_fog_density = 0.0055
	env.volumetric_fog_albedo = Color(0.62, 0.74, 0.86); env.volumetric_fog_emission = Color(0.05, 0.09, 0.13); env.volumetric_fog_emission_energy = 0.12
	env.volumetric_fog_length = 90.0; env.volumetric_fog_anisotropy = 0.35; env.volumetric_fog_ambient_inject = 0.12
	env.adjustment_enabled = true; env.adjustment_contrast = 1.14; env.adjustment_saturation = 1.08
	var we := WorldEnvironment.new(); we.environment = env
	add(r, we, "WorldEnvironment")
	var moon := DirectionalLight3D.new()
	moon.light_color = Color(0.66, 0.79, 1.0); moon.light_energy = 1.35 * energy
	moon.shadow_enabled = true; moon.directional_shadow_max_distance = 110.0; moon.shadow_blur = 1.4; moon.light_angular_distance = 0.6
	moon.directional_shadow_blend_splits = true; moon.light_volumetric_fog_energy = 1.25
	add(r, moon, "Moonlight")
	var d := Vector3(0.45, 0.42, -0.8).normalized()    # same direction as the moon in the sky shader
	moon.transform.basis = Basis.looking_at(-d)

	# Weak counter-light so faces turned away from the moon keep their shape.
	var fill := DirectionalLight3D.new()
	fill.light_color = Color(0.40, 0.55, 0.72); fill.light_energy = 0.48 * energy; fill.light_specular = 0.1
	fill.light_volumetric_fog_energy = 0.0; fill.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
	add(r, fill, "FillLight")
	fill.transform.basis = Basis.looking_at(Vector3(0.35, -0.5, -0.8))

func ambience(r: Node) -> void:
	var a := AudioStreamPlayer.new(); a.volume_db = -9.0
	add(r, a, "Ambience")

func build_coming_soon() -> void:
	var r := Node3D.new(); r.name = "ComingSoon"; world = r
	r.set_script(load("res://scripts/coming_soon.gd"))
	environment(r, 1.1); ambience(r)
	piece("isle", Vector3(0, 0, 0))
	var p := scene("res://scenes/portal.tscn")
	p.transform = Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0.1, 7.5))
	p.destination = "res://scenes/home_world.tscn"; p.level_name = "Return home"; p.id = &"home"
	add(r, p, "Portal")
	piece("statue_shield", Vector3(-6, -0.1, -3.5), 35); piece("statue_roar", Vector3(6.2, -0.1, -2.5), -40)
	piece("pillar_broken", Vector3(-4.5, -0.1, 3), 20); piece("tree_c", Vector3(5.5, 0, 4), 80)
	var l := Label3D.new(); l.text = "Coming soon"; l.font_size = 170; l.outline_size = 34; l.pixel_size = 0.006
	l.position = Vector3(0, 2.5, -8.5); l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add(r, l, "Sign")
	omni(r, "SignLight", Vector3(0, 3, -4), Color(0.6, 0.8, 1), 2.0, 12.0)
	var s := Marker3D.new(); s.position = Vector3(0, 0.6, 0.4); add(r, s, "Start")
	add(r, scene("res://scenes/player.tscn"), "Player")
	save(r, "res://scenes/coming_soon.tscn")

# ------------------------------------------------------------------ terrain
func n2(x: float, z: float) -> float: return noise.get_noise_2d(x, z)
func gauss(x: float, z: float, cx: float, cz: float, s: float) -> float: return exp(-((x - cx) ** 2 + (z - cz) ** 2) / (2 * s * s))
func rect_mask(x: float, z: float, x0: float, x1: float, z0: float, z1: float, soft: float) -> float:
	var d := maxf(maxf(x0 - x, x - x1), maxf(z0 - z, z - z1))
	return 1.0 - smoothstep(-soft, 0.0, d)

const PATHS := [
	[Vector2(0, 56), Vector2(-2, 44), Vector2(3, 32), Vector2(0, 20), Vector2(0, 0), Vector2(0, -21)],
	[Vector2(0, 0), Vector2(-14, 3), Vector2(-26, -4), Vector2(-36, -4)],
	[Vector2(-2, 12), Vector2(-14, 18), Vector2(-26, 22), Vector2(-33, 25)],
	[Vector2(0, 0), Vector2(16, 0), Vector2(32, -7), Vector2(46, -10), Vector2(58, -11)],
	[Vector2(3, 32), Vector2(10, 38), Vector2(17, 38)],
]

func path_dist(x: float, z: float) -> float:
	var p := Vector2(x, z); var d := 1e9
	for path in PATHS:
		for i in path.size() - 1:
			d = minf(d, p.distance_to(Geometry2D.get_closest_point_to_segment(p, path[i], path[i + 1])))
	return d

func edge_dist(x: float, z: float) -> float:
	# > 0 outside the island
	var q := Vector2(x / 60.0, (z - CZ) / 74.0)
	return (q.length() - 1.0) * 64.0 + 5.0 * n2(x * 1.6 + 200, z * 1.6)

func height_raw(x: float, z: float) -> float:
	var h := 1.1 + 4.2 * n2(x, z) + 0.5 * n2(x * 4, z * 4)
	h += 5.0 * gauss(x, z, -52, 6, 11) + 5.5 * gauss(x, z, -50, -18, 10) + 4.0 * gauss(x, z, 44, 24, 11) + 3.0 * gauss(x, z, -20, 48, 9) + 3.0 * gauss(x, z, 40, -34, 10)
	var pd := path_dist(x, z)
	h = lerpf(h, h * 0.35 + 0.25, 1.0 - smoothstep(2.0, 8.0, pd))
	h = lerpf(h, 0.0, 1.0 - smoothstep(15.0, 23.0, Vector2(x, z).length()))
	h = lerpf(h, 0.0, rect_mask(x, z, -9, 9, -30, -8, 4.0))
	h = lerpf(h, 0.6, 1.0 - smoothstep(6.0, 11.0, Vector2(x, z).distance_to(Vector2(0, 54))))
	h = lerpf(h, 1.6, 1.0 - smoothstep(8.5, 13.0, Vector2(x, z).distance_to(Vector2(-44, -4))))   # crypt
	h = lerpf(h, 1.2, 1.0 - smoothstep(5.0, 10.0, Vector2(x, z).distance_to(Vector2(-35, 26))))    # west portal
	h = lerpf(h, 0.8, 1.0 - smoothstep(6.5, 11.0, Vector2(x, z).distance_to(Vector2(20, 40))))    # mausoleum
	h = lerpf(h, 2.0, 1.0 - smoothstep(5.0, 11.0, Vector2(x, z).distance_to(Vector2(56, -11))))   # east lookout
	# cathedral terrace with a steep rocky face
	h = lerpf(h, 3.0, rect_mask(x, z, -31, 31, -76, -25.0, 1.6))
	# ...which reaches forward on both sides of the stairs
	h = lerpf(h, 3.0, rect_mask(absf(x), z, 5.2, 31, -76, -19.0, 1.6))
	var e := edge_dist(x, z)
	if e > -2.0:
		h -= 60.0 * smoothstep(-2.0, 26.0, e) + 7.0 * smoothstep(-1.5, 3.0, e)
	return h

func ground(x: float, z: float) -> float:
	var fx := clampf(x + SIZE / 2.0, 0, SIZE - 0.001); var fz := clampf(z - CZ + SIZE / 2.0, 0, SIZE - 0.001)
	var i := int(fx); var j := int(fz); var w := SIZE + 1
	var a := lerpf(heights[j * w + i], heights[j * w + i + 1], fx - i)
	var b := lerpf(heights[(j + 1) * w + i], heights[(j + 1) * w + i + 1], fx - i)
	return lerpf(a, b, fz - j)

func at(x: float, z: float, dy := 0.0) -> Vector3: return Vector3(x, ground(x, z) + dy, z)

func paving(x: float, z: float) -> float:
	var v := 1.0 - smoothstep(1.2, 3.4, path_dist(x, z))
	v = maxf(v, 1.0 - smoothstep(11.5, 14.5, Vector2(x, z).length()))
	v = maxf(v, rect_mask(x, z, -12, 12, -68, -26, 1.5))
	v = maxf(v, 0.85 * (1.0 - smoothstep(4.0, 7.0, Vector2(x, z).distance_to(Vector2(-35, 26)))))
	return v

func build_terrain() -> void:
	var w := SIZE + 1
	heights.resize(w * w)
	for j in w:
		for i in w:
			heights[j * w + i] = height_raw(i - SIZE / 2.0, j - SIZE / 2.0 + CZ)
	var body := StaticBody3D.new(); body.collision_layer = 1; body.collision_mask = 0
	add(world, body, "Terrain")
	var hs := HeightMapShape3D.new(); hs.map_width = w; hs.map_depth = w; hs.map_data = heights
	ResourceSaver.save(hs, "res://assets/generated/terrain_shape.res"); hs.take_over_path("res://assets/generated/terrain_shape.res")
	add(body, shape(hs, Vector3(0, 0, CZ)), "Shape")
	var step := 50
	for cj in range(0, SIZE, step):
		for ci in range(0, SIZE, step):
			var v := PackedVector3Array(); var nr := PackedVector3Array(); var col := PackedColorArray(); var idx := PackedInt32Array()
			var top := -1e9
			for j in step + 1:
				for i in step + 1:
					var gi := ci + i; var gj := cj + j
					var x := gi - SIZE / 2.0; var z := gj - SIZE / 2.0 + CZ
					var y := heights[gj * w + gi]
					top = maxf(top, y)
					var hx := heights[gj * w + mini(gi + 1, SIZE)] - heights[gj * w + maxi(gi - 1, 0)]
					var hz := heights[mini(gj + 1, SIZE) * w + gi] - heights[maxi(gj - 1, 0) * w + gi]
					v.append(Vector3(x, y, z)); nr.append(Vector3(-hx, 2.0, -hz).normalized())
					col.append(Color(paving(x, z), 1.0, 0.0))
			if top < -45.0: continue
			for j in step:
				for i in step:
					var a := j * (step + 1) + i
					idx.append_array([a, a + 1, a + step + 1, a + 1, a + step + 2, a + step + 1])
			var arr := []; arr.resize(Mesh.ARRAY_MAX)
			arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_NORMAL] = nr; arr[Mesh.ARRAY_COLOR] = col; arr[Mesh.ARRAY_INDEX] = idx
			var mesh := ArrayMesh.new(); mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
			mesh.surface_set_material(0, load("res://materials/terrain.tres"))
			var path := "res://assets/generated/terrain_%d_%d.res" % [ci / step, cj / step]
			ResourceSaver.save(mesh, path, ResourceSaver.FLAG_COMPRESS); mesh.take_over_path(path)
			var mi := MeshInstance3D.new(); mi.mesh = mesh
			add(body, mi, "Chunk")

func tuft_mesh() -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var r := RandomNumberGenerator.new(); r.seed = 3
	for b in 9:
		var a := r.randf() * TAU; var o := Vector3(cos(a), 0, sin(a)) * r.randf() * 0.20
		var side := Vector3(cos(a + 1.3), 0, sin(a + 1.3)) * r.randf_range(0.012, 0.022)
		var lean := Vector3(cos(a), 0, sin(a)) * r.randf_range(0.05, 0.24); var h := r.randf_range(0.24, 0.62)
		var pts := []
		for k in 4:
			var t := k / 3.0
			pts.append([o + lean * t * t + Vector3.UP * h * t, side * (1.0 - t * 0.92), 1.0 - t])
		for k in 3:
			var p: Array = pts[k]; var q: Array = pts[k + 1]
			for c in [[p, -1], [p, 1], [q, 1], [p, -1], [q, 1], [q, -1]]:
				st.set_uv(Vector2(c[1] * 0.5 + 0.5, c[0][2])); st.set_normal(Vector3.UP); st.add_vertex(c[0][0] + c[0][1] * c[1])
	var m := st.commit(); m.surface_set_material(0, load("res://materials/grass.tres"))
	ResourceSaver.save(m, "res://assets/generated/tuft.res"); m.take_over_path("res://assets/generated/tuft.res")
	return m

func build_grass() -> void:
	var mesh := tuft_mesh(); var cells := {}
	for i in 26000:
		var x := rng.randf_range(-62, 62); var z := rng.randf_range(-84, 68)
		var y := ground(x, z)
		if edge_dist(x, z) > -2.0 or paving(x, z) > 0.32: continue
		if absf(ground(x + 0.6, z) - ground(x - 0.6, z)) > 0.9 or absf(ground(x, z + 0.6) - ground(x, z - 0.6)) > 0.9: continue
		if noise.get_noise_2d(x * 3.2 + 90, z * 3.2) < rng.randf_range(-0.34, 0.12): continue
		if absf(x) < 13 and z < -26 and z > -68: continue
		if (absf(absf(x) - 21) < 5 and absf(z + 33) < 5): continue
		if Vector2(x, z).distance_to(Vector2(-46, -4)) < 5.0: continue
		var key := Vector2i(floori(x / 24.0), floori(z / 24.0))
		if not cells.has(key): cells[key] = []
		var s := rng.randf_range(0.7, 1.5)
		cells[key].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(0.8, 1.35), s)), Vector3(x, y - 0.03, z)))
	var g: Node3D = add(world, Node3D.new(), "Grass"); var total := 0
	for key in cells:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh
		mm.instance_count = cells[key].size(); total += cells[key].size()
		var c := Vector3(key.x * 24.0 + 12, 0, key.y * 24.0 + 12)
		for i in cells[key].size():
			var t: Transform3D = cells[key][i]; t.origin -= c; mm.set_instance_transform(i, t)
		var path := "res://assets/generated/grass_%d_%d.res" % [key.x + 4, key.y + 4]
		ResourceSaver.save(mm, path, ResourceSaver.FLAG_COMPRESS); mm.take_over_path(path)
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.position = c
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visibility_range_end = 58.0; mi.visibility_range_end_margin = 8.0; mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add(g, mi, "Cell")
	print("grass tufts: ", total)

# ------------------------------------------------------------------ home world
func group(name: String) -> Node3D: return add(world, Node3D.new(), name)

func rune(parent: Node, id: String, pos: Vector3) -> void:
	var r := scene("res://scenes/rune.tscn"); r.position = pos
	add(parent, r, "Rune_" + id); r.id = StringName(id)

func portal(parent: Node, id: String, title: String, tint: Color, pos: Vector3, yaw: float) -> void:
	var p := scene("res://scenes/portal.tscn")
	p.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(yaw)), pos)
	add(parent, p, "Portal_" + id); p.id = StringName(id); p.level_name = title; p.tint = tint

func lantern(parent: Node, x: float, z: float, yaw: float) -> void:
	var n := piece("lantern", at(x, z), yaw, 1.0, parent)
	var holder: Node3D = add(parent, Node3D.new(), "LanternLight"); holder.transform = n.transform
	var l := omni(holder, "Light", Vector3(0, 2.55, 0.66), Color(1.0, 0.56, 0.22), 2.6, 9.5, 1.6)
	l.set_script(load("res://scripts/flicker.gd"))
	var b := StaticBody3D.new(); b.add_child(shape(cyl(0.12, 3.0), Vector3(0, 1.5, 0))); add(holder, b, "Body")

func tree(parent: Node, kind: String, x: float, z: float, yaw: float, s := 1.0) -> void:
	var n := piece("tree_" + kind, at(x, z, -0.1), yaw, s, parent)
	var b := StaticBody3D.new(); b.position = n.position; b.add_child(shape(cyl(0.38 * s, 4.0), Vector3(0, 2, 0))); add(parent, b, "TreeBody")

func urn(parent: Node, pos: Vector3, s := 1.0) -> void:
	var b := StaticBody3D.new(); b.set_script(load("res://scripts/smashable.gd"))
	b.collision_layer = 4; b.collision_mask = 0; b.position = pos; b.rotation.y = rng.randf() * TAU
	add(parent, b, "Urn")
	piece("urn", Vector3.ZERO, 0, s, b)
	b.add_child(shape(cyl(0.42 * s, 1.14 * s), Vector3(0, 0.57 * s, 0)))

func statue(parent: Node, kind: String, x: float, z: float, yaw: float, plinth := true, y := INF) -> void:
	var p := at(x, z) if y == INF else Vector3(x, y, z)
	if plinth:
		piece("pedestal", p - Vector3(0, 0.1, 0), yaw, 1.0, parent); p.y += 1.33
	piece("statue_" + kind, p, yaw, 1.0, parent)

func fence_line(parent: Node, a: Vector2, b: Vector2) -> void:
	var d := b - a; var n := int(round(d.length() / 4.0)); var yaw := rad_to_deg(atan2(-d.y, d.x))
	for i in n:
		if rng.randf() < 0.12: continue        # gaps where the iron has rusted away
		var c := a + d * (i + 0.5) / n
		var y0 := ground(c.x - d.normalized().x * 2, c.y - d.normalized().y * 2); var y1 := ground(c.x + d.normalized().x * 2, c.y + d.normalized().y * 2)
		var tilt := rad_to_deg(atan2(y1 - y0, 4.0))
		var f := piece("fence", Vector3(c.x, (y0 + y1) / 2, c.y), yaw, 1.0, parent, Vector2(rng.randf_range(-5, 5), tilt))
		var s := StaticBody3D.new(); s.transform = f.transform; s.add_child(shape(box(4, 2.0, 0.12), Vector3(0, 1, 0))); add(parent, s, "FenceBody")

func build_home() -> void:
	world = Node3D.new(); world.name = "HomeWorld"
	world.set_script(load("res://scripts/home_world.gd"))
	environment(world); ambience(world)
	build_terrain(); build_grass()

	# --- plaza and spell altar
	var g := group("Altar")
	g.set_script(load("res://scripts/altar.gd"))
	piece("altar", Vector3.ZERO, 0, 1, g)
	for i in 8:
		var a := (i + 0.5) * TAU / 8.0
		piece("monolith", Vector3(sin(a) * 9.4, -0.05, cos(a) * 9.4), rad_to_deg(a) + 180, 1.0, g, Vector2(rng.randf_range(-3, 3), rng.randf_range(-4, 4)))
	omni(g, "Light", Vector3(0, 3.2, 0), GREEN, 0.5, 14.0, 2.0)
	var beam := MeshInstance3D.new(); var bm := CylinderMesh.new(); bm.top_radius = 1.7; bm.bottom_radius = 0.8; bm.height = 70; bm.cap_top = false; bm.cap_bottom = false
	bm.material = load("res://materials/beam.tres"); beam.mesh = bm; beam.position.y = 37; beam.visible = false
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; beam.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add(g, beam, "Beam")
	area(g, "Near", cyl(5.2, 5.0), Vector3(0, 2.5, 0))
	statue(g, "sentinel", -12.5, 12.5, 135); statue(g, "roar", 12.5, 12.5, 225); statue(g, "shield", -13.5, -12, 60); statue(g, "sentinel", 13.5, -12, 300)

	# --- cathedral
	g = group("Cathedral"); var F := 3.0
	piece("stairs", Vector3(0, F, -26.4), 0, 1, g)
	var ramp := StaticBody3D.new(); add(g, ramp, "StairRamp")
	var slope := atan2(3.0, 6.2); var run_len := sqrt(3.0 * 3.0 + 6.2 * 6.2)
	ramp.add_child(shape(box(11.2, 1.0, run_len + 0.3), Vector3(0, F / 2, -23.3) - Vector3(0, cos(slope), sin(slope)) * 0.5, Vector3(slope, 0, 0)))
	for s in [-1, 1]:
		ramp.add_child(shape(box(1.0, 4.6, 7.0), Vector3(6.1 * s, 1.3, -23.1))); ramp.add_child(shape(box(1.5, 4.8, 1.5), Vector3(6.1 * s, 1.7, -20.1)))
		statue(g, "shield" if s < 0 else "roar", 9.6 * s, -23.2, 14 * s, true, F)
		piece("lantern", Vector3(6.1 * s, 4.05, -20.1), 0, 0.8, g)
		var h: Node3D = add(g, Node3D.new(), "StairLight"); h.position = Vector3(6.1 * s, 4.05, -20.1)
		omni(h, "Light", Vector3(0, 2.0, 0.55), Color(1.0, 0.56, 0.22), 2.6, 10.0, 1.6).set_script(load("res://scripts/flicker.gd"))
	piece("facade", Vector3(0, F, -31), 0, 1, g)
	# eerie glow spilling out of the doorway, rose window and side niches
	omni(g, "DoorGlow", Vector3(0, F + 3.2, -33.0), GREEN, 2.0, 9.0, 2.5)
	omni(g, "RoseGlow", Vector3(0, F + 13.2, -33.2), GREEN, 2.6, 8.0, 2.5)
	for s in [-1, 1]:
		omni(g, "NicheGlow", Vector3(7.4 * s, F + 2.0, -28.6), Color(1.0, 0.50, 0.18), 2.4, 8.0, 0.8).set_script(load("res://scripts/flicker.gd"))
		omni(g, "NaveGlow", Vector3(9.0 * s, F + 2.2, -47.9), Color(1.0, 0.50, 0.18), 1.8, 9.0, 0.8).set_script(load("res://scripts/flicker.gd"))
	var zs := [-35.9, -43.9, -51.9, -59.9]
	var left := ["wall_window", "wall_ruin", "wall_window", "wall_window"]; var right := ["wall_window", "wall_window", "wall_ruin", "wall_window"]
	for i in 4:
		piece(left[i], Vector3(-11, F, zs[i]), 90, 1, g); piece(right[i], Vector3(11, F, zs[i]), -90, 1, g)
	for i in 3: piece(["wall_window", "wall_window", "wall_ruin"][i], Vector3((i - 1) * 7.4, F, -64), 0, 1, g)
	for i in 4:
		var z: float = [-37.5, -44.5, -51.5, -58.5][i]
		for s in [-1, 1]:
			var whole: bool = i != 1 or s < 0
			piece("pillar" if whole else "pillar_broken", Vector3(6.8 * s, F, z), rng.randf() * 360, 1, g)
		if i != 1: piece("rib", Vector3(0, F + 10.0, z), 0, 1, g)
	piece("pillar_fallen", Vector3(2.8, F, -44.0), 70, 1, g)
	piece("pillar_broken", Vector3(-1.8, F - 1.9, -47.5), 40, 1.1, g); piece("pillar_broken", Vector3(-4.0, F - 0.3, -50.2), 200, 1.1, g)
	rune(g, "nave", Vector3(-4.0, F + 4.7, -50.2))
	portal(g, "gloomwood", "Gloomwood Hollow", GREEN, Vector3(0, F + 0.12, -59.5), 0)
	for p in [Vector3(8.6, F, -40), Vector3(9.2, F, -41), Vector3(-8.7, F, -55.5), Vector3(8.8, F, -56), Vector3(-9.2, F, -34.6)]: urn(g, p)
	for i in 9: piece("rock_a", Vector3(rng.randf_range(-9, 9), F - 0.15, rng.randf_range(-54, -36)), rng.randf() * 360, rng.randf_range(0.18, 0.42), g)

	# --- bell tower, climbed by ledges that spiral around the outside
	g = group("BellTower"); var T := Vector3(-21, F, -33)
	piece("tower", T, 0, 1, g)
	for i in 12:
		# alternate corner and mid-wall ledges, so no jump has to cut across a buttress
		var turn := (i - 1) * 45.0; var out := 7.85 if i % 2 == 0 else 5.95
		piece("ledge", T + Vector3(0, 1.75 * (i + 1), out).rotated(Vector3.UP, deg_to_rad(turn)), turn, 1.2, g)
	piece("bell", T + Vector3(0, 24.45, 0), 20, 1, g)
	rune(g, "bell_tower", T + Vector3(-2.3, 22.9, 2.0)); urn(g, T + Vector3(2.8, 22, -3.2)); urn(g, T + Vector3(-3.2, 22, -3.0))
	piece("tower_ruin", Vector3(21, F, -33), 0, 1, g)
	rune(g, "broken_tower", Vector3(21, F + 10.7, -33))
	omni(g, "RuinGlow", Vector3(21, F + 12, -33), GREEN, 0.8, 8.0, 2.0)

	# --- graveyard
	g = group("Graveyard")
	var placed: Array[Vector2] = []
	var kinds := ["grave_a", "grave_a", "grave_b", "grave_c", "obelisk"]
	for row in range(-4, 5):
		for c in range(0, 9):
			for s in [-1, 1]:
				var x: float = s * (7.0 + c * 3.4) + rng.randf_range(-0.6, 0.6); var z := 34.0 + row * 4.4 + rng.randf_range(-0.6, 0.6)
				if path_dist(x, z) < 3.2 or edge_dist(x, z) > -5 or Vector2(x, z).length() < 21 or rng.randf() < 0.26: continue
				if Vector2(x, z).distance_to(Vector2(20, 40)) < 8.0 or Vector2(x, z).distance_to(Vector2(-35, 26)) < 9.0: continue
				piece(kinds[rng.randi() % kinds.size()], at(x, z, -0.06), rng.randf_range(-14, 14), rng.randf_range(0.95, 1.3), g, Vector2(rng.randf_range(-8, 6), rng.randf_range(-7, 7)))
				placed.append(Vector2(x, z))
	print("graves: ", placed.size())
	var my := ground(20, 40)
	piece("mausoleum", Vector3(20, my - 0.25, 40), -90, 1, g)
	piece("sarcophagus", Vector3(19.0, my - 0.1, 45.6), 90, 1, g); piece("sarcophagus", Vector3(22.5, my - 0.1, 45.4), 84, 1, g); piece("sarcophagus", Vector3(22.7, my + 1.15, 45.4), 96, 0.95, g)
	rune(g, "mausoleum", Vector3(20, my + 5.4, 40)); rune(g, "first", at(-1.2, 40, 1.1))
	statue(g, "shield", -8, 47, 60, false); statue(g, "roar", -22, 32, 110); statue(g, "sentinel", 9, 27, -70)
	for l in [[4.4, 50, -90], [-5.4, 38, 90], [6.4, 28, -90], [-4.6, 19.5, 90], [-15, 14.6, 180], [-27, 18, 180], [15.6, -3.4, 0], [33, -11, 0], [47, -5.6, 180], [-22, 1.8, 180], [-36.5, -8.6, 0], [14, 34.5, 0], [-14.5, -22.5, 180], [-26.5, -26.0, 90], [15, -23, 180]]: lantern(g, l[0], l[1], l[2])
	for t in [["a", -9, 54, 20, 1.2], ["b", 9.5, 53, 200, 1.1], ["c", -14, 27, 90, 1.3], ["b", 29, 31, 40, 1.2], ["a", 34, 46, 130, 1.3], ["a", -29, 38, 250, 1.25], ["c", -40, 33, 10, 1.3], ["b", -42, 19, 160, 1.1], ["a", -30, 8, 70, 1.3],
			["c", 26, 10, 210, 1.4], ["b", 40, 6, 330, 1.35], ["a", 33, -22, 30, 1.2], ["b", -34, -22, 100, 1.4], ["c", 51, -20, 60, 1.2], ["a", -28, -58, 45, 1.5], ["b", 25, -56, 170, 1.4], ["c", 10, -72, 20, 1.5], ["a", -12, -73, 200, 1.4]]:
		tree(g, t[0], t[1], t[2], t[3], t[4])
	fence_line(g, Vector2(-9, 58.5), Vector2(-37, 45)); fence_line(g, Vector2(9, 58.5), Vector2(36, 44))
	fence_line(g, Vector2(5, 20.5), Vector2(25, 21.5)); fence_line(g, Vector2(-24, 37), Vector2(-24, 45))
	for u in [[5.2, 41.5], [5.9, 42.3], [-6.4, 30], [15.0, 43.0], [15.3, 37.0], [-30, 29], [-31, 21.4], [28, -4.4], [28.9, -3.6], [50, -6], [-33, 0.5], [-33.6, -9], [11, 6], [-11, -5]]: urn(g, at(u[0], u[1], -0.03), rng.randf_range(0.9, 1.15))

	# --- western crypt, sealed by a cracked slab
	g = group("Crypt"); var cy := ground(-42, -4)
	piece("crypt", Vector3(-41, cy - 0.02, -4), 90, 1, g)
	var sl := StaticBody3D.new(); sl.set_script(load("res://scripts/smashable.gd")); sl.collision_layer = 4 | 1; sl.collision_mask = 0
	sl.transform = Transform3D(Basis(Vector3.UP, PI / 2), Vector3(-40.7, cy, -4)); add(g, sl, "CrackedSlab")
	sl.chunks = 22; sl.size = Vector3(2.4, 3.6, 0.3); sl.chunk_scale = 1.5
	piece("slab", Vector3(0, 0, 0), 0, 1, sl); sl.add_child(shape(box(2.8, 4.2, 0.4), Vector3(0, 1.75, 0)))
	rune(g, "crypt", Vector3(-45.4, cy + 1.1, -4))
	statue(g, "sentinel", -37, -13, 45)

	# --- west and east portals, sea stacks
	g = group("Edges")
	portal(g, "ember", "Ember Catacombs", Color(1.0, 0.42, 0.10), at(-36.5, 26.5, 0.12), 112)
	piece("stack", Vector3(68.5, 2.6, -12), 0, 1, g); piece("stack", Vector3(78.5, 4.2, -7), 130, 1, g)
	piece("isle", Vector3(97, 5.6, -11), 0, 1, g)
	portal(g, "stormspire", "Stormspire Keep", Color(0.36, 0.55, 1.0), Vector3(101, 5.7, -11), -90)
	rune(g, "sea_stack", Vector3(78.5, 5.4, -7))
	statue(g, "roar", 97, -18, -50, true, 5.5); piece("tree_c", Vector3(94, 5.5, -3), 30, 1.1, g); piece("pillar_broken", Vector3(98.5, 5.4, -4.5), 0, 1, g)
	piece("stack", Vector3(0, 1.6, -95), 60, 1, g); rune(g, "north_stack", Vector3(0, 2.8, -95))
	for i in 10:
		var a := rng.randf() * TAU; var r := rng.randf_range(92, 135)
		piece("stack", Vector3(cos(a) * r, rng.randf_range(-9, 1), CZ + sin(a) * r * 1.1) if absf(sin(a)) > 0.35 else Vector3(-r, rng.randf_range(-9, 0), a * 9), rng.randf() * 360, rng.randf_range(1.0, 1.9), g)
	for i in 46:
		var x := rng.randf_range(-56, 56); var z := rng.randf_range(-78, 60)
		if path_dist(x, z) < 4.5 or edge_dist(x, z) > -2.5 or Vector2(x, z).length() < 18 or (absf(x) < 32 and z < -20 and z > -68): continue
		if Vector2(x, z).distance_to(Vector2(-43, -4)) < 10 or Vector2(x, z).distance_to(Vector2(20, 41)) < 9 or Vector2(x, z).distance_to(Vector2(-36, 26)) < 7: continue
		piece("rock_a" if rng.randf() < 0.6 else "rock_b", at(x, z, -0.25), rng.randf() * 360, rng.randf_range(0.5, 1.0), g)

	# --- drifting ground mist and motes
	g = group("Mist")
	for f in [[Vector3(0, 0.6, 40), Vector3(80, 3.0, 44), 0.09], [Vector3(0, 0.2, -2), Vector3(70, 2.2, 34), 0.05], [Vector3(0, 3.4, -48), Vector3(24, 2.4, 36), 0.05], [Vector3(0, -14, -8), Vector3(240, 14, 260), 0.10]]:
		var v := FogVolume.new(); v.shape = RenderingServer.FOG_VOLUME_SHAPE_BOX; v.position = f[0]; v.size = f[1]
		var m := FogMaterial.new(); m.density = f[2]; m.albedo = Color(0.55, 0.70, 0.80); m.edge_fade = 0.5; m.height_falloff = 0.6; v.material = m
		add(g, v, "Fog")
	particles(g, "Fireflies", 150, 9.0, glow_dot(0.09), func(p: GPUParticles3D, m: ParticleProcessMaterial) -> void:
		p.position = Vector3(0, 2.6, 6); p.preprocess = 9.0; p.visibility_aabb = AABB(Vector3(-60, -6, -60), Vector3(120, 16, 120))
		m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; m.emission_box_extents = Vector3(42, 2.2, 48)
		m.spread = 180; m.initial_velocity_min = 0.1; m.initial_velocity_max = 0.4
		m.turbulence_enabled = true; m.turbulence_noise_strength = 0.5; m.turbulence_noise_scale = 3.0
		m.color = Color(0.5, 2.2, 1.2))

	var st := Marker3D.new(); st.position = at(0, 55, 0.3); add(world, st, "Start")
	add(world, scene("res://scenes/player.tscn"), "Player")
	world.get_node("Player").position = st.position
	save(world, "res://scenes/home_world.tscn")
