# Cross-character deformation acceptance contract

Owner requirement (2026-12-08): anatomy, clothing and interaction fixes must be common to every supported character, regardless of sex, age, height or build. The woodcutter is a pilot, not the architecture.

## Shared implementation, calibrated data

Use one family-independent solver and rendering path per supported deformation class. Store family/view-specific sockets, rest lengths, widths, concealed overlap artwork, mesh weights, deformation bounds, corrective drawings and motion profiles as data. Do not introduce character-name branches or reuse the woodcutter's pixel coordinates for other artwork. Missing/incompatible calibration must fail preflight; never silently use an adult fallback for a child. Preserve metres as the canonical world unit; age, height, sex and body build are independent. Elderly and child gait profiles must be appropriate to their anatomy and acting, not scaled adult animation.

| Shared capability | Family-specific inputs | Acceptance |
|---|---|---|
| Shoulder, elbow, wrist, knee, ankle, neck | Rest skeleton, sockets, radii, hidden art, bend limits | Continuous anatomy, stable thickness, valid range, no gaps |
| Garment drape | Pattern/mesh, waist anchors, material, clearance, corrective artwork | Continuous silhouette, preserved material identity and coverage |
| Grip and transfer | Hand geometry, finger/thumb axes, object socket and contact surfaces | Actual contact, wrapping, release and transfer |
| Directional turns | Independently authored view-specific art and matching sockets | Consistent identity, no squash/flip substitution |
| Locomotion | Body proportions, age/build-specific gait and contact limits | Natural support, no sliding or inappropriate adult gait |

## Minimum visual coverage before shared acceptance

Independently calibrated, artist-grade families: adult male, adult female, boy, girl, older male, older female. Include slender, average, athletic and fuller/stocky builds across that matrix; add other supported age/build families incrementally. Each family must use the same solver interfaces. Exercise relevant walking/brisk/running or age-appropriate alternatives, joint bends, grip, turn and its compatible wardrobe. No requirement that an elderly or disabled character run beyond their authored range. Test closed knee-length tunic and a distinct authored garment, then extend by garment class (robes, dresses, skirts, trousers, shawls, sleeves). A second length of the same texture is not an independently authored family.

## Evidence gates

1. Shared unit tests on multiple independent synthetic calibrations, including invalid/missing data and incompatible parts.
2. Actual playable painted clips for every reference family and supported action, with enlarged joints and cloth crops.
3. Family-specific numeric checks complement visual inspection. No family marked supported without calibrated art and actual evidence.
4. Native Godot runtime and owner review before production acceptance. Record tested/untested combinations, not a claim of universal validation from one family.
5. Any future family can onboard by providing calibrated assets and passing the same gates, without modifying shared solver code. A legitimately different garment topology or locomotion class may use a reusable specialized solver, never a character-specific workaround.

Current state: only the adult-average side-view woodcutter calibration has painted diagnostic evidence. The new shoulder/wrist candidate is not accepted. The legacy body_fit registry still explicitly supports only one family; generalize this data contract and prove reuse before promoting the candidate. This document is a mandatory gate, not a claim that the other families already work.
