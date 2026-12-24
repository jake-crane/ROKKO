class_name Player
extends CharacterBody3D
## ROKKO: run, jump, glide, nose dive, horn charge and ground pound.

signal landed(impact: float)

enum State { NORMAL, GLIDE, CHARGE, POUND, LOCKED, DIVE }

@export_group("Ground")
@export var run_speed := 8.5
@export var accel := 48.0
@export var friction := 58.0
@export var turn_rate := 13.0
@export_group("Air")
@export var jump_velocity := 12.4
@export var rise_gravity := 30.0
@export var fall_gravity := 40.0
@export var air_accel := 24.0
@export var coyote_time := 0.12
@export var jump_buffer := 0.14
@export_group("Glide")
@export var glide_speed := 11.0
@export var glide_sink := 1.9
@export var glide_turn := 2.5
@export_group("Dive")
@export var dive_speed := 25.0
@export var dive_accel := 20.0
@export_range(0, 85, 1, "radians_as_degrees") var dive_angle := deg_to_rad(58.0)
## Seconds to tip from level flight into the full dive.
@export var dive_tip_time := 0.5
@export var dive_turn := 2.0
@export_group("Charge")
@export var charge_speed := 15.0
@export var charge_turn := 3.0
@export_group("Pound")
@export var pound_speed := 32.0
@export var pound_radius := 3.4
@export_group("World")
@export var fall_limit := -16.0
@export var step_height := 0.42

var state := State.NORMAL
var _coyote := 0.0
var _buffer := 0.0
var _timer := 0.0
var _jumping := false
var _was_floor := true
var _safe_pos: Vector3
var _safe_timer := 0.0
var _step_dist := 0.0
var _cheer := 0.0
var _slam := false
var _respawning := false
var _dive_tip := 0.0      # 0 level, 1 full dive
var _air_speed := 0.0     # speed along the dive, and what is left of it after levelling out

@onready var visual: Node3D = $Visual
@onready var anim: AnimationPlayer = $Visual/Model.find_child("AnimationPlayer")
@onready var cam: CameraRig = $CameraRig
@onready var glide_audio: AudioStreamPlayer = $GlideAudio
@onready var dust: GPUParticles3D = $Dust
@onready var wing_trails: Array[GPUParticles3D] = [$Visual/TrailL, $Visual/TrailR]

func _ready() -> void:
	add_to_group("player")
	_safe_pos = global_position
	glide_audio.stream = Sfx.stream("glide_loop", true)
	glide_audio.volume_db = -60.0
	glide_audio.play()
	anim.play("idle")

func teleport(xf: Transform3D) -> void:
	global_position = xf.origin
	velocity = Vector3.ZERO
	visual.global_rotation.y = xf.basis.get_euler().y
	_safe_pos = xf.origin
	reset_physics_interpolation()
	cam.snap_behind(visual.global_rotation.y)

func facing() -> Vector3:
	return -visual.global_basis.z

func lock(on: bool) -> void:
	state = State.LOCKED if on else State.NORMAL

func cheer() -> void:
	_cheer = 1.45

# ------------------------------------------------------------------ physics
func _physics_process(dt: float) -> void:
	var wish := _wish_dir()
	_coyote = coyote_time if is_on_floor() else _coyote - dt
	_buffer = jump_buffer if Input.is_action_just_pressed("jump") and state != State.LOCKED else _buffer - dt
	_cheer = maxf(_cheer - dt, 0.0)

	match state:
		State.NORMAL: _normal(dt, wish)
		State.GLIDE: _glide(dt, wish)
		State.CHARGE: _charge(dt, wish)
		State.DIVE: _dive(dt, wish)
		State.POUND: _pound(dt)
		State.LOCKED:
			velocity.x = move_toward(velocity.x, 0, friction * dt)
			velocity.z = move_toward(velocity.z, 0, friction * dt)
			velocity.y -= fall_gravity * dt

	var impact := -velocity.y
	_step_up(dt)
	move_and_slide()
	if state == State.CHARGE or state == State.DIVE:
		_charge_hits()
	if is_on_floor() and not _was_floor:
		_land(impact)
	_was_floor = is_on_floor()
	_track_safe_ground(dt)
	if global_position.y < fall_limit and not _respawning:
		_respawn()
	RenderingServer.global_shader_parameter_set("player_position", global_position)

## Climb kerbs and stair treads that a capsule would otherwise catch on.
func _step_up(dt: float) -> void:
	var motion := Vector3(velocity.x, 0, velocity.z) * dt
	if not is_on_floor() or motion.length() < 0.01:
		return
	var hit := KinematicCollision3D.new()
	if not test_move(global_transform, motion, hit) or hit.get_normal().y > 0.62:
		return
	var up := Vector3.UP * step_height
	var ahead := motion.normalized() * maxf(motion.length(), 0.14)
	var raised := global_transform.translated(up)
	if test_move(global_transform, up) or test_move(raised, ahead):
		return
	if test_move(raised.translated(ahead), -up, hit) and hit.get_normal().y > 0.7:
		global_position = raised.origin + ahead + hit.get_travel()

func _wish_dir() -> Vector3:
	if state == State.LOCKED:
		return Vector3.ZERO
	var i := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	return Vector3(i.x, 0, i.y).rotated(Vector3.UP, cam.yaw)

func _normal(dt: float, wish: Vector3) -> void:
	var flat := Vector3(velocity.x, 0, velocity.z)
	var target := wish * run_speed
	var rate := (accel if wish.length() > 0.05 else friction) if is_on_floor() else air_accel
	flat = flat.move_toward(target, rate * dt)
	velocity.x = flat.x; velocity.z = flat.z
	if wish.length() > 0.05:
		_turn_to(wish, turn_rate * dt)
	_gravity(dt)
	if _buffer > 0.0:
		if _coyote > 0.0:
			_jump()
		elif Input.is_action_just_pressed("jump"):
			_start_glide()
	if Input.is_action_just_pressed("pound"):
		_start_pound()
	elif Input.is_action_pressed("charge") and is_on_floor():
		_start_charge()

func _gravity(dt: float) -> void:
	if is_on_floor():
		_jumping = false
		return
	var g := rise_gravity if velocity.y > 0.0 else fall_gravity
	# Letting go early makes a short hop.
	if _jumping and velocity.y > 0.0 and not Input.is_action_pressed("jump"):
		g *= 2.4
	velocity.y = maxf(velocity.y - g * dt, -30.0)

func _jump() -> void:
	velocity.y = jump_velocity
	_jumping = true
	_buffer = 0.0
	_coyote = 0.0
	Sfx.play("jump", -6.0, randf_range(0.94, 1.06))
	_play("jump", 0.05, 1.0, true)

func _start_glide() -> void:
	state = State.GLIDE
	_buffer = 0.0
	_air_speed = glide_speed
	velocity.y = maxf(velocity.y, 1.2)
	Sfx.play("wing", -2.0)
	for t in wing_trails: t.emitting = true

func _glide(dt: float, wish: Vector3) -> void:
	if wish.length() > 0.1:
		_turn_to(wish, glide_turn * dt)
	_air_speed = move_toward(_air_speed, glide_speed, 9.0 * dt)
	var v := facing() * _air_speed
	velocity.x = move_toward(velocity.x, v.x, 30.0 * dt)
	velocity.z = move_toward(velocity.z, v.z, 30.0 * dt)
	velocity.y = move_toward(velocity.y, -glide_sink, 26.0 * dt)
	if Input.is_action_just_pressed("pound"):
		_end_glide(); _start_pound()
	elif Input.is_action_just_pressed("charge") and not is_on_floor():
		_start_dive()
	elif Input.is_action_just_pressed("jump") or is_on_floor():
		_end_glide()
	elif is_on_wall() and velocity.length() < glide_speed * 0.35:
		_end_glide()

func _end_glide() -> void:
	state = State.NORMAL
	_buffer = 0.0
	for t in wing_trails: t.emitting = false

func _start_dive() -> void:
	state = State.DIVE
	_dive_tip = 0.0
	_air_speed = maxf(Vector2(velocity.x, velocity.z).length(), glide_speed * 0.8)
	Sfx.play("charge", -5.0, 1.15)

## Tips over while charge is held, trading height for speed. Letting go levels out into a fast glide.
func _dive(dt: float, wish: Vector3) -> void:
	if wish.length() > 0.1:
		_turn_to(wish, dive_turn * dt)
	_dive_tip = move_toward(_dive_tip, 1.0, dt / dive_tip_time)
	_air_speed = move_toward(_air_speed, dive_speed, dive_accel * dt)
	var angle := smoothstep(0.0, 1.0, _dive_tip) * dive_angle
	velocity = facing() * cos(angle) * _air_speed + Vector3.DOWN * maxf(sin(angle) * _air_speed, glide_sink)
	if is_on_floor():
		# Keep the momentum: hit the ground charging.
		_end_glide()
		state = State.CHARGE
		cam.shake(0.45)
	elif Input.is_action_just_pressed("pound"):
		_end_glide(); _start_pound()
	elif Input.is_action_just_pressed("jump") or not Input.is_action_pressed("charge"):
		state = State.GLIDE
		_buffer = 0.0
		_air_speed = Vector2(velocity.x, velocity.z).length()
		Sfx.play("wing", -3.0, 0.9)

func _start_charge() -> void:
	state = State.CHARGE
	Sfx.play("charge", -4.0)

func _charge(dt: float, wish: Vector3) -> void:
	if wish.length() > 0.1:
		_turn_to(wish, charge_turn * dt)
	var v := facing() * charge_speed
	velocity.x = move_toward(velocity.x, v.x, 60.0 * dt)
	velocity.z = move_toward(velocity.z, v.z, 60.0 * dt)
	_gravity(dt)
	if _buffer > 0.0 and _coyote > 0.0:
		_jump()
	elif Input.is_action_just_pressed("jump") and not is_on_floor():
		_start_glide(); return
	if Input.is_action_just_pressed("pound"):
		_start_pound(); return
	if not Input.is_action_pressed("charge"):
		state = State.NORMAL

func _charge_hits() -> void:
	for i in get_slide_collision_count():
		var c := get_slide_collision(i)
		var hit := c.get_collider()
		if hit is Smashable:
			hit.smash(facing())
			var f := facing() * charge_speed
			velocity.x = f.x; velocity.z = f.z
		elif c.get_normal().dot(facing()) < -0.8 and absf(c.get_normal().y) < 0.35:
			# Head-on into a wall: bonk.
			_end_glide()
			state = State.NORMAL
			velocity = -facing() * 6.0 + Vector3.UP * 5.0
			cam.shake(0.35)
			Sfx.play_at("land", global_position, 2.0, 1.2)
			return

func _start_pound() -> void:
	state = State.POUND
	_slam = false
	_timer = 0.26
	velocity.y = 10.0 if is_on_floor() else maxf(velocity.y, 3.0)
	Sfx.play("wing", -4.0, 0.8)
	_play("pound", 0.05, 0.9, true)

func _pound(dt: float) -> void:
	velocity.x = move_toward(velocity.x, 0, 40.0 * dt)
	velocity.z = move_toward(velocity.z, 0, 40.0 * dt)
	_timer -= dt
	if not _slam:
		velocity.y -= rise_gravity * dt
		if _timer <= 0.0:
			_slam = true
	elif not is_on_floor():
		velocity.y = -pound_speed
		_timer = 0.24
	elif _timer <= 0.0:
		state = State.NORMAL

func _land(impact: float) -> void:
	landed.emit(impact)
	dust.restart()
	if state == State.POUND and _slam:
		_slam_effect()
	else:
		Sfx.play("land", clampf(-20.0 + impact, -16.0, 0.0), randf_range(0.95, 1.1))

func _slam_effect() -> void:
	Sfx.play("pound")
	cam.shake(0.8)
	var q := PhysicsShapeQueryParameters3D.new()
	var s := SphereShape3D.new()
	s.radius = pound_radius
	q.shape = s; q.transform.origin = global_position; q.collision_mask = 4
	for h in get_world_3d().direct_space_state.intersect_shape(q, 16):
		if h.collider is Smashable:
			h.collider.smash((h.collider.global_position - global_position).normalized())
	var ring: MeshInstance3D = $ShockRing
	ring.global_position = global_position + Vector3.UP * 0.12
	ring.visible = true
	ring.scale = Vector3.ONE * 0.3
	ring.set_instance_shader_parameter("strength", 2.2)
	var t := create_tween().set_parallel()
	t.tween_property(ring, "scale", Vector3.ONE * pound_radius, 0.38).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUART)
	t.tween_method(func(v: float) -> void: ring.set_instance_shader_parameter("strength", v), 2.2, 0.0, 0.42)
	t.chain().tween_callback(func() -> void: ring.visible = false)

func _turn_to(dir: Vector3, amount: float) -> void:
	var want := atan2(-dir.x, -dir.z)
	var diff := angle_difference(visual.rotation.y, want)
	# Fast eased turns when running, constant-rate steering when gliding or charging.
	if state == State.NORMAL:
		visual.rotation.y += diff * minf(amount, 1.0)
	else:
		visual.rotation.y += clampf(diff, -amount, amount)

func _track_safe_ground(dt: float) -> void:
	_safe_timer -= dt
	if _safe_timer > 0.0 or not is_on_floor() or get_floor_normal().y < 0.8:
		return
	_safe_timer = 0.3
	var space := get_world_3d().direct_space_state
	for a in 6:
		var o := global_position + Vector3(1.3, 0.6, 0).rotated(Vector3.UP, a * TAU / 6.0)
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + Vector3.DOWN * 1.8, 1))
		if hit.is_empty():
			return
	_safe_pos = global_position

func _respawn() -> void:
	_respawning = true
	Sfx.play("hurt")
	await Hud.fade(1.0, 0.35)
	if state == State.GLIDE or state == State.DIVE:
		_end_glide()
	state = State.NORMAL
	var yaw := visual.global_rotation.y
	teleport(Transform3D(Basis(Vector3.UP, yaw), _safe_pos + Vector3.UP * 0.3))
	_respawning = false
	Hud.fade(0.0, 0.5)

# ------------------------------------------------------------------ looks
func _process(dt: float) -> void:
	var flat := Vector2(velocity.x, velocity.z).length()
	var bank := 0.0
	var pitch := 0.0
	match state:
		State.GLIDE:
			_play("glide", 0.18)
			var wish := _wish_dir()
			if wish.length() > 0.1:
				bank = clampf(angle_difference(visual.rotation.y, atan2(-wish.x, -wish.z)), -1.0, 1.0) * 0.55
			pitch = clampf(velocity.y * 0.05, -0.2, 0.2)
		State.DIVE:
			_play("dive", 0.2)
			pitch = -smoothstep(0.0, 1.0, _dive_tip) * dive_angle * 0.85
		State.POUND: pass
		State.CHARGE:
			if is_on_floor():
				_play("charge", 0.1, 1.25)
				_footsteps(flat, dt, 2.6)
			elif anim.current_animation != "jump":
				_play("fall", 0.15)
		_:
			if not is_on_floor() and _coyote <= 0.0:
				if anim.current_animation != "jump" or velocity.y < -2.0:
					_play("fall", 0.2)
			elif flat > 5.2:
				_play("run", 0.12, flat / 8.5 * 1.05)
				_footsteps(flat, dt, 2.1)
			elif flat > 0.4:
				_play("walk", 0.15, clampf(flat / 2.4, 0.6, 2.2))
				_footsteps(flat, dt, 1.0)
			elif _cheer > 0.0:
				_play("cheer", 0.12)
			else:
				_play("idle", 0.22)
	var m: Node3D = $Visual/Model
	m.rotation.z = lerp_angle(m.rotation.z, -bank, 1.0 - exp(-6.0 * dt))
	m.rotation.x = lerp_angle(m.rotation.x, -pitch, 1.0 - exp((-10.0 if state == State.DIVE or is_on_floor() else -6.0) * dt))
	glide_audio.volume_db = move_toward(glide_audio.volume_db, -4.0 if state == State.DIVE else -9.0 if state == State.GLIDE else -60.0, dt * 90.0)
	glide_audio.pitch_scale = lerpf(glide_audio.pitch_scale, 1.5 if state == State.DIVE else 1.0, 1.0 - exp(-5.0 * dt))
	cam.update_rig(dt, get_global_transform_interpolated().origin, visual.global_rotation.y, flat, state)

func _play(clip: String, blend := 0.15, speed := 1.0, restart := false) -> void:
	if restart:
		anim.stop(true)
	if anim.current_animation != clip or restart:
		anim.play(clip, blend, speed)
	else:
		anim.speed_scale = 1.0
		anim.play(clip, -1, speed)

func _footsteps(speed: float, dt: float, stride: float) -> void:
	_step_dist += speed * dt
	if _step_dist > stride:
		_step_dist = 0.0
		Sfx.play("step%d" % randi_range(1, 4), -15.0, randf_range(0.9, 1.12))
