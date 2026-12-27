extends SceneTree
## 型ごとの pack を作る(作業プロジェクトの中で動かす)。引数: 出力フォルダ sources.json({型式: [ファイルのパス]})
## 本編は使う型の GLB だけを後から読むので、GLB と絵を1型ずつ分けておけば、ページは選ばれた型だけを受け取れる。
func _initialize() -> void:
	var asked := OS.get_cmdline_user_args()
	var sources: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(asked[1]))
	var book := {}
	for id: String in sources:
		var pack := PCKPacker.new()
		assert(pack.pck_start(asked[0] + "/" + id + ".pck") == OK)
		var todo: Array[String] = []
		for path: String in sources[id]:
			todo.append("res://" + path)
		var held := {}
		while not todo.is_empty():
			var path: String = todo.pop_back()
			if held.has(path):
				continue
			var note := ConfigFile.new()
			if not FileAccess.file_exists(path + ".import"): # 取り込まずに、そのまま読むファイル
				assert(FileAccess.file_exists(path), path)
				held[path] = path
				pack.add_file(path, path)
				continue
			assert(note.load(path + ".import") == OK, path)
			var real: String = note.get_value("remap", "path")
			held[path] = real
			pack.add_file(path + ".import", path + ".import")
			pack.add_file(real, real)
			for d in ResourceLoader.get_dependencies(path):
				todo.append(d.get_slice("::", 2) if "::" in d else d)
		assert(pack.flush() == OK)
		book[id] = held.keys()
	FileAccess.open(asked[0] + "/files.json", FileAccess.WRITE).store_string(JSON.stringify(book))
	print("SET PACKS ", book.size())
	quit()
