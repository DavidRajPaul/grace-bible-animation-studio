extends Node2D
var frames: Array = []
var textures: Dictionary = {}
var sprites: Dictionary = {}
var garment: Polygon2D
var caption: Label
var elapsed := 0.0
var fps := 30.0

func vecs(items: Array) -> PackedVector2Array:
	var result := PackedVector2Array()
	for v in items:
		result.append(Vector2(float(v[0]), float(v[1])))
	return result

func _ready() -> void:
	var data = JSON.parse_string(FileAccess.get_file_as_string("res://poses.json"))
	caption = Label.new()
	caption.position = Vector2(24, 20)
	caption.add_theme_color_override("font_color", Color("4c3527"))
	caption.add_theme_font_size_override("font_size", 24)
	caption.z_index = 100
	add_child(caption)
	if not data is Dictionary:
		caption.text = "Missing private pose data"
		set_process(false)
		return
	frames = data["frames"]
	fps = float(data["fps"])
	if frames.is_empty():
		set_process(false)
		return
	garment = Polygon2D.new()
	garment.texture = load("res://assets/continuous.png")
	garment.polygon = vecs(frames[0]["vertices"])
	garment.uv = vecs(data["uv"])
	var triangles: Array = []
	for tri in data["triangles"]:
		var indices := PackedInt32Array()
		for index in tri:
			indices.append(int(index))
		triangles.append(indices)
	garment.polygons = triangles
	add_child(garment)
	for frame in frames:
		for layer in frame["layers"]:
			var asset: String = layer["asset"]
			if not textures.has(asset):
				textures[asset] = load("res://assets/" + asset + ".png")
			var key: String = layer["name"]
			if not sprites.has(key):
				var sprite := Sprite2D.new()
				sprite.centered = false
				add_child(sprite)
				sprites[key] = sprite
	apply_frame(0)

func _draw() -> void:
	draw_rect(Rect2(0, 0, 960, 640), Color("f4ebd8"))
	draw_rect(Rect2(0, 570, 960, 70), Color("ddceaf"))
	draw_line(Vector2(0, 570), Vector2(960, 570), Color("ae9673"), 2.0)

func _process(delta: float) -> void:
	if frames.is_empty():
		return
	elapsed += delta
	apply_frame(int(elapsed * fps) % frames.size())

func apply_frame(index: int) -> void:
	var f: Dictionary = frames[index]
	for sprite in sprites.values():
		sprite.visible = false
	var order := 1
	var cloth_order := int(f["garment_z"])
	garment.polygon = vecs(f["vertices"])
	garment.z_index = cloth_order
	for layer in f["layers"]:
		if order == cloth_order:
			order += 1
		var sprite: Sprite2D = sprites[layer["name"]]
		var a: Array = layer["m"]
		sprite.texture = textures[layer["asset"]]
		sprite.transform = Transform2D(Vector2(a[0], a[3]), Vector2(a[1], a[4]), Vector2(a[2], a[5]))
		sprite.modulate = Color(0.78, 0.78, 0.78) if layer["far"] else Color.WHITE
		sprite.z_index = order
		sprite.visible = true
		order += 1
	caption.text = "Grace v0.7C — connected garment\n" + str(f["gait"])
