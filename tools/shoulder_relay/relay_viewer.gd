extends "res://balance_viewer.gd"
## 「中継ぎの試作」のビューワー。大きさをそろえた試作の体に、胴と肩の間を埋める部品を付けて見せる。
## 主役(dolls[0])は中継ぎあり、並べる相手(dolls[1])は中継ぎなし。どちらも試作の大きさ。
var on := true
var hold := -1.0 # 手で決めた、肩を外へ出す長さ(m)。負の時は腕ごとの表から
var drop := 0.0
var near := true
var alone := false # 胴と中継ぎだけ
var kits := {} # 開いた胴の中継ぎ。{胴の型式: 部品の組}
var shelf: PackedByteArray # relay.bin。胴ごとに縮めてある
var places := {}
var start := 0

func _ready() -> void:
	super()
	shelf = FileAccess.get_file_as_bytes("res://relay.bin")
	start = 4 + shelf.decode_u32(0)
	places = JSON.parse_string(shelf.slice(4, start).get_string_from_utf8())
	var reach: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://reach.json"))
	for doll in dolls:
		doll.kits = kits
		doll.reach = reach

func want() -> Vector2:
	var book: Dictionary = dolls[0].reach.get(gear.current_for("torso"), {})
	if book.is_empty():
		return Vector2.ZERO
	if hold >= 0.0:
		return Vector2(hold, drop)
	var row: Array = book.arms.get(gear.current_for("arms"), [0, 0, 0])
	return Vector2(row[1], row[2])

## 選ばれた胴の中継ぎだけを開く。
func _open(id: String) -> void:
	if kits.has(id) or not places.has(id):
		return
	var from: int = start + int(places[id][0])
	kits[id] = JSON.parse_string(shelf.slice(from, from + int(places[id][1])).decompress_dynamic(-1, FileAccess.COMPRESSION_GZIP).get_string_from_utf8())

## 胴ごとの、寄って見る時の高さと中心。
func room() -> Dictionary:
	return dolls[0].reach.get(gear.current_for("torso"), {"tall": 0.64, "rise": 0.05})

func close() -> float:
	return clampf(float(room().tall) * 1.25, 1.06, 1.6)

func _dress() -> void:
	_open(gear.current_for("torso"))
	for doll in dolls:
		doll.mix = 1.0
		var parts := ["torso", "relay"] if alone else []
		doll.only = parts
	dolls[0].relay = want() if on else Vector2.ZERO
	dolls[1].relay = Vector2.ZERO

func _again() -> void:
	if rig == null or busy:
		return
	_dress()
	dolls[0]._plates()

func _split() -> float:
	return super() if not alone else 0.0 if not beside else 0.62 * close()

func _frame() -> void:
	if not near and not alone:
		super()
		return
	var rise := float(room().rise)
	tall = close() if not alone else float(room().tall)
	centre = dolls[0].place(rig.get_node("Waist/Torso/Chest")).origin.y + (rise if alone else 0.13 + (rise - 0.05) * 0.4)

func _command(args: Array) -> void:
	var value: Variant = args[1] if args.size() > 1 else null
	match str(args[0]):
		"trial":
			on = bool(value)
			_again()
		"beside":
			beside = bool(value)
			dolls[1].visible = beside
			if beside:
				on = true
			_again()
			_view()
		"reach": # [外へ, 下へ] (m)。外へが負なら自動
			var pair: Array = JSON.parse_string(str(value))
			hold = float(pair[0])
			drop = float(pair[1])
			_again()
		"near", "alone":
			set(str(args[0]), bool(value))
			_again()
			if rig != null and not busy:
				zoom = 1.0
				pan = Vector2.ZERO
				_frame()
				_view()
		_:
			await super(args)
