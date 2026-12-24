extends SceneTree
## Motion Studio data of the machines that have no GLB of their own in the game. args: output folder, QUAD or TARGET
const Dump = preload("res://machine_registry/studio_dump.gd")
const QUAD_CLIPS := {"WeightShift_360": "WeightShift_360", "MainCannon_Fire": "MainCannon_Fire", "Vulcan_Fire": "Vulcan_Fire"}

func _initialize() -> void:
    await process_frame
    var args := OS.get_cmdline_user_args()
    if args[1] == "QUAD":
        await _quad(args[0] + "/QUAD")
    else:
        await _target(args[0] + "/TARGET")
    quit()

func _materials(m: MeshInstance3D) -> Array:
    return range(m.mesh.get_surface_count()).map(func(s: int) -> Material: return m.get_active_material(s))

func _quad(out: String) -> void:
    var model := (load("res://models/bosses/sera_quad/SERA_Quad_20k.glb") as PackedScene).instantiate() as Node3D
    root.add_child(model)
    var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
    var nodes := []
    for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
        # Firing effects, not parts of the machine.
        if not (String(node.name).begins_with("Flash_") or String(node.name) in ["Muzzle_Heat", "Shockwave"]):
            nodes.append(node)
    var side := RegEx.create_from_string("_([FR])([LR])$")
    var joints := []
    var parts := []
    for node: MeshInstance3D in nodes:
        var at := Dump.place(node.transform)
        # Hip_FR -> Hip_F_R, so that Motion Studio finds the left/right pair.
        joints.append({"name": side.sub(node.name, "_$1_$2"), "game_name": String(node.name), "parent": nodes.find(node.get_parent()), "t": at.slice(0, 3), "r": at.slice(3)})
        parts.append({"node": joints.size() - 1, "at": Transform3D.IDENTITY, "mesh": node.mesh, "materials": _materials(node)})
    var clips := {}
    for clip: String in QUAD_CLIPS:
        var length := player.get_animation(clip).length
        var count := roundi(length * 30.0)
        var rows := []
        player.play(clip)
        for f in count + 1:
            player.seek(minf(f * length / count, length - 0.00001), true)
            rows.append(nodes.map(func(n: Node3D) -> Array: return Dump.place(n.transform)))
        clips[clip] = {"length": length, "rows": rows}
    Dump.write(out, joints, parts, clips)

func _target(out: String) -> void:
    var top := Node3D.new()
    root.add_child(top)
    var made: Dictionary = load("res://scripts/sera_target_scaffold.gd").create_anchor(top, Vector3(0, 1.53, 0), Vector3(2.0, 2.0, 3.4), 0)
    var parts_node: Node3D = load("res://scripts/target_parts.gd").new()
    (made.marker as Node3D).add_child(parts_node)
    await process_frame
    var body := made.marker as MeshInstance3D
    var nodes: Array = [body]
    var joints := [{"name": "Body", "game_name": "body", "parent": -1, "t": [0, 1.53, 0], "r": [0, 0, 0, 1]}]
    var parts := [{"node": 0, "at": Transform3D.IDENTITY, "mesh": body.mesh, "materials": _materials(body)}]
    var called := {"head": "Head", "leg_fl": "Leg_F_L", "leg_fr": "Leg_F_R", "leg_rl": "Leg_R_L", "leg_rr": "Leg_R_R"}
    for id: String in called:
        var pivot: Node3D = parts_node.parts[id]["node"]
        nodes.append(pivot)
        joints.append({"name": called[id], "game_name": id, "parent": 0, "t": Dump.triple(pivot.position), "r": [0, 0, 0, 1]})
        for m: MeshInstance3D in pivot.find_children("*", "MeshInstance3D", true, false):
            if m.is_visible_in_tree():
                parts.append({"node": joints.size() - 1, "at": m.transform, "mesh": m.mesh, "materials": _materials(m)})
    # The only movement the game gives it: the struck part shakes for 0.145 s.
    var clips := {}
    for id: String in called:
        var rows := []
        parts_node.trigger_part_hit_fx(id, 0.145)
        for f in 13:
            rows.append(nodes.map(func(n: Node3D) -> Array: return [0, 1.53, 0, 0, 0, 0, 1] if n == body else Dump.place(n.transform)))
            parts_node.advance_part_hit_fx(1.0 / 60.0)
        clips["Hit_" + called[id]] = {"length": 0.2, "rows": rows}
    Dump.write(out, joints, parts, clips)
