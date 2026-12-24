extends SceneTree
## A bot that plays the home world with simulated input and checks the results.
##   godot --headless --fixed-fps 60 --path . --script res://tests/playtest.gd -- <group>
## Groups can run at the same time in separate processes.

const HOME := "res://scenes/home_world.tscn"
var p: CharacterBody3D
var gs: Node
var fails := 0

func _initialize() -> void: run()

func run() -> void:
	await process_frame
	gs = root.get_node("GameState")
	root.get_node("Hud").set_meta("no_autopause", true)
	for g in OS.get_cmdline_user_args():
		await load_home()
		await call(g)
	print("RESULT ", " ".join(OS.get_cmdline_user_args()), ": ", "PASS" if fails == 0 else "%d FAILED" % fails)
	quit(1 if fails else 0)

func check(ok: bool, what: String) -> void:
	if not ok: fails += 1
	print("  ", "ok   " if ok else "FAIL ", what)

func load_home() -> void:
	gs.reset(); gs.intro_seen = true
	change_scene_to_file(HOME)
	await scene_changed
	p = current_scene.get_node("Player")
	await ticks(30)

func ticks(n: int) -> void:
	for i in n: await physics_frame

func tap(a: String, hold := 3) -> void:
	Input.action_press(a); await ticks(hold); Input.action_release(a)

func aim(to: Vector3) -> void:
	p.cam.yaw = atan2(-(to.x - p.global_position.x), -(to.z - p.global_position.z))

func flat_dist(to: Vector3) -> float:
	return Vector2(to.x - p.global_position.x, to.z - p.global_position.z).length()

func put(pos: Vector3, yaw_deg := 0.0) -> void:
	p.teleport(Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)), pos)); await ticks(20)

## Walk towards a point. Returns true on arrival.
func walk(to: Vector3, near := 0.6, limit := 600) -> bool:
	Input.action_press("move_forward")
	while limit > 0 and flat_dist(to) > near:
		aim(to); await physics_frame; limit -= 1
	Input.action_release("move_forward"); await ticks(6)
	return limit > 0

## Jump to a spot, gliding if asked. Returns true if ROKKO ends up standing there.
func hop(to: Vector3, glide := false, near := 1.9, runup := 0) -> bool:
	aim(to); Input.action_press("move_forward"); await ticks(runup); Input.action_press("jump")
	await ticks(24)
	if glide:
		Input.action_release("jump"); await ticks(2); Input.action_press("jump"); await ticks(2)
	var limit := 900
	while limit > 0 and flat_dist(to) > (1.0 if glide else 0.5) and not (p.is_on_floor() and limit < 890):
		aim(to); await physics_frame; limit -= 1
	Input.action_release("jump"); Input.action_release("move_forward")
	if p.state == 1: await tap("jump")
	limit = 200
	while not p.is_on_floor() and limit > 0: await physics_frame; limit -= 1
	await ticks(10)
	return flat_dist(to) < near and absf(p.global_position.y - to.y) < 1.2

# ------------------------------------------------------------------ groups
func moves() -> void:
	check(p.is_on_floor(), "spawns on solid ground at y=%.2f" % p.global_position.y)
	var a := p.global_position
	Input.action_press("move_forward"); await ticks(60)
	check(p.anim.current_animation == "run", "run clip plays")
	Input.action_release("move_forward")
	check(a.distance_to(p.global_position) > 6.5, "ran %.1f m in 1 s" % a.distance_to(p.global_position))
	check(p.global_position.z < a.z - 6, "forward heads towards the cathedral")
	await put(Vector3(6, 0.5, 6)); await ticks(30)
	var y := p.global_position.y; var top := y
	Input.action_press("jump")
	for i in 60: await physics_frame; top = maxf(top, p.global_position.y)
	Input.action_release("jump"); await ticks(20)
	check(top - y > 2.3 and top - y < 2.8, "full jump %.2f m" % (top - y))
	var hi := y; Input.action_press("jump"); await ticks(3); Input.action_release("jump")
	for i in 50: await physics_frame; hi = maxf(hi, p.global_position.y)
	check(hi - y < 1.5, "short hop %.2f m" % (hi - y))
	Input.action_press("charge"); await ticks(20)
	check(p.state == 2 and Vector2(p.velocity.x, p.velocity.z).length() > 13, "charge reaches %.1f m/s" % p.velocity.length())
	Input.action_release("charge"); await ticks(30)
	check(p.state == 0 and Vector2(p.velocity.x, p.velocity.z).length() < 0.2, "stops after charging")
	await put(Vector3(6, 14, 6)); a = p.global_position
	await tap("jump"); await ticks(120)
	check(p.state == 1 and p.anim.current_animation == "glide", "glides")
	print("       glide: %.1f m forward for %.1f m down" % [flat_dist(a), a.y - p.global_position.y])
	await put(Vector3(6, 0.5, 6)); await tap("pound"); await ticks(14)
	check(p.state == 3, "ground pound starts"); await ticks(70)
	check(p.state == 0, "ground pound finishes")

func glide_from(pos: Vector3) -> void:
	await put(pos)
	if p.state != 1: await tap("jump")

func dive() -> void:
	var at := Vector3(6, 30, 30)
	await glide_from(at); var g := p.global_position; await ticks(60)
	var glide_drop := g.y - p.global_position.y
	await glide_from(at); await ticks(20)
	check(p.state == 1, "gliding first")
	var a := p.global_position
	Input.action_press("charge"); await ticks(4)
	check(p.state == 5 and p.velocity.y > -8.0, "charge starts a dive that tips in gently (%.1f m/s down)" % -p.velocity.y)
	await ticks(41)
	check(p.anim.current_animation == "dive", "dive clip plays")
	check(p.velocity.y < -14.0 and p.velocity.length() > 20.0, "dives at %.1f m/s, %.1f down" % [p.velocity.length(), -p.velocity.y])
	check(p.get_node("Visual/Model").global_basis.z.normalized().y < -0.5, "nose points down")
	check(a.y - p.global_position.y > glide_drop * 2.0, "drops %.1f m in 0.75 s" % (a.y - p.global_position.y))
	Input.action_release("charge"); await ticks(2)
	check(p.state == 1, "letting go returns to the glide"); await ticks(43)
	check(absf(p.velocity.y + p.glide_sink) < 0.3 and Vector2(p.velocity.x, p.velocity.z).length() > p.glide_speed - 0.5, "levels out")
	await glide_from(Vector3(6, 16, 30)); Input.action_press("charge")
	var limit := 200
	while p.state != 2 and limit > 0: await physics_frame; limit -= 1
	check(limit > 0 and p.state == 2, "lands charging"); await ticks(20)
	check(not p.wing_trails[0].emitting, "wing trails stop")
	Input.action_release("charge"); await ticks(40)
	check(p.state == 0 and p.is_on_floor() and p.global_position.y > -1.0, "ends standing on the ground")
	Input.action_press("charge"); await ticks(10); await tap("jump"); await ticks(14); await tap("jump"); await ticks(6)
	check(p.state == 1, "charge already held from the ground still glides"); Input.action_release("charge")

func falling() -> void:
	await put(Vector3(8, 0.5, 8)); await ticks(40)
	var safe := p.global_position
	p.global_position = Vector3(80, 0, 40); await ticks(200)
	check(p.global_position.distance_to(safe) < 2.0 and p.is_on_floor(), "falling off returns ROKKO to safe ground")

func paths() -> void:
	var routes := {
		"start to plaza": [Vector3(-2, 0, 44), Vector3(3, 0, 32), Vector3(0, 0, 20), Vector3(3, 0, 7)],
		"up the stairs into the nave": [Vector3(6.5, 0, 0), Vector3(4, 0, -12), Vector3(0, 0, -18), Vector3(0, 0, -28), Vector3(0, 0, -36), Vector3(-2.6, 0, -43.6), Vector3(0.9, 0, -48), Vector3(0.5, 0, -54), Vector3(0, 0, -57.6)],
		"plaza to crypt": [Vector3(0, 0, 6.8), Vector3(-6.4, 0, 0), Vector3(-13, 0, 0), Vector3(-26, 0, -4), Vector3(-37, 0, -4)],
		"plaza to west portal": [Vector3(0, 0, 13), Vector3(-14, 0, 18), Vector3(-26, 0, 22), Vector3(-31, 0, 24.6), Vector3(-34.9, 0, 25.9)],
		"plaza to east lookout": [Vector3(6, 0, 0), Vector3(16, 0, 0), Vector3(32, 0, -7), Vector3(46, 0, -10), Vector3(57, 0, -11)],
		"terrace to the bell tower": [Vector3(0, 0, -28), Vector3(-13, 0, -27.2), Vector3(-24, 0, -25.5)]}
	for n in routes:
		if n != "start to plaza":
			var a: Vector3 = routes[n][0]; await put(a + Vector3.UP * (4.0 if a.z < -26 else 1.5))
		var ok := true
		for w in routes[n]:
			if not await walk(w, 0.9, 420):
				ok = false; print("       stuck at %s heading for %s" % [p.global_position, w]); break
		check(ok, n)

func tower() -> void:
	var T := Vector3(-21, 3, -33); await put(T + Vector3(-9.0, 0.6, 4.5))
	var ok := true
	for i in 12:
		var to := T + Vector3(0, 1.75 * (i + 1), 7.9 if i % 2 == 0 else 6.1).rotated(Vector3.UP, (i - 1) * PI / 4)
		var done := false
		for attempt in 3:
			if await hop(to, false, 2.0, 8): done = true; await walk(to, 0.5, 90); break
			if p.global_position.y < to.y - 2.6: break
		if not done:
			ok = false; print("       missed ledge %d at %s, target %s" % [i + 1, p.global_position, to]); break
	check(ok, "climbs all 12 tower ledges")
	check(await hop(T + Vector3(3.2, 22, -1.0), false, 2.5), "reaches the tower roof, y=%.1f" % p.global_position.y)
	await walk(T + Vector3(2.4, 22, 2.4), 0.7, 200); await walk(T + Vector3(-2.3, 22, 2.0), 0.4, 200)
	check(gs.has_rune(&"bell_tower"), "bell tower rune")


func tower_glide() -> void:
	# leap from the front of the roof, pass in front of the facade, land on the broken tower
	await put(Vector3(-22.0, 25.3, -30.5))
	aim(Vector3(-14, 0, -22)); Input.action_press("move_forward"); Input.action_press("jump"); await ticks(22)
	Input.action_release("jump"); await ticks(2); await tap("jump")
	for w in [Vector3(-8, 0, -25), Vector3(10, 0, -25.5), Vector3(21, 0, -33)]:
		var limit := 400
		while flat_dist(w) > 1.6 and limit > 0 and not p.is_on_floor(): aim(w); await physics_frame; limit -= 1
	if p.state == 1: await tap("jump")
	Input.action_release("move_forward"); await ticks(60)
	if not gs.has_rune(&"broken_tower"): await walk(Vector3(21, 0, -33), 0.4, 200)
	print("       ended at ", p.global_position)
	check(gs.has_rune(&"broken_tower"), "tower-to-tower glide collects the broken tower rune")

func ground_runes() -> void:
	await walk(Vector3(-1.2, 0, 40), 0.5)
	check(gs.has_rune(&"first"), "first rune beside the path")
	var my: float = current_scene.get_node("Graveyard/Rune_mausoleum").position.y - 5.4
	await put(Vector3(16.6, my + 1.5, 47.5))
	check(await hop(Vector3(19.0, my + 1.2, 45.6), false, 1.6), "onto the first sarcophagus")
	check(await hop(Vector3(22.7, my + 2.5, 45.4), false, 1.6), "onto the stacked sarcophagus, y=%.2f" % (p.global_position.y - my))
	check(await hop(Vector3(21, my + 4.4, 41.6), false, 2.2), "onto the mausoleum roof, y=%.2f" % (p.global_position.y - my))
	await walk(Vector3(20, 0, 40), 0.4, 120)
	check(gs.has_rune(&"mausoleum"), "mausoleum rune")

func crypt() -> void:
	await put(Vector3(-30, 3, -4), 90); await walk(Vector3(-36, 0, -4), 0.8)
	Input.action_press("move_forward"); await ticks(50)
	check(not gs.has_rune(&"crypt") and p.global_position.x > -41.5, "the slab blocks the crypt")
	Input.action_release("move_forward"); await put(Vector3(-31, 2.6, -4), 90)
	aim(Vector3(-45, 0, -4)); Input.action_press("charge"); await ticks(75); Input.action_release("charge"); await ticks(20)
	check(current_scene.get_node_or_null("Crypt/CrackedSlab") == null, "horn charge breaks the slab")
	await walk(Vector3(-45.4, 0, -4), 0.5, 200)
	check(gs.has_rune(&"crypt"), "crypt rune")
	var urn: Node3D = current_scene.get_node("Graveyard/Urn")
	await put(urn.global_position + Vector3(1.6, 0.6, 0)); await tap("pound"); await ticks(60)
	check(not is_instance_valid(urn), "ground pound smashes a nearby urn")

func nave() -> void:
	await put(Vector3(2.0, 4, -47.5))
	check(await hop(Vector3(-1.8, 4.95, -47.5), false, 1.1), "onto the low pillar, y=%.2f" % p.global_position.y)
	check(await hop(Vector3(-4.0, 6.9, -50.2), false, 1.1), "onto the tall pillar, y=%.2f" % p.global_position.y)
	await ticks(10)
	check(gs.has_rune(&"nave"), "nave rune")

func north() -> void:
	await put(Vector3(0, 4, -78), 0)
	var ok := await walk(Vector3(0, 0, -80.5), 0.7, 100)
	print("       edge ", p.global_position)
	check(ok and await hop(Vector3(0, 1.6, -95), true, 3.4), "glides to the north stack, at %s" % p.global_position)
	await walk(Vector3(0, 0, -95), 0.5, 200)
	check(gs.has_rune(&"north_stack"), "north stack rune")
	var back := await hop(Vector3(0, 3, -79), true, 4.0)
	if not back: await ticks(150)
	check(p.is_on_floor(), "can get home again, at %s" % p.global_position)

func east_and_portals() -> void:
	await put(Vector3(55, 4, -11), -90); await walk(Vector3(59.5, 0, -11.8), 0.6, 200)
	print("       edge ", p.global_position)
	check(await hop(Vector3(68.5, 2.6, -12), true, 3.4), "first sea stack, at %s" % p.global_position)
	check(await hop(Vector3(77.5, 4.2, -7.4), true, 3.4), "second sea stack, at %s" % p.global_position)
	await walk(Vector3(78.5, 0, -7), 0.4, 100)
	check(gs.has_rune(&"sea_stack"), "sea stack rune")
	check(await hop(Vector3(92, 5.6, -10), true, 5.5), "portal isle, at %s" % p.global_position)
	Input.action_press("move_forward")
	for i in 400:
		aim(Vector3(102, 0, -11)); await physics_frame
		if gs.travelling: break
	Input.action_release("move_forward")
	check(gs.travelling and gs.level_name == "Stormspire Keep", "portal opens Stormspire Keep")
	if not gs.travelling:
		print("       stopped at ", p.global_position, " state ", p.state)
		for i in p.get_slide_collision_count(): print("       touching ", p.get_slide_collision(i).get_collider().get_path(), " ", p.get_slide_collision(i).get_normal())
		return
	await scene_changed; await ticks(90)
	p = current_scene.get_node("Player")
	check(current_scene.name == "ComingSoon" and p.is_on_floor(), "arrives in the placeholder level")
	p.cam.yaw = PI; Input.action_press("move_forward")
	for i in 400:
		await physics_frame
		if gs.travelling: break
	Input.action_release("move_forward")
	await scene_changed; await ticks(90)
	p = current_scene.get_node("Player")
	check(current_scene.name == "HomeWorld" and flat_dist(Vector3(101, 0, -11)) < 7.0 and p.is_on_floor(), "returns in front of the same portal, at %s" % p.global_position)
	check(gs.has_rune(&"sea_stack") and gs.rune_count() == 1 and current_scene.get_node_or_null("Edges/Rune_sea_stack") == null, "collected runes persist")

func altar() -> void:
	var ids: Array = []
	for n in current_scene.find_children("Rune_*", "Area3D", true, false): ids.append(n.id)
	check(ids.size() == 8, "8 runes placed")
	for i in ids.size() - 1: gs.collect(ids[i])
	await put(Vector3(0, 1, 7)); await walk(Vector3(0, 0, 3), 0.4, 120)
	check(not gs.altar_woken, "altar stays asleep with 7 runes")
	gs.collect(ids[-1]); await put(Vector3(0, 1, 9)); await walk(Vector3(0, 0, 3), 0.4, 160); await ticks(30)
	check(gs.altar_woken and current_scene.get_node("Altar/Beam").visible, "altar wakes with all 8")
	check(p.global_position.y > 0.5, "can step up onto the altar, y=%.2f" % p.global_position.y)
	await ticks(200)
