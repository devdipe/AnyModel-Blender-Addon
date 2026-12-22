# AnyModel Avatar Tools 2.10.3

Installable Blender add-on ZIP for Blender 4.2+ / 4.5.

## What's New in 2.10.3 (since 2.7.0)

- **Full `insideBounds` Collider Parity (2.10.3)**: Added `Inside bounds` toggle on sphere/capsule colliders matching `VRCPhysBoneCollider.insideBounds` and `BonePhysics.java` (`collide_inside(...)` in live preview, `.mcavatar` import, and export).
- **Full `_OutlineWidthMask` Parity (2.10.3)**: Added `Outline Width Mask` image field on materials (`outlineWidthMaskTex`) with `.mcavatar` import and roundtrip export so masked face/eyelash/clothing outlines match Unity and Minecraft.
- **Fixed `COPY_ROTATION` Space & Euler Order (2.10.2)**: Imported `VRCRotationConstraint` constraints now use `LOCAL`/`LOCAL` `ZXY` (matching `AvatarConstraints.java`), eliminating twisted sleeves, thighs, and flipped skirts during dances.
- **Accurate `lilToon` Viewport Shaders & Skeleton Rest/Facing (2.10.1)**: Added `toon_nodes.py` (`AnyModel/lilToon` Blender 4.2+ node graph: 2-step toon shadows, `MainTex HSVG` + color adjust mask, Unity-flipped normal maps, Rim Shade, MatCap 1st/2nd, Rim Light, Emission, Dissolve, Backface Color), fixed 180° Z facing and bone display scaling.
- **Full `.mcavatar` Importer (2.10.0)**: `File → Import → AnyModel Avatar (.mcavatar)` restoring rig, export metadata, skinned meshes, packed textures, `AMOR1` shape keys, shaders, face rig, VRChat/Legacy physics & colliders, pose constraints (`WorldAnchor`), and self-proximity contacts.
- **AnyModel v1.5+ Feature Parity (2.9.0 / 2.8.x)**: Calibrated 60 Hz VRChat PhysBone solver (`advanced`/`simplified`, `angle`/`hinge`/`polar`/`none` limits, `limitRotation`, `pbKey`, `plane` colliders), `materialSlotsByChunk`, `VRCAimConstraint`, self-proximity contacts, and float tracks (`materialFloats`/`physicsFloats`/`constraintFloats`).

## Install

1. Download `AnyModel_Blender_Addon-2.10.3-Blender-4.5.zip` from the **Assets** section below.
2. In Blender, open **Edit → Preferences → Add-ons → Install from Disk…**.
3. Select the ZIP, install it, and enable **AnyModel Avatar Tools**.
4. In the 3D View, press **N** and open the **AnyModel** tab.

Do not unpack the ZIP before installing it. The Minecraft JAR is distributed separately through CurseForge.
