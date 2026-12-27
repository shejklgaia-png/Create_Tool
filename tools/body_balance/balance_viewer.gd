extends Node3D
## 「頭身をそろえる試作」のビューワー。機体はゲーム本編の SeraRig をそのまま動かし(見えない所に置く)、
## 見せるのは balance_puppet.gd の写し。写しは「今の本編」と「試作」を選べ、並べて比べることもできる。
## 枠線と照明も本編の描画。パーツは型ごとの pack を、選ばれた時に読む。
const Rig = preload("res://scripts/sera_rig.gd")
const ViewEdges = preload("res://scripts/sera_view_edges.gd")
const Lighting = preload("res://scripts/sera_part_preview_lighting.gd")
const NexusPose = preload("res://scripts/sera_nexus_exhibit_pose.gd")
const VespaPose = preload("res://scripts/sera_vespa_pose.gd")
const HandRules = preload("res://scripts/sera_hand_equipment_rules.gd")
const Claw = preload("res://scripts/sera_claw.gd")
const VespaPunch = preload("res://scripts/sera_vespa_punch.gd")
const Puppet = preload("res://balance_puppet.gd")
const SLOTS := ["head", "torso", "arms", "legs", "booster", "weapon_r", "weapon_l"]
const DT := 1.0 / 60.0
## スカベンジャーの頭頂とあごの高さ(床から)。fit.json の "goal"
var goal := [1.925, 1.619]
var fit: Dictionary
var soles: Dictionary # {脚の型式: 足裏の高さ}(check/soles.gd)
var lazy := true # 選ばれた型だけを読む。false は確かめる時だけ
var heads: Dictionary # {頭の型式: [頭の骨から頭頂, 頭の骨からあご]}
var player: CharacterBody3D
var rig: Node3D
var gear: RefCounted
var dolls: Array[Node3D] = [] # 0 = 主役、1 = 並べる時の「今」
var stage: Node3D
var ink: Node3D
var camera: Camera3D
var floor_grid: MeshInstance3D
var lines: Array[MeshInstance3D] = []
var mark: MeshInstance3D
var marked := {}
var clip := "nexus"
var playing := true
var speed := 1.0
var step := 0 # 今の動作に入ってからのコマ数
var rest := 0
var beside := false
var guides := true
var floor_on := true
var frozen := false
var yaw := 30.0
var pitch := 4.0
var zoom := 1.0
var pan := Vector2.ZERO
var centre := 1.02
var tall := 2.5
var touches := {}
var drag := false
var window: JavaScriptObject
var callback: JavaScriptObject
var report := 0.0
var slide := Vector2.ZERO
var busy := false
var span := 1.4 # 並べる時の間隔。機体の幅から決める
var top := 2.2 # 耳や角まで入れた高さ

func _ready() -> void:
	process_priority = -10
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://fit.json"))
	fit = data.fit
	heads = data.heads
	goal = data.goal
	soles = data.soles
	var body := {}
	if FileAccess.file_exists("res://body.json"): # 体のバランスを部位ごとに寄せる版(r3)
		body = JSON.parse_string(FileAccess.get_file_as_string("res://body.json"))
		goal = [1.619, 1.046]
	Lighting.install(self)
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.near = 0.01
	camera.far = 60.0
	add_child(camera)
	camera.make_current()
	floor_grid = _grid()
	add_child(floor_grid)
	for k in 2:
		lines.append(_line(goal[k], [Color("#d8322f"), Color("#1f6fd0")][k]))
		add_child(lines[k])
	mark = _dot()
	add_child(mark)
	stage = Node3D.new()
	stage.set_meta("sera_graphics_outline_category", "part")
	add_child(stage)
	for k in 2:
		var doll: Node3D = Puppet.new()
		doll.name = ["Trial", "Now"][k]
		doll.fit = fit
		doll.shape = body
		doll.mix = 1.0 - k
		stage.add_child(doll)
		dolls.append(doll)
	dolls[1].visible = false
	ink = ViewEdges.new()
	stage.add_child(ink)
	get_viewport().size_changed.connect(_view)
	_view()
	var asked := OS.get_cmdline_user_args()
	if not asked.is_empty():
		_still(asked)
		return
	if OS.has_feature("web"):
		window = JavaScriptBridge.get_interface("window")
		callback = JavaScriptBridge.create_callback(_command)
		window.balanceCommand = callback
		window.balanceReady("{}")

## 初めの1体。型ごとの読み込みは、本編の戦闘と同じ「頼まれた型だけ」の仕組みを使う。
func _begin(ids: Array) -> void:
	for i in 2: # 枠線の準備が終わってから機体を作る(グレイブの絵を待つ間に割り込まれると、枠線が付かない)
		await get_tree().process_frame
	player = CharacterBody3D.new()
	player.visible = false
	add_child(player)
	rig = Rig.new()
	rig.set_meta("sera_combat_neck_fit", true)
	var request := {}
	for k in SLOTS.size():
		request[SLOTS[k]] = ids[k]
	# 本編の「後から読む」仕組みでは、つま先に関節がある脚(オレンジ)は足せず、グレイブの頭は3cmほどずれる。初めの1体で読んでおく。
	request["legs"] = "ORG"
	request["head"] = "E"
	if lazy:
		rig.set_meta("sera_quad_restore_request", request)
	rig.position.y = 0.195
	player.add_child(rig)
	rig.enable_v107_locomotion()
	await get_tree().process_frame
	rig.set_process(false)
	gear = rig.equipment_handler

func _wear(ids: Array) -> void:
	busy = true
	if rig == null:
		await _begin(ids)
	else:
		_calm()
		rig.finish_attack(false)
		_idle(1)
	for k in SLOTS.size():
		gear.select_part(SLOTS[k], ids[k], false)
	var legs: String = gear.current_for("legs")
	if soles.has(legs): # 後から読んだ脚は、本編の測り直しが合わない
		gear.bind_sole_heights[legs] = float(soles[legs])
		gear._apply_legs_grounding(legs)
	for i in 3: # 外した部品が消えるのを待つ
		rig._process(DT)
		await get_tree().process_frame
	_idle(40)
	_dress()
	for doll in dolls:
		doll.follow(rig)
		doll.rebuild()
	span = _width()
	busy = false
	_tell(ids)

## 着せた後、写しを作る前に呼ぶ。shoulder_relay のビューワーが使う。
func _dress() -> void:
	pass

## 立ち姿の横幅(武器は数えない)に、少しの間を足した長さ。高さも測る。
func _width() -> float:
	_nexus()
	dolls[1].sync()
	var most := 0.4
	top = 2.0
	for part in dolls[1].get_children():
		if part is MeshInstance3D and part.visible and part.mesh != null and not dolls[1].holds(part):
			var box: AABB = part.transform * part.get_aabb()
			most = maxf(most, maxf(absf(box.position.x), absf(box.end.x)))
			top = maxf(top, box.end.y)
	_idle(2)
	return clampf(most * 2.0 + 0.12, 1.15, 2.2)

## 今の組の身長と頭身を、基準姿勢の骨の位置と頭の実測から出す。
func _tell(ids: Array) -> void:
	gear.attachment_runtime.restore()
	gear.split_joints.restore()
	var kept := {}
	for uid in rig.bones:
		var bone: Node3D = rig.bones[uid]
		kept[uid] = bone.transform
		bone.quaternion = Quaternion.IDENTITY
		bone.position = rig.bind_positions[uid]
	gear.refresh_r24_motion(false)
	var doll := dolls[0]
	var before: float = doll.mix
	var size := []
	var head: Node3D = rig.get_node("Waist/Torso/Chest/Neck/Head")
	var id: String = gear.current_for("head")
	var soles: Dictionary = gear.get_active_foot_heights()
	var sole := minf(float(soles["L"]), float(soles["R"])) + rig.position.y
	for m in 2:
		doll.mix = m
		doll.sync()
		var stand: float = sole + (Puppet.FLOOR - sole) * (1.0 - (doll.factor("legs") if doll.shape.is_empty() else 1.0)) # 足の裏も脚と一緒に縮む
		var at: float = doll.place(head).origin.y - stand
		if heads.has(id):
			var k: float = doll.factor("head")
			size.append([at + heads[id][0] * k, at + heads[id][1] * k])
		else:
			size.append([0.0, 0.0])
	doll.mix = before
	for uid in kept:
		rig.bones[uid].transform = kept[uid]
	gear.refresh_r24_motion(false)
	_idle(2)
	var worn := SLOTS.map(func(s: String) -> String: return gear.current_for(s))
	var own: bool = not gear.current_for("weapon_r") in ["AMB"]
	if window != null:
		window.balanceWorn(JSON.stringify({"asked": ids, "worn": worn, "size": size, "own": own}))
	else:
		print("WORN ", worn, " ", size)

func _calm() -> void:
	gear.attachment_runtime.restore()
	rig.finish_attack(false, false, true)
	rig.finish_guard()
	rig.finish_side_step(false)
	slide = Vector2.ZERO

func _idle(n: int) -> void:
	for i in n:
		rig.set_moving(false, false, Vector2(0, 1), false)
		rig._process(DT)

func strikes() -> Array:
	var w: String = gear.current_for("weapon_r")
	if gear.current_for("arms") == "VSP":
		return VespaPunch.CLIPS
	if not HandRules.combo_for(w).is_empty():
		return rig.twin_arms.combo().stages.map(func(n: String) -> String: return rig.twin_arms.STRIKE_HEAD + n)
	return Claw.STRIKES if HandRules.is_claw(w) else ["melee1", "Melee2", "Melee3"]

func _play(wanted: String) -> void:
	clip = wanted
	step = 0
	rest = 0
	_calm()
	_idle(20)
	if clip == "nexus":
		_nexus()
	elif clip.begins_with("strike"):
		_strike()
	elif clip == "guard":
		rig.start_guard()

func _strike() -> void:
	var list := strikes()
	var name: String = list[mini(int(clip.trim_prefix("strike")) - 1, list.size() - 1)]
	if gear.current_for("arms") == "VSP":
		rig.start_vespa_motion(name, false)
	else:
		rig.start_strike(name)

## 1コマ進める。
func _advance(delta: float) -> void:
	match clip:
		"nexus":
			return
		"wait":
			rig.set_moving(false, false, Vector2(0, 1), false)
		"front", "back", "left", "right", "boost":
			var a := deg_to_rad({"front": 0.0, "boost": 0.0, "back": 180.0, "right": 90.0, "left": -90.0}[clip])
			var v: Vector3 = rig.v107_move_velocity(Vector3(sin(a), 0, -cos(a)) * 4.0625, 4.0625, delta, clip == "boost")
			rig.set_moving(true, clip == "boost", Vector2(sin(a), cos(a)), false)
			rig.set_run_gait_speed(v.length())
			slide += Vector2(v.x, v.z) * delta
	rig._process(delta)
	step += 1
	if clip.begins_with("strike"):
		var last: String = rig.current_clip
		if rest > 0:
			rest += 1
			if rest > 50:
				rest = 0
				step = 0
				_strike()
		elif rig.clip_finished(last) or step > 240:
			rig.finish_attack(false, false, true)
			rest = 1

## ネクサスの立ち姿(command_nexus.gd と同じ順番)。
func _nexus() -> void:
	gear.attachment_runtime.restore()
	gear.split_joints.restore()
	var legs: String = gear.current_for("legs")
	var turns: Dictionary = NexusPose.LEGS["WHT" if legs in ["D02", "VSP", "NEON"] else legs]["rotations"]
	rig.bones[rig.RUN_ROOT_BONE_UUID].position = rig.bind_positions[rig.RUN_ROOT_BONE_UUID]
	for bone: Node3D in rig.bones.values():
		var joint := String(bone.name)
		if turns.has(joint):
			bone.quaternion = turns[joint]
		elif legs == "VSP" and VespaPose.EXHIBIT.has(joint):
			bone.quaternion = VespaPose.EXHIBIT[joint]
		elif NexusPose.UPPER.has(joint):
			bone.quaternion = NexusPose.UPPER[joint]
	gear.refresh_r24_motion(false)
	var soles: Dictionary = gear.get_active_foot_heights()
	rig.position.y = Puppet.FLOOR - minf(float(soles["L"]), float(soles["R"]))

func _process(delta: float) -> void:
	if rig == null or busy:
		return
	if playing and not frozen:
		_advance(minf(delta, 1.0 / 20.0) * speed)
	_show()
	report += delta
	if window != null and report > 0.12:
		report = 0.0
		window.balanceState(JSON.stringify({"clip": clip, "playing": playing, "trial": dolls[0].mix > 0.5, "beside": beside, "yaw": fposmod(yaw, 360.0), "split": _split()}))

func _show() -> void:
	var apart := _split()
	var right := camera.global_transform.basis.x
	right.y = 0.0
	right = right.normalized()
	for k in 2:
		if dolls[k].visible:
			dolls[k].sync()
	dolls[0].position = right * apart * 0.5
	dolls[1].position = -right * apart * 0.5
	(floor_grid.material_override as ShaderMaterial).set_shader_parameter("shift", Vector2(fposmod(slide.x, 0.5), fposmod(slide.y, 0.5)))
	mark.visible = not marked.is_empty() and rig.has_node(marked.bone)
	if window != null:
		for line in lines: # 食い込みを寄って見る時は、目安線を出さない
			line.visible = guides and marked.is_empty()
	if mark.visible:
		var on: Node3D = rig.get_node(marked.bone)
		var at: Transform3D = dolls[0].place(on)
		mark.global_position = dolls[0].position + at.origin + at.basis * (marked.at * dolls[0].factor(marked.slot))

func _split() -> float:
	return 0.0 if not beside else span if marked.is_empty() else minf(span, 1.3)

func _command(args: Array) -> void:
	var value: Variant = args[1] if args.size() > 1 else null
	match str(args[0]):
		"pack":
			ProjectSettings.load_resource_pack(str(value), false)
		"wear":
			var ids: Array = JSON.parse_string(str(value))
			if not marked.is_empty():
				marked = {}
				clip = "nexus"
				playing = true
				_whole()
			await _wear(ids)
			_play(clip)
			_frame()
			_view()
		"example": # {ids, clip, step, bone, at, slot, yaw, pitch, tall, centre}
			var e: Dictionary = JSON.parse_string(str(value))
			await _example(e)
		"clip":
			if not marked.is_empty():
				marked = {}
				_whole()
			playing = true
			_play(str(value))
		"play":
			playing = bool(value)
		"step":
			playing = false
			for i in int(value):
				_advance(DT)
		"speed":
			speed = clampf(float(value), 0.1, 1.0)
		"trial":
			dolls[0].mix = 1.0 if bool(value) else 0.0
		"heads":
			for doll in dolls:
				doll.heads = int(value)
			_tell([])
			_play(clip)
		"beside":
			beside = bool(value)
			dolls[1].visible = beside
			if beside:
				dolls[0].mix = 1.0
			_view()
		"weapon":
			for doll in dolls:
				doll.bare = not bool(value)
		"outline":
			ink.set_contour_enabled(bool(value))
		"lines":
			guides = bool(value)
		"floor":
			floor_grid.visible = bool(value)
		"zoom":
			zoom = clampf(zoom * float(value), 0.6, 8.0)
			_view()
		"view":
			yaw = float(value)
			pitch = 0.0
			_view()
		"reset":
			_whole()

func _whole() -> void:
	yaw = 30.0
	pitch = 4.0
	zoom = 1.0
	pan = Vector2.ZERO
	_frame()
	_view()

## 全身が、上の向きのボタンに隠れずに入る高さ。
func _frame() -> void:
	tall = top * 1.17 + 0.18
	centre = tall * 0.5 - 0.15

## 食い込みの例: その組を着せ、食い込む瞬間まで動かして止め、寄って見せる。
func _example(e: Dictionary) -> void:
	await _wear(e.ids)
	playing = false
	_play(str(e.clip))
	for i in int(e.step):
		_advance(DT)
	marked = {"bone": e.bone, "at": Vector3(e.at[0], e.at[1], e.at[2]), "slot": e.slot} if e.has("bone") else {}
	yaw = float(e.yaw)
	pitch = float(e.get("pitch", 6.0))
	zoom = 1.0
	pan = Vector2.ZERO
	tall = float(e.get("tall", 1.5))
	_show()
	centre = mark.global_position.y if e.has("bone") else 1.02
	centre = clampf(centre, tall * 0.5 - 0.15, 3.0)
	_view()

func _view() -> void:
	var turn := Basis.from_euler(Vector3(deg_to_rad(-pitch), deg_to_rad(yaw + 180.0), 0))
	var size := get_viewport().get_visible_rect().size
	var aspect := size.x / maxf(size.y, 1.0)
	var wide := tall * (0.7 if tall > 2.0 else 0.95) + _split() if not beside else _split() * 2.0 + 0.05
	camera.size = maxf(tall, wide / maxf(aspect, 0.1)) / zoom
	camera.transform = Transform3D(turn, Vector3(0, centre, 0) + turn.x * pan.x + turn.y * pan.y + turn.z * 20.0)
	for line in lines: # 引いて見ても消えないよう、画面で2画素の太さを保つ
		line.rotation.y = deg_to_rad(yaw + 180.0)
		line.scale.y = maxf(camera.size / maxf(size.y, 1.0) * 2.0 / 0.008, 0.2)

func _line(height: float, tint: Color) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(6.0, 0.008, 0.002)
	var paint := StandardMaterial3D.new()
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	paint.albedo_color = Color(tint, 0.75)
	paint.no_depth_test = true
	node.mesh = box
	node.material_override = paint
	node.position.y = height + Puppet.FLOOR
	node.set_meta("sera_skip_common_id_outline", true)
	node.name = "GuideEffect"
	return node

func _dot() -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var ball := SphereMesh.new()
	ball.radius = 0.05
	ball.height = 0.1
	var shader := Shader.new()
	shader.code = """shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, shadows_disabled;
void fragment() {
	float rim = 1.0 - abs(dot(NORMAL, VIEW));
	ALBEDO = vec3(1.0, 0.12, 0.08);
	ALPHA = mix(0.18, 0.95, smoothstep(0.35, 0.6, rim));
}
"""
	var paint := ShaderMaterial.new()
	paint.shader = shader
	paint.render_priority = 20
	node.mesh = ball
	node.material_override = paint
	node.visible = false
	node.set_meta("sera_skip_common_id_outline", true)
	node.name = "MarkEffect"
	return node

func _grid() -> MeshInstance3D:
	var shader := Shader.new()
	shader.code = """shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform vec2 shift = vec2(0.0);
varying vec2 at;
void vertex() { at = VERTEX.xz; }
void fragment() {
	vec2 cell = (at + shift) / 0.5;
	vec2 edge = abs(fract(cell - 0.5) - 0.5) / max(fwidth(cell), vec2(1e-4));
	float line = 1.0 - min(min(edge.x, edge.y), 1.0);
	ALBEDO = vec3(0.10, 0.17, 0.22);
	ALPHA = (0.10 + 0.32 * line) * (1.0 - smoothstep(0.6, 1.0, length(at) / 2.2));
}
"""
	var paint := ShaderMaterial.new()
	paint.shader = shader
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * 4.4
	var node := MeshInstance3D.new()
	node.name = "FloorEffect"
	node.mesh = plane
	node.material_override = paint
	node.position.y = Puppet.FLOOR - 0.004
	return node

## 一覧に出す静止画: 出力フォルダ jobs.json [型ごとの pack のフォルダ]
## jobs.json = [{file, size:[w,h], ids, clip, step, yaw, pitch, tall, centre, mix, beside, bare, lines, bone, at, slot}]
func _still(asked: PackedStringArray) -> void:
	frozen = true
	var worn := []
	for job: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(asked[1])):
		get_window().size = Vector2i(int(job.size[0]), int(job.size[1]))
		if worn != job.ids or job.get("clip", "nexus") != "same":
			RenderingServer.render_loop_enabled = false # 撮らないコマは描かない。--fixed-fps 60 で動かすこと
			if worn != job.ids:
				for id: String in job.ids:
					if asked.size() > 2 and FileAccess.file_exists(asked[2] + "/" + id + ".pck"):
						ProjectSettings.load_resource_pack(asked[2] + "/" + id + ".pck", false)
				await _wear(job.ids)
				worn = job.ids
			_play(str(job.get("clip", "nexus")))
			for i in int(job.get("step", 0)):
				_advance(DT)
			RenderingServer.render_loop_enabled = true
		beside = bool(job.get("beside", false))
		dolls[1].visible = beside
		for doll in dolls:
			doll.bare = bool(job.get("bare", false))
			doll.only = job.get("only", [])
		dolls[0].relay = Vector2(job.relay[0], job.relay[1]) if job.has("relay") else Vector2.ZERO
		if job.has("relay"):
			dolls[0].rebuild()
		if job.has("dump"): # 胴、腕、頭の形を測る時だけ
			_show()
			load("res://dump.gd").write(dolls[0], job.dump)
		dolls[0].mix = float(job.get("mix", 1.0))
		dolls[0].heads = int(job.get("heads", 0))
		for line in lines:
			line.visible = bool(job.get("lines", false))
		floor_grid.visible = bool(job.get("floor", false))
		marked = {"bone": job.bone, "at": Vector3(job.at[0], job.at[1], job.at[2]), "slot": job.slot} if job.has("bone") else {}
		yaw = float(job.get("yaw", 30.0))
		if job.has("turn"): # 食い込む所が手前に来る向きから、turn 度ずらす
			_show()
			yaw = rad_to_deg(atan2(mark.global_position.x, mark.global_position.z)) + 180.0 + float(job.turn)
			print("YAW ", job.file, " ", roundf(fposmod(yaw, 360.0)))
		pitch = float(job.get("pitch", 6.0))
		tall = float(job.get("tall", 2.5))
		zoom = 1.0
		for i in 2:
			_show()
			centre = float(job.centre) if job.has("centre") else dolls[0].place(rig.get_node("Waist/Torso/Chest")).origin.y + float(job.rise) if job.has("rise") else mark.global_position.y
			_view()
		for i in 4:
			await get_tree().process_frame
		RenderingServer.force_draw()
		get_viewport().get_texture().get_image().save_png(asked[0] + "/" + str(job.file) + ".png")
	print("STILLS DONE")
	get_tree().quit()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed:
			touches[event.index] = event.position
		else:
			touches.erase(event.index)
	elif event is InputEventScreenDrag and touches.has(event.index):
		var before := touches.values()
		touches[event.index] = event.position
		if touches.size() == 1:
			_orbit(event.relative)
		elif touches.size() == 2:
			var after := touches.values()
			var spread: float = before[0].distance_to(before[1])
			if spread > 8.0:
				zoom = clampf(zoom * after[0].distance_to(after[1]) / spread, 0.6, 8.0)
			_slide((after[0] + after[1] - before[0] - before[1]) * 0.5)
	elif event is InputEventMouseButton:
		if event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			drag = event.pressed
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			zoom = clampf(zoom * (1.1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / 1.1), 0.6, 8.0)
			_view()
	elif event is InputEventMouseMotion and drag and touches.is_empty():
		if event.button_mask & MOUSE_BUTTON_MASK_RIGHT or event.shift_pressed:
			_slide(event.relative)
		else:
			_orbit(event.relative)

func _orbit(moved: Vector2) -> void:
	var size := get_viewport().get_visible_rect().size
	var turn := 220.0 / maxf(minf(size.x, size.y), 1.0)
	yaw -= moved.x * turn
	pitch = clampf(pitch + moved.y * turn, -85.0, 85.0)
	_view()

func _slide(moved: Vector2) -> void:
	var unit := camera.size / maxf(get_viewport().get_visible_rect().size.y, 1.0)
	pan = (pan + Vector2(-moved.x, moved.y) * unit).clamp(-Vector2.ONE * 1.6, Vector2.ONE * 1.6)
	_view()
