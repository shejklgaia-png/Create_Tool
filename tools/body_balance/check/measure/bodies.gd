extends "res://compat/base.gd"
# args: out.bin ids(comma)   基準姿勢で全機の見えている部品を、部位と骨の名前つきで書き出す
func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var file := FileAccess.open(args[0], FileAccess.WRITE)
	var first := true
	for id: String in args[1].split(","):
		var ids := [id, id, id, id, "WHT", "NONE", "NONE"]
		if first:
			await new_rig(ids)
			first = false
		else:
			wear(ids)
		rest_pose()
		var lift: float = gear.neck_seat_y(gear.current_for("head"), gear.current_for("torso"))
		var inv := rig.global_transform.affine_inverse()
		var shown := []
		var chunks := []
		for m: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
			if m.mesh == null or not m.is_visible_in_tree() or not m.has_meta("sera_equipment_slot"):
				continue
			if m.get_meta("sera_equipment_slot") in ["booster", "weapon_r", "weapon_l"]:
				continue
			var pts: PackedVector3Array = m.mesh.get_faces()
			var x := inv * m.global_transform
			for i in pts.size():
				pts[i] = x * pts[i]
			shown.append([m.get_meta("sera_equipment_slot"), m.get_meta("sera_equipment_set", ""), String(m.get_parent().name), pts.size(), String(m.name)])
			chunks.append(pts.to_byte_array())
		var joints := {}
		for b: Node3D in rig.bones.values():
			var p := inv * b.global_position
			joints[String(b.name)] = [p.x, p.y, p.z]
		for b: Node3D in rig.get_node("Waist").find_children("*", "Node3D", true, false):
			if not b is MeshInstance3D and not joints.has(String(b.name)):
				var p := inv * b.global_position
				joints[String(b.name)] = [p.x, p.y, p.z]
		var head := JSON.stringify({"id": id, "worn": SLOTS.map(func(s: String) -> String: return gear.current_for(s)), "lift": lift, "parts": shown, "joints": joints}).to_utf8_buffer()
		file.store_32(head.size()); file.store_buffer(head)
		for c: PackedByteArray in chunks:
			file.store_buffer(c)
	file.close()
	print("DONE REJECTED ", rejected)
	quit()
