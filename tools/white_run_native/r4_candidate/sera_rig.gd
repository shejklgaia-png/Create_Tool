## v101: User-authored stationary Guard pose with guarded animation state.
## v99: Retimed airborne keys and separate 0.375->0.500 landing sequence.
extends Node3D
signal foot_contact(side: String)
## Rebuilds the original Blockbench meshes and its bone animation hierarchy.
## No Blender/glTF export is required: bone keyframes are read from the source JSON.
## IMPORTANT: Blockbench free-model bones use ZYX Euler order, not Godot's default YXZ.
## Rotation keys are converted to quaternions before interpolation to prevent
## unintended multi-revolution limb spins (-720 degrees etc.).

const UNIT: float = 0.065
# v84: Render the Swordeffect board at its exact Blockbench location.
# No additional Z offset or geometry fitting is applied in Godot.
const BLEND_SECONDS: float = 0.16
const SOURCE_PATH: String = "res://models/core/Standard.bbmodel"
# Import only newly authored kick tracks from the synced Blockbench source.
# This is a model read, not a mesh replacement or re-export.
const KICK_AUTHORING_SOURCE: String = "res://models/core/Standard.bbmodel"
# v293: import only the new authored second Katana clip; leave A meshes intact.
const KATANA_SECOND_AUTHORING_SOURCE: String = "res://models/core/Katana.bbmodel"
const EMBEDDED = preload("res://assets/sera_data.gd")
const COMBO_RECOVERY = preload("res://assets/sera_combo_recovery_v01.gd")
const KATANA_EMBEDDED = preload("res://assets/sera_katana_data.gd")
# Independently versioned 39KB authored kick-only resource. Mandatory for
# v272: do not rely solely on a potentially stale source/whole-model embed.
const KICK_PACK = preload("res://assets/sera_kick_clips.gd")
const ModularArmor = preload("res://scripts/sera_modular_armor.gd")
const EQUIPMENT_SCRIPT = preload("res://scripts/sera_equipment.gd")
const OUTLINE_SCRIPT = preload("res://scripts/sera_view_edges.gd")
const MaterialShading = preload("res://scripts/sera_fullbody_material_preview.gd")
const EquipmentPaint = preload("res://scripts/sera_equipment_paint.gd")
const FACE_CULLING = preload("res://scripts/sera_face_culling.gd")
const RENDER_ORDER = preload("res://scripts/render_order_policy.gd")
const BIRD_EMBEDDED = preload("res://assets/sera_bird_data.gd")
const BIRD_LIVE_SOURCE: String = "res://models/core/BirdLeg.bbmodel"
const SERA_TEXTURE = preload("res://assets/sera_godot_shading_texture.png")
const WAIT_CLIP: String = "Wait_motion"
const RUN_CLIP: String = "run_front_original"
const RUN_BACK_CLIP: String = "run_back"
const RUN_RIGHT_CLIP: String = "run_right"
const RUN_LEFT_CLIP: String = "run_Left"
const RUN_CLIPS = [RUN_CLIP, RUN_BACK_CLIP, RUN_RIGHT_CLIP, RUN_LEFT_CLIP]
# v107: The four RUN clips in SERA_back.bbmodel were authored with their
# locomotion forward axis pointing left relative to Godot's target-facing -Z.
# Correct their Waist root transform, never the Player / target / camera.
const RUN_ROOT_BONE_UUID: String = "67435cb7-b6af-23e4-10f1-3cd13d8429fa"  # Waist
const RUN_ROOT_YAW_OFFSET_RADIANS: float = -PI * 0.5
# v295: the collision root stays target-facing, but RUN Waist must retain
# the movement-facing yaw. Only torso/chest/neck/head twist toward the boss;
# a 25-degree Waist clamp caused sideways feet to face the wrong direction.
# Long-drag movement uses an authored single-pose clip, separate from flick steps.
const BOOST_CLIP: String = "Boost_front"
const BOOST_BACK_CLIP: String = "Boost_back"
const BOOST_RIGHT_CLIP: String = "Boost_right"
const BOOST_LEFT_CLIP: String = "Boost_Left"
const BOOST_CLIPS = [BOOST_CLIP, BOOST_BACK_CLIP, BOOST_RIGHT_CLIP, BOOST_LEFT_CLIP]
# v151: Angular interpolation stays continuous through ±180° and shares
# the visual turn response with RUN. Only rendered poses are filtered.
const BOOST_DIRECTION_BLEND_SECONDS: float = 0.045
# Keep the fast 0.08s fade for entering BOOST or leaving it for WAIT.
const BOOST_STATE_BLEND_SECONDS: float = 0.08
# v162: after main's 0.50s BOOST pose hold, smoothly enter RUN over 0.20s.
const BOOST_TO_RUN_BLEND_SECONDS: float = 0.20
# A heavy leg's ordinary SLIDE uses at most half of the Boost_* posture;
# the rest stays in the authored idle pose. Actual BOOST remains full strength.
const SLIDE_BOOST_POSE_MAX_WEIGHT: float = 0.50
# v229: SLIDE and BOOST share Boost_*; soften their pose and foot IK together.
const SLIDE_BOOST_TRANSITION_SECONDS: float = 0.18
const MELEE_APPROACH_CLIP: String = "meleeboost"
const STRIKE_CLIP: String = "melee1"
const STRIKE_2_CLIP: String = "Melee2"
const STRIKE_3_CLIP: String = "Melee3"
const KATANA_CLIP: String = "Melee_katana"
const KATANA_SECOND_CLIP: String = "Melee_katana2"
# The tap-to-ready phase lasts exactly 0.2 s before Katana homing starts.
const KATANA_APPROACH_BLEND_SECONDS: float = 0.20
const STEP_RIGHT_CLIP: String = "Step_R"
const STEP_LEFT_CLIP: String = "Step_L"
const STEP_BACK_CLIP: String = "Backstep"
const STEP_FORWARD_CLIP: String = "Frontstep"
# v312: additive dodge lean on the Waist joint, never on authored clips.
# Lower the center of mass while banking toward the local escape direction.
const STEP_DODGE_LEAN_DEGREES: float = 22.0
const STEP_DODGE_LOWER_METERS: float = 0.14
const JUMP_CLIP: String = "Jump"
const BACK_SOMERSAULT_CLIP: String = "Kick_b"  # optional authored source; fallback is the existing Jump pose  # takeoff/ascent/descent then a new landing key
const JUMP_AIR_CLIP_END: float = 0.375  # old final fall key; flight ends here
const JUMP_LANDING_CLIP_END: float = 0.500  # new final landing key
const WAIT_RUN_LANDING_SECONDS: float = 0.20
const WAIT_RUN_EXIT_BLEND_SECONDS: float = 0.11
const JUMP_FALL_CLIP_START: float = 0.20833 / JUMP_AIR_CLIP_END
const DAMAGE_CLIP: String = "Damageknock"
const GUARD_CLIP: String = "Guard"
const GUARD_REACTION_CLIP: String = "Guard_REACTION"
const BASH_CLIP: String = "Bash"
# v116: The existing 1.5x RUN animation is accelerated by 1.25x (1.5 * 1.25).
const RUN_ANIMATION_SPEED: float = 1.875  # Motion playback only; does not change movement speed
# Keep the RUN waist below the authored WAIT height (-3 Blockbench units).
# The original RUN first key raised the waist to +1.5 units (a ~0.29 m pop).
# Preserve a small fraction of gait bob without lifting into an upright pose.
const RUN_LOW_STANCE_ROOT_Y: float = -0.235
const RUN_LOW_STANCE_BOB_SCALE: float = 0.25
# v151: Filter only rendered RUN direction, leaving actual steering instant.
# Angle-based smoothing avoids the zero-vector flip from Vector2.lerp at 180°.
const RUN_DIRECTION_BLEND_SECONDS: float = 0.055
# v112: Give the dominant-thumb side a larger forward RUN sector.
# Right-hand preset widens LEFT; left-hand preset mirrors it to RIGHT.
# The other side retains v111's center 100° and ±5° hysteresis.
const RUN_MODE_BASE_CENTER_DEGREES: float = 100.0
const RUN_PREFERRED_SIDE_EXTRA_DEGREES: float = 20.0
const RUN_MODE_HYSTERESIS_DEGREES: float = 5.0
const RUN_MODE_BLEND_SECONDS: float = 0.085
const RUN_UPPER_TRACKING_SECONDS: float = 0.05
# A few degrees of finger jitter must not continuously twitch the model.
const VISUAL_TURN_DEADBAND_DEGREES: float = 3.0
# Near-opposite inputs can dither across +180/-180; remember turn side.
const VISUAL_OPPOSITE_TURN_BAND_DEGREES: float = 12.0
const RUN_ROOT_TURN_SPEED_DEGREES: float = 1440.0
# Sole-height hysteresis avoids repeating hits while a planted foot vibrates.
const FOOT_LIFTED_GAP: float = 0.055
const FOOT_TOUCH_GAP: float = 0.020
const FOOT_CONTACT_MIN_INTERVAL: float = 0.13
const RUN_TORSO_BONE_UUID: String = "29fad052-d2b7-1a2a-eefa-30dd75fa7d0a"
const RUN_CHEST_BONE_UUID: String = "1b13d772-8cee-ef23-dc57-4da6bba6ce39"
const RUN_NECK_BONE_UUID: String = "6c0141f8-17fe-6484-21e1-938ae81a620c"
const RUN_HEAD_BONE_UUID: String = "a4a11a19-29e6-e88c-b28d-3c9f2d4345ad"
# v113: Retain 35% of cyclic head angular sway relative to the Waist.
# Keep the existing target-facing joint yaw and intentional root turning bank.
const RUN_HEAD_SWAY_RETENTION: float = 0.35
# v552: retain more natural motion. The RUN bank already stabilizes the
# authored head, so include some neck inclination before leveling.
# Target yaw is independent of both inclination weights.
const LOCK_HEAD_LEVEL_WEIGHT: float = 0.50
const LOCK_HEAD_NECK_TILT_WEIGHT: float = 0.50
var lock_head_target_world: Vector3 = Vector3.ZERO
var lock_head_target_valid: bool = false
# Retain displayed WORLD yaw across target teleports and body turns.
const LOCK_HEAD_YAW_RESPONSE: float = 18.0
const LOCK_HEAD_YAW_MAX_SPEED: float = 480.0
# R4 provisional mechanical stops, local YXZ angles: pitch/yaw/roll in degrees.
const NECK_LIMIT_DEG := Vector3(15.0, 20.0, 10.0)
const HEAD_LIMIT_DEG := Vector3(25.0, 45.0, 12.0)
const HEAD_CHEST_LIMIT_DEG := Vector3(30.0, 60.0, 15.0)

var lock_head_yaw: float = 0.0
var lock_head_yaw_ready: bool = false
const RUN_HEAD_REFERENCE_PHASES = [0.0, 0.25, 0.5, 0.75]
const RUN_HEAD_PARENT_BONES = [RUN_TORSO_BONE_UUID, RUN_CHEST_BONE_UUID, RUN_NECK_BONE_UUID]
const RUN_HEAD_UPPER_BONES = [RUN_TORSO_BONE_UUID, RUN_CHEST_BONE_UUID, RUN_NECK_BONE_UUID, RUN_HEAD_BONE_UUID]
# Cumulative target-facing weights: torso 20%, chest 50%, neck 75%, head 100%.
# Joint-level contributions have conservative anatomical clamping.
const RUN_UPPER_YAW_PARTS = [0.20, 0.30, 0.25, 0.25]
const RUN_UPPER_YAW_LIMITS_DEGREES = [25.0, 30.0, 25.0, 35.0]
# v109: Subtle procedural bank only while the RUN direction is changing.
const RUN_TURN_MAX_LEAN_DEGREES: float = 15.0
const RUN_TURN_RATE_AT_MAX_LEAN: float = 7.0  # rad/s, after v108 smoothing
const RUN_TURN_LEAN_ATTACK_SECONDS: float = 0.06
const RUN_TURN_LEAN_RETURN_SECONDS: float = 0.20

var bones: Dictionary = {}                  # uuid -> Node3D
var bind_positions: Dictionary = {}         # uuid -> Vector3
# Original bind positions for joints that use equipment-dependent proportions.
var _original_armor_binds: Dictionary = {}
var bind_rotations: Dictionary = {}
# Cached [thigh, knee, thigh bind, knee bind, thigh long axis].
var _leg_hinge_constraints: Array = []
var bind_scales: Dictionary = {}         # uuid -> Quaternion
var animations: Dictionary = {}             # name -> {length, tracks}
var current_clip: String = WAIT_CLIP
var clip_time: float = 0.0
# RUN has only two authored base poses; direction changes rotate the rendered
# root without touching CharacterBody3D's target-facing transform or collider.
var run_motion_initialized: bool = false
var boost_direction_initialized: bool = false
var boost_direction_target: Vector2 = Vector2(0.0, 1.0)
var boost_direction_smoothed: Vector2 = Vector2(0.0, 1.0)
var run_left_handed: bool = false  # Right-handed by default.
# v204: SLIDE is a semantic movement state, not another authored animation.
# Heavy legs reuse Boost_* while moving normally; effects must not infer
# actual BOOST input from current_clip == BOOST_CLIP.
var heavy_slide_run_enabled: bool = false
var locomotion_mode: String = "idle"
var slide_blend_weight: float = 0.0
var slide_blend_start: float = 0.0
var slide_blend_target: float = 0.0
var slide_blend_elapsed: float = SLIDE_BOOST_TRANSITION_SECONDS
var run_direction_target: Vector2 = Vector2(0.0, 1.0)
var run_direction_smoothed: Vector2 = Vector2(0.0, 1.0)
var run_turn_sign: float = 1.0
var boost_turn_sign: float = 1.0
var run_retreat_mode: bool = false
var run_retreat_blend: float = 0.0
# Hold turn side across center-back while forward/back gait is blending.
var run_retreat_turn_sign: float = 1.0
var run_facing_yaw: float = 0.0
var run_upper_yaw_offsets: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
# A positive bank leans toward the right side of the current travel heading.
var run_turn_lean_degrees: float = 0.0
var run_turn_previous_direction: Vector2 = Vector2.ZERO
var blending_for: float = BLEND_SECONDS
var blend_duration: float = BLEND_SECONDS
# Apply ease-in/out only to the targeted BOOST -> RUN 0.20s transition.
var boost_to_run_crossfade: bool = false
var combat_playback: bool = false
var step_playback: bool = false
var side_kick_clip_name: String = ""
var side_kick_playback_scale: float = 1.0
var somersault_authored: bool = false
var somersault_final_pose_sampled: bool = false
# Distinguish the grounded landing phase from the airborne Jump pose.
var landing_pose_active: bool = false
# Visual-only idle->walk anticipation. It never sets jump_playback or
# physical landing_active, so movement/STEP/attack remain fully interactive.
var wait_to_run_landing_active: bool = false
var wait_to_run_landing_elapsed: float = 0.0
# Do not depend on a stale / manually edited Android res:// JSON export.
# The integrated generated GDScript always carries both real authored clips.
var embedded_side_kick_restore_attempted: bool = false
var embedded_side_kick_restored: bool = false
var dedicated_side_kick_attempted: bool = false
var dedicated_side_kick_status: String = "NOT CHECKED"
# A complete 360-degree flick uses a continuous blend of authored cardinal
# step poses; forward movement uses the authored Frontstep pose.
var directional_step_active: bool = false
var directional_step_vector: Vector2 = Vector2.UP
var jump_playback: bool = false
var damage_playback: bool = false
var guard_playback: bool = false
var freeze_attack_pose: bool = false
var combat_paused: bool = false
var sword_bone: Node3D
var katana_drawn_bone: Node3D
var sword_effect_mesh: MeshInstance3D
var sword_effect_bone: Node3D
var prior_rotations: Dictionary = {}
var prior_scales: Dictionary = {}        # uuid -> Quaternion
var prior_offsets: Dictionary = {}          # uuid -> Vector3
var loading_ok: bool = false
var equipment_display_ready: bool = false
var equipment_guard_transition: float = 0.095
var equipment_reaction_speed: float = 1.0
var equipment_damage_scale: float = 1.0
var equipment_melee_attack_speed_scale: float = 1.0
var equipment_guard_speed: float = 1.0
var training_ko_active: bool = false
var _ko_material: ShaderMaterial
var _ko_material_b: ShaderMaterial
const KO_DARK_SHADER = preload("res://shaders/sera_ko_dark.gdshader")
const ENERGY_FLASH_SHADER = preload("res://shaders/sera_energy_flash.gdshader")
var energy_flash_active: bool = false
var _energy_flash_material: ShaderMaterial
# v182: ping-pong only the AUTHORED early windup keyframes while chasing.
# Release jumps to the actual windup endpoint with a 0.025s pose blend.
var attack_windup_active: bool = false
var attack_windup_clip: String = ""
var attack_windup_end: float = 0.0
var attack_windup_phase: float = 0.0
var equipment_handler: RefCounted
const V107Motion = preload("res://scripts/sera_v107_locomotion.gd")
const RunSpeedPolicy = preload("res://scripts/sera_run_speed_policy.gd")
var run_gait_target: float = 1.0
var run_gait_ratio: float = 1.0
var native_run_speed: float = 0.0
# Dedicated R71 C bank; load only for gameplay C. A's V116 remains untouched.
const BirdR71Motion = preload("res://scripts/sera_bird_r71_motion.gd")
const BirdTransitions = preload("res://scripts/sera_bird_r71_transitions.gd")
var bird_transitions: BirdTransitions
var bird_dynamic_written: bool = false
var bird_r71: RefCounted
var bird_r71_sampled: bool = false
var bird_r71_logged: bool = false
var bird_r71_attempted: bool = false
var bird_r71_phase: float = 0.0
var bird_r71_speed: float = 0.0
var bird_r71_ratio: float = 1.0
var bird_r71_angle: float = 0.0
var bird_r71_max: float = 4.0625
var bird_r71_started: bool = false
var bird_r71_filtered_rate: float = 0.0

func _ensure_bird_r71() -> void:
    if bird_r71_attempted or v107 == null or equipment_handler == null \
            or str(equipment_handler.call("current_for","legs")) != "C":
        return
    bird_r71_attempted = true
    var candidate: RefCounted = BirdR71Motion.new()
    if bool(candidate.call("valid",bones)):
        bird_r71 = candidate
        bird_transitions = BirdTransitions.new()
        bird_transitions.sampler = bird_r71
        print("SERA BIRD C R71: bank ready / 2304 frames / 19 joints")
        return
    push_error("SERA BIRD C R71: bank size or skeleton mismatch; legacy RUN prohibited")

func _bird_r71_selected() -> bool:
    return v107 != null and equipment_handler != null and str(equipment_handler.call("current_for","legs")) == "C"

func _bird_dynamic_allowed() -> bool:
    return bird_transitions != null and _bird_r71_selected() and loading_ok \
        and not heavy_slide_run_enabled and not training_ko_active \
        and not combat_playback and not step_playback and not jump_playback \
        and not damage_playback and not guard_playback

func _bird_r71_run() -> bool:
    return bird_r71 != null and _bird_r71_selected() and current_clip in RUN_CLIPS

func get_bird_r71_status() -> String:
    if not _bird_r71_selected():
        return ""
    if bird_r71 == null:
        return "BIRD C / R71 ERROR"
    if bird_transitions != null:
        if bird_transitions.turn_stage != 0:
            return "BIRD C / R71 TURN"
        if bird_transitions.transition == 1:
            return "BIRD C / R71 START"
        if bird_transitions.transition == 2:
            return "BIRD C / R71 STOP"
    if bird_r71_sampled and current_clip in RUN_CLIPS:
        return "BIRD C / R71 RUN"
    if current_clip == BOOST_CLIP:
        return "BIRD C / BOOST"
    return "BIRD C / R71 READY"

func _advance_bird_r71(delta: float) -> void:
    if not _bird_r71_run():
        bird_r71_started = false
        bird_r71_speed = 0.0
        bird_r71_filtered_rate = 0.0
        return
    if combat_paused:
        return
    var dt: float = clampf(delta,0.0,0.10)
    bird_r71_angle = atan2(run_direction_smoothed.x,run_direction_smoothed.y)
    var ref_speed: float = maxf(0.001,bird_r71_max*float(bird_r71.call("direction_reference_speed",bird_r71_angle))/float(bird_r71.call("direction_reference_speed",0.0)))
    if not bird_r71_started:
        bird_r71_started = true
        bird_r71_speed = native_run_speed
        bird_r71_ratio = clampf(bird_r71_speed/ref_speed,0.5,1.6)
        # Enter the closest cyclic pose instead of forcing an arbitrary foot.
        var best: float = INF
        for i in range(16):
            var p: float = float(i)/16.0
            var error: float = 0.0
            for uid in bird_bone_ids:
                var sample: Dictionary = bird_r71.call("sample",uid,bird_r71_angle,p,bird_r71_ratio)
                var previous: Quaternion = prior_rotations.get(uid,(bones[uid] as Node3D).quaternion)
                error += 1.0-absf(previous.dot(sample["rotation"]))
            if error < best:
                best = error
                bird_r71_phase = p
    bird_r71_speed = lerpf(bird_r71_speed,native_run_speed,1.0-exp(-dt/0.075))
    bird_r71_ratio = lerpf(bird_r71_ratio,clampf(bird_r71_speed/ref_speed,0.5,1.6),1.0-exp(-dt/0.10))
    var wanted_rate: float = float(bird_r71.call("phase_rate",bird_r71_angle,bird_r71_speed,bird_r71_ratio))
    bird_r71_filtered_rate = lerpf(bird_r71_filtered_rate,wanted_rate,1.0-exp(-dt/0.055))
    if bird_transitions != null and bird_transitions.transition == 1:
        bird_r71_phase = bird_transitions.start_phase()
    else:
        bird_r71_phase = fposmod(bird_r71_phase+dt*bird_r71_filtered_rate,1.0)

var native_run_speed_smoothed: float = 0.0
var native_correction_gain: float = 0.0
var native_correction_set: String = ""
var native_delta_history: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var native_rotation_history: Array[Quaternion] = [Quaternion.IDENTITY, Quaternion.IDENTITY]
var native_correction_alpha: float = 1.0

# Smooth only the additive correction, never the underlying authored gait.
# Local rig coordinates prevent world movement/target yaw from feeding back.
func _update_native_correction(delta: float) -> void:
    var dt: float = clampf(delta,0.0,0.10)
    native_correction_alpha = 1.0-exp(-dt/0.045)
    var legs: String = str(equipment_handler.call("current_for","legs")) if equipment_handler != null else ""
    var running: bool = _adaptive_run_active() and run_motion_initialized and ModularArmor.uses_standard_legs(legs)
    if not running or legs != native_correction_set:
        native_correction_gain = 0.0
        native_run_speed_smoothed = native_run_speed if running else 0.0
        native_delta_history.assign([Vector3.ZERO,Vector3.ZERO])
        native_rotation_history.assign([Quaternion.IDENTITY,Quaternion.IDENTITY])
        native_correction_set = legs if running else ""
    if running:
        native_run_speed_smoothed = lerpf(native_run_speed_smoothed,native_run_speed,1.0-exp(-dt/0.09))
        native_correction_gain = lerpf(native_correction_gain,1.0,1.0-exp(-dt/0.10))

func _native_correction_idle() -> bool:
    for side in range(2):
        if native_delta_history[side].length_squared() > 0.00000001 \
                or absf(native_rotation_history[side].w) < 0.999999:
            return false
    return true

func _solve_native_correction(side: int, foot: Node3D, goal: Transform3D) -> void:
    var source: Transform3D = foot.global_transform
    var frame: Basis = global_basis.orthonormalized()
    var local_delta: Vector3 = frame.inverse()*(goal.origin-source.origin)
    native_delta_history[side] = native_delta_history[side].lerp(local_delta,native_correction_alpha)
    var source_q: Quaternion = source.basis.get_rotation_quaternion()
    var local_source: Quaternion = (frame.inverse()*source.basis).get_rotation_quaternion()
    var local_goal: Quaternion = (frame.inverse()*goal.basis).get_rotation_quaternion()
    var local_rotation: Quaternion = (local_goal*local_source.inverse()).normalized()
    native_rotation_history[side] = native_rotation_history[side].slerp(local_rotation,native_correction_alpha).normalized()
    var world_delta: Quaternion = frame.get_rotation_quaternion()*native_rotation_history[side]*frame.get_rotation_quaternion().inverse()
    goal.origin = source.origin+frame*native_delta_history[side]
    goal.basis = Basis((world_delta*source_q).normalized())
    # Use the same hinge-constrained solve as the native rig, with the
    # current authored knee branch as reference, instead of free IK then
    # projecting it back to the hinge (which could change the branch).
    for chain in _leg_hinge_constraints:
        if chain[5] != foot:
            continue
        var thigh: Node3D = chain[0]
        var knee: Node3D = chain[1]
        var thigh_bind: Quaternion = chain[2]
        var knee_bind: Quaternion = chain[3]
        var axis: Vector3 = chain[4]
        var q: Quaternion = (thigh_bind.inverse()*thigh.quaternion).normalized()
        var reference: Quaternion = (q*_leg_axis_twist(q,axis).inverse()).normalized()
        var knee_reference: Quaternion = _leg_axis_twist((knee_bind.inverse()*knee.quaternion).normalized(),Vector3.RIGHT)
        if native_delta_history[side].length_squared() > 0.00000001:
            _fit_hinge_ankle_goal(chain,goal,reference,knee_reference)
        foot.global_basis = goal.basis
        return

var v107: V107Motion
var v107_floor_y: float = -0.03556323
var bird_authoring: Dictionary = {}
var bird_bone_ids: Array[String] = []
var head_c_proxy: Node3D
var head_c_proxy_base_position: Vector3 = Vector3.ZERO
var foot_contact_initialized: bool = false
var foot_lifted: Dictionary = {"L": false, "R": false}
var foot_contact_elapsed: float = 1.0

func _ready() -> void:
    var source: String = ""
    if FileAccess.file_exists(SOURCE_PATH):
        source = FileAccess.get_file_as_string(SOURCE_PATH)
    if source.is_empty():
        source = EMBEDDED.get_json()
    if source.is_empty():
        push_error("Sera model data is missing")
        return
    var parsed: Variant = JSON.parse_string(source)
    if not (parsed is Dictionary):
        push_error("Cannot parse Blockbench data")
        return
    var data: Dictionary = parsed
    _build_model(data)
    if bool(get_meta("sera_static_equipment_display", false)):
        set_meta("equipment_init_stage", "bird")
        call("_install_bird_model")
        set_meta("equipment_init_stage", "equipment")
        call("_initialize_equipment_display")
        call("_build_animations", data)
        call("_merge_bird_animation_tracks")
        set_process(false)
        return
    _install_bird_model()
    _cache_leg_hinge_constraints()
    _build_animations(data)
    COMBO_RECOVERY.install(self)
    _merge_authored_katana_second_clip()
    _build_katana_second_strike()
    _merge_authored_side_kick_clips()
    # A dedicated, small Godot script resource is independent of both the
    # live JSON and the large generated whole-model GDScript. It also maps
    # authored UUIDs to runtime joint names if an older file changed UUIDs.
    _restore_dedicated_side_kicks()
    _restore_embedded_side_kicks()
    _merge_bird_animation_tracks()
    _initialize_equipment_display()
    loading_ok = (bones.size() > 0 and animations.has(WAIT_CLIP)
        and animations.has(RUN_CLIP) and animations.has(RUN_BACK_CLIP)
        and animations.has(RUN_RIGHT_CLIP) and animations.has(RUN_LEFT_CLIP)
        and animations.has(BOOST_CLIP) and animations.has(BOOST_BACK_CLIP)
        and animations.has(BOOST_RIGHT_CLIP) and animations.has(BOOST_LEFT_CLIP)
        and animations.has(MELEE_APPROACH_CLIP)
        and animations.has(STRIKE_CLIP) and animations.has(STRIKE_2_CLIP)
        and animations.has(STRIKE_3_CLIP) and animations.has(STEP_RIGHT_CLIP)
        and animations.has(STEP_LEFT_CLIP) and animations.has(STEP_BACK_CLIP)
        and animations.has(STEP_FORWARD_CLIP)
        and animations.has(DAMAGE_CLIP) and animations.has(JUMP_CLIP)
        and animations.has(GUARD_CLIP)
        and animations.has(GUARD_REACTION_CLIP) and animations.has(BASH_CLIP))
    if not loading_ok:
        push_error("Sera hierarchy or animation missing; equipment display ready: " + str(equipment_display_ready))
        return
    _apply_animation(0.0)
    # First frame must already contact the visual floor (no one-frame float).
    equipment_handler.call("snap_grounded_sole_to_floor")
    _build_motion_afterimage_pool()
    equipment_handler.call("sync_afterimages")
    # Independent camera-dependent contours; no alteration of source materials.
    var ink := OUTLINE_SCRIPT.new()
    ink.name = "ViewEdges"
    add_child(ink)
    # Must update the authored blade transforms before main.gd tests contact.
    process_priority = -1
    set_process(true)

func _initialize_equipment_display() -> void:
    # Mesh alternatives reuse the original animated pivots/UUIDs unchanged.
    set_meta("equipment_init_stage", "handler new")
    equipment_handler = EQUIPMENT_SCRIPT.new()
    if equipment_handler == null:
        return
    set_meta("equipment_init_stage", "handler setup")
    equipment_handler.call("setup", self)
    set_meta("equipment_init_stage", "slot validation")
    # The SAME material classification is used in combat, NEXUS, LAB and
    # equipment/warehouse viewers. All selectable sets are shaded on build.
    equipment_display_ready = bones.size() > 0
    for slot in ["head", "torso", "arms", "legs"]:
        if equipment_handler.call("options_for", slot).is_empty():
            equipment_display_ready = false
            push_warning("SERA equipment display missing slot: " + slot)
    MaterialShading.apply_to_rig(self)
    EquipmentPaint.apply_to_rig(self)
    set_meta("equipment_init_stage", "complete")

func set_equipment_motion_scales(damage_scale: float, guard_speed: float,
        transition: float, reaction_type: String) -> void:
    equipment_damage_scale = clampf(damage_scale, 0.5, 2.0)
    equipment_guard_speed = clampf(guard_speed, 0.5, 2.0)
    equipment_guard_transition = clampf(transition, 0.04, 0.25)
    equipment_reaction_speed = 1.3 if reaction_type == "small" else (
        0.8 if reaction_type == "large" else 1.0)

func set_melee_attack_speed_scale(scale: float) -> void:
    # Weight affects the authored sword/Bash clip clock, without retiming
    # HIT_STOP, combo input windows, or dedicated kick locomotion.
    equipment_melee_attack_speed_scale = clampf(scale, 0.5, 2.0)

func set_heavy_slide_run_enabled(enabled: bool) -> void:
    heavy_slide_run_enabled = enabled

# Actual rendered front (Head is stabilized and visually aimed at boss).
# The collision root faces the locked enemy, while RUN Waist rotates
# independently. Resolve a visible bone for the directional UI/combos.
# Head C uses the same bone orientation, so this works for all head sets.
func set_locomotion_head_target(point: Vector3, active: bool) -> void:
    if not active or not lock_head_target_valid:
        lock_head_yaw_ready = false
    lock_head_target_world = point
    lock_head_target_valid = active

func _neck_limit_basis(value: Basis, limits: Vector3) -> Basis:
    var angles: Vector3 = value.orthonormalized().get_euler(EULER_ORDER_YXZ)
    var radians := limits * (PI / 180.0)
    return Basis.from_euler(angles.clamp(-radians, radians), EULER_ORDER_YXZ)

func _neck_inside(value: Basis, limits: Vector3) -> bool:
    var angles: Vector3 = value.orthonormalized().get_euler(EULER_ORDER_YXZ).abs() * (180.0 / PI)
    return angles.x <= limits.x + 0.0001 and angles.y <= limits.y + 0.0001 and angles.z <= limits.z + 0.0001

func _neck_head_envelope(neck_local: Basis, desired_local: Basis) -> Basis:
    # Both the local head stop and accumulated chest-to-head stop are enforced.
    var limited: Basis = _neck_limit_basis(desired_local, HEAD_LIMIT_DEG)
    if _neck_inside(neck_local * limited, HEAD_CHEST_LIMIT_DEG):
        return limited
    var q: Quaternion = limited.get_rotation_quaternion()
    var lo: float = 0.0
    var hi: float = 1.0
    for i in range(14):
        var mid: float = (lo+hi)*0.5
        var b := Basis(Quaternion.IDENTITY.slerp(q, mid))
        if _neck_inside(b, HEAD_LIMIT_DEG) and _neck_inside(neck_local*b, HEAD_CHEST_LIMIT_DEG):
            lo = mid
        else:
            hi = mid
    return Basis(Quaternion.IDENTITY.slerp(q, lo))

func _apply_locomotion_head_lock(delta: float) -> void:
    # Gameplay explicitly supplies a target; NEXUS and authored combat,
    # hit reactions, jumps, steps, guards and KO keep their original poses.
    if not lock_head_target_valid or combat_playback or damage_playback \
            or guard_playback or step_playback or jump_playback or training_ko_active:
        lock_head_yaw_ready = false
        return
    if current_clip != WAIT_CLIP and current_clip != BOOST_CLIP and current_clip not in RUN_CLIPS:
        lock_head_yaw_ready = false
        return
    var head: Node3D = bones.get(RUN_HEAD_BONE_UUID) as Node3D
    if not is_instance_valid(head):
        lock_head_yaw_ready = false
        return
    var aim_origin: Vector3 = head.global_position
    if is_instance_valid(head_c_proxy) and equipment_handler != null \
            and str(equipment_handler.call("current_for", "head")) == "C":
        aim_origin = head_c_proxy.global_position
    var aim: Vector3 = lock_head_target_world-aim_origin
    aim.y = 0.0
    if aim.length_squared() <= 0.000001:
        return
    # YXZ isolates world heading (Y) from pitch (X) and roll (Z).
    # Aim smoothly along the shortest world-yaw arc, independently of
    # body yaw and the freshly sampled pose. Preserve the pitch/roll policy.
    var parent: Node3D = head.get_parent() as Node3D
    if parent == null:
        return
    var neck_local: Basis = _neck_limit_basis(parent.basis, NECK_LIMIT_DEG)
    parent.quaternion = neck_local.get_rotation_quaternion().normalized()
    aim = lock_head_target_world - head.global_position
    aim.y = 0.0
    if aim.length_squared() <= 0.000001:
        aim = -head.global_basis.z
        aim.y = 0.0
    var e: Vector3 = head.global_basis.orthonormalized().get_euler(EULER_ORDER_YXZ)
    var neck: Vector3 = parent.global_basis.orthonormalized().get_euler(EULER_ORDER_YXZ)
    e.x = lerpf(e.x, neck.x, LOCK_HEAD_NECK_TILT_WEIGHT) * (1.0-LOCK_HEAD_LEVEL_WEIGHT)
    e.z = lerpf(e.z, neck.z, LOCK_HEAD_NECK_TILT_WEIGHT) * (1.0-LOCK_HEAD_LEVEL_WEIGHT)
    var desired_yaw: float = atan2(-aim.x, -aim.z)
    if not lock_head_yaw_ready:
        lock_head_yaw = e.y
        lock_head_yaw_ready = true
    var dt: float = clampf(delta, 0.0, 0.10)
    var error: float = wrapf(desired_yaw-lock_head_yaw, -PI, PI)
    var max_step: float = deg_to_rad(LOCK_HEAD_YAW_MAX_SPEED)*dt
    var step: float = clampf(error*(1.0-exp(-LOCK_HEAD_YAW_RESPONSE*dt)), -max_step, max_step)
    if absf(error) <= deg_to_rad(0.15) and absf(error) <= max_step:
        step = error
    lock_head_yaw = wrapf(lock_head_yaw+step, -PI, PI)
    e.y = lock_head_yaw
    var requested_world: Basis = Basis.from_euler(e, EULER_ORDER_YXZ)
    var parent_world: Basis = parent.global_basis.orthonormalized()
    var head_local: Basis = _neck_head_envelope(neck_local, parent_world.inverse()*requested_world)
    head.quaternion = head_local.get_rotation_quaternion().normalized()
    var final_basis: Basis = parent_world*head_local
    # Feed back the displayed orientation to prevent windup at the stop.
    lock_head_yaw = final_basis.get_euler(EULER_ORDER_YXZ).y
    if is_instance_valid(head_c_proxy):
        var proxy_parent: Node3D = head_c_proxy.get_parent() as Node3D
        if proxy_parent != null:
            head_c_proxy.quaternion = (proxy_parent.global_basis.orthonormalized().inverse()*final_basis).get_rotation_quaternion().normalized()


func get_visible_facing_pivot() -> Node3D:
    if not loading_ok:
        return null
    for uid in [RUN_HEAD_BONE_UUID, RUN_CHEST_BONE_UUID, RUN_ROOT_BONE_UUID]:
        var pivot: Node3D = bones.get(uid) as Node3D
        if not is_instance_valid(pivot):
            continue
        var forward: Vector3 = -pivot.global_transform.basis.z
        forward.y = 0.0
        if forward.length_squared() > 0.0001:
            return pivot
    return null


# The authored Torso pivot supplies the visible body center used by the
# lock-direction UI. It does not affect physics, bone posing or the camera.
func get_visible_torso_world() -> Vector3:
    var torso: Node3D = bones.get(RUN_TORSO_BONE_UUID) as Node3D
    if loading_ok and is_instance_valid(torso):
        return torso.global_position
    return global_position + Vector3.UP * 1.05


func get_locomotion_mode() -> String:
    return locomotion_mode


func _set_slide_blend_target(weight: float, immediate: bool = false) -> void:
    var requested: float = clampf(weight, 0.0, 1.0)
    if immediate:
        slide_blend_weight = requested
        slide_blend_start = requested
        slide_blend_target = requested
        slide_blend_elapsed = SLIDE_BOOST_TRANSITION_SECONDS
        return
    if is_equal_approx(requested, slide_blend_target):
        return
    # Reverse from the current visible pose, never a preset endpoint.
    slide_blend_start = slide_blend_weight
    slide_blend_target = requested
    slide_blend_elapsed = 0.0


func _advance_slide_blend(delta: float) -> void:
    if slide_blend_elapsed >= SLIDE_BOOST_TRANSITION_SECONDS:
        return
    slide_blend_elapsed = minf(SLIDE_BOOST_TRANSITION_SECONDS,
        slide_blend_elapsed + maxf(delta, 0.0))
    var t: float = clampf(slide_blend_elapsed /
        SLIDE_BOOST_TRANSITION_SECONDS, 0.0, 1.0)
    var smooth: float = t * t * (3.0 - 2.0 * t)
    slide_blend_weight = lerpf(slide_blend_start, slide_blend_target, smooth)


# The back-nozzle FX follows a *visible* BOOST pose during thumb turns:
# confirmed BOOST, the 0.50s pose hold and the remaining 0.20s RUN crossfade.
# SLIDE reuses Boost_* for heavy legs but is NOT a true BOOST pose here.
func is_boost_exhaust_pose_visible() -> bool:
    if not loading_ok or training_ko_active or combat_playback or step_playback \
            or guard_playback or damage_playback or jump_playback:
        return false
    if current_clip == BOOST_CLIP:
        return locomotion_mode == "boost" or locomotion_mode == "boost_grace"
    return (current_clip == RUN_CLIP and boost_to_run_crossfade
        and blending_for < blend_duration)

# Future VFX connections: SLIDE enables legs only, confirmed BOOST also
# enables the back booster. The visual pose hold is separately tracked by
# is_boost_exhaust_pose_visible(), not by a heavyweight SLIDE state.
# These are intent channels only; no new thruster particles are created yet.
func get_thruster_intent() -> Dictionary:
    return {
        "legs": locomotion_mode == "slide" or locomotion_mode == "boost",
        "back": locomotion_mode == "boost"
    }

# v206: Only the combat controller may activate authored back-nozzle VFX.
# This does not change gameplay animations or SLIDE's legs-only intent.
func update_back_thruster_fx(active: bool, exhaust_world: Vector3,
        delta: float, backstroke_weight: float = 0.0,
        left_sector_world: Vector3 = Vector3.ZERO,
        acceleration_burst: bool = false,
        melee_sustain: bool = false) -> void:
    if equipment_handler != null:
        equipment_handler.call("update_back_thruster_fx",
            active, exhaust_world, delta, backstroke_weight,
            left_sector_world, acceleration_burst, melee_sustain)

## Equipment categories are intentionally independent of animation clips.
func get_equipment_options(slot: String) -> Array:
    return equipment_handler.call("options_for", slot) if equipment_handler != null else []

func get_equipment_selection(slot: String) -> String:
    return str(equipment_handler.call("current_for", slot)) if equipment_handler != null else ""


func get_equipment_two_handed_blocker(slot: String) -> Dictionary:
    return (equipment_handler.call("two_handed_blocker", slot)
        if equipment_handler != null else {})


func get_equipment_visible_meshes(slot: String) -> Array:
    return (equipment_handler.call("visible_meshes_for", slot)
        if equipment_handler != null else [])


func apply_armor_bind(slot: String, modular: bool) -> void:
    var fitted: Dictionary = ModularArmor.SLOT_BIND.get(slot, {})
    _set_equipment_bind_positions(fitted, modular)
    if slot == "legs" and not _leg_hinge_constraints.is_empty():
        _cache_leg_hinge_constraints()


func apply_modular_shoulder_bind(fitted: bool) -> void:
    _set_equipment_bind_positions(ModularArmor.SHOULDER_BIND, fitted)


func _set_equipment_bind_positions(fitted: Dictionary, modular: bool) -> void:
    for uid in bones:
        var joint: Node3D = bones[uid]
        var joint_name := String(joint.name)
        if not fitted.has(joint_name):
            continue
        var current: Vector3 = bind_positions[uid]
        if not modular and not _original_armor_binds.has(uid):
            continue
        if not _original_armor_binds.has(uid):
            _original_armor_binds[uid] = current
        var next: Vector3 = fitted[joint_name] if modular else _original_armor_binds[uid]
        # Preserve the already sampled animation offset when swapping in
        # NEXUS. Future samples read the same bind from bind_positions.
        joint.position += next - current
        bind_positions[uid] = next
        if not modular:
            _original_armor_binds.erase(uid)


func set_equipment_selection(slot: String, set_id: String) -> bool:
    if equipment_handler == null:
        return false
    var changed: bool = bool(equipment_handler.call("select_part", slot, set_id))
    if changed:
        EquipmentPaint.apply_to_rig(self, slot)
    return changed

func set_exhibition_mode(enabled: bool) -> void:
    # Display in NEXUS uses camera-relative screen fitting, not the XZ
    # training floor. Equipment swaps must NEVER move its root transform.
    if equipment_handler != null:
        equipment_handler.call("set_grounding_enabled", not enabled)


# v189: The distinct bird-leg skeleton lives alongside A's original hidden leg
# rig. Only its 6 authored pivots and 10 meshes are imported. A animations remain
# unchanged, with bird UUID tracks sampled on the same timeline.
func _read_bird_authoring() -> Dictionary:
    if FileAccess.file_exists(BIRD_LIVE_SOURCE):
        var live_value: Variant = JSON.parse_string(FileAccess.get_file_as_string(BIRD_LIVE_SOURCE))
        if live_value is Dictionary and live_value.has("groups") and live_value.has("animations"):
            return live_value
    var embedded: Variant = JSON.parse_string(BIRD_EMBEDDED.get_json())
    return embedded if embedded is Dictionary else {}

func _tag_bird_meshes(node: Node) -> void:
    if node is MeshInstance3D:
        node.set_meta("sera_bird_leg", true)
        node.visible = false
    for child in node.get_children():
        _tag_bird_meshes(child)

func _install_bird_model() -> void:
    var data: Dictionary = _read_bird_authoring()
    if data.is_empty() or not bones.has(RUN_ROOT_BONE_UUID):
        return
    var groups: Dictionary = {}
    var elements: Dictionary = {}
    for raw_group in data.get("groups", []):
        groups[str(raw_group.get("uuid", ""))] = raw_group
    for raw_element in data.get("elements", []):
        elements[str(raw_element.get("uuid", ""))] = raw_element
    var entries: Array = data.get("outliner", [])
    for candidate in entries:
        if candidate is Dictionary:
            var name: String = str(groups.get(str(candidate.get("uuid", "")), {}).get("name", ""))
            if name == "Waist":
                entries = candidate.get("children", [])
                break
    var base_root: Node3D = bones[RUN_ROOT_BONE_UUID]
    var root_origin: Vector3 = base_root.get_meta("bb_origin", Vector3.ZERO)
    var installed: int = 0
    for entry in entries:
        if entry is Dictionary:
            var uid: String = str(entry.get("uuid", ""))
            var group: Dictionary = groups.get(uid, {})
            if str(group.get("name", "")) not in ["Bird_Thigh_L", "Bird_Thigh_R"]:
                continue
            _add_entry(entry, base_root, root_origin, groups, elements)
            if bones.has(uid):
                _tag_bird_meshes(bones[uid])
                installed += 1
        elif entry is String:
            var element: Dictionary = elements.get(str(entry), {})
            if not str(element.get("name", "")).begins_with("Bird_Waist_Armor"):
                continue
            var previous_count: int = base_root.get_child_count()
            _add_entry(entry, base_root, root_origin, groups, elements)
            if base_root.get_child_count() > previous_count:
                _tag_bird_meshes(base_root.get_child(previous_count))
    if installed != 2:
        push_warning("SERA bird-leg skeleton incomplete: expected two thighs")
        return
    for side in ["L", "R"]:
        for part in ["Thigh", "LowerLeg", "Foot"]:
            var expected: String = "Bird_%s_%s" % [part, side]
            for group in groups.values():
                if str(group.get("name", "")) == expected and bones.has(str(group.get("uuid", ""))):
                    bird_bone_ids.append(str(group.get("uuid", "")))
    if bird_bone_ids.size() == 6:
        bird_authoring = data
    else:
        push_warning("SERA bird-leg skeleton incomplete: missing joint")

func _merge_bird_animation_tracks(only_clip: String = "") -> void:
    if bird_authoring.is_empty():
        return
    for raw_clip in bird_authoring.get("animations", []):
        var clip_name: String = str(raw_clip.get("name", ""))
        # Historical authored Jump clip uses a Japanese name in this file.
        if clip_name == "ジャンプ":
            clip_name = "Jump"
        if not animations.has(clip_name) or (not only_clip.is_empty() and clip_name != only_clip):
            continue
        var tracks: Dictionary = animations[clip_name]["tracks"]
        var source_tracks: Dictionary = raw_clip.get("animators", {})
        for uid in bird_bone_ids:
            if not source_tracks.has(uid):
                continue
            var animator: Dictionary = source_tracks[uid]
            var channels: Dictionary = {"rotation": [], "position": [], "scale": []}
            for frame in animator.get("keyframes", []):
                var channel: String = str(frame.get("channel", ""))
                if not channels.has(channel):
                    continue
                var points: Array = frame.get("data_points", [])
                if points.is_empty():
                    continue
                var point: Dictionary = points[0]
                var value := Vector3(float(point.get("x", 0)), float(point.get("y", 0)),
                    float(point.get("z", 0)))
                (channels[channel] as Array).append({"time": float(frame.get("time", 0)), "value": value})
            for channel in ["rotation", "position", "scale"]:
                var frames: Array = channels[channel]
                frames.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
                    return a["time"] < b["time"])
                if channel == "rotation":
                    for keyframe in frames:
                        keyframe["quaternion"] = _blockbench_rotation(keyframe["value"])
                channels[channel] = frames
            tracks[uid] = channels
    if not only_clip.is_empty():
        return
    # No newly authored keys for these clips yet. Preserve motion in every
    # gameplay state by reusing the nearest compatible bird movement/pose.
    _fallback_bird_animation("run_back", "run_front_original")
    _fallback_bird_animation("run_right", "run_Left")
    _fallback_bird_animation("Jump", "Wait_motion")
    # Some Step/Boost/Guard/Frontstep clips have only 3-5 of 6 bird joint
    # keys. A missing track previously reset those joints to the *bind*
    # rotation in one frame. Hold their authored Wait_motion pose instead.
    var idle_tracks: Dictionary = animations[WAIT_CLIP]["tracks"]
    for clip_key in animations.keys():
        var clip_tracks: Dictionary = animations[clip_key]["tracks"]
        for uid in bird_bone_ids:
            var idle_channels: Dictionary = idle_tracks.get(uid, {})
            var idle_rotations: Array = idle_channels.get("rotation", [])
            if idle_rotations.is_empty():
                continue
            if not clip_tracks.has(uid):
                clip_tracks[uid] = {"rotation": [], "position": [], "scale": []}
            var channels: Dictionary = clip_tracks[uid]
            if (channels.get("rotation", []) as Array).is_empty():
                channels["rotation"] = [idle_rotations[0].duplicate(true)]

func _fallback_bird_animation(target: String, source: String) -> void:
    if not animations.has(target) or not animations.has(source):
        return
    var target_tracks: Dictionary = animations[target]["tracks"]
    var source_tracks: Dictionary = animations[source]["tracks"]
    for uid in bird_bone_ids:
        if not target_tracks.has(uid) and source_tracks.has(uid):
            target_tracks[uid] = (source_tracks[uid] as Dictionary).duplicate(true)

# C uses its own corrected head pivot; it inherits the authored A Head rotation
# without shifting the shared A/B skeleton or their animation keyframes.
func register_head_c_pivot(pivot: Node3D) -> void:
    head_c_proxy = pivot
    head_c_proxy_base_position = pivot.position

# v190: A single bind-pose sole measurement drives both equipment height and
# audible footfalls. Training has a visual XZ plane, not physics floor collisions.
func get_grounding_height_offset() -> float:
    return float(equipment_handler.call("get_grounding_height_offset")) if equipment_handler != null else 0.0

func reset_foot_contacts() -> void:
    if equipment_handler != null:
        equipment_handler.call("clear_run_contact_height")
    foot_contact_initialized = false
    foot_lifted["L"] = false
    foot_lifted["R"] = false
    foot_contact_elapsed = 1.0

func _update_foot_contacts(delta: float) -> void:
    foot_contact_elapsed += maxf(delta, 0.0)
    if equipment_handler == null or current_clip not in RUN_CLIPS:
        reset_foot_contacts()
        return
    var wearer: Node = get_parent()
    # The existing gameplay floor is horizontal Y=0 (jump is debug-only).
    if wearer is Node3D and absf((wearer as Node3D).position.y) > 0.05:
        reset_foot_contacts()
        return
    var heights: Dictionary = equipment_handler.call("get_active_foot_heights")
    if not heights.has("L") or not heights.has("R"):
        reset_foot_contacts()
        return
    # The training stage has no floor collider. Treat the lower of the two
    # rendered soles as the planted reference for each grounded RUN frame.
    # This tracks authored stride motion even if its root bob floats above
    # A's bind-pose floor; height correction itself still uses A's static sole.
    var effective_ground: float = minf(float(heights["L"]), float(heights["R"]))
    if _v107_run() and v107.run176.active and v107.transition == 0:
        # The four neighboring rotations can interpolate slightly below
        # the baked sole. Lift only the visual rig, preserving flight.
        var floor_y := EQUIPMENT_SCRIPT.TRAINING_VISIBLE_FLOOR_Y
        position.y += maxf(0.0, floor_y - global_position.y - effective_ground)
    for side in ["L", "R"]:
        var gap: float = float(heights[side]) - effective_ground
        if not foot_contact_initialized:
            foot_lifted[side] = gap > FOOT_LIFTED_GAP
        elif gap >= FOOT_LIFTED_GAP:
            foot_lifted[side] = true
        elif gap <= FOOT_TOUCH_GAP and bool(foot_lifted[side]):
            foot_lifted[side] = false
            if foot_contact_elapsed >= FOOT_CONTACT_MIN_INTERVAL:
                foot_contact_elapsed = 0.0
                # On an actual touchdown, use the lowest mesh vertex of
                # BOTH feet to align the visual rig. This also includes bird C.
                if not _v107_run() and not _bird_r71_run():
                    equipment_handler.call("snap_run_contact_foot_to_floor", side)
                foot_contact.emit(side)
    foot_contact_initialized = true

func _build_model(data: Dictionary) -> void:
    var groups_by_uuid: Dictionary = {}
    var elements_by_uuid: Dictionary = {}
    for group in data.get("groups", []):
        groups_by_uuid[str(group.get("uuid", ""))] = group
    for element in data.get("elements", []):
        elements_by_uuid[str(element.get("uuid", ""))] = element
    for entry in data.get("outliner", []):
        _add_entry(entry, self, Vector3.ZERO, groups_by_uuid, elements_by_uuid)

func _add_entry(entry: Variant, parent: Node3D, parent_origin: Vector3, groups: Dictionary, elements: Dictionary) -> void:
    if entry is Dictionary:
        var uid: String = str(entry.get("uuid", ""))
        if not groups.has(uid):
            return
        var group: Dictionary = groups[uid]
        var origin: Vector3 = _to_v3(group.get("origin", [0, 0, 0]))
        var pivot := Node3D.new()
        pivot.name = str(group.get("name", "Bone"))
        pivot.position = (origin - parent_origin) * UNIT
        # Keep the authored absolute pivot for retargeting geometry if a new
        # set's group/mesh names have changed but its hierarchy still matches.
        pivot.set_meta("bb_origin", origin)
        parent.add_child(pivot)
        bones[uid] = pivot
        bind_positions[uid] = pivot.position
        bind_rotations[uid] = _blockbench_rotation(_to_v3(group.get("rotation", [0, 0, 0])))
        bind_scales[uid] = Vector3.ONE
        pivot.quaternion = bind_rotations[uid]
        if pivot.name == "Sword":
            sword_bone = pivot
        elif pivot.name == "Katana_r_nukimi":
            katana_drawn_bone = pivot
        elif pivot.name == "Swordeffect":
            sword_effect_bone = pivot
        for child in entry.get("children", []):
            _add_entry(child, pivot, origin, groups, elements)
    elif entry is String:
        var uid: String = str(entry)
        if not elements.has(uid):
            return
        var element: Dictionary = elements[uid]
        if not element.has("vertices") or not element.has("faces"):
            return
        var piece := _make_mesh(element)
        if piece == null:
            return
        piece.name = str(element.get("name", "Mesh"))
        piece.position = (_to_v3(element.get("origin", [0, 0, 0])) - parent_origin) * UNIT
        if str(piece.name).begins_with("Bird_") or (
                str(parent.name).begins_with("Katana_")):
            # v291: the saya has a free-model mesh under Katana_l3 with
            # an authored +90deg Y rotation. Only bird-foot meshes were
            # applying element rotation before, so the LEFT FOREARM sheath
            # rendered at the wrong angle despite correct group pivots.
            # Respect the authored mesh-local rotation for Katana meshes
            # without changing unrelated equipment/rig orientations.
            piece.quaternion = _blockbench_rotation(
                _to_v3(element.get("rotation", [0, 0, 0])))
        parent.add_child(piece)
        if piece.name == "Swordeffect":
            sword_effect_mesh = piece
            sword_effect_mesh.visible = false

# v34: a second draw pass on Sera only, enabled while the slash is visible.
# Draws *after* sword FX without overwriting the original shading/palette.
const SERA_FOREGROUND_SHADER = preload("res://shaders/sera_foreground.gdshader")
const SERA_MOTION_BLUR_SHADER = preload("res://shaders/sera_motion_ghost.gdshader")
# v78: per-snapshot fade lifetime (step unchanged, boost shorter).
# v77: reuse one 3-instance MultiMesh for each original character part.
# Positions AND full poses are captured at emission time and never followed
# until the pool slot is reused. No duplicate skeleton, viewport, or CPU mesh.
const AFTERIMAGE_LAYERS: int = 3
const AFTERIMAGE_INTERVAL: float = 0.055
const AFTERIMAGE_STEP_LIFETIME: float = 0.22
const AFTERIMAGE_BOOST_LIFETIME: float = 0.14
const AFTERIMAGE_STEP_ALPHA: float = 0.34
const AFTERIMAGE_BOOST_ALPHA: float = 0.28
var _foreground_mat: ShaderMaterial
var _foreground_mat_b: ShaderMaterial
const B_SET_TINT_RGB: Vector3 = Vector3(1.0, 0.18, 0.18)
var _foreground_parts: Array[MeshInstance3D] = []
var _foreground_enabled: bool = false
var _afterimage_root: Node3D
var _afterimage_material: ShaderMaterial
var _afterimage_material_b: ShaderMaterial
var _afterimage_meshes: Array[MultiMeshInstance3D] = []
var _afterimage_ages: Array[float] = [-1.0, -1.0, -1.0]
var _afterimage_base_alphas: Array[float] = [0.0, 0.0, 0.0]
var _afterimage_lifetimes: Array[float] = [AFTERIMAGE_STEP_LIFETIME, AFTERIMAGE_STEP_LIFETIME, AFTERIMAGE_STEP_LIFETIME]
var _afterimage_next_slot: int = 0
var _afterimage_since_emit: float = 0.0
var _afterimage_was_moving: bool = false
var _afterimage_pool_visible: bool = false

func set_training_ko(active: bool) -> void:
    if training_ko_active == active:
        return
    training_ko_active = active
    if active:
        attack_windup_active = false
        _clear_motion_afterimages()
        # Force the last AUTHORED damage key, not the clip's nominal end
        # (which can include hold frames). Bypass transition blending.
        combat_playback = false
        step_playback = false
        jump_playback = false
        guard_playback = false
        damage_playback = true
        combat_paused = false
        freeze_attack_pose = true
        if loading_ok and animations.has(DAMAGE_CLIP):
            current_clip = DAMAGE_CLIP
            clip_time = float(animations[DAMAGE_CLIP]["last_key_time"])
            prior_rotations.clear()
            prior_offsets.clear()
            prior_scales.clear()
            blending_for = BLEND_SECONDS
            blend_duration = BLEND_SECONDS
            boost_to_run_crossfade = false
            _apply_animation(0.0)
    else:
        # Restore the normal wait pose and animation state from any KO.
        freeze_attack_pose = false
        combat_paused = false
        damage_playback = false
        guard_playback = false
        combat_playback = false
        step_playback = false
        jump_playback = false
        if loading_ok:
            if current_clip == WAIT_CLIP:
                clip_time = 0.0
                _apply_animation(0.0)
            else:
                _switch_clip(WAIT_CLIP, 0.10)
    _refresh_character_overlay()

func set_energy_flash_active(active: bool) -> void:
    if energy_flash_active == active:
        return
    energy_flash_active = active
    if active and _energy_flash_material == null:
        _energy_flash_material = ShaderMaterial.new()
        _energy_flash_material.shader = ENERGY_FLASH_SHADER
    # Preserve authored materials and existing slash/KO overlays.
    _refresh_character_overlay()

func set_slash_player_foreground(enabled: bool) -> void:
    if enabled == _foreground_enabled:
        return
    _foreground_enabled = enabled
    _refresh_character_overlay()

func _refresh_character_overlay() -> void:
    # KO has visual priority over the slash foreground and preserves A/B tint.
    if training_ko_active and _ko_material == null:
        _ko_material = ShaderMaterial.new()
        _ko_material.shader = KO_DARK_SHADER
        _ko_material.set_shader_parameter("sera_palette", SERA_TEXTURE)
        _ko_material_b = _ko_material.duplicate() as ShaderMaterial
        _ko_material_b.set_shader_parameter("set_tint", B_SET_TINT_RGB)
    for part in _foreground_parts:
        if not is_instance_valid(part):
            continue
        var overlay: Material = null
        if training_ko_active:
            overlay = _ko_material_b if str(part.get_meta("sera_equipment_set", "A")) == "B" else _ko_material
        elif energy_flash_active:
            overlay = _energy_flash_material
        # A separate depth-test-disabled transparent slash overlay obscured
        # the original opaque UV/material pass on Android. Its palette also
        # replaced the authored solid-color C/D/booster materials, making
        # body textures appear/disappear when the swing finished. Keep the
        # true per-part base material visible during swings; the sword trail
        # remains a separate FX pass. KO and EN warning overlays retain priority.
        part.material_overlay = overlay

func _build_motion_afterimage_pool() -> void:
    # The afterimage root is a sibling of Player (world anchored), not under
    # the animated bones / moving player. This prevents old poses following
    # the live character and keeps each capture at its historical location.
    var player_body: Node = get_parent()
    if player_body == null or player_body.get_parent() == null:
        return
    _afterimage_root = Node3D.new()
    _afterimage_root.name = "SeraTemporalAfterimages"
    player_body.get_parent().add_child(_afterimage_root)
    _afterimage_material = ShaderMaterial.new()
    _afterimage_material.shader = SERA_MOTION_BLUR_SHADER
    _afterimage_material.render_priority = RENDER_ORDER.AFTERIMAGE
    _afterimage_material.set_shader_parameter("sera_palette", SERA_TEXTURE)
    _afterimage_material.set_shader_parameter("trail_alphas", Vector3.ZERO)
    _afterimage_material_b = _afterimage_material.duplicate() as ShaderMaterial
    _afterimage_material_b.set_shader_parameter("set_tint", B_SET_TINT_RGB)
    for source in _foreground_parts:
        var batch := MultiMesh.new()
        batch.transform_format = MultiMesh.TRANSFORM_3D
        batch.mesh = source.mesh  # Shared GPU geometry; no mesh copies.
        batch.instance_count = AFTERIMAGE_LAYERS
        batch.visible_instance_count = 0
        # The culling box is recentered at each emission, so the effect also
        # works far away from the scene origin during unrestricted movement.
        batch.custom_aabb = AABB(Vector3(-6.0, -6.0, -6.0), Vector3(12.0, 12.0, 12.0))
        var ghosts := MultiMeshInstance3D.new()
        ghosts.name = source.name + "_AfterimageBatch"
        ghosts.multimesh = batch
        ghosts.material_override = _afterimage_material_b if str(source.get_meta(
            "sera_equipment_set", "A")) == "B" else _afterimage_material
        ghosts.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        _afterimage_root.add_child(ghosts)
        _afterimage_meshes.append(ghosts)

func _clear_motion_afterimages() -> void:
    _afterimage_was_moving = false
    _afterimage_since_emit = 0.0
    _afterimage_pool_visible = false
    for slot in range(AFTERIMAGE_LAYERS):
        _afterimage_ages[slot] = -1.0
        _afterimage_base_alphas[slot] = 0.0
    if _afterimage_material != null:
        _afterimage_material.set_shader_parameter("trail_alphas", Vector3.ZERO)
    if _afterimage_material_b != null:
        _afterimage_material_b.set_shader_parameter("trail_alphas", Vector3.ZERO)
    for ghosts in _afterimage_meshes:
        if is_instance_valid(ghosts) and ghosts.multimesh != null:
            ghosts.multimesh.visible_instance_count = 0

func update_motion_afterimages(delta: float, fast_movement: bool, stepping: bool) -> void:
    if training_ko_active:
        return
    if _afterimage_root == null or _afterimage_material == null:
        return
    var dt: float = maxf(delta, 0.0)
    var layer_opacity := Vector3.ZERO
    var any_visible: bool = false
    # Existing snapshots fade even after the step/boost input ends.
    for slot in range(AFTERIMAGE_LAYERS):
        if _afterimage_ages[slot] < 0.0:
            continue
        var age: float = _afterimage_ages[slot] + dt
        # Each capture retains the lifetime of its own movement mode, even
        # if the player switches between step and boost during the fade.
        var lifetime: float = _afterimage_lifetimes[slot]
        if age >= lifetime:
            _afterimage_ages[slot] = -1.0
            continue
        _afterimage_ages[slot] = age
        var remaining: float = 1.0 - age / lifetime
        layer_opacity[slot] = _afterimage_base_alphas[slot] * remaining * remaining
        any_visible = true

    if fast_movement:
        if not _afterimage_was_moving:
            # Capture as soon as the fast movement begins.
            _afterimage_since_emit = AFTERIMAGE_INTERVAL
        else:
            _afterimage_since_emit += dt
        if _afterimage_since_emit >= AFTERIMAGE_INTERVAL:
            _emit_motion_afterimage(stepping)
            var emitted_slot: int = (_afterimage_next_slot + AFTERIMAGE_LAYERS - 1) % AFTERIMAGE_LAYERS
            layer_opacity[emitted_slot] = _afterimage_base_alphas[emitted_slot]
            any_visible = true
            # One capture at most per rendered frame (avoid stacked duplicates
            # after a temporary framerate drop).
            _afterimage_since_emit = 0.0
        _afterimage_was_moving = true
    else:
        _afterimage_was_moving = false
        _afterimage_since_emit = 0.0

    _afterimage_material.set_shader_parameter("trail_alphas", layer_opacity)
    _afterimage_material_b.set_shader_parameter("trail_alphas", layer_opacity)
    if any_visible != _afterimage_pool_visible:
        _afterimage_pool_visible = any_visible
        for ghosts in _afterimage_meshes:
            ghosts.multimesh.visible_instance_count = AFTERIMAGE_LAYERS if any_visible else 0

# v315: one launch-position pose snapshot that fades exactly with the
# 0.05s static nozzle burst. Later STEP snapshots use the normal 0.22s pool.
func capture_step_launch_afterimage(lifetime: float) -> void:
    if _afterimage_root == null or _afterimage_meshes.is_empty() or training_ko_active:
        return
    _emit_motion_afterimage(true)
    var launch_slot: int = (_afterimage_next_slot + AFTERIMAGE_LAYERS - 1) % AFTERIMAGE_LAYERS
    _afterimage_lifetimes[launch_slot] = maxf(0.001, lifetime)
    _afterimage_since_emit = 0.0
    _afterimage_was_moving = true


func spawn_step_launch_flare(world_travel: Vector3, lifetime: float) -> void:
    if equipment_handler != null:
        equipment_handler.call("spawn_step_launch_flare", world_travel, lifetime)


func _emit_motion_afterimage(stepping: bool) -> void:
    var slot: int = _afterimage_next_slot
    _afterimage_next_slot = (slot + 1) % AFTERIMAGE_LAYERS
    _afterimage_ages[slot] = 0.0
    _afterimage_base_alphas[slot] = AFTERIMAGE_STEP_ALPHA if stepping else AFTERIMAGE_BOOST_ALPHA
    _afterimage_lifetimes[slot] = AFTERIMAGE_STEP_LIFETIME if stepping else AFTERIMAGE_BOOST_LIFETIME
    var to_local: Transform3D = _afterimage_root.global_transform.affine_inverse()
    var local_center: Vector3 = _afterimage_root.to_local(global_position)
    var bounds := AABB(local_center - Vector3(6.0, 6.0, 6.0), Vector3(12.0, 12.0, 12.0))
    for i in range(_foreground_parts.size()):
        var source: MeshInstance3D = _foreground_parts[i]
        var ghosts: MultiMeshInstance3D = _afterimage_meshes[i]
        # Capture the full animated transform of every limb in WORLD space;
        # it remains untouched throughout this snapshot's lifetime.
        ghosts.multimesh.set_instance_transform(slot, to_local * source.global_transform)
        ghosts.multimesh.custom_aabb = bounds

func _exit_tree() -> void:
    if is_instance_valid(_afterimage_root):
        _afterimage_root.queue_free()

func _make_mesh(element: Dictionary) -> MeshInstance3D:
    var vertex_map: Dictionary = element.get("vertices", {})
    var faces: Dictionary = element.get("faces", {})
    if vertex_map.is_empty() or faces.is_empty():
        return null
    var winding: Dictionary = FACE_CULLING.inspect_element(element)
    var reverse_faces: Dictionary = winding["reverse_faces"]
    var safe_closed: bool = bool(winding["cull_back"])

    var tool := SurfaceTool.new()
    tool.begin(Mesh.PRIMITIVE_TRIANGLES)
    var triangle_count: int = 0
    var capture_faces: bool = bool(get_meta("texture_studio_capture_faces",false))
    var authored_faces := PackedInt32Array()
    var polygon_index: int = 0
    var is_sword_fx: bool = str(element.get("name", "")) == "Swordeffect"
    for face_id in faces.keys():
        polygon_index += 1
        var face: Dictionary = faces[face_id]
        # Blockbench free-model UVs are keyed per-face/per-vertex. Preserve
        # their correspondence when changing polygon winding for Godot.
        var points: Array[Vector3] = []
        var face_uvs: Array[Vector2] = []
        var uv_lookup: Dictionary = face.get("uv", {})
        for key in face.get("vertices", []):
            if vertex_map.has(key):
                points.append(_to_v3(vertex_map[key]) * UNIT)
                var coords: Array = uv_lookup.get(key, [0.0, 0.0])
                # The effect's UV is a self-contained 16 x 16 square,
                # not the character's 96 x 32 palette atlas.
                if is_sword_fx:
                    face_uvs.append(Vector2(float(coords[0]) / 16.0, float(coords[1]) / 16.0))
                else:
                    face_uvs.append(Vector2(float(coords[0]) / 96.0, float(coords[1]) / 32.0))
        if points.size() < 3:
            continue
        var facing: Vector3 = (points[1] - points[0]).cross(points[2] - points[0])
        if facing.length_squared() < 0.000000001:
            continue
        # Topology-wide winding correction; never flip a concave face solely
        # because its center is inward relative to a global centroid.
        if bool(reverse_faces.get(face_id, false)):
            points.reverse()
            face_uvs.reverse()
        # Each Blockbench-authored polygon (often one quad) must retain ONE
        # flat face normal across its triangulation. Otherwise non-planar quads
        # acquire artificial dark diagonals under polygon-step shading.
        # Do not smooth distinct authored faces or move any geometry/UVs.
        var authored_normal: Vector3 = Vector3.ZERO
        for i in range(1, points.size() - 1):
            authored_normal += (points[i] - points[0]).cross(
                points[i + 1] - points[0])
        if authored_normal.length_squared() < 0.000000001:
            # Nearly twisted/opposing triangles: preserve the authored
            # polygon rather than dropping it from the mesh entirely.
            authored_normal = facing
        authored_normal = authored_normal.normalized()
        for i in range(1, points.size() - 1):
            var p0: Vector3 = points[0]
            var p1: Vector3 = points[i]
            var p2: Vector3 = points[i + 1]
            if (p1 - p0).cross(p2 - p0).length_squared() < 0.000000001:
                continue
            for index in [0, i, i + 1]:
                tool.set_normal(authored_normal)
                tool.set_uv(face_uvs[index])
                tool.add_vertex(points[index])
            triangle_count += 1
            if capture_faces:
                authored_faces.append(polygon_index)
    if triangle_count == 0:
        return null

    var result := MeshInstance3D.new()
    result.mesh = tool.commit()
    if capture_faces:
        result.set_meta("texture_studio_authored_faces",authored_faces)
    var material := StandardMaterial3D.new()
    # All six authored orientations are colored in the Blockbench PNG.
    # Use unshaded to avoid lighting undoing the baked upper/side/lower values.
    material.albedo_color = Color.WHITE
    material.albedo_texture = SERA_TEXTURE
    material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
    material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    material.metallic = 0.0
    material.roughness = 1.0
    # Open/ambiguous geometry stays two-sided. Canonical positive-volume
    # Blockbench faces are outward by their mathematical normal but have the
    # opposite winding from Godot's clockwise SurfaceTool front-face rule.
    # CULL_FRONT hides the actual inward faces, preserving outer armor colors.
    material.cull_mode = (BaseMaterial3D.CULL_FRONT if safe_closed else
        BaseMaterial3D.CULL_DISABLED)
    result.set_meta("sera_single_sided", safe_closed)
    result.material_override = material
    if not is_sword_fx:
        if _foreground_mat == null:
            _foreground_mat = ShaderMaterial.new()
            _foreground_mat.shader = SERA_FOREGROUND_SHADER
            _foreground_mat.render_priority = RENDER_ORDER.CHARACTER_FOREGROUND
            _foreground_mat.set_shader_parameter("sera_palette", SERA_TEXTURE)
        _foreground_parts.append(result)
    # v36: Sera already uses an unshaded authored palette; do not cast
    # dynamic shadows on the ground. The separate circular floor mark replaces them.
    result.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    return result

func _merge_authored_side_kick_clips() -> void:
    if not FileAccess.file_exists(KICK_AUTHORING_SOURCE):
        return
    var raw: Variant = JSON.parse_string(
        FileAccess.get_file_as_string(KICK_AUTHORING_SOURCE))
    if not (raw is Dictionary):
        return
    var kick_clips: Array = []
    for candidate in raw.get("animations", []):
        if not (candidate is Dictionary):
            continue
        var name: String = str(candidate.get("name", ""))
        var lower: String = name.to_lower()
        if not (lower.contains("kick") or lower.contains("キック") or lower.contains("蹴")):
            continue
        if animations.has(name):
            continue  # Integrated runtime source wins; never overwrite old clips.
        kick_clips.append(candidate)
    if not kick_clips.is_empty():
        _build_animations({"animations": kick_clips})


func _build_animations(data: Dictionary) -> void:
    for raw_clip in data.get("animations", []):
        var clip_name: String = str(raw_clip.get("name", ""))
        var tracks: Dictionary = {}
        var last_key_time: float = 0.0
        var raw_animators: Dictionary = raw_clip.get("animators", {})
        for uid_variant in raw_animators.keys():
            var uid: String = str(uid_variant)
            if not bones.has(uid):
                continue
            var animator: Dictionary = raw_animators[uid_variant]
            var channels: Dictionary = {"rotation": [], "position": [], "scale": []}
            for frame_value in animator.get("keyframes", []):
                var frame: Dictionary = frame_value
                var channel: String = str(frame.get("channel", ""))
                if channel != "rotation" and channel != "position" and channel != "scale":
                    continue
                var points: Array = frame.get("data_points", [])
                if points.is_empty():
                    continue
                var raw_point: Dictionary = points[0]
                var point := Vector3(
                    float(raw_point.get("x", 0)),
                    float(raw_point.get("y", 0)),
                    float(raw_point.get("z", 0))
                )
                var key_time: float = float(frame.get("time", 0))
                last_key_time = maxf(last_key_time, key_time)
                channels[channel].append({"time": key_time, "value": point})
            for channel in ["rotation", "position", "scale"]:
                var channel_frames: Array = channels[channel]
                channel_frames.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["time"] < b["time"])
                if channel == "rotation":
                    for frame in channel_frames:
                        frame["quaternion"] = _blockbench_rotation(frame["value"])
                channels[channel] = channel_frames
            tracks[uid] = channels
        animations[clip_name] = {
            "length": float(raw_clip.get("length", 1.0)),
            "looped": str(raw_clip.get("loop", "loop")) != "once",
            "last_key_time": last_key_time,
            "tracks": tracks
        }

# v293: Read the new user-authored second slash from the latest Blockbench
# working model. This imports ONLY the animation and does not replace the A
# rig, equipment geometry, other clips, or the generated embedded source.
# Both Katana1 and Katana2 come from the same authored weapon file.
# The Standard base's Katana1 track is only a backward-compatible fallback.
func _merge_authored_katana_second_clip() -> void:
    var source: String = ""
    if FileAccess.file_exists(KATANA_SECOND_AUTHORING_SOURCE):
        source = FileAccess.get_file_as_string(KATANA_SECOND_AUTHORING_SOURCE)
    if source.is_empty():
        source = KATANA_EMBEDDED.get_json()
    var parsed: Variant = JSON.parse_string(source)
    if not (parsed is Dictionary):
        push_warning("Katana animation source invalid; keeping compatibility fallback")
        return
    var imported_second: bool = false
    for candidate in parsed.get("animations", []):
        if not (candidate is Dictionary):
            continue
        var authored: Dictionary = candidate
        var name: String = str(authored.get("name", ""))
        if name != KATANA_CLIP and name != KATANA_SECOND_CLIP:
            continue
        var raw_animators: Dictionary = authored.get("animators", {})
        var keyed_tracks: int = 0
        for raw_uid in raw_animators.keys():
            if not bones.has(str(raw_uid)):
                continue
            var animator: Variant = raw_animators[raw_uid]
            if animator is Dictionary and not (animator as Dictionary).get("keyframes", []).is_empty():
                keyed_tracks += 1
        if keyed_tracks == 0:
            push_warning("Katana animation joints do not match: " + name)
            continue
        _build_animations({"animations": [authored]})
        if name == KATANA_SECOND_CLIP:
            imported_second = true
    if not imported_second:
        push_warning("Katana2 authored clip unavailable; using compatibility fallback")

# v290 fallback: when no user-authored Katana2 can load, derive a playable
# second clip from first slash without mutating any original keyframes.
# Derive an ACTUAL second clip from Melee_katana's seven keyed combat poses,
# reversing the twist of the torso and sword arm while retaining the 24fps
# timing, weapon pivots, untouched source JSON and real blade AABB.
# This is a distinct animation dictionary; repeated tap never gets swallowed
# by _switch_clip's wanted==current_clip guard.
func _build_katana_second_strike() -> void:
    if animations.has(KATANA_SECOND_CLIP) or not animations.has(KATANA_CLIP):
        return
    var second: Dictionary = (animations[KATANA_CLIP] as Dictionary).duplicate(true)
    var tracks: Dictionary = second["tracks"]
    var reverse_twist: Array[String] = [
        "Waist", "Torso", "Chest", "Shoulder_R", "UpperArm_R",
        "Forearm_R", "Hand_R", "Katana_r_nukimi"
    ]
    for raw_uid in tracks.keys():
        var uid: String = str(raw_uid)
        if not bones.has(uid) or not reverse_twist.has(str((bones[uid] as Node3D).name)):
            continue
        var channels: Dictionary = tracks[uid]
        for keyframe in channels.get("rotation", []):
            var original: Vector3 = keyframe["value"]
            # Reverse horizontal slash twist, preserving original authored
            # pitch, roll and the swing-through / blade contact times.
            var opposite: Vector3 = Vector3(original.x, -original.y, original.z)
            keyframe["value"] = opposite
            keyframe["quaternion"] = _blockbench_rotation(opposite)
    second["looped"] = false
    animations[KATANA_SECOND_CLIP] = second


func _switch_clip(wanted: String, fade_seconds: float) -> void:
    if wanted == current_clip or not animations.has(wanted):
        return
    if wanted != JUMP_CLIP:
        wait_to_run_landing_active = false
    # Cache the prior rendered pose for the EXIT blend only; WAIT->landing
    # bypasses this blend to display the very first landing key immediately.
    # Capture BOOST -> RUN intent BEFORE changing current_clip. If a new
    # BOOST starts during the fade, _switch_clip resets this flag immediately.
    boost_to_run_crossfade = (current_clip == BOOST_CLIP and wanted == RUN_CLIP)
    # Capture the actual displayed pose to avoid popping at state transitions.
    prior_rotations.clear()
    prior_offsets.clear()
    prior_scales.clear()
    var r24_active: bool = equipment_handler != null
    for uid in bones.keys():
        var pivot: Node3D = bones[uid]
        prior_rotations[uid] = pivot.quaternion
        prior_scales[uid] = pivot.scale
        var source_position: Vector3 = pivot.position
        if r24_active:
            source_position = equipment_handler.call("r24_source_position", pivot)
            prior_rotations[uid] = equipment_handler.call("attachment_source_rotation",pivot)
            prior_scales[uid] = equipment_handler.call("attachment_source_scale",pivot)
        prior_offsets[uid] = source_position - bind_positions[uid]
    if v107 != null and wanted not in RUN_CLIPS and wanted != WAIT_CLIP:
        # Rebase the outgoing displayed root into the physical actor frame.
        var visual_yaw := Quaternion(Vector3.UP, rotation.y)
        if prior_rotations.has(RUN_ROOT_BONE_UUID):
            prior_rotations[RUN_ROOT_BONE_UUID] = (visual_yaw * (prior_rotations[RUN_ROOT_BONE_UUID] as Quaternion)).normalized()
            prior_offsets[RUN_ROOT_BONE_UUID] = visual_yaw * (prior_offsets[RUN_ROOT_BONE_UUID] as Vector3)
        cancel_v107_locomotion()
    if equipment_handler != null and wanted in RUN_CLIPS and current_clip not in RUN_CLIPS and current_clip != WAIT_CLIP:
        equipment_handler.call("reset_bird_run_grounding")
    attack_windup_active = false
    current_clip = wanted
    # Reset RUN's cached travel heading at the transition, not later in
    # _process(): a complete melee can begin/end between render frames.
    # Without this, the first RUN after a strike inherits its old bearing.
    if wanted not in RUN_CLIPS:
        run_motion_initialized = false
        run_turn_previous_direction = Vector2.ZERO
        run_turn_lean_degrees = 0.0
    clip_time = 0.0
    blending_for = 0.0
    blend_duration = fade_seconds

func start_guard() -> void:
    if not loading_ok or guard_playback or combat_playback or step_playback or jump_playback or damage_playback:
        return
    guard_playback = true
    _switch_clip(GUARD_CLIP, equipment_guard_transition / equipment_guard_speed)

func finish_guard() -> void:
    if not guard_playback:
        return
    guard_playback = false
    _switch_clip(WAIT_CLIP, 0.11)

func trigger_guard_reaction() -> void:
    if not loading_ok or not guard_playback:
        return
    _switch_clip(GUARD_REACTION_CLIP, 0.045)
    # If two impacts arrive during the same reaction, restart its authored
    # sequence instead of ignoring the second contact.
    clip_time = 0.0

func guard_reaction_playing() -> bool:
    return guard_playback and current_clip == GUARD_REACTION_CLIP

# Input is target-relative (X right, Y toward target); never rotate the
# actual movement vector, touch input, step direction or player collision.
func _run_forward_sector_center(direction: Vector2) -> float:
    var favored_side: bool = (
        (direction.x < 0.0 and not run_left_handed)
        or (direction.x > 0.0 and run_left_handed))
    return RUN_MODE_BASE_CENTER_DEGREES + (
        RUN_PREFERRED_SIDE_EXTRA_DEGREES if favored_side else 0.0)

func _run_input_angle_degrees(direction: Vector2) -> float:
    return absf(rad_to_deg(atan2(direction.x, direction.y)))

func set_run_left_handed(enabled: bool) -> void:
    if run_left_handed == enabled:
        return
    run_left_handed = enabled
    if run_motion_initialized:
        # Explicit preset changes should update the active gait immediately,
        # but existing crossfade / root yaw limits still smooth the visual pose.
        run_retreat_mode = (_run_input_angle_degrees(run_direction_smoothed)
            > _run_forward_sector_center(run_direction_smoothed))

func _set_run_motion_direction(local_direction: Vector2) -> void:
    if local_direction.length_squared() < 0.000001:
        return
    var direction: Vector2 = local_direction.normalized()
    if not run_motion_initialized or current_clip not in RUN_CLIPS:
        run_motion_initialized = true
        run_direction_target = direction
        run_direction_smoothed = direction
        run_turn_sign = 1.0
        run_retreat_mode = (_run_input_angle_degrees(direction)
            > _run_forward_sector_center(direction))
        run_retreat_turn_sign = 1.0 if direction.x >= 0.0 else -1.0
        run_retreat_blend = 1.0 if run_retreat_mode else 0.0
        run_facing_yaw = _run_yaw_for_direction(direction, run_retreat_blend)
        run_upper_yaw_offsets = _run_joint_yaw_targets()
        run_turn_previous_direction = _run_heading_from_weights()
        run_turn_lean_degrees = 0.0
        return
    # Never update the RUN/retreat clip from raw target direction: it must
    # transition with the SAME smoothed heading as the model's Waist yaw.
    run_direction_target = direction

func _update_run_retreat_mode(direction: Vector2) -> void:
    var angle: float = _run_input_angle_degrees(direction)
    var edge_center: float = _run_forward_sector_center(direction)
    # Keep the original retreat turn hemisphere while the mixed gait is
    # transitioning. Raw x sign at center-back otherwise flips the Waist.
    if not run_retreat_mode and run_retreat_blend < 0.05 and absf(direction.x) > 0.02:
        run_retreat_turn_sign = 1.0 if direction.x >= 0.0 else -1.0
    # Preserve ±5° hysteresis and handedness bias, but use visual heading.
    if run_retreat_mode:
        if angle < edge_center - RUN_MODE_HYSTERESIS_DEGREES:
            run_retreat_mode = false
    elif angle > edge_center + RUN_MODE_HYSTERESIS_DEGREES:
        run_retreat_mode = true

func _run_yaw_for_direction(direction: Vector2, retreat_weight: float) -> float:
    # As gait changes to backpedal, rotate the Waist continuously instead of
    # jumping 180° when the RUN/retreat mode first changes.
    var travel_angle: float = atan2(direction.x, direction.y)
    # Right-back rotates toward the right; left-back toward the left.
    # One unconditional -PI sends right-back through the long rotation arc.
    var travel_yaw: float = wrapf(
        -travel_angle + PI * retreat_weight * run_retreat_turn_sign, -PI, PI)
    # Preserve the actual travel yaw (up to the front/back gait sector).
    # Facing the boss is handled by CharacterBody3D and upper-body joints,
    # not by suppressing 90-degree sideways RUN at the Waist.
    return travel_yaw

# A normalized angle blend never shrinks a 180° reversal through Vector2.ZERO.
# The last turn sign resolves noisy input on opposite sides of ±180°.
func _smooth_visual_direction(current: Vector2, target: Vector2,
        delta: float, response_seconds: float, last_turn_sign: float) -> Dictionary:
    var angle_now: float = atan2(current.x, current.y)
    var angle_goal: float = atan2(target.x, target.y)
    var angle_delta: float = wrapf(angle_goal - angle_now, -PI, PI)
    var updated_sign: float = last_turn_sign
    if absf(absf(angle_delta) - PI) < deg_to_rad(VISUAL_OPPOSITE_TURN_BAND_DEGREES):
        angle_delta = absf(angle_delta) * updated_sign
    elif absf(angle_delta) > 0.0001:
        updated_sign = 1.0 if angle_delta > 0.0 else -1.0
    var new_angle: float = angle_now
    if absf(angle_delta) > deg_to_rad(VISUAL_TURN_DEADBAND_DEGREES):
        var alpha: float = 1.0 - exp(-maxf(delta, 0.0) / response_seconds)
        new_angle += angle_delta * alpha
    return {"heading": Vector2(sin(new_angle), cos(new_angle)),
        "turn_sign": updated_sign}

func get_run_dominant_clip() -> String:
    if _bird_r71_selected():
        return "R71_BIRD_C" if bird_r71_sampled else "R71_BIRD_C_NOT_SAMPLED"
    return RUN_BACK_CLIP if run_retreat_mode else RUN_CLIP

# Four authored BOOST poses are static Blockbench keyframes. Blend the two
# neighboring cardinal poses in target-relative travel space; leave RUN's
# forward/retreat gait and body tracking completely separate.
func _set_boost_motion_direction(local_direction: Vector2) -> void:
    if local_direction.length_squared() < 0.000001:
        return
    var direction: Vector2 = local_direction.normalized()
    if not boost_direction_initialized or current_clip != BOOST_CLIP:
        boost_direction_initialized = true
        boost_direction_smoothed = direction
        boost_turn_sign = 1.0
    boost_direction_target = direction

func get_boost_dominant_clip() -> String:
    if absf(boost_direction_smoothed.x) > absf(boost_direction_smoothed.y):
        return BOOST_RIGHT_CLIP if boost_direction_smoothed.x >= 0.0 else BOOST_LEFT_CLIP
    return BOOST_CLIP if boost_direction_smoothed.y >= 0.0 else BOOST_BACK_CLIP

func _sample_boost_pose(clip_name: String, uid: String) -> Dictionary:
    var source_tracks: Dictionary = animations[clip_name]["tracks"]
    var bone_tracks: Dictionary = source_tracks.get(uid, {})
    var rotations: Array = bone_tracks.get("rotation", [])
    var positions: Array = bone_tracks.get("position", [])
    var scales: Array = bone_tracks.get("scale", [])
    return {
        "rotation": _rotation_at(rotations, 0.0) if not rotations.is_empty() else bind_rotations[uid],
        "position": _value_at(positions, 0.0) * UNIT,
        "scale": _value_at(scales, 0.0) if not scales.is_empty() else Vector3.ONE
    }

func _blended_boost_pose(uid: String) -> Dictionary:
    var direction: Vector2 = boost_direction_smoothed
    if direction.length_squared() < 0.000001:
        direction = Vector2(0.0, 1.0)
    var fore_aft: String = BOOST_CLIP if direction.y >= 0.0 else BOOST_BACK_CLIP
    var lateral: String = BOOST_RIGHT_CLIP if direction.x >= 0.0 else BOOST_LEFT_CLIP
    # 0=forward/back, 1=right/left; exact authored cardinal poses at endpoints.
    var lateral_weight: float = atan2(absf(direction.x), absf(direction.y)) / (PI * 0.5)
    var fore_aft_pose: Dictionary = _sample_boost_pose(fore_aft, uid)
    var lateral_pose: Dictionary = _sample_boost_pose(lateral, uid)
    var fore_aft_rotation: Quaternion = fore_aft_pose["rotation"]
    var lateral_rotation: Quaternion = lateral_pose["rotation"]
    var fore_aft_position: Vector3 = fore_aft_pose["position"]
    var lateral_position: Vector3 = lateral_pose["position"]
    var fore_aft_scale: Vector3 = fore_aft_pose["scale"]
    var lateral_scale: Vector3 = lateral_pose["scale"]
    return {
        "rotation": fore_aft_rotation.slerp(lateral_rotation, lateral_weight).normalized(),
        "position": fore_aft_position.lerp(lateral_position, lateral_weight),
        "scale": fore_aft_scale.lerp(lateral_scale, lateral_weight)
    }

# Only the gameplay rig opts in. Keep exhibition, bird C and heavy SLIDE unchanged.
func enable_v107_locomotion() -> void:
    v107 = V107Motion.new()
    v107.enabled = v107.valid()
    v107_floor_y = position.y
    _ensure_bird_r71()

func _v107_allowed() -> bool:
    return v107 != null and v107.enabled and loading_ok and equipment_handler != null \
        and str(equipment_handler.call("current_for", "legs")) != "C" \
        and not heavy_slide_run_enabled and not training_ko_active \
        and not combat_playback and not step_playback and not jump_playback \
        and not damage_playback and not guard_playback

func _v107_run() -> bool:
    return _v107_allowed() and current_clip in RUN_CLIPS

func set_run_gait_speed(speed: float) -> void:
    native_run_speed = maxf(0.0, speed)
    run_gait_target = RunSpeedPolicy.ratio_for(speed)

func _adaptive_run_active() -> bool:
    return v107 != null and current_clip in RUN_CLIPS and not heavy_slide_run_enabled \
        and not combat_playback and not step_playback and not jump_playback \
        and not damage_playback and not guard_playback and not combat_paused \
        and (not _v107_run() or v107.transition == 0)

func _apply_adaptive_run_pose() -> void:
    if _bird_r71_selected() or not _adaptive_run_active() or not run_motion_initialized:
        return
    # Fade the correction in with the existing clip blend; exact identity at nominal speed.
    var weight: float = clampf(blending_for / maxf(blend_duration, 0.00001), 0.0, 1.0)
    var stride_delta: float = (RunSpeedPolicy.stride(run_gait_ratio) - 1.0) * weight
    var speed_delta: float = (run_gait_ratio - 1.0) * weight
    if absf(stride_delta) < 0.001:
        return
    var local_dir := Vector3(run_direction_smoothed.x, 0.0, -run_direction_smoothed.y)
    var direction: Vector3 = global_basis * local_dir
    direction.y = 0.0
    if direction.length_squared() < 0.0001:
        return
    direction = direction.normalized()
    var waist: Node3D = bones.get(RUN_ROOT_BONE_UUID) as Node3D
    if waist == null or equipment_handler == null:
        return
    var bird: bool = str(equipment_handler.call("current_for", "legs")) == "C"
    var chain: Array[Node3D] = []
    if bird:
        if bird_bone_ids.size() != 6:
            return
        for uid in bird_bone_ids:
            chain.append(bones.get(uid) as Node3D)
    else:
        chain = v107._chains(self)
    if chain.size() != 6:
        return
    for joint in chain:
        if not is_instance_valid(joint):
            return
    # Store authored ankle goals before adding pelvis lean/bob. Only travel-axis
    # excursion changes; lateral spacing, sole rotation and vertical ankle path stay.
    var goals: Array[Transform3D] = []
    for side in range(2):
        var hip: Node3D = chain[side * 3]
        var foot: Node3D = chain[side * 3 + 2]
        var goal: Transform3D = foot.global_transform
        var along: float = (goal.origin - hip.global_position).dot(direction)
        goal.origin += direction * clampf(along * stride_delta, -0.22, 0.22)
        goals.append(goal)
    # Small visual-only pelvis response; preserve authored support/flight timing.
    var idle: Dictionary = _sample_step_clip_pose(WAIT_CLIP, RUN_ROOT_BONE_UUID, 0.0)
    var idle_offset: Vector3 = idle["position"]
    var bind: Vector3 = bind_positions[RUN_ROOT_BONE_UUID]
    var bob: float = waist.position.y - bind.y - idle_offset.y
    waist.position.y += clampf(bob * speed_delta * (0.22 if bird else 0.14), -0.025, 0.025)
    var axis: Vector3 = Vector3.UP.cross(direction).normalized()
    waist.global_basis = Basis(Quaternion(axis, deg_to_rad(speed_delta * (5.0 if bird else 3.0)))) * waist.global_basis
    # Existing rigid two-link solver clamps unreachable goals, retains knee plane
    # and ankle orientation, and never stretches the bone/mesh.
    for side in range(2):
        v107._solve(chain[side * 3], chain[side * 3 + 1], chain[side * 3 + 2], goals[side])

func _plant_r176_support() -> void:
    var heading := fposmod(rad_to_deg(atan2(run_direction_smoothed.x, run_direction_smoothed.y)), 360.0)
    if heading <= 229.0 or heading >= 270.0 or v107.transition != 0 or combat_paused \
            or blending_for < blend_duration or v107.speed_ratio < 0.80:
        v107.run176.release()
        return
    for chain in _leg_hinge_constraints:
        if bool(chain[6]):
            continue
        var hip: Node3D = chain[0]
        var knee: Node3D = chain[1]
        var foot: Node3D = chain[5]
        if not is_instance_valid(foot):
            continue
        var side := 0 if foot.name == &"Foot_L" else 1
        var goal := v107.run176.anchor(side, heading, clip_time, foot.global_transform)
        if goal.is_equal_approx(foot.global_transform):
            continue
        # Keep the current knee branch and shoe attitude. The native hinge
        # solver bounds reach, without changing bone lengths or actor travel.
        var thigh_bind: Quaternion = chain[2]
        var knee_bind: Quaternion = chain[3]
        _fit_hinge_ankle_goal(chain, goal, (thigh_bind.inverse()*hip.quaternion).normalized(),
            (knee_bind.inverse()*knee.quaternion).normalized())
        foot.global_basis = goal.basis

func _apply_native_r71_ankle_correction() -> void:
    # Port the low-speed R71 ankle heading rule and rear spacing as bounded
    # corrections on the live Standard skeleton, not a preview pose bank.
    # Do not touch A's native transition solver, C's authored clip, or B/D.
    if v107 == null or not _v107_run() or v107.transition != 0 or v107.turn_stage != 0 \
            or combat_paused or not run_motion_initialized or equipment_handler == null \
            or not ModularArmor.uses_standard_legs(str(equipment_handler.call("current_for", "legs"))):
        return
    var blend: float = clampf(blending_for/maxf(blend_duration,0.00001),0.0,1.0)
    var slow: float = (1.0-smoothstep(1.0,4.0625,native_run_speed_smoothed))*blend*native_correction_gain
    var angle: float = absf(rad_to_deg(atan2(run_direction_smoothed.x,run_direction_smoothed.y)))
    # Rear spacing is already fitted per shoe in R17.6. Keep the
    # independent low-speed clearance correction for partial input.
    var rear: float = 0.0 if v107.run176.active else smoothstep(115.0,155.0,angle)*blend*native_correction_gain
    if slow < 0.0001 and rear < 0.0001 and _native_correction_idle():
        return
    var chain: Array[Node3D] = v107._chains(self)
    if chain.size() != 6:
        return
    var heights: Dictionary = equipment_handler.call("get_active_foot_heights")
    if not heights.has("L") or not heights.has("R"):
        return
    var ground: float = minf(float(heights["L"]),float(heights["R"]))
    if is_nan(ground) or is_inf(ground):
        return
    var frame: Basis = global_basis.orthonormalized()
    var waist: Node3D = bones.get(RUN_ROOT_BONE_UUID) as Node3D
    if waist == null:
        return
    var right: Vector3 = frame.x
    right.y = 0.0
    if right.length_squared() < 0.000001:
        return
    right = right.normalized()
    var goals: Array[Transform3D] = []
    var original_bases: Array[Basis] = []
    for side in range(2):
        var foot: Node3D = chain[side*3+2]
        var goal: Transform3D = foot.global_transform
        var local_basis: Basis = frame.inverse()*goal.basis.orthonormalized()
        # R71: the transverse axis remains bounded even if the forward
        # foot axis becomes vertical. Avoid atan2 on a vanishing projection.
        var side_sign: float = -1.0 if side == 0 else 1.0
        var yaw: float = clampf(asin(clampf(-local_basis.x.z,-0.65,0.65))*0.72 \
            +side_sign*deg_to_rad(3.0),-deg_to_rad(32.0),deg_to_rad(32.0))
        var flat: Basis = frame*Basis(Vector3.UP,yaw)
        goal.basis = Basis(goal.basis.get_rotation_quaternion().slerp(
            flat.get_rotation_quaternion(),slow).normalized())
        original_bases.append(foot.global_basis)
        if slow >= 0.0001:
            foot.global_basis = goal.basis
        goals.append(goal)
    # Measure actual equipped soles after the rotation. Preserve the lower
    # sole and damp only airborne excursion; never move mesh children.
    var rotated: Dictionary = heights
    if slow >= 0.0001:
        rotated = equipment_handler.call("get_active_foot_heights")
        for side in range(2):
            chain[side*3+2].global_basis = original_bases[side]
    if not rotated.has("L") or not rotated.has("R"):
        return
    for side in range(2):
        var key: String = "L" if side == 0 else "R"
        var goal: Transform3D = goals[side]
        var gap: float = maxf(0.0,float(heights[key])-ground)
        var low_gap: float = 0.009*(1.0-exp(-gap/0.009))
        var target_y: float = ground+lerpf(gap,low_gap,slow)
        goal.origin.y += clampf(target_y-float(rotated[key]),-0.045,0.045)
        # Rear-only, reduce overly wide stance without crossing the feet.
        # Limit the per-pose displacement to 3 cm per side.
        var lateral: float = (goal.origin-waist.global_position).dot(right)
        var rail: float = -0.165 if side == 0 else 0.165
        if lateral*rail > 0.0 and absf(lateral) > absf(rail):
            goal.origin += right*clampf(rail-lateral,-0.03,0.03)*rear
        goals[side] = goal
    for side in range(2):
        _solve_native_correction(side,chain[side*3+2],goals[side])
    # The existing native hinge projection and attachment correction follow.

# R51 lateral support/recovery timing on the real C skeleton. Preserve the
# native upper body, hip joints, authored forward/back clips and root position.
func _apply_native_r51_bird_lateral() -> void:
    if _bird_r71_selected() or v107 == null or equipment_handler == null or current_clip not in RUN_CLIPS \
            or not run_motion_initialized or heavy_slide_run_enabled or combat_paused \
            or combat_playback or step_playback or jump_playback or damage_playback \
            or guard_playback or training_ko_active \
            or str(equipment_handler.call("current_for","legs")) != "C" \
            or bird_bone_ids.size() != 6:
        return
    var heading_local: Vector2 = run_direction_smoothed.normalized()
    var lateral: float = smoothstep(0.62,0.98,absf(heading_local.x))
    var weight: float = lateral*smoothstep(0.0,0.55,native_run_speed_smoothed) \
        *clampf(blending_for/maxf(blend_duration,0.00001),0.0,1.0)*native_correction_gain
    if weight < 0.0001 and _native_correction_idle():
        return
    var direction: Vector3 = global_basis*Vector3(heading_local.x,0.0,-heading_local.y)
    direction.y = 0.0
    if direction.length_squared() < 0.000001:
        return
    direction = direction.normalized()
    var chain: Array[Node3D] = []
    for uid in bird_bone_ids:
        var joint: Node3D = bones.get(uid) as Node3D
        if not is_instance_valid(joint):
            return
        chain.append(joint)
    var heights: Dictionary = equipment_handler.call("get_active_foot_heights")
    if not heights.has("L") or not heights.has("R"):
        return
    var ground: float = minf(float(heights["L"]),float(heights["R"]))
    if is_nan(ground) or is_inf(ground):
        return
    var cycle: float = maxf(float(animations[current_clip].get("length",1.0)),0.001)
    var phase: float = fposmod(clip_time,cycle)/cycle
    var stance: float = 0.205
    var travel: float = clampf(0.49*RunSpeedPolicy.stride(run_gait_ratio),0.33,0.54)
    var half: float = fposmod(phase*2.0,1.0)
    var flight: float = pow(sin(PI*(half-0.41)/0.59),2.0) if half > 0.41 else 0.0
    for side in range(2):
        var hip: Node3D = chain[side*3]
        var foot: Node3D = chain[side*3+2]
        var goal: Transform3D = foot.global_transform
        var p: float = fposmod(phase+0.5*side,1.0)
        var role: float = (-1.0 if side == 0 else 1.0)*signf(heading_local.x)
        var front: float = 0.23+0.15*role
        var rear: float = front-travel
        var reach: float
        var lift: float
        if p < stance:
            reach = lerpf(front,rear,smoothstep(0.0,1.0,p/stance))
            lift = 0.002
        else:
            var u: float = (p-stance)/(1.0-stance)
            reach = lerpf(rear,front,smoothstep(0.0,1.0,u))
            lift = 0.002+0.253*pow(maxf(0.0,sin(PI*u)),2.0)
        lift = maxf(lift,0.175*flight)
        var key: String = "L" if side == 0 else "R"
        var gap: float = maxf(0.0,float(heights[key])-ground)
        var along: float = (goal.origin-hip.global_position).dot(direction)
        # Bounded delta, not a replacement ankle transform: keep C's
        # actual equipment geometry and knee branch. Native hinge follows.
        goal.origin += direction*clampf(reach-along,-0.10,0.10)*weight
        goal.origin.y += clampf(lift-gap,-0.08,0.08)*weight
        _solve_native_correction(side,foot,goal)

# R46: use the equipment's current forward speed, not the portal's
# absolute preview speed. Apply only to bird C's ordinary locomotion.
func v107_move_velocity(wanted: Vector3, maximum: float, delta: float, boost_pose: bool) -> Vector3:
    _ensure_bird_r71()
    if v107 != null and equipment_handler != null and not boost_pose \
            and not heavy_slide_run_enabled and str(equipment_handler.call("current_for","legs")) == "C" \
            and not combat_playback and not step_playback and not jump_playback \
            and not damage_playback and not guard_playback and not training_ko_active \
            and wanted.length_squared() > 0.0001:
        var wearer: Node3D = get_parent() as Node3D
        if wearer != null:
            var local_move: Vector3 = wearer.global_basis.orthonormalized().inverse() * wanted
            var angle: float = atan2(local_move.x,-local_move.z)
            if bird_r71 != null:
                bird_r71_max = maxf(0.001,maximum)
                wanted *= float(bird_r71.call("direction_factor",angle))
            else:
                wanted *= 1.0-0.15*pow(sin(angle),4.0)
    if _bird_dynamic_allowed() and not boost_pose:
        v107.cancel()
        bird_r71_max = maxf(0.001,maximum)
        bird_transitions.sample_ratio = bird_r71_ratio
        var travel: Vector3 = wanted if wanted.length_squared() > 0.0001 else bird_transitions.velocity
        var local_travel: Vector3 = global_basis.orthonormalized().inverse()*travel
        var travel_angle: float = atan2(local_travel.x,-local_travel.z)
        if bird_transitions.transition != 1:
            bird_transitions.action_rate = float(bird_r71.call("phase_rate",travel_angle,bird_r71_max*float(bird_r71.call("direction_factor",travel_angle)),1.0))
        bird_transitions.prepare_transition(self,wanted,current_clip in RUN_CLIPS,current_clip == WAIT_CLIP,maximum,delta)
        return bird_transitions.motion_velocity(wanted,maximum,delta)
    if not _v107_allowed() or boost_pose:
        cancel_v107_locomotion()
        return wanted
    if bird_transitions != null and bird_transitions.initialized:
        bird_transitions.cancel()
    # Select before choosing the lead foot. Reach planning, playback and
    # the exact START endpoint must read the very same equipped bank.
    v107.run176.select_legs(str(equipment_handler.call("current_for", "legs")),
        EQUIPMENT_SCRIPT.TRAINING_VISIBLE_FLOOR_Y - v107_floor_y)
    v107.prepare_transition(self, wanted, current_clip in RUN_CLIPS, current_clip == WAIT_CLIP, maximum, delta)
    return v107.motion_velocity(wanted, maximum, delta)

func v107_visual_forward(fallback: Vector3) -> Vector3:
    if _bird_dynamic_allowed() and bird_transitions.initialized:
        return Basis(Vector3.UP,bird_transitions.heading)*Vector3.FORWARD
    if _v107_allowed() and v107.initialized:
        return Basis(Vector3.UP, v107.heading) * Vector3.FORWARD
    return fallback

func cancel_v107_locomotion() -> void:
    if v107 != null:
        if v107.initialized:
            lock_head_yaw_ready = false
        v107.cancel()
    if bird_transitions != null:
        bird_transitions.cancel()
    bird_dynamic_written = false
    rotation.y = 0.0

func set_moving(moving: bool, boosting: bool = false,
        local_direction: Vector2 = Vector2(0.0, 1.0),
        boost_input_active: bool = false) -> void:
    if not loading_ok or combat_playback or step_playback or jump_playback or damage_playback or guard_playback:
        return
    _ensure_bird_r71()
    # A purely visual recovery never locks movement or any other action.
    if current_clip in COMBO_RECOVERY.CLIPS and not moving:
        locomotion_mode = "idle"
        return
    if _bird_dynamic_allowed() and not boosting:
        if bird_transitions.turn_stage != 0:
            moving = false
        elif bird_transitions.transition != 0:
            moving = true
    if _v107_allowed() and not boosting and v107.transition != 0:
        # STOP remains visually active after physical velocity reaches zero.
        # A resumed input selects START; all combat/boost paths still override.
        moving = true
    # Boosting includes the old 0.50s visual grace. Actual BOOST is passed
    # separately so reusing its pose for heavy SLIDE never enables BOOST FX.
    var sliding: bool = (moving and heavy_slide_run_enabled
        and not boost_input_active and not boosting)
    var use_boost_pose: bool = boosting or sliding
    if not moving:
        locomotion_mode = "idle"
    elif boost_input_active:
        locomotion_mode = "boost"
    elif sliding:
        locomotion_mode = "slide"
    elif boosting:
        locomotion_mode = "boost_grace"
    else:
        locomotion_mode = "run"
    if moving and use_boost_pose:
        _set_boost_motion_direction(local_direction)
    elif moving:
        _set_run_motion_direction(local_direction)
    var wanted: String = WAIT_CLIP
    if moving:
        wanted = BOOST_CLIP if use_boost_pose else RUN_CLIP
    # v162: BOOST pose stays for 0.50s (main.gd), then BOOST -> RUN uses
    # a distinct 0.20s blend. BOOST entry and BOOST -> WAIT keep 0.08s;
    # RUN <-> WAIT remains 0.16s. Heavy SLIDE uses the same static 4-way pose.
    var fade_seconds: float = BLEND_SECONDS
    if current_clip == BOOST_CLIP and wanted == RUN_CLIP:
        fade_seconds = BOOST_TO_RUN_BLEND_SECONDS
    elif wanted == BOOST_CLIP or current_clip == BOOST_CLIP:
        fade_seconds = BOOST_STATE_BLEND_SECONDS
    # One shot only when transitioning from WAIT to ordinary RUN.
    # Do not trigger for BOOST, SLIDE, movement-direction reversals or
    # an action/step resuming into RUN.
    if wait_to_run_landing_active:
        if wanted == RUN_CLIP:
            return
        wait_to_run_landing_active = false
    if current_clip == WAIT_CLIP and wanted == RUN_CLIP and not _v107_allowed() \
            and not _bird_r71_selected() \
            and not jump_playback and not combat_playback and not step_playback:
        wait_to_run_landing_elapsed = 0.0
        _switch_clip(JUMP_CLIP, 0.0)  # ENTRY: no interpolation
        wait_to_run_landing_active = true
        clip_time = JUMP_AIR_CLIP_END  # only the authored landing section
        blending_for = 1.0  # zero-duration ENTRY must weight authored pose 100%
        _apply_animation(0.0)
        equipment_handler.call("snap_grounded_sole_to_floor", true)
        return
    var was_boost_clip: bool = current_clip == BOOST_CLIP
    _switch_clip(wanted, fade_seconds)
    # Both SLIDE and BOOST use the same clip, bypassing _switch_clip's fade.
    # For a new clip, the existing WAIT/RUN crossfade already fades the pose.
    if wanted == BOOST_CLIP:
        _set_slide_blend_target(1.0 if sliding else 0.0, not was_boost_clip)
    else:
        _set_slide_blend_target(0.0, true)

func _sample_step_clip_pose(clip_name: String, uid: String, elapsed: float) -> Dictionary:
    var sample_t: float = minf(maxf(0.0, elapsed), float(animations[clip_name]["length"]))
    var tracks: Dictionary = animations[clip_name]["tracks"]
    var joint: Dictionary = tracks.get(uid, {})
    var rotations: Array = joint.get("rotation", [])
    var positions: Array = joint.get("position", [])
    var scales: Array = joint.get("scale", [])
    return {
        "rotation": _rotation_at(rotations, sample_t) if not rotations.is_empty() else bind_rotations[uid],
        "position": _value_at(positions, sample_t) * UNIT,
        "scale": _value_at(scales, sample_t) if not scales.is_empty() else Vector3.ONE
    }

func _blended_directional_step_pose(uid: String, t: float) -> Dictionary:
    # Cardinal keys are exact. Any diagonal smoothly interpolates between
    # lateral STEP_L/R and authored forward Frontstep or backward Backstep.
    var direction: Vector2 = directional_step_vector
    var fore_aft: Dictionary = _sample_step_clip_pose(STEP_FORWARD_CLIP, uid, 0.0) if direction.y < 0.0 else (
        _sample_step_clip_pose(STEP_BACK_CLIP, uid, 0.0))
    var side_clip: String = STEP_RIGHT_CLIP if direction.x >= 0.0 else STEP_LEFT_CLIP
    var lateral: Dictionary = _sample_step_clip_pose(side_clip, uid, t)
    var alpha: float = atan2(absf(direction.x), absf(direction.y)) / (PI * 0.5)
    # Ease the angular weight to zero slope at the four authored
    # cardinals so pose transitions stay continuous across quadrants.
    alpha = alpha * alpha * (3.0 - 2.0 * alpha)
    return {
        "rotation": (fore_aft["rotation"] as Quaternion).slerp(lateral["rotation"], alpha).normalized(),
        "position": (fore_aft["position"] as Vector3).lerp(lateral["position"], alpha),
        "scale": (fore_aft["scale"] as Vector3).lerp(lateral["scale"], alpha)
    }

# Preserve the user-authored lateral twist of Step_R (9.2.2). Previous
# locomotion yaw cancellation rotated the entire rightward pose back to
# enemy-front, making it look like Frontstep. Weight its yaw retention by
# the SAME eased angular interpolation used for the STEP pose, so diagonal
# transitions stay continuous while front/left/back keep boss-facing yaw.
func _step_right_authored_yaw_weight() -> float:
    if (not step_playback or not directional_step_active
            or directional_step_vector.x <= 0.0):
        return 0.0
    var direction: Vector2 = directional_step_vector
    var angle: float = atan2(absf(direction.x), absf(direction.y)) / (PI * 0.5)
    return angle * angle * (3.0 - 2.0 * angle)


# Procedural full-body dodge: the Waist is the common parent of the rig.
# In SERA local space, UP is forward (-Z); screen/actor direction uses
# Vector2(x right, y down). Axis rotates local UP toward intended travel.
# Apply after authored pose and lock yaw compensation. Fade over the
# existing 0.12s entry and 0.16s exit; no model keys are overwritten.
func _step_dodge_lean_rotation(blend_weight: float) -> Quaternion:
    if (not step_playback or not directional_step_active
            or directional_step_vector.length_squared() < 0.000001):
        return Quaternion.IDENTITY
    var motion: Vector2 = directional_step_vector.normalized()
    var axis: Vector3 = Vector3(motion.y, 0.0, -motion.x).normalized()
    return Quaternion(axis, deg_to_rad(
        STEP_DODGE_LEAN_DEGREES) * clampf(blend_weight, 0.0, 1.0))


func start_omni_step(direction: Vector2) -> void:
    if not loading_ok or damage_playback or guard_playback or direction.length_squared() < 0.000001:
        return
    # Use the authored Step_R timeline as the interpolation clock; its
    # animation is not imposed on left/back/forward at weight zero.
    # Full-pose crossfade captures the exact displayed frame for entry.
    directional_step_vector = direction.normalized()
    directional_step_active = true
    step_playback = true
    if current_clip == STEP_RIGHT_CLIP:
        # _switch_clip would otherwise ignore a repeated rightward step.
        current_clip = WAIT_CLIP
    _switch_clip(STEP_RIGHT_CLIP, 0.12)

# SERA always turns to track the currently locked boss during STEP.
# Rebase the four authored clip weights against that changing LOCAL
# heading without restarting the step or snapping between four clips.
func update_omni_step_direction(direction: Vector2, delta: float) -> void:
    if not step_playback or not directional_step_active or direction.length_squared() < 0.000001:
        return
    var blend: float = 1.0 - exp(-maxf(delta, 0.0) / 0.08)
    directional_step_vector = directional_step_vector.slerp(
        direction.normalized(), blend).normalized()

# The user-authored Kick clips may be published to the runtime source later.
# Resolve actual available clip names, never fabricate a visual clip.
# A clip dictionary may exist but have NO keyframes on an installed bone.
# Such a clip cannot produce the user's authored kick, despite its name.
func _usable_side_kick_clip(name: String) -> bool:
    if not animations.has(name):
        return false
    var clip: Dictionary = animations[name]
    if float(clip.get("length", 0.0)) <= 0.01:
        return false
    var clip_tracks: Dictionary = clip.get("tracks", {})
    for raw_uid in clip_tracks.keys():
        if not bones.has(str(raw_uid)):
            continue
        var channels: Dictionary = clip_tracks[raw_uid]
        for channel in ["rotation", "position", "scale"]:
            if not (channels.get(channel, []) as Array).is_empty():
                return true
    return false


# This dedicated two-clip payload is a separate NEW res:// GDScript file.
# In contrast to the ~550KB historical whole-model embed, its small payload
# cannot be silently shadowed by old source/sera_data files. Preserve the
# 22-bone authored frames; where bone UUIDs differ, map by UNIQUE bone name.
# Do NOT guess at ambiguous bone names or transform any mesh/model Pivot.
func _restore_dedicated_side_kicks() -> void:
    if dedicated_side_kick_attempted:
        return
    dedicated_side_kick_attempted = true
    if _usable_side_kick_clip("Kick_l") and _usable_side_kick_clip("Kick_r"):
        dedicated_side_kick_status = "ALREADY READY"
        return
    var pack: Dictionary = KICK_PACK.get_data()
    if str(pack.get("format", "")) != "SERA_KICK_PACK_v1":
        dedicated_side_kick_status = "PACK PARSE ERROR"
        push_warning("SERA Kick: dedicated GDScript pack could not be decoded")
        return
    var group_names: Dictionary = {}
    for group_variant in pack.get("groups", []):
        if not (group_variant is Dictionary):
            continue
        var group: Dictionary = group_variant
        group_names[str(group.get("uuid", ""))] = str(group.get("name", ""))
    # A duplicate runtime name must NEVER map arbitrary animation joints.
    var runtime_names: Dictionary = {}
    for uid_variant in bones.keys():
        var uid: String = str(uid_variant)
        var pivot: Node3D = bones[uid]
        var bone_name: String = str(pivot.name)
        if runtime_names.has(bone_name):
            runtime_names[bone_name] = ""
        else:
            runtime_names[bone_name] = uid
    var clips_recovered: int = 0
    var best_bones: int = 0
    for clip_variant in pack.get("animations", []):
        if not (clip_variant is Dictionary):
            continue
        var raw_clip: Dictionary = clip_variant
        var clip_name: String = str(raw_clip.get("name", ""))
        if clip_name not in ["Kick_l", "Kick_r"] or _usable_side_kick_clip(clip_name):
            continue
        var animators: Dictionary = raw_clip.get("animators", {})
        var compatible: Dictionary = {}
        var animated_bones: int = 0
        for src_uid_variant in animators.keys():
            var src_uid: String = str(src_uid_variant)
            var destination_uid: String = src_uid
            if not bones.has(destination_uid):
                var bone_name: String = str(group_names.get(src_uid, ""))
                destination_uid = str(runtime_names.get(bone_name, ""))
            if destination_uid.is_empty() or not bones.has(destination_uid):
                continue
            var animator: Dictionary = animators[src_uid_variant]
            compatible[destination_uid] = animator
            if not (animator.get("keyframes", []) as Array).is_empty():
                animated_bones += 1
        best_bones = maxi(best_bones, animated_bones)
        # Both authored kicks animate >=16 unique joints. Reject a bogus
        # remap onto a single generic pivot or incomplete custom skeleton.
        if animated_bones < 8:
            continue
        var remapped_clip: Dictionary = raw_clip.duplicate(true)
        remapped_clip["animators"] = compatible
        _build_animations({"animations": [remapped_clip]})
        if _usable_side_kick_clip(clip_name):
            clips_recovered += 1
    if _usable_side_kick_clip("Kick_l") and _usable_side_kick_clip("Kick_r"):
        dedicated_side_kick_status = "READY"
        print("SERA Kick: both authored side kicks loaded from dedicated v272 data, repaired=",
            clips_recovered)
    else:
        dedicated_side_kick_status = "BONES %d/%d" % [best_bones, bones.size()]
        push_warning("SERA Kick: dedicated clip has insufficient matching rig bones: "
            + dedicated_side_kick_status)


# Integrated model data is an independent fallback from SOURCE_PATH.
# Android Godot may load an older res:// JSON with no Kick_l / Kick_r;
# earlier versions never consulted EMBEDDED if that file existed.
# Never replace a valid runtime clip or modify the authored keyframes.
func _restore_embedded_side_kicks() -> void:
    if embedded_side_kick_restore_attempted:
        return
    embedded_side_kick_restore_attempted = true
    if _usable_side_kick_clip("Kick_l") and _usable_side_kick_clip("Kick_r"):
        return
    var parsed: Variant = JSON.parse_string(EMBEDDED.get_json())
    if not (parsed is Dictionary):
        push_warning("SERA Kick: embedded runtime JSON cannot be parsed")
        return
    var needed: Array = []
    for candidate in parsed.get("animations", []):
        if not (candidate is Dictionary):
            continue
        var name: String = str(candidate.get("name", ""))
        if name not in ["Kick_l", "Kick_r"] or _usable_side_kick_clip(name):
            continue
        needed.append(candidate)
    if not needed.is_empty():
        _build_animations({"animations": needed})
    embedded_side_kick_restored = (
        _usable_side_kick_clip("Kick_l") and _usable_side_kick_clip("Kick_r"))
    if embedded_side_kick_restored:
        print("SERA Kick: restored authored Kick_l / Kick_r from embedded model data")
    else:
        push_warning("SERA Kick: embedded recovery failed; check bone UUIDs and exported assets")


func get_side_kick_diagnostic(side: int) -> String:
    if side != 1 and side != -1:
        return "BAD SIDE %d" % side
    var side_name: String = "R" if side == 1 else "L"
    if not loading_ok:
        return side_name + " RIG NOT READY"
    var canonical: String = "Kick_r" if side == 1 else "Kick_l"
    # The status recorded at startup does not prove lookup/playability NOW.
    # Show an independent live keyframe check, not 'ALREADY READY' history.
    if _usable_side_kick_clip(canonical):
        var chosen: String = _side_kick_clip_for(side)
        return side_name + (" LOOKUP FAIL" if chosen.is_empty() else " READY")
    return side_name + " " + dedicated_side_kick_status


# The two authored clips have FIXED names in the same primary animation
# dictionary as Melee3 and Bash. Use direct key lookup, exactly like those
# working actions. The old typed Array[String] = [...] if ... else [...] may
# fail at runtime in Godot even when static source checks pass.
func _side_kick_clip_for(side: int) -> String:
    if side != -1 and side != 1:
        return ""
    var canonical: String = "Kick_r" if side == 1 else "Kick_l"
    if _usable_side_kick_clip(canonical):
        return canonical
    # Compatibility for legacy custom clip names; a plain untyped array is
    # deliberate here (no ternary assignment to Array[String]).
    var alternate_names: Array = []
    if side == 1:
        alternate_names = ["Kick_R", "Kick_Right", "RightKick", "KickRight", "KickR", "右蹴り", "右キック"]
    else:
        alternate_names = ["Kick_L", "Kick_Left", "LeftKick", "KickLeft", "KickL", "左蹴り", "左キック"]
    for alias_name in alternate_names:
        if _usable_side_kick_clip(str(alias_name)):
            return str(alias_name)
    for raw_name in animations.keys():
        var candidate: String = str(raw_name)
        var lower: String = candidate.to_lower()
        if not (lower.contains("kick") or lower.contains("キック") or lower.contains("蹴")):
            continue
        if not _usable_side_kick_clip(candidate):
            continue
        if side == 1 and (lower.ends_with("_r") or lower.ends_with("right")
                or lower.ends_with("kickr") or lower.contains("右")):
            return candidate
        if side == -1 and (lower.ends_with("_l") or lower.ends_with("left")
                or lower.ends_with("kickl") or lower.contains("左")):
            return candidate
    return ""


func has_side_kick(side: int) -> bool:
    if not loading_ok or (side != 1 and side != -1):
        return false
    # Repair the missing-clip path even if an Android file changed after
    # _ready(). This is attempted only once per rig instance.
    if _side_kick_clip_for(side).is_empty():
        _restore_dedicated_side_kicks()
        if _side_kick_clip_for(side).is_empty():
            _restore_embedded_side_kicks()
    return not _side_kick_clip_for(side).is_empty()


func start_side_kick(side: int, movement_duration: float) -> bool:
    if not loading_ok or damage_playback or guard_playback:
        return false
    if not has_side_kick(side):
        return false
    # The availability check may have recovered the clip. Resolve its
    # actual name AFTER that check, otherwise a stale empty name is used.
    var chosen: String = _side_kick_clip_for(side)
    if chosen.is_empty():
        return false
    # Keep the authored kick's full timing mapped onto the normal STEP travel.
    side_kick_clip_name = chosen
    side_kick_playback_scale = maxf(0.001, float(animations[chosen]["length"])) / maxf(movement_duration, 0.01)
    step_playback = true
    directional_step_active = false
    _switch_clip(chosen, 0.10)
    clip_time = 0.0
    return true


func start_side_step(side: int) -> void:
    if not loading_ok or damage_playback or guard_playback or (side != 1 and side != -1):
        return
    step_playback = true
    directional_step_active = false
    _switch_clip(STEP_RIGHT_CLIP if side > 0 else STEP_LEFT_CLIP, 0.12)

func start_back_step() -> void:
    # The authored Backstep clip is a single-key pose (time 0).
    # Travel is handled collision-safely by main.gd, never by root motion.
    if not loading_ok or damage_playback or guard_playback:
        return
    step_playback = true
    directional_step_active = false
    _switch_clip(STEP_BACK_CLIP, 0.12)

func finish_side_step(resume_moving: bool, airborne_fall: bool = false) -> void:
    if not step_playback:
        return
    step_playback = false
    directional_step_active = false
    side_kick_clip_name = ""
    side_kick_playback_scale = 1.0
    if airborne_fall:
        resume_jump_fall()
    else:
        _switch_clip(RUN_CLIP if resume_moving else WAIT_CLIP, 0.16)

# The user-authored Kick_b will be used automatically once its actual
# Blockbench keyframes are integrated. Current GitHub source lacks Kick_b,
# so play the genuine Jump pose while the main controller supplies the
# physical backward arc and a procedural full somersault. No fabricated
# Kick_b keyframes are inserted into the source model.
func has_back_somersault_clip() -> bool:
    return _usable_side_kick_clip(BACK_SOMERSAULT_CLIP)


func start_back_somersault() -> bool:
    if not loading_ok or damage_playback or guard_playback or jump_playback or step_playback:
        return false
    somersault_authored = has_back_somersault_clip()
    somersault_final_pose_sampled = false
    landing_pose_active = false
    # BACK_KICK_TRACK previously used start_melee_approach(), which sets
    # combat_playback=true. Entering Kick_b did not clear that flag:
    # finish_jump then returned to WAIT/RUN but set_moving was blocked
    # forever by the stale combat flag. Explicitly hand animation ownership
    # from the melee tracker to the airborne authored somersault.
    combat_playback = false
    combat_paused = false
    freeze_attack_pose = false
    attack_windup_active = false
    jump_playback = true
    _switch_clip(BACK_SOMERSAULT_CLIP if somersault_authored else JUMP_CLIP, 0.055)
    clip_time = 0.0
    return true


func back_somersault_uses_authored_clip() -> bool:
    return somersault_authored


# True only AFTER the terminal authored pose passed through _apply_animation.
func back_somersault_final_pose_sampled() -> bool:
    return somersault_authored and somersault_final_pose_sampled


func set_back_somersault_progress(progress: float) -> void:
    if not jump_playback:
        return
    var fraction: float = clampf(progress, 0.0, 1.0)
    if somersault_authored and current_clip == BACK_SOMERSAULT_CLIP:
        var duration: float = float(animations[BACK_SOMERSAULT_CLIP]["length"])
        # Reach the exact terminal time; never end a frame early.
        clip_time = minf(duration * fraction, duration)
    elif current_clip == JUMP_CLIP:
        set_jump_progress(fraction)


func start_jump() -> void:
    if not loading_ok or damage_playback or guard_playback or jump_playback:
        return
    wait_to_run_landing_active = false
    landing_pose_active = false
    jump_playback = true
    _switch_clip(JUMP_CLIP, 0.055)

func set_jump_progress(progress: float) -> void:
    # The source is now 0.5s, but 0..0.375s is the unchanged airborne clip.
    # Never reach the new 0.5s landing pose before actual floor contact.
    if not jump_playback or current_clip != JUMP_CLIP:
        return
    clip_time = JUMP_AIR_CLIP_END * clampf(progress, 0.0, 1.0)

func start_landing(from_back_somersault: bool = false) -> void:
    if not loading_ok or damage_playback:
        return
    wait_to_run_landing_active = false
    somersault_authored = false
    somersault_final_pose_sampled = false
    landing_pose_active = true
    jump_playback = true
    # Blend the completed Kick_b into the original 0.20s landing, without
    # modifying how ordinary Jump lands.
    _switch_clip(JUMP_CLIP, 0.055 if from_back_somersault else 0.0)
    clip_time = JUMP_AIR_CLIP_END

func set_landing_progress(progress: float) -> void:
    if not jump_playback or damage_playback or current_clip != JUMP_CLIP:
        return
    clip_time = lerpf(JUMP_AIR_CLIP_END, JUMP_LANDING_CLIP_END, clampf(progress, 0.0, 1.0))

func resume_jump_fall() -> void:
    # Re-enter just the authored descending keys, never the takeoff pose.
    if not loading_ok or damage_playback:
        return
    landing_pose_active = false
    jump_playback = true
    _switch_clip(JUMP_CLIP, 0.075)
    set_jump_progress(JUMP_FALL_CLIP_START)

func finish_jump(resume_moving: bool, boosting: bool = false) -> void:
    if not jump_playback:
        return
    jump_playback = false
    landing_pose_active = false
    somersault_authored = false
    somersault_final_pose_sampled = false
    # Be robust if BACK_KICK_TRACK entered via melee tracking, including
    # interrupted or missed kicks. No stale combat state may suppress
    # set_moving() after the 0.2-second landing animation.
    combat_playback = false
    combat_paused = false
    freeze_attack_pose = false
    attack_windup_active = false
    _switch_clip((BOOST_CLIP if boosting else RUN_CLIP) if resume_moving else WAIT_CLIP, 0.11)

func set_combat_paused(paused: bool) -> void:
    combat_paused = paused

func get_clip_time() -> float:
    return clip_time

func get_blade_world_segment() -> PackedVector3Array:
    if not loading_ok:
        return PackedVector3Array()
    if equipment_handler != null and str(equipment_handler.call("current_for", "weapon_r")) == "K":
        if katana_drawn_bone == null:
            return PackedVector3Array()
        # Authored mesh vertices, corrected for the original element origin.
        var start: Vector3 = katana_drawn_bone.to_global(Vector3(0.2, 0.2, -3.2) * UNIT)
        var end: Vector3 = katana_drawn_bone.to_global(Vector3(0.2, 0.2, -24.4) * UNIT)
        return PackedVector3Array([start, end])
    if sword_bone == null:
        return PackedVector3Array()
    # Derived from the original Blockbench 'Blade' mesh vertices:
    # core blade Y=3..5, Z=-8..8 in sword bone local units; not guessed screen points.
    var base: Vector3 = sword_bone.to_global(Vector3(0, 4.0 * UNIT, 7.5 * UNIT))
    var tip: Vector3 = sword_bone.to_global(Vector3(0, 4.0 * UNIT, -7.5 * UNIT))
    return PackedVector3Array([base, tip])

func start_melee_approach(katana_equipped: bool = false) -> void:
    if not loading_ok or damage_playback or guard_playback:
        return
    combat_playback = true
    combat_paused = false
    freeze_attack_pose = false
    if katana_equipped and animations.has(KATANA_CLIP):
        # Start from the CURRENT rendered pose, crossfade over 0.2 seconds
        # to Melee_katana's exact time-zero keys, and do not advance its
        # playback during the approach. The blade stays in its sheath.
        _switch_clip(KATANA_CLIP, KATANA_APPROACH_BLEND_SECONDS)
        clip_time = 0.0
        freeze_attack_pose = true
        return
    _switch_clip(MELEE_APPROACH_CLIP, 0.045)

func melee_approach_last_key_reached() -> bool:
    if loading_ok and current_clip == KATANA_CLIP and freeze_attack_pose:
        # Blend completion starts the movement phase, not the strike.
        return blending_for >= KATANA_APPROACH_BLEND_SECONDS
    return (loading_ok and current_clip == MELEE_APPROACH_CLIP
        and clip_time >= float(animations[MELEE_APPROACH_CLIP]["last_key_time"]))

func hold_melee_approach_last_pose() -> void:
    if not loading_ok:
        return
    if current_clip == KATANA_CLIP and freeze_attack_pose:
        # Holding frame 0 during DASH allows start_strike() to unfreeze the
        # SAME clip with no reset/pop when contact distance is reached.
        clip_time = 0.0
        _apply_animation(0.0)
        return
    if current_clip != MELEE_APPROACH_CLIP:
        return
    # Exactly the last authored key, not the nominal clip duration (0.5s).
    clip_time = float(animations[MELEE_APPROACH_CLIP]["last_key_time"])
    freeze_attack_pose = true
    _apply_animation(0.0)

func start_attack_windup(clip_name: String, windup_end: float) -> void:
    # Bash, Melee2 and Melee3 each use their own Blockbench windup key.
    if not loading_ok or damage_playback or guard_playback:
        return
    if clip_name != BASH_CLIP and clip_name != STRIKE_2_CLIP and clip_name != STRIKE_3_CLIP and clip_name != KATANA_CLIP and clip_name != KATANA_SECOND_CLIP:
        return
    combat_paused = false
    freeze_attack_pose = false
    combat_playback = true
    _switch_clip(clip_name, 0.065)
    attack_windup_clip = clip_name
    attack_windup_end = minf(maxf(windup_end, 0.01),
        float(animations[clip_name]["last_key_time"]))
    attack_windup_phase = 0.0
    attack_windup_active = true
    clip_time = 0.0

func release_attack_windup() -> void:
    if not attack_windup_active or current_clip != attack_windup_clip:
        return
    # On entering reach, stop ONLY the ping-pong loop. Never jump to the
    # windup's final keyframe: that skipped the authored preparatory motion
    # whenever the enemy was already close or approached mid-loop.
    # Retain the exact currently rendered clip_time and advance the same
    # animation normally through its remaining windup and contact frames.
    # The combat state/target chase ends at the exact same time as v182.
    attack_windup_active = false

func start_strike(clip_name: String = STRIKE_CLIP) -> void:
    if not loading_ok or damage_playback or guard_playback:
        return
    if clip_name != STRIKE_CLIP and clip_name != STRIKE_2_CLIP and clip_name != STRIKE_3_CLIP and clip_name != KATANA_CLIP and clip_name != KATANA_SECOND_CLIP:
        return
    freeze_attack_pose = false
    combat_paused = false
    combat_playback = true
    # Follow-up swings interrupt recovery through the existing pose blend.
    _switch_clip(clip_name, 0.065)

func start_bash() -> void:
    if not loading_ok or damage_playback or guard_playback:
        return
    freeze_attack_pose = false
    combat_paused = false
    combat_playback = true
    _switch_clip(BASH_CLIP, 0.055)

func finish_attack(resume_moving: bool, airborne_fall: bool = false,
        allow_combo_recovery: bool = false) -> void:
    if damage_playback:
        return
    freeze_attack_pose = false
    combat_paused = false
    combat_playback = false
    if airborne_fall:
        resume_jump_fall()
    elif allow_combo_recovery and not resume_moving and not jump_playback \
            and equipment_handler != null \
            and ModularArmor.uses_standard_legs(str(equipment_handler.call("current_for", "legs"))) \
            and str(equipment_handler.call("current_for", "weapon_r")) in ["A", "AMB"] \
            and absf((get_parent() as Node3D).global_position.y) <= 0.05:
        var index: int = [STRIKE_CLIP, STRIKE_2_CLIP, STRIKE_3_CLIP].find(current_clip)
        if index >= 0 and animations.has(COMBO_RECOVERY.CLIPS[index]):
            # Capture the actual strike pose; the approved grounded recovery
            # has a different visual height from the legacy combat baseline.
            _switch_clip(COMBO_RECOVERY.CLIPS[index], 0.065)
            return
        _switch_clip(WAIT_CLIP, BLEND_SECONDS)
    else:
        _switch_clip(RUN_CLIP if resume_moving else WAIT_CLIP, BLEND_SECONDS)

func start_damage() -> void:
    # The short Blockbench damage pose is visual-only. World displacement
    # for knockback is handled by the CharacterBody3D in main.gd.
    if not loading_ok or damage_playback or guard_playback:
        return
    combat_playback = false
    step_playback = false
    jump_playback = false
    combat_paused = false
    freeze_attack_pose = false
    damage_playback = true
    _switch_clip(DAMAGE_CLIP, 0.025)

func damage_finished() -> bool:
    return damage_playback and clip_finished(DAMAGE_CLIP)

func finish_damage(resume_moving: bool) -> void:
    if not damage_playback:
        return
    damage_playback = false
    _switch_clip(RUN_CLIP if resume_moving else WAIT_CLIP, 0.085)

func clip_finished(name: String) -> bool:
    if not loading_ok or current_clip != name or not animations.has(name):
        return false
    return clip_time >= float(animations[name]["length"])

func _process(delta: float) -> void:
    if not loading_ok or training_ko_active:
        return
    if wait_to_run_landing_active and current_clip == JUMP_CLIP:
        wait_to_run_landing_elapsed = minf(WAIT_RUN_LANDING_SECONDS,
            wait_to_run_landing_elapsed + maxf(delta, 0.0))
        var landing_progress: float = (wait_to_run_landing_elapsed /
            WAIT_RUN_LANDING_SECONDS)
        clip_time = lerpf(JUMP_AIR_CLIP_END, JUMP_LANDING_CLIP_END,
            landing_progress)
    elif attack_windup_active and not combat_paused and current_clip == attack_windup_clip:
        # Reverse within 0..windup_end instead of restarting at frame zero.
        # This continuously loops the real windup keys without a snap at wrap.
        attack_windup_phase += maxf(delta, 0.0) * equipment_melee_attack_speed_scale
        var cycle: float = attack_windup_end * 2.0
        var phase: float = fposmod(attack_windup_phase, cycle)
        clip_time = phase if phase <= attack_windup_end else cycle - phase
    elif not freeze_attack_pose and not combat_paused and not (jump_playback
            and current_clip in [JUMP_CLIP, BACK_SOMERSAULT_CLIP]):
        var playback_rate: float = RUN_ANIMATION_SPEED if current_clip in RUN_CLIPS else (
            1.0 / equipment_damage_scale if current_clip == DAMAGE_CLIP else (
                equipment_reaction_speed if current_clip == GUARD_REACTION_CLIP else 1.0))
        if _adaptive_run_active():
            run_gait_ratio = lerpf(run_gait_ratio, run_gait_target, 1.0 - exp(-maxf(delta, 0.0) / 0.10))
            if _v107_run() and v107.run176.active:
                var degrees := rad_to_deg(atan2(run_direction_smoothed.x, run_direction_smoothed.y))
                playback_rate = RunSpeedPolicy.REFERENCE_SPEED / V107Motion.Run176.cycle_length(degrees)
            playback_rate *= RunSpeedPolicy.cadence(run_gait_ratio)
        elif _v107_run():
            # START/STOP retain the authored transition behavior.
            playback_rate *= 0.65 + 0.35 * v107.speed_ratio
        else:
            run_gait_ratio = 1.0
        if current_clip in [STRIKE_CLIP, STRIKE_2_CLIP, STRIKE_3_CLIP,
                KATANA_CLIP, KATANA_SECOND_CLIP, BASH_CLIP]:
            playback_rate *= equipment_melee_attack_speed_scale
        if current_clip == side_kick_clip_name:
            playback_rate = side_kick_playback_scale
        clip_time += delta * playback_rate
    if guard_reaction_playing() and clip_time >= float(animations[GUARD_REACTION_CLIP]["length"]):
        # The authored clip is tagged loop, but each guarded hit plays once.
        _switch_clip(GUARD_CLIP, 0.075)
    if _bird_dynamic_allowed() and current_clip in RUN_CLIPS and not combat_paused:
        bird_transitions.advance_transition(delta)
    if _v107_run() and not combat_paused:
        v107.advance_transition(delta)
        if v107.transition == 1:
            clip_time = v107.start_phase()
    if not combat_paused:
        blending_for += delta
        if current_clip in RUN_CLIPS and run_motion_initialized:
            var run_update: Dictionary = _smooth_visual_direction(
                run_direction_smoothed, run_direction_target, delta,
                RUN_DIRECTION_BLEND_SECONDS, run_turn_sign)
            run_direction_smoothed = run_update["heading"]
            run_turn_sign = run_update["turn_sign"]
            var heading: Vector2 = _run_heading_from_weights()
            # The posture change, body yaw and authored RUN gait now share
            # one filtered heading instead of racing three independent inputs.
            _update_run_retreat_mode(heading)
            var retreat_alpha: float = 1.0 - exp(-maxf(delta, 0.0) / RUN_MODE_BLEND_SECONDS)
            run_retreat_blend = lerpf(run_retreat_blend, 1.0 if run_retreat_mode else 0.0, retreat_alpha)
            if not heading.is_zero_approx():
                var wanted_yaw: float = _run_yaw_for_direction(heading, run_retreat_blend)
                var yaw_error: float = wrapf(wanted_yaw - run_facing_yaw, -PI, PI)
                var yaw_step: float = deg_to_rad(RUN_ROOT_TURN_SPEED_DEGREES) * maxf(delta, 0.0)
                run_facing_yaw = wrapf(
                    run_facing_yaw + clampf(yaw_error, -yaw_step, yaw_step), -PI, PI)
            var upper_targets: PackedFloat32Array = _run_joint_yaw_targets()
            var upper_alpha: float = 1.0 - exp(-maxf(delta, 0.0) / RUN_UPPER_TRACKING_SECONDS)
            for i in range(4):
                run_upper_yaw_offsets[i] = lerpf(
                    run_upper_yaw_offsets[i], upper_targets[i], upper_alpha)
            _update_run_turn_lean(delta)
        else:
            # Non-RUN actions preserve their authored poses and previous fade.
            run_motion_initialized = false
            run_turn_previous_direction = Vector2.ZERO
            run_turn_lean_degrees = 0.0
        if current_clip == BOOST_CLIP and boost_direction_initialized:
            var boost_update: Dictionary = _smooth_visual_direction(
                boost_direction_smoothed, boost_direction_target, delta,
                BOOST_DIRECTION_BLEND_SECONDS, boost_turn_sign)
            boost_direction_smoothed = boost_update["heading"]
            boost_turn_sign = boost_update["turn_sign"]
        else:
            boost_direction_initialized = false
    if current_clip == BOOST_CLIP and not combat_paused:
        _advance_slide_blend(delta)
    if v107 != null and ((not _v107_allowed() and not _bird_dynamic_allowed()) or (current_clip not in RUN_CLIPS and current_clip != WAIT_CLIP)):
        cancel_v107_locomotion()
    bird_dynamic_written = false
    _advance_bird_r71(delta)
    _apply_animation(delta, true)
    # v299: Only WAIT poses and RUN touchdown events measure the true
    # lowest foot vertices for root-height correction. Other poses restore
    # the original static equip-height baseline; no added contact logic for
    # strike/guard/step/boost/jump. Restore any legacy shoe translations first.
    equipment_handler.call("restore_grounding_baseline")
    equipment_handler.call("restore_run_contact_foot_positions")
    _apply_adaptive_run_pose()
    _enforce_leg_hinge_constraints()
    _update_native_correction(delta)
    _apply_native_r71_ankle_correction()
    _apply_native_r51_bird_lateral()
    if (current_clip == WAIT_CLIP and not step_playback and not combat_playback
            and not guard_playback and not jump_playback and not damage_playback):
        equipment_handler.call("clear_run_contact_height")
        equipment_handler.call("snap_grounded_sole_to_floor")
        if _v107_allowed() and blending_for >= blend_duration and v107.turn_stage == 0:
            v107_floor_y = position.y
    elif (landing_pose_active or wait_to_run_landing_active) and current_clip == JUMP_CLIP:
        # The completed Kick_b is crossfaded into authored Jump 0.375..0.5.
        # Plant the actual lowest foot throughout that transition; the
        # 0.055s pose blend and the original final Kick_b sample remain.
        equipment_handler.call("snap_grounded_sole_to_floor", true)
        reset_foot_contacts()
    elif current_clip in RUN_CLIPS and not step_playback:
        if not combat_playback and not guard_playback and not jump_playback \
                and not damage_playback:
            # Keep the previous contact height between touches; sample a new
            # lowest-foot position only at the next foot_contact sound event.
            if _v107_run():
                position.y = v107_floor_y
            elif str(equipment_handler.call("current_for","legs")) != "C":
                equipment_handler.call("restore_run_contact_height")
            if not _v107_run() or (v107.transition == 0 and not v107.run176.active):
                _update_foot_contacts(delta)
            if _bird_r71_run():
                var run_mix: float = smoothstep(0.0,0.55,bird_r71_speed)*smoothstep(0.0,1.0,clampf(blending_for/maxf(blend_duration,0.00001),0.0,1.0))
                equipment_handler.call("apply_bird_r71_grounding",float(bird_r71.call("support_sole",bird_r71_angle,bird_r71_ratio)),run_mix,delta)
            elif str(equipment_handler.call("current_for","legs")) == "C":
                equipment_handler.call("restore_run_contact_height",delta)
        else:
            equipment_handler.call("clear_run_contact_height")
            reset_foot_contacts()
    elif current_clip == BOOST_CLIP and heavy_slide_run_enabled \
            and slide_blend_weight > 0.00001 \
            and not combat_playback and not guard_playback and not damage_playback \
            and not jump_playback and not step_playback:
        equipment_handler.call("clear_run_contact_height")
        # Fade IK with the shared SLIDE/BOOST pose so the hips/feet never snap.
        equipment_handler.call("apply_slide_leg_ik", slide_blend_weight)
        _enforce_leg_hinge_constraints()
        reset_foot_contacts()
    else:
        equipment_handler.call("clear_run_contact_height")
        reset_foot_contacts()
    if _v107_allowed() and (current_clip in RUN_CLIPS or current_clip == WAIT_CLIP):
        var player_node: Node3D = get_parent() as Node3D
        if player_node != null:
            var target_forward: Vector3 = -player_node.global_basis.z
            var target_yaw: float = atan2(-target_forward.x, -target_forward.z)
            v107.present(self, delta, current_clip in RUN_CLIPS, target_yaw)
            if current_clip in RUN_CLIPS and v107.run176.active:
                # Use the final visual yaw, then emit contacts only once.
                _plant_r176_support()
                if v107.transition == 0:
                    _update_foot_contacts(delta)
            else:
                v107.run176.release()
            var was_braking: bool = v107.transition == 2
            if current_clip in RUN_CLIPS and v107.transition != 0:
                v107.apply_transition(self)
                _enforce_leg_hinge_constraints()
                _update_foot_contacts(delta)
            if was_braking and v107.transition == 0:
                # Display terminal WAIT pose before returning to the normal idle loop.
                _switch_clip(WAIT_CLIP, 0.0)
                reset_foot_contacts()
            # The separate HEAD C proxy follows the final procedural head pose too.
            if is_instance_valid(head_c_proxy) and bones.has(RUN_HEAD_BONE_UUID):
                head_c_proxy.quaternion = (bones[RUN_HEAD_BONE_UUID] as Node3D).quaternion
    if _bird_dynamic_allowed() and (current_clip in RUN_CLIPS or current_clip == WAIT_CLIP) and not combat_paused:
        var wearer: Node3D = get_parent_node_3d()
        if wearer != null:
            var forward: Vector3 = -wearer.global_basis.z
            var target_yaw: float = atan2(-forward.x,-forward.z)
            bird_transitions.sample_ratio = bird_r71_ratio
            bird_transitions.present(self,delta,current_clip in RUN_CLIPS,target_yaw)
            var was_braking: bool = bird_transitions.transition == 2
            if current_clip in RUN_CLIPS and bird_transitions.transition != 0:
                bird_transitions.apply_transition(self)
            bird_dynamic_written = bird_transitions.dynamic_written
            if was_braking and bird_transitions.transition == 0:
                _switch_clip(WAIT_CLIP,0.08)
                reset_foot_contacts()
            if is_instance_valid(head_c_proxy) and bones.has(RUN_HEAD_BONE_UUID):
                head_c_proxy.quaternion = (bones[RUN_HEAD_BONE_UUID] as Node3D).quaternion
    # Enforce after all locomotion / IK writers, then update upper-body aim.
    _enforce_leg_hinge_constraints()
    if equipment_handler != null:
        equipment_handler.call("refresh_r24_motion")
        # Contact height was solved before the AP adapter moved the leg roots.
        # Retain the existing WAIT/RUN/landing/slide contact policy, including
        # V107's cached floor. Do not feed the AP correction into that cache.
        var contact_pose: bool = (current_clip == WAIT_CLIP or current_clip in RUN_CLIPS or (current_clip == BOOST_CLIP and heavy_slide_run_enabled and slide_blend_weight > 0.00001)) and not step_playback and not combat_playback and not guard_playback and not jump_playback and not damage_playback
        if contact_pose or ((landing_pose_active or wait_to_run_landing_active) and current_clip == JUMP_CLIP):
            equipment_handler.call("preserve_attachment_grounding")
    _apply_locomotion_head_lock(delta)
    if current_clip in COMBO_RECOVERY.CLIPS and clip_finished(current_clip):
        # Sample the exact final pose first. WAIT supplies its normal ground
        # alignment on the next frame; do not blend the root correction twice.
        _switch_clip(WAIT_CLIP, 0.0)
    if wait_to_run_landing_active \
            and wait_to_run_landing_elapsed >= WAIT_RUN_LANDING_SECONDS:
        # Sample the complete final grounded key BEFORE switching to RUN.
        # _switch_clip captures that pose for a smooth 0.11s EXIT blend.
        wait_to_run_landing_active = false
        _switch_clip(RUN_CLIP, WAIT_RUN_EXIT_BLEND_SECONDS)

func _run_heading_from_weights() -> Vector2:
    # Kept for v109 banking compatibility; now uses smoothed travel direction.
    if run_direction_smoothed.length_squared() < 0.0001:
        return Vector2.ZERO
    return run_direction_smoothed.normalized()

# Desired joint angles are calculated as differences of cumulative gaze targets,
# not 20% + 50% + 75% + 100% independently applied to each joint.
func _run_joint_yaw_targets() -> PackedFloat32Array:
    var look_error: float = wrapf(-run_facing_yaw, -PI, PI)
    var targets := PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
    for i in range(4):
        var requested: float = look_error * float(RUN_UPPER_YAW_PARTS[i])
        var limit: float = deg_to_rad(float(RUN_UPPER_YAW_LIMITS_DEGREES[i]))
        targets[i] = clampf(requested, -limit, limit)
    return targets

func _update_run_turn_lean(delta: float) -> void:
    if delta <= 0.0:
        return
    var heading: Vector2 = _run_heading_from_weights()
    var desired_lean: float = 0.0
    if not heading.is_zero_approx() and not run_turn_previous_direction.is_zero_approx():
        var signed_turn: float = (
            run_turn_previous_direction.y * heading.x
            - run_turn_previous_direction.x * heading.y)
        var turn_rate: float = signed_turn / delta
        desired_lean = RUN_TURN_MAX_LEAN_DEGREES * clampf(
            turn_rate / RUN_TURN_RATE_AT_MAX_LEAN, -1.0, 1.0)
    run_turn_previous_direction = heading
    var moving_toward_turn: bool = (absf(desired_lean) > absf(run_turn_lean_degrees)
        or desired_lean * run_turn_lean_degrees < 0.0)
    var response: float = (RUN_TURN_LEAN_ATTACK_SECONDS if moving_toward_turn
        else RUN_TURN_LEAN_RETURN_SECONDS)
    var alpha: float = 1.0 - exp(-delta / response)
    run_turn_lean_degrees = lerpf(run_turn_lean_degrees, desired_lean, alpha)

# Sample forward-run / backpedal clips at a SHARED 1-second gait phase.
# Each source is first corrected by v107's 90-degree authored-root offset.
# Procedural root yaw, upper target tracking and 15-degree turning bank are
# applied only after the poses have been mixed.
# Stabilize the *combined* upper-body/head orientation. Damping only the
# Head's authored keys would remove their compensation for torso/chest motion.
# Average four phases of the current front/back blend, with gaze offsets
# included; this preserves target tracking and avoids locking to world space.
func _run_head_reference_orientation() -> Quaternion:
    var reference: Quaternion = Quaternion.IDENTITY
    var sample_count: int = 0
    for phase in RUN_HEAD_REFERENCE_PHASES:
        var upper_orientation: Quaternion = Quaternion.IDENTITY
        for bone_uuid in RUN_HEAD_UPPER_BONES:
            # Disable stabilization during reference sampling to avoid recursion.
            var sampled: Dictionary = _blended_run_pose(str(bone_uuid), float(phase), false)
            var joint_rotation: Quaternion = sampled["rotation"]
            upper_orientation = (upper_orientation * joint_rotation).normalized()
        sample_count += 1
        if sample_count == 1:
            reference = upper_orientation
        else:
            reference = reference.slerp(
                upper_orientation, 1.0 / float(sample_count)).normalized()
    return reference

func _stabilize_run_head_rotation(t: float, authored_head: Quaternion) -> Quaternion:
    var parent_orientation: Quaternion = Quaternion.IDENTITY
    for bone_uuid in RUN_HEAD_PARENT_BONES:
        var sampled: Dictionary = _blended_run_pose(str(bone_uuid), t, false)
        var joint_rotation: Quaternion = sampled["rotation"]
        parent_orientation = (parent_orientation * joint_rotation).normalized()
    var current_orientation: Quaternion = (parent_orientation * authored_head).normalized()
    var target_orientation: Quaternion = _run_head_reference_orientation()
    var stabilized: Quaternion = target_orientation.slerp(
        current_orientation, RUN_HEAD_SWAY_RETENTION).normalized()
    # Head local space cancels only periodic motion inherited from its parents.
    # The Waist's current facing/bank and all non-RUN animations remain intact.
    return (parent_orientation.inverse() * stabilized).normalized()

func _blended_run_pose(uid: String, t: float, stabilize_head: bool = true) -> Dictionary:
    if _bird_r71_selected():
        var idle: Dictionary = _sample_step_clip_pose(WAIT_CLIP,uid,0.0)
        # No legacy/prototype RUN on C, even if bank validation fails.
        if bird_r71 == null or not bool(bird_r71.call("has_bone",uid)):
            return idle
        var sample: Dictionary = bird_r71.call("sample",uid,bird_r71_angle,bird_r71_phase,bird_r71_ratio)
        if uid == RUN_ROOT_BONE_UUID:
            bird_r71_sampled = true
            if not bird_r71_logged:
                bird_r71_logged = true
                print("SERA BIRD C R71: first RUN pose sampled")
        var weight: float = smoothstep(0.0,0.55,bird_r71_speed)
        return {"rotation":(idle["rotation"] as Quaternion).slerp(sample["rotation"],weight).normalized(),
            "position":(idle["position"] as Vector3).lerp(sample["position"],weight),"scale":Vector3.ONE}
    if _v107_run():
        if v107.has_bone(uid):
            # Match the normalized phase used for the live contact anchor,
            # independent of the duration of the legacy source track.
            var phase_176 := clip_time if v107.run176.active else t
            return v107.sample(uid, atan2(run_direction_smoothed.x, run_direction_smoothed.y), phase_176)
        # V107 moves equipped items through their existing hand parents.
        var idle_tracks: Dictionary = animations[WAIT_CLIP]["tracks"].get(uid, {})
        var idle_rotations: Array = idle_tracks.get("rotation", [])
        var idle_positions: Array = idle_tracks.get("position", [])
        var idle_scales: Array = idle_tracks.get("scale", [])
        return {"rotation": _rotation_at(idle_rotations, 0.0) if not idle_rotations.is_empty() else bind_rotations[uid],
            "position": _value_at(idle_positions, 0.0) * UNIT,
            "scale": _value_at(idle_scales, 0.0) if not idle_scales.is_empty() else Vector3.ONE}
    var total_weight: float = 0.0
    var blended_rotation: Quaternion = Quaternion.IDENTITY
    var blended_translation: Vector3 = Vector3.ZERO
    var blended_scale: Vector3 = Vector3.ONE
    for i in range(2):
        var weight: float = (1.0 - run_retreat_blend) if i == 0 else run_retreat_blend
        if weight <= 0.000001:
            continue
        var source_name: String = RUN_CLIP if i == 0 else RUN_BACK_CLIP
        var source_tracks: Dictionary = animations[source_name]["tracks"]
        var bone_tracks: Dictionary = source_tracks.get(uid, {})
        var rotation_values: Array = bone_tracks.get("rotation", [])
        var position_values: Array = bone_tracks.get("position", [])
        var scale_values: Array = bone_tracks.get("scale", [])
        var sample_rotation: Quaternion = _rotation_at(rotation_values, t) if not rotation_values.is_empty() else bind_rotations[uid]
        var sample_translation: Vector3 = _value_at(position_values, t) * UNIT
        var sample_scale: Vector3 = _value_at(scale_values, t) if not scale_values.is_empty() else Vector3.ONE
        if uid == RUN_ROOT_BONE_UUID:
            var run_yaw_correction := Quaternion(Vector3.UP, RUN_ROOT_YAW_OFFSET_RADIANS)
            sample_rotation = run_yaw_correction * sample_rotation
            sample_translation = run_yaw_correction * sample_translation
        if total_weight <= 0.000001:
            blended_rotation = sample_rotation
            blended_translation = sample_translation
            blended_scale = sample_scale
        else:
            var fraction: float = weight / (total_weight + weight)
            blended_rotation = blended_rotation.slerp(sample_rotation, fraction).normalized()
            blended_translation = blended_translation.lerp(sample_translation, fraction)
            blended_scale = blended_scale.lerp(sample_scale, fraction)
        total_weight += weight
    if uid == RUN_ROOT_BONE_UUID:
        # Same vertical basis across front/back RUN and all travel headings.
        # Do this to the sampled pose, before the normal WAIT->RUN crossfade:
        # no transient full-height gait key can appear at clip start.
        blended_translation.y = RUN_LOW_STANCE_ROOT_Y + clampf(
            blended_translation.y * RUN_LOW_STANCE_BOB_SCALE, -0.035, 0.025)
        var facing := Quaternion(Vector3.UP, run_facing_yaw)
        blended_rotation = (facing * blended_rotation).normalized()
        # Source waist sway/position must follow the same travel-facing axis;
        # rotating only the quaternion leaves lateral motion in target space.
        blended_translation = facing * blended_translation
        if not is_zero_approx(run_turn_lean_degrees):
            # Bank axis rotates WITH locomotion facing, not with the target.
            # The collider and camera remain unbanked.
            var bank_axis: Vector3 = facing * Vector3.BACK
            var bank := Quaternion(bank_axis, -deg_to_rad(run_turn_lean_degrees))
            blended_rotation = (bank * blended_rotation).normalized()
    else:
        var part_index: int = -1
        if uid == RUN_TORSO_BONE_UUID:
            part_index = 0
        elif uid == RUN_CHEST_BONE_UUID:
            part_index = 1
        elif uid == RUN_NECK_BONE_UUID:
            part_index = 2
        elif uid == RUN_HEAD_BONE_UUID:
            part_index = 3
        if part_index >= 0:
            # Joint contributions sum to 100% gaze compensation when possible.
            # Each is clamped individually, including at large side angles.
            var gaze := Quaternion(Vector3.UP, run_upper_yaw_offsets[part_index])
            blended_rotation = (gaze * blended_rotation).normalized()
    if uid == RUN_HEAD_BONE_UUID and stabilize_head:
        blended_rotation = _stabilize_run_head_rotation(t, blended_rotation)
    return {"rotation": blended_rotation, "position": blended_translation, "scale": blended_scale}

# v292: physical lock rotates CharacterBody3D toward the selected part.
# For BOOST and non-right STEP, neutralize additional Waist yaw visually
# without modifying hit/lock geometry. v310 intentionally RETAINS the
# authored lateral Waist yaw of Step_R so the right-step pose remains
# recognizable. Blend that exception continuously into diagonal poses.
func _face_locked_boss_with_waist(q: Quaternion,
        blend_weight: float) -> Quaternion:
    var authored_forward: Vector3 = q * Vector3.FORWARD
    var planar: Vector2 = Vector2(authored_forward.x, authored_forward.z)
    if planar.length_squared() < 0.0001:
        return q
    var skeleton_yaw: float = atan2(-authored_forward.x, -authored_forward.z)
    var correction: float = -wrapf(skeleton_yaw, -PI, PI)
    return (Quaternion(Vector3.UP,
        correction * clampf(blend_weight, 0.0, 1.0)) * q).normalized()



# A/B/D share Standard pivots; C uses BirdLeg pivots. Both authored models
# have identity bind rotations and a local X knee hinge. Use the actual
# hip-to-knee bind link for the thigh swing/twist axis, not world UP.
func _cache_leg_hinge_constraints() -> void:
    _leg_hinge_constraints.clear()
    var chains: Array = [
        ["fb7eeab3-e819-4476-d6fc-164e20235528", "251412d1-08a8-f36c-d0bd-48cfa6355b1f", "0c3eaba5-a458-69e8-82a2-953db329f62a", false],
        ["a5d943e1-db7a-1d7b-8273-9a46bf1ad981", "72fc68ce-31d7-e90a-b974-f839e892ed02", "5ca5a292-ba81-ea2a-ff06-f12b60e9c3bb", false],
        ["c658536e-634b-fcb1-f0ed-3ae39da0396a", "adf675e3-588d-25dc-1426-4e1dc2474086", "f8574612-379f-1960-c735-fe543c392396", true],
        ["299a3adb-d992-e236-33ee-0d5c3145c7ef", "3dd3280d-7a2d-b910-d177-960386e3a067", "9a5f9df5-84a5-88d7-0c18-463d0733e138", true]
    ]
    for chain in chains:
        var hip_id: String = chain[0]
        var knee_id: String = chain[1]
        if not bones.has(hip_id) or not bones.has(knee_id):
            continue
        var axis: Vector3 = bind_positions[knee_id]
        if axis.length_squared() < 0.00000001:
            continue
        _leg_hinge_constraints.append([bones[hip_id], bones[knee_id],
            bind_rotations[hip_id], bind_rotations[knee_id], axis.normalized(),
            bones.get(chain[2]) as Node3D, bool(chain[3])])

# Project a normalized rotation onto its twist subgroup. At a
# singular 180-degree swing the twist is undefined; choose identity.
func _leg_axis_twist(q: Quaternion, axis: Vector3) -> Quaternion:
    var projection: Vector3 = axis * Vector3(q.x, q.y, q.z).dot(axis)
    var magnitude: float = projection.length_squared() + q.w * q.w
    if magnitude < 0.000000000001:
        return Quaternion.IDENTITY
    return Quaternion(projection.x, projection.y, projection.z, q.w).normalized()

# Preserve locomotion ankle targets instead of projecting the solved IK pose
# and letting its downstream joints move. Both constraints are imposed in the
# same local-space solve; no limb translations or link stretching are added.
func _enforce_leg_hinge_constraints() -> void:
    var locomotion: bool = (current_clip in RUN_CLIPS or current_clip == WAIT_CLIP
        or current_clip == BOOST_CLIP) and not step_playback and not combat_playback \
        and not guard_playback and not jump_playback and not damage_playback
    var bird_active: bool = equipment_handler != null \
        and str(equipment_handler.call("current_for", "legs")) == "C"
    for chain in _leg_hinge_constraints:
        var thigh: Node3D = chain[0]
        var knee: Node3D = chain[1]
        var thigh_bind: Quaternion = chain[2]
        var knee_bind: Quaternion = chain[3]
        var axis: Vector3 = chain[4]
        var foot: Node3D = chain[5]
        # R71 C is already a hinge-constrained, continuity-filtered source.
        # Do not solve the same ankle target again: the two-bone branch can
        # select a drastically different swing from quantization or blending.
        if bool(chain[6]) and bird_dynamic_written:
            continue
        if bool(chain[6]) and _bird_r71_run():
            var source_thigh: Quaternion = (thigh_bind.inverse()*thigh.quaternion).normalized()
            var swing_only: Quaternion = (source_thigh*_leg_axis_twist(source_thigh,axis).inverse()).normalized()
            if swing_only.w < 0.0:
                swing_only = -swing_only
            var angle: float = swing_only.get_angle()
            if angle > 0.000001:
                var rv: Vector3 = swing_only.get_axis()*angle
                rv.x = clampf(rv.x,deg_to_rad(-48.0),deg_to_rad(115.0))
                rv.z = clampf(rv.z,deg_to_rad(-38.0),deg_to_rad(38.0))
                rv -= axis*rv.dot(axis)
                swing_only = Quaternion(rv.normalized(),rv.length()) if rv.length_squared() > 0.00000001 else Quaternion.IDENTITY
            else:
                swing_only = Quaternion.IDENTITY
            var source_knee: Quaternion = _leg_axis_twist((knee_bind.inverse()*knee.quaternion).normalized(),Vector3.RIGHT)
            var bend: float = clampf(wrapf(2.0*atan2(source_knee.x,source_knee.w),-PI,PI),deg_to_rad(-112.0),deg_to_rad(-2.0))
            thigh.quaternion = (thigh_bind*swing_only).normalized()
            knee.quaternion = (knee_bind*Quaternion(Vector3.RIGHT,bend)).normalized()
            continue
        var preserve_goal: bool = locomotion and bool(chain[6]) == bird_active and is_instance_valid(foot)
        var goal: Transform3D = Transform3D.IDENTITY
        if preserve_goal:
            goal = foot.global_transform
        var thigh_delta: Quaternion = (thigh_bind.inverse() * thigh.quaternion).normalized()
        var thigh_twist: Quaternion = _leg_axis_twist(thigh_delta, axis)
        var thigh_swing: Quaternion = (thigh_delta * thigh_twist.inverse()).normalized()
        var knee_delta: Quaternion = (knee_bind.inverse() * knee.quaternion).normalized()
        var knee_twist: Quaternion = _leg_axis_twist(knee_delta, Vector3.RIGHT)
        # Already legal poses need no new IK. Still remove rounding residuals.
        var changed: bool = Vector3(thigh_twist.x, thigh_twist.y, thigh_twist.z).length_squared() > 0.0000000001 \
            or Vector2(knee_delta.y, knee_delta.z).length_squared() > 0.0000000001
        thigh.quaternion = (thigh_bind * thigh_swing).normalized()
        knee.quaternion = (knee_bind * knee_twist).normalized()
        if preserve_goal and changed:
            _fit_hinge_ankle_goal(chain, goal, thigh_swing, knee_twist)
            # Preserve the pre-constraint shoe orientation, including the
            # authored toe angle or the slide solver's leveled outsole.
            foot.global_basis = goal.basis


# Solve the knee angle from the desired hip-ankle distance. Unlike the old
# free-rotation IK followed by projection, this uses the hinge geometry
# itself. Then find a pure swing mapping the local endpoint to the target.
# Single bounded C solve for planted turn/start/stop goals. Use the negative
# knee branch, with rate-limited local swing and no axial thigh rotation.
func _fit_bird_dynamic_goal(foot: Node3D, goal: Transform3D, previous: Array[Quaternion], delta: float) -> Array:
    for chain in _leg_hinge_constraints:
        if not bool(chain[6]) or chain[5] != foot:
            continue
        var thigh: Node3D = chain[0]
        var knee: Node3D = chain[1]
        var thigh_bind: Quaternion = chain[2]
        var knee_bind: Quaternion = chain[3]
        var axis: Vector3 = chain[4]
        var start_thigh: Quaternion = previous[0] if previous.size() == 2 else thigh.quaternion
        var start_knee: Quaternion = previous[1] if previous.size() == 2 else knee.quaternion
        var source: Quaternion = (thigh_bind.inverse()*start_thigh).normalized()
        source = (source*_leg_axis_twist(source,axis).inverse()).normalized()
        # Negative branch reference ensures a reverse joint, even close to straight.
        _fit_hinge_ankle_goal(chain,goal,source,Quaternion(Vector3.RIGHT,deg_to_rad(-75.0)))
        var swing: Quaternion = (thigh_bind.inverse()*thigh.quaternion).normalized()
        swing = (swing*_leg_axis_twist(swing,axis).inverse()).normalized()
        if swing.w < 0.0:
            swing = -swing
        var angle: float = swing.get_angle()
        var rv: Vector3 = swing.get_axis()*angle if angle > 0.000001 else Vector3.ZERO
        rv.x = clampf(rv.x,deg_to_rad(-48.0),deg_to_rad(115.0))
        rv.z = clampf(rv.z,deg_to_rad(-38.0),deg_to_rad(38.0))
        rv -= axis*rv.dot(axis)
        swing = Quaternion(rv.normalized(),rv.length()) if rv.length_squared() > 0.00000001 else Quaternion.IDENTITY
        var bend: Quaternion = _leg_axis_twist((knee_bind.inverse()*knee.quaternion).normalized(),Vector3.RIGHT)
        var knee_angle: float = clampf(wrapf(2.0*atan2(bend.x,bend.w),-PI,PI),deg_to_rad(-112.0),deg_to_rad(-2.0))
        var old_bend: Quaternion = _leg_axis_twist((knee_bind.inverse()*start_knee).normalized(),Vector3.RIGHT)
        var old_angle: float = clampf(wrapf(2.0*atan2(old_bend.x,old_bend.w),-PI,PI),deg_to_rad(-112.0),deg_to_rad(-2.0))
        var max_step: float = deg_to_rad(540.0)*clampf(delta,0.0,0.10)
        var amount: float = minf(1.0,max_step/maxf(source.angle_to(swing),0.00001))
        var stable: Quaternion = source.slerp(swing,amount).normalized()
        stable = (stable*_leg_axis_twist(stable,axis).inverse()).normalized()
        thigh.quaternion = (thigh_bind*stable).normalized()
        knee.quaternion = (knee_bind*Quaternion(Vector3.RIGHT,move_toward(old_angle,knee_angle,max_step))).normalized()
        foot.global_basis = goal.basis.orthonormalized()
        return [thigh.quaternion,knee.quaternion]
    return []

func _fit_hinge_ankle_goal(chain: Array, goal: Transform3D, reference: Quaternion,
        knee_reference: Quaternion) -> void:
    var thigh: Node3D = chain[0]
    var knee: Node3D = chain[1]
    var thigh_bind: Quaternion = chain[2]
    var knee_bind: Quaternion = chain[3]
    var twist_axis: Vector3 = chain[4]
    var foot: Node3D = chain[5]
    var parent: Node3D = thigh.get_parent_node_3d()
    if parent == null or knee.get_parent() != thigh or foot.get_parent() != knee:
        return
    # Rigid links use unit (or uniform positive) thigh scale. Keep constraints
    # on unexpected nonuniform animation scales instead of distorting joints.
    var uniform_scale: float = thigh.scale.x
    if uniform_scale <= 0.000001 or absf(thigh.scale.y - uniform_scale) > 0.00001 \
            or absf(thigh.scale.z - uniform_scale) > 0.00001:
        return
    if absf(parent.global_basis.determinant()) < 0.000001:
        return
    var target: Vector3 = thigh_bind.inverse() * (parent.global_basis.inverse() \
        * (goal.origin - thigh.global_position)) / uniform_scale
    var upper: Vector3 = knee.position
    var lower: Vector3 = foot.position * knee.scale
    if target.length_squared() < 0.000001 or upper.length_squared() < 0.000001 \
            or lower.length_squared() < 0.000001:
        return
    var upper_in_hinge: Vector3 = knee_bind.inverse() * upper
    var parallel: Vector3 = Vector3.RIGHT * lower.x
    var radial: Vector3 = lower - parallel
    var tangent: Vector3 = Vector3.RIGHT.cross(radial)
    var c: float = upper_in_hinge.dot(radial)
    var d: float = upper_in_hinge.dot(tangent)
    var amplitude: float = sqrt(c * c + d * d)
    if amplitude < 0.00000001:
        return
    var fixed: float = upper.length_squared() + lower.length_squared() \
        + 2.0 * upper_in_hinge.dot(parallel)
    var phase: float = atan2(d, c)
    # Clamp impossible reaches to the rigid hinge's reachable distance.
    var arc: float = acos(clampf((target.length_squared() - fixed) / (2.0 * amplitude), -1.0, 1.0))
    var current: float = wrapf(2.0 * atan2(knee_reference.x, knee_reference.w), -PI, PI)
    var plus: float = wrapf(phase + arc - current, -PI, PI)
    var minus: float = wrapf(phase - arc - current, -PI, PI)
    # Keep the source bend branch rather than inventing a new knee direction.
    var angle: float = current + (plus if absf(plus) <= absf(minus) else minus)
    var hinge := Quaternion(Vector3.RIGHT, angle)
    var endpoint: Vector3 = upper + knee_bind * (hinge * lower)
    if endpoint.length_squared() < 0.000001:
        return
    var direction: Vector3 = target.normalized()
    var q0 := Quaternion(endpoint.normalized(), direction)
    # All rotations mapping endpoint to direction lie on this quaternion
    # circle. Choose the combination whose vector part is orthogonal to the
    # thigh long axis (exactly zero added thigh twist).
    var q1: Quaternion = Quaternion(direction.x, direction.y, direction.z, 0.0) * q0
    var p: float = Vector3(q0.x, q0.y, q0.z).dot(twist_axis)
    var q: float = Vector3(q1.x, q1.y, q1.z).dot(twist_axis)
    var alpha: float = q
    var beta: float = -p
    if alpha * alpha + beta * beta < 0.000000000001:
        # At the underdetermined swing singularity use the closest source
        # orientation in the solution circle, not an arbitrary 180-degree roll.
        alpha = q0.dot(reference)
        beta = q1.dot(reference)
        if alpha * alpha + beta * beta < 0.000000000001:
            alpha = 1.0
            beta = 0.0
    var swing := Quaternion(q0.x * alpha + q1.x * beta, q0.y * alpha + q1.y * beta,
        q0.z * alpha + q1.z * beta, q0.w * alpha + q1.w * beta).normalized()
    # Numerical cleanup also keeps the singular branch strictly swing-only.
    swing = (swing * _leg_axis_twist(swing, twist_axis).inverse()).normalized()
    thigh.quaternion = (thigh_bind * swing).normalized()
    knee.quaternion = (knee_bind * hinge).normalized()


func _apply_animation(_delta: float, defer_r24_fit: bool = false) -> void:
    if equipment_handler != null:
        equipment_handler.call("restore_r24_pose_offsets")
    var clip: Dictionary = animations[current_clip]
    var clip_length: float = maxf(float(clip.get("length", 1.0)), 0.001)
    # 'once' clips MUST NOT wrap. A boost is frozen on its final authored
    # keyframe for the entire approach, until 'melee1' begins.
    # KO must use the last key even when Blockbench marks Damageknock looped:
    # fposmod(last_key_time, clip_length) would wrap at the final frame.
    var t: float = clip_time if (step_playback and directional_step_active) else (
        clip_time if training_ko_active and current_clip == DAMAGE_CLIP else (
        fposmod(clip_time, clip_length) if bool(clip["looped"]) else minf(clip_time, clip_length)))
    var tracks: Dictionary = clip["tracks"]
    var blend_weight: float = clampf(blending_for / maxf(blend_duration, 0.00001), 0.0, 1.0)
    if boost_to_run_crossfade or (step_playback and directional_step_active):
        # Cubic easing avoids a hard acceleration change at either endpoint.
        blend_weight = blend_weight * blend_weight * (3.0 - 2.0 * blend_weight)
    var running_pose: bool = current_clip in RUN_CLIPS
    bird_r71_sampled = false
    for uid in bones.keys():
        var bone: Node3D = bones[uid]
        var q: Quaternion = Quaternion.IDENTITY
        var translation: Vector3 = Vector3.ZERO
        var scale_value: Vector3 = Vector3.ONE
        if step_playback and directional_step_active:
            var step_pose: Dictionary = _blended_directional_step_pose(str(uid), t)
            q = step_pose["rotation"]
            translation = step_pose["position"]
            scale_value = step_pose["scale"]
        elif running_pose:
            var pose: Dictionary = _blended_run_pose(str(uid), t)
            q = pose["rotation"]
            translation = pose["position"]
            scale_value = pose["scale"]
        elif current_clip == BOOST_CLIP:
            var boost_pose: Dictionary = _blended_boost_pose(str(uid))
            q = boost_pose["rotation"]
            translation = boost_pose["position"]
            scale_value = boost_pose["scale"]
            if heavy_slide_run_enabled and slide_blend_weight > 0.00001:
                # 50%-100% continuous pose strength over SLIDE/real BOOST.
                var slide_pose_strength: float = lerpf(
                    1.0, SLIDE_BOOST_POSE_MAX_WEIGHT, slide_blend_weight)
                var idle_pose: Dictionary = _sample_step_clip_pose(WAIT_CLIP, str(uid), 0.0)
                q = (idle_pose["rotation"] as Quaternion).slerp(
                    q, slide_pose_strength).normalized()
                translation = (idle_pose["position"] as Vector3).lerp(
                    translation, slide_pose_strength)
                scale_value = (idle_pose["scale"] as Vector3).lerp(
                    scale_value, slide_pose_strength)
        else:
            var tracks_for_bone: Dictionary = tracks.get(uid, {})
            var rotation_values: Array = tracks_for_bone.get("rotation", [])
            var position_values: Array = tracks_for_bone.get("position", [])
            var scale_values: Array = tracks_for_bone.get("scale", [])
            scale_value = _value_at(scale_values, t) if not scale_values.is_empty() else Vector3.ONE
            translation = _value_at(position_values, t) * UNIT
            q = _rotation_at(rotation_values, t) if not rotation_values.is_empty() else bind_rotations[uid]
            if current_clip == BACK_SOMERSAULT_CLIP and uid == RUN_ROOT_BONE_UUID \
                    and not rotation_values.is_empty():
                # The original Kick_b Waist X keys climb from -12 to 369deg.
                # Quaternion SLERP chooses shortest turns, including the
                # 125->335deg segment, reversing the intended backflip.
                # Interpolate the authored Euler values before converting to
                # a quaternion, solely for this multi-turn root joint.
                q = _blockbench_rotation(_value_at(rotation_values, t))
            if uid in bird_bone_ids and current_clip == WAIT_CLIP \
                    and rotation_values.size() > 1:
                # The authored bird idle ankle's final key is at ~0.22s,
                # but the loop lasts 3.6s. Fade it back to its first key
                # over the final 0.20s so there is no loop-boundary snap.
                var loop_return_start: float = maxf(
                    float(rotation_values[rotation_values.size() - 1]["time"]),
                    clip_length - 0.20)
                if t > loop_return_start and clip_length > loop_return_start:
                    var loop_alpha: float = clampf(
                        (t - loop_return_start) / (clip_length - loop_return_start),
                        0.0, 1.0)
                    q = q.slerp(rotation_values[0]["quaternion"], loop_alpha).normalized()
        if blend_weight < 1.0 and prior_rotations.has(uid):
            q = (prior_rotations[uid] as Quaternion).slerp(q, blend_weight)
            translation = (prior_offsets[uid] as Vector3).lerp(translation, blend_weight)
            scale_value = (prior_scales[uid] as Vector3).lerp(scale_value, blend_weight)
        if uid == RUN_ROOT_BONE_UUID and (
                current_clip == BOOST_CLIP
                or (step_playback and directional_step_active)):
            # BOOST and front/left/back STEP retain the existing correction.
            # For RIGHT STEP use the actual authored 9.2.2 waist yaw, or it
            # looks like a forward step despite the correct source clip.
            # CharacterBody3D itself remains target-facing for lock/hit tests.
            var facing_weight: float = blend_weight
            if step_playback and directional_step_active:
                facing_weight *= 1.0 - _step_right_authored_yaw_weight()
            q = _face_locked_boss_with_waist(q, facing_weight)
        if uid == RUN_ROOT_BONE_UUID and step_playback and directional_step_active:
            # Layer directional bank + crouch on top of the authored STEP.
            # Hitboxes/physics stay untouched; non-dodge kick clips excluded.
            q = (_step_dodge_lean_rotation(blend_weight) * q).normalized()
            translation.y -= STEP_DODGE_LOWER_METERS * blend_weight
        bone.quaternion = q
        bone.position = (bind_positions[uid] as Vector3) + translation
        bone.scale = scale_value
    _enforce_leg_hinge_constraints()
    if somersault_authored and current_clip == BACK_SOMERSAULT_CLIP \
            and t >= float(animations[BACK_SOMERSAULT_CLIP]["length"]) - 0.000001 \
            and blend_weight >= 0.999999:
        # Only acknowledge a FULL, unblended terminal authored sample.
        # A render during the initial crossfade must not prematurely end it.
        somersault_final_pose_sampled = true
    if equipment_handler != null:
        equipment_handler.call("update_katana_visibility", current_clip, t)
        if not defer_r24_fit:
            equipment_handler.call("refresh_r24_motion")
    if is_instance_valid(head_c_proxy) and bones.has(RUN_HEAD_BONE_UUID):
        var standard_head: Node3D = bones[RUN_HEAD_BONE_UUID]
        head_c_proxy.quaternion = standard_head.quaternion
        head_c_proxy.scale = standard_head.scale
        head_c_proxy.position = head_c_proxy_base_position + (
            standard_head.position - bind_positions[RUN_HEAD_BONE_UUID])

## Blockbench/Three.js default is ZYX: Rz * Ry * Rx.
## Normalize multi-turn authoring values so large angles don't amplify numerical error.
func _blockbench_rotation(angles: Vector3) -> Quaternion:
    var x: float = deg_to_rad(wrapf(angles.x, -180.0, 180.0))
    var y: float = deg_to_rad(wrapf(angles.y, -180.0, 180.0))
    var z: float = deg_to_rad(wrapf(angles.z, -180.0, 180.0))
    return (Quaternion(Vector3.BACK, z) \
        * Quaternion(Vector3.UP, y) \
        * Quaternion(Vector3.RIGHT, x)).normalized()

## Shortest-arc spherical interpolation avoids Euler wrap and gimbal artifacts.
## Key poses are preserved exactly: only the in-between rotations change.
func _rotation_at(keys: Array, t: float) -> Quaternion:
    if keys.is_empty():
        return Quaternion.IDENTITY
    if t <= float(keys[0]["time"]):
        return keys[0]["quaternion"]
    for i in range(1, keys.size()):
        var end_t: float = float(keys[i]["time"])
        if t <= end_t:
            var start_t: float = float(keys[i - 1]["time"])
            var factor: float = clampf((t - start_t) / maxf(end_t - start_t, 0.000001), 0.0, 1.0)
            var a: Quaternion = keys[i - 1]["quaternion"]
            var b: Quaternion = keys[i]["quaternion"]
            return a.slerp(b, factor).normalized()
    return keys[keys.size() - 1]["quaternion"]

func _value_at(keys: Array, t: float) -> Vector3:
    if keys.is_empty():
        return Vector3.ZERO
    if t <= float(keys[0]["time"]):
        return keys[0]["value"]
    for i in range(1, keys.size()):
        var end_t: float = float(keys[i]["time"])
        if t <= end_t:
            var start_t: float = float(keys[i - 1]["time"])
            var factor: float = clampf((t - start_t) / maxf(end_t - start_t, 0.000001), 0.0, 1.0)
            return (keys[i - 1]["value"] as Vector3).lerp(keys[i]["value"], factor)
    return keys[keys.size() - 1]["value"]

func _to_v3(value: Variant) -> Vector3:
    if value is Array and value.size() >= 3:
        return Vector3(float(value[0]), float(value[1]), float(value[2]))
    return Vector3.ZERO

func get_sword_effect_mesh() -> MeshInstance3D:
    return sword_effect_mesh
