extends "res://preview.gd"
## Weapon-specific selection and framing; canonical SERA renderer stays unchanged.
var weapon_kind: String = "Sword"
var weapon_budget: int = 5000
var shade_enabled: bool = true
var outline_enabled: bool = true
var weapon_catalog: Dictionary = {}
var loaded_resource_path: String = ""
var loaded_triangles: int = 0
var loaded_meshes: int = 0

func _ready() -> void:
    var file := FileAccess.open("res://weapon_catalog.json", FileAccess.READ)
    if file != null:
        weapon_catalog = JSON.parse_string(file.get_as_text())
    super._ready()
    get_viewport().size_changed.connect(_weapon_state)
    yaw = 25.0
    pitch = -12.0
    _select_asset("Sword", 5000)

func _ui() -> void:
    # Native diagnostic window uses the same input behavior without unrelated rig controls.
    pass

func _web_command(args: Array) -> void:
    if args.is_empty():
        return
    var op := str(args[0])
    if op == "asset" and args.size() == 3:
        _select_asset(str(args[1]), int(args[2]))
    elif op == "zoom" and args.size() == 2:
        zoom = clampf(zoom * float(args[1]), 0.25, 4.0)
        _view()
    elif op == "outline" and args.size() == 2:
        outline_enabled = bool(args[1])
        super._web_command(args)
    elif op == "shade" and args.size() == 2:
        shade_enabled = bool(args[1])
        super._web_command(args)
    elif op == "reset":
        yaw = 25.0
        pitch = -12.0
        zoom = 1.0
        pan = Vector2.ZERO
        _view()
    else:
        super._web_command(args)
    _weapon_state()

func _select_asset(kind: String, budget: int) -> void:
    if kind not in ["Sword", "Shield"] or budget not in [5000, 2500, 1000]:
        return
    var path := "res://assets/%s_%d.glb" % [kind, budget]
    if kind == weapon_kind and budget == weapon_budget and loaded_resource_path == path and is_instance_valid(model_root) and loaded_meshes > 0:
        touches.clear()
        drag = false
        zoom = 1.0
        pan = Vector2.ZERO
        _view()
        _weapon_state()
        return
    var scene := load(path) as PackedScene
    if scene == null:
        push_error("Missing weapon asset: " + path)
        return
    var next := scene.instantiate() as Node3D
    if next == null:
        return
    materials.clear()
    flat_materials.clear()
    if is_instance_valid(ink):
        orbit.remove_child(ink)
        ink.queue_free()
    if is_instance_valid(model_root):
        orbit.remove_child(model_root)
        model_root.queue_free()
    model_root = next
    orbit.add_child(model_root)
    var box := AABB()
    var first := true
    loaded_triangles = 0
    loaded_meshes = 0
    for node in model_root.find_children("*", "MeshInstance3D", true, false):
        var mesh := node as MeshInstance3D
        if mesh.mesh == null:
            continue
        loaded_meshes += 1
        var local_box: AABB = model_root.global_transform.affine_inverse() * mesh.global_transform * mesh.get_aabb()
        box = local_box if first else box.merge(local_box)
        first = false
        var originals: Array = []
        for index in range(mesh.mesh.get_surface_count()):
            originals.append(mesh.get_active_material(index))
            var index_count: int = mesh.mesh.surface_get_array_index_len(index)
            var vertex_count: int = mesh.mesh.surface_get_array_len(index)
            loaded_triangles += int((index_count if index_count > 0 else vertex_count) / 3)
        materials[mesh] = originals
    if first:
        push_error("Selected weapon contains no meshes")
        return
    model_root.position -= box.get_center()
    extent = maxf(box.size.x, maxf(box.size.y, box.size.z))
    diameter = box.size.length()
    model_root.set_meta("sera_graphics_outline_category", "part")
    ink = ViewEdges.new()
    orbit.add_child(ink)
    ink.set_contour_enabled(outline_enabled)
    _shade(shade_enabled)
    weapon_kind = kind
    weapon_budget = budget
    loaded_resource_path = scene.resource_path
    touches.clear()
    drag = false
    zoom = 1.0
    pan = Vector2.ZERO
    _view()
    _weapon_state()

func _view() -> void:
    if not is_instance_valid(camera) or not is_instance_valid(model_root):
        return
    orbit.rotation_degrees = Vector3(pitch, yaw, 0.0)
    orbit.position = Vector3(pan.x, pan.y, 0.0)
    var box := AABB()
    var first := true
    for node in model_root.find_children("*", "MeshInstance3D", true, false):
        var mesh := node as MeshInstance3D
        if mesh.mesh == null:
            continue
        var item: AABB = mesh.global_transform * mesh.get_aabb()
        box = item if first else box.merge(item)
        first = false
    if first:
        return
    var screen := get_viewport().get_visible_rect().size
    var aspect := screen.x / maxf(screen.y, 1.0)
    camera.size = maxf(box.size.y, box.size.x / maxf(aspect, 0.1)) * 1.22 / zoom
    camera.size = maxf(camera.size, extent * 0.18)
    camera.v_offset = 0.0

func _weapon_state() -> void:
    if web_window == null:
        return
    var key := "%s_%d" % [weapon_kind, weapon_budget]
    var entry: Dictionary = weapon_catalog.get(key, {})
    var viewport_size := get_viewport().get_visible_rect().size
    var state := {
        "kind": weapon_kind, "budget": weapon_budget,
        "triangles": entry.get("triangles", 0),
        "quads": entry.get("quads", 0),
        "sha256": entry.get("sha256", ""),
        "loaded_resource_path": loaded_resource_path,
        "loaded_triangles": loaded_triangles, "loaded_meshes": loaded_meshes,
        "viewport_size": [viewport_size.x, viewport_size.y],
        "pan": [pan.x, pan.y],
        "yaw": yaw, "pitch": pitch, "zoom": zoom,
        "outline": outline_enabled, "shade": shade_enabled
    }
    web_window.seraWeaponState(JSON.stringify(state))

func _unhandled_input(event: InputEvent) -> void:
    super._unhandled_input(event)
    if event is InputEventMouseMotion or event is InputEventScreenDrag or event is InputEventMouseButton:
        _weapon_state()
