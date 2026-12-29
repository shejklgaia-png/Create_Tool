extends RefCounted
## 「白色工廠」のセラの形(本編 works_gate/models/sera_white*.res)を、リグの関節に1枚ずつ付ける。
## 本編の works_player_look.gd は、軽くするために部品をまとめて描く。ビューワーは関節ごとに動かすので、works_book.gd で切り分けて付ける。
## 塗りの値と、腿に合わせて跳ねる腰板の式は、works_player_look.gd と同じ。
const WorksBook := preload("res://machine_registry/works_book.gd")
const Look := preload("res://works_gate/works_player_look.gd")
const PLAIN := preload("res://works_gate/works_machine.gdshader")
const SLOTS := {"head": ["Head", "Neck"], "torso": ["Chest", "Torso"], "arms": ["Shoulder", "UpperArm", "Elbow", "Forearm", "Hand"],
    "legs": ["Waist", "Thigh", "Knee", "LowerLeg", "Foot"]}


## {meshes, skirts, slots}。元の部品は残し(動きの計算が使う)、数えるのは返した形だけにする
static func dress(rig: Node3D, path: String) -> Dictionary:
    var book: Resource = load(path)
    var skin := ShaderMaterial.new()
    skin.shader = PLAIN
    for row in [["world_key", 0.0], ["led_gap", 0.0125], ["near_reach", 0.80], ["grain", 0.0042], ["shade_depth", 0.50]]:
        skin.set_shader_parameter(row[0], row[1])
    var visor := skin.duplicate() as ShaderMaterial
    visor.shader = Look.OPTIC
    visor.set_shader_parameter("optic", 3.0)
    var hosts := {}
    for part: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
        var title := str(part.name)
        if not part.visible or title.begins_with("WHT_booster") or not (title.begins_with("WHT_") or title in ["SERA_Sword_1000T", "SERA_Shield_1000T"]):
            continue
        var joint := str(part.get_parent().name).trim_prefix("SPLIT_WHT_")
        if not hosts.has(joint) and not part.has_meta("sera_no_view_edges"):
            hosts[joint] = part
    var out := {"meshes": [], "skirts": [], "slots": {}}
    var shapes := WorksBook.shapes(book)
    var inks := WorksBook.outlines(book)
    var joined := 0
    for size: int in book.group_sizes:
        joined += size
    for i in shapes.size():
        var joint: String = book.joints[i]
        var host := hosts.get(joint) as MeshInstance3D
        assert(host != null, "no part on " + joint)
        var drawn := MeshInstance3D.new()
        drawn.name = "Works_%s_%d" % [joint, i]
        drawn.mesh = shapes[i]
        drawn.material_override = skin if i < joined else visor
        drawn.set_meta(&"sera_id_parts", book.parts[i])
        drawn.mesh.set_meta(&"sera_id_mesh", inks[i])
        var info: Dictionary = book.infos[i]
        if joint in ["Sword", "Shield"]:
            host.add_child(drawn)      # 剣と盾は、元の部品の座標で作ってある
        elif info.has("hinge"):
            var swing := Node3D.new()
            swing.name = "WorksSkirt_%d" % i
            host.get_parent().add_child(swing)
            swing.add_child(drawn)
            var at: Array = info.hinge
            out.skirts.append({"node": swing, "pivot": Vector3(at[0], at[1], at[2]), "way": float(info.way),
                "thigh": rig.find_child("Thigh_" + str(info.side), true, false), "waist": host.get_parent()})
        else:
            host.get_parent().add_child(drawn)      # ほかは関節の座標
        out.meshes.append(drawn)
        for slot: String in SLOTS:
            if joint.trim_suffix("_L").trim_suffix("_R") in SLOTS[slot]:
                out.slots[drawn] = slot
    return out


static func swing(skirts: Array) -> void:
    for skirt: Dictionary in skirts:
        var down: Vector3 = (skirt.waist as Node3D).global_basis.inverse() * -(skirt.thigh as Node3D).global_basis.y
        var lift := atan2(-down.z, -down.y) * float(skirt.way)
        var turn := Basis(Vector3.RIGHT, -clampf((lift - Look.SKIRT_FROM) * Look.SKIRT_SHARE, 0.0, Look.SKIRT_LIMIT) * float(skirt.way))
        var pivot: Vector3 = skirt.pivot
        (skirt.node as Node3D).transform = Transform3D(turn, pivot - turn * pivot)


## machine.json の id を、この版の物にする。調整の印("body")は付けない
static func rename(out: String, id: String, slots: Array) -> void:
    var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(out + "/machine.json"))
    info.id = id
    info.slots = slots
    for key in ["body", "hand", "shield"]:
        info.erase(key)
    var file := FileAccess.open(out + "/machine.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(info))
    file.close()
