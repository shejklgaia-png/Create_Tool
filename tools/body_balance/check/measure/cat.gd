extends SceneTree
const Catalog = preload("res://scripts/sera_prototype_catalog.gd")
func _initialize() -> void:
	var o := {}
	for part: String in Catalog.ORDER:
		var s: Dictionary = Catalog.spec(part)
		if not o.has(s.slot): o[s.slot] = []
		o[s.slot].append([s.rig_set, s.get("name", s.get("title", "")), part])
	print("CAT ", JSON.stringify(o)); print("KEYS ", Catalog.spec(Catalog.ORDER[0]).keys())
	quit()
