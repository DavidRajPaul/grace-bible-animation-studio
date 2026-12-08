extends Node2D
## Experimental native Bone2D playback of the tested Python pose sampler.
## No texture skinning, production art, or engine migration is claimed.
var skel: Skeleton2D
var chains: Array = []
var poses: Dictionary
var sample_index: int = 0
var elapsed: float = 0.0
var caption: String = ""
var is_hand: bool = false
var body_hip: Vector2
var body_pose: Dictionary
var contacts: Array = []
var feet: Array = []
const SCALE = 190.0
const HEEL = -0.065
const TOE = 0.145
const SOLE = 0.075
var failed: bool = false
var current_mode: int = -1
var lengths: Dictionary = {}
const INK = Color("53382c")
const SKIN = Color("e7ad79")
const CLOTH = Color("ac684b")
const LINEN = Color("e8d4ae")

func _ready() -> void:
    var raw = FileAccess.get_file_as_string("res://poses.json")
    var parsed = JSON.parse_string(raw)
    if not parsed is Dictionary:
        push_error("Generate poses.json with motion.py first")
        get_tree().quit(1)
        return
    poses = parsed
    skel = Skeleton2D.new()
    add_child(skel)
    for i in range(6):
        var chain: Array[Bone2D] = []
        var parent: Node2D = skel
        for j in range(5):
            var bone = Bone2D.new()
            bone.name = "chain_%s_bone_%s" % [i,j]
            parent.add_child(bone)
            bone.set_autocalculate_length_and_angle(false)
            bone.length = 1.0
            bone.bone_angle = 0.0
            bone.rest = Transform2D(0.0, Vector2(1.0 if j else 0.0, 0.0))
            chain.append(bone)
            parent = bone
        chains.append(chain)
    if "--smoke" in OS.get_cmdline_user_args():
        for i in range(615):
            apply_sample(i)
        print("Godot motion smoke: 615 samples; transform checks failed = ", failed)
        get_tree().quit(1 if failed else 0)
        return
    apply_sample(0)

func pt(a: Array) -> Vector2:
    return Vector2(float(a[0]),float(a[1]))

func set_chain(index: int, points: Array[Vector2]) -> void:
    var chain: Array = chains[index]
    if points.is_empty():
        for b in chain:
            b.visible = false
        return
    var fresh: bool = not lengths.has(index)
    if fresh:
        var fresh_sizes: Array[float] = []
        for j in range(points.size()-1):
            fresh_sizes.append(points[j].distance_to(points[j+1]))
        lengths[index] = fresh_sizes
    var sizes: Array = lengths[index]
    for j in range(chain.size()):
        var bone: Bone2D = chain[j]
        bone.visible = j < points.size()
        if j >= points.size():
            continue
        if j == 0:
            bone.position = skel.to_local(points[0])
        else:
            bone.position = Vector2(float(sizes[j-1]),0.0)
        if j < points.size()-1:
            var v: Vector2 = points[j+1]-points[j]
            if absf(v.length()-float(sizes[j])) > 0.01:
                failed = true
            bone.global_rotation = v.angle()
            if fresh:
                bone.length = float(sizes[j])
        if fresh:
            bone.rest = bone.transform
    # Verify after all parents have been updated, not just assigned values.
    for j in range(points.size()):
        var b: Bone2D = chain[j]
        if b.global_position.distance_to(points[j]) > 0.01:
            failed = true
        if j+1 < points.size():
            var next: Bone2D = chain[j+1]
            if absf(b.global_position.distance_to(next.global_position)-b.length)>0.01:
                failed = true

func apply_sample(i: int) -> void:
    var mode: int = 0 if i < 135 else 1
    if mode != current_mode:
        lengths.clear()
        current_mode = mode
    is_hand = mode == 0
    if is_hand:
        var h: Dictionary = poses.hand[i]
        caption = "Finger flexion %d%% — side-view chains" % int(float(h.curl)*100.0)
        for j in range(4):
            var points: Array[Vector2] = []
            for p in h.fingers[j].local:
                points.append(Vector2(350,145+80*j)+pt(p)*3.0)
            set_chain(j,points)
        var thumb: Array[Vector2] = []
        for p in h.thumb:
            thumb.append(Vector2(680,260)+pt(p)*2.0)
        set_chain(4,thumb)
        var empty_body: Array[Vector2] = []
        set_chain(5,empty_body)
    else:
        var group: int = floori(float(i-135)/120.0)
        var g: Dictionary = poses.gaits[group]
        var p: Dictionary = g.frames[(i-135)%120]
        caption = "%s — %.2f m/s" % [g.profile.name,float(g.profile.speed)]
        var root: float = float(p.root)
        body_hip = Vector2(465,470)+(pt(p.hip)-Vector2(root,0))*SCALE
        body_pose = p.body
        var spine: Array[Vector2] = []
        for v in body_pose.points:
            spine.append(Vector2(465,470)+(pt(v)-Vector2(root,0))*SCALE)
        set_chain(5,spine)
        contacts.clear()
        feet.clear()
        for j in range(4):
            var data: Dictionary = p.legs[j] if j<2 else p.arms[j-2]
            var points: Array[Vector2] = []
            for v in data.points:
                points.append(Vector2(465,470)+(pt(v)-Vector2(root,0))*SCALE)
            set_chain(j,points)
            if j<2:
                contacts.append(data.contact)
                feet.append(data)
                var foot_angle: float = deg_to_rad(float(data.pitch))
                var ankle: Vector2 = chains[j][2].global_position
                # Verify actual native bone plus rotated sole points, not ankle-only support.
                for x in [HEEL,TOE]:
                    var point: Vector2 = ankle + Vector2(float(x),SOLE).rotated(foot_angle)*SCALE
                    if point.y > 470.02:
                        failed = true
                if data.contact:
                    var contact: Vector2 = ankle + Vector2(float(data.pivot),SOLE).rotated(foot_angle)*SCALE
                    var expected := Vector2(465+(float(data.anchor)+float(data.pivot)-root)*SCALE,470)
                    if contact.distance_to(expected)>0.02:
                        failed = true
        var empty: Array[Vector2] = []
        set_chain(4,empty)
    queue_redraw()

func _process(delta: float) -> void:
    if poses.is_empty():
        return
    elapsed += delta
    var idx: int = floori(elapsed*30.0)%615
    if idx != sample_index:
        sample_index = idx
        apply_sample(idx)

func paint_chain(i: int, width: float, color: Color) -> void:
    var points := PackedVector2Array()
    for b in chains[i]:
        if b.visible:
            points.append(b.global_position)
    if points.size()<2:
        return
    for j in range(points.size()-1):
        draw_line(points[j],points[j+1],INK,width+4.0,true)
    for p in points:
        draw_circle(p,(width+4.0)/2.0,INK)
    for j in range(points.size()-1):
        draw_line(points[j],points[j+1],color,width,true)
    for p in points:
        draw_circle(p,width/2.0,color)

func _draw() -> void:
    if chains.is_empty():
        return
    draw_string(ThemeDB.fallback_font,Vector2(35,52),caption,HORIZONTAL_ALIGNMENT_LEFT,-1,25,INK)
    if is_hand:
        for i in range(4):
            draw_rect(Rect2(220,128+80*i,131,34),SKIN)
            paint_chain(i,22.0,SKIN)
        paint_chain(4,23.0,SKIN)
    else:
        draw_line(Vector2(50,470),Vector2(910,470),INK,2.0)
        paint_chain(0,20.0,Color("bc845d"))
        paint_chain(1,22.0,SKIN)
        for j in range(2):
            var ankle: Vector2 = chains[j][2].global_position
            if feet.size() <= j:
                continue
            var f: Dictionary = feet[j]
            var pitch: float = deg_to_rad(float(f.pitch))
            var foot_poly := PackedVector2Array()
            for v in [Vector2(HEEL,SOLE),Vector2(HEEL,-0.022),Vector2(0.015,-0.04),Vector2(TOE,0.03),Vector2(TOE,SOLE)]:
                foot_poly.append(ankle+v.rotated(pitch)*SCALE)
            draw_colored_polygon(foot_poly,Color("754e35"))
            if f.contact:
                var contact: Vector2 = ankle+Vector2(float(f.pivot),SOLE).rotated(pitch)*SCALE
                draw_circle(contact+Vector2(0,4),3.0,Color("4c8165"))
        paint_chain(2,19.0,Color("bc845d"))
        var hip: Vector2 = chains[5][0].global_position
        var waist: Vector2 = chains[5][1].global_position
        var chest: Vector2 = chains[5][2].global_position
        var neck: Vector2 = chains[5][3].global_position
        var head: Vector2 = chains[5][4].global_position
        var hem: float = float(body_pose.hem_sway)
        var garment := PackedVector2Array([chest+Vector2(-26,-9),chest+Vector2(25,-9),waist+Vector2(22,0),hip+Vector2(31+hem,42),hip+Vector2(-32+hem,42),waist+Vector2(-23,0)])
        draw_colored_polygon(garment,LINEN)
        draw_colored_polygon(PackedVector2Array([chest+Vector2(-26,-9),chest+Vector2(4,-9),waist+Vector2(1,0),hip+Vector2(-1,-10),hip+Vector2(-25,-10)]),CLOTH)
        draw_line(chest,neck,SKIN,18.0,true)
        draw_circle(head,32.0,SKIN)
        var angle: float = deg_to_rad(float(body_pose.head_pitch))
        draw_circle(head+Vector2(16,-8).rotated(angle),4.0,INK)
        for j in range(4):
            draw_line(chains[5][j].global_position,chains[5][j+1].global_position,Color("56896f"),2.0,true)
        paint_chain(3,21.0,SKIN)
