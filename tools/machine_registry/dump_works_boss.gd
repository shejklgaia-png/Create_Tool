extends SceneTree
## 「ビットタラン 白色工廠」の形（本編 works_gate/models/bittaran.res）を、関節ごとに書き出す。本編の複製の中で動かす。
## godot --headless --path 複製 -s res://machine_registry/dump_works_boss.gd -- 出力.json
## 続けて works_boss_glb.py。
func _initialize() -> void:
    var book: Resource = load("res://works_gate/models/bittaran.res")
    var shapes := preload("res://machine_registry/works_book.gd").shapes(book)
    var rows := []
    for i in shapes.size():
        var a: Array = shapes[i].surface_get_arrays(0)
        var row := {"joint": book.joints[i]}
        row["v"] = Marshalls.raw_to_base64((a[Mesh.ARRAY_VERTEX] as PackedVector3Array).to_byte_array())
        row["n"] = Marshalls.raw_to_base64((a[Mesh.ARRAY_NORMAL] as PackedVector3Array).to_byte_array())
        row["c"] = Marshalls.raw_to_base64((a[Mesh.ARRAY_COLOR] as PackedColorArray).to_byte_array())
        row["k"] = Marshalls.raw_to_base64((a[Mesh.ARRAY_CUSTOM0] as PackedFloat32Array).to_byte_array())
        row["i"] = Marshalls.raw_to_base64((a[Mesh.ARRAY_INDEX] as PackedInt32Array).to_byte_array())
        rows.append(row)
    FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE).store_string(JSON.stringify(rows))
    print("BOOK ", rows.size())
    quit()
