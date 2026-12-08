extends Node2D
## Native weighted Polygon2D proof. The smoke verifies binding and joint transforms,
## not rasterized skin pixels. The independent CPU diagnostic tests mesh area.
var upper: Bone2D
var lower: Bone2D
var skin: Polygon2D
var elapsed: float = 0.0
var max_bend: float = 90.0
var length_px: float = 110.0

func _ready() -> void:
    var raw = JSON.parse_string(FileAccess.get_file_as_string("res://joint_skin.json"))
    if not raw is Dictionary:
        push_error("Generate joint_skin.json first")
        get_tree().quit(1)
        return
    length_px = float(raw.upper_length)
    max_bend = float(raw.max_bend)
    var rig := Node2D.new()
    add_child(rig)
    rig.position = Vector2(230,370)
    rig.scale = Vector2(2,2)
    var skel := Skeleton2D.new()
    skel.name = "Skeleton"
    rig.add_child(skel)
    upper = Bone2D.new()
    upper.name = "Upper"
    skel.add_child(upper)
    upper.set_autocalculate_length_and_angle(false)
    upper.length = length_px
    upper.bone_angle = 0.0
    upper.rest = upper.transform
    lower = Bone2D.new()
    lower.name = "Lower"
    upper.add_child(lower)
    lower.position = Vector2(length_px,0)
    lower.set_autocalculate_length_and_angle(false)
    lower.length = length_px
    lower.bone_angle = 0.0
    lower.rest = lower.transform
    skin = Polygon2D.new()
    rig.add_child(skin)
    skin.skeleton = skin.get_path_to(skel)
    var verts := PackedVector2Array()
    var weights_a := PackedFloat32Array()
    var weights_b := PackedFloat32Array()
    for p in raw.vertices:
        verts.append(Vector2(float(p[0]),float(p[1])))
    for w in raw.fore_weights:
        weights_a.append(1.0-float(w))
        weights_b.append(float(w))
    var triangles: Array[PackedInt32Array] = []
    for t in raw.triangles:
        triangles.append(PackedInt32Array([int(t[0]),int(t[1]),int(t[2])]))
    skin.polygon = verts
    skin.polygons = triangles
    skin.color = Color("e7ad79")
    skin.add_bone(skel.get_path_to(upper),weights_a)
    skin.add_bone(skel.get_path_to(lower),weights_b)
    # A tip marker is a rigid child; the surface is genuinely bone-weighted.
    var tip := Polygon2D.new()
    lower.add_child(tip)
    tip.position = Vector2(length_px,0)
    tip.polygon = PackedVector2Array([Vector2(-3,-9),Vector2(23,-8),Vector2(30,0),Vector2(23,10),Vector2(-3,10)])
    tip.color = Color("c88b5f")
    if "--skin-smoke" in OS.get_cmdline_user_args():
        await get_tree().process_frame
        var ok: bool = skin.get_bone_count()==2 and skin.polygon.size()==weights_a.size()
        ok = ok and skin.get_node(skin.skeleton)==skel and skel.get_node(skin.get_bone_path(0))==upper and skel.get_node(skin.get_bone_path(1))==lower
        for i in range(weights_a.size()):
            ok = ok and absf(weights_a[i]+weights_b[i]-1.0)<0.00001
        for i in range(91):
            lower.rotation = -deg_to_rad(float(i))
            ok = ok and absf(upper.global_position.distance_to(lower.global_position)-2.0*length_px)<0.01
            var expected: Vector2 = lower.global_position+Vector2(2.0*length_px,0).rotated(lower.global_rotation)
            ok = ok and tip.global_position.distance_to(expected)<0.01
        print("Godot weighted skin smoke: binding and 91 bends passed = ",ok)
        get_tree().quit(0 if ok else 1)

func _process(delta: float) -> void:
    if lower == null or "--skin-smoke" in OS.get_cmdline_user_args():
        return
    elapsed += delta
    lower.rotation = -deg_to_rad(max_bend*(0.5-0.5*cos(PI*elapsed/2.0)))
