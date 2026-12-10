"""
Grace Studio 3D — Reproducible Stylized Character & Wardrobe Asset Generator (Blender 3.4+)

Generates 100% original, CC0, Style-1 Cel-Shaded Toon 3D modular GLB assets:
- 6 distinct anatomical character archetypes (adult_male, adult_female, child_boy,
  child_girl, elder_male, elder_female), smoothly skinned to the 19 canonical
  Grace Studio bones with body-zone culling meshes and full body + facial morphs.
- Shared-skeleton garments (top_tunic, bottom_trousers, robe_mantle, robe_full,
  footwear_sandals) per archetype with synchronized belly/shoulderWidth/chestBuild/hipWidth
  shape keys and leg-separated hem weighting.
- Head-local modular hair (hair_long, hair_short, hair_braids, hair_updo),
  beards (beard_full, beard_short), and headwear (hat_headband, hat_veil)
  with articulated sb_hair_* and sb_cloth_* SpringBone chains.

Run headless:
    blender --background --python web-studio-3d/blender/generate_grace_assets.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "assets"))

BODY_MORPHS = ["belly", "shoulderWidth", "chestBuild", "hipWidth"]
FACE_MORPHS = ["jawWidth", "age"]
EXPRESSION_MORPHS = [
    "happy", "sad", "angry", "surprised",
    "aa", "ee", "ih", "oh", "ou", "blink",
]

CANONICAL_BONES = [
    "Hips", "Spine", "Chest", "Neck", "Head",
    "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
]

ARCHETYPE_PROFILES = {
    "adult_male": dict(
        height=1.76, head_scale=1.00, shoulder_w=0.205, chest_d=0.122,
        waist_w=0.144, waist_d=0.104, hip_w=0.164, hip_d=0.114,
        arm_r=0.047, leg_r=0.070, jaw_w=0.98, brow_strong=0.85,
        stoop=0.0, eye_scale=1.05, neck_r=0.054,
    ),
    "adult_female": dict(
        height=1.64, head_scale=0.96, shoulder_w=0.172, chest_d=0.116,
        waist_w=0.118, waist_d=0.092, hip_w=0.176, hip_d=0.116,
        arm_r=0.039, leg_r=0.064, jaw_w=0.84, brow_strong=0.50,
        stoop=0.0, eye_scale=1.15, neck_r=0.045,
    ),
    "child_boy": dict(
        height=1.20, head_scale=1.16, shoulder_w=0.140, chest_d=0.092,
        waist_w=0.115, waist_d=0.088, hip_w=0.122, hip_d=0.092,
        arm_r=0.036, leg_r=0.050, jaw_w=0.88, brow_strong=0.45,
        stoop=0.0, eye_scale=1.22, neck_r=0.043,
    ),
    "child_girl": dict(
        height=1.16, head_scale=1.16, shoulder_w=0.132, chest_d=0.088,
        waist_w=0.108, waist_d=0.084, hip_w=0.120, hip_d=0.090,
        arm_r=0.033, leg_r=0.048, jaw_w=0.82, brow_strong=0.40,
        stoop=0.0, eye_scale=1.25, neck_r=0.040,
    ),
    "elder_male": dict(
        height=1.67, head_scale=1.00, shoulder_w=0.188, chest_d=0.120,
        waist_w=0.152, waist_d=0.115, hip_w=0.162, hip_d=0.114,
        arm_r=0.043, leg_r=0.064, jaw_w=0.96, brow_strong=1.00,
        stoop=0.028, eye_scale=0.98, neck_r=0.052,
    ),
    "elder_female": dict(
        height=1.56, head_scale=0.97, shoulder_w=0.162, chest_d=0.112,
        waist_w=0.135, waist_d=0.105, hip_w=0.168, hip_d=0.114,
        arm_r=0.037, leg_r=0.059, jaw_w=0.86, brow_strong=0.60,
        stoop=0.030, eye_scale=1.02, neck_r=0.044,
    ),
}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba=(0.8, 0.7, 0.6, 1.0)):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = 0.95
            bsdf.inputs["Specular"].default_value = 0.0
    return mat


def compute_skeleton_joints(p):
    """Canonical bone head/tail coordinates in Blender Z-up, -Y forward space."""
    h = p["height"]
    s = h / 1.76
    stoop = p["stoop"]
    sh_x = p["shoulder_w"]
    hip_x = p["hip_w"] * 0.56

    hips = Vector((0.0, 0.0, 0.91 * s))
    spine = Vector((0.0, -0.005 * s, 1.04 * s))
    chest = Vector((0.0, -0.01 * s - stoop * 0.4, 1.24 * s))
    neck = Vector((0.0, -0.015 * s - stoop, 1.435 * s))
    head = Vector((0.0, -0.018 * s - stoop * 1.15, 1.525 * s))
    head_top = Vector((0.0, -0.018 * s - stoop * 1.15, 1.525 * s + 0.23 * s * p["head_scale"]))

    joints = {
        "Hips": (hips, spine, None),
        "Spine": (spine, chest, "Hips"),
        "Chest": (chest, neck, "Spine"),
        "Neck": (neck, head, "Chest"),
        "Head": (head, head_top, "Neck"),
    }

    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        sh_head = Vector((d * 0.055 * s, -0.01 * s - stoop * 0.6, 1.385 * s))
        uarm_head = Vector((d * sh_x, -0.01 * s - stoop * 0.6, 1.375 * s))
        larm_head = Vector((d * (sh_x + 0.085 * s), 0.01 * s - stoop * 0.4, 1.11 * s))
        hand_head = Vector((d * (sh_x + 0.145 * s), -0.015 * s - stoop * 0.2, 0.865 * s))
        hand_tip = Vector((d * (sh_x + 0.175 * s), -0.025 * s - stoop * 0.2, 0.74 * s))

        uleg_head = Vector((d * hip_x, 0.0, 0.885 * s))
        lleg_head = Vector((d * (hip_x * 0.96), -0.005 * s, 0.475 * s))
        foot_head = Vector((d * (hip_x * 0.94), 0.015 * s, 0.082 * s))
        foot_tip = Vector((d * (hip_x * 0.94), -0.115 * s, 0.032 * s))

        joints[f"{side}Shoulder"] = (sh_head, uarm_head, "Chest")
        joints[f"{side}UpperArm"] = (uarm_head, larm_head, f"{side}Shoulder")
        joints[f"{side}LowerArm"] = (larm_head, hand_head, f"{side}UpperArm")
        joints[f"{side}Hand"] = (hand_head, hand_tip, f"{side}LowerArm")
        joints[f"{side}UpperLeg"] = (uleg_head, lleg_head, "Hips")
        joints[f"{side}LowerLeg"] = (lleg_head, foot_head, f"{side}UpperLeg")
        joints[f"{side}Foot"] = (foot_head, foot_tip, f"{side}LowerLeg")

    return joints


def build_armature(name, joints):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm_data.edit_bones
    created = {}
    for bname in CANONICAL_BONES:
        head, tail, parent = joints[bname]
        eb = ebones.new(bname)
        eb.head = head
        eb.tail = tail
        eb.roll = 0.0
        created[bname] = eb
    for bname in CANONICAL_BONES:
        _, _, parent = joints[bname]
        if parent and parent in created:
            created[bname].parent = created[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def add_loft_rings(bm, rings, close_u=True, cap_bottom=False, cap_top=False):
    n_rings = len(rings)
    n_seg = len(rings[0])
    v_rings = []
    for ring in rings:
        v_rings.append([bm.verts.new(pt) for pt in ring])
    for r in range(n_rings - 1):
        r0 = v_rings[r]
        r1 = v_rings[r + 1]
        count = n_seg if close_u else n_seg - 1
        for i in range(count):
            j = (i + 1) % n_seg
            try:
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                pass
    if cap_bottom:
        center = sum(rings[0], Vector((0, 0, 0))) / n_seg
        vc = bm.verts.new(center)
        for i in range(n_seg):
            j = (i + 1) % n_seg
            try:
                bm.faces.new((v_rings[0][j], v_rings[0][i], vc))
            except ValueError:
                pass
    if cap_top:
        center = sum(rings[-1], Vector((0, 0, 0))) / n_seg
        vc = bm.verts.new(center)
        for i in range(n_seg):
            j = (i + 1) % n_seg
            try:
                bm.faces.new((v_rings[-1][i], v_rings[-1][j], vc))
            except ValueError:
                pass
    return v_rings


def limb_ring(center, axis, rx, ry, n=16, twist=0.0):
    z_dir = axis.normalized()
    ref = Vector((0, -1, 0)) if abs(z_dir.dot(Vector((0, -1, 0)))) < 0.92 else Vector((1, 0, 0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    pts = []
    for i in range(n):
        a = (2.0 * math.pi * i) / n + twist
        pt = center + x_dir * (math.cos(a) * rx) + y_dir * (math.sin(a) * ry)
        pts.append(pt)
    return pts


def finalize_mesh(name, bm, mat, smooth=True, subdiv=0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if subdiv > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subdiv
        mod.render_levels = subdiv
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def assign_weights_by_fn(obj, arm_obj, weight_fn):
    for b in arm_obj.data.bones:
        if b.name not in obj.vertex_groups:
            obj.vertex_groups.new(name=b.name)
    for v in obj.data.vertices:
        weights = weight_fn(v.co)
        items = sorted([(k, w) for k, w in weights.items() if w > 1e-4], key=lambda x: -x[1])[:4]
        total = sum(w for _, w in items)
        if total <= 1e-6:
            items = [("Hips", 1.0)]
            total = 1.0
        for bname, w in items:
            obj.vertex_groups[bname].add([v.index], w / total, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def add_body_morphs(obj, p, joints):
    s = p["height"] / 1.76
    hips_z = joints["Hips"][0].z
    spine_z = joints["Spine"][0].z
    chest_z = joints["Chest"][0].z
    sh_z = joints["LeftUpperArm"][0].z

    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)

    for mname in BODY_MORPHS:
        sk = obj.shape_key_add(name=mname, from_mix=False)
        for i, v in enumerate(obj.data.vertices):
            co = v.co.copy()
            dx, dy, dz = 0.0, 0.0, 0.0
            if mname == "belly":
                w_z = math.exp(-((co.z - (spine_z - 0.01 * s)) / (0.14 * s)) ** 2)
                w_x = math.exp(-((co.x) / (0.24 * s)) ** 2)
                front = 1.0 if co.y < 0 else 0.28
                dy = -0.105 * s * w_z * w_x * front
                dx = math.copysign(0.045 * s, co.x) * w_z * min(1.0, abs(co.x) / (0.12 * s))
            elif mname == "shoulderWidth":
                w_z = math.exp(-((co.z - sh_z) / (0.15 * s)) ** 2)
                if abs(co.x) > 0.04 * s:
                    dx = math.copysign(0.052 * s, co.x) * w_z * min(1.0, abs(co.x) / (0.18 * s))
            elif mname == "chestBuild":
                w_z = math.exp(-((co.z - (chest_z + 0.04 * s)) / (0.15 * s)) ** 2)
                w_x = math.exp(-((co.x) / (0.24 * s)) ** 2)
                front = 1.0 if co.y < 0 else 0.45
                dy = -0.055 * s * w_z * w_x * front
                dx = math.copysign(0.032 * s, co.x) * w_z * min(1.0, abs(co.x) / (0.14 * s))
            elif mname == "hipWidth":
                w_z = math.exp(-((co.z - (hips_z - 0.03 * s)) / (0.16 * s)) ** 2)
                if abs(co.x) > 0.02 * s:
                    dx = math.copysign(0.048 * s, co.x) * w_z * min(1.0, abs(co.x) / (0.14 * s))
                dy = math.copysign(0.025 * s, co.y) * w_z * math.exp(-((co.x) / (0.22 * s)) ** 2)
            sk.data[i].co = co + Vector((dx, dy, dz))


# =============================================================================
# 1. ANATOMICAL STYLIZED HEAD + EXPRESSIVE FACE + EYES + BROWS
# =============================================================================

def build_head_and_face(p, joints, arm_obj, mats):
    """Build smooth classic-animated-film head, sculpted nose, clean almond eyes, brows, mouth."""
    s = p["height"] / 1.76
    hs = p["head_scale"] * s
    hc = joints["Head"][0] + Vector((0.0, 0.0, 0.115 * hs))
    jaw_w = p["jaw_w"]

    # Smooth convex-friendly stylized oval cranium & jaw (zero harsh recesses that tear ink hulls!)
    bm = bmesh.new()
    n_u = 32
    n_v = 22
    rings = []
    for iv in range(1, n_v):
        t = iv / n_v
        phi = (t - 0.5) * math.pi
        z_local = math.sin(phi) * 0.116 * hs
        r_sph = math.cos(phi)

        # Clean classic animated-film oval silhouette (wider crown, gentle tapered jaw/chin)
        if t < 0.46:
            tl = t / 0.46
            rx = (0.042 + 0.042 * (tl ** 0.72)) * jaw_w * hs
            ry = (0.056 + 0.038 * (tl ** 0.70)) * hs
        else:
            th = (t - 0.46) / 0.54
            rx = (0.084 * math.cos(th * math.pi * 0.49) + 0.008 * math.sin(th * math.pi)) * hs
            ry = (0.094 * math.cos(th * math.pi * 0.49) + 0.010 * math.sin(th * math.pi)) * hs

        ring = []
        for iu in range(n_u):
            theta = (2.0 * math.pi * iu) / n_u
            cx = math.cos(theta)
            cy = math.sin(theta)
            x = cx * rx * (0.40 + 0.60 * r_sph) / max(0.40, r_sph) if t < 0.15 else cx * rx
            y = cy * ry

            front_w = max(0.0, -cy)
            # Gentle stylized chin contour
            if 0.06 < t < 0.22 and front_w > 0.65:
                chin_w = math.exp(-((t - 0.13) / 0.055) ** 2) * ((front_w - 0.65) / 0.35) ** 1.4
                y -= 0.010 * hs * chin_w
            # Soft cheekbone fullness
            if 0.35 < t < 0.52 and 0.35 < abs(cx) < 0.85 and cy < 0.0:
                cheek_w = math.exp(-((t - 0.44) / 0.065) ** 2) * math.exp(-((abs(cx) - 0.62) / 0.22) ** 2)
                x += math.copysign(0.005 * hs, cx) * cheek_w
                y -= 0.005 * hs * cheek_w
            # Sculpted stylized nose bridge & rounded tip
            z_off = 0.0
            if 0.37 < t < 0.59 and abs(cx) < 0.20 and cy < -0.72:
                nose_x = math.exp(-((cx) / 0.085) ** 2)
                nose_t = math.exp(-((t - 0.465) / 0.068) ** 2)
                y -= 0.022 * hs * nose_x * nose_t
                z_off = -0.003 * hs * nose_x * math.exp(-((t - 0.435) / 0.03) ** 2)
            # Back of skull natural curve
            if cy > 0.3 and 0.42 < t < 0.80:
                y += 0.009 * hs * (cy - 0.3) * math.sin((t - 0.42) / 0.38 * math.pi)

            ring.append(hc + Vector((x, y, z_local + z_off)))
        rings.append(ring)

    add_loft_rings(bm, rings, close_u=True, cap_bottom=True, cap_top=True)

    # Subtle ears tucked neatly at sides of head
    for d in (-1.0, 1.0):
        ear_c = hc + Vector((d * 0.084 * hs, 0.008 * hs, -0.006 * hs))
        m_ear = (
            Matrix.Translation(ear_c)
            @ Euler((0.0, 0.0, d * 0.22), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.011 * hs, 0.018 * hs, 0.024 * hs, 1.0))
        )
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=m_ear)

    head_obj = finalize_mesh("head_skin", bm, mats["skin"], smooth=True)

    # Neck mesh connecting smoothly from Chest top to Head base
    bm_n = bmesh.new()
    neck_bot = joints["Chest"][0] + Vector((0.0, -0.01 * s, 0.140 * s))
    neck_top = joints["Head"][0] + Vector((0.0, 0.002 * s, 0.048 * hs))
    nr = p["neck_r"]
    n_rings = []
    for k in range(7):
        f = k / 6.0
        c = neck_bot.lerp(neck_top, f)
        r = nr * (1.16 - 0.22 * math.sin(f * math.pi * 0.85))
        n_rings.append(limb_ring(c, neck_top - neck_bot, r, r * 0.96, n=18))
    add_loft_rings(bm_n, n_rings, close_u=True, cap_bottom=True, cap_top=True)
    neck_obj = finalize_mesh("neck_skin", bm_n, mats["skin"], smooth=True)

    # Head shape keys: jawWidth, age, plus subtle mouth/cheek expressions
    head_obj.shape_key_add(name="Basis", from_mix=False)
    for mname in FACE_MORPHS + EXPRESSION_MORPHS:
        sk = head_obj.shape_key_add(name=mname, from_mix=False)
        for i, v in enumerate(head_obj.data.vertices):
            co = v.co.copy()
            rel = (co - hc) / hs
            dx, dy, dz = 0.0, 0.0, 0.0
            if mname == "jawWidth" and rel.z < -0.01:
                w = min(1.0, (-rel.z - 0.01) / 0.09)
                dx = math.copysign(0.014 * hs, rel.x) * w * min(1.0, abs(rel.x) / 0.05)
            elif mname == "age" and -0.06 < rel.z < 0.01 and abs(rel.x) > 0.032 and rel.y < -0.02:
                w = math.exp(-((rel.z + 0.025) / 0.03) ** 2)
                dx = -math.copysign(0.005 * hs, rel.x) * w
                dy = 0.004 * hs * w
            elif mname in ("happy", "sad", "angry", "surprised", "aa", "ee", "ih", "oh", "ou"):
                if -0.085 < rel.z < -0.030 and abs(rel.x) < 0.042 and rel.y < -0.055:
                    mx = math.exp(-((rel.x) / 0.026) ** 2)
                    lower = 1.0 if rel.z < -0.056 else 0.0
                    corner = min(1.0, abs(rel.x) / 0.026)
                    if mname == "happy":
                        dz = (0.008 * corner + 0.002) * hs * mx
                    elif mname == "sad":
                        dz = -0.007 * hs * corner * mx
                    elif mname in ("aa", "surprised", "oh"):
                        dz = -0.014 * lower * hs * mx
            sk.data[i].co = co + Vector((dx, dy, dz))

    # --- Bright, Expressive Classic Animated-Film Eyes ---
    es = p["eye_scale"] * hs
    eye_z = hc.z + 0.016 * hs
    eye_y = hc.y - 0.088 * hs
    eye_x = 0.031 * hs

    eye_objs = []
    # 1. Almond white sclera sitting cleanly on face plane
    bm_sc = bmesh.new()
    for d in (-1.0, 1.0):
        c = Vector((d * eye_x, eye_y, eye_z))
        m = (
            Matrix.Translation(c)
            @ Euler((0.0, 0.0, -d * 0.22), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.0185 * es, 0.0095 * es, 0.0125 * es, 1.0))
        )
        bmesh.ops.create_uvsphere(bm_sc, u_segments=18, v_segments=12, radius=1.0, matrix=m)
    eye_objs.append(finalize_mesh("eyes_sclera", bm_sc, mats["sclera"], smooth=True))

    # 2. Warm iris
    bm_ir = bmesh.new()
    for d in (-1.0, 1.0):
        c = Vector((d * eye_x, eye_y - 0.0078 * es, eye_z))
        m = (
            Matrix.Translation(c)
            @ Euler((0.0, 0.0, -d * 0.22), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.0092 * es, 0.0042 * es, 0.0102 * es, 1.0))
        )
        bmesh.ops.create_uvsphere(bm_ir, u_segments=16, v_segments=10, radius=1.0, matrix=m)
    eye_objs.append(finalize_mesh("eyes_iris", bm_ir, mats["eyes"], smooth=True))

    # 3. Crisp dark pupil
    bm_pu = bmesh.new()
    for d in (-1.0, 1.0):
        c = Vector((d * eye_x, eye_y - 0.0108 * es, eye_z))
        m = (
            Matrix.Translation(c)
            @ Euler((0.0, 0.0, -d * 0.22), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.0046 * es, 0.0022 * es, 0.0052 * es, 1.0))
        )
        bmesh.ops.create_uvsphere(bm_pu, u_segments=12, v_segments=8, radius=1.0, matrix=m)
    eye_objs.append(finalize_mesh("eyes_pupil", bm_pu, mats["pupil"], smooth=True))

    # 4. Animated-film catchlight dot
    bm_hl = bmesh.new()
    for d in (-1.0, 1.0):
        c = Vector((d * eye_x + 0.0032 * es, eye_y - 0.0124 * es, eye_z + 0.0036 * es))
        m = Matrix.Translation(c) @ Matrix.Diagonal((0.0025 * es, 0.0014 * es, 0.0025 * es, 1.0))
        bmesh.ops.create_uvsphere(bm_hl, u_segments=10, v_segments=8, radius=1.0, matrix=m)
    eye_objs.append(finalize_mesh("eyes_highlight", bm_hl, mats["sclera"], smooth=True))

    # 5. Thin upper lash/eyelid arc (cleanly blinks without dark rings)
    bm_lid = bmesh.new()
    for d in (-1.0, 1.0):
        c = Vector((d * eye_x, eye_y - 0.0025 * es, eye_z + 0.0102 * es))
        m = (
            Matrix.Translation(c)
            @ Euler((0.0, 0.0, -d * 0.22), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.0195 * es, 0.0105 * es, 0.0036 * es, 1.0))
        )
        bmesh.ops.create_uvsphere(bm_lid, u_segments=16, v_segments=10, radius=1.0, matrix=m)
    lid_obj = finalize_mesh("eyelids_skin", bm_lid, mats["skin"], smooth=True)
    lid_obj.shape_key_add(name="Basis", from_mix=False)
    for mname in EXPRESSION_MORPHS:
        sk = lid_obj.shape_key_add(name=mname, from_mix=False)
        for i, v in enumerate(lid_obj.data.vertices):
            co = v.co.copy()
            dz, dy = 0.0, 0.0
            if mname == "blink" and co.z < eye_z + 0.011 * es:
                dz = -0.021 * es
                dy = -0.0035 * es
            elif mname == "surprised":
                dz = 0.004 * es
            elif mname == "angry":
                inner = 1.0 if abs(co.x) < eye_x else 0.2
                dz = -0.0055 * es * inner
            elif mname == "sad":
                outer = 1.0 if abs(co.x) > eye_x else 0.2
                dz = -0.004 * es * outer
            sk.data[i].co = co + Vector((0.0, dy, dz))
    eye_objs.append(lid_obj)

    # 6. Sleek sculpted animated-film eyebrows (excluded from heavy outline via name)
    bm_br = bmesh.new()
    for d in (-1.0, 1.0):
        rings_b = []
        for k in range(7):
            f = k / 6.0
            bx = d * (0.014 + f * 0.034) * hs
            by = hc.y - (0.094 - 0.015 * (f ** 1.5)) * hs
            bz = hc.z + (0.036 + 0.0055 * math.sin(f * math.pi) - 0.002 * f) * hs
            rad = (0.0032 if p["brow_strong"] > 0.7 else 0.0023) * hs * (1.0 - 0.45 * abs(f - 0.35))
            rings_b.append(limb_ring(Vector((bx, by, bz)), Vector((d, 0.28, 0.0)), rad * 0.85, rad * 1.1, n=10))
        add_loft_rings(bm_br, rings_b, close_u=True, cap_bottom=True, cap_top=True)
    brow_obj = finalize_mesh("eyebrows_hair", bm_br, mats["hair"], smooth=True)
    brow_obj.shape_key_add(name="Basis", from_mix=False)
    for mname in EXPRESSION_MORPHS:
        sk = brow_obj.shape_key_add(name=mname, from_mix=False)
        for i, v in enumerate(brow_obj.data.vertices):
            co = v.co.copy()
            f = min(1.0, max(0.0, (abs(co.x) - 0.014 * hs) / (0.034 * hs)))
            dz = 0.0
            if mname == "happy":
                dz = 0.0055 * hs * math.sin(f * math.pi)
            elif mname == "surprised":
                dz = 0.011 * hs
            elif mname == "angry":
                dz = (-0.010 * (1.0 - f) + 0.004 * f) * hs
            elif mname == "sad":
                dz = (0.008 * (1.0 - f) - 0.006 * f) * hs
            sk.data[i].co = co + Vector((0.0, 0.0, dz))
    eye_objs.append(brow_obj)

    # 7. Expressive Mouth (cleanly visible above/inside beard cutout)
    bm_m = bmesh.new()
    m_rings = []
    for k in range(9):
        f = (k / 8.0) * 2.0 - 1.0
        mx = f * 0.022 * hs
        my = hc.y - (0.091 - 0.008 * (f * f)) * hs
        mz = hc.z - (0.048 - 0.002 * (f * f)) * hs
        r = 0.0034 * hs * (1.0 - 0.32 * (f * f))
        m_rings.append(limb_ring(Vector((mx, my, mz)), Vector((1.0, 0.25 * f, 0.0)), r * 0.9, r * 1.1, n=10))
    add_loft_rings(bm_m, m_rings, close_u=True, cap_bottom=True, cap_top=True)
    mouth_obj = finalize_mesh("mouth_inner", bm_m, mats["mouth"], smooth=True)
    mouth_obj.shape_key_add(name="Basis", from_mix=False)
    for mname in EXPRESSION_MORPHS:
        sk = mouth_obj.shape_key_add(name=mname, from_mix=False)
        for i, v in enumerate(mouth_obj.data.vertices):
            co = v.co.copy()
            f = max(-1.0, min(1.0, co.x / (0.022 * hs)))
            low = 1.0 if co.z < hc.z - 0.048 * hs else 0.0
            dx, dy, dz = 0.0, 0.0, 0.0
            if mname == "happy":
                dz = 0.009 * (f * f) * hs
                dx = f * 0.006 * hs
            elif mname == "sad":
                dz = -0.008 * (f * f) * hs
            elif mname == "angry":
                dz = (-0.004 * (f * f) + 0.002 * (1.0 - f * f)) * hs
            elif mname == "surprised":
                dx = -f * 0.008 * hs
                dz = (-0.013 * low + 0.005 * (1.0 - low)) * hs * (1.0 - 0.3 * f * f)
            elif mname == "aa":
                dz = (-0.016 * low + 0.005 * (1.0 - low)) * hs * (1.0 - 0.2 * f * f)
            elif mname == "ee":
                dx = f * 0.009 * hs
                dz = (-0.005 * low + 0.003 * (1.0 - low)) * hs
            elif mname == "ih":
                dx = f * 0.004 * hs
                dz = (-0.007 * low + 0.003 * (1.0 - low)) * hs
            elif mname in ("oh", "ou"):
                dx = -f * (0.011 if mname == "ou" else 0.008) * hs
                dz = (-0.011 * low + 0.004 * (1.0 - low)) * hs
                dy = -0.004 * hs
            sk.data[i].co = co + Vector((dx, dy, dz))
    eye_objs.append(mouth_obj)

    assign_weights_by_fn(head_obj, arm_obj, lambda co: {"Head": 1.0})
    for eo in eye_objs:
        assign_weights_by_fn(eo, arm_obj, lambda co: {"Head": 1.0})

    nz0, nz1 = neck_bot.z, neck_top.z
    def neck_w(co):
        t = max(0.0, min(1.0, (co.z - nz0) / max(1e-4, nz1 - nz0)))
        if t < 0.45:
            f = t / 0.45
            return {"Chest": 1.0 - f, "Neck": f}
        f = (t - 0.45) / 0.55
        return {"Neck": 1.0 - f, "Head": f}
    assign_weights_by_fn(neck_obj, arm_obj, neck_w)

    return [head_obj, neck_obj] + eye_objs


# =============================================================================
# 2. ANATOMICAL BODY ZONES (ZERO-GAP SLEEVE/ANKLE OVERLAP + CULLABLE ZONES)
# =============================================================================

def build_body_zones(p, joints, arm_obj, mats):
    s = p["height"] / 1.76
    stoop = p["stoop"]
    objs = []

    # --- zone_torso ---
    bm_t = bmesh.new()
    hip_z = joints["Hips"][0].z
    chest_z = joints["Chest"][0].z
    neck_z = joints["Neck"][0].z
    torso_profile = [
        (-0.12, p["hip_w"] * 0.72, p["hip_d"] * 0.78, 0.005 * s),
        (0.00, p["hip_w"] * 1.00, p["hip_d"] * 1.00, 0.005 * s),
        (0.18, p["waist_w"] * 1.04, p["waist_d"] * 1.02, -0.005 * s),
        (0.32, p["waist_w"] * 0.98, p["waist_d"] * 0.98, -0.008 * s),
        (0.55, p["shoulder_w"] * 0.88, p["chest_d"] * 1.02, -0.012 * s - stoop * 0.3),
        (0.76, p["shoulder_w"] * 0.98, p["chest_d"] * 0.96, -0.012 * s - stoop * 0.6),
        (0.90, p["shoulder_w"] * 0.84, p["chest_d"] * 0.76, -0.012 * s - stoop * 0.85),
        (1.02, p["neck_r"] * 1.15, p["neck_r"] * 1.08, -0.014 * s - stoop),
    ]
    t_rings = []
    for f, rx, ry, y_off in torso_profile:
        z = hip_z + f * (neck_z - hip_z)
        pts = []
        for i in range(24):
            a = 2.0 * math.pi * i / 24
            cx, cy = math.cos(a), math.sin(a)
            x = cx * rx
            y = cy * ry + y_off
            if 0.45 < f < 0.85 and cy < -0.2:
                y -= 0.008 * s * (-cy)
            pts.append(Vector((x, y, z)))
        t_rings.append(pts)
    add_loft_rings(bm_t, t_rings, close_u=True, cap_bottom=True, cap_top=True)
    torso_obj = finalize_mesh("zone_torso", bm_t, mats["zone_torso"], smooth=True)

    def torso_w(co):
        z = co.z
        if z < hip_z + 0.04 * s:
            return {"Hips": 1.0}
        if z < chest_z:
            f = (z - (hip_z + 0.04 * s)) / max(1e-4, chest_z - (hip_z + 0.04 * s))
            return {"Hips": max(0.0, 1.0 - f * 1.4), "Spine": 1.0 - abs(f - 0.5), "Chest": max(0.0, f * 1.2 - 0.2)}
        f = min(1.0, (z - chest_z) / max(1e-4, neck_z - chest_z))
        return {"Chest": 1.0 - 0.35 * f, "Neck": 0.35 * f}

    assign_weights_by_fn(torso_obj, arm_obj, torso_w)
    add_body_morphs(torso_obj, p, joints)
    objs.append(torso_obj)

    # --- Arms: zone_upperArms (upper half, culled under sleeves) + forearms_hands (starts inside sleeve!) ---
    bm_ua = bmesh.new()
    bm_fa = bmesh.new()
    ar = p["arm_r"]
    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        u0, u1, _ = joints[f"{side}UpperArm"]
        l0, l1, _ = joints[f"{side}LowerArm"]
        h0, h1, _ = joints[f"{side}Hand"]

        # Cullable upper arm (deltoid -> mid bicep)
        ua_end = u0.lerp(u1, 0.62)
        ua_rings = [limb_ring(u0.lerp(ua_end, k / 5.0), ua_end - u0, ar * (1.16 - 0.14 * k / 5.0), ar * (1.12 - 0.14 * k / 5.0), n=16) for k in range(6)]
        add_loft_rings(bm_ua, ua_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Continuous lower-bicep + elbow + forearm (tucks 5cm inside tunic sleeve so ZERO gap!)
        arm_start = u0.lerp(u1, 0.50)
        arm_pts = [
            (arm_start, ar * 0.94),
            (u0.lerp(u1, 0.78), ar * 0.89),
            (u1, ar * 0.85),
            (l0.lerp(l1, 0.35), ar * 0.82),
            (l0.lerp(l1, 0.70), ar * 0.70),
            (l1, ar * 0.60),
        ]
        fa_rings = []
        for idx, (c, rad) in enumerate(arm_pts):
            axis = arm_pts[min(len(arm_pts) - 1, idx + 1)][0] - arm_pts[max(0, idx - 1)][0]
            fa_rings.append(limb_ring(c, axis, rad, rad * 0.94, n=16))
        add_loft_rings(bm_fa, fa_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Sculpted stylized hand
        h_axis = h1 - h0
        h_rings = []
        for f, rx, ry in [
            (0.00, ar * 0.60, ar * 0.50),
            (0.28, ar * 0.82, ar * 0.42),
            (0.56, ar * 0.78, ar * 0.35),
            (0.84, ar * 0.60, ar * 0.26),
            (1.00, ar * 0.30, ar * 0.16),
        ]:
            h_rings.append(limb_ring(h0.lerp(h1, f), h_axis, rx, ry, n=14))
        add_loft_rings(bm_fa, h_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Thumb
        th_base = h0.lerp(h1, 0.25) + Vector((-d * ar * 0.42, -ar * 0.42, 0.0))
        th_tip = th_base + Vector((-d * ar * 0.52, -ar * 0.62, -ar * 0.80))
        th_rings = [limb_ring(th_base.lerp(th_tip, k / 4.0), th_tip - th_base, ar * (0.27 - 0.10 * k / 4.0), ar * (0.25 - 0.09 * k / 4.0), n=10) for k in range(5)]
        add_loft_rings(bm_fa, th_rings, close_u=True, cap_bottom=True, cap_top=True)

    ua_obj = finalize_mesh("zone_upperArms", bm_ua, mats["zone_upperArms"], smooth=True)
    fa_obj = finalize_mesh("forearms_hands_skin", bm_fa, mats["skin"], smooth=True)

    def upper_arm_w(co):
        side = "Left" if co.x >= 0 else "Right"
        u0, u1, _ = joints[f"{side}UpperArm"]
        t = max(0.0, min(1.0, (u0.z - co.z) / max(1e-4, u0.z - u1.z)))
        if t < 0.22:
            return {f"{side}Shoulder": 0.4 * (1.0 - t / 0.22), f"{side}UpperArm": 0.6 + 0.4 * (t / 0.22)}
        return {f"{side}UpperArm": 1.0}

    def forearm_w(co):
        side = "Left" if co.x >= 0 else "Right"
        u0, u1, _ = joints[f"{side}UpperArm"]
        l0, l1, _ = joints[f"{side}LowerArm"]
        if co.z > l0.z + 0.03 * s:
            return {f"{side}UpperArm": 1.0}
        if co.z > l0.z - 0.03 * s:
            f = (l0.z + 0.03 * s - co.z) / (0.06 * s)
            return {f"{side}UpperArm": 1.0 - f, f"{side}LowerArm": f}
        if co.z < l1.z + 0.015 * s:
            return {f"{side}Hand": 1.0}
        t = max(0.0, min(1.0, (l0.z - co.z) / max(1e-4, l0.z - l1.z)))
        if t > 0.88:
            f = (t - 0.88) / 0.12
            return {f"{side}LowerArm": 1.0 - 0.5 * f, f"{side}Hand": 0.5 * f}
        return {f"{side}LowerArm": 1.0}

    assign_weights_by_fn(ua_obj, arm_obj, upper_arm_w)
    assign_weights_by_fn(fa_obj, arm_obj, forearm_w)
    add_body_morphs(ua_obj, p, joints)
    add_body_morphs(fa_obj, p, joints)
    objs.extend([ua_obj, fa_obj])

    # --- Legs: zone_thighs, zone_shins, and ankle_feet (always visible under sandals) ---
    bm_th = bmesh.new()
    bm_sh = bmesh.new()
    bm_ft = bmesh.new()
    lr = p["leg_r"]
    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        ul0, ul1, _ = joints[f"{side}UpperLeg"]
        ll0, ll1, _ = joints[f"{side}LowerLeg"]
        f0, f1, _ = joints[f"{side}Foot"]

        th_rings = [limb_ring(ul0.lerp(ul1, k / 7.0), ul1 - ul0, lr * (1.16 - 0.34 * k / 7.0), lr * (1.20 - 0.34 * k / 7.0), n=18) for k in range(8)]
        add_loft_rings(bm_th, th_rings, close_u=True, cap_bottom=True, cap_top=True)

        sh_rings = []
        for k in range(8):
            f = k / 7.0
            c = ll0.lerp(ll1, f)
            calf = 0.14 * math.sin(f * math.pi) if f < 0.7 else 0.0
            rad = lr * (0.82 - 0.34 * f + calf)
            sh_rings.append(limb_ring(c + Vector((0, calf * 0.05 * s, 0)), ll1 - ll0, rad, rad * 1.04, n=18))
        add_loft_rings(bm_sh, sh_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Ankle cylinder tucked cleanly inside trouser cuff (eliminates ankle gap!)
        ank_top = ll0.lerp(ll1, 0.82)
        ank_bot = Vector((f0.x, f0.y, 0.028 * s))
        ank_rings = [limb_ring(ank_top.lerp(ank_bot, k / 4.0), ank_bot - ank_top, lr * (0.52 - 0.05 * k / 4.0), lr * (0.54 - 0.05 * k / 4.0), n=14) for k in range(5)]
        add_loft_rings(bm_ft, ank_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Sculpted Foot
        heel = Vector((f0.x, f0.y + 0.032 * s, 0.032 * s))
        toe = Vector((f0.x, f1.y - 0.030 * s, 0.024 * s))
        ft_rings = []
        for f, rx, rz, zoff in [
            (0.00, lr * 0.46, 0.025 * s, 0.004 * s),
            (0.25, lr * 0.56, 0.030 * s, 0.006 * s),
            (0.55, lr * 0.58, 0.026 * s, 0.000 * s),
            (0.84, lr * 0.62, 0.021 * s, -0.004 * s),
            (1.00, lr * 0.48, 0.016 * s, -0.006 * s),
        ]:
            c = heel.lerp(toe, f) + Vector((0.0, 0.0, zoff))
            ft_rings.append(limb_ring(c, toe - heel, rx, rz, n=14))
        add_loft_rings(bm_ft, ft_rings, close_u=True, cap_bottom=True, cap_top=True)

    th_obj = finalize_mesh("zone_thighs", bm_th, mats["zone_thighs"], smooth=True)
    sh_obj = finalize_mesh("zone_shins", bm_sh, mats["zone_shins"], smooth=True)
    ft_obj = finalize_mesh("zone_feet", bm_ft, mats["zone_feet"], smooth=True)

    def thigh_w(co):
        side = "Left" if co.x >= 0 else "Right"
        ul0, ul1, _ = joints[f"{side}UpperLeg"]
        t = max(0.0, min(1.0, (ul0.z - co.z) / max(1e-4, ul0.z - ul1.z)))
        if t < 0.18:
            return {"Hips": 0.4 * (1.0 - t / 0.18), f"{side}UpperLeg": 0.6 + 0.4 * (t / 0.18)}
        if t > 0.85:
            f = (t - 0.85) / 0.15
            return {f"{side}UpperLeg": 1.0 - 0.4 * f, f"{side}LowerLeg": 0.4 * f}
        return {f"{side}UpperLeg": 1.0}

    def shin_w(co):
        side = "Left" if co.x >= 0 else "Right"
        ll0, ll1, _ = joints[f"{side}LowerLeg"]
        t = max(0.0, min(1.0, (ll0.z - co.z) / max(1e-4, ll0.z - ll1.z)))
        if t < 0.15:
            return {f"{side}UpperLeg": 0.35 * (1.0 - t / 0.15), f"{side}LowerLeg": 0.65 + 0.35 * (t / 0.15)}
        if t > 0.88:
            f = (t - 0.88) / 0.12
            return {f"{side}LowerLeg": 1.0 - 0.5 * f, f"{side}Foot": 0.5 * f}
        return {f"{side}LowerLeg": 1.0}

    def foot_w(co):
        side = "Left" if co.x >= 0 else "Right"
        f0 = joints[f"{side}Foot"][0]
        if co.z > f0.z + 0.02 * s:
            return {f"{side}LowerLeg": 0.75, f"{side}Foot": 0.25}
        return {f"{side}Foot": 1.0}

    assign_weights_by_fn(th_obj, arm_obj, thigh_w)
    assign_weights_by_fn(sh_obj, arm_obj, shin_w)
    assign_weights_by_fn(ft_obj, arm_obj, foot_w)
    add_body_morphs(th_obj, p, joints)
    add_body_morphs(sh_obj, p, joints)
    add_body_morphs(ft_obj, p, joints)
    objs.extend([th_obj, sh_obj, ft_obj])

    return objs


# =============================================================================
# 3. MODULAR SHARED-SKELETON GARMENTS
# =============================================================================

def build_tunic_and_belt(p, joints, arm_obj, mats):
    s = p["height"] / 1.76
    stoop = p["stoop"]
    hip_z = joints["Hips"][0].z
    chest_z = joints["Chest"][0].z
    neck_z = joints["Neck"][0].z
    knee_z = joints["LeftLowerLeg"][0].z

    bm = bmesh.new()
    n_u = 32
    hem_z = knee_z + 0.04 * s
    waist_z = hip_z + 0.11 * s
    levels = [
        (hem_z, p["hip_w"] * 1.38, p["hip_d"] * 1.42, 0.004 * s, 1.0),
        (hem_z + 0.12 * s, p["hip_w"] * 1.28, p["hip_d"] * 1.30, 0.004 * s, 0.8),
        (hem_z + 0.24 * s, p["hip_w"] * 1.18, p["hip_d"] * 1.18, 0.004 * s, 0.55),
        (hip_z, p["hip_w"] * 1.12, p["hip_d"] * 1.14, 0.002 * s, 0.30),
        (waist_z, p["waist_w"] * 1.10, p["waist_d"] * 1.14, -0.008 * s, 0.10),
        (chest_z - 0.04 * s, p["shoulder_w"] * 0.96, p["chest_d"] * 1.14, -0.012 * s - stoop * 0.3, 0.08),
        (chest_z + 0.08 * s, p["shoulder_w"] * 1.06, p["chest_d"] * 1.12, -0.012 * s - stoop * 0.55, 0.04),
        (neck_z - 0.045 * s, p["shoulder_w"] * 0.96, p["chest_d"] * 0.92, -0.012 * s - stoop * 0.85, 0.0),
        (neck_z - 0.008 * s, p["neck_r"] * 1.50, p["neck_r"] * 1.44, -0.014 * s - stoop, 0.0),
    ]
    rings = []
    for z, rx, ry, yoff, pleat_amp in levels:
        ring = []
        for i in range(n_u):
            a = 2.0 * math.pi * i / n_u
            cx, cy = math.cos(a), math.sin(a)
            pleat = 1.0 + 0.045 * pleat_amp * math.sin(a * 8.0 + 0.4)
            z_mod = z
            if z > neck_z - 0.02 * s and cy < -0.5:
                z_mod -= 0.032 * s * ((-cy - 0.5) / 0.5) ** 1.5
            ring.append(Vector((cx * rx * pleat, cy * ry * pleat + yoff, z_mod)))
        rings.append(ring)
    add_loft_rings(bm, rings, close_u=True, cap_bottom=False, cap_top=False)

    # Draped short sleeves covering upper arm down to mid-bicep (seamless overlap with forearm!)
    ar = p["arm_r"]
    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        u0, u1, _ = joints[f"{side}UpperArm"]
        sh0 = joints[f"{side}Shoulder"][0]
        s_start = sh0.lerp(u0, 0.62)
        s_end = u0.lerp(u1, 0.72)
        s_axis = s_end - s_start
        s_rings = []
        for k in range(7):
            f = k / 6.0
            c = s_start.lerp(s_end, f)
            rad = ar * (1.42 + 0.08 * math.sin(f * math.pi) + 0.12 * f)
            s_rings.append(limb_ring(c, s_axis, rad, rad * 1.04, n=18))
        add_loft_rings(bm, s_rings, close_u=True, cap_bottom=True, cap_top=False)

    tunic_obj = finalize_mesh("top_tunic", bm, mats["top"], smooth=True)

    def tunic_w(co):
        if abs(co.x) > p["shoulder_w"] * 0.92 and co.z > chest_z - 0.06 * s:
            side = "Left" if co.x >= 0 else "Right"
            t = min(1.0, (abs(co.x) - p["shoulder_w"] * 0.92) / (0.09 * s))
            return {f"{side}UpperArm": 0.45 + 0.55 * t, "Chest": 0.55 * (1.0 - t)}
        if co.z < hip_z - 0.02 * s:
            t_leg = min(1.0, (hip_z - 0.02 * s - co.z) / max(1e-4, hip_z - hem_z))
            lr_blend = max(-1.0, min(1.0, co.x / (0.09 * s)))
            w_l = 0.5 * (1.0 + lr_blend)
            w_r = 0.5 * (1.0 - lr_blend)
            w_h = 0.45 * (1.0 - t_leg)
            rem = 1.0 - w_h
            return {"Hips": w_h, "LeftUpperLeg": rem * w_l, "RightUpperLeg": rem * w_r}
        if co.z < chest_z:
            f = max(0.0, (co.z - hip_z) / max(1e-4, chest_z - hip_z))
            return {"Hips": max(0.0, 1.0 - f * 1.3), "Spine": 1.0 - abs(f - 0.5), "Chest": max(0.0, f * 1.2 - 0.2)}
        return {"Chest": 1.0}

    assign_weights_by_fn(tunic_obj, arm_obj, tunic_w)
    add_body_morphs(tunic_obj, p, joints)

    # Knotted Waist Belt / Sash
    bm_b = bmesh.new()
    b_rings = []
    for dz, r_mul in [(-0.028 * s, 1.14), (0.0, 1.18), (0.028 * s, 1.14)]:
        ring = [
            Vector((math.cos(2 * math.pi * i / 28) * p["waist_w"] * r_mul,
                    math.sin(2 * math.pi * i / 28) * p["waist_d"] * r_mul - 0.008 * s,
                    waist_z + dz))
            for i in range(28)
        ]
        b_rings.append(ring)
    add_loft_rings(bm_b, b_rings, close_u=True, cap_bottom=True, cap_top=True)

    strap_x = p["waist_w"] * 0.45
    strap_y = -p["waist_d"] * 1.24 - 0.012 * s
    st_rings = []
    for k in range(7):
        f = k / 6.0
        cz = waist_z - 0.02 * s - f * 0.24 * s
        cy = strap_y - 0.014 * s * f
        w_s = 0.022 * s * (1.0 + 0.14 * f)
        th_s = 0.008 * s
        st_rings.append([
            Vector((strap_x - w_s, cy - th_s, cz)),
            Vector((strap_x + w_s, cy - th_s, cz)),
            Vector((strap_x + w_s, cy + th_s, cz)),
            Vector((strap_x - w_s, cy + th_s, cz)),
        ])
    add_loft_rings(bm_b, st_rings, close_u=True, cap_bottom=True, cap_top=True)
    belt_obj = finalize_mesh("belt_sash", bm_b, mats["belt"], smooth=True)
    assign_weights_by_fn(belt_obj, arm_obj, lambda co: {"Hips": 0.45, "Spine": 0.55})
    add_body_morphs(belt_obj, p, joints)

    return [tunic_obj, belt_obj]


def build_trousers(p, joints, arm_obj, mats):
    s = p["height"] / 1.76
    lr = p["leg_r"]
    bm = bmesh.new()
    hip_z = joints["Hips"][0].z
    pelvis_rings = []
    for dz, mul in [(-0.08 * s, 1.04), (0.0, 1.07), (0.06 * s, 1.05)]:
        ring = [
            Vector((math.cos(2 * math.pi * i / 24) * p["hip_w"] * mul,
                    math.sin(2 * math.pi * i / 24) * p["hip_d"] * mul + 0.004 * s,
                    hip_z + dz))
            for i in range(24)
        ]
        pelvis_rings.append(ring)
    add_loft_rings(bm, pelvis_rings, close_u=True, cap_bottom=True, cap_top=True)

    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        ul0, ul1, _ = joints[f"{side}UpperLeg"]
        ll0, ll1, _ = joints[f"{side}LowerLeg"]
        ankle = ll0.lerp(ll1, 0.96)
        pts = [
            (ul0, lr * 1.24),
            (ul0.lerp(ul1, 0.45), lr * 1.14),
            (ul1, lr * 1.02),
            (ll0.lerp(ll1, 0.45), lr * 0.92),
            (ankle, lr * 0.72),
        ]
        l_rings = []
        for idx, (c, rad) in enumerate(pts):
            axis = pts[min(len(pts) - 1, idx + 1)][0] - pts[max(0, idx - 1)][0]
            l_rings.append(limb_ring(c, axis, rad, rad * 1.04, n=18))
        add_loft_rings(bm, l_rings, close_u=True, cap_bottom=True, cap_top=False)

    obj = finalize_mesh("bottom_trousers", bm, mats["bottom"], smooth=True)

    def tr_w(co):
        if co.z > hip_z - 0.03 * s:
            return {"Hips": 1.0}
        side = "Left" if co.x >= 0 else "Right"
        ul0, ul1, _ = joints[f"{side}UpperLeg"]
        if co.z > ul1.z + 0.04 * s:
            return {f"{side}UpperLeg": 1.0}
        if co.z > ul1.z - 0.04 * s:
            f = (ul1.z + 0.04 * s - co.z) / (0.08 * s)
            return {f"{side}UpperLeg": 1.0 - f, f"{side}LowerLeg": f}
        return {f"{side}LowerLeg": 1.0}

    assign_weights_by_fn(obj, arm_obj, tr_w)
    add_body_morphs(obj, p, joints)
    return [obj]


def build_sandals(p, joints, arm_obj, mats):
    """Contoured leather sandal soles + snug instep straps."""
    s = p["height"] / 1.76
    lr = p["leg_r"]
    bm = bmesh.new()
    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        f0, f1, _ = joints[f"{side}Foot"]
        heel = Vector((f0.x, f0.y + 0.036 * s, 0.008 * s))
        toe = Vector((f0.x, f1.y - 0.036 * s, 0.008 * s))
        s_rings = []
        for f, rx in [(0.0, lr * 0.50), (0.25, lr * 0.62), (0.58, lr * 0.65), (0.86, lr * 0.67), (1.0, lr * 0.48)]:
            c = heel.lerp(toe, f)
            s_rings.append(limb_ring(c, toe - heel, rx, 0.009 * s, n=14))
        add_loft_rings(bm, s_rings, close_u=True, cap_bottom=True, cap_top=True)

        # Two snug leather straps hugging the instep & forefoot
        for f_pos, rx_m, z_top in [(0.38, 0.56, 0.042 * s), (0.68, 0.56, 0.033 * s)]:
            c = heel.lerp(toe, f_pos)
            st_rings = []
            for k in range(11):
                ang = (math.pi * k) / 10.0
                sx = c.x + math.cos(ang) * lr * rx_m
                sz = 0.012 * s + math.sin(ang) * (z_top - 0.012 * s)
                st_rings.append(limb_ring(Vector((sx, c.y, sz)), Vector((0, 1, 0)), 0.009 * s, 0.005 * s, n=8))
            add_loft_rings(bm, st_rings, close_u=True, cap_bottom=True, cap_top=True)

    obj = finalize_mesh("footwear_sandals", bm, mats["footwear"], smooth=True)
    assign_weights_by_fn(obj, arm_obj, lambda co: {("LeftFoot" if co.x >= 0 else "RightFoot"): 1.0})
    add_body_morphs(obj, p, joints)
    return [obj]


def build_mantle(p, joints, arm_obj, mats):
    """Snug draped Biblical mantle hugging chest/left-shoulder and cascading smoothly down the back."""
    s = p["height"] / 1.76
    stoop = p["stoop"]
    hip_z = joints["Hips"][0].z
    chest_z = joints["Chest"][0].z
    neck_z = joints["Neck"][0].z

    bm = bmesh.new()

    # 1. Contoured diagonal chest/shoulder drape (snug against tunic, no ballooning!)
    sash_rings = []
    n_path = 28
    for i in range(n_path):
        t = i / (n_path - 1)
        ang = t * 2.0 * math.pi
        cx = math.cos(ang)
        cy = math.sin(ang)
        z_base = (neck_z - 0.025 * s) * (0.5 + 0.5 * cx) + (hip_z + 0.04 * s) * (0.5 - 0.5 * cx)
        rx = p["shoulder_w"] * 1.06 if cx > 0 else p["hip_w"] * 1.18
        # Tight against chest in front (cy < 0), slightly fuller in back
        ry = (p["chest_d"] * 1.15 if cy < 0 else p["chest_d"] * 1.20) if cx > 0 else p["hip_d"] * 1.20
        center = Vector((cx * rx, cy * ry - 0.010 * s - stoop * 0.4 * max(0, cx), z_base))
        width = 0.068 * s * (1.0 + 0.25 * max(0.0, cx))
        thick = 0.013 * s
        tang = Vector((-math.sin(ang), math.cos(ang), -0.32 * math.sin(ang))).normalized()
        sash_rings.append(limb_ring(center, tang, thick, width, n=12))
    add_loft_rings(bm, sash_rings, close_u=True, cap_bottom=False, cap_top=False)

    # 2. Gracefully curved pleated cloak cascading from left shoulder down the back
    n_u = 18
    n_v = 14
    cloak_rings = []
    for iv in range(n_v):
        fv = iv / (n_v - 1)
        z = (neck_z - 0.035 * s) * (1.0 - fv) + (0.34 * s) * fv
        x_left = p["shoulder_w"] * (1.02 + 0.16 * fv)
        x_right = -p["shoulder_w"] * (0.38 + 0.48 * fv)
        y_back = p["chest_d"] * 1.18 + 0.045 * s * (fv ** 1.1)
        row = []
        for iu in range(n_u):
            fu = iu / (n_u - 1)
            x = x_left * (1.0 - fu) + x_right * fu
            arch = math.sin(fu * math.pi)
            fold = 0.014 * s * math.sin(fu * 4.0 * math.pi) * (0.25 + 0.75 * fv)
            # Gentle rounded bottom hem curve
            z_hem = z + (0.04 * s * ((fu - 0.5) * 2.0) ** 2 if fv > 0.7 else 0.0) * ((fv - 0.7) / 0.3)
            y = y_back + 0.028 * s * arch + fold
            row.append(Vector((x, y, z_hem)))
        row_inner = [pt + Vector((0.0, -0.012 * s, 0.0)) for pt in reversed(row)]
        cloak_rings.append(row + row_inner)
    add_loft_rings(bm, cloak_rings, close_u=True, cap_bottom=True, cap_top=True)

    obj = finalize_mesh("robe_mantle", bm, mats["robe"], smooth=True)

    def mantle_w(co):
        if co.z > chest_z:
            return {"Chest": 0.85, "Spine": 0.15}
        if co.z > hip_z:
            f = (co.z - hip_z) / max(1e-4, chest_z - hip_z)
            return {"Spine": 0.5 + 0.3 * f, "Hips": 0.5 - 0.3 * f}
        lr = max(-1.0, min(1.0, co.x / (0.14 * s)))
        return {"Hips": 0.55, "LeftUpperLeg": 0.225 * (1.0 + lr), "RightUpperLeg": 0.225 * (1.0 - lr)}

    assign_weights_by_fn(obj, arm_obj, mantle_w)
    add_body_morphs(obj, p, joints)
    return [obj]


def build_full_robe(p, joints, arm_obj, mats):
    s = p["height"] / 1.76
    stoop = p["stoop"]
    hip_z = joints["Hips"][0].z
    chest_z = joints["Chest"][0].z
    neck_z = joints["Neck"][0].z

    bm = bmesh.new()
    n_u = 32
    hem_z = 0.11 * s
    waist_z = hip_z + 0.11 * s
    levels = [
        (hem_z, p["hip_w"] * 1.56, p["hip_d"] * 1.62, 0.005 * s, 1.2),
        (0.35 * s, p["hip_w"] * 1.42, p["hip_d"] * 1.48, 0.004 * s, 0.9),
        (0.62 * s, p["hip_w"] * 1.28, p["hip_d"] * 1.32, 0.004 * s, 0.6),
        (hip_z, p["hip_w"] * 1.18, p["hip_d"] * 1.22, 0.002 * s, 0.35),
        (waist_z, p["waist_w"] * 1.16, p["waist_d"] * 1.20, -0.008 * s, 0.18),
        (chest_z, p["shoulder_w"] * 1.04, p["chest_d"] * 1.20, -0.012 * s - stoop * 0.4, 0.1),
        (neck_z - 0.04 * s, p["shoulder_w"] * 1.02, p["chest_d"] * 0.98, -0.012 * s - stoop * 0.85, 0.0),
        (neck_z, p["neck_r"] * 1.62, p["neck_r"] * 1.55, -0.014 * s - stoop, 0.0),
    ]
    rings = []
    for z, rx, ry, yoff, pleat_amp in levels:
        ring = []
        for i in range(n_u):
            a = 2.0 * math.pi * i / n_u
            cx, cy = math.cos(a), math.sin(a)
            pleat = 1.0 + 0.052 * pleat_amp * math.sin(a * 10.0)
            z_mod = z - (0.04 * s * ((-cy - 0.5) / 0.5) if (z > neck_z - 0.02 * s and cy < -0.5) else 0.0)
            ring.append(Vector((cx * rx * pleat, cy * ry * pleat + yoff, z_mod)))
        rings.append(ring)
    add_loft_rings(bm, rings, close_u=True, cap_bottom=False, cap_top=False)

    ar = p["arm_r"]
    for side, d in [("Left", 1.0), ("Right", -1.0)]:
        u0, u1, _ = joints[f"{side}UpperArm"]
        l0, l1, _ = joints[f"{side}LowerArm"]
        sh0 = joints[f"{side}Shoulder"][0]
        pts = [
            (sh0.lerp(u0, 0.6), ar * 1.55),
            (u0.lerp(u1, 0.45), ar * 1.65),
            (u1, ar * 1.75),
            (l0.lerp(l1, 0.55), ar * 1.95),
        ]
        s_rings = []
        for idx, (c, rad) in enumerate(pts):
            axis = pts[min(len(pts) - 1, idx + 1)][0] - pts[max(0, idx - 1)][0]
            s_rings.append(limb_ring(c, axis, rad, rad * 1.05, n=18))
        add_loft_rings(bm, s_rings, close_u=True, cap_bottom=True, cap_top=False)

    obj = finalize_mesh("robe_full", bm, mats["robe"], smooth=True)

    def robe_w(co):
        if abs(co.x) > p["shoulder_w"] * 0.94 and co.z > chest_z - 0.18 * s:
            side = "Left" if co.x >= 0 else "Right"
            u1_z = joints[f"{side}UpperArm"][1].z
            if co.z < u1_z:
                return {f"{side}LowerArm": 0.85, f"{side}UpperArm": 0.15}
            return {f"{side}UpperArm": 0.75, "Chest": 0.25}
        if co.z < hip_z - 0.02 * s:
            t_leg = min(1.0, (hip_z - 0.02 * s - co.z) / max(1e-4, hip_z - hem_z))
            lr = max(-1.0, min(1.0, co.x / (0.11 * s)))
            w_l = 0.5 * (1.0 + lr)
            w_r = 0.5 * (1.0 - lr)
            w_h = 0.35 * (1.0 - t_leg)
            rem = 1.0 - w_h
            return {"Hips": w_h, "LeftUpperLeg": rem * w_l, "RightUpperLeg": rem * w_r}
        if co.z < chest_z:
            f = max(0.0, (co.z - hip_z) / max(1e-4, chest_z - hip_z))
            return {"Hips": max(0.0, 1.0 - f * 1.2), "Spine": 0.7, "Chest": max(0.0, f - 0.2)}
        return {"Chest": 1.0}

    assign_weights_by_fn(obj, arm_obj, robe_w)
    add_body_morphs(obj, p, joints)
    return [obj]


# =============================================================================
# 4. HEAD-LOCAL MODULAR HAIR, BEARDS & HEADWEAR
# =============================================================================

def build_hair_asset(style, mats):
    """Full-volume stylized sculpted hair cap + seamless wavy SpringBone hair locks."""
    hc = Vector((0.0, 0.0, 0.115))
    objs = []

    arm_obj = None
    spring_chains = []
    if style in ("long", "braids"):
        arm_data = bpy.data.armatures.new(f"HairRig_{style}")
        arm_obj = bpy.data.objects.new(f"HairRig_{style}", arm_data)
        bpy.context.collection.objects.link(arm_obj)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        ebones = arm_data.edit_bones
        root_b = ebones.new("hair_root")
        root_b.head = Vector((0, 0, 0))
        root_b.tail = Vector((0, 0, 0.08))

        if style == "long":
            # Nestled cleanly inside the cranial hair cap so locks flow organically!
            specs = [
                ("L_front", Vector((0.080, -0.015, 0.148)), Vector((0.024, -0.005, -0.255))),
                ("R_front", Vector((-0.080, -0.015, 0.148)), Vector((-0.024, -0.005, -0.255))),
                ("L_mid", Vector((0.086, 0.036, 0.142)), Vector((0.028, 0.020, -0.275))),
                ("R_mid", Vector((-0.086, 0.036, 0.142)), Vector((-0.028, 0.020, -0.275))),
                ("B_left", Vector((0.052, 0.088, 0.132)), Vector((0.018, 0.034, -0.295))),
                ("B_center", Vector((0.000, 0.098, 0.130)), Vector((0.000, 0.040, -0.305))),
                ("B_right", Vector((-0.052, 0.088, 0.132)), Vector((-0.018, 0.034, -0.295))),
            ]
        else:
            specs = [
                ("L_braid", Vector((0.068, 0.066, 0.120)), Vector((0.022, 0.026, -0.33))),
                ("R_braid", Vector((-0.068, 0.066, 0.120)), Vector((-0.022, 0.026, -0.33))),
            ]

        for tag, start, delta in specs:
            mid = start + delta * 0.52
            end = start + delta
            b1 = ebones.new(f"sb_hair_{tag}_0")
            b1.head = start
            b1.tail = mid
            b1.parent = root_b
            b2 = ebones.new(f"sb_hair_{tag}_1")
            b2.head = mid
            b2.tail = end
            b2.parent = b1
            spring_chains.append((tag, start, mid, end))

        bpy.ops.object.mode_set(mode="OBJECT")

    # 1. Generous full-volume sculpted cranial hair cap (NEVER pokes through scalp!)
    bm_cap = bmesh.new()
    n_u = 32
    n_v = 14
    cap_rings = []
    for iv in range(n_v):
        t = iv / (n_v - 1)  # 0 hairline -> 1 crown
        phi = (-0.08 + 0.58 * t) * math.pi
        z_l = math.sin(phi) * 0.134
        r_base = math.cos(phi)
        ring = []
        for iu in range(n_u):
            theta = 2.0 * math.pi * iu / n_u
            cx, cy = math.cos(theta), math.sin(theta)
            # Clean curved forehead hairline: sits nicely above brows, sweeps down at temples
            z_mod = z_l
            if cy < -0.15 and t < 0.45:
                # Natural center-parted hairline arch
                arch = (-cy - 0.15) / 0.85
                z_mod += (0.072 * arch - 0.008 * (1.0 - abs(cx))) * (1.0 - t / 0.45)
            # Subtle center part groove for long wavy hair
            part_dip = -0.007 * math.exp(-((cx) / 0.14) ** 2) if (style == "long" and t > 0.35) else 0.0
            wave = 1.0 + (0.042 * math.sin(theta * 7.0 + t * 4.0) if style == "short" else 0.024 * math.sin(theta * 6.0))
            rx = (0.106 if style == "long" else 0.102) * r_base * wave
            ry = (0.118 if style == "long" else 0.114) * r_base * wave
            ring.append(hc + Vector((cx * rx, cy * ry + 0.008, z_mod + 0.012 + part_dip)))
        cap_rings.append(ring)
    add_loft_rings(bm_cap, cap_rings, close_u=True, cap_bottom=False, cap_top=True)

    # Swept sculpted forehead wave clumps for long hair (Jesus classic parted waves)
    if style == "long":
        for d in (-1.0, 1.0):
            w_rings = []
            for k in range(8):
                f = k / 7.0
                wx = d * (0.022 + 0.072 * f)
                wy = hc.y - (0.088 - 0.072 * (f ** 1.3))
                wz = hc.z + (0.114 - 0.064 * (f ** 1.2) + 0.012 * math.sin(f * math.pi))
                rad = 0.028 * (0.75 + 0.45 * math.sin(f * math.pi))
                w_rings.append(limb_ring(Vector((wx, wy, wz)), Vector((d, 0.8, -0.7)), rad, rad * 0.72, n=12))
            add_loft_rings(bm_cap, w_rings, close_u=True, cap_bottom=True, cap_top=True)
    elif style == "short":
        tufts = [
            (Vector((0.00, -0.088, 0.212)), Vector((0.040, 0.032, 0.028))),
            (Vector((0.044, -0.074, 0.206)), Vector((0.034, 0.030, 0.026))),
            (Vector((-0.044, -0.074, 0.206)), Vector((0.034, 0.030, 0.026))),
            (Vector((0.082, -0.024, 0.180)), Vector((0.028, 0.032, 0.030))),
            (Vector((-0.082, -0.024, 0.180)), Vector((0.028, 0.032, 0.030))),
            (Vector((0.00, 0.096, 0.135)), Vector((0.072, 0.036, 0.052))),
        ]
        for pos, sc in tufts:
            m = Matrix.Translation(pos) @ Matrix.Diagonal((sc.x, sc.y, sc.z, 1.0))
            bmesh.ops.create_icosphere(bm_cap, subdivisions=2, radius=1.0, matrix=m)
    elif style == "updo":
        m = Matrix.Translation(hc + Vector((0.0, 0.086, 0.118))) @ Matrix.Diagonal((0.058, 0.054, 0.054, 1.0))
        bmesh.ops.create_uvsphere(bm_cap, u_segments=18, v_segments=12, radius=1.0, matrix=m)

    cap_obj = finalize_mesh(f"hair_{style}_cap", bm_cap, mats["hair"], smooth=True)
    if arm_obj:
        assign_weights_by_fn(cap_obj, arm_obj, lambda co: {"hair_root": 1.0})
    objs.append(cap_obj)

    # 2. Flowing sculpted wavy locks bound to sb_hair_* spring chains
    if arm_obj and spring_chains:
        bm_locks = bmesh.new()
        lock_meta = []
        for tag, start, mid, end in spring_chains:
            v0 = len(bm_locks.verts)
            n_seg = 13
            rings_l = []
            for k in range(n_seg):
                f = k / (n_seg - 1)
                c = start.lerp(end, f)
                if style == "long":
                    wave_x = 0.011 * math.sin(f * 2.2 * math.pi) * (1.0 if "R" not in tag else -1.0)
                    wave_y = 0.009 * math.cos(f * 2.0 * math.pi)
                    c = c + Vector((wave_x, wave_y, 0.0))
                    # Taper cleanly at both root (inside cap) and wavy tip!
                    env = math.sin(min(1.0, f * 4.5) * math.pi * 0.5) * (1.0 - 0.78 * (f ** 1.45))
                    rx = 0.032 * env
                    ry = 0.022 * env
                else:
                    bead = 1.0 + 0.24 * math.sin(f * 10.0 * math.pi)
                    rx = 0.023 * bead * (1.0 - 0.55 * (f ** 1.5))
                    ry = 0.019 * bead * (1.0 - 0.55 * (f ** 1.5))
                rings_l.append(limb_ring(c, end - start, max(0.004, rx), max(0.004, ry), n=12))
            add_loft_rings(bm_locks, rings_l, close_u=True, cap_bottom=True, cap_top=True)
            v1 = len(bm_locks.verts)
            lock_meta.append((v0, v1, tag, start, mid, end))

        locks_obj = finalize_mesh(f"hair_{style}_locks", bm_locks, mats["hair"], smooth=True)
        for b in arm_obj.data.bones:
            locks_obj.vertex_groups.new(name=b.name)
        for v0, v1, tag, start, mid, end in lock_meta:
            b0 = f"sb_hair_{tag}_0"
            b1 = f"sb_hair_{tag}_1"
            for vi in range(v0, v1):
                co = locks_obj.data.vertices[vi].co
                t = max(0.0, min(1.0, (start.z - co.z) / max(1e-4, start.z - end.z)))
                if t < 0.18:
                    locks_obj.vertex_groups["hair_root"].add([vi], 1.0 - t / 0.18, "REPLACE")
                    locks_obj.vertex_groups[b0].add([vi], t / 0.18, "REPLACE")
                elif t < 0.55:
                    f = (t - 0.18) / 0.37
                    locks_obj.vertex_groups[b0].add([vi], 1.0 - 0.35 * f, "REPLACE")
                    locks_obj.vertex_groups[b1].add([vi], 0.35 * f, "REPLACE")
                else:
                    f = (t - 0.55) / 0.45
                    locks_obj.vertex_groups[b0].add([vi], 0.65 * (1.0 - f), "REPLACE")
                    locks_obj.vertex_groups[b1].add([vi], 0.35 + 0.65 * f, "REPLACE")
        mod = locks_obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        locks_obj.parent = arm_obj
        objs.append(locks_obj)

    return objs, arm_obj


def build_beard_asset(style, mats):
    """Sleek, dignified jaw-hugging sculpted beard + mustache with clean mouth opening."""
    hc = Vector((0.0, 0.0, 0.115))
    bm = bmesh.new()

    n_u = 21
    n_v = 9
    full = style == "full"
    depth_z = 0.036 if full else 0.015
    rings = []
    for iv in range(n_v):
        fv = iv / (n_v - 1)
        row = []
        for iu in range(n_u):
            fu = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = fu * (math.pi * 0.50)
            cx = math.sin(ang)
            cy = -math.cos(ang)
            # Sleek cheek line sweeping cleanly down to chin
            z_top = hc.z - (0.044 - 0.022 * abs(fu))
            z_bot = hc.z - (0.112 + depth_z * (1.0 - 0.62 * (fu * fu)))
            z = z_top * (1.0 - fv) + z_bot * fv
            # Hug the tapered jaw tightly
            r_jaw = 0.080 * (1.0 - 0.32 * fv) + (0.008 if full else 0.003) * math.sin(fv * math.pi)
            r_front = 0.088 * (1.0 - 0.22 * fv) + (0.012 if full else 0.004) * math.sin(fv * math.pi)
            x = cx * r_jaw
            y = cy * r_front
            # Clean mouth cutout so lips & expressions remain clearly visible!
            if fv < 0.45 and abs(fu) < 0.38:
                z -= 0.020 * (1.0 - fv / 0.45) * math.cos(fu / 0.38 * math.pi * 0.5)
            row.append(Vector((x, y, z)))
        inner = [pt + Vector((-pt.x * 0.16, 0.014, 0.004)) for pt in reversed(row)]
        rings.append(row + inner)
    add_loft_rings(bm, rings, close_u=True, cap_bottom=True, cap_top=True)

    # Neat sculpted mustache
    m_rings = []
    for k in range(11):
        f = (k / 10.0) * 2.0 - 1.0
        mx = f * 0.038
        my = hc.y - (0.091 - 0.016 * (f * f))
        mz = hc.z - (0.037 + 0.012 * (f * f))
        r = (0.0072 if full else 0.0052) * (1.0 - 0.35 * (f * f))
        m_rings.append(limb_ring(Vector((mx, my, mz)), Vector((1.0, 0.35 * f, -0.25 * f)), r * 0.9, r * 1.1, n=10))
    add_loft_rings(bm, m_rings, close_u=True, cap_bottom=True, cap_top=True)

    obj = finalize_mesh(f"beard_{style}", bm, mats["beard"], smooth=True)
    return [obj], None


def build_hat_asset(style, mats):
    hc = Vector((0.0, 0.0, 0.115))
    bm = bmesh.new()
    if style == "headband":
        rings = []
        for dz, r_mul in [(-0.013, 1.02), (0.0, 1.04), (0.013, 1.02)]:
            ring = [
                hc + Vector((math.cos(2 * math.pi * i / 28) * 0.104 * r_mul,
                             math.sin(2 * math.pi * i / 28) * 0.116 * r_mul + 0.006,
                             0.072 + dz))
                for i in range(28)
            ]
            rings.append(ring)
        add_loft_rings(bm, rings, close_u=True, cap_bottom=True, cap_top=True)
        return [finalize_mesh("hat_headband", bm, mats["belt"], smooth=True)], None

    n_u = 20
    n_v = 12
    rings = []
    for iv in range(n_v):
        fv = iv / (n_v - 1)
        row = []
        for iu in range(n_u):
            fu = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = fu * (math.pi * 0.72)
            cx = math.sin(ang)
            cy = math.cos(ang)
            z = hc.z + 0.142 * (1.0 - fv * 1.15) - 0.14 * (fv ** 1.6)
            rx = 0.118 + 0.044 * fv
            ry = 0.128 + 0.034 * fv
            fold = 0.010 * math.sin(fu * 4.0 * math.pi) * fv
            row.append(Vector((cx * rx, cy * ry + 0.025 + fold, z)))
        inner = [pt + Vector((-pt.x * 0.06, -0.012, -0.006)) for pt in reversed(row)]
        rings.append(row + inner)
    add_loft_rings(bm, rings, close_u=True, cap_bottom=True, cap_top=True)
    return [finalize_mesh("hat_veil", bm, mats["robe"], smooth=True)], None


def export_glb(filepath, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        if o is not None:
            o.select_set(True)
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_morph=True,
        export_morph_normal=True,
        export_animations=False,
    )


def make_materials():
    return {
        "skin": make_mat("skin", (0.76, 0.56, 0.42, 1.0)),
        "zone_torso": make_mat("zone_torso", (0.76, 0.56, 0.42, 1.0)),
        "zone_upperArms": make_mat("zone_upperArms", (0.76, 0.56, 0.42, 1.0)),
        "zone_thighs": make_mat("zone_thighs", (0.76, 0.56, 0.42, 1.0)),
        "zone_shins": make_mat("zone_shins", (0.76, 0.56, 0.42, 1.0)),
        "zone_feet": make_mat("zone_feet", (0.76, 0.56, 0.42, 1.0)),
        "sclera": make_mat("sclera", (0.98, 0.96, 0.92, 1.0)),
        "eyes": make_mat("eyes", (0.28, 0.18, 0.12, 1.0)),
        "pupil": make_mat("pupil", (0.08, 0.05, 0.04, 1.0)),
        "mouth": make_mat("mouth", (0.42, 0.21, 0.18, 1.0)),
        "hair": make_mat("hair", (0.24, 0.15, 0.11, 1.0)),
        "beard": make_mat("beard", (0.24, 0.15, 0.11, 1.0)),
        "top": make_mat("top", (0.94, 0.89, 0.80, 1.0)),
        "bottom": make_mat("bottom", (0.56, 0.44, 0.34, 1.0)),
        "belt": make_mat("belt", (0.48, 0.30, 0.18, 1.0)),
        "robe": make_mat("robe", (0.62, 0.24, 0.20, 1.0)),
        "footwear": make_mat("footwear", (0.38, 0.24, 0.16, 1.0)),
    }


def generate_all():
    print(f"[Grace Studio] Generating stylized 3D assets into {OUT_DIR}")
    for arch, profile in ARCHETYPE_PROFILES.items():
        clear_scene()
        mats = make_materials()
        joints = compute_skeleton_joints(profile)
        arm = build_armature("Armature", joints)
        head_objs = build_head_and_face(profile, joints, arm, mats)
        body_objs = build_body_zones(profile, joints, arm, mats)
        export_glb(os.path.join(OUT_DIR, "bases", f"{arch}.glb"), [arm] + head_objs + body_objs)

        for gname, fn in [
            ("top_tunic", build_tunic_and_belt),
            ("bottom_trousers", build_trousers),
            ("footwear_sandals", build_sandals),
            ("robe_mantle", build_mantle),
            ("robe_full", build_full_robe),
        ]:
            clear_scene()
            mats = make_materials()
            joints = compute_skeleton_joints(profile)
            arm = build_armature("Armature", joints)
            g_objs = fn(profile, joints, arm, mats)
            export_glb(os.path.join(OUT_DIR, "wardrobe", arch, f"{gname}.glb"), [arm] + g_objs)

    for hstyle in ("long", "short", "braids", "updo"):
        clear_scene()
        mats = make_materials()
        objs, arm = build_hair_asset(hstyle, mats)
        export_glb(os.path.join(OUT_DIR, "hair", f"hair_{hstyle}.glb"), ([arm] if arm else []) + objs)

    for bstyle in ("full", "short"):
        clear_scene()
        mats = make_materials()
        objs, arm = build_beard_asset(bstyle, mats)
        export_glb(os.path.join(OUT_DIR, "beards", f"beard_{bstyle}.glb"), objs)

    for hat in ("headband", "veil"):
        clear_scene()
        mats = make_materials()
        objs, arm = build_hat_asset(hat, mats)
        export_glb(os.path.join(OUT_DIR, "hats", f"hat_{hat}.glb"), objs)

    print("[Grace Studio] Regenerated all 44 GLB assets.")


if __name__ == "__main__":
    generate_all()
