extends "res://compat/base.gd"
# args: 出力 pairs.json 番 組数   背部x を 胴y に着けた時の、背部の付け根(胸から見た位置と向き)
func _initialize() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args(); var out := {}; var pairs: Array = JSON.parse_string(FileAccess.get_file_as_string(a[1])); var last := ""
	for i in range(pairs.size() * int(a[2]) / int(a[3]), pairs.size() * (int(a[2]) + 1) / int(a[3])):
		var b: String = pairs[i][0]; var t: String = pairs[i][1]
		if player == null: await new_rig(["WHT", t, "WHT", "WHT", b, "AMB", "AMB"])
		else:
			if t != last: gear.select_part("torso", t, false)
			gear.select_part("booster", b, false)
		last = t; rig._process(DT); rest_pose()
		var c: Node3D = rig.get_node("Waist/Torso/Chest"); var n: Node3D = c.get_node_or_null("BOOSTER_" + b)
		if n == null or gear.current_for("booster") != b: continue
		var x := c.global_transform.affine_inverse() * n.global_transform; var o := []
		for p: Vector3 in [x.origin, x.basis.x, x.basis.y, x.basis.z]: o.append_array([p.x, p.y, p.z])
		out[b + "/" + t] = o
	var f := FileAccess.open(a[0], FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close(); print("DONE ", out.size()); quit()
