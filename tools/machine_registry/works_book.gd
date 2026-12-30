extends RefCounted
## 本編「白色工廠」の形の一覧(works_gate/works_mesh_book.gd)から、関節ごとの形を1枚ずつ取り出す。
## 本編は軽くするために、同じ塗りの部品を1枚にまとめ、輪郭線用の形も機体1体で1枚にしている。
## ここでは関節を1つずつ動かしたいので、まとめる前の形に戻す。頂点の CUSTOM0 に足してある「まとまりの中の番号 ×2048」も外す。
const FLAGS := Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES | (Mesh.ARRAY_CUSTOM_R_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
const STEP := 2048.0


## 機体の塗り。optic = 目、砲口、バイザー。100万最適化版の形には絵の座標(UV)があり、溝とねじを1枚の絵(トリムシート)の向きと濃さで描く
static func paint(book: Resource, optic: bool) -> ShaderMaterial:
    var out := ShaderMaterial.new()
    if (book.groups[0] as ArrayMesh).surface_get_format(0) & Mesh.ARRAY_FORMAT_TEX_UV == 0:
        out.shader = load("res://works_gate/works_machine_optic.gdshader" if optic else "res://works_gate/works_machine.gdshader")
        return out
    if optic:
        out.shader = load("res://works_gate/works_trim_optic.gdshader")
    else:      # 本編にあるのは、部品をまとめて描く版だけ。同じ中身を、部品1つずつの版で使う
        out.shader = Shader.new()
        out.shader.code = "shader_type spatial;\n#define TRIM\n#include \"res://works_gate/works_machine.gdshaderinc\"\n"
    out.set_shader_parameter("trim_sheet", load("res://works_gate/models/trim_sheet.res"))
    return out


## 見た目の形。並びは book.joints と同じ
static func shapes(book: Resource) -> Array[ArrayMesh]:
    var out: Array[ArrayMesh] = []
    for g in book.groups.size():
        var whole: Array = book.groups[g].surface_get_arrays(0)
        var marks: PackedFloat32Array = whole[Mesh.ARRAY_CUSTOM0]
        var size: int = book.group_sizes[g]
        var start := PackedInt32Array()
        var kinds := marks.duplicate()
        for v in marks.size():
            var slot := int(marks[v] / STEP)
            if slot == start.size():      # 部品の頂点は、番号の順に隣どうしで並ぶ
                start.append(v)
            kinds[v] = marks[v] - slot * STEP
        assert(start.size() == size)
        start.append(marks.size())
        whole[Mesh.ARRAY_CUSTOM0] = kinds
        for part in _cut(whole, start):
            var mesh := ArrayMesh.new()
            mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, part, [], {}, FLAGS)
            out.append(mesh)
    for i in range(out.size(), book.joints.size()):      # 残りは、もともと1枚ずつの部品(目、砲口)
        out.append(book.meshes[i])
    return out


## 輪郭線用の形。UV.x = その関節の中の番号(0から)
static func outlines(book: Resource) -> Array[ArrayMesh]:
    var whole: Array = book.ink.surface_get_arrays(0)
    var marks: PackedVector2Array = whole[Mesh.ARRAY_TEX_UV]
    var start := PackedInt32Array()
    var who := PackedInt32Array()      # 頂点は部品ごとに隣どうし。並ぶ順は、番号を付けた時の順で、book.joints とは違う
    for v in marks.size():
        var joint := int(marks[v].y + 0.5)
        if who.is_empty() or who[-1] != joint:
            who.append(joint)
            start.append(v)
        marks[v] = Vector2(marks[v].x - int(book.first[joint]), 0.0)
    assert(who.size() == book.joints.size())
    start.append(marks.size())
    whole[Mesh.ARRAY_TEX_UV] = marks
    var out: Array[ArrayMesh] = []
    out.resize(who.size())
    var parts := _cut(whole, start)
    for k in who.size():
        out[who[k]] = ArrayMesh.new()
        out[who[k]].add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts[k])
    return out


## start = 部品ごとの最初の頂点。最後に全部の数
static func _cut(whole: Array, start: PackedInt32Array) -> Array:
    var count := start.size() - 1
    var orders: Array[PackedInt32Array] = []
    orders.resize(count)
    var order: PackedInt32Array = whole[Mesh.ARRAY_INDEX]
    for t in range(0, order.size(), 3):
        var part := start.bsearch(order[t], false) - 1
        for k in 3:
            orders[part].append(order[t + k] - start[part])
    var total := start[count]
    var out := []
    for part in count:
        var arrays := []
        arrays.resize(Mesh.ARRAY_MAX)
        for kind in Mesh.ARRAY_INDEX:
            if whole[kind] != null:
                var wide: int = whole[kind].size() / total
                arrays[kind] = whole[kind].slice(start[part] * wide, start[part + 1] * wide)
        arrays[Mesh.ARRAY_INDEX] = orders[part]
        out.append(arrays)
    return out
