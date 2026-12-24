class_name CameraRig
extends Node3D
## Chase camera: orbits freely, drifts back behind ROKKO while he moves, avoids walls.

@export var mouse_sensitivity := 0.0024
@export var stick_speed := 2.8
@export var distance := 7.2
@export var height := 1.35
@export var min_pitch := -1.25
@export var max_pitch := 0.55
@export var rest_pitch := -0.26

var yaw := 0.0
var pitch := -0.26
var _idle := 9.0
var _shake := 0.0
var _y := 0.0

@onready var arm: SpringArm3D = $Arm
@onready var camera: Camera3D = $Arm/Camera

func _ready() -> void:
	top_level = true
	_y = get_parent().global_position.y
	arm.add_excluded_object(get_parent().get_rid())

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= e.screen_relative.x * mouse_sensitivity
		pitch = clampf(pitch - e.screen_relative.y * mouse_sensitivity, min_pitch, max_pitch)
		_idle = 0.0

func snap_behind(facing_yaw: float) -> void:
	yaw = facing_yaw
	pitch = rest_pitch
	_y = get_parent().global_position.y

func shake(amount: float) -> void:
	_shake = maxf(_shake, amount)

func update_rig(dt: float, target: Vector3, facing_yaw: float, speed: float, state: int) -> void:
	var stick := Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if stick.length() > 0.05:
		yaw -= stick.x * stick_speed * dt
		pitch = clampf(pitch - stick.y * stick_speed * 0.7 * dt, min_pitch, max_pitch)
		_idle = 0.0
	_idle += dt
	var diving := state == Player.State.DIVE
	var fast := diving or state == Player.State.GLIDE or state == Player.State.CHARGE
	if _idle > (0.5 if fast else 1.1) and speed > 1.0:
		var diff := angle_difference(yaw, facing_yaw)
		# sin() leaves the camera alone when ROKKO runs straight at it.
		yaw += sin(diff) * (2.4 if fast else 1.25) * clampf(speed / 8.0, 0.0, 1.0) * dt
		var look := rest_pitch - (0.42 if diving else 0.10 if state == Player.State.GLIDE else 0.0)
		pitch = lerpf(pitch, look, 1.0 - exp((-3.0 if diving else -0.9) * dt))
	# Vertical follow is softer than horizontal, so jumps do not jerk the view.
	var dy := target.y - _y
	_y += dy * (1.0 - exp(-(6.0 + absf(dy) * 4.0) * dt))
	global_position = Vector3(target.x, _y + height, target.z)
	rotation = Vector3(pitch, yaw, 0)
	var far := distance + (1.4 if fast else 0.0)
	arm.spring_length = lerpf(arm.spring_length, far, 1.0 - exp(-3.0 * dt))
	camera.fov = lerpf(camera.fov, 86.0 if diving else 76.0 if fast else 66.0, 1.0 - exp(-4.0 * dt))
	_shake = maxf(_shake - dt * 1.9, 0.0)
	var s := _shake * _shake * 0.22
	camera.h_offset = randf_range(-s, s)
	camera.v_offset = randf_range(-s, s)
