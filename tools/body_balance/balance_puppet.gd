extends Node3D
## 頭身をそろえる試作の表示。元の機体(SeraRig)は見えない所で本編のまま動かし、毎コマの姿勢を写して、部位ごとに大きさを変えた写しを見せる。
## 本編の動きの計算、当たり、保存には触れない。fit は fit.json の {型式: [体の倍率, 頭の倍率]}。
const FLOOR := -0.0335 # 本編 sera_equipment.gd の TRAINING_VISIBLE_FLOOR_Y
const LEGS := ["Waist", "Thigh", "LowerLeg", "Foot", "Knee", "KneeArmor", "HipArmor"]
const TORSO := ["Torso", "Chest", "Abdomen"]
var rig: Node3D
var gear: RefCounted
var fit: Dictionary
## 0 = 今の本編、1 = 試作。間の値は、切り替えの途中だけに使う
var mix := 1.0
## 剣と盾を隠す
var bare := false
## 見せる部位だけを挙げる。空なら全部
var only: Array = []
## 計算だけに使う時は、写しを作らない
var dry := false
## 中継ぎの伸び。x = 肩を外へ出す長さ、y = 下げる長さ(m)
var relay := Vector2.ZERO
## 中継ぎの形(relay.json)。{胴の型式: [{paint, mesh, v}]}
var kits := {}
## 腕ごとの伸び(reach.json)。{胴の型式: {face, least, most, arms: {腕の型式: [外装の始まり, 外, 下]}}}
var reach := {}
var plates: Array[MeshInstance3D] = []
## 体のバランスを部位ごとに寄せる値(body.json)。空なら fit の一律の倍率だけを使う。
var shape := {}
## 頭の大きさ。0 = 機体ごとのおすすめ、5 か 6 = その頭身
var heads := 0
var _bone: Array[int] = [] # 付いている骨の番号(部品に重ねた半透明の殻は、部品の親の骨までたどる)
var _palms := {} # 手の骨の番号 → 手のひらの点
var _soles: Array = [] # [足の骨の番号, 元の足裏の点, 変えた後の点]
static var _bent := {} # 変形したメッシュの控え
var _src: Array[Node3D] = []
var _up: PackedInt32Array = []
var _edge: PackedStringArray = [] # 親からの長さに掛ける部位
var _own: PackedStringArray = [] # その先に付く物の部位
var _copy: Array = [] # 見せる写し。骨は null
var _side: Array = [] # 胴の骨に付いた腕の部品(破損した肩)が、縮む時に寄る肩の骨
var _at: PackedVector3Array = []
var _worn: Array = [] # 今着けている型式。ほかの型式の部品と関節は写さない

func follow(target: Node3D) -> void:
	rig = target
	gear = rig.equipment_handler

func factor(slot: String) -> float:
	if not slot in ["head", "torso", "arms", "legs", "booster"]:
		return 1.0
	if not shape.is_empty():
		var type: Dictionary = shape.types.get(gear.current_for(slot), {})
		if type.is_empty() or not slot in ["head", "booster"]:
			return 1.0
		return lerpf(1.0, float(type.head[str(heads if heads > 0 else int(type.group))]) if slot == "head" else _pack(type), mix)
	var pair: Array = fit.get(gear.current_for(slot), [1.0, 1.0])
	return lerpf(1.0, float(pair[1 if slot == "head" else 0]), mix)

## 装備を替えた後に呼ぶ。今見えている部品から、写しを作り直す。
func rebuild() -> void:
	for old in _copy:
		if old != null:
			old.free()
	_worn = []
	for slot in ["head", "torso", "arms", "legs", "booster"]:
		_worn.append(gear.current_for(slot))
	_src.clear(); _up.clear(); _edge.clear(); _own.clear(); _copy.clear(); _side.clear()
	_walk(rig.get_node("Waist"), -1, "legs")
	_plates()
	_at.resize(_src.size())
	_bone.clear()
	for i in _src.size():
		var b := _up[i]
		while b >= 0 and _src[b] is MeshInstance3D: b = _up[b]
		_bone.append(b)
	_feet()
	for i in _src.size():
		if _side[i] is String:
			_side[i] = _src.find(rig.get_node("Waist/Torso/Chest/" + _side[i]))
	sync()

func _walk(node: Node3D, up: int, part: String) -> void:
	var joint := String(node.name)
	if joint.begins_with("SPLIT_") and not joint.get_slice("_", 1) in _worn:
		return
	if joint.begins_with("BOOSTER_") and joint.get_slice("_", 1) != _worn[4]:
		return
	if node is MeshInstance3D and node.has_meta("sera_equipment_set") and node.has_meta("sera_equipment_slot"):
		var at := ["head", "torso", "arms", "legs", "booster"].find(str(node.get_meta("sera_equipment_slot")))
		if at >= 0 and str(node.get_meta("sera_equipment_set")) != _worn[at]:
			return
	var word := joint.get_slice("_", 2) if joint.begins_with("SPLIT_") else joint.get_slice("_", 0)
	var edge := part
	var own := part
	if up >= 0 and part in ["legs", "torso"]:
		if word in LEGS: edge = "legs"; own = "legs"
		elif word in TORSO: edge = "torso"; own = "torso"
		elif word == "Shoulder": edge = "torso"; own = "arms"
		elif word == "Neck": edge = "torso"; own = "head"
		elif word == "BOOSTER": edge = "torso"; own = "booster"
	elif part == "arms" and joint in ["Sword", "Shield"]:
		own = "weapon"
	var copy: MeshInstance3D = null
	var side: Variant = -1
	if dry and node is MeshInstance3D:
		return
	if node is MeshInstance3D:
		var slot := str(node.get_meta("sera_equipment_slot", ""))
		if slot in ["head", "torso", "arms", "legs", "booster"]:
			edge = slot; own = slot
			if slot == "arms" and part == "torso":
				side = "Shoulder_L" if node.get_aabb().get_center().x < 0.0 else "Shoulder_R"
		copy = _twin(node)
		add_child(copy)
	var me := _src.size()
	_src.append(node); _up.append(up); _edge.append(edge); _own.append(own); _copy.append(copy); _side.append(side)
	for child in node.get_children():
		if child is Node3D and not child.is_queued_for_deletion() and not child is Light3D and not child is GPUParticles3D and not child is CPUParticles3D:
			_walk(child, me, own)

static func _twin(m: MeshInstance3D) -> MeshInstance3D:
	var c := MeshInstance3D.new()
	c.name = m.name
	c.mesh = m.mesh
	c.material_override = m.material_override
	c.material_overlay = m.material_overlay
	c.layers = m.layers
	c.cast_shadow = m.cast_shadow
	c.transparency = m.transparency
	c.sorting_offset = m.sorting_offset
	for i in m.get_surface_override_material_count():
		c.set_surface_override_material(i, m.get_surface_override_material(i))
	for p in m.get_property_list():
		if String(p.name).begins_with("instance_shader_parameters/"):
			c.set(p.name, m.get(p.name))
	for key in m.get_meta_list():
		c.set_meta(key, m.get_meta(key))
	return c

## 毎コマ、元の機体が動いた後に呼ぶ。写しはこの親の中の座標で置くので、親を動かすと並べて見せられる。
func sync() -> void:
	for node in _src: # 本編が部品を入れ替えた直後は、写しも作り直す
		if not is_instance_valid(node) or not node.is_inside_tree():
			rebuild()
			return
	if not shape.is_empty() and mix > 0.5:
		_sync_shape()
		return
	var k := {"weapon": 1.0}
	for slot in ["head", "torso", "arms", "legs", "booster"]:
		k[slot] = factor(slot)
	var foot := Vector3((rig.get_parent() as Node3D).global_position.x, FLOOR, (rig.get_parent() as Node3D).global_position.z)
	var seen: Array[bool] = []
	seen.resize(_src.size())
	for i in _src.size():
		var node := _src[i]
		var here := node.global_position
		var up := _up[i]
		seen[i] = node.visible and (up < 0 or seen[up])
		if up < 0:
			_at[i] = foot + (here - foot) * float(k[_edge[i]])
		else:
			_at[i] = _at[up] + (here - _src[up].global_position) * float(k[_edge[i]])
			if String(node.name) in ["Shoulder_L", "Shoulder_R"]:
				_at[i] += _reach(node)
		var copy: MeshInstance3D = _copy[i]
		if copy == null:
			continue
		copy.visible = seen[i] and node.mesh != null and not (bare and _own[i] == "weapon") and (only.is_empty() or _own[i] in only)
		if not copy.visible:
			continue
		var size: float = k[_own[i]]
		if _side[i] >= 0: # 肩の骨を中心に縮める
			_at[i] = _at[_side[i]] + (here - _src[_side[i]].global_position) * size
		if copy.mesh != node.mesh: copy.mesh = node.mesh
		if copy.material_override != node.material_override: copy.material_override = node.material_override
		var turn := node.global_transform.basis
		copy.transform = Transform3D(Basis(turn.x * size, turn.y * size, turn.z * size), _at[i])
	var on: Transform3D = place(rig.get_node("Waist/Torso/Chest"))
	for plate in plates:
		plate.transform = on
		plate.visible = only.is_empty() or "relay" in only

## ---- 体のバランスを寄せる ----
## 首を伸ばす長さ(m)。頭の型で決まる。
func neck() -> float:
	var type: Dictionary = shape.types.get(gear.current_for("head"), {}) if not shape.is_empty() else {}
	return float(type.neck[str(heads if heads > 0 else int(type.group))]) * mix if type.has("neck") else 0.0

## 背負い物は、胸の太さの変化に合わせて一律に。
static func _pack(type: Dictionary) -> float:
	var row: Array = type.core[8]
	return clampf(sqrt(float(row[0]) * float(row[1])), 0.7, 1.25)

const CHAINS := {"core": ["Waist", "Torso", "Chest", "Neck"], "leg": ["Thigh_R", "LowerLeg_R", "Foot_R"], "arm": ["UpperArm_R", "Forearm_R", "Hand_R"]}

func _type(slot: String) -> String:
	var at := ["head", "torso", "arms", "legs", "booster"].find(slot)
	var id: String = _worn[at] if at >= 0 else ""
	return id if shape.types.has(id) and slot in ["torso", "arms", "legs"] else ""

## 寄せる先の関節の位置。ふつうはスカベンジャーと同じ。機体ごとに変える所だけ goal に書いてある。
func _goal(id: String, name_: String) -> Vector3:
	return _v(shape.types[id].get("goal", {}).get(name_, shape.types.PAK.joints[name_]))

static func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

## 基準姿勢の点 p(床から)が、寄せた後にどこへ行くか。[位置, その場の倍率]
## at は付いている骨の位置。左右はこれで決める(すねの内側は中心線を越えるので、点の位置では決めない)。
func _warp(id: String, chain: String, p: Vector3, at: Vector3) -> Array:
	var type: Dictionary = shape.types[id]
	var side := -1.0 if chain != "core" and at.x < 0.0 else 1.0
	p.x *= side
	var along := 0 if chain == "arm" else 1
	var wide := 1 if chain == "arm" else 0
	var names: Array = CHAINS[chain]
	var a: Array[Vector3] = []
	var b: Array[Vector3] = []
	for n: String in names:
		a.append(_v(type.joints[n])); b.append(_goal(id, n))
	if a[0][along] > a[-1][along]:
		a.reverse(); b.reverse()
	var t: float = p[along]
	var last := a.size() - 1
	var g := 0
	while g < last - 1 and t > a[g + 1][along]:
		g += 1
	var slope: float = (b[g + 1][along] - b[g][along]) / (a[g + 1][along] - a[g][along])
	var w := clampf((t - a[g][along]) / (a[g + 1][along] - a[g][along]), 0.0, 1.0)
	var from := a[g].lerp(a[g + 1], w)
	var to := b[g].lerp(b[g + 1], w)
	var out := Vector3.ZERO
	if t < a[0][along]:
		slope = clampf(slope, 0.6, 1.05 if chain == "core" else 1.6)
		out[along] = b[0][along] + (t - a[0][along]) * slope
	elif t > a[last][along]:
		slope = clampf(slope, 0.6, 1.05 if chain == "core" else 1.6)
		out[along] = b[last][along] + (t - a[last][along]) * slope
	else:
		out[along] = to[along]
	var knots: Array = shape.knots[chain]
	var rows: Array = type[chain]
	var u := clampf((out[along] - float(knots[0])) / (float(knots[1]) - float(knots[0])), 0.0, rows.size() - 1.0)
	var r := mini(int(u), rows.size() - 2)
	var size := Vector3.ONE * slope
	size[wide] = lerpf(rows[r][0], rows[r + 1][0], u - r)
	size.z = lerpf(rows[r][1], rows[r + 1][1], u - r)
	if chain == "core":
		from.x = 0.0; to.x = 0.0
	for c: int in [wide, 2]:
		out[c] = to[c] + (p[c] - from[c]) * size[c]
	out.x *= side
	return [out, size]

## 骨の名前と部位から、どの連なりで測るか。手と足は1つの倍率なので別。
static func _chain(bone: String, slot: String) -> String:
	if slot == "arms" and bone != "Chest": return "arm"
	if slot == "legs" and bone != "Waist": return "leg"
	return "core"

func _block(id: String, bone: String) -> Vector3:
	return _v(shape.types[id].foot) if bone.begins_with("Foot") else Vector3.ONE * float(shape.types[id].hand)

static func _tip(bone: String) -> bool:
	return bone.begins_with("Foot") or bone.begins_with("Hand") or bone.contains("Digit") or bone.contains("Thumb") or bone.contains("Toe")

## 親の骨から見た off が、寄せた後にどうなるか。
func _step(i: int, off: Vector3) -> Vector3:
	var name_ := String(_src[i].name)
	var bone := String(_src[_up[i]].name)
	var slot := _edge[i]
	var id := _type(slot)
	if slot == "head" and name_ == "Head":
		return off * factor(slot) + Vector3.UP * neck()
	if slot in ["head", "booster"]:
		return off * factor(slot)
	if id == "":
		return off
	var here: Dictionary = shape.types[id].joints
	var pak: Dictionary = shape.types.PAK.joints
	if _palms.has(_up[i]) and _own[i] == "weapon": # 武器は大きさを変えず、手のひらが動いた分だけ動かす
		var palm: Vector3 = _palms[_up[i]]
		return off + palm * (_block(id, "Hand") - Vector3.ONE)
	if _tip(bone):
		return off * _block(id, "Foot" if slot == "legs" else "Hand")
	if name_.get_slice("_", 0) in ["Waist", "Torso", "Chest", "Neck", "Shoulder", "UpperArm", "Forearm", "Hand", "Thigh", "LowerLeg", "Foot"] and pak.has(bone):
		var plain := _goal(id, name_) - _goal(id, bone)
		plain.x *= float(shape.types[id].narrow.get(name_.get_slice("_", 0), 1.0))
		var other := _worn[0 if name_ == "Neck" else 2] as String
		if name_ in ["Neck", "Shoulder_L", "Shoulder_R"] and shape.types.has(other):
			return plain
		var size: Vector3 = _warp(id, _chain(bone, slot), _v(here[bone]), _v(here[bone]))[1]
		return plain + size * (off - _v(here[name_]) + _v(here[bone]))
	if not here.has(bone):
		return off
	var chain := _chain(bone, slot)
	var root_: Vector3 = _v(here[bone])
	if here.has(name_):
		var q := _warp(id, chain, _v(here[name_]), root_)
		return q[0] - _warp(id, chain, root_, root_)[0] + q[1] * (off - _v(here[name_]) + root_)
	return _warp(id, chain, root_ + off, root_)[0] - _warp(id, chain, root_, root_)[0]

func _bend(node: MeshInstance3D, bone: Node3D, slot: String) -> Mesh:
	var id := _type(slot)
	var joint := String(bone.name)
	var on := bone.global_transform.affine_inverse() * node.global_transform
	var key := "%d/%s/%s" % [node.mesh.get_instance_id(), id, joint]
	if _bent.has(key):
		return _bent[key]
	var tip := _tip(joint)
	var chain := _chain(joint, slot)
	var root_ := Vector3.ZERO if tip else _v(shape.types[id].joints[joint])
	var new_root: Vector3 = Vector3.ZERO if tip else _warp(id, chain, root_, root_)[0]
	var made := ArrayMesh.new()
	for s in node.mesh.get_surface_count():
		var data := node.mesh.surface_get_arrays(s)
		var at: PackedVector3Array = data[Mesh.ARRAY_VERTEX]
		var up: PackedVector3Array = data[Mesh.ARRAY_NORMAL] if data[Mesh.ARRAY_NORMAL] != null else PackedVector3Array()
		for i in at.size():
			var p := on * at[i]
			var size := Vector3.ONE
			if tip:
				size = _block(id, "Foot" if slot == "legs" else "Hand")
				p *= size
			else:
				var q := _warp(id, chain, root_ + p, root_)
				p = q[0] - new_root
				size = q[1]
			at[i] = p
			if i < up.size():
				up[i] = ((on.basis * up[i]) / size).normalized()
		data[Mesh.ARRAY_VERTEX] = at
		if not up.is_empty(): data[Mesh.ARRAY_NORMAL] = up
		var kept: int = node.mesh.surface_get_format(s) & (0xfff << Mesh.ARRAY_FORMAT_CUSTOM_BASE)
		made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, data, [], {}, kept)
		made.surface_set_material(s, node.mesh.surface_get_material(s))
	for key_ in node.mesh.get_meta_list(): made.set_meta(key_, node.mesh.get_meta(key_))
	_bent[key] = made
	return made

## 足裏の点。寄せた後も、元と同じ高さで床に付くように使う。
func _feet() -> void:
	_soles.clear()
	_palms.clear()
	if not shape.is_empty() and _type("arms") != "":
		for i in _src.size():
			if not String(_src[i].name) in ["Hand_L", "Hand_R"]: continue
			var box := AABB()
			var found := false
			for m in _src[i].find_children("*", "MeshInstance3D", true, false):
				if m.mesh == null or not m.visible or str(m.get_meta("sera_equipment_slot", "")) != "arms" or str(m.get_meta("sera_equipment_set", "")) != _worn[2]: continue
				var here: AABB = (_src[i].global_transform.affine_inverse() * m.global_transform) * m.get_aabb()
				box = box.merge(here) if found else here
				found = true
			if found: _palms[i] = box.get_center()
	if shape.is_empty() or _type("legs") == "":
		return
	var size := _v(shape.types[_type("legs")].foot)
	for i in _src.size():
		if not String(_src[i].name) in ["Foot_L", "Foot_R"]: continue
		var pts := PackedVector3Array()
		for m in rig.find_children("*", "MeshInstance3D", true, false):
			if m.mesh == null or not m.is_visible_in_tree() and rig.is_visible_in_tree() or not _src[i].is_ancestor_of(m) or str(m.get_meta("sera_equipment_set", "")) != _worn[3]: continue
			var on: Transform3D = _src[i].global_transform.affine_inverse() * m.global_transform
			var all_: PackedVector3Array = m.mesh.get_faces()
			for dir: Vector3 in [Vector3(0, -1, 0), Vector3(0, -1, 1), Vector3(0, -1, -1), Vector3(1, -1, 0), Vector3(-1, -1, 0), Vector3(1, -1, 1), Vector3(-1, -1, 1), Vector3(1, -1, -1), Vector3(-1, -1, -1), Vector3(0, -0.4, 1), Vector3(0, -0.4, -1)]:
				var most := -INF
				var best := Vector3.ZERO
				for p in all_:
					var d := (on * p).dot(dir)
					if d > most: most = d; best = on * p
				if most > -INF: pts.append(best)
		var after := PackedVector3Array()
		for p in pts: after.append(p * size)
		_soles.append([i, pts, after])

func _sync_shape() -> void:
	var seen: Array[bool] = []
	seen.resize(_src.size())
	for i in _src.size():
		var node := _src[i]
		var up := _up[i]
		seen[i] = node.visible and (up < 0 or seen[up])
		if up < 0:
			_at[i] = node.global_position
			continue
		var turn := _src[up].global_transform.basis.orthonormalized()
		var off := turn.inverse() * (node.global_position - _src[up].global_position)
		if _copy[i] != null and _type(_own[i]) != "" and _bendable(i):
			_at[i] = _at[_bone[i]]
		else:
			_at[i] = _at[up] + turn * _step(i, off)
	var was := INF
	var now := INF
	for foot: Array in _soles:
		var turn := _src[foot[0]].global_transform.basis.orthonormalized()
		for p: Vector3 in foot[1]: was = minf(was, _src[foot[0]].global_position.y + (turn * p).y)
		for p: Vector3 in foot[2]: now = minf(now, _at[foot[0]].y + (turn * p).y)
	var lift := Vector3.UP * (was - now) if was < INF else Vector3.ZERO
	for i in _src.size():
		_at[i] += lift
	for i in _src.size():
		var copy: MeshInstance3D = _copy[i]
		if copy == null: continue
		var node: MeshInstance3D = _src[i]
		copy.visible = seen[i] and node.mesh != null and not (bare and _own[i] == "weapon") and (only.is_empty() or _own[i] in only)
		if not copy.visible: continue
		if copy.material_override != node.material_override: copy.material_override = node.material_override
		if _type(_own[i]) != "" and _bendable(i):
			var mesh := _bend(node, _src[_bone[i]], _own[i])
			if copy.mesh != mesh: copy.mesh = mesh
			copy.transform = Transform3D(_src[_bone[i]].global_transform.basis.orthonormalized(), _at[i])
		else:
			if copy.mesh != node.mesh: copy.mesh = node.mesh
			var size := factor(_own[i])
			var turn := node.global_transform.basis
			copy.transform = Transform3D(Basis(turn.x * size, turn.y * size, turn.z * size), _at[i])
			if _own[i] == "head" and neck() > 0.0 and _bone[i] >= 0 and _src[_bone[i]].name == "Neck": # 首の部品は、上の端が頭に付いていくように伸ばす
				var up := _src[_bone[i]].global_transform.basis.y.normalized()
				var top: float = (_src[_bone[i]].global_transform.affine_inverse() * node.global_transform * node.get_aabb()).end.y * size
				var more := 1.0 + neck() / maxf(top, 0.02)
				var pull := Basis(up * up.x, up * up.y, up * up.z) * (more - 1.0) # 首の向きにだけ伸ばす
				var grow := Basis(Vector3.RIGHT + pull.x, Vector3.UP + pull.y, Vector3.BACK + pull.z)
				var from := _at[_bone[i]]
				copy.transform = Transform3D(grow * copy.transform.basis, from + grow * (copy.transform.origin - from))

func _bendable(i: int) -> bool:
	if _bone[i] < 0: return false
	var bone := String(_src[_bone[i]].name)
	return _tip(bone) or shape.types[_type(_own[i])].joints.has(bone)

## この写しは武器か
func holds(copy: MeshInstance3D) -> bool:
	return _own[_copy.find(copy)] == "weapon"

## 骨や部品の、見せている位置。無ければ元の位置。
func place(node: Node3D) -> Transform3D:
	var i := _src.find(node)
	if i < 0: return node.global_transform
	return Transform3D(node.global_transform.basis.orthonormalized(), _at[i])

## 中継ぎが肩を運ぶ向きと長さ。胸から見て真横へ出し、下げる。
func _reach(node: Node3D) -> Vector3:
	var chest: Basis = (rig.get_node("Waist/Torso/Chest") as Node3D).global_transform.basis.orthonormalized()
	var side := -1.0 if String(node.name) == "Shoulder_L" else 1.0
	return chest.x * side * relay.x * mix - chest.y * relay.y * mix

## 中継ぎの部品を、今の伸びに合わせて作る。材質は、着けている胴の部品の物を使う。
func _plates() -> void:
	for old in plates:
		old.free()
	plates.clear()
	if relay.x <= 0.0 or mix < 0.5 or not kits.has(_worn[1]):
		return
	var room: Dictionary = reach[_worn[1]] # 腕の外装が始まる所まで開く
	var step := Vector3(relay.x - 0.08, -relay.y, 0.0)
	if room.arms.has(_worn[2]):
		step.x = clampf(float(room.arms[_worn[2]][0]) + relay.x - 0.004 - float(room.face), float(room.least), float(room.most))
	for group: Dictionary in kits[_worn[1]]:
		var paint: Material = null
		for copy: MeshInstance3D in _copy:
			if copy != null and (String(copy.name).ends_with("_torso__Chest__" + str(group.mesh)) or String(copy.name) == str(group.mesh)):
				paint = copy.material_override if copy.material_override != null else copy.get_active_material(0)
		var data: Array = group.v
		var at := PackedVector3Array()
		var uv := PackedVector2Array()
		var up := PackedVector3Array()
		for side in [1.0, -1.0]:
			for i in range(0, data.size(), 18):
				var p: Array[Vector3] = []
				var q: Array[Vector2] = []
				for k in 3:
					var o: int = i + k * 6
					var w := float(data[o + 3]) / 1000.0
					var here := Vector3(data[o], data[o + 1], data[o + 2]) / 10000.0 + step * w
					p.append(Vector3(here.x * side, here.y, here.z))
					q.append(Vector2(data[o + 4], data[o + 5]) / 100000.0)
				if side > 0.0: # 表は時計回り
					p.reverse(); q.reverse()
				var n := (p[2] - p[0]).cross(p[1] - p[0]).normalized()
				for k in 3:
					at.append(p[k]); uv.append(q[k]); up.append(n)
		var made := []
		made.resize(Mesh.ARRAY_MAX)
		made[Mesh.ARRAY_VERTEX] = at
		made[Mesh.ARRAY_NORMAL] = up
		made[Mesh.ARRAY_TEX_UV] = uv
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, made)
		var plate := MeshInstance3D.new()
		plate.name = "RELAY_%s__%s" % [_worn[1], group.paint]
		plate.mesh = mesh
		plate.material_override = paint
		add_child(plate)
		plates.append(plate)
