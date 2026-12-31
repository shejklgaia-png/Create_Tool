extends SceneTree
## Runs inside a copy of the game project (res://machine_registry/bake_boss.gd).
## Boss, enemy and unregistered models: the model file with its own clips, dressed with the
## game's character material (sera_fullbody_material_preview.gd) exactly as the battles do.
## args: machines_source.json, output folder, comma separated ids, optional folder for local models
const Cel = preload("res://scripts/sera_fullbody_material_preview.gd")
const WorksBook = preload("res://machine_registry/works_book.gd")
const Scaffold = preload("res://scripts/sera_target_scaffold.gd")
const TargetParts = preload("res://scripts/target_parts.gd")
var needs := {}
## Clip name -> [[second, left, up, ahead (m), left turn (deg)], ...]: where the game carries the machine during it.
var travel := {}

func _initialize() -> void:
    await process_frame
    var args := OS.get_cmdline_user_args()
    var source: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
    for id: String in args[2].split(","):
        needs = {}
        var base := id.trim_suffix("_HI") if id == "KITE_HI" else id
        var spec: Dictionary = source[base].duplicate(true)
        if id == "KITE_HI":
            spec["kite_high"] = true
        await _bake(base, spec, args[1] + "/" + id, args[3] if args.size() > 3 else "")
    quit()

func _bake(id: String, spec: Dictionary, out: String, local: String) -> void:
    DirAccess.make_dir_recursive_absolute(out)
    var top := Node3D.new()
    top.name = "Machine"
    root.add_child(top)
    travel = {}
    var player: AnimationPlayer
    if spec.has("training_target"):
        _training_target(top)
        await process_frame
    else:
        var model := _load(String(spec.model).replace("local://", local + "/"))
        top.add_child(model)
        for node in model.find_children("*", "AnimationPlayer", true, false):
            player = node
        if spec.has("bank"):
            if player != null:
                player.free()
            player = AnimationPlayer.new()
            player.name = "AnimationPlayer"
            model.add_child(player)
            player.root_node = NodePath("..")
            player.add_animation_library("", load(spec.bank))
            _bank_travel(load(spec.bank).get_meta("clips", {}))
        if spec.has("kite_high"):
            _kite_high(model)
        if spec.has("dress"):
            _dress_works(model, spec.dress)
        if spec.has("weld"):
            _unweld(model, spec.weld)
        if spec.has("eyes"):
            # The battle's own lamp eyes (a computed glass pane and a weak glow around it), at rest brightness.
            load(spec.eyes).attach(model)
        for pattern: String in spec.get("hide", []):
            for node in model.find_children(pattern, "Node3D", true, false):
                node.visible = false
    var meshes: Array[MeshInstance3D] = []
    for mesh: MeshInstance3D in top.find_children("*", "MeshInstance3D", true, false):
        if mesh.mesh == null or not mesh.is_visible_in_tree():
            continue
        if not spec.has("kite_high") and not spec.has("dress") and not spec.has("weld") and not (spec.has("eyes") and mesh.material_override != null):
            Cel.apply_imported_character_surfaces(mesh)
        if mesh.skin != null:
            mesh.set_meta(&"sera_outline_share_skin", true)
        meshes.append(mesh)
        for s in mesh.mesh.get_surface_count():
            _need(mesh.get_active_material(s))
    travel.merge(spec.get("travel", {}), true)
    var clips := []
    var labels: Dictionary = spec.get("clips", {})
    if player != null:
        var library := AnimationLibrary.new()
        for wanted: String in labels:
            var motion := (player.get_animation(wanted) as Animation).duplicate(true) as Animation
            var loop: bool = wanted.ends_with("-loop") or wanted in spec.get("loops", [])
            if id == "KITE":
                _kite_parts(motion, player.get_node(player.root_node), wanted)
            motion.loop_mode = Animation.LOOP_LINEAR if loop else Animation.LOOP_NONE
            for key in motion.get_meta_list():
                motion.remove_meta(key)
            # Slashes and spaces are not allowed in library keys.
            var key := "c%02d" % clips.size()
            library.add_animation(key, motion)
            clips.append({"id": key, "source": wanted, "label": labels[wanted], "loop": loop, "length": motion.length})
            if travel.has(wanted):
                clips[-1]["travel"] = travel[wanted]
            elif spec.get("round", {}).has(wanted):
                # What one round of a loop travels: [left, up, ahead (m), left turn (deg)].
                clips[-1]["travel"] = [[0, 0, 0, 0, 0], [motion.length] + spec.round[wanted]]
        _complete(library, player.get_node(player.root_node))
        for name in player.get_animation_library_list():
            player.remove_animation_library(name)
        player.add_animation_library("", library)
        player.name = "AnimationPlayer"
    var points := _corners(meshes)
    if clips.is_empty():
        clips.append({"id": "", "label": "全体", "loop": false, "box": _bounds(points)})
    else:
        for clip: Dictionary in clips:
            var box := AABB()
            player.play(clip.id)
            for k in 17:
                var time := minf(clip.length * k / 16.0, clip.length - 0.0001)
                player.seek(time, true)
                var at := _carried(clip.get("travel", []), time)
                top.position.y = at.x
                top.rotation.y = at.y
                for mesh in meshes:
                    if mesh.skin != null:
                        (mesh.get_node(mesh.skeleton) as Skeleton3D).force_update_all_bone_transforms()
                        break
                var now := _bounds(points)
                var one := AABB(Vector3(now[0], now[1], now[2]), Vector3(now[3] - now[0], now[4] - now[1], now[5] - now[2]))
                box = one if k == 0 else box.merge(one)
            top.transform = Transform3D.IDENTITY
            if clip.loop and absf(_carried(clip.get("travel", []), clip.length).y) > 0.01:
                # The loop keeps turning, so leave room for every side.
                var wide := maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z))
                box = AABB(Vector3(-wide, box.position.y, -wide), Vector3(wide * 2.0, box.size.y, wide * 2.0))
            clip["box"] = [box.position.x, box.position.y, box.position.z, box.end.x, box.end.y, box.end.z]
        player.stop(true)
    var whole := AABB()
    for clip: Dictionary in clips:
        var b: Array = clip.box
        var one := AABB(Vector3(b[0], b[1], b[2]), Vector3(b[3] - b[0], b[4] - b[1], b[5] - b[2]))
        whole = one if whole.size == Vector3.ZERO else whole.merge(one)
    for mesh in meshes:
        if mesh.skin != null:
            mesh.custom_aabb = (mesh.global_transform.affine_inverse() * whole).grow(1.0)
            _widen(mesh.mesh as ArrayMesh, mesh.custom_aabb)
    for node in top.find_children("*", "", true, false):
        node.scene_file_path = ""
        node.set_script(null)
        node.owner = top
    var packed := PackedScene.new()
    packed.pack(top)
    print("SAVE ", id, " ", error_string(ResourceSaver.save(packed, out + "/model.scn", ResourceSaver.FLAG_COMPRESS)), " meshes ", meshes.size(), " clips ", clips.size())
    _write(out + "/machine.json", {"id": id, "front": spec.get("front", 1), "slots": [], "weapon": false, "clips": clips})
    _write(out + "/needs.json", needs.keys())
    top.queue_free()
    await process_frame

## How far up (m) and how far turned (rad) the machine is at that second.
func _carried(rows: Array, time: float) -> Vector2:
    for i in range(1, rows.size()):
        if time <= rows[i][0] or i == rows.size() - 1:
            var u := clampf((time - rows[i - 1][0]) / (rows[i][0] - rows[i - 1][0]), 0.0, 1.0)
            return Vector2(lerpf(rows[i - 1][2], rows[i][2], u), deg_to_rad(lerpf(rows[i - 1][4], rows[i][4], u)))
    return Vector2.ZERO

## KITE's bank keeps the way as 60 points a second: "ride" (left, up, ahead in m) and "turn" (rad).
func _bank_travel(infos: Dictionary) -> void:
    for name: String in infos:
        if not infos[name].has("ride"):
            continue
        var ride: PackedVector3Array = infos[name].ride
        var rows := []
        for i in ride.size():
            if i % 2 == 0 or i == ride.size() - 1:
                rows.append([snappedf(i / 60.0, 0.0001), snappedf(ride[i].x, 0.001), snappedf(ride[i].y, 0.001), snappedf(ride[i].z, 0.001), snappedf(rad_to_deg(infos[name].turn[i]), 0.01)])
        travel[name] = rows

## Godot leaves out a track that equals the rest pose, so when the viewer changes clips that joint
## would stay where the clip before left it. Give every clip every joint.
func _complete(library: AnimationLibrary, base: Node) -> void:
    var every := {}
    for name in library.get_animation_list():
        var motion := library.get_animation(name)
        for i in motion.get_track_count():
            if motion.track_get_type(i) in [Animation.TYPE_POSITION_3D, Animation.TYPE_ROTATION_3D, Animation.TYPE_SCALE_3D]:
                every[[motion.track_get_path(i), motion.track_get_type(i)]] = true
    for name in library.get_animation_list():
        var motion := library.get_animation(name)
        for entry: Array in every:
            if motion.find_track(entry[0], entry[1]) >= 0:
                continue
            var node := base.get_node(NodePath(entry[0].get_concatenated_names())) as Node3D
            var rest := node.transform
            if node is Skeleton3D and entry[0].get_subname_count() > 0:
                rest = (node as Skeleton3D).get_bone_rest((node as Skeleton3D).find_bone(entry[0].get_subname(0)))
            var track := motion.add_track(entry[1])
            motion.track_set_path(track, entry[0])
            match entry[1]:
                Animation.TYPE_POSITION_3D:
                    motion.position_track_insert_key(track, 0.0, rest.origin)
                Animation.TYPE_ROTATION_3D:
                    motion.rotation_track_insert_key(track, 0.0, rest.basis.get_rotation_quaternion())
                Animation.TYPE_SCALE_3D:
                    motion.scale_track_insert_key(track, 0.0, rest.basis.get_scale())

## The game draws the outline only inside get_aabb(), which is the bind pose of a skinned mesh and
## ignores custom_aabb. Without this, hands and feet that reach out of the bind pose lose their outline.
func _widen(mesh: ArrayMesh, reach: AABB) -> void:
    if mesh == null:
        return
    var surfaces: Array = mesh.get("_surfaces")
    for surface: Dictionary in surfaces:
        surface["aabb"] = (surface["aabb"] as AABB).merge(reach)
    mesh.set("_surfaces", surfaces)

func _load(path: String) -> Node3D:
    if FileAccess.file_exists(path):
        var parser := GLTFDocument.new()
        var state := GLTFState.new()
        state.handle_binary_image = GLTFState.HANDLE_BINARY_EMBED_AS_UNCOMPRESSED
        if parser.append_from_file(path, state) == OK:
            for entry: Dictionary in state.json.get("animations", []):
                var rows: Array = entry.get("extras", {}).get("travel", [])
                if rows.size() > 1:
                    travel[entry.name] = rows
            return parser.generate_scene(state, 60, false, false) as Node3D
    return (load(path) as PackedScene).instantiate() as Node3D

## The boss of the White Works battle: the same joints and clips, with the battle's own shapes and material
## (works_gate/works_boss_skin.gd). Each shape is made in the space of its joint, so undo the rest offset of the old part.
func _dress_works(model: Node3D, book_path: String) -> void:
    var book: Resource = load(book_path)
    var paints := {}
    # The battle joins parts to draw them in one go. The viewer moves each joint as its own node, so cut them apart again.
    var shapes := WorksBook.shapes(book)
    var inks := WorksBook.outlines(book)
    for i in shapes.size():
        var joint: String = book.joints[i]
        var name := joint
        if joint.contains("__Telescope"):
            name = "Telescope_" + joint.replace("__Telescope", "_")
        var host := model.find_child(name, true, false) as MeshInstance3D
        assert(host != null, "no part named " + name)
        var kind := "eye" if joint == "EyePivot__Eye" else ("gun" if joint.get_slice("__", 0) in ["Dorsal", "R5_Cover"] else "body")
        if not paints.has(kind):
            var paint := WorksBook.paint(book, kind != "body")      # the deep glass: eye and gun only
            for row in [["world_key", 1.0], ["grain", 0.0055], ["led_gap", 0.030], ["optic", {"body": 0.0, "eye": 1.0, "gun": 2.0}[kind]]]:
                paint.set_shader_parameter(row[0], row[1])
            paints[kind] = paint
        var drawn := MeshInstance3D.new()
        drawn.name = "View_" + joint
        drawn.mesh = shapes[i]
        drawn.transform = host.transform.affine_inverse() if not joint.contains("__Telescope") else Transform3D.IDENTITY
        drawn.material_override = paints[kind]
        drawn.set_meta(&"sera_id_parts", book.parts[i])
        drawn.mesh.set_meta(&"sera_id_mesh", inks[i])
        host.mesh = null
        host.add_child(drawn)

## A boss drawn as one welded mesh with a table of joints (TUSKER, game v840: tusker_look.gd): cut it back into one shape per joint,
## since the viewer moves every joint as its own node. The paint is the game's own; its table then holds nothing but "stay where you are".
func _unweld(model: Node3D, look: String) -> void:
    var code: GDScript = load(look)
    var whole := model.find_child("Joined", true, false) as MeshInstance3D
    var ink := model.find_child("Ink", true, false) as MeshInstance3D
    var info: Dictionary = JSON.parse_string(whole.get_meta("extras").join)
    var paint := ShaderMaterial.new()
    if look.ends_with("/downburst_look.gd"):
        # Reuse the game's tones, lamps and eye lenses. It separates the
        # eight fan blades into their own joints before the first frame.
        var appearance: Node = code.attach(model)
        paint = appearance.paint
        info.joints.append_array(appearance.blades)
        appearance.free()
    else:
        paint.shader = code.PAINT
        paint.set_shader_parameter("wear_map", code.WEAR)
        paint.set_shader_parameter("groove_map", code.GROOVE)
    var rows := PackedVector4Array()
    for i in code.ROWS:
        rows.append([Vector4(1, 0, 0, 0), Vector4(0, 1, 0, 0), Vector4(0, 0, 1, 0)][i % 3])
    paint.set_shader_parameter("joint_rows", rows)
    var shapes := _by_joint(whole.mesh, false, info.joints.size())
    var inks := _by_joint(ink.mesh, true, info.joints.size())
    for i in info.joints.size():
        if shapes[i] == null:
            continue
        var drawn := MeshInstance3D.new()
        drawn.name = "View_" + info.joints[i]
        drawn.mesh = shapes[i]
        drawn.material_override = paint
        if inks[i] != null:
            var marks: PackedVector2Array = inks[i].surface_get_arrays(0)[Mesh.ARRAY_TEX_UV]
            var most := 0
            for mark in marks:
                most = maxi(most, int(mark.x + 0.5))
            drawn.set_meta(&"sera_id_parts", most + 1)
            drawn.mesh.set_meta(&"sera_id_mesh", inks[i])
        model.find_child(info.joints[i], true, false).add_child(drawn)
    whole.free()
    ink.free()

## The triangles of each joint. The joint is UV.x of the shape, UV.y of the outline's shape (whose UV.x counts the parts: start at 0 again).
func _by_joint(mesh: Mesh, outline: bool, count: int, color_index: bool = false) -> Array:
    var all := mesh.surface_get_arrays(0)
    var uv: PackedVector2Array
    if color_index:
        for c: Color in all[Mesh.ARRAY_COLOR]:
            uv.append(Vector2(c.a * 255.0, 0.0))
    else:
        uv = all[Mesh.ARRAY_TEX_UV]
    var order: PackedInt32Array = all[Mesh.ARRAY_INDEX]
    var out := []
    out.resize(count)
    for joint in count:
        var to := {}
        var mine := PackedInt32Array()
        for v in order:
            if int((uv[v].y if outline else uv[v].x) + 0.5) == joint:
                if not to.has(v):
                    to[v] = to.size()
                mine.append(to[v])
        if mine.is_empty():
            continue
        assert(mine.size() % 3 == 0)
        var arrays := []
        arrays.resize(Mesh.ARRAY_MAX)
        for kind in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV]:
            if all[kind] == null:
                continue
            var row = all[kind].duplicate()
            row.resize(to.size())
            for v: int in to:
                row[to[v]] = all[kind][v]
            arrays[kind] = row
        if outline:
            var low := INF
            for mark: Vector2 in arrays[Mesh.ARRAY_TEX_UV]:
                low = minf(low, mark.x)
            for k in arrays[Mesh.ARRAY_TEX_UV].size():
                arrays[Mesh.ARRAY_TEX_UV][k] = Vector2(arrays[Mesh.ARRAY_TEX_UV][k].x - low, 0.0)
        arrays[Mesh.ARRAY_INDEX] = mine
        out[joint] = ArrayMesh.new()
        out[joint].add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
    return out

## The same red core and five modules as main.gd's training target, at rest.
func _training_target(top: Node3D) -> void:
    var made: Dictionary = Scaffold.create_anchor(top, Vector3(0, 1.53, 0), Vector3(2.0, 2.0, 3.4), 0)
    var parts := TargetParts.new()
    parts.name = "TargetParts"
    (made.marker as Node3D).add_child(parts)
    (made.collider as Node).queue_free()
    for area in top.find_children("*", "CollisionObject3D", true, false):
        area.queue_free()

func _need(material: Material) -> void:
    var shader := material as ShaderMaterial
    if shader == null:
        return
    _note(shader.shader.code)
    var path := shader.shader.resource_path
    if path != "" and not path.contains("::"):
        needs[path] = true
    for u: Dictionary in shader.shader.get_shader_uniform_list():
        var value: Variant = shader.get_shader_parameter(u["name"])
        if value is Texture2D and value.resource_path != "" and not value.resource_path.contains("::"):
            needs[value.resource_path] = true

func _note(code: String) -> void:
    for hit in RegEx.create_from_string("#include \"(res://[^\"]+)\"").search_all(code):
        if not needs.has(hit.get_string(1)):
            needs[hit.get_string(1)] = true
            _note(FileAccess.get_file_as_string(hit.get_string(1)))

## [node or skeleton, bone, corners]: enough to measure any pose of rigid and skinned meshes.
func _corners(meshes: Array[MeshInstance3D]) -> Array:
    var result := []
    for mesh in meshes:
        if mesh.skin == null:
            result.append([mesh, -1, _eight(mesh.mesh.get_aabb())])
            continue
        var skeleton := mesh.get_node(mesh.skeleton) as Skeleton3D
        var boxes := {}
        for s in mesh.mesh.get_surface_count():
            var arrays := mesh.mesh.surface_get_arrays(s)
            var spots: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
            var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
            var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
            var each := bones.size() / spots.size()
            for i in spots.size():
                for j in each:
                    if weights[i * each + j] < 0.3:
                        continue
                    var bind := bones[i * each + j]
                    var at: Vector3 = mesh.skin.get_bind_pose(bind) * spots[i]
                    boxes[bind] = (boxes[bind] as AABB).expand(at) if boxes.has(bind) else AABB(at, Vector3.ZERO)
        for bind: int in boxes:
            var bone := mesh.skin.get_bind_bone(bind)
            if bone < 0:
                bone = skeleton.find_bone(mesh.skin.get_bind_name(bind))
            result.append([skeleton, bone, _eight(boxes[bind])])
    return result

func _eight(box: AABB) -> PackedVector3Array:
    var result := PackedVector3Array()
    for k in 8:
        result.append(box.get_endpoint(k))
    return result

func _bounds(points: Array) -> Array:
    var lo := Vector3.INF
    var hi := -Vector3.INF
    for row: Array in points:
        var place: Transform3D = row[0].global_transform
        if row[1] >= 0:
            place *= (row[0] as Skeleton3D).get_bone_global_pose(row[1])
        elif not (row[0] as Node3D).is_visible_in_tree():
            continue
        for corner: Vector3 in row[2]:
            lo = lo.min(place * corner)
            hi = hi.max(place * corner)
    return [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]

func _write(path: String, value: Variant) -> void:
    var file := FileAccess.open(path, FileAccess.WRITE)
    file.store_string(JSON.stringify(value))
    file.close()

## Match the destroyed joints used by kite_actor. Each clip resets all three
## breaks so switching from a broken stance back to the entrance is reversible.
func _kite_parts(motion: Animation, base: Node, action: String) -> void:
    var bare := action in ["半身・軽", "両翼折れ", "撃破・半身", "低い突進", "低い突進・左", "床払い", "平手落とし・左", "転輪爪", "飛び退き・軽"]
    var left := bare or action in ["片翼折れ", "半身・片翼"]
    var right := bare or action in ["片翼折れ・右", "半身・片翼・右"]
    var torn := left or right or action in ["下半身破壊", "半身・浮遊", "のけぞり・半身", "爪の連打", "平手落とし"]
    var states := {"Wing_L": not left, "Wing_R": not right, "Pelvis": not torn,
        "Stump_L": left, "Stump_R": right, "Stump_W": torn}
    for joint: String in states:
        var node := base.find_child(joint, true, false)
        var track := motion.add_track(Animation.TYPE_VALUE)
        motion.track_set_path(track, NodePath(String(base.get_path_to(node)) + ":visible"))
        motion.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE)
        motion.track_insert_key(track, 0.0, states[joint])

## The high-detail Kite keeps every joint and clip of the ordinary machine.
## The armour resource stores its joint index in the alpha byte, the ink
## resource uses UV.y. Keep the lamps and the visor from the game's own rig.
func _kite_high(model: Node3D) -> void:
    var look: GDScript = load("res://kite_gate/kite_look.gd")
    var parts := model.find_children("*", "MeshInstance3D", true, false)
    var high: Resource = load(look.HI)
    assert(high.group_sizes[0] == parts.size())
    var armors := _by_joint(high.groups[0], false, parts.size(), true)
    var edges := _by_joint(high.ink, true, parts.size())
    var rows := PackedVector4Array()
    for i in 288:
        rows.append([Vector4(1, 0, 0, 0), Vector4(0, 1, 0, 0), Vector4(0, 0, 1, 0)][i % 3])
    var skin := ShaderMaterial.new()
    skin.shader = look.FINE
    skin.set_shader_parameter("joint_rows", rows)
    for i in parts.size():
        var part: MeshInstance3D = parts[i]
        if not look._surfaces(part, true).is_empty():
            var lamp := MeshInstance3D.new()
            lamp.mesh = look._whole([part], true, false)
            var glow := ShaderMaterial.new()
            glow.shader = look.LAMP_FINE
            glow.set_shader_parameter("joint_rows", rows)
            if part.name == "Head":
                glow.set_shader_parameter("visor", 0)
            lamp.material_override = glow
            lamp.set_meta(&"sera_skip_common_id_outline", true)
            part.add_child(lamp)
        part.mesh = armors[i]
        if part.mesh != null:
            part.material_override = skin
            if edges[i] != null:
                part.set_meta(&"sera_id_parts", 1)
                part.mesh.set_meta(&"sera_id_mesh", edges[i])
