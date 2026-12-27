extends SceneTree
## 小分けの pack から後で読んでも、本編の写しで初めから全部読んでも、同じ組が同じ部品と同じ位置で出るかを書き出す(画面なしで動く)。
## 環境変数 OUT=書き出し先 JOBS=[[7つの型式], …]のJSON SETS=型ごとのpackのフォルダ(本編の写しで動かす時は空) LANE=0..3
func _initialize() -> void:
	var view: Node3D = load("res://balance_viewer.gd").new()
	view.lazy = not OS.get_environment("SETS").is_empty()
	root.add_child(view)
	await process_frame
	view.frozen = true
	var out := {}
	var jobs: Array = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("JOBS")))
	var sets := OS.get_environment("SETS")
	for n in jobs.size():
		if n % 4 != int(OS.get_environment("LANE")):
			continue
		var ids: Array = jobs[n]
		for id: String in ids:
			if not sets.is_empty() and FileAccess.file_exists(sets + "/" + id + ".pck"):
				ProjectSettings.load_resource_pack(sets + "/" + id + ".pck", false)
		await view._wear(ids)
		var rows := []
		for clip in ["nexus", "strike2"]:
			view._play(clip)
			for i in (0 if clip == "nexus" else 25):
				view._advance(1.0 / 60.0)
			view.dolls[0].sync()
			for part in view.dolls[0].get_children():
				if part is MeshInstance3D and part.visible:
					var box: AABB = part.transform * part.get_aabb()
					var c := box.get_center()
					rows.append([str(part.mesh.get_faces().size() / 3), snappedf(c.x, 0.0001), snappedf(c.y, 0.0001), snappedf(c.z, 0.0001), snappedf(box.size.length(), 0.0001)])
		rows.sort()
		out["/".join(ids)] = {"worn": ids.map(func(_x: String) -> String: return ""), "rows": rows}
		out["/".join(ids)].worn = view.SLOTS.map(func(s: String) -> String: return view.gear.current_for(s))
	FileAccess.open(OS.get_environment("OUT"), FileAccess.WRITE).store_string(JSON.stringify(out))
	print("WORN DONE ", out.size())
	quit()
