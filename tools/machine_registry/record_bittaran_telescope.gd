extends SceneTree
## ビットタランの脚の伸縮（本編v713から）を、実戦の動きのまま記録する。本編の複製の中で動かす。
## godot --headless --path 複製 --fixed-fps 60 -s res://machine_registry/record_bittaran_telescope.gd -- 出力.json
## 技の時計を1倍にし、溜めの伸びと静止を0にするので、記録の秒は元の動作の秒と同じ。伸びは「調整」の初期値。
## 相手は、伸びがよく見える約9m先に立たせる（伸びは相手との距離で決まるので、これは一例）。
const Tuning = preload("res://scripts/bittaran_tuning.gd")
const LEGS := ["Leg", "LowerLeg", "Hock", "Foot"]
const SHOTS := [["leg_fr", "stomp", 38.0, 9.0], ["leg_fl", "stomp", -38.0, 9.0],
    ["leg_rr", "stomp", 145.0, 9.0], ["leg_rl", "stomp", -145.0, 9.0],
    ["leg_fr", "kick", 12.0, 9.0], ["leg_fl", "kick", -12.0, 9.0],
    ["leg_fr", "sweep", 40.0, 9.0], ["leg_fl", "sweep", -40.0, 9.0],
    ["leg_rr", "sweep", 120.0, 9.0], ["leg_rl", "sweep", -120.0, 9.0]]
var world: Node


func _initialize() -> void:
    await process_frame
    var scene := (load("res://scenes/bittaran_battle.tscn") as PackedScene).instantiate()
    root.add_child(scene)
    current_scene = scene
    world = scene.get_node("CompletedFrameContainer/CompletedBattleFrame/BittaranBattleWorld")
    Tuning.begin(false)
    for pair in [["tempo", 1.0], ["strike", 1.0], ["gap", -0.08], ["feint", 0.0], ["chain", 0.0]]:
        Tuning.put(pair[0], pair[1])
    var boss: Node3D = world.get("target")
    var player: Node3D = world.get("player")
    var attacks: Object = world.get("bittaran_attacks")
    var visual: Node3D = world.get("bittaran_visual_r5")
    var pose: Object = world.get("bittaran_r5_pose")
    var out := {"stretch": Tuning.stretch, "game": ProjectSettings.get_setting("application/config/name"), "tubes": [], "clips": {}}
    var links: Dictionary = visual.get("_telescopes")
    var kit: Node = (load("res://models/bosses/bittaran_r6_telescope.scn") as PackedScene).instantiate()
    for code in links:
        for link in links[code]:
            var holder: Node3D = link["holder"]
            for stage in ["Gland", "StageA", "StageB"]:
                # 戦闘中の部品は描画用に組み直してあるので、形は元の部品から取る。
                var tube: MeshInstance3D = kit.get_node(("Shin_" if str(holder.get_parent().name).contains("LowerLeg") else "Hock_") + stage)
                var faces := []
                for s in tube.mesh.get_surface_count():
                    var a := tube.mesh.surface_get_arrays(s)
                    faces.append({"material": tube.mesh.surface_get_name(s), "v": _flat3(a[Mesh.ARRAY_VERTEX]), "n": _flat3(a[Mesh.ARRAY_NORMAL]),
                        "uv": _flat2(a[Mesh.ARRAY_TEX_UV]) if a[Mesh.ARRAY_TEX_UV] != null else [], "i": a[Mesh.ARRAY_INDEX]})
                var q := holder.basis.get_rotation_quaternion()
                out["tubes"].append({"joint": str(holder.get_parent().name), "next": str((link["next"] as Node3D).name), "stage": stage,
                    "rotation": [q.x, q.y, q.z, q.w], "faces": faces})
    for shot in SHOTS:
        attacks.set("cooldown", 99.0)
        player.global_position = boss.global_position + boss.global_basis.z.normalized() * 5.0
        await _ticks(150)
        var yaw: float = boss.global_rotation.y + deg_to_rad(shot[2])
        var at := Vector3(boss.global_position.x, 0.0, boss.global_position.z) + Vector3(sin(yaw), 0.0, cos(yaw)) * float(shot[3])
        player.global_position = at
        var feet: Dictionary = world.call("_bittaran_attack_candidates")
        attacks.call("_start", shot[0], shot[1], false)
        attacks.set("selected_foot_world", feet[shot[0]])
        attacks.set("link_wanted", false)
        var rows := []
        var top := 0.0
        while true:
            await physics_frame
            player.global_position = at
            world.set("player_hp", 1.0e6)
            var frame: Dictionary = world.get("bittaran_attack_frame")
            if not frame.has("r5"):
                if rows.is_empty():
                    continue
                break
            attacks.set("cooldown", 99.0)
            var one := {"t": frame["r5"]["t"]}
            for label in ["Body"] + _names():
                var n: Node3D = visual.call("marker", label)
                var q := n.quaternion.normalized()
                one[label] = [n.position.x, n.position.y, n.position.z, q.x, q.y, q.z, q.w]
            var striker: String = str(shot[0]).right(2)
            top = maxf(top, float((pose.get("stretched") as Dictionary)[striker]))
            var clip: String = frame["r5"]["clip"]
            if not rows.is_empty() and is_equal_approx(rows[-1]["t"], one["t"]):
                rows[-1] = one
            else:
                rows.append(one)
            out["clips"][clip] = rows
        print("REC ", shot, " ", rows.size(), "コマ ", rows[0]["t"], "〜", rows[-1]["t"], "秒 伸び最大 %.2fm" % top)
    var file := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
    file.store_string(JSON.stringify(out))
    file.close()
    quit()


func _names() -> Array:
    var out := []
    for end in ["Front", "Rear"]:
        for link in LEGS:
            for side in ["_L", "_R"]:
                out.append(end + link + side)
    return out


func _ticks(n: int) -> void:
    for i in n:
        await physics_frame


func _flat3(a: PackedVector3Array) -> Array:
    var out := []
    for v in a: out.append_array([v.x, v.y, v.z])
    return out


func _flat2(a: PackedVector2Array) -> Array:
    var out := []
    for v in a: out.append_array([v.x, v.y])
    return out
