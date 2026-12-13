extends Node3D
## Dedicated motion viewer. Calls the pinned game rig and controller without
## a parallel animation state machine. The arena is intentionally obstacle-free.
const Rig = preload("res://pose_rig.gd")
const Lighting = preload("res://scripts/sera_part_preview_lighting.gd")
const MotionDirection = preload("res://scripts/sera_motion_direction.gd")
const SPEED: float = 4.0625
const STEP: float = 1.0 / 60.0
const FLOOR: float = -0.0335
const PARTS = {"head":"WHT","torso":"WHT","arms":"WHT","legs":"WHT","booster":"C","weapon_r":"AMB","weapon_l":"AMB"}
const ROUTE = [Vector3(0,0,-6),Vector3(6,0,-4),Vector3(6,0,4),Vector3(0,0,6),Vector3(-6,0,4),Vector3(-6,0,-4)]
var actor: Node3D
var rig: Node3D
var equipment: RefCounted
var camera: Camera3D
var target: Node3D
var grid: MeshInstance3D
var clock: float = 0.0
var accumulator: float = 0.0
var target_clock: float = 0.0
var target_mode: String = "all"
var route_index: int = 0
var target_velocity := Vector3.ZERO
var warp_count: int = 0
var move_input := Vector2.ZERO
var angle: float = 0.0
var play_rate: float = 1.0
var paused: bool = false
var follow: bool = true
var mode: String = "arena"
var sequence: String = ""
var sequence_t: float = 0.0
var cam_yaw: float = 0.0
var cam_pitch: float = 12.0
var cam_distance: float = 5.3
var manual_yaw: float = 0.0
var camera_focus := Vector3(0,0.95,0)
var input_space: String = "camera"
var weapon_r: bool = true
var weapon_l: bool = true
var booster: bool = false
var report_clock: float = 0.0
var last_state: Dictionary = {}
var samples: Array = []
var bridge: JavaScriptObject
var browser: JavaScriptObject
var ready_ok: bool = false

func _ready() -> void:
    Lighting.install(self, true)
    var world: WorldEnvironment = get_children().filter(func(n): return n is WorldEnvironment)[0]
    world.environment.background_color = Color("#70899a")
    _floor()
    target = Node3D.new()
    add_child(target)
    _target_model()
    actor = Node3D.new()
    actor.name = "SeraActor"
    add_child(actor)
    rig = Rig.new()
    rig.name = "SeraRig"
    rig.position.y = 0.195
    rig.set_meta("sera_graphics_outline_category", "character")
    actor.add_child(rig)
    rig.set_process(false)
    if not bool(rig.get("loading_ok")):
        _post({"event":"error","message":"本編リグの初期化に失敗"})
        return
    equipment = rig.get("equipment_handler")
    for slot in PARTS:
        if not bool(equipment.call("select_part",slot,PARTS[slot],false)):
            _post({"event":"error","message":"装備の選択に失敗: "+str(slot)})
            return
    rig.call("style_visible_parts")
    rig.call("enable_v107_locomotion")
    camera = Camera3D.new()
    camera.fov = 61.0
    camera.near = 0.04
    camera.far = 200.0
    add_child(camera)
    camera.make_current()
    _reset()
    ready_ok = true
    if OS.has_feature("web"):
        browser = JavaScriptBridge.get_interface("window")
        bridge = JavaScriptBridge.create_callback(_command)
        browser.seraNativeCommand = bridge
    _post({"event":"ready","source":"99b8bb98b510eed139cc535996717a0d15e7e803","candidate":"r176-native-r3","parts":PARTS})
    _emit_state()

func _floor() -> void:
    var plane := PlaneMesh.new()
    plane.size = Vector2(180.0,180.0)
    var material := StandardMaterial3D.new()
    material.albedo_color = Color("#61798a")
    material.roughness = 1.0
    grid = MeshInstance3D.new()
    grid.mesh = plane
    grid.material_override = material
    grid.position.y = FLOOR
    add_child(grid)
    var lines := ImmediateMesh.new()
    lines.surface_begin(Mesh.PRIMITIVE_LINES)
    for i in range(-20,21):
        lines.surface_add_vertex(Vector3(i*4.0,FLOOR+0.002,-80.0))
        lines.surface_add_vertex(Vector3(i*4.0,FLOOR+0.002,80.0))
        lines.surface_add_vertex(Vector3(-80.0,FLOOR+0.002,i*4.0))
        lines.surface_add_vertex(Vector3(80.0,FLOOR+0.002,i*4.0))
    lines.surface_end()
    var ink := StandardMaterial3D.new()
    ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    ink.albedo_color = Color("#91a8b6")
    var mesh := MeshInstance3D.new()
    mesh.mesh = lines
    mesh.material_override = ink
    add_child(mesh)

func _target_model() -> void:
    var mesh := MeshInstance3D.new()
    var shape := CylinderMesh.new()
    shape.top_radius = 0.38
    shape.bottom_radius = 0.38
    shape.height = 1.7
    shape.radial_segments = 12
    mesh.mesh = shape
    var material := StandardMaterial3D.new()
    material.albedo_color = Color("#d79255")
    material.roughness = 0.7
    mesh.material_override = material
    mesh.position.y = 0.85
    target.add_child(mesh)
    var marker := MeshInstance3D.new()
    var ring := TorusMesh.new()
    ring.inner_radius = 0.52
    ring.outer_radius = 0.60
    ring.rings = 24
    ring.ring_segments = 6
    marker.mesh = ring
    marker.material_override = material
    marker.position.y = 0.02
    target.add_child(marker)

func _reset() -> void:
    actor.position = Vector3.ZERO
    actor.rotation = Vector3.ZERO
    target.position = Vector3(0,0,-12) if mode=="test" and sequence in ["start_stop","turn90","turn180"] else Vector3(0,0,-6)
    target_velocity = Vector3.ZERO
    route_index = 1
    target_clock = 0.0
    warp_count = 0
    clock = 0.0
    sequence_t = 0.0
    move_input = Vector2.ZERO
    input_space = "camera"
    accumulator = 0.0
    rig.call("cancel_v107_locomotion")
    rig.call("set_moving",false,false,Vector2(0,1),false)
    rig.set("current_clip","Wait_motion")
    rig.set("clip_time",0.0)
    rig.set("blending_for",1.0)
    rig.set("blend_duration",0.0)
    rig.call("_apply_animation",0.0)
    equipment.call("snap_grounded_sole_to_floor",true)
    rig.call("enable_v107_locomotion")
    rig.call("set_locomotion_head_target",target.global_position,false)
    rig.call("set_locomotion_head_target",target.global_position,true)
    rig.call("_process",STEP)
    camera_focus = Vector3(0,1.0,-0.6)
    cam_yaw = 0.0
    _view(0.0)
    samples.clear()
    _apply_visibility()

func _warp(degrees: float = 120.0) -> void:
    var d := target.position-actor.position
    d.y = 0.0
    if d.length() < 2.0:
        d = Vector3.FORWARD*6.0
    target.position = actor.position + d.rotated(Vector3.UP,deg_to_rad(degrees))
    target_velocity = Vector3.ZERO
    warp_count += 1

func _move_target(dt: float) -> void:
    if target_mode == "stop" or mode == "test":
        target_velocity = Vector3.ZERO
        return
    target_clock += dt
    if target_mode in ["all","warp"] and target_clock >= 2.8:
        target_clock -= 2.8
        _warp(125.0 if warp_count%2==0 else -160.0)
    var dest: Vector3 = ROUTE[route_index]
    if target.position.distance_to(dest) < 0.6:
        route_index = (route_index+1)%ROUTE.size()
        dest = ROUTE[route_index]
    var speed: float = 7.2 if target_mode=="fast" or (target_mode=="all" and int(clock/2.0)%2==1) else 0.7+3.8*pow(0.5+0.5*sin(clock*2.6),2)
    if target_mode == "warp":
        speed = 2.8
    target_velocity = target_velocity.move_toward((dest-target.position).normalized()*speed,22.0*dt)
    target.position += target_velocity*dt

func _test_input(dt: float) -> Vector2:
    var t: float = sequence_t
    sequence_t += dt
    var h: float = angle
    var active: bool = false
    match sequence:
        "start_stop":
            active = t>=0.45 and t<1.75 or t>=2.70 and t<3.65
        "turn90","turn180":
            active = t>=0.45 and t<2.65
            if t>=1.40:
                h += 90.0 if sequence=="turn90" else 180.0
        "idle90","idle180":
            if t>=0.50 and t-dt<0.50:
                _warp(90.0 if sequence=="idle90" else 180.0)
        "moving_target":
            active = t>=0.45 and t<2.7
            if t>=1.30 and t-dt<1.30:
                _warp(125.0)
        "sweep":
            active = t>=0.45 and t<8.45
            h += maxf(0.0,t-0.45)*45.0
        "run":
            active = t>=0.45
    return Vector2(sin(deg_to_rad(h)),cos(deg_to_rad(h))) if active else Vector2.ZERO

func _facing() -> Vector3:
    var d := target.position-actor.position
    d.y = 0.0
    return d.normalized() if d.length_squared()>0.000001 else -actor.global_basis.z

func _tick(dt: float) -> void:
    clock += dt
    _move_target(dt)
    var axis := _test_input(dt) if mode=="test" else move_input
    var forward := _facing()
    var right := forward.cross(Vector3.UP)
    if mode=="arena" and input_space=="camera":
        forward = -camera.global_basis.z
        forward.y = 0.0
        forward = forward.normalized()
        right = forward.cross(Vector3.UP)
    var wanted: Vector3 = (forward*axis.y+right*axis.x).limit_length(1.0)*SPEED
    var applied: Vector3 = rig.call("v107_move_velocity",wanted,SPEED,dt,false)
    var pose_forward: Vector3 = rig.call("v107_visual_forward",_facing())
    var local: Vector2 = MotionDirection.local_run_direction(applied,pose_forward,-actor.global_basis.z)
    rig.call("set_moving",applied.length_squared()>0.0025,false,local,false)
    actor.position += applied*dt
    rig.call("set_run_gait_speed",applied.length())
    var aim := _facing()
    actor.look_at(actor.position+aim,Vector3.UP)
    rig.call("set_locomotion_head_target",target.position,true)
    rig.call("_process",dt)
    _apply_visibility()
    if samples.size()<3000:
        samples.append(_state())

func _apply_visibility() -> void:
    for item in [["weapon_r",weapon_r],["weapon_l",weapon_l],["booster",booster]]:
        for mesh: MeshInstance3D in equipment.call("visible_meshes_for",str(item[0])):
            mesh.visible = bool(item[1])

func _state() -> Dictionary:
    var m: RefCounted = rig.get("v107")
    var h: Vector2 = rig.get("run_direction_smoothed")
    var feet: Dictionary = equipment.call("get_active_foot_heights")
    var left: Node3D = rig.get_node("Waist/Thigh_L/LowerLeg_L/Foot_L")
    var right: Node3D = rig.get_node("Waist/Thigh_R/LowerLeg_R/Foot_R")
    var waist: Node3D = rig.get_node("Waist")
    var sword: Node3D = rig.get("sword_bone")
    var clip: String = rig.get("current_clip")
    var clips: Dictionary = rig.get("animations")
    var length: float = maxf(0.001,float(clips.get(clip,{}).get("length",1.0)))
    var v: Vector3 = m.get("velocity")
    var body: float = float(m.get("heading"))
    var aim: Vector3 = _facing()
    var yaw: float = atan2(-aim.x,-aim.z)
    var head: Node3D = rig.get_node("Waist/Torso/Chest/Neck/Head")
    var head_dir: Vector3 = -head.global_basis.z
    var neck_node: Node3D = head.get_parent() as Node3D
    var neck_deg: Vector3 = neck_node.basis.orthonormalized().get_euler(EULER_ORDER_YXZ) * (180.0/PI)
    var head_deg: Vector3 = head.basis.orthonormalized().get_euler(EULER_ORDER_YXZ) * (180.0/PI)
    var combined_deg: Vector3 = (neck_node.basis.orthonormalized()*head.basis.orthonormalized()).get_euler(EULER_ORDER_YXZ) * (180.0/PI)
    return {"event":"state","clock":clock,"time":sequence_t,"sequence":sequence,"clip":clip,"speed":v.length(),
        "transition":int(m.get("transition")),"transition_time":float(m.get("transition_time")),"turn_stage":int(m.get("turn_stage")),
        "heading":fposmod(rad_to_deg(atan2(h.x,h.y)),360.0),"phase":fposmod(float(rig.get("clip_time")),length)/length,
        "body":rad_to_deg(body),"target_yaw":rad_to_deg(yaw),"head":rad_to_deg(atan2(-head_dir.x,-head_dir.z)),
        "neck_local":[neck_deg.x,neck_deg.y,neck_deg.z],"head_local":[head_deg.x,head_deg.y,head_deg.z],
        "head_chest":[combined_deg.x,combined_deg.y,combined_deg.z],
        "x":actor.position.x,"z":actor.position.z,"tx":target.position.x,"tz":target.position.z,
        "target_speed":target_velocity.length(),"warps":warp_count,
        "left":[left.global_position.x,left.global_position.y,left.global_position.z],"right":[right.global_position.x,right.global_position.y,right.global_position.z],
        "sole_l":float(feet.get("L",0.0)),"sole_r":float(feet.get("R",0.0)),"waist_y":waist.global_position.y,
        "sword":[sword.global_position.x,sword.global_position.y,sword.global_position.z],"fps":Engine.get_frames_per_second()}

func _view(dt: float) -> void:
    var wanted: float = actor.rotation.y
    if follow:
        cam_yaw += clampf(wrapf(wanted-cam_yaw,-PI,PI)*(1.0-exp(-5.0*dt)),-3.0*dt,3.0*dt)
    else:
        cam_yaw = deg_to_rad(manual_yaw)
    var focus := actor.position+Vector3(0,0.98,0)
    if follow and mode=="arena":
        focus += _facing()*minf(1.4,actor.position.distance_to(target.position)*0.22)
    camera_focus = camera_focus.lerp(focus,1.0-exp(-12.0*dt)) if dt>0 else focus
    var pitch: float = deg_to_rad(cam_pitch)
    camera.position = camera_focus+Vector3(sin(cam_yaw)*cos(pitch),sin(pitch),cos(cam_yaw)*cos(pitch))*cam_distance
    camera.look_at(camera_focus,Vector3.UP)

func _emit_state() -> void:
    last_state = _state()
    _post(last_state)

func _process(delta: float) -> void:
    if not ready_ok:
        return
    if not paused:
        accumulator += minf(delta,0.10)*play_rate
        var count: int = 0
        while accumulator>=STEP and count<8:
            _tick(STEP)
            accumulator -= STEP
            count += 1
    _view(delta)
    report_clock += delta
    if report_clock>0.09:
        report_clock = 0.0
        _emit_state()

func _post(value: Dictionary) -> void:
    if OS.has_feature("web"):
        JavaScriptBridge.get_interface("window").seraNativeState(JSON.stringify(value))

func _command(args: Array) -> void:
    if args.is_empty():
        return
    var cmd: Variant = JSON.parse_string(str(args[0]))
    if not cmd is Dictionary:
        return
    match str(cmd.get("op","")):
        "move":
            mode="arena"
            sequence=""
            move_input=Vector2(float(cmd.get("x",0)),float(cmd.get("y",0))).limit_length()
        "test":
            mode="test"
            sequence=str(cmd.get("sequence","start_stop"))
            angle=float(cmd.get("angle",0))
            paused=false
            _reset()
        "arena":
            mode="arena"
            sequence=""
            paused=false
            _reset()
        "angle":
            angle=float(cmd.get("angle",0))
        "pause":
            paused=bool(cmd.get("value",true))
        "step":
            paused=true
            _tick(STEP)
            _view(0.0)
        "rate":
            play_rate=clampf(float(cmd.get("value",1.0)),0.25,1.0)
        "enemy":
            target_mode=str(cmd.get("value","all"))
        "warp":
            _warp(float(cmd.get("value",120.0)))
        "view":
            follow=false
            manual_yaw=float(cmd.get("yaw",0))
            cam_pitch=clampf(float(cmd.get("pitch",12.0)),0,65)
        "orbit":
            follow=false
            manual_yaw+=float(cmd.get("dx",0))
            cam_pitch=clampf(cam_pitch+float(cmd.get("dy",0)),0,65)
        "follow":
            follow=bool(cmd.get("value",true))
        "zoom":
            cam_distance=clampf(float(cmd.get("value",5.3)),2.8,15.0)
        "equipment":
            weapon_r=bool(cmd.get("right",true))
            weapon_l=bool(cmd.get("left",true))
            booster=bool(cmd.get("booster",false))
            # Reapply selected equipment visibility before hiding optional parts.
            equipment.call("_apply_part_visibility")
            _apply_visibility()
        "outline":
            var ink: Node3D=rig.get_node_or_null("ViewEdges")
            if is_instance_valid(ink):
                ink.visible=bool(cmd.get("value",true))
                ink.set_process(ink.visible)
        "reset":
            _reset()
        "trace":
            _post({"event":"trace","samples":samples})
    _view(0.0)
    _emit_state()
