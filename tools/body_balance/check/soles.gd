extends SceneTree
## 脚の足裏の高さを、本編の機体を全部読んだ状態で測って fit.json の "soles" に入れる。
## 使う型だけを後から読むと、本編はこの高さを今の脚の骨から測り直すため、最大10cmほど違う値になる。ビューワーはこの表で置き換える。
## 使い方: godot --headless --path 本編の写し -s この道具 -- fit.json のパス
func _initialize() -> void:
	var player := CharacterBody3D.new()
	root.add_child(player)
	var rig: Node3D = load("res://scripts/sera_rig.gd").new()
	rig.set_meta("sera_combat_neck_fit", true)
	rig.position.y = 0.195
	player.add_child(rig)
	rig.enable_v107_locomotion()
	await process_frame
	var gear: Variant = rig.equipment_handler
	var path := OS.get_cmdline_user_args()[0]
	var book: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	var soles := {}
	for id: String in gear.bind_sole_heights:
		soles[id] = snappedf(gear.bind_sole_heights[id], 0.000001)
	assert(is_zero_approx(gear.standard_sole_y))
	book["soles"] = soles
	FileAccess.open(path, FileAccess.WRITE).store_string(JSON.stringify(book, " ") + "\n")
	print("SOLES ", soles.size())
	quit()
