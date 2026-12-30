extends "res://machine_registry/bake_player.gd"
## Every attack of the game on the bodies of the player machines, for Motion Studio (studio_attacks.py adds them to model.glb).
## args: work folder, comma separated rig sets. Work folder: joints.json = {ID: {"joints": [names in model.glb], "r": weapon, "l": shield}}
## KITS=GREAT,LONG in the environment: only those rows of studio_attack_table.gd, to share the work between processes.
## CLIPS=GHEAVY: of those kits, only the clips with this in their name (BODY is always whole), for studio_attacks.py swap.
## Writes ID_KIT/clips.json (what was recorded), ID_KIT/raw.json (the weapon) and ID_KIT/rows.bin: for each clip, frames x (joints x 7 + items x 11) little endian floats.
## joint: place and turn; item: place, turn, scale, seen (0 or 1). All in the space the machine stands in.
const Table = preload("res://machine_registry/studio_attack_table.gd")
const HeavySword = preload("res://scripts/sera_wr05.gd")
const Hammer = preload("res://scripts/sera_hammer.gd")
const Punch = preload("res://scripts/sera_vespa_punch.gd")
const Dump = preload("res://machine_registry/studio_dump.gd")
var ask := {}
var bin: FileAccess
var records := []
var joints := []
var items := []
var known := []
var stray := {}
var floating := false # a move that charges from tap to tap: the machine hovers until the player taps again

func _bake(out: String, id: String) -> void:
    var work := out.get_base_dir()
    ask = JSON.parse_string(FileAccess.get_file_as_string(work + "/joints.json"))[id]
    var ids := []
    for slot: String in SLOTS:
        ids.append(id if Catalog.ORDER.any(func(part: String) -> bool: return Catalog.spec(part).rig_set == id and Catalog.spec(part).slot == slot) else "NONE")
    var chosen := {"arms": id if ids[2] != "NONE" else "A"}
    var only := OS.get_environment("KITS")
    for kit: Dictionary in Table.KITS:
        if only != "" and kit.name not in only.split(","):
            continue
        var item: String = kit.item if kit.item != "" else String(ask.r)
        if kit.name == "VESPA":
            if id != HandRules.VESPA_ARMS:
                continue
        elif kit.name == "OWN": # arms that are weapons themselves; their strikes are in model.glb already
            item = HandRules.built_in_weapon(chosen) if HandRules.arm_blade_choice(chosen) == "" else HandRules.arm_blade_choice(chosen)
            if item == "":
                continue
        elif kit.name not in ["BODY", "HURT"]:
            if id == HandRules.VESPA_ARMS or HandRules.effective(chosen.merged({"weapon_r": item}), "weapon_r") != item:
                continue
        await _kit(kit, item, ids, id, work + "/%s_%s" % [id, kit.name])

func _kit(kit: Dictionary, item: String, ids: Array, id: String, out: String) -> void:
    DirAccess.make_dir_recursive_absolute(out)
    bin = FileAccess.open(out + "/rows.bin", FileAccess.WRITE)
    records = []
    HandRules.combo_slots = {}
    hands = [item, String(ask.l)]
    if String(kit.get("group", "")) != "":
        HandRules.combo_slots = {kit.group: kit.clips[0][1]} # a new dictionary each time: the game keeps the answers until it is replaced
    await _new_rig(ids)
    if kit.name == "SWORD": # _new_rig gives the long blade arms (BLD) their own blades when the plain sword is asked for
        gear.select_part("weapon_r", item, false)
    for i in 60:
        rig._process(1.0 / 60.0)
        if i < 6:
            await process_frame
    # Joints by the names model.glb has for them.
    var body := _meshes()
    var word_of := {}
    for node: Node in _chain(body):
        var word := String(node.name).trim_prefix("SPLIT_%s_" % id).trim_prefix(id + "_").replace("BOOSTER_" + id, "BOOSTER")
        while word_of.has(word):
            word += "b"
        word_of[word] = node
    known = body
    stray = {}
    joints = []
    for word: String in ask.joints:
        var node: Node = word_of.get(word, word_of.get(id + "_" + word, word_of.get(word.trim_prefix(id + "_"))))
        for bone: Node3D in rig.bones.values():
            if node == null and String(bone.name) == word:
                node = bone
        joints.append(node)
    # Whatever the hands carry, and the plain sword and shield when they are put away.
    items = []
    var own := []
    for m: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
        var held: bool = false
        for one: Variant in gear.available.get(item, {}).get("weapon_r", []):
            held = held or (one != null and (m == one or one.is_ancestor_of(m)))
        if gear.katana_drawn_meshes.has(m) or gear.katana_sheathed_blade_meshes.has(m):
            held = m.get_meta("sera_equipment_set", "") == item
        held = held or (rig.twin_arms != null and rig.twin_arms.get("_katana_drawn").get(item, []).has(m)) # the blade in the hand during the combo sets
        if held and kit.name not in ["OWN", "BODY", "HURT"] and m.mesh != null and m.mesh.get_surface_count() > 0 and not glow.has(m):
            items.append(m)
        elif body.has(m) and not glow.has(m):
            own.append([String(m.name), String(m.get_parent().name), _tris(m.mesh)])
    var few := OS.get_environment("CLIPS")
    for clip: Array in kit.clips:
        if few != "" and kit.name != "BODY" and not few in String(clip[0]):
            continue
        if String(kit.get("group", "")) != "" and HandRules.combo_choice(kit.group) != clip[1]:
            HandRules.combo_slots = {kit.group: clip[1]}
            gear._apply_part_visibility() # as when the player changes the set: the drawn blade moves to the hand
            _settle()
        _play(kit, clip)
    if kit.name == "BODY": # the still stand tells studio_attacks.py how far the joints of model.glb were moved onto their hinges
        _nexus(String(ids[3]))
        var start := bin.get_position()
        records.append({"game": "nexus", "set": "", "name": "", "after": "", "start": start, "frames": _still()})
    var parts := []
    if not items.is_empty() and kit.name != "BODY":
        for k in items.size():
            var materials := []
            for s in items[k].mesh.get_surface_count():
                materials.append(items[k].get_active_material(s))
            parts.append({"node": k, "at": Transform3D.IDENTITY, "mesh": items[k].mesh, "materials": materials})
        Dump.write(out, [], parts, {})
    var file := FileAccess.open(out + "/clips.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"kit": kit.name, "title": kit.title, "item": item, "joints": ask.joints, "items": items.map(func(m: Node) -> String: return String(m.name)), "own": own, "stray": stray.keys(),
        "missing": range(joints.size()).filter(func(k: int) -> bool: return joints[k] == null).map(func(k: int) -> String: return ask.joints[k]), "clips": records}))
    file.close()
    bin.close()
    print("ATTACKS ", id, " ", kit.name, " ", records.size())

func _tris(mesh: Mesh) -> int:
    return mesh.get_faces().size() / 3

func _still() -> int:
    bin.store_buffer(_line().to_byte_array())
    return 1

func _rows(count: int) -> int:
    for i in count:
        if i % 8 == 0: # anything seen now that is neither body nor weapon would be missing in Motion Studio
            for m: Node in _meshes():
                if not known.has(m) and not items.has(m) and not glow.has(m) and not "Exhaust" in String(rig.get_path_to(m)):
                    stray[String(rig.get_path_to(m)).right(60)] = true
        bin.store_buffer(_line().to_byte_array())
        _step()
    return count

## One frame of the game. main.gd tells the arms every frame whether they hover (fly), and the hover rises once a drawn frame.
func _step() -> void:
    if rig.twin_arms != null and rig.twin_arms.has_method("fly"):
        rig.twin_arms.fly(Vector2.ZERO, 1.0 / 60.0, floating)
        if floating:
            rig.twin_arms.set("_lift_tick", -1)
    rig._process(1.0 / 60.0)

func _line() -> PackedFloat32Array:
    var row := PackedFloat32Array()
    var base: Transform3D = (rig.get_parent() as Node3D).global_transform.affine_inverse()
    for node: Variant in joints:
        row.append_array(PackedFloat32Array(Dump.place(base * (node as Node3D).global_transform if node != null else Transform3D.IDENTITY)))
    for m: MeshInstance3D in items:
        var at: Transform3D = base * m.global_transform
        row.append_array(PackedFloat32Array(Dump.place(at) + Dump.triple(at.basis.get_scale()) + [1.0 if m.is_visible_in_tree() else 0.0]))
    return row

func _length(clip: String) -> int:
    return roundi(float(rig.animations[clip]["length"]) * 60.0)

func _play(kit: Dictionary, clip: Array) -> void:
    var game: String = clip[0]
    var count := 0
    var start := bin.get_position()
    if kit.name == "HURT":
        for hurt: Array in _hurts(String(gear.current_for("arms"))):
            if hurt[0] == game:
                var seen := [0]
                _hurt(hurt, func() -> void:
                    bin.store_buffer(_line().to_byte_array())
                    seen[0] += 1)
                count = seen[0]
                records.append({"game": game, "set": clip[1], "name": clip[2], "after": "", "start": start, "frames": count, "travel": _thrown(hurt, count / 60.0)})
        _settle()
        return
    if game in ["Guard", "Bash"] and kit.name == "SWORD" and not HandRules.left_hand_available({"arms": gear.current_for("arms")}):
        return # no hand for a shield
    if game == "Guard":
        rig.start_guard()
        count = _rows(60)
        rig.finish_guard()
        count += _rows(40)
    elif game == "Bash":
        rig.start_bash()
        count = _rows(_length("Bash"))
        rig.finish_attack(false, false, true)
        count += _rows(40)
    elif game in ["Kick_r", "Kick_l"]:
        if not rig.start_side_kick(1 if game == "Kick_r" else -1, float(rig.animations.get(rig._side_kick_clip_for(1 if game == "Kick_r" else -1), {"length": 0.5})["length"])):
            return
        count = _rows(_length(rig.current_clip))
        rig.finish_side_step(false)
        count += _rows(40)
    elif game == "Kick_b":
        if not rig.has_back_somersault_clip() or not rig.start_back_somersault():
            return
        var frames := 48 # BACK_SOMERSAULT_FLIGHT_SECONDS of main.gd
        for f in frames:
            rig.set_back_somersault_progress(float(f) / frames)
            count += _rows(1)
        rig.start_landing(true)
        for f in 12:
            rig.set_landing_progress(float(f) / 12)
            count += _rows(1)
        rig.finish_jump(false)
        count += _rows(30)
    elif game.begins_with("Vespa"):
        if clip[3] != "":
            rig.start_vespa_motion(clip[3])
            var stage := Punch.CLIPS.find(clip[3])
            for i in Punch.LINK[stage]:
                rig._process(1.0 / 60.0)
        if not rig.start_vespa_motion(game):
            return
        count = _rows(_length(game))
        rig.finish_attack(false, false, true)
        count += _rows(40)
    else:
        # A move that follows another one begins where the player can really link it.
        if clip[3] != "":
            rig.start_strike(clip[3])
            var info: Dictionary = rig.claw_arms.clip_info(clip[3]) if clip[3].begins_with("Claw_0_") else {}
            floating = str(info.get("charge", "")) == "tap"
            for i in int(info.get("cancel", _length(clip[3]))):
                _step()
        rig.start_strike(game)
        var move: Dictionary = rig.claw_arms.clip_info(game) if game.begins_with("Claw_0_") else {}
        floating = str(move.get("charge", "")) == "tap"
        # A charge from tap to tap is held until its last level is full, a little longer than that. The game never leaves it by itself.
        var hover := floating
        count = _rows(int(move.levels[-1]) + 12 if hover else _length(game))
        floating = false
        rig.finish_attack(false, false, true)
        var back := 40
        if game in Hammer.STRIKES:
            back = _length(Hammer.BACKS[Hammer.STRIKES.find(game)]) + 12
        elif game.begins_with("Claw_0_"):
            back = _length(game.replace("Claw_0_", "Claw_Return_")) + 12
        elif String(rig.current_clip).begins_with("Katana_noto"):
            back = _length(rig.current_clip) + 20
        count += 0 if hover else _rows(back)
    _settle()
    assert(count > 0)
    records.append({"game": game, "set": clip[1], "name": clip[2], "after": clip[3], "start": start, "frames": count})
