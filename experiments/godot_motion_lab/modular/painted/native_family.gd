extends Node2D
# Native indexed textured triangles. Pose geometry is prepared by shared metric solver.
var data: Dictionary = {}
var textures: Dictionary = {}
var mode := "walk"
var index := 0
var elapsed := 0.0
var testing := false

func _ready() -> void:
	var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://mesh_frames.json"))
	if not parsed is Dictionary or parsed.get("schema") != "grace_native_mesh_v1":
		push_error("Missing or invalid mesh data")
		get_tree().quit(1)
		return
	data = parsed
	for key in data["modes"]:
		for frame in data["modes"][key]:
			for cmd in frame["commands"]:
				var path: String = cmd["texture"]
				if not textures.has(path):
					var img := Image.load_from_file("res://textures/" + path + ".png")
					if img == null or img.is_empty():
						push_error("Missing texture: " + path)
						get_tree().quit(1)
						return
					textures[path] = ImageTexture.create_from_image(img)
	testing = "--capture-test" in OS.get_cmdline_user_args()
	queue_redraw()
	if testing:
		call_deferred("capture_test")

func _process(delta: float) -> void:
	if data.is_empty() or testing:
		return
	elapsed += delta
	var count: int = data["modes"][mode].size()
	index = int(elapsed * float(data["fps"])) % count
	if int(elapsed * float(data["fps"])) >= count:
		elapsed = 0.0
		mode = "run" if mode == "walk" else "walk"
		index = 0
	queue_redraw()

func vecs(items: Array) -> PackedVector2Array:
	var arr := PackedVector2Array()
	for v in items:
		arr.append(Vector2(float(v[0]), float(v[1])))
	return arr

func _draw() -> void:
	draw_rect(Rect2(0,0,1200,1080),Color("f2ebda"))
	for j in range(6):
		var x := (j % 3) * 400.0
		var y := floorf(j / 3.0) * 540.0
		draw_rect(Rect2(x+6,y+6,388,528),Color("f9f3e6"))
		draw_line(Vector2(x+18,y+494),Vector2(x+382,y+494),Color("bba98e"),2.0)
	if data.is_empty():
		return
	var frame: Dictionary = data["modes"][mode][index]
	for cmd in frame["commands"]:
		var tex: Texture2D = textures[cmd["texture"]]
		var verts := vecs(cmd["vertices"])
		var uv := vecs(cmd["uv"])
		var idx := PackedInt32Array()
		for k in cmd["indices"]:
			idx.append(int(k))
		var tint := float(cmd["tint"])
		var colors := PackedColorArray()
		colors.resize(verts.size())
		colors.fill(Color(tint,tint,tint,1.0))
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(),idx,verts,colors,uv,PackedInt32Array(),PackedFloat32Array(),tex.get_rid())
	for label in frame["labels"]:
		draw_string(ThemeDB.fallback_font,Vector2(float(label["x"]),float(label["y"])),str(label["name"])+" / "+str(label["mode"]),HORIZONTAL_ALIGNMENT_LEFT,-1,17,Color("4e382d"))

func capture_test() -> void:
	var hashes := []
	for m in ["walk","run"]:
		mode = m
		for i in [0,3,7]:
			index = i
			queue_redraw()
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			var im := get_viewport().get_texture().get_image()
			if im == null or im.is_empty():
				push_error("No native pixels captured")
				get_tree().quit(1)
				return
			# Each tile must contain a substantial number of chromatic foreground pixels.
			for j in range(6):
				var x0 := (j % 3) * 400
				var y0 := (j / 3) * 540
				var colored := 0
				for y in range(y0+70,y0+490,4):
					for x in range(x0+25,x0+375,4):
						var c := im.get_pixel(x,y)
						if maxf(c.r,maxf(c.g,c.b))-minf(c.r,minf(c.g,c.b))>.22 and c.r<.93:
							colored += 1
				if colored < 100:
					push_error("Empty character tile: "+str(j)+" pixels="+str(colored))
					get_tree().quit(1)
					return
			hashes.append(hash(im.get_data()))
			im.save_png("user://native_"+m+"_"+str(i)+".png")
	if hashes[0]==hashes[1] or hashes[1]==hashes[2] or hashes[3]==hashes[4] or hashes[4]==hashes[5]:
		push_error("Native frames do not change")
		get_tree().quit(1)
		return
	print("NATIVE_FAMILY_CAPTURE_OK: 6 frames, 6 populated tiles each, 2 gait modes")
	get_tree().quit(0)
