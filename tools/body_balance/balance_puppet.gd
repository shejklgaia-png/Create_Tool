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
