extends Node
## Progress that has to survive scene changes, plus travel between worlds.

signal rune_collected(id: StringName, count: int)

const HOME := "res://scenes/home_world.tscn"
const HOME_RUNES := 8

var runes := {}
var level_name := ""
var level_tint := Color(0.16, 1.0, 0.5)
## Portal ROKKO last used; the home world puts him back in front of it.
var return_portal: StringName = &""
var intro_seen := false
var altar_woken := false
var travelling := false

func has_rune(id: StringName) -> bool:
	return runes.has(id)

func rune_count() -> int:
	return runes.size()

func collect(id: StringName) -> void:
	if runes.has(id):
		return
	runes[id] = true
	rune_collected.emit(id, runes.size())

func travel(scene_path: String) -> void:
	if travelling:
		return
	travelling = true
	await Hud.fade(1.0, 0.6)
	get_tree().change_scene_to_file(scene_path)
	await get_tree().process_frame
	await get_tree().process_frame
	travelling = false
	Hud.fade(0.0, 0.9)

func reset() -> void:
	runes.clear()
	return_portal = &""
	intro_seen = false
	altar_woken = false
	Hud.refresh()
