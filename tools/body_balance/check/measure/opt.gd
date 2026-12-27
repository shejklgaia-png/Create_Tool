extends "res://compat/base.gd"
func _initialize() -> void:
	await process_frame
	await new_rig(["WHT","WHT","WHT","WHT","WHT","AMB","AMB"])
	var o := {}
	for s in SLOTS: o[s] = gear.options_for(s)
	print("OPT ", JSON.stringify(o)); quit()
