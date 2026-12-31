extends "res://machine_registry/bake_player.gd"
## Weapons and shields for the shared viewer. Runs like bake_player.gd, inside a copy of the game.
## Records the item on its own ("solo") and in the hands of the standard machine, moved by the live rig.
## args: output folder, comma separated catalog ids (WR06,WL04)
const BODY := "WHT"
## Rig sets whose mesh is not modelled straight up: a half turn, or the lean of the plate, in degrees.
const LEAN := {"A": 180.0, "B": 180.0, "KRG": 18.0}
## Lances thrust instead of slashing.
const LANCES := ["LNC", "LNA", "LNB", "LND", "LNE"]
## Rapiers thrust, sweep, then thrust from a deep coil.
const RAPIERS := ["RPA", "RPB", "RPC"]
const RAPIER_NAMES := {"melee1": "突き", "Melee2": "払い", "Melee3": "溜め突き"}
const HeavySword = preload("res://scripts/sera_wr05.gd")
const Claw = preload("res://scripts/sera_claw.gd")
const Hammer = preload("res://scripts/sera_hammer.gd")
## Pairs of blades, pairs of knuckles, poles (WR45-WR59) and long swords (WR61-WR68) strike with the combo sets the player picks in the game:
## {class: {set: [[clip, label], ...]}}. Every set of the class is recorded. A long sword also has the plain cuts of the
## great swords; those are on the pages of the great swords.
const COMBOS := {
    "TWIN": {"RUSH": [["RUSH_1", "ラッシュ1"], ["RUSH_2", "ラッシュ2"]],
        "QUICK": [["QUICK_1", "クイック1"], ["QUICK_2", "クイック2"], ["QUICK_3", "クイック3"], ["QUICK_4", "クイック4"], ["QUICK_5", "クイック5"]]},
    "FIST": {"STRIKE": [["JAB_R", "ジャブ"], ["STRAIGHT_R", "ストレート"], ["HOOK_R", "フック"], ["UPPER_R", "アッパー"]]},
    "POLE": {"SENBU": [["SENBU_1", "旋武1"], ["SENBU_2", "旋武2"], ["SENBU_3", "旋武3"]],
        "THRUST": [["THRUST_1", "スラスト1"], ["THRUST_2", "スラスト2"], ["THRUST_3", "スラスト3"], ["THRUST_4", "スラスト4"]]},
    "LONG": {"ROYAL": [["ROYAL_1", "ロイヤル1"], ["ROYAL_2", "ロイヤル2"], ["ROYAL_3", "ロイヤル3"]]}}
## Pile bunkers (WR75-WR80) have one combo set of one thrust; the white ones (WR76-WR80) use a row of their own for it (sera_pile_set.gd).
const PileSet = preload("res://scripts/sera_pile_set.gd")
## "Flow", the free combo set of the great swords and long swords. Every move of it follows the first cut, so each clip plays the
## chain from the first cut on, linked at the moment the game takes the next input: [clip id, label, chain].
const FLOWS := [["Claw_0_FLOW_1", "フロウ 袈裟斬り", ["FLOW_1"]], ["Claw_0_FLOW_M", "フロウ 溜め斬り", ["FLOW_1", "FLOW_V_K", "FLOW_H", "FLOW_M"]],
    ["Claw_0_FLOW_U_K", "フロウ 切り上げ", ["FLOW_1", "FLOW_U_K"]], ["Claw_0_FLOW_SR_K", "フロウ 右の2連", ["FLOW_1", "FLOW_SR_K"]],
    ["Claw_0_FLOW_SL_K", "フロウ 左の2連", ["FLOW_1", "FLOW_SL_K"]]]
const NAMES := {"solo": "単体", "wait": "装備", "melee1": "斬撃1", "Melee2": "斬撃2", "Melee3": "斬撃3",
    "Melee_katana": "斬撃1", "Melee_katana2": "斬撃2", "Claw_01": "斬撃1", "Claw_02": "斬撃2", "Claw_03": "斬撃3",
    "Hammer_01": "振り下ろし", "Hammer_02": "かち上げ", "Hammer_03": "叩きつけ", "guard": "ガード", "Bash": "盾殴り"}

var now := ""
var combo_of := {}
var chains := {}

func _bake(out: String, id: String) -> void:
    # A previous greatsword may have finished on FLOW. Start each recording
    # with the normal combo before deciding which strikes and guards it has.
    HandRules.combo_slots = {}
    combo_of.clear()
    chains.clear()
    now = ""
    var spec: Dictionary = Catalog.spec(id)
    var kind := String(spec.slot)
    var item := String(spec.rig_set)
    await _new_rig([BODY, BODY, BODY, BODY, BODY])
    gear.select_part(kind, item, false)
    assert(gear.current_for(kind) == item)
    for i in 60:
        rig._process(1.0 / 60.0)
        if i < 6: # the game measures a new outfit a few frames later
            await process_frame
    var meshes := _meshes()
    var long: bool = item in gear.HandRules.LONGSWORDS
    var claw: bool = Claw.is_claw(item) and not long # a long sword only borrows the moves of the combo sets
    solo = _solo_claws(meshes, item) if claw else _solo(meshes, item, kind)
    shown = {}
    # A katana swaps the blade in the sheath for the one in the hand; keep both and record the swap.
    var katana: bool = gear.HandRules.is_katana(item)
    if katana:
        for m: Node in (gear.katana_drawn_meshes + gear.katana_sheathed_blade_meshes).filter(
                func(one: Node) -> bool: return one.get_meta("sera_equipment_set", "") == item):
            shown[m] = {}
            if not meshes.has(m):
                meshes.append(m)
    var nodes := _chain(meshes)
    var rest := _row(nodes)
    var clips := {"solo": [[rest, rest], 1.0]}
    for m: Node in shown:
        shown[m]["wait"] = [m.is_visible_in_tree()]
    clips["wait"] = await _cycle(nodes, null, false, 60, 480, 100)
    if kind == "weapon_r":
        var strikes: Array = Claw.STRIKES if claw else Hammer.STRIKES if Hammer.is_hammer(item) else HeavySword.CLIPS if gear.HandRules.swings_greatsword(item) else ["Melee_katana", "Melee_katana2"] if katana else ["melee1", "Melee2", "Melee3"]
        var group := "LONG" if long else String(gear.HandRules.ARMS.get(item, ""))
        if group != "":
            strikes = []
            var sets: Dictionary = {"BREACH": [[PileSet.CLIP.get(item, "BREACH_1"), "ブリーチ"]]} if group == "PILE" else COMBOS[group]
            for set_id: String in sets:
                for one: Array in sets[set_id]:
                    strikes.append("Claw_0_" + one[0])
                    combo_of["Claw_0_" + one[0]] = [set_id, one[1]]
        var flowing: String = gear.HandRules.weapon_class(item)
        if "FLOW" in gear.HandRules.COMBO_SETS.get(flowing, []):
            group = flowing
            strikes = Array(strikes).duplicate()
            for one: Array in FLOWS:
                strikes.append(one[0])
                combo_of[one[0]] = ["FLOW", one[1]]
                chains[one[0]] = one[2]
        for strike: String in strikes:
            if combo_of.has(strike) and gear.HandRules.combo_choice(group) != combo_of[strike][0]:
                gear.HandRules.combo_slots = {group: combo_of[strike][0]} # a new dictionary: the game keeps its answers until it is replaced
                _settle()
            for m: Node in shown:
                shown[m][strike] = []
            now = strike
            clips[strike] = _strike(nodes, strike, _lead(nodes, chains.get(strike, [])))
    # A pair of claws also guards and pushes, as a shield does.
    if kind != "weapon_r" or claw:
        rig.start_guard()
        var rows := _run(nodes, 75)
        rig.finish_guard()
        rows.append_array(_run(nodes, 40))
        clips["guard"] = [rows, rows.size() / 60.0]
        _settle()
        rig.start_bash()
        clips["Bash"] = _strike(nodes, "Bash")
    slot_of = {}
    _save(out + "/model.scn", meshes, nodes, rest, clips)
    boxes["solo"] = _solo_box()
    var list := []
    for clip: String in clips:
        var label: String = combo_of[clip][1] if combo_of.has(clip) else "体当たり" if claw and clip == "Bash" else NAMES.get(clip, "")
        if item in LANCES:
            label = label.replace("斬撃", "突き")
        if item in RAPIERS:
            label = RAPIER_NAMES.get(clip, label)
        if label == "":
            label = "斬撃%d" % (HeavySword.CLIPS.find(clip) + 1)
        list.append({"id": clip, "label": label, "loop": clip in ["solo", "wait"], "box": boxes[clip]})
    var file := FileAccess.open(out + "/machine.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"id": id, "front": -1, "slots": [], "weapon": false, "body": BODY, "hand": item if kind == "weapon_r" else hands[0], "shield": item if kind == "weapon_l" else hands[1], "clips": list}))
    file.close()
    file = FileAccess.open(out + "/needs.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(needs.keys()))
    file.close()

func _run(nodes: Array, count: int) -> Array:
    var rows := []
    for i in count:
        rows.append(_row(nodes))
        for m: Node in shown:
            shown[m][now].append(m.is_visible_in_tree())
        rig._process(1.0 / 60.0)
    return rows

## Plays a chain up to its last strike, which it leaves started.
func _lead(nodes: Array, chain: Array) -> Array:
    var rows := []
    for k in chain.size():
        rig.start_strike("Claw_0_" + chain[k])
        if k < chain.size() - 1:
            rows.append_array(_run(nodes, int(rig.twin_arms.clip_info("Claw_0_" + chain[k]).cancel)))
    if chain.is_empty():
        rig.start_strike(now)
    return rows

func _strike(nodes: Array, clip: String, rows: Array = []) -> Array:
    rows.append_array(_run(nodes, roundi(float(rig.animations[clip]["length"]) * 60.0)))
    rig.finish_attack(false, false, true)
    # A hammer swing ends in the air; record the whole way down.
    var back := 40
    if clip in Hammer.STRIKES:
        back = roundi(float(rig.animations[Hammer.BACKS[Hammer.STRIKES.find(clip)]]["length"]) * 60.0) + 12
    elif combo_of.has(clip): # so does every strike of a combo set
        back = roundi(float(rig.animations[clip.replace("Claw_0_", "Claw_Return_")]["length"]) * 60.0) + 12
    elif String(rig.current_clip).begins_with("Katana_noto"): # a katana goes back into its sheath
        back = roundi(float(rig.animations[rig.current_clip]["length"]) * 60.0) + 20
    rows.append_array(_run(nodes, back))
    _settle()
    return [rows, rows.size() / 60.0]

## The item in its own space, stood up with the tip or the top edge upward and its face to the front.
func _solo(meshes: Array, item: String, kind: String) -> Array:
    var mine := []
    for mesh: Variant in gear.available[item].get(kind, []):
        for m: Node in meshes:
            if mesh != null and (m == mesh or mesh.is_ancestor_of(m)):
                mine.append(m)
    assert(not mine.is_empty())
    print("SOLO ", item, " ", mine.map(func(m: Node) -> String: return "%s %s" % [m.name, m.mesh.get_aabb()]))
    var first: Transform3D = mine[0].global_transform.orthonormalized()
    # The viewer turns the model half way round (front -1); turn the item back.
    var stand := Basis(Vector3.UP, PI) * Basis(Vector3.BACK, deg_to_rad(LEAN.get(item, 0.0))) * _stand(mine[0], kind)
    return mine.map(func(m: Node3D) -> Array: return [m, Transform3D(stand, Vector3.ZERO) * first.affine_inverse() * m.global_transform])

## Both claws side by side as the game's own item view lays them out, then back on the hands.
func _solo_claws(meshes: Array, item: String) -> Array:
    rig.claw_arms.present_pair(Transform3D(Basis(Vector3.UP, PI), Vector3.ZERO))
    var mine := []
    for m: Node3D in rig.get_equipment_visible_meshes("weapon_r"):
        assert(meshes.has(m))
        mine.append([m, m.global_transform])
    assert(not mine.is_empty())
    print("SOLO ", item, " ", mine.size())
    for i in 60:
        rig._process(1.0 / 60.0)
    return mine

func _stand(m: MeshInstance3D, kind: String) -> Basis:
    var box := m.mesh.get_aabb()
    var size := box.size
    var middle := box.get_center()
    # Longest side up, thinnest side to the front.
    var up := size.max_axis_index()
    var face := size.min_axis_index()
    var y := Vector3.ZERO
    var z := Vector3.ZERO
    y[up] = (signf(middle[up]) if middle[up] != 0.0 else 1.0) if kind == "weapon_r" else 1.0
    z[face] = 1.0
    return Basis(y.cross(z), y, z).transposed()

func _solo_box() -> Array:
    var all := AABB()
    for item: Array in solo:
        var one: AABB = item[1] * item[0].mesh.get_aabb()
        all = one if all.size == Vector3.ZERO else all.merge(one)
    return [all.position.x, all.position.y, all.position.z, all.end.x, all.end.y, all.end.z]
