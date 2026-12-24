extends SceneTree
## How the game itself carries each boss through its clips: runs the real move tables with a still
## opponent and writes [clip second, left, up, ahead, turn(deg)] keys for the Motion Studio.
## args: output folder
const BASE := 1.53
var world: Node3D
var out := {}

func _initialize() -> void:
    await process_frame
    world = Node3D.new()
    root.add_child(world)
    _kite()
    _simple("tusker", {"爪の薙ぎ払い": 11.0, "爪の突き": 12.5, "牙の突き上げ": 7.5, "砲撃": 15.0, "突進": 16.0}, "突進")
    _simple("orblance", {"砲撃": 12.0, "ビーム薙ぎ": 10.0, "跳躍攻撃": 9.0, "ダッシュ突進": 16.0}, "ダッシュ突進")
    for kind in ["H", "B", "G", "I"]:
        _quartet(kind)
    _players()
    var f := FileAccess.open(OS.get_cmdline_user_args()[0] + "/travel_raw.json", FileAccess.WRITE)
    f.store_string(JSON.stringify(out))
    f.close()
    quit()

func _stage(id: String) -> Array:
    var target := Node3D.new()
    world.add_child(target)
    target.position = Vector3(0, BASE, 0)
    var actor: Node3D = load("res://%s_gate/%s_actor.gd" % [id, id]).new()
    if not actor.load_model(BASE):
        push_error("model " + id)
    target.add_child(actor)
    return [target, actor, load("res://%s_gate/%s_moves.gd" % [id, id]).new()]

func _log(id: String, moves: RefCounted, target: Node3D, up: float) -> void:
    var clips: Dictionary = out.get_or_add(id, {})
    var rows: Array = clips.get_or_add(moves.clip, [])
    rows.append([moves.clip_time, target.position.x, up, target.position.z, rad_to_deg(target.rotation.y)])

func _kite() -> void:
    var s := _stage("kite")
    var target: Node3D = s[0]
    var moves: RefCounted = s[2]
    moves.setup(world, target, s[1], Vector3.ZERO)
    moves.set_automatic(false)
    for n: int in moves.MOVES:
        var m: Dictionary = moves.MOVES[n]
        target.position = Vector3(0, BASE, 0)
        target.rotation = Vector3.ZERO
        var goal := Vector3(0, 0, minf((m.range.x + m.range.y) * 0.5, 8.5))
        moves._begin(n)
        for i in 600:
            _log("kite", moves, target, moves.lift)
            moves.advance(1.0 / 60.0, goal, true, true, false)
            if moves.phase != "attack":
                break

func _simple(id: String, gaps: Dictionary, runs: String) -> void:
    var s := _stage(id)
    var target: Node3D = s[0]
    var moves: RefCounted = s[2]
    moves.setup(world, target, s[1])
    moves.begin()
    for key: String in gaps:
        target.position = Vector3(0, BASE, 0)
        target.rotation = Vector3.ZERO
        var goal := Vector3(0, 0, gaps[key])
        # Turn to the line of attack first, as the boss does before it picks the move.
        if key != runs:
            target.rotation.y = moves._heading(moves.MOVES[key], goal)
        moves._begin(key)
        for i in 900:
            _log(id, moves, target, 0.0)
            moves.advance(1.0 / 60.0, goal, false)
            if moves.phase != "attack":
                break

## The four white machines share one set of scripts. The gaps keep the run inside the clip's own dash.
func _quartet(kind: String) -> void:
    var kinds: GDScript = load("res://quartet_gate/quartet_kinds.gd")
    var target := Node3D.new()
    world.add_child(target)
    target.position = Vector3(0, BASE, 0)
    var actor: Node3D = load("res://quartet_gate/quartet_actor.gd").new()
    if not actor.load_model(kind, kinds.clips(kind), BASE):
        push_error("model " + kind)
    target.add_child(actor)
    var moves: RefCounted = load("res://quartet_gate/quartet_moves.gd").new()
    moves.setup(world, target, actor, kinds.KINDS[kind])
    moves.begin()
    for key: String in kinds.KINDS[kind].moves:
        target.position = Vector3(0, BASE, 0)
        target.rotation = Vector3.ZERO
        moves._begin(key)
        for i in 900:
            _log("sera-boss-" + kind.to_lower(), moves, target, 0.0)
            moves.advance(1.0 / 60.0, Vector3(0, 0, 8.0), false)
            if moves.phase != "attack":
                break

func _players() -> void:
    var bake: SceneTree = null
    var rig: Node3D = load("res://scripts/sera_rig.gd").new()
    root.add_child(rig)
    for boost in [false, true]:
        for turn in [0.0, 180.0, 90.0, -90.0]:
            var a := deg_to_rad(turn)
            var v := Vector3.ZERO
            for i in 180:
                v = rig.v107_move_velocity(Vector3(sin(a), 0, -cos(a)) * 4.0625, 4.0625, 1.0 / 60.0, boost)
            print("PLAYER boost ", boost, " heading ", turn, " velocity ", v, " speed ", v.length())
