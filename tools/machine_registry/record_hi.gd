extends "res://machine_registry/bake_player.gd"
func _initialize() -> void:
    Catalog.high_models_only = true
    await super._initialize()
