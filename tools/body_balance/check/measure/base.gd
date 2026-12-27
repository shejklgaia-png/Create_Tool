extends SceneTree
# 互換性テストの共通部。本編のSeraRig・装備処理・動作をそのまま使う
const Rig = preload("res://scripts/sera_rig.gd")
const NexusPose = preload("res://scripts/sera_nexus_exhibit_pose.gd")
const Lighting = preload("res://scripts/sera_part_preview_lighting.gd")
const SLOTS := ["head", "torso", "arms", "legs", "booster", "weapon_r", "weapon_l"]
const DT := 1.0 / 60.0
var player: CharacterBody3D
var rig: Node3D
var gear: RefCounted
var camera: Camera3D
var rejected := []

func new_rig(ids: Array) -> void:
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
    wear(ids)

func wear(ids: Array) -> void:
    for k in ids.size():
        gear.select_part(SLOTS[k], ids[k], false)
        if gear.current_for(SLOTS[k]) != ids[k]:
            rejected.append([SLOTS[k], ids[k], gear.current_for(SLOTS[k])])
    idle(30)

func idle(n: int) -> void:
    for i in n:
        rig.set_moving(false, false, Vector2(0, 1), false)
        rig._process(DT)

func run(deg: float, n: int, boost := false, each := Callable()) -> void:
    var a := deg_to_rad(deg)
    for i in n:
        var speed: Vector3 = rig.v107_move_velocity(Vector3(sin(a), 0, -cos(a)) * 4.0625, 4.0625, DT, boost)
        rig.set_moving(true, boost, Vector2(sin(a), cos(a)), false)
        rig.set_run_gait_speed(speed.length())
        rig._process(DT)
        if each.is_valid():
            each.call(i)

func nexus() -> void:
    gear.attachment_runtime.restore()
    gear.split_joints.restore()
    var legs: String = gear.current_for("legs")
    if legs in ["D02", "VSP", "NEON"]:
        legs = "WHT"
    var turns: Dictionary = NexusPose.LEGS[legs]["rotations"]
    for bone: Node3D in rig.bones.values():
        var joint := String(bone.name)
        if turns.has(joint):
            bone.quaternion = turns[joint]
        elif NexusPose.UPPER.has(joint):
            bone.quaternion = NexusPose.UPPER[joint]
    gear.refresh_r24_motion(false)
    var lift: float = gear.neck_seat_y(gear.current_for("head"), gear.current_for("torso"))
    if not rig.has_meta("sera_combat_neck_fit") and not is_zero_approx(lift):
        gear.attachment_runtime.translate_local(rig.get_node("Waist/Torso/Chest/Neck"), Vector3.UP * lift)
    var soles: Dictionary = gear.get_active_foot_heights()
    rig.position.y = -minf(float(soles["L"]), float(soles["R"]))

func rest_pose() -> void:
    gear.attachment_runtime.restore()
    gear.split_joints.restore()
    for uid in rig.bones:
        var b: Node3D = rig.bones[uid]
        b.quaternion = Quaternion.IDENTITY
        b.position = rig.bind_positions[uid]
    gear.refresh_r24_motion(false)

func stage(size: Vector2i) -> void:
    root.size = size
    var holder := Node3D.new()
    root.add_child(holder)
    Lighting.install(holder)
    camera = Camera3D.new()
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.near = 0.01
    camera.far = 40.0
    holder.add_child(camera)
    camera.make_current()

func look(yaw: float, pitch: float, tall: float, focus := Vector3(0, 1.0, 0)) -> void:
    # yaw 0 = 正面(-Z側)から
    var b := Basis(Vector3.UP, deg_to_rad(180.0 + yaw)) * Basis(Vector3.RIGHT, deg_to_rad(pitch))
    camera.global_transform = Transform3D(b, focus + b.z * 8.0)
    camera.size = tall

func snap() -> Image:
    await process_frame
    await RenderingServer.frame_post_draw
    await process_frame
    await RenderingServer.frame_post_draw
    return root.get_texture().get_image()
