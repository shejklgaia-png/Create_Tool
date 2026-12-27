extends Node3D
## Pose-only workshop. Reuses the SERA exhibit rig and rendering resources.
const Rig = preload("res://pose_rig.gd")
const Lighting = preload("res://scripts/sera_part_preview_lighting.gd")
const ViewEdges = preload("res://scripts/sera_view_edges.gd")
const Clearance = preload("res://scripts/sera_nexus_arm_clearance.gd")
const SLOTS := ["head", "torso", "arms", "legs", "booster", "weapon_r", "weapon_l"]
const DEFAULT_PARTS := {
    "head": "WHT", "torso": "WHT", "arms": "WHT", "legs": "WHT",
    "booster": "ARIA", "weapon_r": "AMB", "weapon_l": "AMB",
}
const EDITABLE := [
    "Head", "Neck", "Chest", "Torso", "Waist", "Shoulder_L", "Shoulder_R",
    "UpperArm_L", "UpperArm_R", "Forearm_L", "Forearm_R", "Hand_L", "Hand_R",
    "Thigh_L", "Thigh_R", "LowerLeg_L", "LowerLeg_R", "Foot_L", "Foot_R",
]

var rig: Node3D
var equipment: RefCounted
var camera: Camera3D
var edges: Node3D
var joints: Dictionary = {}
var ids: Dictionary = {}
var rotation_axes: Dictionary = {}
var thigh_axes: Dictionary = {}
var rest: Dictionary = {}
var available: Dictionary = {}
var parts: Dictionary = {}
var base_materials: Dictionary = {}
var game_materials: Dictionary = {}
var shaded_view: bool = true
var neutral_materials: Dictionary = {}
var baseline: String
var bounds := AABB()
var view := Vector4(24.0, 8.0, 1.0, 0.0)
var pan := Vector2.ZERO
var selected_joint := "Waist"
var bridge: JavaScriptObject
var browser: JavaScriptObject

func _ready() -> void:
    Lighting.install(self, true)
    camera = Camera3D.new()
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.near = 0.015
    camera.far = 30.0
    add_child(camera)
    camera.make_current()
    rig = Rig.new()
    rig.name = "SeraDisplay"
    rig.set_meta("sera_static_equipment_display", true)
    rig.set_meta("sera_graphics_outline_category", "character")
    add_child(rig)
    if not rig.get("equipment_display_ready"):
        _post({"event": "error", "text": "本編リグを初期化できませんでした。"})
        return
    rig.call("set_exhibition_mode", true)
    rig.set_physics_process(false)
    equipment = rig.get("equipment_handler")
    var animations: Dictionary = rig.get("animations")
    for clip in ["NEXUS_pose", "NEXUSpose"]:
        if animations.has(clip):
            baseline = clip
            break
    if baseline.is_empty():
        _post({"event": "error", "text": "NEXUSの原本ポーズがありません。"})
        return
    var bones: Dictionary = rig.get("bones")
    for id in bones:
        var joint: Node3D = bones[id]
        if String(joint.name) in EDITABLE:
            joints[String(joint.name)] = joint
            ids[String(joint.name)] = id
    for name: String in joints:
        rotation_axes[name] = [0] if name.begins_with("LowerLeg_") else [0, 1, 2]
    for slot in SLOTS:
        available[slot] = equipment.call("options_for", slot)
        var wanted: String = DEFAULT_PARTS[slot]
        equipment.call("select_part", slot, wanted, false)
        parts[slot] = equipment.call("current_for", slot)
    edges = ViewEdges.new()
    edges.name = "ViewEdges"
    edges.call("set_nexus_sera_contact_mode", true)
    rig.add_child(edges)
    _prepare_palette()
    _capture_rest()
    _frame()
    get_viewport().size_changed.connect(_view_camera)
    if OS.has_feature("web"):
        browser = JavaScriptBridge.get_interface("window")
        bridge = JavaScriptBridge.create_callback(_command)
        browser.seraPoseCommand = bridge
    _post({"event": "ready", "parts": parts, "options": available, "joints": ids, "axes": rotation_axes, "clip": baseline})

func _capture_rest() -> void:
    rig.set("current_clip", baseline)
    rig.set("clip_time", 0.0)
    rig.set("blending_for", 1.0)
    rig.set("blend_duration", 0.0)
    rig.call("_apply_animation", 0.0)
    var arm_pose := {}
    for name in Clearance.POSE_JOINTS:
        arm_pose[name] = (joints[name] as Node3D).quaternion
    Clearance.new().fit(rig, arm_pose)
    # Keep pose transforms before the shared mount offsets, which _apply_pose
    # reapplies once after editing. Equipment fit may change the knee link.
    equipment.get("attachment_runtime").call("restore")
    rest.clear()
    for name in joints:
        rest[name] = (joints[name] as Node3D).transform
    for side in ["L", "R"]:
        var knee: Transform3D = rest["LowerLeg_" + side]
        thigh_axes["Thigh_" + side] = knee.origin.normalized()
    equipment.call("refresh_r24_motion")

func _rotation_delta(name: String, degrees: Vector3) -> Quaternion:
    if name.begins_with("LowerLeg_"):
        return Quaternion(Vector3.RIGHT, deg_to_rad(degrees.x))
    if thigh_axes.has(name):
        var axis: Vector3 = thigh_axes[name]
        var swing: Quaternion = rig.call("_blockbench_rotation", Vector3(degrees.x, 0.0, degrees.z))
        var incidental_twist: Quaternion = rig.call("_leg_axis_twist", swing, axis)
        return (swing * incidental_twist.inverse() * Quaternion(axis, deg_to_rad(degrees.y))).normalized()
    return rig.call("_blockbench_rotation", degrees)

func _apply_pose(offsets: Dictionary, displacement: Array) -> void:
    # Restore before applying so dragging and A/B comparison never accumulate.
    equipment.get("attachment_runtime").call("restore")
    for name in rest:
        var joint: Node3D = joints[name]
        joint.transform = rest[name]
        var angles: Array = offsets.get(name, [])
        if angles.size() != 3:
            continue
        var degrees := Vector3(float(angles[0]), float(angles[1]), float(angles[2]))
        if not degrees.is_zero_approx():
            joint.quaternion = (joint.quaternion * _rotation_delta(name, degrees)).normalized()
    if displacement.size() == 3:
        var millimetres := Vector3(float(displacement[0]), float(displacement[1]), float(displacement[2]))
        (joints["Waist"] as Node3D).position += millimetres.clamp(Vector3.ONE * -200.0, Vector3.ONE * 200.0) / 1000.0
    equipment.call("refresh_r24_motion")
    _marker()

func _prepare_palette() -> void:
    for piece in base_materials:
        piece.material_override = base_materials[piece]
    base_materials.clear()
    game_materials.clear()
    neutral_materials.clear()
    var display: Array[MeshInstance3D] = []
    for slot in SLOTS:
        for piece: MeshInstance3D in equipment.call("visible_meshes_for", slot):
            if piece.mesh != null and not base_materials.has(piece):
                base_materials[piece] = piece.material_override
                display.append(piece)
    rig.call("style_visible_parts")
    for mesh: MeshInstance3D in display:
        var material := mesh.material_override
        if material is ShaderMaterial and material.get_shader_parameter("source_tint") is Color:
            var neutral := StandardMaterial3D.new()
            neutral.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
            neutral.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
            neutral.albedo_texture = material.get_shader_parameter("source_texture")
            neutral.albedo_color = material.get_shader_parameter("source_tint")
            neutral.vertex_color_use_as_albedo = bool(material.get_shader_parameter("use_vertex_color"))
            var uv_scale: Vector2 = material.get_shader_parameter("texture_uv_scale")
            var uv_offset: Vector2 = material.get_shader_parameter("texture_uv_offset")
            neutral.uv1_scale = Vector3(uv_scale.x, uv_scale.y, 1.0)
            neutral.uv1_offset = Vector3(uv_offset.x, uv_offset.y, 0.0)
            game_materials[mesh] = material
            neutral_materials[mesh] = neutral
        elif material is StandardMaterial3D:
            var neutral := material.duplicate() as StandardMaterial3D
            neutral.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
            game_materials[mesh] = material
            neutral_materials[mesh] = neutral
    _shade(shaded_view)


func _shade(on: bool) -> void:
    shaded_view = on
    for piece in game_materials:
        piece.material_override = game_materials[piece] if on else neutral_materials[piece]

func _frame() -> void:
    var found := false
    for slot in SLOTS:
        for mesh: MeshInstance3D in equipment.call("visible_meshes_for", slot):
            if not mesh.is_visible_in_tree() or mesh.mesh == null:
                continue
            var box: AABB = mesh.global_transform * mesh.get_aabb()
            bounds = bounds.merge(box) if found else box
            found = true
    if not found:
        bounds = AABB(Vector3(-0.8, 0.0, -0.5), Vector3(1.6, 2.0, 1.0))
    _view_camera()

func _view_camera() -> void:
    var size := get_viewport().get_visible_rect().size
    var aspect := maxf(size.x / maxf(size.y, 1.0), 0.2)
    var a := deg_to_rad(view.x)
    var b := deg_to_rad(view.y)
    var direction := Vector3(sin(a) * cos(b), sin(b), -cos(a) * cos(b))
    var center := bounds.get_center()
    var height := maxf(bounds.size.y * 1.19, maxf(bounds.size.x, bounds.size.z) * 1.16 / aspect)
    camera.size = height / view.z
    var side := Vector3(-cos(a), 0.0, -sin(a))
    center += (side * pan.x + Vector3.UP * pan.y) * camera.size
    camera.look_at_from_position(center + direction * 8.0, center)
    _marker()

func _marker() -> void:
    if not joints.has(selected_joint):
        return
    var joint: Node3D = joints[selected_joint]
    var size := get_viewport().get_visible_rect().size
    var uv := camera.unproject_position(joint.global_position) / size
    _post({"event": "marker", "x": uv.x, "y": uv.y})

func _command(args: Array) -> void:
    if args.is_empty():
        return
    var state: Variant = JSON.parse_string(String(args[0]))
    if not state is Dictionary:
        return
    var kind: String = String(state.get("type", ""))
    if kind == "view":
        view.x = float(state.get("yaw", 24.0))
        view.y = clampf(float(state.get("pitch", 8.0)), -82.0, 82.0)
        view.z = clampf(float(state.get("zoom", 1.0)), 0.45, 3.5)
        pan = Vector2(float(state.get("panX", 0.0)), float(state.get("panY", 0.0)))
        _view_camera()
    elif kind == "state":
        var requested: Dictionary = state.get("parts", {})
        var changed := false
        for slot in SLOTS:
            var value: String = String(requested.get(slot, parts[slot]))
            if value != parts[slot] and value in available[slot]:
                equipment.call("select_part", slot, value, false)
                parts[slot] = equipment.call("current_for", slot)
                changed = true
        if changed:
            _prepare_palette()
            _capture_rest()
            _frame()
        selected_joint = String(state.get("joint", "Waist"))
        _apply_pose(state.get("angles", {}), state.get("displacement", []))
    elif kind == "visual":
        edges.call("set_contour_enabled", bool(state.get("outline", true)))
        _shade(bool(state.get("shade", true)))
    elif kind == "frame":
        _frame()

func _post(data: Dictionary) -> void:
    if OS.has_feature("web"):
        JavaScriptBridge.get_interface("window").postMessage(JSON.stringify(data), "*")
    elif data.get("event") in ["error", "ready"]:
        print("NEXUS EDITOR: ", JSON.stringify(data))
