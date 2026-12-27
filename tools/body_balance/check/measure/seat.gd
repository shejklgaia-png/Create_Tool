extends "res://compat/base.gd"
# args: 出力 pairs.json 番 組数   頭x・腕x を 胴y に着けた時の、肩・首・頭の骨の位置(胸、首から見た位置)
func _initialize() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args(); var out := {}; var pairs: Array = JSON.parse_string(FileAccess.get_file_as_string(a[1])); var t0 := Time.get_ticks_msec()
	for i in range(int(a[2]), pairs.size(), int(a[3])):
		var h: String = pairs[i][0]; var t: String = pairs[i][1]; var r: String = "WHT" if h in ["D", "E"] else h
		var ids := ["WHT" if h == "C" else h, t, r, "WHT", "WHT", "AMB", "AMB"]
		if player == null: await new_rig(ids)
		else:
			for k in 4: gear.select_part(SLOTS[k], ids[k], false)
		rig._process(DT); rest_pose()
		var c: Node3D = rig.get_node("Waist/Torso/Chest"); var n: Node3D = c.get_node("Neck"); var inv := c.global_transform.affine_inverse()
		var o := []
		for p: Vector3 in [inv * n.global_position, n.global_transform.affine_inverse() * n.get_node("Head").global_position, inv * c.get_node("Shoulder_L").global_position, inv * c.get_node("Shoulder_R").global_position]: o.append_array([p.x, p.y, p.z])
		out[h + "/" + t] = o
	var f := FileAccess.open(a[0], FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close(); print("DONE ", out.size(), " ms ", Time.get_ticks_msec() - t0); quit()
