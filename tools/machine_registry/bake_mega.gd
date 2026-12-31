extends "res://machine_registry/bake_boss.gd"
## 「超巨大重機」(本編の mega/)の重機とガーディアン。形も動きもGLBではなく、本編のスクリプトが毎コマ計算して置くので、
## 本編の部品そのものを複製の中で動かし、部品ごとの置き場所を毎秒30コマで写す。
## 引数: 出力先, ID(MEGA, MEGA_GUARDIAN。コンマ区切り)。 xvfb-run godot --path 複製 --rendering-driver opengl3 -s res://machine_registry/bake_mega.gd -- 出力先 MEGA,MEGA_GUARDIAN
## 本編は近い時ほど細かい面を選ぶ(SGM1の段)。ここでは、絵にして見分けのつく段だけを1つ残す(FINE = 許すずれ、m)。絵の束は1024角を512角にする。
const Kit = preload("res://mega/mega_kit.gd")
const Moves = preload("res://mega/gmove.gd")
const Show = preload("res://mega/boss_show.gd")
const FPS := 30.0
const FINE := {"MEGA": 0.035, "MEGA_GUARDIAN": 0.0025}
var _top: Node3D
var _paints := {}
var _shaders := {}
var _shapes := {}
var _sheets := {}
var _faces := 0
var _id := ""

func _initialize() -> void:
    await process_frame
    var args := OS.get_cmdline_user_args()
    for id: String in args[1].split(","):
        needs = {}
        _id = id
        _faces = 0
        for book: Dictionary in [_paints, _shapes]:
            book.clear()
        _top = Node3D.new()
        _top.name = "Machine"
        _top.set_meta("sera_no_view_edges", id == "MEGA")      # 本編と同じく、重機には輪郭線を付けない
        root.add_child(_top)
        var out := args[0] + "/" + id
        DirAccess.make_dir_recursive_absolute(out)
        var info: Dictionary = (await _machine()) if id == "MEGA" else (await _guardian())
        info.merge({"id": id, "front": 1, "slots": [], "weapon": false})
        for node in _top.find_children("*", "", true, false):
            node.owner = _top
        var packed := PackedScene.new()
        packed.pack(_top)
        print("SAVE ", id, " ", error_string(ResourceSaver.save(packed, out + "/model.scn", ResourceSaver.FLAG_COMPRESS)), " triangles ", _faces, " parts ", _top.get_child_count(), " clips ", info.clips.size())
        _write(out + "/machine.json", info)
        _write(out + "/needs.json", needs.keys())
        _top.free()
        await process_frame
    quit()

func _machine() -> Dictionary:
    var fx: Node3D = load("res://mega/fx.gd").new()
    var show: Node3D = Show.new()
    show.fx = fx
    root.add_child(show)
    root.add_child(fx)
    show.setup()
    show.aim_at = Vector3(14, 0, 60)
    # v910 のベルトは 82 枚がそれぞれ動く。黄色い印も板に付いたまま収録する。
    show.parts.conv_belt.set_meta("record_belt", true)
    _far_side(show.parts)
    for i in 60:
        show.advance(1.0 / 60.0)
    var step := func(_t: float) -> void:
        for k in 2:
            show.advance(0.5 / FPS)
    var clips := {}
    clips["idle"] = ["待機", 4.0, func() -> void: pass, step]
    clips["neck"] = ["首を伸ばす", 6.5, func() -> void:
        show.tw("cowl", 1.0, 0.55, "bounce", 0.12)
        show.tw("neck", Vector3(4, 27.0, 23.0), 1.4, "io", 0.7)
        show.tw("pitch", 14.0, 1.0, "io", 0.7)
        show.tw("jaw", 26.0, 0.7, "io", 2.0)
        show.tw("jaw", 8.0, 0.6, "io", 3.6)
        show.tw("pitch", 0.0, 0.8, "io", 4.2)
        show.tw("neck", Show.DOCK, 1.4, "io", 4.4)
        show.tw("cowl", 0.0, 0.55, "bounce", 5.8), step]
    clips["bed"] = ["荷台を起こす", 6.0, func() -> void:
        show.tw("bed", 34.0, 2.2, "io", 0.2)
        show.tw("bed", 0.0, 1.8, "io", 3.6), step]
    clips["crane"] = ["吊り荷を回す", 7.6, func() -> void:
        show.tw("jib", 23.6, 3.4, "io", 0.1)
        show.tw("jib", -23.6, 3.4, "io", 3.9), step]
    var info := await _record(show, clips)
    show.free()
    fx.free()
    return info

## 戦いで一度も映らない反対側(R)は、本編では面が抜いてある。ここでは周りを回して見るので、映る側(L)の形で埋める
## 板や履帯は左右を返し、向きを変えて置いてある砲(mt, pod)は、同じ形をそのまま使う
var _twins := {}
func _far_side(parts: Dictionary) -> void:
    _twins.clear()
    var side := RegEx.create_from_string("L(\\d?)(_b)?$")
    for k: String in parts:
        var other := side.sub(k, "R$1$2")
        if other == k or k.begins_with("in_") or not parts.has(other) or not parts[k] is MeshInstance3D:
            continue
        var near: Mesh = parts[k].mesh
        var far: Mesh = parts[other].mesh
        if maxi(far.surface_get_array_index_len(0), 0) < near.surface_get_array_index_len(0) * 0.8:
            _twins[far] = [near, not k.begins_with("mt_") and not k.begins_with("pod_")]

func _guardian() -> Dictionary:
    var room := Node3D.new()
    var hold := Node3D.new()
    room.add_child(hold)
    root.add_child(room)
    var g: Node3D = load("res://mega/guardian.gd").new()
    hold.add_child(g)
    g.setup()
    var stand := Transform3D(Basis(Vector3.UP, PI), Vector3(0, 5, 0))      # 戦いの場の決まり: 床の高さは5m、相手は奥(-z)にいる
    g.transform = stand
    g.yaw = PI
    g.plant()
    for i in 90:
        g.advance(1.0 / 60.0)
    var clips := {}
    clips["idle"] = ["待機", 4.0, func() -> void: pass, func(_t: float) -> void: g.advance(1.0 / FPS)]
    for row: Array in [["combo", "盾の連撃", Moves.COMBO_], ["slap", "拳から盾の平手打ち", Moves.SLAP_], ["punch", "踏み込みの拳", Moves.PUNCH_]]:
        clips[row[0]] = _strike(g, row[1], row[2])
    var info := await _record(room, clips, Transform3D(Basis(Vector3.UP, PI), Vector3(0, -5, 0)))
    room.free()
    return info

## 本編の guard_moves.gd の technique() と同じ順に、鍵から姿勢を作る。相手は6m先に立っている
func _strike(g: Node3D, label: String, move: Dictionary) -> Array:
    var keys: Array = move.K
    var last: float = keys[-1][0]
    var st := {}
    var from := [0.0, 0.0]
    var begin := func() -> void:
        st.clear()
        g.grips.clear()
        g.loose.clear()
        g.wide = [0.0, 0.0]
        g.transform = Transform3D(Basis(Vector3.UP, PI), Vector3(0, 5, 0))
        g.yaw = PI
        g.plant()
        from[0] = g.s.crouch
        from[1] = g.s.turn
    var step := func(t: float) -> void:
        for k in 2:
            var now := minf(t + k * 0.5 / FPS, last - 0.001)
            if t + k * 0.5 / FPS < last:
                var q: Dictionary = Moves.chase(move, now, 0.5 / FPS, g, Vector3(0, 5, -6), st)
                q["was"] = q.cr
                q.cr = lerpf(from[0], Moves.up(q.cr), smoothstep(0.0, 0.25, now))
                q["raw"] = true
                q.tk *= move.get("tk", 1.0)
                q.turn = lerpf(from[1], q.turn, smoothstep(0.0, 0.25, now))
                Moves.put_swing(g, q)
                Moves.drag(g, q)
                for v: Array in move.grab:
                    var f := smoothstep(v[2], v[3], now) * (1.0 - smoothstep(v[4], v[5], now))
                    if f > 0.0:
                        _grab(g, v[0], v[1], f, 0.35 if now > v[4] and v[0] == 5 else v[6])
                    else:
                        g.loose.erase(v[0])
                        g.wide[0 if v[0] == 2 else 1] = 0.0
            elif not st.has("over"):
                st["over"] = true
                Moves.done(g, keys[-1][2])
                g.loose.clear()
                g.plant()
            g.advance(0.5 / FPS)
    return [label, last + 0.7, begin, step]

## script_climb.gd の grab() と同じ
func _grab(g: Node3D, i: int, side: String, f: float, bow: float) -> void:
    g.wide[0 if i == 2 else 1] = f
    var h: Transform3D = g.hold_at(side)
    var q: Transform3D = h if f >= 1.0 else ((g.slot(i) if g.s.rig > 0.0 else g.grip(i)) as Transform3D).interpolate_with(h, f)
    var out := (Vector3(-0.5 if side == "R" else 0.5, -2.1, 0.9) if i > 1 else Vector3(-1.5 if side == "R" else 1.5, 0.5, -0.9)) as Vector3
    q.origin += bow * sin(PI * pow(minf(f, 1.0), 0.6)) * (g.transform.basis * out)
    g.let_go(i, q)
    (g.shields[i] as Node3D).transform = g.transform.affine_inverse() * q * Transform3D(Basis.IDENTITY, -g.MID)

## 動いている部品を毎コマ見て、置き場所が変わった物だけを動きにする
func _record(from: Node3D, clips: Dictionary, put := Transform3D.IDENTITY) -> Dictionary:
    var watched := []
    for node: GeometryInstance3D in from.find_children("*", "GeometryInstance3D", true, false):
        if node is MeshInstance3D and node.mesh != null or node is MultiMeshInstance3D and node.multimesh != null and node.multimesh.mesh != null:
            if node is MultiMeshInstance3D and (node.multimesh.instance_count <= 24 or node.has_meta("record_belt")):      # 支えの腕など。まとめ描きの1本ずつが動くので、1つずつの部品にする
                for i: int in node.multimesh.instance_count:
                    watched.append({"from": node, "to": null, "one": i})
            else:
                watched.append({"from": node, "to": null})
    var library := AnimationLibrary.new()
    var infos := []
    var rows := {}
    for id: String in clips:
        var clip: Array = clips[id]
        (clip[2] as Callable).call()
        var frames := roundi(clip[1] * FPS)
        var box := AABB()
        var first := true
        for one: Dictionary in watched:
            one[id] = [[], []]
        for f in frames + 1:
            if f > 0:
                (clip[3] as Callable).call((f - 1) / FPS)
            for one: Dictionary in watched:
                var node: GeometryInstance3D = one.from
                var seen := node.is_visible_in_tree()
                var at := put * node.global_transform
                if one.has("one"):
                    at *= (node as MultiMeshInstance3D).multimesh.get_instance_transform(one.one)
                    seen = seen and at.basis.get_scale().length() > 0.01
                # 途中から出る部品(内部など)は、出番まで遠くに置いてある
                seen = seen and (node is MultiMeshInstance3D or (at * (node as MeshInstance3D).mesh.get_aabb()).get_center().length() < 130.0)
                one[id][0].append(at)
                one[id][1].append(seen)
                if seen and one.to == null:
                    one.to = _copy(node, one.has("one"))
                    if node.has_meta("record_belt"):
                        # 個別の色は MultiMesh の値で、頂点色に焼くと明るい黄色が飽和する。
                        var plate := MultiMesh.new()
                        plate.transform_format = MultiMesh.TRANSFORM_3D
                        plate.use_colors = true
                        plate.mesh = one.to.mesh
                        plate.instance_count = 1
                        plate.set_instance_transform(0, Transform3D.IDENTITY)
                        plate.set_instance_color(0, node.multimesh.get_instance_color(one.one))
                        var belt := MultiMeshInstance3D.new()
                        belt.name = "Conveyor_%02d" % one.one
                        belt.multimesh = plate
                        belt.material_override = one.to.material_override
                        belt.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
                        one.to.free()
                        _top.add_child(belt)
                        one.to = belt
                if seen and node is MeshInstance3D and f % 3 == 0:
                    var here: AABB = at * (node.mesh as Mesh).get_aabb()
                    box = here if first else box.merge(here)
                    first = false
        infos.append({"id": id, "label": clip[0], "loop": true, "length": frames / FPS, "box": [box.position.x, box.position.y, box.position.z, box.end.x, box.end.y, box.end.z]})
    for id: String in clips:
        var motion := Animation.new()
        motion.length = roundi(clips[id][1] * FPS) / FPS
        motion.loop_mode = Animation.LOOP_LINEAR
        for one: Dictionary in watched:
            if one.to == null:
                continue
            var path := str(one.to.name)
            var still: bool = clips.keys().all(func(c: String) -> bool: return one[c][0].all(func(t: Transform3D) -> bool: return t.is_equal_approx(one["idle"][0][0])))
            if still:
                one.to.transform = one["idle"][0][0]
            else:
                _track(motion, path, one[id][0])
            if clips.keys().any(func(c: String) -> bool: return one[c][1].has(false)):
                var track := motion.add_track(Animation.TYPE_VALUE)
                motion.track_set_path(track, NodePath(path + ":visible"))
                motion.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE)
                var was: Variant = null
                for f: int in one[id][1].size():
                    if one[id][1][f] != was:
                        was = one[id][1][f]
                        motion.track_insert_key(track, f / FPS, was)
        motion.optimize(0.002, 0.002, 3)
        library.add_animation(id, motion)
    var animator := AnimationPlayer.new()
    animator.name = "AnimationPlayer"
    _top.add_child(animator)
    animator.root_node = NodePath("..")
    animator.add_animation_library("", library)
    return {"clips": infos}

func _track(motion: Animation, path: String, rows: Array) -> void:
    var place := motion.add_track(Animation.TYPE_POSITION_3D)
    var turn := motion.add_track(Animation.TYPE_ROTATION_3D)
    var size := motion.add_track(Animation.TYPE_SCALE_3D)
    for track: int in [place, turn, size]:
        motion.track_set_path(track, NodePath(path))
    for f in rows.size():
        var at: Transform3D = rows[f]
        var scale := at.basis.get_scale()
        motion.position_track_insert_key(place, f / FPS, at.origin)
        if absf(at.basis.determinant()) > 1e-12:      # しまわれている間は大きさ0で置かれ、向きが無い
            motion.rotation_track_insert_key(turn, f / FPS, at.basis.orthonormalized().get_rotation_quaternion())
        if f == 0 or not scale.is_equal_approx(rows[f - 1].basis.get_scale()) or f == rows.size() - 1:
            motion.scale_track_insert_key(size, f / FPS, scale)

func _copy(node: GeometryInstance3D, single := false) -> GeometryInstance3D:
    var out: GeometryInstance3D
    if node is MultiMeshInstance3D and not single:
        out = MultiMeshInstance3D.new()
        var many: MultiMesh = node.multimesh.duplicate()
        many.mesh = _shape(node.multimesh.mesh)
        many.instance_count = node.multimesh.instance_count
        many.buffer = node.multimesh.buffer
        out.multimesh = many
        _faces += many.mesh.surface_get_array_index_len(0) / 3 * many.instance_count
        out.custom_aabb = node.custom_aabb
    else:
        out = MeshInstance3D.new()
        out.mesh = _shape((node as MultiMeshInstance3D).multimesh.mesh if single else (node as MeshInstance3D).mesh)
        _faces += maxi(out.mesh.surface_get_array_index_len(0), 0) / 3
    out.name = "p%03d_%s" % [_top.get_child_count(), str(node.name).validate_node_name().replace("@", "_")]
    out.material_override = _paint(node.material_override if node.material_override != null else ((node as MeshInstance3D).mesh as Mesh).surface_get_material(0))
    out.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    if node.has_meta("sera_no_view_edges"):
        out.set_meta("sera_no_view_edges", true)
    _top.add_child(out)
    return out

## 1つの段だけを残し、使わない頂点を捨てる
func _shape(mesh: Mesh) -> Mesh:
    if _shapes.has(mesh):
        return _shapes[mesh]
    if _twins.has(mesh):
        var near := _shape(_twins[mesh][0])
        _shapes[mesh] = Show.mirror(near) if _twins[mesh][1] else near
        return _shapes[mesh]
    var arrays: Array = mesh.surface_get_arrays(0)
    var order: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
    for level: Array in Show.coarse(mesh):
        if level[0] <= FINE[_id]:
            order = level[1]
    var out := mesh
    if not order.is_empty():
        var total: int = arrays[Mesh.ARRAY_VERTEX].size()
        var to := PackedInt32Array()
        to.resize(total)
        to.fill(-1)
        var used := PackedInt32Array()
        for i in order.size():
            var v := order[i]
            if to[v] < 0:
                to[v] = used.size()
                used.append(v)
            order[i] = to[v]
        for kind in Mesh.ARRAY_INDEX:
            if arrays[kind] == null:
                continue
            var wide: int = arrays[kind].size() / total
            var row: Variant = arrays[kind].duplicate()
            row.resize(used.size() * wide)
            for i in used.size():
                for k in wide:
                    row[i * wide + k] = arrays[kind][used[i] * wide + k]
            arrays[kind] = row
        arrays[Mesh.ARRAY_INDEX] = order
        out = ArrayMesh.new()
        out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Show.same_kind(mesh))
    _shapes[mesh] = out
    return out

## 本編の塗り。戦いの間に毎コマ渡される全体の値(自機の場所、太陽の影)は、このビューワーには無いので、何も起きない値にして塗りの中へ入れる
func _paint(from: ShaderMaterial) -> ShaderMaterial:
    if _paints.has(from):
        return _paints[from]
    var out := ShaderMaterial.new()
    var code := from.shader.code
    if not _shaders.has(code):
        var plain := RegEx.create_from_string("global uniform ((?:highp |mediump |lowp )?)(\\w+) (\\w+)[^;]*;").sub(code, "uniform $1$2 $3;", true)
        _shaders[code] = Shader.new()
        _shaders[code].code = plain
    out.shader = _shaders[code]
    out.render_priority = from.render_priority
    for u: Dictionary in from.shader.get_shader_uniform_list():
        var value: Variant = from.get_shader_parameter(u["name"])
        if value is Texture2DArray:
            value = _sheet(value)
        if value != null:
            out.set_shader_parameter(u["name"], value)
    var names := out.shader.get_shader_uniform_list().map(func(u: Dictionary) -> String: return u["name"])
    for row: Array in QUIET:
        if row[0] in names:
            out.set_shader_parameter(row[0], row[1])
    _note(out.shader.code)
    for u: Dictionary in out.shader.get_shader_uniform_list():
        var value: Variant = out.get_shader_parameter(u["name"])
        if value is Texture2D and value.resource_path != "" and not value.resource_path.contains("::"):
            needs[value.resource_path] = true
    _paints[from] = out
    return out
const QUIET := [["mega_me", Vector4(0, -999, 0, 0)], ["mega_face", Vector4(0, -999, 0, 0)], ["mega_room", Projection()], ["mega_sun", Projection()], ["mega_sun_k", Vector4.ZERO], ["mega_sun_d", Vector3(0.45, 0.8, 0.4)], ["haze_max", 0.0]]

func _sheet(from: Texture2DArray) -> Texture2DArray:
    if not _sheets.has(from):
        # 本編の肌の絵(mega_skin)は、スマホのGPU用に縮めたまま入っている。パソコンのブラウザーでは読めないことがあるので、開いてから半分の大きさにする
        var list: Array[Image] = []
        for i in from.get_layers():
            var one := from.get_layer_data(i)
            if one.is_compressed():
                one.decompress()
            one.clear_mipmaps()
            one.resize(512, 512, Image.INTERPOLATE_LANCZOS)
            one.generate_mipmaps()
            list.append(one)
        _sheets[from] = Texture2DArray.new()
        _sheets[from].create_from_images(list)
    return _sheets[from]
