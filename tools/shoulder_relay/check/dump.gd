extends RefCounted
## 着けている部品の形、UV、材質、絵を、胸の座標で書き出す。中継ぎを胴に合わせて作る時に使う。ビューワーの静止画の jobs に dump: 経路 を書き、この1枚を res://dump.gd に置く。
static func write(doll: Node3D, path: String) -> void:
	var chest: Transform3D = doll.place(doll.rig.get_node("Waist/Torso/Chest"))
	var out := {"parts": [], "joints": {}, "materials": {}}
	for j in ["Neck", "Neck/Head", "Shoulder_L", "Shoulder_R"]:
		var at: Vector3 = chest.affine_inverse() * doll.place(doll.rig.get_node("Waist/Torso/Chest/" + j)).origin
		out.joints[j] = [at.x, at.y, at.z]
	for i in doll._src.size():
		var copy: MeshInstance3D = doll._copy[i]
		if copy == null or not copy.visible: continue
		var t: Transform3D = chest.affine_inverse() * copy.transform
		for k in copy.mesh.get_surface_count():
			var a: Array = copy.mesh.surface_get_arrays(k)
			var m: Material = copy.material_override if copy.material_override != null else copy.get_active_material(k)
			var id := str(m.get_instance_id()) if m != null else "0"
			if not out.materials.has(id) and m != null:
				var info := {"class": m.get_class(), "name": m.resource_name, "path": m.resource_path}
				if m is BaseMaterial3D:
					info.merge({"albedo": m.albedo_color.to_html(), "vertex": m.vertex_color_use_as_albedo, "metallic": m.metallic, "roughness": m.roughness, "emission": m.emission_enabled})
					if m.albedo_texture != null:
						var im: Image = m.albedo_texture.get_image()
						if im.is_compressed(): im.decompress()
						im.save_png(path + "_" + id + ".png"); info.texture = path + "_" + id + ".png"
				elif m is ShaderMaterial:
					info.shader = m.shader.resource_path
					for u in m.shader.get_shader_uniform_list():
						var v: Variant = m.get_shader_parameter(u.name)
						if v is Texture2D:
							var im: Image = v.get_image()
							if im != null:
								if im.is_compressed(): im.decompress()
								im.save_png(path + "_" + id + "_" + u.name + ".png"); v = path + "_" + id + "_" + u.name + ".png"
						info[u.name] = str(v)
				out.materials[id] = info
			var v := PackedFloat32Array(); var idx: Variant = a[Mesh.ARRAY_INDEX]; var n: int = idx.size() if idx != null and idx.size() > 0 else a[Mesh.ARRAY_VERTEX].size()
			var uv: Variant = a[Mesh.ARRAY_TEX_UV]; var co: Variant = a[Mesh.ARRAY_COLOR]
			for q in n:
				var w: int = idx[q] if idx != null and idx.size() > 0 else q
				var p: Vector3 = t * a[Mesh.ARRAY_VERTEX][w]; var u: Vector2 = uv[w] if uv != null and uv.size() > 0 else Vector2.ZERO; var c: Color = co[w] if co != null and co.size() > 0 else Color.WHITE
				v.append_array([p.x, p.y, p.z, u.x, u.y, c.r, c.g, c.b])
			out.parts.append({"slot": doll._own[i], "name": String(copy.name), "surface": k, "material": id, "data": Marshalls.raw_to_base64(v.to_byte_array())})
	var f := FileAccess.open(path + ".json", FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close()
