extends "res://machine_registry/bake_weapon.gd"
## 「白色工廠」のメカニカルソードとメカニカルシールド。単体と、同じ版のセラが持った動きを記録する。
## 引数は bake_weapon.gd と同じ: 出力先, ID(コンマ区切り)
const Dress := preload("res://machine_registry/works_dress.gd")
const ITEMS := {"SWORD_WORKS": ["WR04", "sera_white"], "SHIELD_WORKS": ["WL03", "sera_white"],
    "SWORD_MILLION": ["WR04", "sera_white_million"], "SHIELD_MILLION": ["WL03", "sera_white_million"],
    "SWORD_SLIM": ["WR04", "sera_white_slim"], "SHIELD_SLIM": ["WL03", "sera_white_slim"]}
var look := {}
var book := ""

func _bake(out: String, id: String) -> void:
    book = "res://works_gate/models/%s.res" % ITEMS[id][1]
    ready_made = true
    await super(out, ITEMS[id][0])
    Dress.rename(out, id, [])

func _new_rig(ids: Array) -> void:
    await super(ids)
    look = Dress.dress(rig, book)

func _meshes() -> Array:
    return look.meshes.duplicate()

func _row(nodes: Array) -> Array:
    Dress.swing(look.skirts)
    return super(nodes)
