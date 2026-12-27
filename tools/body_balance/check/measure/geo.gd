extends "res://compat/base.gd"
# args: 出力 ids  全機の部品を、付いている骨の座標で書き出す(姿勢によらない)
func _initialize() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args(); var file := FileAccess.open(a[0], FileAccess.WRITE); var first := true
	for id: String in a[1].split(","):
		var one := id.split(":") # HEAD:D や BOOSTER:SND
		var ids := [id, id, id, id, id, "AMB", "AMB"]
		if one.size() > 1: ids = [one[1] if one[0] == "HEAD" else "WHT", "WHT", "WHT", "WHT", one[1] if one[0] == "BOOSTER" else "WHT", "AMB", "AMB"]
		if first: await new_rig(ids); first = false
		else: wear(ids)
		rest_pose()
		var parts := []; var chunks := []
		for slot: String in SLOTS:
			if (one.size() > 1 and slot != one[0].to_lower()) or gear.current_for(slot) != ids[SLOTS.find(slot)]: continue
			for m in gear.available.get(ids[SLOTS.find(slot)], {}).get(slot, []):
				if not m is MeshInstance3D or m.mesh == null or not m.is_visible_in_tree(): continue
				var on: Node3D = rig.get_node("Waist/Torso/Chest/Neck/Head") if id in ["HEAD:D", "HEAD:E"] else m.get_parent()
				var x: Transform3D = on.global_transform.affine_inverse() * m.global_transform
				var pts: PackedVector3Array = m.mesh.get_faces()
				for i in pts.size(): pts[i] = x * pts[i]
				parts.append([slot, String(on.name), pts.size(), String(m.name)]); chunks.append(pts.to_byte_array())
		var h := JSON.stringify({"id": id, "worn": SLOTS.map(func(s: String) -> String: return gear.current_for(s)), "parts": parts}).to_utf8_buffer()
		file.store_32(h.size()); file.store_buffer(h)
		for c in chunks: file.store_buffer(c)
	file.close(); print("DONE ", rejected); quit()
