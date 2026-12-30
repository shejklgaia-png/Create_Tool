extends "res://machine_registry/bake_boss.gd"
## 「白色工廠」のステージとエフェクト。どちらも、本編の部品そのもの(works_gate の道具)を複製の中で動かして写す。
## 引数: 出力先, ID(コンマ区切り)。粒の数を読み返すので、画面のある描画で動かす:
##   xvfb-run godot --path 複製 --rendering-driver opengl3 -s res://machine_registry/bake_works_scene.gd -- 出力先 STAGE_WORKS,FX_WORKS
const LOOK := preload("res://works_gate/works_stage.gdshader")
const GROUND := preload("res://works_gate/works_stage_floor.gdshader")
const EYE := Vector3(0.0, 2.6, 0.0)      # 「中から」の目の位置。かすみもここから計算する
const FPS := 60.0
const HORIZON: Color = preload("res://works_gate/works_stage.gd").HORIZON      # 戦闘の時の、奥の空気の色
## 版 -> 本編のファイル名の頭
const TIERS := {"WORKS": "works", "MILLION": "works_million", "SLIM": "works_slim"}
var _top: Node3D
var _library: AnimationLibrary
var _groups: Array[Node3D] = []
var _notes := []


func _initialize() -> void:
    await process_frame
    var args := OS.get_cmdline_user_args()
    for id: String in args[1].split(","):
        needs = {}
        _notes = []
        _top = Node3D.new()
        _top.name = "Machine"
        root.add_child(_top)
        var out := args[0] + "/" + id
        DirAccess.make_dir_recursive_absolute(out)
        var tier: String = TIERS[id.get_slice("_", 1)]
        var info: Dictionary = (await _stage(tier)) if id.begins_with("STAGE") else (await _effects(tier))
        info.merge({"id": id, "front": 1, "slots": [], "weapon": false})
        for node in _top.find_children("*", "", true, false):
            node.scene_file_path = ""
            node.owner = _top
        var faces := 0
        for node in _top.find_children("*", "GeometryInstance3D", true, false):
            _need(node.material_override)
            var mesh: Mesh = node.multimesh.mesh if node is MultiMeshInstance3D else node.mesh
            for s in mesh.get_surface_count():
                _need(mesh.surface_get_material(s))
                faces += mesh.surface_get_array_index_len(s) / 3 if mesh.surface_get_array_index_len(s) > 0 else mesh.surface_get_array_len(s) / 3
        var packed := PackedScene.new()
        packed.pack(_top)
        print("SAVE ", id, " ", error_string(ResourceSaver.save(packed, out + "/model.scn", ResourceSaver.FLAG_COMPRESS)), " triangles ", faces, " ", _notes)
        _write(out + "/machine.json", info)
        _write(out + "/needs.json", needs.keys())
        _top.free()
        await process_frame
    quit()


## 床と輪と動く物。戦いの真ん中に立った時に描く分。
func _stage(tier: String) -> Dictionary:
    var stage: Node3D = load("res://works_gate/%s_stage.gd" % tier).make(null)
    root.add_child(stage)
    stage.set_process(false)
    var paints := {}
    for node: MeshInstance3D in stage.find_children("*", "MeshInstance3D", true, false):
        if not node.visible:
            continue
        var copy := MeshInstance3D.new()
        copy.name = str(node.name).replace("@", "_")
        copy.mesh = node.mesh
        copy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        var paint := node.material_override as ShaderMaterial
        if not paints.has(paint):
            paints[paint] = _from_middle(paint)
        copy.material_override = paints[paint]
        _top.add_child(copy)
        copy.global_transform = node.global_transform
    _top.set_meta("sera_no_view_edges", true)      # 本編と同じく、舞台には輪郭線を付けない
    stage.free()
    var sky := HORIZON.to_html(false)
    return {"still": true, "floor": false, "clips": [
        {"id": "in", "label": "中から見回す", "loop": false, "eye": [EYE.x, EYE.y, EYE.z], "sky": sky, "box": [-6, 0, -6, 6, 6, 6]},
        {"id": "ring", "label": "設備の近くから", "loop": false, "eye": [0.0, 2.6, -21.0], "sky": sky, "box": [-6, 0, -6, 6, 6, 6]},
        {"id": "floor", "label": "床を斜め上から", "loop": false, "pitch": 38, "back": 120, "sky": sky, "box": [-9, 0, -9, 9, 2, 9]},
        # 戦いの場から見えない床は、本編で外してある。穴の奥が見えないよう、背景を床と同じ色にする
        {"id": "all", "label": "全体を上から", "loop": false, "pitch": 42, "back": 200, "sky": "4b5254", "box": [-44, -2, -44, 44, 16, 44]}]}


## 舞台の塗りは、カメラからの遠さでかすみを付け、細い線を消す。外から平らに映す時(平行投影)は、真ん中に立った時の見え方になるよう、遠さの元を真ん中に置く。
func _from_middle(paint: ShaderMaterial) -> ShaderMaterial:
    var out := paint.duplicate() as ShaderMaterial
    var shader := Shader.new()
    var code := paint.shader.code
    var first := code.find("\n") + 1
    shader.code = code.left(first) + "#define CAMERA_POSITION_WORLD (PROJECTION_MATRIX[3][3] > 0.5 ? viewer_eye : INV_VIEW_MATRIX[3].xyz)\nuniform vec3 viewer_eye = vec3(0.0);\n" + code.substr(first)
    out.shader = shader
    out.set_shader_parameter("viewer_eye", EYE)
    return out


## 1つの動きに1つのまとまり。その動きの間だけ見える。
func _effects(tier: String) -> Dictionary:
    _library = AnimationLibrary.new()
    _groups = []
    var clips := []
    clips.append(await _ground(tier, "stomp", "踏みつけ", 2.4, func(fx: Node3D) -> void: fx.emit_stomp(Transform3D.IDENTITY), [-3.2, 0, -3.2, 3.2, 2.6, 3.2]))
    clips.append(await _ground(tier, "kick", "蹴り", 1.3, func(fx: Node3D) -> void: fx.emit_kick(Vector3(0, 0, 3.5), Vector3.FORWARD), [-3.4, 0, -4.5, 3.4, 2.8, 4.5]))
    clips.append(await _hit(tier))
    if tier == "works_slim":
        clips.append(await _slash())
    clips.append(await _beam(tier))
    clips.append(await _flame(tier))
    var animator := AnimationPlayer.new()
    animator.name = "AnimationPlayer"
    _top.add_child(animator)
    animator.root_node = NodePath("..")
    animator.add_animation_library("", _library)
    for name in _library.get_animation_list():
        for group in _groups:
            var motion := _library.get_animation(name)
            var track := motion.add_track(Animation.TYPE_VALUE)
            motion.track_set_path(track, NodePath(str(group.name) + ":visible"))
            motion.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE)
            motion.track_insert_key(track, 0.0, str(group.name) == name)
    return {"clips": clips}


## 動いている節を毎コマ見て、変わった値だけを動きにする。写しは、見えている物の形と塗りをそのまま持つ。
func _record(id: String, label: String, seconds: float, pitch: float, box: Array, parts: Array[Node3D], step: Callable) -> Dictionary:
    var group := Node3D.new()
    group.name = id
    _top.add_child(group)
    _groups.append(group)
    var watched := []
    for part in parts:
        var copy: GeometryInstance3D
        if part is MultiMeshInstance3D:
            copy = MultiMeshInstance3D.new()
        else:
            copy = MeshInstance3D.new()
        copy.name = str(part.name).replace("@", "_") + "_%d" % watched.size()
        group.add_child(copy)
        watched.append({"from": part, "to": copy, "rows": {}, "meshes": []})
    var frames := roundi(seconds * FPS)
    for f in frames + 1:
        step.call(f)
        for one: Dictionary in watched:
            var part: GeometryInstance3D = one.from
            var seen := part.is_visible_in_tree()
            var rows: Dictionary = one.rows
            var now := {":visible": seen, "at": part.global_transform}
            var paint := _paint_of(part) as ShaderMaterial
            if paint != null:
                for u: Dictionary in paint.shader.get_shader_uniform_list():
                    var value: Variant = paint.get_shader_parameter(u.name)
                    if value is float or value is Vector2 or value is Vector3:
                        now[":material_override:shader_parameter/" + u.name] = value
            for key: String in now:
                if not rows.has(key):
                    rows[key] = []
                rows[key].append(now[key])
            if seen and one.to.material_override == null:
                one.to.material_override = paint.duplicate() if paint != null else _paint_of(part).duplicate()
                one.to.custom_aabb = AABB(Vector3.ONE * -60.0, Vector3.ONE * 120.0)
                one.to.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
                one.to.sorting_offset = part.sorting_offset
                one.to.set_meta("sera_no_view_edges", true)
            if seen and part is MultiMeshInstance3D and one.to.multimesh == null:
                one.to.multimesh = part.multimesh.duplicate(true)
                one.to.multimesh.instance_count = part.multimesh.instance_count
                one.to.multimesh.buffer = part.multimesh.buffer
                one.to.multimesh.visible_instance_count = part.multimesh.visible_instance_count
            elif seen and part is MeshInstance3D and one.to.mesh == null:
                one.to.mesh = _baked(part.mesh)
        await process_frame
    var motion := Animation.new()
    motion.length = frames / FPS
    var faces := 0
    for one: Dictionary in watched:
        var copy: GeometryInstance3D = one.to
        var shape: Mesh = copy.multimesh.mesh if copy is MultiMeshInstance3D and copy.multimesh != null else (copy.mesh if copy is MeshInstance3D else null)
        if shape == null:      # この動きでは一度も見えなかった
            copy.free()
            continue
        for s in shape.get_surface_count():
            var many := (copy as MultiMeshInstance3D).multimesh.visible_instance_count if copy is MultiMeshInstance3D else 1
            faces += maxi(shape.surface_get_array_index_len(s), 0 if shape.surface_get_array_index_len(s) > 0 else shape.surface_get_array_len(s)) / 3 * many
        copy.transform = one.rows["at"][0]
        for key: String in one.rows:
            var rows: Array = one.rows[key]
            var moves := false
            for value: Variant in rows:
                moves = moves or value != rows[0]
            if not moves and key != ":visible":
                if key.begins_with(":material"):
                    copy.material_override.set_shader_parameter(key.get_slice("/", 1), rows[0])
                continue
            var path := str(group.name) + "/" + str(copy.name)
            if key == "at":
                # 回した上で1方向だけ長い物(光線)は、位置・回転・大きさに分けると、再生の時に長い向きが入れ替わる。置き場所のまま持つ
                _track(motion, Animation.TYPE_VALUE, path + ":transform", rows)
            else:
                _track(motion, Animation.TYPE_VALUE, path + key, rows)
    motion.loop_mode = Animation.LOOP_LINEAR
    _library.add_animation(id, motion)
    _notes.append("%s %d" % [id, faces])
    return {"id": id, "label": label, "loop": true, "length": motion.length, "box": box, "pitch": pitch, "sky": HORIZON.to_html(false)}


func _track(motion: Animation, kind: Animation.TrackType, path: String, rows: Array) -> void:
    var track := motion.add_track(kind)
    motion.track_set_path(track, NodePath(path))
    if kind == Animation.TYPE_VALUE:
        motion.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE if rows[0] is bool or rows[0] is Transform3D else Animation.UPDATE_CONTINUOUS)
    for f in rows.size():
        if f > 0 and f < rows.size() - 1 and rows[f] == rows[f - 1] and rows[f] == rows[f + 1]:
            continue
        motion.track_insert_key(track, minf(f / FPS, motion.length), rows[f])


func _paint_of(part: GeometryInstance3D) -> Material:
    if part.material_override != null:
        return part.material_override
    return (part.multimesh.mesh if part is MultiMeshInstance3D else part.mesh).surface_get_material(0)


## 球や筒の部品も、毎コマ作り直す稲妻も、その時の形を頂点の並びにして持つ
func _baked(mesh: Mesh) -> Mesh:
    if mesh is ArrayMesh:
        return mesh
    var out := ArrayMesh.new()
    for s in mesh.get_surface_count():
        out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mesh.surface_get_arrays(s))
    return out


func _shown(under: Node) -> Array[Node3D]:
    var out: Array[Node3D] = []
    for node in under.find_children("*", "GeometryInstance3D", true, false):
        out.append(node)
    return out


## 床の土煙、破片、めくれる床板、衝撃波、ひび。粒の向きや速さは出した時に決まり、後は時計だけで動く
func _ground(tier: String, id: String, label: String, seconds: float, start: Callable, box: Array) -> Dictionary:
    var fx: Node3D = load("res://works_gate/%s_ground_fx.gd" % tier).new()
    root.add_child(fx)
    fx.set_process(false)
    fx._dice.seed = 21
    fx._process(1.0)
    start.call(fx)
    var made: Dictionary = await _record(id, label, seconds, 26.0, box, _shown(fx), func(f: int) -> void:
        if f > 0:
            fx._process(1.0 / FPS))
    fx.free()
    return made


## 剣の当たり。いつもカメラの方を向くので、向きはビューワーが毎回合わせる(meta "facing")
func _hit(tier: String) -> Dictionary:
    var camera := Camera3D.new()
    root.add_child(camera)
    camera.position = Vector3(0.0, 1.2, 6.0)
    camera.make_current()
    var own := "res://works_gate/%s_hit_burst.gd" % tier
    var fx: Node3D = load(own if ResourceLoader.exists(own) else "res://works_gate/works_million_hit_burst.gd").new()      # 最適化版は、100万版の物を使う
    fx.view_camera = camera
    root.add_child(fx)
    fx._dice.seed = 4
    fx.start_burst(Vector3(0.0, 1.2, 0.0), Vector3(0.91, 0.42, 0.0))
    var made: Dictionary = await _record("hit", "剣の当たり", 0.75, 6.0, [-1.5, 0.1, -1.5, 1.5, 2.3, 1.5], _shown(fx), func(f: int) -> void:
        if f > 0:
            fx.advance(1.0 / FPS))
    var copy: Node3D = _groups[-1].get_child(0)
    copy.set_meta("facing", copy.basis)
    fx.free()
    camera.free()
    return made


## 透ける刃の斬撃(100万最適化版)。弧の時刻は scripts/sword_trail.gd のもの。毎コマ作り直す細かい粒は載せない。
func _slash() -> Dictionary:
    var trail: Node3D = load("res://scripts/sword_trail.gd").new()
    trail.effect_root = Node3D.new()
    trail.flat_mesh = MeshInstance3D.new()
    root.add_child(trail.effect_root)
    trail.effect_root.position = Vector3(0.0, 1.1, 0.0)
    trail.effect_root.rotation_degrees = Vector3(58.0, 0.0, -18.0)
    var blade: Node3D = load("res://works_gate/works_slim_slash.gd").attach(trail)
    blade.set_process(false)
    var made: Dictionary = await _record("slash", "剣の斬撃（透ける刃）", 0.5, 10.0, [-0.75, 0.45, -0.75, 0.75, 1.75, 0.75], _shown(trail.effect_root), func(f: int) -> void:
        trail.last_clip_time = trail.START_TIME + f / FPS
        trail.effect_root.visible = trail.last_clip_time < trail.END_TIME
        blade._process(0.0))
    trail.effect_root.free()
    trail.flat_mesh.free()
    trail.free()
    return made


## レールガン。溜めの球が2秒、光線が2秒。大きさと時間の式は bittaran_railgun.gd の advance と同じ。
func _beam(tier: String) -> Dictionary:
    var holder := Node3D.new()      # ボスは2倍の大きさで置かれる
    root.add_child(holder)
    holder.scale = Vector3.ONE * 2.0
    holder.position = Vector3(0.0, 1.6, 6.0)
    var gun: Node3D = load("res://scripts/bittaran_railgun.gd").new()
    gun.set_process(false)
    holder.add_child(gun)
    gun.elevation = Node3D.new()
    gun.add_child(gun.elevation)
    gun.muzzle_local_z = 0.0
    gun._build_beam()
    gun._build_muzzle_flash()
    gun.energy_fx = load("res://scripts/bittaran_railgun_fx.gd").new()
    gun.elevation.add_child(gun.energy_fx)
    gun.energy_fx.setup(gun.muzzle_local_z, gun.beam_local_length)
    load("res://works_gate/%s_railgun_look.gd" % tier).dress(gun)
    var look: Node = gun.get_node("WorksRailgunLook")
    look.set_process(false)
    await process_frame
    var made: Dictionary = await _record("beam", "レールガン", 4.4, 12.0, [-2.2, 0.0, -9.0, 2.2, 3.2, 7.6], _shown(gun), func(f: int) -> void:
        var now: float = gun.FLASH_START + f / FPS
        var charging: bool = now < gun.FLASH_END
        var firing: bool = not charging and now < gun.BEAM_END
        var grow := smoothstep(0.0, 1.0, clampf((now - gun.FLASH_START) / gun.FLASH_GROW_SECONDS, 0.0, 1.0))
        var shrink := smoothstep(0.0, 1.0, clampf((gun.FLASH_END - now) / gun.FLASH_SHRINK_SECONDS, 0.0, 1.0))
        gun.muzzle_flash.visible = charging
        gun.muzzle_flash.scale = Vector3.ONE * maxf(0.01, (0.18 + 0.82 * grow) * shrink)
        gun.outer_beam.visible = firing
        gun.inner_beam.visible = firing
        gun.energy_fx.tick(now, charging, firing, gun.muzzle_flash.scale.x)
        if firing:
            gun.outer_beam.scale.x = 1.0 + 0.07 * sin(now * 43.0)
            gun.outer_beam.scale.z = gun.outer_beam.scale.x
            gun.inner_beam.scale.x = 1.0 + 0.035 * sin(now * 57.0)
            gun.inner_beam.scale.z = gun.inner_beam.scale.x
        look._process(0.0))
    holder.free()
    return made


## 背中の噴射。点火で一気に広がり、続けて噴き、止める。
func _flame(tier: String) -> Dictionary:
    var holder := Node3D.new()
    root.add_child(holder)
    var look: Node = load("res://works_gate/%s_player_look.gd" % tier).new()
    var fires := []
    for side: float in [-1.0, 1.0]:
        var nozzle := Node3D.new()
        nozzle.name = "Nozzle_L" if side < 0.0 else "Nozzle_R"
        holder.add_child(nozzle)
        nozzle.position = Vector3(0.095 * side, 0.55, -0.5)
        var fire: Node3D = load("res://scripts/back_thruster_fx.gd").new()
        nozzle.add_child(fire)
        nozzle.quaternion = Quaternion.IDENTITY
        look._new_flames(nozzle)
        fires.append([fire, look._outer[nozzle]])
    var state := {"strength": 0.0, "age": 9.0}
    var made: Dictionary = await _record("flame", "背中の噴射", 2.0, 10.0, [-0.45, 0.15, -0.6, 0.45, 0.95, 0.9], _shown(holder), func(f: int) -> void:
        var fx: Node3D = fires[0][0]
        var now := f / FPS
        var on := now < 1.5
        # 強さと、点火の広がりの式は back_thruster_fx.gd の set_exhaust と同じ
        state.strength = lerpf(state.strength, 1.0, 1.0 - exp(-(1.0 / FPS) / 0.045)) if on else move_toward(state.strength, 0.0, 1.0 / FPS / fx.EXHAUST_FADE_OUT_SECONDS)
        var burst := 0.0
        if now < fx.BURST_RISE_SECONDS:
            burst = now / fx.BURST_RISE_SECONDS
        elif now < fx.BURST_TOTAL_SECONDS:
            burst = 1.0 - smoothstep(0.0, 1.0, (now - fx.BURST_RISE_SECONDS) / fx.BURST_FALL_SECONDS)
        for one: Array in fires:
            one[0].visible = state.strength > 0.001
            for paint: ShaderMaterial in [one[0].outer_material, one[0].inner_material]:
                paint.set_shader_parameter("strength", state.strength)
                paint.set_shader_parameter("burst", burst if on else 0.0)
            one[1].set_shader_parameter("since", now))
    look.free()
    holder.free()
    return made
