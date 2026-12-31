extends SceneTree
## Runs inside a copy of the game project (res://machine_registry/bake_player.gd).
## Records what the live SeraRig really shows for each full player set: the NEXUS stand,
## idle, four running directions, boost and the slashes. One folder per machine.
## args: output folder, comma separated rig sets [, right and left weapon sets such as LNC,AST]
const PartStats = preload("res://scripts/sera_part_stats.gd")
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
    "Claw_01": "拳撃1", "Claw_02": "拳撃2", "Claw_03": "拳撃3",
    "Blowback": "吹っ飛び", "Knockdown": "ノックダウン", "Falldown": "ノックダウン 3回目"}
## Blown away by a heavy hit, and down when the shield breaks (sera_blowback.gd, game v775). [clip, how far main.gd carries the machine (m)].
const HURTS := [["Blowback", 3.4], ["Knockdown", 1.2], ["Falldown", 1.9]]
## Without a guard there is no shield to break: these are only blown away.
const NO_GUARD := ["D02", "VSP", "BLD"]
## Arms that end in blades (TWN) strike with the same clips under a name of their own.
const BLADES := ["TWN"]
## Arms with a weapon and a chain of their own (KAM, MAK, BLD, RAI, TAR, FUJ): combo set in the game -> name of its strikes.
const OWN := {"KILN": "大槌", "WINCH": "吊り鉤", "SCYTHE": "長刃", "TSUBOMI": "結晶拳", "TARU": "砲拳", "FUJIMAI": "花籠手"}
## The first word of each strike in the game -> combo set. The rabbits' strikes are not named after their set.
const STAGE := {"BUD": "TSUBOMI", "CASK": "TARU", "PETAL": "FUJIMAI"}
var player: CharacterBody3D
var locomotion := {}
var last_velocity := Vector3.ZERO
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
## The energy round the fists of RAI, TAR and FUJ (sera_energy_fist.gd): its pieces swell, spin and brighten by themselves.
## Every row ends with one entry of theirs: [place in the hand joint, brightness, seen] for each piece.
var glow := []
## These four sleeves are hidden at rest. The game moves them in chest space as the shoulder extends.
var shoulder_links := []
## The shapes are already cut and packed for the viewer (bake_works_player.gd): take them, and everything written on them, as they are.
var ready_made := false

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
    clips["wait"] = await _cycle(nodes, null, false, 60, 480, 100)
    for move in [["run_front", 0.0], ["run_back", 180.0], ["run_right", 90.0], ["run_left", -90.0]]:
        clips[move[0]] = await _cycle(nodes, move[1], false, 150, 130, 20)
        locomotion[move[0]] = last_velocity
        _settle()
    clips["boost"] = await _cycle(nodes, 0.0, true, 60, 130, 20)
    locomotion["boost"] = last_velocity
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
    for hurt: Array in _hurts(id):
        var rows := []
        _hurt(hurt, func() -> void: rows.append(_row(nodes)))
        clips[hurt[0]] = [rows, rows.size() / 60.0]
        _settle()
    slot_of = {}
    for slot: String in owned:
        for mesh: Variant in gear.available[id].get(slot, []):
            if mesh != null:
                slot_of[mesh] = slot
    _save(out + "/model.scn", meshes, nodes, rest, clips)
    var list := []
    for clip: String in clips:
        list.append({"id": clip, "label": _label(clip, id, LABELS), "loop": not _strikes(clip) and not HURTS.any(func(hurt: Array) -> bool: return hurt[0] == clip), "box": boxes[clip]})
        if locomotion.has(clip):
            var seconds: float = clips[clip][1]
            var delta: Vector3 = locomotion[clip] * seconds
            list[-1]["travel"] = [[0,0,0,0,0], [seconds, -delta.x, 0.0, -delta.z, 0.0]]
        for hurt: Array in HURTS:
            if hurt[0] == clip:
                list[-1]["travel"] = _thrown(hurt, clips[clip][1])
    var file := FileAccess.open(out + "/machine.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"id": id, "front": -1, "slots": owned, "weapon": id != "VSP" and not fists and own == "", "body": id, "hand": gear.current_for("weapon_r") if fists else hands[0], "shield": hands[1], "clips": list}))
    file.close()
    file = FileAccess.open(out + "/needs.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(needs.keys()))
    file.close()

## Which of the hurts this machine has; none in a game from before v775.
func _hurts(id: String) -> Array:
    return HURTS.filter(func(hurt: Array) -> bool: return rig.animations.has(hurt[0]) and (hurt[0] == "Blowback" or id not in NO_GUARD))

## Hit from the front. The game carries the machine while the rig keeps the planted feet where they stood, so it has to be carried here too;
## the rows are still in the space of the machine, and _thrown tells the viewers the way it went.
func _hurt(hurt: Array, look: Callable) -> void:
    var clip: String = hurt[0]
    var span: float = rig.blowback.seconds(clip)
    rig.blowback.view = 0.0      # the game's camera is behind the machine
    rig.start_blowback(clip, 0.0, hurt[1])
    var frames := roundi(span * 60.0)
    for i in frames + 40:
        look.call()
        if i == frames:
            rig.finish_damage(false)
        player.position.z = float(hurt[1]) * rig.blowback.travelled(clip, minf(1.0, (i + 1.0) / frames))
        rig._process(1.0 / 60.0)
    player.position = Vector3.ZERO

## [[seconds, left, up, ahead (m), left turn (deg)], ...]
func _thrown(hurt: Array, length: float) -> Array:
    var span: float = rig.blowback.seconds(hurt[0])
    var out := []
    for i in 21:
        out.append([snappedf(span * i / 20.0, 0.0001), 0.0, 0.0, snappedf(-float(hurt[1]) * rig.blowback.travelled(hurt[0], i / 20.0), 0.001), 0.0])
    return out + [[snappedf(length, 0.0001), 0.0, 0.0, -float(hurt[1]), 0.0]]

func _new_rig(ids: Array) -> void:
    if player != null:
        player.queue_free()
        await process_frame
    player = CharacterBody3D.new()
    root.add_child(player)
    root.set_meta("sera_quad_lazy_loadout", true)
    rig = Rig.new()
    rig.set_meta("sera_fixed_loadout", {})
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
    shoulder_links = rig.find_children("LINK_*", "MeshInstance3D", true, false).filter(
        func(m: MeshInstance3D) -> bool: return m.get_parent().name == &"Chest" and not m.is_queued_for_deletion())
    glow = []
    var energy: Variant = rig.twin_arms.get("energy") if rig.get("twin_arms") != null else null
    if energy != null and energy.worn != "":
        for side: String in energy.built[energy.worn]:
            for piece: MeshInstance3D in energy.built[energy.worn][side].parts:
                glow.append(piece)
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
    # The idle may stand with its hips off centre (TWN); command_nexus.gd puts every joint back as well.
    var middle: Vector3 = rig.bind_positions[rig.RUN_ROOT_BONE_UUID]
    rig.bones[rig.RUN_ROOT_BONE_UUID].position = middle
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
    if clip.begins_with("Claw_0_"):
        var word := clip.get_slice("_", 2)
        return OWN[STAGE.get(word, word)] + clip.get_slice("_", 3)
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
    var selected := {}
    for slot: String in SLOTS + ["weapon_r", "weapon_l"]:
        selected[slot] = rig.get_equipment_selection(slot)
    var stats := PartStats.build(selected)
    var maximum := float(stats.get("run_speed", 4.875))
    if boost:
        maximum = float(stats.get("boost_speed", 6.09375)) * float(stats.get("boost_speed_mult", 1.0))
    for i in skip + count:
        if heading == null:
            rig.set_moving(false, false, Vector2(0, 1), false)
        else:
            var a := deg_to_rad(heading)
            var speed: Vector3 = rig.v107_move_velocity(Vector3(sin(a), 0, -cos(a)) * maximum, maximum, 1.0 / 60.0, boost)
            rig.v107_visual_forward(Vector3.FORWARD)
            rig.set_moving(true, boost, Vector2(sin(a), cos(a)), false)
            # The procedural gait plants the soles in world space. Keep the row local
            # and give the viewer the matching travel separately.
            player.position += speed / 60.0
            last_velocity = speed
            rig.set_run_gait_speed(speed.length())
        rig._process(1.0 / 60.0)
        if i >= skip:
            rows.append(_row(nodes))
        # Both arm collision passes need their own process frame.
        if heading != null:
            await process_frame
    player.position = Vector3.ZERO
    # One period: the later frame closest to the first one.
    var best := INF
    var period := shortest
    for p in range(shortest, mini(rows.size(), 420 if heading == null else 300)):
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
    _close_glow(loop, rows[period] if period < rows.size() else rows[-1])
    return [loop, period / 60.0]

## While the sets change part by part, the game fits shoulder relays between parts of two machines and throws them away at the end of the frame:
## what is already thrown away is not part of the machine.
func _meshes() -> Array:
    return rig.find_children("*", "MeshInstance3D", true, false).filter(
        func(m: MeshInstance3D) -> bool: return m.mesh != null and not m.is_queued_for_deletion() and (m.is_visible_in_tree() or glow.has(m)) and not unowned.has(m))

func _chain(meshes: Array) -> Array:
    var result := []
    for m: Node in meshes:
        var line := []
        # The energy hangs on the hand itself: its own swelling is in the last entry of the row.
        var at: Node = m.get_parent().get_parent() if glow.has(m) else m.get_parent()
        while at != rig:
            line.push_front(at)
            at = at.get_parent()
        for node: Node in line:
            if not result.has(node):
                result.append(node)
    return result

func _row(nodes: Array) -> Array:
    var row := nodes.map(func(n: Node3D) -> Transform3D:
        return (rig.transform * n.transform) if n.get_parent() == rig else n.transform)
    if not shoulder_links.is_empty():
        row.append(shoulder_links.map(func(m: MeshInstance3D) -> Array: return [m.transform, m.is_visible_in_tree()]))
    if not glow.is_empty():
        row.append(glow.map(func(m: MeshInstance3D) -> Array:
            return [(m.get_parent() as Node3D).transform * m.transform, float((m.material_override as ShaderMaterial).get_shader_parameter("power")), m.visible]))
    return row

## The energy spins on its own clock, so it is not back where it began when the gait is. Turn it a little faster or slower,
## up to the next place that looks the same (every petal is alike), and spread any other difference over the whole loop.
func _close_glow(loop: Array, after: Array) -> void:
    for k in glow.size():
        var petals := _petals(glow[k])
        var turned := 0.0
        var spun: Array = [0.0]
        for f in range(1, loop.size()):
            var row: Array = after if f == loop.size() - 1 else loop[f]
            turned += wrapf(_spin(row[-1][k][0]) - _spin(loop[f - 1][-1][k][0]), -PI, PI)
            spun.append(turned)
        var step := TAU / maxi(1, petals)
        var fix := (snappedf(turned, step) - turned) / maxi(1, loop.size() - 1)
        var first: Array = loop[0][-1][k]
        var drift: Vector3 = first[0].basis.get_scale() - after[-1][k][0].basis.get_scale()
        for f in loop.size():
            var row: Array = after if f == loop.size() - 1 else loop[f]
            var at: Transform3D = row[-1][k][0]
            var size := at.basis.get_scale() + drift * f / maxi(1, loop.size() - 1)
            loop[f] = loop[f].duplicate(true)
            loop[f][-1][k] = [Transform3D(Basis(Vector3.RIGHT, _spin(first[0]) + spun[f] + fix * f).scaled_local(size), at.origin), row[-1][k][1], row[-1][k][2]]

func _spin(at: Transform3D) -> float:
    return atan2(at.basis.y.z, at.basis.y.y)

## How many equal petals a piece has round the arm: the smallest turn that brings every corner onto another one.
func _petals(piece: MeshInstance3D) -> int:
    var spots := {}
    var corners: PackedVector3Array = piece.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
    for v in corners:
        spots[Vector3i((v * 500.0).round())] = true
    for n in range(24, 1, -1):
        var same := true
        for v in corners:
            var at := Vector3i((Basis(Vector3.RIGHT, TAU / n) * v * 500.0).round())
            var near := false
            for x in [-1, 0, 1]:
                for y in [-1, 0, 1]:
                    for z in [-1, 0, 1]:
                        near = near or spots.has(at + Vector3i(x, y, z))
            if not near:
                same = false
                break
        if same:
            return n
    return 1

## MOVES_ONLY=1: only the pose of each clip (every third frame, metres and quaternions), to compare two versions of the calculation.
func _save_moves(path: String, nodes: Array, clips: Dictionary) -> void:
    var moves := {}
    for clip: String in clips:
        var rows: Array = clips[clip][0]
        var lines := []
        for f in range(0, rows.size(), 3):
            var line := []
            for one: Transform3D in rows[f].slice(0, nodes.size()):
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
    # Keep _meshes() intact: Studio uses it to report meshes that appear mid-attack.
    meshes = meshes.filter(func(m: MeshInstance3D) -> bool: return not shoulder_links.has(m))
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
    var relays := []
    for item: Array in (meshes + shoulder_links).map(func(one: Node) -> Array: return [one, null]) + solo:
        var m: MeshInstance3D = item[0]
        var at_glow := glow.find(m)
        var part := MeshInstance3D.new()
        part.name = String(m.name).replace("@", "") if item[1] == null else "Solo_" + String(m.name).replace("@", "")
        part.transform = m.transform if item[1] == null else item[1]
        part.mesh = m.mesh if ready_made else ArrayMesh.new()
        for s in m.mesh.get_surface_count():
            if not ready_made:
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
            if at_glow >= 0:
                part.material_override = materials[source]      # as in the game: no outline, and its brightness is animated
            else:
                part.mesh.surface_set_material(s, materials.get(source))
        if at_glow >= 0:
            part.name = "Energy_%d" % at_glow
            part.transform = (m.get_parent() as Node3D).transform * m.transform
            part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
            part.set_meta("slot", "arms")
            copy[m.get_parent().get_parent()].add_child(part)
        elif m in shoulder_links:
            # The viewer hides the mesh itself when inspecting a single part.
            # Animate a parent instead so a clip cannot override that filter.
            var relay := Node3D.new()
            relay.name = "Slide_" + String(m.name)
            relay.visible = false
            copy[m.get_parent()].add_child(relay)
            relay.owner = top
            relay.add_child(part)
            part.transform = Transform3D.IDENTITY
            relays.append(relay)
        else:
            (copy[m.get_parent()] if item[1] == null else top).add_child(part)
        part.owner = top
        if item[1] == null:
            made[m] = part
        else:
            part.set_meta("solo", true)
        part.layers = m.layers
        for key in m.get_meta_list():
            if ready_made or key in KEPT_META:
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
            for k in relays.size():
                var where := top.get_path_to(relays[k])
                var place := motion.add_track(Animation.TYPE_POSITION_3D)
                var turn := motion.add_track(Animation.TYPE_ROTATION_3D)
                var seen := motion.add_track(Animation.TYPE_VALUE)
                motion.track_set_path(place, where)
                motion.track_set_path(turn, where)
                motion.track_set_path(seen, NodePath(str(where) + ":visible"))
                motion.value_track_set_update_mode(seen, Animation.UPDATE_DISCRETE)
                for f in rows.size():
                    var time := minf(f * motion.length / maxf(rows.size() - 1, 1), motion.length)
                    var link: Array = rows[f][nodes.size()][k]
                    var at: Transform3D = link[0]
                    motion.position_track_insert_key(place, time, at.origin)
                    motion.rotation_track_insert_key(turn, time, at.basis.get_rotation_quaternion())
                    if f == 0 or link[1] != rows[f - 1][nodes.size()][k][1]:
                        motion.track_insert_key(seen, time, link[1])
            motion.optimize(0.0004, 0.002)
            for k in glow.size():
                _glow_tracks(motion, top.get_path_to(made[glow[k]]), rows.map(func(row: Array) -> Array: return row[-1][k]))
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

## Size, spin, brightness and "seen" of one piece of energy.
func _glow_tracks(motion: Animation, where: NodePath, rows: Array) -> void:
    var place := motion.add_track(Animation.TYPE_POSITION_3D)
    var turn := motion.add_track(Animation.TYPE_ROTATION_3D)
    var size := motion.add_track(Animation.TYPE_SCALE_3D)
    for track: int in [place, turn, size]:
        motion.track_set_path(track, where)
    var power := motion.add_track(Animation.TYPE_VALUE)
    motion.track_set_path(power, NodePath(str(where) + ":material_override:shader_parameter/power"))
    var seen := motion.add_track(Animation.TYPE_VALUE)
    motion.track_set_path(seen, NodePath(str(where) + ":visible"))
    motion.value_track_set_update_mode(seen, Animation.UPDATE_DISCRETE)
    for f in rows.size():
        var time := minf(f * motion.length / maxf(rows.size() - 1, 1), motion.length)
        var at: Transform3D = rows[f][0]
        var bulk := at.basis.get_scale()
        var level := snappedf(rows[f][1], 0.002)
        motion.position_track_insert_key(place, time, at.origin)
        motion.rotation_track_insert_key(turn, time, at.basis.get_rotation_quaternion())
        motion.scale_track_insert_key(size, time, bulk)
        motion.track_insert_key(power, time, level)
        if f == 0 or rows[f][2] != rows[f - 1][2]:
            motion.track_insert_key(seen, time, rows[f][2])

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
            var lit := glow.find(m)
            if lit >= 0 and (not rows[f][-1][lit][2] or rows[f][-1][lit][1] < 0.3):
                continue
            var held: Transform3D = m.transform if lit < 0 else rows[f][-1][lit][0]
            var box: AABB = (world.get(m.get_parent() if lit < 0 else m.get_parent().get_parent(), Transform3D.IDENTITY) * held) * m.mesh.get_aabb()
            all = box if all.size == Vector3.ZERO else all.merge(box)
    return [all.position.x, all.position.y, all.position.z, all.end.x, all.end.y, all.end.z]
