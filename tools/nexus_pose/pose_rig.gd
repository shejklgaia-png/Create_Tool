extends "res://scripts/sera_rig.gd"
## Keep the game rig and mounts. Style only the equipped meshes, so WebGL
## doesn't reserve per-instance shader uniforms for the entire game catalog.

func _initialize_equipment_display() -> void:
    equipment_handler = EQUIPMENT_SCRIPT.new()
    equipment_handler.call("setup", self)
    equipment_display_ready = not bones.is_empty()

func style_visible_parts() -> void:
    var inventory: Dictionary = equipment_handler.get("available")
    var visible_parts := {}
    for slot in MaterialShading.BODY_SLOTS:
        var set_id: String = equipment_handler.call("current_for", slot)
        if not visible_parts.has(set_id):
            visible_parts[set_id] = {}
        visible_parts[set_id][slot] = equipment_handler.call("visible_meshes_for", slot)
    equipment_handler.set("available", visible_parts)
    MaterialShading.apply_to_rig(self)
    equipment_handler.set("available", inventory)
