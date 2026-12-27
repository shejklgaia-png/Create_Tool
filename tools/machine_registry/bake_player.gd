extends SceneTree
## Runs inside a copy of the game project (res://machine_registry/bake_player.gd).
## Records what the live SeraRig really shows for each full player set: the NEXUS stand,
## idle, four running directions, boost and the slashes. One folder per machine.
## args: output folder, comma separated rig sets [, right and left weapon sets such as LNC,AST]
const Rig = preload("res://scripts/sera_rig.gd")
const NexusPose = preload("res://scripts/sera_nexus_exhibit_pose.gd")
const VespaPose = preload("res://scripts/sera_vespa_pose.gd")
const Catalog = preload("res://scripts/sera_prototype_catalog.gd")
const HandRules = preload("res://scripts/sera_hand_equipment_rules.gd")
const SLOTS := ["head", "torso", "arms", "legs", "booster"]
## What the outline pass and the coated NEON shells read from a mesh.
const KEPT_META := [&"sera_skip_common_id_outline", &"FX_NO_OUTLINE", &"sera_neon_optical_native_tint"]
const LABELS := {"nexus": "ネクサス", "wait": "待機", "run_front": "前進", "run_back": "後退",
    "run_left": "左移動", "run_right": "右移動", "boost": "ブースト", "melee1": "斬撃1", "Melee2": "斬撃2", "Melee3": "斬撃3",
    "Claw_01": "拳撃1", "Claw_02": "拳撃2", "Claw_03": "拳撃3"}
## Arms that end in blades (TWN) strike with the same clips under a name of their own.
const BLADES := ["TWN"]
## Arms with a weapon and a chain of their own (KAM, MAK, BLD): combo set in the game -> name of its strikes.
const OWN := {"KILN": "大槌", "WINCH": "吊り鉤", "SCYTHE": "長刃"}
var player: CharacterBody3D
var rig: Node3D
var gear: RefCounted
## What it carries: the plain sword and shield unless the third argument names others.
var hands := ["AMB", "AMB"]
var needs := {}
var slot_of := {}
var unowned := {}
var boxes := {}
## Loose copies shown by a clip of their own: [mesh node, place in the model]. bake_weapon.gd fills it.
var solo := []
## Meshes the game shows and hides during a clip: mesh -> {clip: one bool per frame}.
var shown := {}

func _initialize() -> void:
    await process_frame
    var args := OS.get_cmdline_user_args()
    if args.size() > 2:
        hands = Array(args[2].split(","))
    for id: String in args[1].split(","):
        needs = {}
        boxes = {}
        DirAccess.make_dir_recursive_absolute(args[0] + "/" + id)
        await _bake(args[0] + "/" + id, id)
    quit()

func _bake(out: String, id: String) -> void:
    var ids := []
    var owned := []
    for slot: String in SLOTS:
        var found := false
        for part: String in Catalog.ORDER:
            var spec: Dictionary = Catalog.spec(part)
            found = found or (spec.rig_set == id and spec.slot == slot)
        ids.append(id if found else "NONE")
        if found:
            owned.append(slot)
    await _new_rig(ids)
    # A machine without a slot of its own is shown without the rig's default part there.
    var nodes := _chain(_meshes())
    var clips := {}
    _nexus(id)
    clips["nexus"] = [[_row(nodes), _row(nodes)], 1.0]
    await _new_rig(ids)
    var meshes := _meshes()
    nodes = _chain(meshes)
    var rest := _row(nodes)
    clips["wait"] = _cycle(nodes, null, false, 60, 480, 100)
    for move in [["run_front", 0.0], ["run_back", 180.0], ["run_right", 90.0], ["run_left", -90.0]]:
        clips[move[0]] = _cycle(nodes, move[1], false, 150, 130, 20)
        _settle()
    clips["boost"] = _cycle(nodes, 0.0, true, 60, 130, 20)
    _settle()
    # The fighting arms (RBD) and the twin blade arms (TWN) carry nothing: they strike with their own fists or blades, through the clips of the claws.
    var fists: bool = gear.claw_equipped()
    # The tool arms (KAM, MAK) and the long blade arms (BLD) have three strikes of their own.
    var own := String(HandRules.ARM_COMBOS.get(gear.current_for("weapon_r"), ""))
    var strikes: Array = ["Claw_01", "Claw_02", "Claw_03"] if fists else ["melee1", "Melee2", "Melee3"]
    if own != "":
        assert(OWN.has(own))
        strikes = (rig.claw_arms.combo().stages as Array).map(func(stage: String) -> String: return "Claw_0_" + stage)
    # The game gives the Vespa arms no weapon and no attack.
    if id != "VSP":
        for strike: String in strikes:
            var rows := []
            rig.start_strike(strike)
            for i in roundi(float(rig.animations[strike]["length"]) * 60.0):
                rows.append(_row(nodes))
                rig._process(1.0 / 60.0)
            rig.finish_attack(false, false, true)
            # These strikes end in the air; record the whole way down.
            for i in 40 if own == "" else roundi(float(rig.animations[strike.replace("Claw_0_", "Claw_Return_")]["length"]) * 60.0) + 12:
                rows.append(_row(nodes))
                rig._process(1.0 / 60.0)
            clips[strike] = [rows, rows.size() / 60.0]
            _settle()
    slot_of = {}
    for slot: String in owned:
        for mesh: Variant in gear.available[id].get(slot, []):
            if mesh != null:
                slot_of[mesh] = slot
    _save(out + "/model.scn", meshes, nodes, rest, clips)
    var list := []
    for clip: String in clips:
        list.append({"id": clip, "label": _label(clip, id, LABELS), "loop": not _strikes(clip), "box": boxes[clip]})
    var file := FileAccess.open(out + "/machine.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"id": id, "front": -1, "slots": owned, "weapon": id != "VSP" and not fists, "body": id, "hand": gear.current_for("weapon_r") if fists else hands[0], "shield": hands[1], "clips": list}))
    file.close()
    file = FileAccess.open(out + "/needs.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(needs.keys()))
    file.close()

func _new_rig(ids: Array) -> void:
    if player != null:
        player.queue_free()
        await process_frame
    player = CharacterBody3D.new()
    root.add_child(player)
    rig = Rig.new()
    rig.set_meta("sera_combat_neck_fit", true)
    rig.position.y = 0.195
    player.add_child(rig)
    rig.enable_v107_locomotion()
    await process_frame
    rig.set_process(false)
    gear = rig.equipment_handler
    for k in SLOTS.size():
        gear.select_part(SLOTS[k], ids[k], false)
    # The long blade arms (BLD) fight with their own blades unless another weapon is asked for.
    var blades := HandRules.arm_blade_choice({"arms": ids[SLOTS.find("arms")]})
    gear.select_part("weapon_r", blades if blades != "" and hands[0] == "AMB" else hands[0], false)
    gear.select_part("weapon_l", hands[1], false)
    for i in 30:
        rig._process(1.0 / 60.0)
    unowned = {}
    for k in SLOTS.size():
        if ids[k] == "NONE":
            for worn: String in gear.available:
                for mesh: Variant in gear.available[worn].get(SLOTS[k], []):
                    if mesh != null:
                        unowned[mesh] = true

## The same order as command_nexus.gd, with the soles on the viewer floor.
func _nexus(legs: String) -> void:
    rig.set_exhibition_mode(true)      # as command_nexus.gd does
    gear.attachment_runtime.restore()
    gear.split_joints.restore()
    # The same leg substitutes as command_nexus.gd.
    var turns: Dictionary = NexusPose.LEGS["WHT" if legs in ["D02", "VSP", "NEON"] else legs]["rotations"]
    for bone: Node3D in rig.bones.values():
        var joint := String(bone.name)
        if turns.has(joint):
            bone.quaternion = turns[joint]
        elif legs == "VSP" and VespaPose.EXHIBIT.has(joint):
            bone.quaternion = VespaPose.EXHIBIT[joint]
        elif NexusPose.UPPER.has(joint):
            bone.quaternion = NexusPose.UPPER[joint]
    if gear.claw_equipped():
        rig.present_heavy_exhibit() # the fists have a stand of their own
    gear.refresh_r24_motion(false)
    var lift: float = gear.neck_seat_y(gear.current_for("head"), gear.current_for("torso"))
    if not is_zero_approx(lift):
        gear.attachment_runtime.translate_local(rig.get_node("Waist/Torso/Chest/Neck"), Vector3.UP * lift)
    var soles: Dictionary = gear.get_active_foot_heights()
    rig.position.y = -minf(float(soles["L"]), float(soles["R"]))

func _label(clip: String, id: String, names: Dictionary) -> String:
    for set_id: String in OWN:
        if clip.begins_with("Claw_0_" + set_id):
            return OWN[set_id] + clip.get_slice("_", 3)
    return _named(names[clip], id)

func _named(label: String, id: String) -> String:
    return label.replace("拳撃", "双剣") if id in BLADES else label

func _strikes(clip: String) -> bool:
    return clip.to_lower().begins_with("melee") or clip.begins_with("Claw_0")

func _settle() -> void:
    for i in 90:
        rig.set_moving(false, false, Vector2(0, 1), false)
        rig._process(1.0 / 60.0)

func _cycle(nodes: Array, heading: Variant, boost: bool, skip: int, count: int, shortest: int) -> Array:
    var rows := []
    for i in skip + count:
        if heading == null:
            rig.set_moving(false, false, Vector2(0, 1), false)
        else:
            var a := deg_to_rad(heading)
            var speed: Vector3 = rig.v107_move_velocity(Vector3(sin(a), 0, -cos(a)) * 4.0625, 4.0625, 1.0 / 60.0, boost)
            rig.set_moving(true, boost, Vector2(sin(a), cos(a)), false)
            rig.set_run_gait_speed(speed.length())
        rig._process(1.0 / 60.0)
        if i >= skip:
            rows.append(_row(nodes))
    # One period: the later frame closest to the first one.
    var best := INF
    var period := shortest
    for p in range(shortest, mini(rows.size(), 300)):
        var miss := 0.0
        for k in nodes.size():
            miss += 1.0 - absf((rows[0][k].basis.get_rotation_quaternion() as Quaternion).dot(rows[p][k].basis.get_rotation_quaternion()))
            miss += rows[0][k].origin.distance_to(rows[p][k].origin)
        if miss < best * 0.98:
            best = miss
            period = p
    print("CYCLE ", rig.current_clip, " ", heading, " boost ", boost, " frames ", period, " miss ", best)
    var loop := rows.slice(0, period)
    loop.append(rows[0])
    return [loop, period / 60.0]

func _meshes() -> Array:
    return rig.find_children("*", "MeshInstance3D", true, false).filter(
        func(m: MeshInstance3D) -> bool: return m.mesh != null and m.is_visible_in_tree() and not unowned.has(m))

func _chain(meshes: Array) -> Array:
    var result := []
    for m: Node in meshes:
        var line := []
        var at: Node = m.get_parent()
        while at != rig:
            line.push_front(at)
            at = at.get_parent()
        for node: Node in line:
            if not result.has(node):
                result.append(node)
    return result

func _row(nodes: Array) -> Array:
    return nodes.map(func(n: Node3D) -> Transform3D:
        return (rig.transform * n.transform) if n.get_parent() == rig else n.transform)

## MOVES_ONLY=1: only the pose of each clip (every third frame, metres and quaternions), to compare two versions of the calculation.
func _save_moves(path: String, nodes: Array, clips: Dictionary) -> void:
    var moves := {}
    for clip: String in clips:
        var rows: Array = clips[clip][0]
        var lines := []
        for f in range(0, rows.size(), 3):
            var line := []
            for one: Transform3D in rows[f]:
                var turn := one.basis.get_rotation_quaternion()
                for value: float in [one.origin.x, one.origin.y, one.origin.z, turn.x, turn.y, turn.z, turn.w]:
                    line.append(snappedf(value, 0.00001))
            lines.append(line)
        moves[clip] = {"length": clips[clip][1], "rows": lines}
        boxes[clip] = []
    var file := FileAccess.open(path.get_base_dir() + "/moves.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"nodes": nodes.map(func(n: Node) -> String: return String(n.name)), "clips": moves}))
    file.close()

func _save(path: String, meshes: Array, nodes: Array, rest: Array, clips: Dictionary) -> void:
    if OS.get_environment("MOVES_ONLY") == "1":
        _save_moves(path, nodes, clips)
        return
    var top := Node3D.new()
    top.name = "Machine"
    var copy := {rig: top}
    for k in nodes.size():
        var node := Node3D.new()
        node.name = String(nodes[k].name).replace("@", "")
        node.transform = rest[k]
        copy[nodes[k].get_parent()].add_child(node)
        node.owner = top
        copy[nodes[k]] = node
    var materials := {}
    var made := {}
    for item: Array in meshes.map(func(one: Node) -> Array: return [one, null]) + solo:
        var m: MeshInstance3D = item[0]
        var part := MeshInstance3D.new()
        part.name = String(m.name).replace("@", "") if item[1] == null else "Solo_" + String(m.name).replace("@", "")
        part.transform = m.transform if item[1] == null else item[1]
        part.mesh = ArrayMesh.new()
        for s in m.mesh.get_surface_count():
            part.mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, m.mesh.surface_get_arrays(s))
            var source := m.get_active_material(s)
            if source != null and not materials.has(source):
                materials[source] = source.duplicate()
                if source is ShaderMaterial:
                    _note(source.shader.code)
                    if source.shader.resource_path != "" and not source.shader.resource_path.contains("::"):
                        needs[source.shader.resource_path] = true
                    for u: Dictionary in source.shader.get_shader_uniform_list():
                        var value: Variant = source.get_shader_parameter(u["name"])
                        if value is Texture2D and value.resource_path != "":
                            needs[value.resource_path] = true
            part.mesh.surface_set_material(s, materials.get(source))
        (copy[m.get_parent()] if item[1] == null else top).add_child(part)
        part.owner = top
        if item[1] == null:
            made[m] = part
        else:
            part.set_meta("solo", true)
        part.layers = m.layers
        for key in m.get_meta_list():
            if key in KEPT_META:
                part.set_meta(key, m.get_meta(key))
        for owner: Node in [m, m.get_parent()]:
            if slot_of.has(owner):
                part.set_meta("slot", slot_of[owner])
    if not clips.is_empty():
        var library := AnimationLibrary.new()
        for clip: String in clips:
            var rows: Array = clips[clip][0]
            var motion := Animation.new()
            motion.length = clips[clip][1]
            for k in nodes.size():
                var where := top.get_path_to(copy[nodes[k]])
                var place := motion.add_track(Animation.TYPE_POSITION_3D)
                motion.track_set_path(place, where)
                var turn := motion.add_track(Animation.TYPE_ROTATION_3D)
                motion.track_set_path(turn, where)
                for f in rows.size():
                    var time := minf(f * motion.length / maxf(rows.size() - 1, 1), motion.length)
                    motion.position_track_insert_key(place, time, rows[f][k].origin)
                    motion.rotation_track_insert_key(turn, time, rows[f][k].basis.get_rotation_quaternion())
            motion.optimize(0.0004, 0.002)
            for m: Node in shown:
                if not shown[m].has(clip):
                    continue
                var seen: Array = shown[m][clip]
                var track := motion.add_track(Animation.TYPE_VALUE)
                motion.track_set_path(track, NodePath(str(top.get_path_to(made[m])) + ":visible"))
                motion.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE)
                for f in seen.size():
                    if f == 0 or seen[f] != seen[f - 1]:
                        motion.track_insert_key(track, minf(f * motion.length / maxf(seen.size() - 1, 1), motion.length), seen[f])
            motion.loop_mode = Animation.LOOP_NONE if _strikes(clip) else Animation.LOOP_LINEAR
            library.add_animation(clip, motion)
            boxes[clip] = _box(meshes, nodes, rows)
        var animator := AnimationPlayer.new()
        animator.name = "AnimationPlayer"
        top.add_child(animator)
        animator.owner = top
        animator.root_node = NodePath("..")
        animator.add_animation_library("", library)
    var packed := PackedScene.new()
    packed.pack(top)
    print("SAVE ", path.get_file(), " ", error_string(ResourceSaver.save(packed, path, ResourceSaver.FLAG_COMPRESS)), " meshes ", meshes.size(), " nodes ", nodes.size())
    top.free()

func _note(code: String) -> void:
    var find := RegEx.create_from_string("#include \"(res://[^\"]+)\"")
    for hit in find.search_all(code):
        if not needs.has(hit.get_string(1)):
            needs[hit.get_string(1)] = true
            _note(FileAccess.get_file_as_string(hit.get_string(1)))

## Floor-to-top box of the whole clip, so the viewer never cuts a swing.
func _box(meshes: Array, nodes: Array, rows: Array) -> Array:
    var all := AABB()
    var index := {}
    for k in nodes.size():
        index[nodes[k]] = k
    for f in range(0, rows.size(), maxi(1, rows.size() / 12)):
        var world := {}
        for k in nodes.size():
            var above: Node = nodes[k].get_parent()
            world[nodes[k]] = (world[above] if world.has(above) else Transform3D.IDENTITY) * rows[f][k]
        for m: MeshInstance3D in meshes:
            var box: AABB = (world.get(m.get_parent(), Transform3D.IDENTITY) * m.transform) * m.mesh.get_aabb()
            all = box if all.size == Vector3.ZERO else all.merge(box)
    return [all.position.x, all.position.y, all.position.z, all.end.x, all.end.y, all.end.z]
