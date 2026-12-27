extends "res://compat/base.gd"
# args: 出力 fit.json jobs.json 開始 個数   組み合わせごとに、骨の位置(今と試作)と向きを要所のコマで記録する
const Puppet = preload("res://balance/balance_puppet.gd")
const HR = preload("res://scripts/sera_hand_equipment_rules.gd")
const Claw = preload("res://scripts/sera_claw.gd")
const KEEP := ["Waist","Torso","Chest","Neck","Head","Shoulder","UpperArm","Forearm","Hand","Sword","Shield","Thigh","LowerLeg","Foot"]
var doll: Node3D
var rows: PackedInt32Array
var names := []
var data := PackedFloat32Array()
var clips := []
func note(c: String) -> void:
	doll.mix = 0.0; doll.sync()
	var now: PackedVector3Array = doll._at.duplicate()
	doll.mix = 1.0; doll.sync()
	for i in rows:
		var b: Basis = doll._src[i].global_transform.basis
		for v: Vector3 in [now[i], doll._at[i], b.x, b.y, b.z]:
			data.append(v.x); data.append(v.y); data.append(v.z)
	clips.append(c)
func play(c: String, n: int, step: int, from := 0) -> void:
	for i in n:
		rig._process(DT)
		if i >= from and (i - from) % step == 0: note(c)
func strikes(w: String) -> Array:
	if gear.current_for("arms") == "VSP": return []
	if not HR.combo_for(w).is_empty():
		return rig.twin_arms.combo().stages.map(func(n: String) -> String: return rig.twin_arms.STRIKE_HEAD + n)
	if HR.is_claw(w): return Claw.STRIKES
	return ["melee1", "Melee2", "Melee3"]
func _initialize() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args()
	var jobs: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2])).slice(int(a[3]), int(a[3]) + int(a[4]))
	var file := FileAccess.open(a[0], FileAccess.WRITE)
	doll = Puppet.new(); doll.dry = true; doll.fit = JSON.parse_string(FileAccess.get_file_as_string(a[1])); root.add_child(doll)
	var t0 := Time.get_ticks_msec(); var tw := 0
	for job: Array in jobs:
		var t1 := Time.get_ticks_msec()
		var t: Array = job[0] # head torso arms legs booster wr wl
		if player == null: await new_rig(t)
		else:
			for k in t.size(): gear.select_part(SLOTS[k], t[k], false)
			idle(45)
		tw += Time.get_ticks_msec() - t1
		doll.follow(rig); doll.rebuild(); rows = []; names = []; data = []; clips = []
		for i in doll._src.size():
			var n := String(doll._src[i].name)
			if n.begins_with("BOOSTER_" + gear.current_for("booster")) or n.begins_with("SPLIT_") or n.get_slice("_", 0) in KEEP:
				rows.append(i); names.append(n)
		note("待機")
		if job[1] == "short":
			run(0, 34); note("前進"); run(0, 8, true); play("ブースト", 3, 3); rig.set_moving(false, false, Vector2(0, 1), false)
		else:
			run(0, 30)
			run(0, 32, false, func(i: int) -> void: if i % 4 == 0: note("前進"))
			run(0, 12, true, func(i: int) -> void: if i % 6 == 5: note("ブースト"))
			idle(10)
			for c: String in strikes(gear.current_for("weapon_r")):
				rig.start_strike(c); var last: String = rig.current_clip
				for i in 120:
					rig._process(DT)
					if i % 3 == 0: note("攻撃 " + c)
					if rig.current_clip != last or rig.clip_finished(last): break
				rig.finish_attack(false, false, true)
			idle(10)
			rig.start_guard(); play("ガード", 16, 5, 5); rig.finish_guard(); idle(10)
		var h := JSON.stringify({"ids": t, "worn": SLOTS.map(func(s: String) -> String: return gear.current_for(s)), "bones": names, "clips": clips}).to_utf8_buffer()
		file.store_32(h.size()); file.store_32(data.size() * 4); file.store_buffer(h); file.store_buffer(data.to_byte_array())
	file.close(); print("DONE ", jobs.size(), " ms ", Time.get_ticks_msec() - t0, " swap ", tw); quit()
