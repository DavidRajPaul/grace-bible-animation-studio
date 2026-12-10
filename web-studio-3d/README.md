# Grace Studio — Web Studio 3D

A 100% open-source, browser-based stylized 3D Character Creator and Animation Engine built on **Three.js** (MIT) and **`@pixiv/three-vrm`** (MIT), targeting **Style 1 — Cel-Shaded Toon 3D** (warm dark-brown `#2b1e18` ink outlines, flat 2-tone cel shading, classic animated-film proportions). No paid APIs, no bundler, no account required.

## Run locally (Desktop & iPhone)
From the repository root:
```sh
python3 -m http.server 8000
```
Open `http://localhost:8000/web-studio-3d/` on desktop, or open `http://<your-lan-ip>:8000/web-studio-3d/` from iPhone Safari on the same Wi-Fi network. You can also serve the repository root or `web-studio-3d/` directly from any static HTTPS host (GitHub Pages, Cloudflare Pages, Netlify) with zero build step.

## Reproducible Blender 3D Asset Pipeline (100% CC0)
All 44 modular stylized `.glb` assets in `web-studio-3d/assets/` are generated deterministically by `web-studio-3d/blender/generate_grace_assets.py` (original procedural Blender `bpy`/`bmesh` geometry, dedicated to the public domain under **CC0 1.0** for unrestricted commercial animation use):

```sh
blender --background --python web-studio-3d/blender/generate_grace_assets.py
```

Generated asset families:
- **6 Distinct Anatomical Archetype Bases** (`assets/bases/*.glb`): `adult_male`, `adult_female`, `child_boy`, `child_girl`, `elder_male`, `elder_female` — each smoothly weighted to the 19 canonical bones with cullable body zones (`zone_torso`, `zone_upperArms`, `zone_thighs`, `zone_shins`, `zone_feet`), 4 body morphs (`belly`, `shoulderWidth`, `chestBuild`, `hipWidth`), 2 face morphs (`jawWidth`, `age`), and 10 facial expression/viseme/blink morphs (`happy`, `sad`, `angry`, `surprised`, `aa`, `ee`, `ih`, `oh`, `ou`, `blink`).
- **30 Shared-Skeleton Garments** (`assets/wardrobe/<archetype>/*.glb`): `top_tunic` (with integrated contoured sleeves, vertical pleats, and knotted belt), `bottom_trousers`, `footwear_sandals`, `robe_mantle`, and `robe_full` — each carrying synchronized `belly`, `shoulderWidth`, `chestBuild`, and `hipWidth` shape keys plus leg-separated hem skinning.
- **8 Head-Local Modular Accessories** (`assets/hair/`, `assets/beards/`, `assets/hats/`): `hair_long` (7 articulated `sb_hair_*` SpringBone chains), `hair_short`, `hair_braids` (2 articulated `sb_hair_*` chains), `hair_updo`, `beard_full`, `beard_short`, `hat_headband`, and `hat_veil`.

## Tests & Acceptance Evidence Capture
```sh
# 1. Syntax & schema regression checks
for f in web-studio-3d/*.mjs; do node --check "$f"; done
node web-studio-3d/schema.test.mjs

# 2. Live Chromium WebGL smoke & rig regression test
python3 -m http.server 8000 --bind 127.0.0.1 &
node web-studio-3d/browser.test.mjs

# 3. Capture full Priority 5 acceptance screenshots + 360 turntable & 12s animation MP4 previews
node web-studio-3d/capture-acceptance.mjs
```

## Blender Export Contract (Custom GLB / VRM Imports)
- Metric units (`1 unit = 1 m`), origin at floor, glTF Y-up, facing `+Z`, applied transforms, self-contained `.glb` / `.vrm` (no Draco or external texture dependencies).
- Canonical 19 humanoid bones: `Hips`, `Spine`, `Chest`, `Neck`, `Head`, `LeftShoulder`, `LeftUpperArm`, `LeftLowerArm`, `LeftHand`, `RightShoulder`, `RightUpperArm`, `RightLowerArm`, `RightHand`, `LeftUpperLeg`, `LeftLowerLeg`, `LeftFoot`, `RightUpperLeg`, `RightLowerLeg`, `RightFoot`.
- Shared-skeleton clothing must use the exact same bind pose and export `belly`, `shoulderWidth`, `chestBuild`, `hipWidth` shape keys.
- Secondary spring chains use `sb_hair_*`, `sb_cloth_*`, or `sb_beard_*` bone names; the engine applies both sphere and capsule colliders (Head, Neck, Chest, Shoulders, Torso capsule, UpperArm capsules).
