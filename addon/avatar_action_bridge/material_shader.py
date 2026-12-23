# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
"""Unified AnyModel Toon Shader settings for Blender materials (full parity with AvatarMaterial.java)."""
import hashlib
import math
import shutil
from pathlib import Path
import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
)

BLEND_MODES_4 = [
    ("0", "Add", "Additive highlight"),
    ("1", "Multiply", "Multiplicative shading"),
    ("2", "Screen", "Soft screen highlight"),
    ("3", "Replace", "Alpha blend"),
]


# Copyright © 2026 devdipe (AnyModel). All Rights Reserved — viewing and official use only.
# Unauthorized modification, redistribution, or forks are prohibited.
# AI/LLM-assisted editing, refactoring, or rewriting requires the author's written permission.
class ANYMODEL_PG_material_shader(bpy.types.PropertyGroup):
    enabled: BoolProperty(
        name="Export Shader Settings",
        description="Export full AnyModel Toon Shader settings (lilToon / Poiyomi parity) into .mcavatar",
        default=False,
    )
    blend: EnumProperty(
        name="Blend Mode",
        items=[
            ("cutout", "Cutout", "Alpha clip using cutoff threshold"),
            ("opaque", "Opaque", "Fully solid surface"),
            ("transparent", "Transparent", "Alpha-blended transparent surface"),
        ],
        default="cutout",
    )
    cutoff: FloatProperty(name="Alpha Cutoff", default=0.1, min=0.0, max=0.99)
    cull: EnumProperty(
        name="Culling",
        items=[
            ("0", "Off (Double-Sided)", "Render both sides of faces"),
            ("1", "Frontface Cull", "Hide frontfaces"),
            ("2", "Backface Cull", "Hide backfaces"),
        ],
        default="0",
    )
    base_color: FloatVectorProperty(
        name="Base Tint", subtype="COLOR", size=4, default=(1.0, 1.0, 1.0, 1.0), min=0.0, max=4.0
    )

    # Lighting / General
    show_lighting: BoolProperty(name="Lighting & Normal", default=False)
    as_unlit: FloatProperty(name="As Unlit", default=0.0, min=0.0, max=1.0)
    light_min_limit: FloatProperty(name="Light Min Limit", default=0.05, min=0.0, max=1.0)
    bump_image: PointerProperty(name="Normal Map", type=bpy.types.Image)
    bump_scale: FloatProperty(name="Normal Strength", default=1.0, min=0.0, max=3.0)
    bump_st: FloatVectorProperty(name="Normal ST (ScaleXY, OffsetXY)", size=4, default=(1.0, 1.0, 0.0, 0.0))

    # Color Adjust (HSVG — lilToneCorrection exact parity; animatable via .avanim materialFloats)
    show_hsvg: BoolProperty(name="MainTex HSVG Color Adjust", default=False)
    hsvg_hue: FloatProperty(name="Hue (-1..1)", default=0.0, min=-1.0, max=1.0, options={"ANIMATABLE"})
    hsvg_saturation: FloatProperty(name="Saturation", default=1.0, min=0.0, max=4.0, options={"ANIMATABLE"})
    hsvg_value: FloatProperty(name="Value", default=1.0, min=0.0, max=4.0, options={"ANIMATABLE"})
    hsvg_gamma: FloatProperty(name="Gamma", default=1.0, min=0.0, max=4.0, options={"ANIMATABLE"})
    color_adjust_mask_image: PointerProperty(name="Color Adjust Mask", type=bpy.types.Image)

    # Toon Shadow (1st & 2nd)
    shadow_enabled: BoolProperty(name="Toon Shadow", default=True)
    shadow_color: FloatVectorProperty(
        name="Shadow Color", subtype="COLOR", size=3, default=(0.80, 0.75, 0.84), min=0.0, max=4.0
    )
    shadow_border: FloatProperty(name="Shadow Border", default=0.45, min=0.0, max=1.0)
    shadow_blur: FloatProperty(name="Shadow Blur", default=0.12, min=0.005, max=1.0)
    shadow_strength: FloatProperty(name="Shadow Strength", default=0.55, min=0.0, max=1.0)
    shadow_color_image: PointerProperty(name="Shadow Color Tex", type=bpy.types.Image)
    shadow_normal_strength: FloatProperty(name="Shadow Normal Strength", default=1.0, min=0.0, max=1.0)

    shadow2nd_enabled: BoolProperty(name="2nd Shadow", default=False)
    shadow2nd_color: FloatVectorProperty(
        name="2nd Shadow Color", subtype="COLOR", size=3, default=(0.58, 0.52, 0.65), min=0.0, max=4.0
    )
    shadow2nd_border: FloatProperty(name="2nd Shadow Border", default=0.25, min=0.0, max=1.0)
    shadow2nd_blur: FloatProperty(name="2nd Shadow Blur", default=0.15, min=0.005, max=1.0)
    shadow2nd_strength: FloatProperty(name="2nd Shadow Strength", default=0.45, min=0.0, max=1.0)
    shadow2nd_normal_strength: FloatProperty(name="2nd Shadow Normal Strength", default=1.0, min=0.0, max=1.0)

    # Rim Light & Rim Shade
    rim_enabled: BoolProperty(name="Rim Light", default=False)
    show_rim_ext: BoolProperty(name="Advanced Rim / Rim Shade", default=False)
    rim_color: FloatVectorProperty(
        name="Rim Color", subtype="COLOR", size=3, default=(1.0, 0.96, 1.0), min=0.0, max=4.0
    )
    rim_border: FloatProperty(name="Rim Border", default=0.55, min=0.0, max=1.0)
    rim_blur: FloatProperty(name="Rim Blur", default=0.25, min=0.01, max=1.0)
    rim_power: FloatProperty(name="Rim Fresnel Power", default=3.0, min=0.25, max=16.0)
    rim_strength: FloatProperty(name="Rim Strength", default=0.5, min=0.0, max=2.0)
    rim_blend_mode: EnumProperty(name="Rim Blend", items=BLEND_MODES_4, default="0")
    rim_shadow_mask: FloatProperty(name="Rim Shadow Mask", default=0.0, min=0.0, max=1.0)
    rim_main_strength: FloatProperty(name="Rim Main Strength", default=0.0, min=0.0, max=1.0)
    rim_enable_lighting: FloatProperty(name="Rim Enable Lighting", default=1.0, min=0.0, max=1.0)
    rim_dir_strength: FloatProperty(name="Rim Dir Strength", default=0.0, min=0.0, max=1.0)
    rim_dir_range: FloatProperty(name="Rim Dir Range", default=0.0, min=-1.0, max=2.0)
    rim_indir_range: FloatProperty(name="Rim Indirect Range", default=0.0, min=-1.0, max=2.0)
    rim_indir_border: FloatProperty(name="Rim Indirect Border", default=0.5, min=0.0, max=1.0)
    rim_indir_blur: FloatProperty(name="Rim Indirect Blur", default=0.1, min=0.01, max=1.0)
    rim_indir_color: FloatVectorProperty(
        name="Rim Indirect Color", subtype="COLOR", size=4, default=(1.0, 1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    rim_apply_transparency: BoolProperty(name="Rim Apply Transparency", default=True)

    rim_shade_enabled: BoolProperty(name="Rim Shade", default=False)
    rim_shade_color: FloatVectorProperty(
        name="Rim Shade Color", subtype="COLOR", size=3, default=(0.5, 0.5, 0.5), min=0.0, max=4.0
    )
    rim_shade_strength: FloatProperty(name="Rim Shade Strength", default=0.5, min=0.0, max=1.0)
    rim_shade_border: FloatProperty(name="Rim Shade Border", default=0.5, min=0.0, max=1.0)
    rim_shade_blur: FloatProperty(name="Rim Shade Blur", default=1.0, min=0.01, max=1.0)
    rim_shade_power: FloatProperty(name="Rim Shade Power", default=1.0, min=0.25, max=16.0)

    # MatCap 1st
    matcap_enabled: BoolProperty(name="MatCap", default=False)
    show_matcap_ext: BoolProperty(name="MatCap Advanced", default=False)
    matcap_image: PointerProperty(name="MatCap Texture", type=bpy.types.Image)
    matcap_mask_image: PointerProperty(name="MatCap Mask", type=bpy.types.Image)
    matcap_color: FloatVectorProperty(
        name="MatCap Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    matcap_strength: FloatProperty(name="MatCap Strength", default=0.5, min=0.0, max=2.0)
    matcap_mode: EnumProperty(name="MatCap Blend", items=BLEND_MODES_4, default="0")
    matcap_main_strength: FloatProperty(name="MatCap Main Strength", default=0.0, min=0.0, max=1.0)
    matcap_shadow_mask: FloatProperty(name="MatCap Shadow Mask", default=0.0, min=0.0, max=1.0)
    matcap_enable_lighting: FloatProperty(name="MatCap Enable Lighting", default=1.0, min=0.0, max=1.0)
    matcap_normal_strength: FloatProperty(name="MatCap Normal Strength", default=1.0, min=0.0, max=1.0)
    matcap_st: FloatVectorProperty(name="MatCap ST", size=4, default=(1.0, 1.0, 0.0, 0.0))
    matcap_bump_image: PointerProperty(name="MatCap Normal Map", type=bpy.types.Image)
    matcap_bump_scale: FloatProperty(name="MatCap Normal Scale", default=0.0, min=0.0, max=3.0)
    matcap_bump_st: FloatVectorProperty(name="MatCap Normal ST", size=4, default=(1.0, 1.0, 0.0, 0.0))
    matcap_apply_transparency: BoolProperty(name="MatCap Apply Transparency", default=True)

    # MatCap 2nd
    matcap2nd_enabled: BoolProperty(name="MatCap 2nd", default=False)
    matcap2nd_image: PointerProperty(name="MatCap 2nd Texture", type=bpy.types.Image)
    matcap2nd_mask_image: PointerProperty(name="MatCap 2nd Mask", type=bpy.types.Image)
    matcap2nd_color: FloatVectorProperty(
        name="MatCap 2nd Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    matcap2nd_strength: FloatProperty(name="MatCap 2nd Strength", default=0.5, min=0.0, max=2.0)
    matcap2nd_mode: EnumProperty(name="MatCap 2nd Blend", items=BLEND_MODES_4, default="0")
    matcap2nd_main_strength: FloatProperty(name="MatCap 2nd Main Strength", default=0.0, min=0.0, max=1.0)
    matcap2nd_shadow_mask: FloatProperty(name="MatCap 2nd Shadow Mask", default=0.0, min=0.0, max=1.0)
    matcap2nd_enable_lighting: FloatProperty(name="MatCap 2nd Enable Lighting", default=1.0, min=0.0, max=1.0)
    matcap2nd_normal_strength: FloatProperty(name="MatCap 2nd Normal Strength", default=1.0, min=0.0, max=1.0)
    matcap2nd_st: FloatVectorProperty(name="MatCap 2nd ST", size=4, default=(1.0, 1.0, 0.0, 0.0))
    matcap2nd_apply_transparency: BoolProperty(name="MatCap 2nd Apply Transparency", default=True)

    # Emission
    emission_enabled: BoolProperty(name="Emission (Glow)", default=False)
    emission_image: PointerProperty(name="Emission Map", type=bpy.types.Image)
    emission_color: FloatVectorProperty(
        name="Emission Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    emission_strength: FloatProperty(name="Emission Strength", default=1.0, min=0.0, max=4.0)
    emission_main_strength: FloatProperty(name="Emission Main Strength", default=0.0, min=0.0, max=1.0)
    emission_opacity: FloatProperty(name="Emission Opacity", default=1.0, min=0.0, max=1.0)
    emission_blend_mode: EnumProperty(name="Emission Blend", items=BLEND_MODES_4, default="1")
    emission_linear: BoolProperty(name="Emission Linear Space", default=False)

    # Backlight & Backface Color
    show_backlight: BoolProperty(name="Backlight / Backface", default=False)
    backlight_enabled: BoolProperty(name="Backlight", default=False)
    backlight_color: FloatVectorProperty(
        name="Backlight Color", subtype="COLOR", size=3, default=(1.0, 0.96, 0.92), min=0.0, max=4.0
    )
    backlight_strength: FloatProperty(name="Backlight Strength", default=0.35, min=0.0, max=2.0)
    backlight_border: FloatProperty(name="Backlight Border", default=0.35, min=0.0, max=1.0)
    backlight_blur: FloatProperty(name="Backlight Blur", default=0.35, min=0.01, max=1.0)
    backlight_main_strength: FloatProperty(name="Backlight Main Strength", default=0.0, min=0.0, max=1.0)
    backface_color_enabled: BoolProperty(name="Override Backface Color", default=False)
    backface_color: FloatVectorProperty(
        name="Backface Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )

    # Reflection & Specular (+ Aniso)
    reflection_enabled: BoolProperty(name="Reflection / Specular", default=False)
    show_reflection: BoolProperty(name="Reflection Advanced", default=False)
    apply_reflection: BoolProperty(name="Apply Reflection", default=True)
    apply_specular: BoolProperty(name="Apply Specular", default=True)
    metallic: FloatProperty(name="Metallic", default=0.0, min=0.0, max=1.0)
    smoothness: FloatProperty(name="Smoothness", default=0.5, min=0.0, max=1.0)
    reflectance: FloatProperty(name="Reflectance", default=0.04, min=0.0, max=1.0)
    reflection_blend_mode: EnumProperty(name="Reflection Blend", items=BLEND_MODES_4, default="0")
    specular_toon: BoolProperty(name="Toon Specular", default=False)
    specular_border: FloatProperty(name="Specular Border", default=0.5, min=0.0, max=1.0)
    specular_blur: FloatProperty(name="Specular Blur", default=0.0, min=0.0, max=1.0)
    reflection_color: FloatVectorProperty(
        name="Reflection Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    reflection_strength: FloatProperty(name="Reflection Strength", default=1.0, min=0.0, max=2.0)
    reflection_color_image: PointerProperty(name="Reflection Color Tex", type=bpy.types.Image)
    reflection_tex_st: FloatVectorProperty(name="Reflection Tex ST", size=4, default=(1.0, 1.0, 0.0, 0.0))
    reflection_cube_override: BoolProperty(name="Override Cube Reflection", default=False)
    reflection_cube_color: FloatVectorProperty(
        name="Cube Color", subtype="COLOR", size=3, default=(1.0, 1.0, 1.0), min=0.0, max=4.0
    )
    reflection_cube_enable_lighting: FloatProperty(name="Cube Enable Lighting", default=1.0, min=0.0, max=1.0)
    reflection_cube_image: PointerProperty(name="Cube Reflection Tex", type=bpy.types.Image)
    reflection_normal_strength: FloatProperty(name="Reflection Normal Strength", default=1.0, min=0.0, max=1.0)
    specular_normal_strength: FloatProperty(name="Specular Normal Strength", default=1.0, min=0.0, max=1.0)
    gsaa_strength: FloatProperty(name="GSAA Strength", default=0.0, min=0.0, max=1.0)
    packed_mask_image: PointerProperty(name="Packed Metallic/Smoothness Mask", type=bpy.types.Image)
    reflection_apply_transparency: BoolProperty(name="Reflection Apply Transparency", default=True)

    aniso_enabled: BoolProperty(name="Anisotropic Highlight", default=False)
    aniso_scale: FloatProperty(name="Aniso Scale", default=1.0, min=-1.0, max=1.0)
    aniso_tangent_width: FloatProperty(name="Aniso Tangent Width", default=1.0, min=0.05, max=16.0)
    aniso_bitangent_width: FloatProperty(name="Aniso Bitangent Width", default=1.0, min=0.05, max=16.0)
    aniso_specular_strength: FloatProperty(name="Aniso Specular Strength", default=1.0, min=0.0, max=4.0)
    aniso_shift: FloatProperty(name="Aniso Shift", default=0.0, min=-2.0, max=2.0)

    # Dissolve (animatable via .avanim materialFloats)
    show_dissolve: BoolProperty(name="Dissolve / Reveal", default=False)
    dissolve_enabled: BoolProperty(name="Enable Dissolve", default=False)
    dissolve_mask_image: PointerProperty(name="Dissolve Mask", type=bpy.types.Image)
    dissolve_mode: FloatProperty(
        name="Dissolve Mode", description="0=Off, 1=Alpha, 2=UV, 3=Position", default=0.0, min=0.0, max=4.0, options={"ANIMATABLE"}
    )
    dissolve_shape: FloatProperty(name="Dissolve Shape", default=0.0, min=-4.0, max=4.0, options={"ANIMATABLE"})
    dissolve_progress: FloatProperty(
        name="Dissolve Progress", description="Animate from -0.1 (visible) to 1.1 (dissolved)", default=-0.1, min=-4.0, max=4.0, options={"ANIMATABLE"}
    )
    dissolve_blur: FloatProperty(name="Dissolve Edge Blur", default=0.05, min=0.002, max=4.0, options={"ANIMATABLE"})
    dissolve_color: FloatVectorProperty(
        name="Dissolve Edge Color", subtype="COLOR", size=4, default=(1.0, 1.0, 1.0, 1.0), min=0.0, max=4.0
    )

    # Per-Material Outline
    outline_enabled: BoolProperty(name="Outline", default=True)
    outline_color: FloatVectorProperty(
        name="Outline Color", subtype="COLOR", size=3, default=(0.12, 0.08, 0.14), min=0.0, max=4.0
    )
    outline_width: FloatProperty(name="Outline Width", default=1.0, min=0.0, max=4.0)
    outline_fix_width: FloatProperty(name="Outline Fix Width", default=0.5, min=0.0, max=1.0)
    outline_width_mask_image: PointerProperty(
        name="Outline Width Mask",
        description="Optional lilToon _OutlineWidthMask (red channel multiplies outline width; 0 hides outline on lashes/brows)",
        type=bpy.types.Image,
    )


def _find_linked_image(socket, seen=None):
    if not socket or not socket.is_linked:
        return None
    seen = set() if seen is None else seen
    pending = [link.from_node for link in socket.links]
    while pending:
        node = pending.pop(0)
        ptr = node.as_pointer()
        if ptr in seen:
            continue
        seen.add(ptr)
        if node.type == "TEX_IMAGE" and node.image:
            return node.image
        pending.extend(link.from_node for s in node.inputs for link in s.links)
    return None



class ANYMODEL_OT_shader_detect(bpy.types.Operator):
    bl_idname = "anymodel.shader_detect"
    bl_label = "Auto-Detect from Nodes"
    bl_description = "Read Emission, Normal Map, Metallic, Roughness, Alpha and Blend from Principled BSDF"

    def execute(self, context):
        mat = getattr(context, "material", None)
        if mat is None:
            return {"CANCELLED"}
        s = mat.anymodel_shader
        s.enabled = True
        if mat.use_nodes and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    em_str = node.inputs.get("Emission Strength")
                    em_col = node.inputs.get("Emission Color") or node.inputs.get("Emission")
                    if em_str and em_str.default_value > 0.01:
                        s.emission_enabled = True
                        s.emission_strength = min(4.0, float(em_str.default_value))
                        if em_col:
                            img = _find_linked_image(em_col)
                            if img is not None:
                                s.emission_image = img
                            else:
                                c = em_col.default_value
                                s.emission_color = (c[0], c[1], c[2])
                    norm_in = node.inputs.get("Normal")
                    if norm_in and norm_in.is_linked:
                        n_node = norm_in.links[0].from_node
                        if n_node.type == "NORMAL_MAP":
                            s.bump_scale = max(0.0, min(3.0, float(n_node.inputs["Strength"].default_value)))
                            img = _find_linked_image(n_node.inputs.get("Color"))
                            if img is not None:
                                s.bump_image = img
                        else:
                            img = _find_linked_image(norm_in)
                            if img is not None:
                                s.bump_image = img
                    met_in = node.inputs.get("Metallic")
                    rgh_in = node.inputs.get("Roughness")
                    if met_in and not met_in.is_linked and met_in.default_value > 0.05:
                        s.reflection_enabled = True
                        s.metallic = max(0.0, min(1.0, float(met_in.default_value)))
                    if rgh_in and not rgh_in.is_linked:
                        s.smoothness = max(0.0, min(1.0, 1.0 - float(rgh_in.default_value)))
                    break
        if hasattr(mat, "blend_method"):
            bm = mat.blend_method
            if bm == "BLEND":
                s.blend = "transparent"
            elif bm == "OPAQUE":
                s.blend = "opaque"
            else:
                s.blend = "cutout"
        self.report({"INFO"}, f"Detected shader settings for {mat.name}")
        return {"FINISHED"}


class ANYMODEL_OT_shader_rebuild(bpy.types.Operator):
    bl_idname = "anymodel.shader_rebuild"
    bl_label = "Update Viewport Shader"
    bl_description = "Rebuild Blender shader nodes on this material to preview AnyModel Toon Shader (lilToon parity)"

    def execute(self, context):
        mat = getattr(context, "material", None)
        if mat is None or not mat.anymodel_shader.enabled:
            return {"CANCELLED"}
        from .toon_nodes import build_toon_node_tree
        build_toon_node_tree(mat)
        self.report({"INFO"}, f"Updated toon viewport shader for {mat.name}")
        return {"FINISHED"}


class ANYMODEL_OT_shader_preset(bpy.types.Operator):
    bl_idname = "anymodel.shader_preset"
    bl_label = "Apply Toon Preset"
    preset: EnumProperty(
        items=[
            ("LILTOON", "lilToon Soft", ""),
            ("HAIR", "Hair Rim + Shadow", ""),
            ("GLOW", "Glowing Eyes / Neon", ""),
            ("METAL", "Glossy / Metallic", ""),
        ]
    )

    def execute(self, context):
        mat = getattr(context, "material", None)
        if mat is None:
            return {"CANCELLED"}
        s = mat.anymodel_shader
        s.enabled = True
        if self.preset == "LILTOON":
            s.shadow_enabled = True
            s.shadow_color = (0.82, 0.76, 0.85)
            s.shadow_border = 0.45
            s.shadow_blur = 0.14
            s.shadow_strength = 0.50
            s.rim_enabled = True
            s.rim_color = (1.0, 0.96, 1.0)
            s.rim_border = 0.58
            s.rim_blur = 0.25
            s.rim_power = 3.0
            s.rim_strength = 0.35
        elif self.preset == "HAIR":
            s.shadow_enabled = True
            s.shadow_color = (0.72, 0.66, 0.78)
            s.shadow_border = 0.48
            s.shadow_blur = 0.10
            s.shadow_strength = 0.62
            s.rim_enabled = True
            s.rim_color = (1.0, 0.95, 1.0)
            s.rim_border = 0.50
            s.rim_blur = 0.20
            s.rim_power = 2.6
            s.rim_strength = 0.55
            s.aniso_enabled = True
            s.aniso_tangent_width = 0.6
            s.aniso_bitangent_width = 4.0
            s.aniso_specular_strength = 0.5
        elif self.preset == "METAL":
            s.reflection_enabled = True
            s.apply_reflection = True
            s.apply_specular = True
            s.metallic = 0.85
            s.smoothness = 0.82
            s.specular_toon = False
            s.reflection_strength = 1.0
        elif self.preset == "GLOW":
            s.emission_enabled = True
            s.emission_strength = 1.25
            s.shadow_enabled = False
        return {"FINISHED"}


class ANYMODEL_PT_material_shader(bpy.types.Panel):
    bl_label = "AnyModel Toon Shader (lilToon / Poiyomi)"
    bl_idname = "ANYMODEL_PT_material_shader"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "material"

    @classmethod
    def poll(cls, context):
        return getattr(context, "material", None) is not None

    def draw(self, context):
        layout = self.layout
        mat = context.material
        s = mat.anymodel_shader
        layout.prop(s, "enabled")

        row = layout.row(align=True)
        row.operator("anymodel.shader_detect", icon="EYEDROPPER")
        for pid, label in (("LILTOON", "lilToon"), ("HAIR", "Hair"), ("METAL", "Metal"), ("GLOW", "Glow")):
            row.operator("anymodel.shader_preset", text=label).preset = pid
        if s.enabled:
            layout.operator("anymodel.shader_rebuild", icon="SHADING_RENDERED")

        col = layout.column()
        col.enabled = s.enabled
        col.prop(s, "base_color")
        col.prop(s, "blend")
        if s.blend == "cutout":
            col.prop(s, "cutoff")
        col.prop(s, "cull")

        # Lighting & Normal Map
        box = col.box()
        box.prop(s, "show_lighting", icon="TRIA_DOWN" if s.show_lighting else "TRIA_RIGHT", emboss=False)
        if s.show_lighting:
            box.prop(s, "as_unlit")
            box.prop(s, "light_min_limit")
            box.prop(s, "bump_image")
            if s.bump_image:
                box.prop(s, "bump_scale")
                box.prop(s, "bump_st")

        # Color Adjust HSVG
        box = col.box()
        box.prop(s, "show_hsvg", icon="TRIA_DOWN" if s.show_hsvg else "TRIA_RIGHT", emboss=False)
        if s.show_hsvg:
            box.prop(s, "hsvg_hue")
            box.prop(s, "hsvg_saturation")
            box.prop(s, "hsvg_value")
            box.prop(s, "hsvg_gamma")
            box.prop(s, "color_adjust_mask_image")
            box.label(text="Key HSVG values for .avanim materialFloats.", icon="KEYINGSET")

        # Toon Shadow 1st & 2nd
        box = col.box()
        box.prop(s, "shadow_enabled")
        if s.shadow_enabled:
            box.prop(s, "shadow_color")
            box.prop(s, "shadow_border")
            box.prop(s, "shadow_blur")
            box.prop(s, "shadow_strength")
            box.prop(s, "shadow_color_image")
            box.prop(s, "shadow_normal_strength")
            box.prop(s, "shadow2nd_enabled")
            if s.shadow2nd_enabled:
                sub = box.box()
                sub.prop(s, "shadow2nd_color")
                sub.prop(s, "shadow2nd_border")
                sub.prop(s, "shadow2nd_blur")
                sub.prop(s, "shadow2nd_strength")
                sub.prop(s, "shadow2nd_normal_strength")

        # Rim Light & Rim Shade
        box = col.box()
        box.prop(s, "rim_enabled")
        if s.rim_enabled:
            box.prop(s, "rim_color")
            box.prop(s, "rim_border")
            box.prop(s, "rim_blur")
            box.prop(s, "rim_power")
            box.prop(s, "rim_strength")
            box.prop(s, "show_rim_ext", icon="TRIA_DOWN" if s.show_rim_ext else "TRIA_RIGHT", emboss=False)
            if s.show_rim_ext:
                box.prop(s, "rim_blend_mode")
                box.prop(s, "rim_shadow_mask")
                box.prop(s, "rim_main_strength")
                box.prop(s, "rim_enable_lighting")
                box.prop(s, "rim_dir_strength")
                box.prop(s, "rim_dir_range")
                box.prop(s, "rim_indir_range")
                box.prop(s, "rim_indir_border")
                box.prop(s, "rim_indir_blur")
                box.prop(s, "rim_indir_color")
                box.prop(s, "rim_apply_transparency")
        box.prop(s, "rim_shade_enabled")
        if s.rim_shade_enabled:
            sub = box.box()
            sub.prop(s, "rim_shade_color")
            sub.prop(s, "rim_shade_strength")
            sub.prop(s, "rim_shade_border")
            sub.prop(s, "rim_shade_blur")
            sub.prop(s, "rim_shade_power")

        # MatCap 1st & 2nd
        box = col.box()
        box.prop(s, "matcap_enabled")
        if s.matcap_enabled:
            box.prop(s, "matcap_image")
            box.prop(s, "matcap_color")
            box.prop(s, "matcap_mode")
            box.prop(s, "matcap_strength")
            box.prop(s, "show_matcap_ext", icon="TRIA_DOWN" if s.show_matcap_ext else "TRIA_RIGHT", emboss=False)
            if s.show_matcap_ext:
                box.prop(s, "matcap_mask_image")
                box.prop(s, "matcap_main_strength")
                box.prop(s, "matcap_shadow_mask")
                box.prop(s, "matcap_enable_lighting")
                box.prop(s, "matcap_normal_strength")
                box.prop(s, "matcap_st")
                box.prop(s, "matcap_bump_image")
                if s.matcap_bump_image:
                    box.prop(s, "matcap_bump_scale")
                    box.prop(s, "matcap_bump_st")
                box.prop(s, "matcap_apply_transparency")
        box.prop(s, "matcap2nd_enabled")
        if s.matcap2nd_enabled:
            sub = box.box()
            sub.prop(s, "matcap2nd_image")
            sub.prop(s, "matcap2nd_mask_image")
            sub.prop(s, "matcap2nd_color")
            sub.prop(s, "matcap2nd_mode")
            sub.prop(s, "matcap2nd_strength")
            sub.prop(s, "matcap2nd_main_strength")
            sub.prop(s, "matcap2nd_shadow_mask")
            sub.prop(s, "matcap2nd_enable_lighting")
            sub.prop(s, "matcap2nd_normal_strength")
            sub.prop(s, "matcap2nd_st")
            sub.prop(s, "matcap2nd_apply_transparency")

        # Emission
        box = col.box()
        box.prop(s, "emission_enabled")
        if s.emission_enabled:
            box.prop(s, "emission_image")
            box.prop(s, "emission_color")
            box.prop(s, "emission_strength")
            box.prop(s, "emission_main_strength")
            box.prop(s, "emission_opacity")
            box.prop(s, "emission_blend_mode")
            box.prop(s, "emission_linear")

        # Backlight / Backface
        box = col.box()
        box.prop(s, "show_backlight", icon="TRIA_DOWN" if s.show_backlight else "TRIA_RIGHT", emboss=False)
        if s.show_backlight:
            box.prop(s, "backlight_enabled")
            if s.backlight_enabled:
                box.prop(s, "backlight_color")
                box.prop(s, "backlight_strength")
                box.prop(s, "backlight_border")
                box.prop(s, "backlight_blur")
                box.prop(s, "backlight_main_strength")
            box.prop(s, "backface_color_enabled")
            if s.backface_color_enabled:
                box.prop(s, "backface_color")

        # Reflection / Specular / Aniso
        box = col.box()
        box.prop(s, "reflection_enabled")
        if s.reflection_enabled:
            box.prop(s, "metallic")
            box.prop(s, "smoothness")
            box.prop(s, "reflection_strength")
            box.prop(s, "reflection_color")
            box.prop(s, "show_reflection", icon="TRIA_DOWN" if s.show_reflection else "TRIA_RIGHT", emboss=False)
            if s.show_reflection:
                box.prop(s, "apply_reflection")
                box.prop(s, "apply_specular")
                box.prop(s, "reflectance")
                box.prop(s, "reflection_blend_mode")
                box.prop(s, "specular_toon")
                if s.specular_toon:
                    box.prop(s, "specular_border")
                    box.prop(s, "specular_blur")
                box.prop(s, "reflection_color_image")
                box.prop(s, "reflection_tex_st")
                box.prop(s, "packed_mask_image")
                box.prop(s, "reflection_cube_override")
                if s.reflection_cube_override:
                    box.prop(s, "reflection_cube_color")
                    box.prop(s, "reflection_cube_enable_lighting")
                    box.prop(s, "reflection_cube_image")
                box.prop(s, "reflection_normal_strength")
                box.prop(s, "specular_normal_strength")
                box.prop(s, "gsaa_strength")
                box.prop(s, "reflection_apply_transparency")
        box.prop(s, "aniso_enabled")
        if s.aniso_enabled:
            sub = box.box()
            sub.prop(s, "aniso_scale")
            sub.prop(s, "aniso_tangent_width")
            sub.prop(s, "aniso_bitangent_width")
            sub.prop(s, "aniso_specular_strength")
            sub.prop(s, "aniso_shift")

        # Dissolve / Reveal
        box = col.box()
        box.prop(s, "show_dissolve", icon="TRIA_DOWN" if s.show_dissolve else "TRIA_RIGHT", emboss=False)
        if s.show_dissolve:
            box.prop(s, "dissolve_enabled")
            if s.dissolve_enabled:
                box.prop(s, "dissolve_mask_image")
                box.prop(s, "dissolve_mode")
                box.prop(s, "dissolve_shape")
                box.prop(s, "dissolve_progress")
                box.prop(s, "dissolve_blur")
                box.prop(s, "dissolve_color")
                box.label(text="Key dissolve_mode/progress for .avanim reveal.", icon="KEYINGSET")

        # Outline
        box = col.box()
        box.prop(s, "outline_enabled")
        if s.outline_enabled:
            box.prop(s, "outline_color")
            box.prop(s, "outline_width")
            box.prop(s, "outline_fix_width")
            box.prop(s, "outline_width_mask_image")


def _export_aux_image(image, directory, extra_textures, prefix):
    if image is None:
        return ""
    key = f"aux_{image.as_pointer()}"
    if key in extra_textures:
        return extra_textures[key]
    tmp = Path(directory) / f"_{prefix}_{len(extra_textures)}.png"
    prev_fmt = image.file_format
    prev_path = image.filepath_raw
    saved = False
    try:
        image.filepath_raw = str(tmp)
        image.file_format = "PNG"
        image.save()
        saved = tmp.is_file()
    except Exception:
        saved = False
    finally:
        image.filepath_raw = prev_path
        image.file_format = prev_fmt
    if not saved:
        try:
            from .avatar_export import _copy_image_pixels
            copied = _copy_image_pixels(image, Path(directory))
            try:
                copied.filepath_raw = str(tmp)
                copied.file_format = "PNG"
                copied.save()
                saved = tmp.is_file()
            finally:
                bpy.data.images.remove(copied)
        except Exception:
            return ""
    if not saved:
        return ""
    data = tmp.read_bytes()
    h = hashlib.sha256(data).hexdigest()[:8]
    fname = f"{prefix}_{h}.png"
    dst = Path(directory) / fname
    if not dst.exists():
        shutil.move(str(tmp), str(dst))
    elif tmp.exists():
        tmp.unlink()
    extra_textures[key] = fname
    return fname


def _st_list(vec):
    v = [float(x) if math.isfinite(x) else (1.0 if i < 2 else 0.0) for i, x in enumerate(vec)]
    if abs(v[0]) < 1e-4:
        v[0] = 1.0
    if abs(v[1]) < 1e-4:
        v[1] = 1.0
    return v


def minimal_material_slot(mat):
    """Minimal slot descriptor for chunks whose material does not enable custom shader settings."""
    blend = "cutout"
    if mat is not None and hasattr(mat, "blend_method"):
        if mat.blend_method == "BLEND":
            blend = "transparent"
        elif mat.blend_method == "OPAQUE":
            blend = "opaque"
    return {
        "shader": "blender_toon",
        "color": [1.0, 1.0, 1.0, 1.0],
        "cutoff": 0.1,
        "cull": 0,
        "blend": blend,
        "outlineEnabled": False,
    }


def export_material_shader(mat, directory, extra_textures, *, always=False):
    """Return a unified AnyModel material dict matching AvatarMaterial.java."""
    if mat is None or not hasattr(mat, "anymodel_shader"):
        return minimal_material_slot(mat) if always else None
    s = mat.anymodel_shader
    if not s.enabled:
        return minimal_material_slot(mat) if always else None

    def aux(img, prefix):
        return _export_aux_image(img, directory, extra_textures, prefix) if img is not None else ""

    bump_file = aux(s.bump_image, "normal")
    sh_tex_file = aux(s.shadow_color_image, "shadow") if s.shadow_enabled else ""
    adj_mask_file = aux(s.color_adjust_mask_image, "adjmask")

    mc_file = aux(s.matcap_image, "matcap") if s.matcap_enabled else ""
    mc_mask_file = aux(s.matcap_mask_image, "mcmask") if s.matcap_enabled else ""
    mc_bump_file = aux(s.matcap_bump_image, "mcnorm") if s.matcap_enabled else ""

    mc2_file = aux(s.matcap2nd_image, "matcap2") if s.matcap2nd_enabled else ""
    mc2_mask_file = aux(s.matcap2nd_mask_image, "mc2mask") if s.matcap2nd_enabled else ""

    em_file = aux(s.emission_image, "emission") if s.emission_enabled else ""

    refl_tex_file = aux(s.reflection_color_image, "reflcol") if s.reflection_enabled else ""
    refl_cube_file = aux(s.reflection_cube_image, "reflcube") if (s.reflection_enabled and s.reflection_cube_override) else ""
    packed_file = aux(s.packed_mask_image, "packed") if s.reflection_enabled else ""

    dis_mask_file = aux(s.dissolve_mask_image, "dissolve") if s.dissolve_enabled else ""
    out_mask_file = aux(s.outline_width_mask_image, "outmask") if s.outline_enabled else ""

    out = {
        "shader": "blender_toon",
        "color": [float(c) for c in s.base_color],
        "cutoff": float(s.cutoff),
        "cull": int(s.cull),
        "blend": str(s.blend),
        "asUnlit": float(s.as_unlit),
        "lightMinLimit": float(s.light_min_limit),
        "bumpMapTex": bump_file,
        "bumpScale": float(s.bump_scale),
        "bumpMapST": _st_list(s.bump_st),
        "mainTexHSVG": [float(s.hsvg_hue), float(s.hsvg_saturation), float(s.hsvg_value), float(s.hsvg_gamma)],
        "colorAdjustMaskTex": adj_mask_file,
        "shadowEnabled": bool(s.shadow_enabled),
        "shadowColor": [float(c) for c in s.shadow_color],
        "shadowBorder": float(s.shadow_border),
        "shadowBlur": float(s.shadow_blur),
        "shadowStrength": float(s.shadow_strength),
        "shadowColorTex": sh_tex_file,
        "shadowNormalStrength": float(s.shadow_normal_strength),
        "shadow2ndEnabled": bool(s.shadow2nd_enabled),
        "shadow2ndColor": [float(c) for c in s.shadow2nd_color],
        "shadow2ndBorder": float(s.shadow2nd_border),
        "shadow2ndBlur": float(s.shadow2nd_blur),
        "shadow2ndStrength": float(s.shadow2nd_strength),
        "shadow2ndNormalStrength": float(s.shadow2nd_normal_strength),
        "rimEnabled": bool(s.rim_enabled),
        "rimColor": [float(c) for c in s.rim_color],
        "rimBorder": float(s.rim_border),
        "rimBlur": float(s.rim_blur),
        "rimPower": float(s.rim_power),
        "rimStrength": float(s.rim_strength),
        "rimBlendMode": int(s.rim_blend_mode),
        "rimShadowMask": float(s.rim_shadow_mask),
        "rimMainStrength": float(s.rim_main_strength),
        "rimEnableLighting": float(s.rim_enable_lighting),
        "rimDirStrength": float(s.rim_dir_strength),
        "rimDirRange": float(s.rim_dir_range),
        "rimIndirRange": float(s.rim_indir_range),
        "rimIndirBorder": float(s.rim_indir_border),
        "rimIndirBlur": float(s.rim_indir_blur),
        "rimIndirColor": [float(c) for c in s.rim_indir_color],
        "rimApplyTransparency": bool(s.rim_apply_transparency),
        "rimShadeEnabled": bool(s.rim_shade_enabled),
        "rimShadeColor": [float(c) for c in s.rim_shade_color],
        "rimShadeStrength": float(s.rim_shade_strength),
        "rimShadeBorder": float(s.rim_shade_border),
        "rimShadeBlur": float(s.rim_shade_blur),
        "rimShadePower": float(s.rim_shade_power),
        "matcapEnabled": bool(s.matcap_enabled and mc_file),
        "matcapTex": mc_file,
        "matcapMaskTex": mc_mask_file,
        "matcapColor": [float(c) for c in s.matcap_color],
        "matcapStrength": float(s.matcap_strength),
        "matcapMode": int(s.matcap_mode),
        "matcapMainStrength": float(s.matcap_main_strength),
        "matcapShadowMask": float(s.matcap_shadow_mask),
        "matcapEnableLighting": float(s.matcap_enable_lighting),
        "matcapNormalStrength": float(s.matcap_normal_strength),
        "matcapST": _st_list(s.matcap_st),
        "matcapBumpMapTex": mc_bump_file,
        "matcapBumpScale": float(s.matcap_bump_scale),
        "matcapBumpMapST": _st_list(s.matcap_bump_st),
        "matcapApplyTransparency": bool(s.matcap_apply_transparency),
        "matcap2ndEnabled": bool(s.matcap2nd_enabled and mc2_file),
        "matcap2ndTex": mc2_file,
        "matcap2ndMaskTex": mc2_mask_file,
        "matcap2ndColor": [float(c) for c in s.matcap2nd_color],
        "matcap2ndStrength": float(s.matcap2nd_strength),
        "matcap2ndMode": int(s.matcap2nd_mode),
        "matcap2ndMainStrength": float(s.matcap2nd_main_strength),
        "matcap2ndShadowMask": float(s.matcap2nd_shadow_mask),
        "matcap2ndEnableLighting": float(s.matcap2nd_enable_lighting),
        "matcap2ndNormalStrength": float(s.matcap2nd_normal_strength),
        "matcap2ndST": _st_list(s.matcap2nd_st),
        "matcap2ndApplyTransparency": bool(s.matcap2nd_apply_transparency),
        "emissionEnabled": bool(s.emission_enabled),
        "emissionTex": em_file,
        "emissionColor": [float(c) for c in s.emission_color],
        "emissionStrength": float(s.emission_strength),
        "emissionMainStrength": float(s.emission_main_strength),
        "emissionOpacity": float(s.emission_opacity),
        "emissionBlendMode": int(s.emission_blend_mode),
        "emissionLinear": bool(s.emission_linear),
        "backlightEnabled": bool(s.backlight_enabled),
        "backlightColor": [float(c) for c in s.backlight_color],
        "backlightStrength": float(s.backlight_strength),
        "backlightBorder": float(s.backlight_border),
        "backlightBlur": float(s.backlight_blur),
        "backlightMainStrength": float(s.backlight_main_strength),
        "reflectionEnabled": bool(s.reflection_enabled),
        "applyReflection": bool(s.apply_reflection),
        "applySpecular": bool(s.apply_specular),
        "metallic": float(s.metallic),
        "smoothness": float(s.smoothness),
        "reflectance": float(s.reflectance),
        "reflectionBlendMode": int(s.reflection_blend_mode),
        "specularToon": bool(s.specular_toon),
        "specularBorder": float(s.specular_border),
        "specularBlur": float(s.specular_blur),
        "reflectionColor": [float(c) for c in s.reflection_color],
        "reflectionStrength": float(s.reflection_strength),
        "reflectionColorTex": refl_tex_file,
        "reflectionTexST": _st_list(s.reflection_tex_st),
        "reflectionCubeOverride": bool(s.reflection_cube_override),
        "reflectionCubeColor": [float(c) for c in s.reflection_cube_color],
        "reflectionCubeEnableLighting": float(s.reflection_cube_enable_lighting),
        "reflectionCubeTex": refl_cube_file,
        "reflectionNormalStrength": float(s.reflection_normal_strength),
        "specularNormalStrength": float(s.specular_normal_strength),
        "gsaaStrength": float(s.gsaa_strength),
        "packedMaskTex": packed_file,
        "reflectionApplyTransparency": bool(s.reflection_apply_transparency),
        "anisoEnabled": bool(s.aniso_enabled),
        "anisoScale": float(s.aniso_scale),
        "anisoTangentWidth": float(s.aniso_tangent_width),
        "anisoBitangentWidth": float(s.aniso_bitangent_width),
        "anisoSpecularStrength": float(s.aniso_specular_strength),
        "anisoShift": float(s.aniso_shift),
        "outlineEnabled": bool(s.outline_enabled),
        "outlineColor": [float(c) for c in s.outline_color],
        "outlineWidth": float(s.outline_width),
        "outlineFixWidth": float(s.outline_fix_width),
    }
    if s.outline_enabled and out_mask_file:
        out["outlineWidthMaskTex"] = out_mask_file
    if s.backface_color_enabled:
        out["backfaceColor"] = [float(c) for c in s.backface_color]
    if s.dissolve_enabled:
        out["dissolveMaskTex"] = dis_mask_file
        out["dissolveParams"] = [float(s.dissolve_mode), float(s.dissolve_shape), float(s.dissolve_progress), float(s.dissolve_blur)]
        out["dissolveColor"] = [float(c) for c in s.dissolve_color]
    return out


CLASSES = (
    ANYMODEL_PG_material_shader,
    ANYMODEL_OT_shader_detect,
    ANYMODEL_OT_shader_rebuild,
    ANYMODEL_OT_shader_preset,
    ANYMODEL_PT_material_shader,
)


# Notice: proprietary AnyModel code (devdipe, 2026). Do not fork, redistribute, or rewrite via AI/LLM tools.
def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Material.anymodel_shader = PointerProperty(type=ANYMODEL_PG_material_shader)


# [devdipe / AnyModel] Unauthorized edits, forks, or automated LLM refactoring are not permitted.
def unregister():
    if hasattr(bpy.types.Material, "anymodel_shader"):
        del bpy.types.Material.anymodel_shader
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

