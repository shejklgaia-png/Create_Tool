extends RefCounted
## Writes one machine as plain data for make_studio_glb.py (Motion Studio model.glb).
## joints: [{name, parent (index, -1 = top), t, r}] in parent-first order. parts: [{node, at, mesh, materials}].

static func write(folder: String, joints: Array, parts: Array, clips: Dictionary) -> void:
    DirAccess.make_dir_recursive_absolute(folder)
    var data := {"joints": joints, "materials": [], "parts": [], "clips": clips}
    var known := {}
    for part: Dictionary in parts:
        var surfaces := []
        for s: int in part.mesh.get_surface_count():
            var arrays: Array = part.mesh.surface_get_arrays(s)
            var material: Material = part.materials[s]
            if not known.has(material):
                known[material] = data.materials.size()
                data.materials.append(_material(material, folder))
            var index: Variant = arrays[Mesh.ARRAY_INDEX]
            if index == null or index.is_empty():
                index = PackedInt32Array(range(arrays[Mesh.ARRAY_VERTEX].size()))
            surfaces.append({"material": known[material], "position": _pack(arrays[Mesh.ARRAY_VERTEX]),
                "normal": _pack(arrays[Mesh.ARRAY_NORMAL]), "uv": _pack(arrays[Mesh.ARRAY_TEX_UV]), "index": _pack(index)})
        data.parts.append({"node": part.node, "at": place(part.at), "scale": triple(part.at.basis.get_scale()), "surfaces": surfaces})
    var file := FileAccess.open(folder + "/raw.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(data))
    file.close()
    print("DUMP ", folder.get_file(), " joints ", joints.size(), " parts ", parts.size(), " clips ", clips.size())

static func triple(v: Vector3) -> Array:
    return [v.x, v.y, v.z]

static func place(at: Transform3D) -> Array:
    var q := at.basis.get_rotation_quaternion()
    return [at.origin.x, at.origin.y, at.origin.z, q.x, q.y, q.z, q.w]

static func _pack(values: Variant) -> String:
    return "" if values == null else Marshalls.raw_to_base64(values.to_byte_array())

static func _colour(c: Color) -> Array:
    var l := c.srgb_to_linear()
    return [l.r, l.g, l.b, c.a]

static func _material(m: Material, folder: String) -> Dictionary:
    var result := {"tint": [1, 1, 1, 1], "glow": [0, 0, 0], "both_sides": true, "texture": ""}
    var picture: Texture2D
    if m is ShaderMaterial:
        for u: Dictionary in m.shader.get_shader_uniform_list():
            if u.name == "source_tint" and m.get_shader_parameter("source_tint") != null:
                result.tint = _colour(m.get_shader_parameter("source_tint"))
        picture = m.get_shader_parameter("source_texture")
        result.both_sides = not m.shader.resource_path.contains("_back")
        if m.get_shader_parameter("use_vertex_color") == true:
            push_error("vertex colours are not carried")
    elif m is BaseMaterial3D:
        result.tint = _colour(m.albedo_color)
        picture = m.albedo_texture
        result.both_sides = m.cull_mode == BaseMaterial3D.CULL_DISABLED
        if m.emission_enabled:
            var g := _colour(m.emission)
            result.glow = [g[0] * m.emission_energy_multiplier, g[1] * m.emission_energy_multiplier, g[2] * m.emission_energy_multiplier]
    if picture != null:
        var image := picture.get_image()
        if image.is_compressed():
            image.decompress()
        image.clear_mipmaps()
        result.texture = "tex_%s.png" % str(hash(picture.resource_path)).sha256_text().left(8)
        image.save_png(folder + "/" + result.texture)
    return result
