extends "res://compat/base.gd"
func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args(); var out := {}
	await new_rig(["D", "WHT", "WHT", "WHT", "WHT", "AMB", "AMB"])
	for h in ["D", "E", "WHT"]:
		wear([h]); rest_pose()
		var e: Node3D = rig.get_node("Waist/Torso/Chest/Neck/Head"); var flat := []; var inv := rig.global_transform.affine_inverse()
		for m: MeshInstance3D in gear.available[h]["head"]:
			if not m.is_visible_in_tree(): continue
			for p in m.mesh.get_faces():
				p = inv * m.global_transform * p; flat.append_array([snappedf(p.x, .0001), snappedf(p.y, .0001), snappedf(p.z, .0001)])
		var he := inv * e.global_position
		out[h] = {"worn": gear.current_for("head"), "head_y": he.y, "tri": flat}
	var f := FileAccess.open(args[0], FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close(); print("DONE ", rejected); quit()
