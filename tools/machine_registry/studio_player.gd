extends "res://machine_registry/bake_player.gd"
## The same recording as bake_player.gd, written for Motion Studio. args: output folder, comma separated rig sets [, right and left weapon sets]
## The game hangs its elbow, knee and abdomen links beside the limb they drive. Motion Studio turns one joint at a
## time, so the links become the parents (Thigh > Knee > LowerLeg); every recorded frame keeps its world pose.
const Dump = preload("res://machine_registry/studio_dump.gd")
const NAMES := {"nexus": "ネクサス", "wait": "待機-loop", "run_front": "前進-loop", "run_back": "後退-loop", "run_left": "左移動-loop",
    "run_right": "右移動-loop", "boost": "ブースト-loop", "melee1": "斬撃1", "Melee2": "斬撃2", "Melee3": "斬撃3",
    "Claw_01": "拳撃1", "Claw_02": "拳撃2", "Claw_03": "拳撃3"}

## studio_attacks.gd records these for Motion Studio, with the attacks.
func _hurts(_id: String) -> Array:
    return []

func _save(path: String, meshes: Array, nodes: Array, _rest: Array, clips: Dictionary) -> void:
    var id := path.get_base_dir().get_file()
    # A fitting that never moves on its own (thruster nozzles, coloured shells) belongs to the joint that carries it.
    var called := {}
    var carrier := {}
    var fixed := {}
    for k in nodes.size():
        var node: Node3D = nodes[k]
        var moves := false
        for clip: String in clips:
            for row: Array in clips[clip][0]:
                moves = moves or not (row[k] as Transform3D).is_equal_approx(clips["wait"][0][0][k])
        var word := String(node.name)
        if moves or rig.bones.values().has(node) or word.begins_with("SPLIT_") or word.begins_with("BOOSTER_") or word in ["Sword", "Shield"]:
            word = word.trim_prefix("SPLIT_%s_" % id).trim_prefix(id + "_").replace("BOOSTER_" + id, "BOOSTER")
            while called.has(word):
                word += "b"
            called[word] = node
            carrier[node] = node
            fixed[node] = Transform3D.IDENTITY
        else:
            carrier[node] = carrier[node.get_parent()]
            fixed[node] = fixed[node.get_parent()] * (clips["wait"][0][0][k] as Transform3D)
    var above := {}
    for word: String in called:
        var parent: Node = called[word].get_parent()
        above[word] = String(called.find_key(carrier[parent])) if carrier.has(parent) else ""
    if called.has("Abdomen_2"):
        above["Abdomen_2"] = "Abdomen_1"
        above["Chest"] = "Abdomen_2"
    for side in ["L", "R"]:
        for pair in [["LowerLeg_", "Knee_"], ["Forearm_", "Elbow_"]]:
            if called.has(pair[1] + side):
                above[pair[0] + side] = pair[1] + side
    # The Kurogane pack hangs on the waist and stays level, although the game keeps its node under the chest.
    if id == "KRG" and called.has("BOOSTER"):
        above["BOOSTER"] = "Waist"
    var holds := {}
    for mesh: Node in meshes:
        if not glow.has(mesh):
            holds[carrier[mesh.get_parent()]] = true
    if not holds.has(called["Torso"]) and not above.values().has("Torso"):
        called.erase("Torso")
    var order: Array[String] = []
    while order.size() < called.size():
        for word: String in called:
            if word not in order and (above[word] == "" or above[word] in order):
                order.append(word)
    # Every frame: world pose of the game's own chain, then relative to the new parent.
    var index := {}
    for k in nodes.size():
        index[nodes[k]] = k
    var made := {}
    var spots := {}
    for word in order:
        spots[word] = []
    for clip: String in clips:
        var rows: Array = clips[clip][0]
        var length: float = clips[clip][1]
        var count := maxi(1, roundi(length * 60.0))
        var out := []
        for f in count + 1:
            var at := f * (rows.size() - 1.0) / count
            var low := mini(int(at), rows.size() - 2)
            var world := {}
            for k in nodes.size():
                var one: Transform3D = rows[low][k].interpolate_with(rows[low + 1][k], at - low)
                world[nodes[k]] = world.get(nodes[k].get_parent(), Transform3D.IDENTITY) * one
            var line := []
            for word in order:
                var parent: Transform3D = world[called[above[word]]] if above[word] != "" else Transform3D.IDENTITY
                var local := parent.affine_inverse() * (world[called[word]] as Transform3D)
                spots[word].append(local.origin)
                line.append(Dump.place(local))
            out.append(line)
        boxes[clip] = []
        made[_label(clip, id, NAMES)] = {"length": length, "rows": out}
    # Rest: no joint turned, each joint at its usual distance, soles on the floor.
    var joints := []
    var rest := {}
    for word in order:
        var middle := Vector3.ZERO
        for axis in 3:
            var values: Array = spots[word].map(func(v: Vector3) -> float: return v[axis])
            values.sort()
            middle[axis] = values[values.size() / 2]
        if word == "Waist":
            middle = Vector3.ZERO
        rest[word] = (rest[above[word]] if above[word] != "" else Transform3D.IDENTITY) * Transform3D(Basis.IDENTITY, middle)
        joints.append({"name": word, "parent": order.find(above[word]), "t": Dump.triple(middle), "r": [0, 0, 0, 1]})
    var parts := []
    var floor_at := INF
    for m: MeshInstance3D in meshes:
        if m.layers == 0:
            continue # NEON's hidden original: its layers are drawn instead.
        # The energy of RAI, TAR and FUJ: Motion Studio turns joints only, so it stays on the hand as it looks while they wait.
        var lit := glow.find(m)
        if lit >= 0:
            var held: Array = clips["wait"][0][0][-1][lit]
            var hand: Node = m.get_parent().get_parent()
            if held[2]:
                parts.append({"node": order.find(called.find_key(carrier[hand])), "at": fixed[hand] * (held[0] as Transform3D), "mesh": m.mesh, "materials": [m.material_override]})
            continue
        var word: String = called.find_key(carrier[m.get_parent()])
        var at: Transform3D = fixed[m.get_parent()] * m.transform
        var materials := []
        for s in m.mesh.get_surface_count():
            materials.append(m.get_active_material(s))
        parts.append({"node": order.find(word), "at": at, "mesh": m.mesh, "materials": materials})
        if word not in ["Sword", "Shield"]:
            floor_at = minf(floor_at, ((rest[word] * at) * m.mesh.get_aabb()).position.y)
    joints[order.find("Waist")].t[1] = -floor_at
    Dump.write(path.get_base_dir(), joints, parts, made)
