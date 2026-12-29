extends Node3D
## One viewer for every SERA machine. The model, its materials and its clips come from
## model.scn (bake_player.gd / bake_boss.gd); machine.json says which controls exist, so no
## machine inherits another one's controls. Outline and light are the game's own sources.
const ViewEdges = preload("res://scripts/sera_view_edges.gd")
const PreviewLighting = preload("res://scripts/sera_part_preview_lighting.gd")
var info: Dictionary
var camera: Camera3D
var model: Node3D
var ink: Node3D
var floor_grid: MeshInstance3D
var player: AnimationPlayer
var slotted := {}
var others: Array[Node3D] = []
var weapons: Array[Node3D] = []
## A weapon pack also holds the weapon on its own; only its "solo" clip shows it.
var solo: Array[Node3D] = []
var body: Array[Node3D] = []
var floor_on := true
var box := AABB()
var clip := ""
var part := ""
var playing := true
var armed := true
var yaw := 30.0
var pitch := 6.0
var zoom := 1.0
var pan := Vector2.ZERO
var touches := {}
var drag := false
var window: JavaScriptObject
var callback: JavaScriptObject
var report := 0.0
## Where the game carries the machine during this clip: [[second, left, up, ahead (m), left turn (deg)], ...].
## The machine stays in the middle of the picture and turns; the floor slides under it.
var travel: Array = []
var carried := Transform3D.IDENTITY
var shown_at := 0.0
## A stage is also seen from inside: where the eye stands (INF = from outside). Dragging then looks around.
var eye := Vector3.INF
## How far behind the machine the camera stands. It changes nothing in the picture; a stage only has to fit in front of it.
var back := 60.0
var sky: Environment
var plain := Color.BLACK
## Things that always face the camera (the spark of a blade): their own turn on the screen is in the meta "facing".
var facing: Array[Node3D] = []

func _ready() -> void:
    info = JSON.parse_string(FileAccess.get_file_as_string("res://machine.json"))
    PreviewLighting.install(self)
    for node in find_children("*", "WorldEnvironment", true, false):
        sky = node.environment
        plain = sky.background_color
    floor_on = info.get("floor", true)
    camera = Camera3D.new()
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.near = 0.01
    camera.far = 160.0
    add_child(camera)
    camera.make_current()
    model = (load("res://model.scn") as PackedScene).instantiate() as Node3D
    model.set_meta("sera_graphics_outline_category", "part")
    # A packed scene drops the ".." skeleton path, which leaves skinned meshes in the bind pose.
    for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
        if node.skin != null and node.get_parent() is Skeleton3D:
            node.skeleton = NodePath("..")
    model.rotation.y = _front()
    add_child(model)
    for node: Node3D in model.find_children("*", "Node3D", true, false):
        if String(node.name) in ["Sword", "Shield"] and info.weapon:
            weapons.append(node)
        elif node is MeshInstance3D and not info.slots.is_empty():
            if node.has_meta("slot"):
                slotted.get_or_add(node.get_meta("slot"), []).append(node)
            else:
                others.append(node)
    for node: Node3D in model.find_children("*", "MeshInstance3D", true, false):
        (solo if node.has_meta("solo") else body).append(node)
    for node in model.find_children("*", "AnimationPlayer", true, false):
        player = node
        # Moved from _process, so the pose, the turn and the floor change in the same frame.
        player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
    for node: Node3D in model.find_children("*", "Node3D", true, false):
        if node.has_meta("facing"):
            facing.append(node)
    floor_grid = _grid()
    floor_grid.visible = floor_on
    add_child(floor_grid)
    ink = ViewEdges.new()
    add_child(ink)
    _play(info.clips[0].id)
    get_viewport().size_changed.connect(_view)
    var asked := OS.get_cmdline_user_args()
    if not asked.is_empty():
        _still(asked)
    if OS.has_feature("web"):
        window = JavaScriptBridge.get_interface("window")
        callback = JavaScriptBridge.create_callback(_command)
        window.machineCommand = callback
        window.machineReady(JSON.stringify(info))

func _process(delta: float) -> void:
    if player != null and player.is_playing():
        player.advance(delta)
        _carry()
    report += delta
    if window == null or report < 0.1:
        return
    report = 0.0
    var running := player != null and clip != ""
    window.machineState(JSON.stringify({"clip": clip, "part": part, "playing": playing and (not running or player.is_playing()),
        "time": player.current_animation_position if running and player.current_animation != "" else 0.0,
        "length": player.get_animation(clip).length if running else 0.0, "yaw": fposmod(yaw, 360.0)}))

func _play(wanted: String) -> void:
    clip = wanted
    model.transform = Transform3D(Basis(Vector3.UP, _front()), Vector3.ZERO)
    travel = []
    if not solo.is_empty():
        for node in solo:
            node.visible = clip == "solo"
        for node in body:
            node.visible = clip != "solo"
        floor_grid.visible = floor_on and clip != "solo"
    for entry: Dictionary in info.clips:
        if entry.id == wanted:
            travel = entry.get("travel", [])
            var b: Array = entry.box
            box = model.transform * AABB(Vector3(b[0], b[1], b[2]), Vector3(b[3] - b[0], b[4] - b[1], b[5] - b[2]))
            eye = Vector3(entry.eye[0], entry.eye[1], entry.eye[2]) if entry.has("eye") else Vector3.INF
            back = entry.get("back", 60.0)
            sky.background_color = Color(entry.sky) if entry.has("sky") else plain
            if info.get("still", false) or entry.has("pitch"):
                _start_view()
    if player != null and wanted != "":
        player.stop()
        player.play(wanted)
        player.seek(0.0, true)
        if not playing:
            player.pause()
    _carry(true)
    if part != "":
        _show_part(part)
    _view()

## The first look at a clip.
func _start_view() -> void:
    yaw = 30.0
    pitch = 6.0
    zoom = 1.0
    pan = Vector2.ZERO
    for entry: Dictionary in info.clips:
        if entry.id == clip:
            pitch = entry.get("pitch", -4.0 if entry.has("eye") else pitch)

func _front() -> float:
    return PI if int(info.front) < 0 else 0.0

func _carry(restart := false) -> void:
    var at := Transform3D.IDENTITY
    if not travel.is_empty() and player != null and player.current_animation != "":
        var now := player.current_animation_position
        if restart:
            carried = Transform3D.IDENTITY
        elif now < shown_at:
            carried *= _place(INF)
        shown_at = now
        at = carried * _place(now)
    elif not restart:
        return
    model.position.y = at.origin.y
    model.rotation.y = _front() + at.basis.get_euler().y
    var floor_at := Basis(Vector3.UP, _front()) * at.origin
    (floor_grid.material_override as ShaderMaterial).set_shader_parameter("shift", Vector2(fposmod(floor_at.x, 0.5), fposmod(floor_at.z, 0.5)))

func _place(time: float) -> Transform3D:
    var k := 1
    while k < travel.size() - 1 and time > travel[k][0]:
        k += 1
    var a: Array = travel[k - 1]
    var b: Array = travel[k]
    var u := clampf((time - a[0]) / maxf(b[0] - a[0], 0.0001), 0.0, 1.0)
    return Transform3D(Basis(Vector3.UP, deg_to_rad(lerpf(a[4], b[4], u))), Vector3(lerpf(a[1], b[1], u), lerpf(a[2], b[2], u), lerpf(a[3], b[3], u)))

func _command(args: Array) -> void:
    if args.is_empty():
        return
    var value: Variant = args[1] if args.size() > 1 else null
    match str(args[0]):
        "clip":
            playing = true
            _show_part("")
            _play(str(value))
        "play":
            playing = bool(value)
            if player != null and clip != "":
                if playing:
                    var again := player.current_animation == ""
                    player.play(clip)
                    if again:
                        _carry(true)
                else:
                    player.pause()
        "speed":
            if player != null:
                player.speed_scale = clampf(float(value), 0.1, 2.0)
        "seek":
            if player != null and clip != "":
                playing = false
                player.play(clip)
                player.pause()
                var length := player.get_animation(clip).length
                player.seek(minf(clampf(float(value), 0.0, 1.0) * length, length - 0.0001), true)
                _carry(true)
        "part":
            if str(value) != "" and str(value) != part:
                playing = false
                _play(info.clips[0].id)
            _show_part(str(value))
        "weapon":
            armed = bool(value)
            _show_part(part)
        "outline":
            ink.set_contour_enabled(bool(value))
        "floor":
            floor_on = bool(value)
            floor_grid.visible = floor_on and clip != "solo"
        "zoom":
            zoom = clampf(zoom * float(value), 0.6, 8.0)
            _view()
        "view":
            yaw = float(value)
            if not info.get("still", false):
                pitch = 0.0
            _view()
        "reset":
            _start_view()
            _view()

## Only the meshes of one equipment slot, framed on their own bounds. "" is the whole machine.
func _show_part(wanted: String) -> void:
    if part != wanted:
        zoom = 1.0
        pan = Vector2.ZERO
    part = wanted
    for node in others:
        node.visible = part == ""
    for slot: String in slotted:
        for node: Node3D in slotted[slot]:
            node.visible = part == "" or slot == part
    for node in weapons:
        node.visible = armed and part == ""
    _view()

func _frame() -> AABB:
    if part == "":
        return box
    var result := AABB()
    for node: MeshInstance3D in slotted[part]:
        var one := node.global_transform * node.get_aabb()
        result = one if result.size == Vector3.ZERO else result.merge(one)
    return result

func _view() -> void:
    var turn := Basis.from_euler(Vector3(deg_to_rad(-pitch), deg_to_rad(yaw), 0))
    var size := get_viewport().get_visible_rect().size
    var aspect := size.x / maxf(size.y, 1.0)
    for node in facing:
        node.global_basis = turn * (node.get_meta("facing") as Basis)
    if eye != Vector3.INF:
        camera.projection = Camera3D.PROJECTION_PERSPECTIVE
        camera.near = 0.05
        camera.far = 400.0
        # The field of view is the short side of the picture, so a phone held upright still sees some width.
        camera.keep_aspect = Camera3D.KEEP_WIDTH if aspect < 1.0 else Camera3D.KEEP_HEIGHT
        camera.fov = clampf(62.0 / zoom, 8.0, 95.0)
        camera.transform = Transform3D(turn, eye)
        return
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.keep_aspect = Camera3D.KEEP_HEIGHT
    camera.near = 0.01
    camera.far = maxf(160.0, back * 2.0 + 40.0)
    var frame := _frame()
    var lo := Vector2.INF
    var hi := -Vector2.INF
    for k in 8:
        var at := frame.get_endpoint(k)
        var flat := Vector2(at.dot(turn.x), at.dot(turn.y))
        lo = lo.min(flat)
        hi = hi.max(flat)
    camera.size = maxf(hi.y - lo.y, (hi.x - lo.x) / maxf(aspect, 0.1)) * 1.08 / zoom
    camera.transform = Transform3D(turn, turn.x * ((lo.x + hi.x) * 0.5 + pan.x) + turn.y * ((lo.y + hi.y) * 0.5 + pan.y) + turn.z * back)

func _grid() -> MeshInstance3D:
    # A see-through plane, so the outline pass leaves it alone.
    var b: Array = info.clips[0].box
    var reach := maxf(1.4, maxf(b[3] - b[0], b[5] - b[2]) * 0.75)
    var shader := Shader.new()
    shader.code = """shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform float reach = 1.5;
uniform vec2 shift = vec2(0.0);
varying vec2 at;
void vertex() { at = VERTEX.xz; }
void fragment() {
    vec2 cell = (at + shift) / 0.5;
    vec2 edge = abs(fract(cell - 0.5) - 0.5) / max(fwidth(cell), vec2(1e-4));
    float line = 1.0 - min(min(edge.x, edge.y), 1.0);
    ALBEDO = vec3(0.10, 0.17, 0.22);
    ALPHA = (0.10 + 0.32 * line) * (1.0 - smoothstep(0.6, 1.0, length(at) / reach));
}
"""
    var material := ShaderMaterial.new()
    material.shader = shader
    material.set_shader_parameter("reach", reach)
    var plane := PlaneMesh.new()
    plane.size = Vector2.ONE * reach * 2.0
    var node := MeshInstance3D.new()
    node.name = "FloorEffect"
    node.mesh = plane
    node.material_override = material
    node.position.y = -0.004
    return node

## Stills of the same stage: out%d.png width height [bare] clip@time@yaw or part_head@yaw. No floor.
func _still(asked: PackedStringArray) -> void:
    get_window().size = Vector2i(int(asked[1]), int(asked[2]))
    playing = false
    floor_on = "floor" in asked
    floor_grid.visible = floor_on
    armed = not "bare" in asked
    for k in range(3, asked.size()):
        var word := asked[k].split("@")
        if word.size() < 2:
            continue
        if word[0].begins_with("part_"):
            _play(info.clips[0].id)
            _show_part(word[0].trim_prefix("part_"))
        else:
            _show_part("")
            _play(info.clips[int(word[0])].id)
            if player != null and clip != "":
                player.seek(minf(float(word[1]), 0.9999) * player.get_animation(clip).length, true)
                _carry(true)
        yaw = float(word[word.size() - 1])
        for wait in 5:
            await get_tree().process_frame
        _view()
        for wait in 3:
            await get_tree().process_frame
        RenderingServer.force_draw()
        get_viewport().get_texture().get_image().save_png(asked[0] % k)
    get_tree().quit()

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventScreenTouch:
        if event.pressed:
            touches[event.index] = event.position
        else:
            touches.erase(event.index)
    elif event is InputEventScreenDrag and touches.has(event.index):
        var before := touches.values()
        touches[event.index] = event.position
        if touches.size() == 1:
            _orbit(event.relative)
        elif touches.size() == 2:
            var after := touches.values()
            var spread: float = before[0].distance_to(before[1])
            if spread > 8.0:
                zoom = clampf(zoom * after[0].distance_to(after[1]) / spread, 0.6, 8.0)
            _slide((after[0] + after[1] - before[0] - before[1]) * 0.5)
    elif event is InputEventMouseButton:
        if event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
            drag = event.pressed
        elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
            zoom = clampf(zoom * (1.1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / 1.1), 0.6, 8.0)
            _view()
    elif event is InputEventMouseMotion and drag and touches.is_empty():
        if event.button_mask & MOUSE_BUTTON_MASK_RIGHT or event.shift_pressed:
            _slide(event.relative)
        else:
            _orbit(event.relative)

func _orbit(moved: Vector2) -> void:
    var size := get_viewport().get_visible_rect().size
    # From inside, the picture follows the finger; from outside, the camera goes round.
    var step := 220.0 / maxf(minf(size.x, size.y), 1.0) if eye == Vector3.INF else -camera.fov / maxf(minf(size.x, size.y), 1.0)
    yaw -= moved.x * step
    pitch = clampf(pitch + moved.y * step, -85.0, 85.0)
    _view()

func _slide(moved: Vector2) -> void:
    if eye != Vector3.INF:
        return
    var unit := camera.size / maxf(get_viewport().get_visible_rect().size.y, 1.0)
    var limit := Vector2.ONE * _frame().size.length() * 0.5
    pan = (pan + Vector2(-moved.x, moved.y) * unit).clamp(-limit, limit)
    _view()
