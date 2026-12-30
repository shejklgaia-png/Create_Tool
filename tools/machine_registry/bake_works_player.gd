extends "res://machine_registry/bake_player.gd"
## 「白色工廠」のセラホワイト。骨組みと動きはセラホワイト(WHT)のまま、形と塗りだけが本編の works_gate の物。
## 引数は bake_player.gd と同じ: 出力先, ID(コンマ区切り)
const Dress := preload("res://machine_registry/works_dress.gd")
const BOOKS := {"WHT_WORKS": "res://works_gate/models/sera_white.res", "WHT_MILLION": "res://works_gate/models/sera_white_million.res",
    "WHT_SLIM": "res://works_gate/models/sera_white_slim.res"}
var look := {}
var book := ""

func _bake(out: String, id: String) -> void:
    book = BOOKS[id]
    ready_made = true
    await super(out, "WHT")
    Dress.rename(out, id, ["head", "torso", "arms", "legs"])

func _new_rig(ids: Array) -> void:
    await super(ids)
    look = Dress.dress(rig, book)

func _meshes() -> Array:
    return look.meshes.duplicate()

func _row(nodes: Array) -> Array:
    Dress.swing(look.skirts)
    return super(nodes)

func _save(path: String, meshes: Array, nodes: Array, rest: Array, clips: Dictionary) -> void:
    slot_of = look.slots
    super(path, meshes, nodes, rest, clips)
