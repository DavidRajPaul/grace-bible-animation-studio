extends Node2D
## Native adapter for independently drawn SVG slots. Experimental rigid sprite binding.
var data: Dictionary
var rigs: Array[Dictionary] = []
var tick: int = -1
var elapsed: float = 0.0
var failed: bool = false

func _ready() -> void:
    var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://modular_poses.json"))
    if not parsed is Dictionary:
        push_error("Generate modular_poses.json using modular/components.py")
        get_tree().quit(1)
        return
    data = parsed
    for actor in data.actors:
        var skeleton := Skeleton2D.new()
        add_child(skeleton)
        var nodes: Dictionary = {}
        var pelvis := Bone2D.new()
        pelvis.name = "pelvis"
        skeleton.add_child(pelvis)
        pelvis.set_autocalculate_length_and_angle(false)
        pelvis.length = 1.0
        pelvis.rest = Transform2D.IDENTITY
        nodes["pelvis"] = pelvis
        var pending: Array = actor.parts.keys()
        while not pending.is_empty():
            var progress: bool = false
            for key in pending.duplicate():
                var part: Dictionary = actor.parts[key]
                if not nodes.has(part.parent):
                    continue
                var bone := Bone2D.new()
                bone.name = key
                nodes[part.parent].add_child(bone)
                bone.set_autocalculate_length_and_angle(false)
                bone.length = 1.0
                bone.rest = Transform2D.IDENTITY
                nodes[key] = bone
                var img := Image.new()
                if img.load_svg_from_string(part.svg) != OK:
                    push_error("Cannot decode slot " + key)
                    get_tree().quit(1)
                    return
                var sprite := Sprite2D.new()
                sprite.texture = ImageTexture.create_from_image(img)
                sprite.centered = false
                sprite.position = Vector2(float(part.box[0]), float(part.box[1]))
                sprite.z_as_relative = false
                sprite.z_index = int(part.z) + 1
                bone.add_child(sprite)
                pending.erase(key)
                progress = true
            if not progress:
                push_error("Cyclic or missing part parent")
                get_tree().quit(1)
                return
        rigs.append(nodes)
    if "--modular-smoke" in OS.get_cmdline_user_args():
        for i in range(360):
            apply_frame(i)
        print("Modular sprite smoke: 720 actor poses; checks passed = ", not failed)
        get_tree().quit(1 if failed else 0)
        return
    apply_frame(0)

func apply_frame(i: int) -> void:
    var clip: Dictionary = data.clips[floori(float(i)/90.0)]
    var frame: Array = clip.frames[i%90]
    for j in range(rigs.size()):
        var rig: Dictionary = rigs[j]
        var pose: Dictionary = frame[j]
        # Node insertion order is parent-first. Apply global pose to hierarchy.
        for key in rig:
            var v: Array = pose[key]
            var bone: Bone2D = rig[key]
            bone.global_position = Vector2(float(v[0]),float(v[1]))
            bone.global_rotation = deg_to_rad(float(v[2]))
        for key in rig:
            var v: Array = pose[key]
            var bone: Bone2D = rig[key]
            if bone.global_position.distance_to(Vector2(float(v[0]),float(v[1]))) > 0.02 or absf(angle_difference(bone.global_rotation,deg_to_rad(float(v[2])))) > 0.001:
                failed = true
    queue_redraw()

func _process(delta: float) -> void:
    if data.is_empty() or rigs.is_empty():
        return
    elapsed += delta
    var i: int = floori(elapsed*30.0)%360
    if i != tick:
        tick = i
        apply_frame(i)

func _draw() -> void:
    draw_rect(Rect2(0,0,1024,576),Color("f4e9d4"))
    draw_rect(Rect2(0,465,1024,111),Color("ded1ae"))
    draw_line(Vector2(0,465),Vector2(1024,465),Color("a99a7d"),2)
    draw_string(ThemeDB.fallback_font,Vector2(30,45),"Modular artwork / shared skeletal motion",HORIZONTAL_ALIGNMENT_LEFT,-1,24,Color("52382d"))
