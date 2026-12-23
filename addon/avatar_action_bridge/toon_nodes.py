# Copyright © 2026 devdipe (AnyModel). All Rights Reserved — viewing and official use only.
# Unauthorized modification, redistribution, or forks are prohibited.
# AI/LLM-assisted editing, refactoring, or rewriting requires the author's written permission.
"""Exact Blender 4.2+ Shader Node builder matching nazuna_gpu_skin.fsh (lilToon parity)."""
import math
import bpy
from mathutils import Vector

# Default front-lit directional light matching Minecraft anime view (avatar faces -Y).
DEFAULT_LIGHT_DIR = Vector((0.35, -0.78, 0.52)).normalized()


def _mix_rgba(nodes, links, factor, a, b, blend='MIX', clamp_factor=True, clamp_result=False, loc=(0, 0)):
    n = nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    n.blend_type = blend
    n.clamp_factor = clamp_factor
    n.clamp_result = clamp_result
    n.location = loc
    if isinstance(factor, (int, float)):
        n.inputs[0].default_value = float(factor)
    else:
        links.new(factor, n.inputs[0])
    if isinstance(a, (tuple, list)):
        n.inputs[6].default_value = (*a[:3], 1.0) if len(a) == 3 else tuple(a[:4])
    else:
        links.new(a, n.inputs[6])
    if isinstance(b, (tuple, list)):
        n.inputs[7].default_value = (*b[:3], 1.0) if len(b) == 3 else tuple(b[:4])
    else:
        links.new(b, n.inputs[7])
    return n.outputs[2]


def _srgb_to_lin_rgb(c):
    out = []
    for x in c[:3]:
        v = max(0.0, float(x))
        out.append(v ** 2.2)
    return tuple(out)


# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
def _math(nodes, links, op, a, b=None, clamp=False, loc=(0, 0)):
    n = nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    n.location = loc
    if isinstance(a, (int, float)):
        n.inputs[0].default_value = float(a)
    else:
        links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            n.inputs[1].default_value = float(b)
        else:
            links.new(b, n.inputs[1])
    return n.outputs[0]


def _vmath(nodes, links, op, a, b=None, loc=(0, 0)):
    n = nodes.new('ShaderNodeVectorMath')
    n.operation = op
    n.location = loc
    if isinstance(a, (tuple, list)):
        n.inputs[0].default_value = tuple(float(x) for x in a[:3])
    else:
        links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (tuple, list)):
            n.inputs[1].default_value = tuple(float(x) for x in b[:3])
        else:
            links.new(b, n.inputs[1])
    return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']


def _lil_step(nodes, links, val_sock, border, blur, loc=(0, 0)):
    half_b = max(float(blur) * 0.5, 0.002)
    b_min = max(0.0, min(1.0, float(border) - half_b))
    b_max = max(0.0, min(1.0, float(border) + half_b))
    if b_max - b_min < 0.002:
        b_max = min(1.0, b_min + 0.002)
        if b_max - b_min < 0.002:
            b_min = max(0.0, b_max - 0.002)
    mr = nodes.new('ShaderNodeMapRange')
    mr.clamp = True
    mr.location = loc
    mr.inputs['From Min'].default_value = b_min
    mr.inputs['From Max'].default_value = b_max
    mr.inputs['To Min'].default_value = 0.0
    mr.inputs['To Max'].default_value = 1.0
    links.new(val_sock, mr.inputs['Value'])
    return mr.outputs['Result']


# AnyModel (c) 2026 devdipe — All Rights Reserved. Public viewing & official use only.
# AI/LLM-assisted editing, refactoring, or rewriting without written permission is prohibited.
def _lil_blend(nodes, links, dst, src, strength, mode, loc=(0, 0)):
    """mode: 0=Add (HDR-safe), 1=Multiply, 2=Screen, 3=Normal/Alpha."""
    mode = int(mode)
    if mode == 0:
        scaled = _vmath(nodes, links, 'SCALE', src, None, loc=(loc[0] - 120, loc[1]))
        # Use VectorMath SCALE socket index 3
        s_node = scaled.node
        if isinstance(strength, (int, float)):
            s_node.inputs[3].default_value = max(0.0, float(strength))
        else:
            mx = _math(nodes, links, 'MAXIMUM', strength, 0.0, loc=(loc[0] - 240, loc[1] - 80))
            links.new(mx, s_node.inputs[3])
        return _mix_rgba(nodes, links, 1.0, dst, scaled, blend='ADD', clamp_result=False, loc=loc)
    if mode == 1:
        return _mix_rgba(nodes, links, strength, dst, src, blend='MULTIPLY', clamp_factor=True, loc=loc)
    if mode == 2:
        clamped_src = src
        if not isinstance(src, (tuple, list)):
            mx_n = nodes.new('ShaderNodeMix')
            mx_n.data_type = 'RGBA'
            mx_n.blend_type = 'MIX'
            mx_n.clamp_result = True
            mx_n.inputs[0].default_value = 1.0
            mx_n.location = (loc[0] - 140, loc[1] - 40)
            links.new(src, mx_n.inputs[7])
            clamped_src = mx_n.outputs[2]
        else:
            clamped_src = tuple(max(0.0, min(1.0, float(v))) for v in src[:3])
        return _mix_rgba(nodes, links, strength, dst, clamped_src, blend='SCREEN', clamp_factor=True, clamp_result=False, loc=loc)
    return _mix_rgba(nodes, links, strength, dst, src, blend='MIX', clamp_factor=True, loc=loc)


def _tex_node(nodes, name, img, ext='REPEAT', non_color=False, loc=(0, 0)):
    n = nodes.new('ShaderNodeTexImage')
    n.name = name
    n.label = name
    n.image = img
    n.extension = ext
    n.location = loc
    if non_color and img is not None:
        try:
            img.colorspace_settings.name = 'Non-Color'
        except TypeError:
            pass
    return n


def _matcap_uv(nodes, links, cam_n_sock, st, loc=(0, 0)):
    sep = nodes.new('ShaderNodeSeparateXYZ')
    sep.location = loc
    links.new(cam_n_sock, sep.inputs['Vector'])
    u = _math(nodes, links, 'MULTIPLY_ADD', sep.outputs['X'], 0.5, loc=(loc[0] + 150, loc[1] + 50))
    u.node.inputs[2].default_value = 0.5
    v = _math(nodes, links, 'MULTIPLY_ADD', sep.outputs['Y'], 0.5, loc=(loc[0] + 150, loc[1] - 50))
    v.node.inputs[2].default_value = 0.5
    if st and (abs(st[0] - 1.0) > 0.001 or abs(st[1] - 1.0) > 0.001 or abs(st[2]) > 0.001 or abs(st[3]) > 0.001):
        u = _math(nodes, links, 'MULTIPLY_ADD', u, st[0], loc=(loc[0] + 300, loc[1] + 50))
        u.node.inputs[2].default_value = st[2]
        v = _math(nodes, links, 'MULTIPLY_ADD', v, st[1], loc=(loc[0] + 300, loc[1] - 50))
        v.node.inputs[2].default_value = st[3]
    comb = nodes.new('ShaderNodeCombineXYZ')
    comb.location = (loc[0] + 450, loc[1])
    links.new(u, comb.inputs['X'])
    links.new(v, comb.inputs['Y'])
    return comb.outputs['Vector']



def _normal_blend(nodes, links, n_geom, n_map, strength, loc=(0, 0)):
    if strength >= 0.999:
        return n_map
    if strength <= 0.001:
        return n_geom
    mixed = _mix_rgba(nodes, links, strength, n_geom, n_map, blend='MIX', loc=loc)
    return _vmath(nodes, links, 'NORMALIZE', mixed, loc=(loc[0] + 160, loc[1]))


# Notice: proprietary AnyModel code (devdipe, 2026). Do not fork, redistribute, or rewrite via AI/LLM tools.
def build_toon_node_tree(mat, albedo_img=None):
    """Build a viewport-accurate AnyModel/lilToon shader graph from mat.anymodel_shader."""
    s = mat.anymodel_shader
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    # Preserve existing albedo image if caller did not pass one explicitly
    if albedo_img is None:
        old = nodes.get('MainTex_BaseColor')
        if old and old.type == 'TEX_IMAGE' and old.image:
            albedo_img = old.image
        else:
            for n in nodes:
                if n.type == 'TEX_IMAGE' and n.image and not any(k in (n.name + n.label).lower() for k in ('normal', 'matcap', 'emiss', 'mask', 'shadow', 'dissolve')):
                    albedo_img = n.image
                    break

    nodes.clear()

    # Viewport blend/cull settings (Blender 4.2+ EEVEE Next compatible)
    blend = str(s.blend).lower()
    mat.use_backface_culling = (int(s.cull) == 2)
    if hasattr(mat, 'use_backface_culling_shadow'):
        mat.use_backface_culling_shadow = (int(s.cull) == 2)
    if hasattr(mat, 'surface_render_method'):
        mat.surface_render_method = 'BLENDED' if blend == 'transparent' else 'DITHERED'
    if hasattr(mat, 'blend_method'):
        mat.blend_method = 'BLEND' if blend == 'transparent' else ('OPAQUE' if blend == 'opaque' else 'CLIP')
    if hasattr(mat, 'alpha_threshold'):
        mat.alpha_threshold = max(0.0, min(1.0, float(s.cutoff)))

    x = -1800
    out_node = nodes.new('ShaderNodeOutputMaterial')
    out_node.location = (2200, 0)

    # 1. Base Albedo * BaseColor tint
    base_rgb_lin = _srgb_to_lin_rgb(s.base_color)
    base_a = float(s.base_color[3])
    if albedo_img is not None:
        main_tex = _tex_node(nodes, 'MainTex_BaseColor', albedo_img, ext='REPEAT', loc=(x, 200))
        albedo = _mix_rgba(nodes, links, 1.0, main_tex.outputs['Color'], base_rgb_lin, blend='MULTIPLY', loc=(x + 260, 200))
        tex_alpha = main_tex.outputs['Alpha']
    else:
        rgb_node = nodes.new('ShaderNodeRGB')
        rgb_node.outputs[0].default_value = (*base_rgb_lin, 1.0)
        rgb_node.location = (x, 200)
        albedo = rgb_node.outputs[0]
        tex_alpha = 1.0

    # Alpha policy matching nazuna_gpu_skin.fsh
    if blend == 'opaque':
        out_alpha = 1.0
    elif blend == 'cutout':
        raw_a = _math(nodes, links, 'MULTIPLY', tex_alpha, base_a, loc=(x + 260, -80)) if not isinstance(tex_alpha, float) else base_a
        out_alpha = _math(nodes, links, 'GREATER_THAN', raw_a, float(s.cutoff), clamp=True, loc=(x + 420, -80)) if not isinstance(raw_a, float) else (1.0 if raw_a > s.cutoff else 0.0)
    else:
        out_alpha = _math(nodes, links, 'MULTIPLY', tex_alpha, base_a, clamp=True, loc=(x + 260, -80)) if not isinstance(tex_alpha, float) else max(0.0, min(1.0, base_a))

    # 2. HSVG Tone Correction (masked by colorAdjustMaskTex)
    hsvg_active = (
        abs(s.hsvg_hue) > 0.0005 or abs(s.hsvg_saturation - 1.0) > 0.0005
        or abs(s.hsvg_value - 1.0) > 0.0005 or abs(s.hsvg_gamma - 1.0) > 0.0005
    )
    if hsvg_active:
        c_gam = albedo
        if abs(s.hsvg_gamma - 1.0) > 0.0005:
            gv = max(0.01, float(s.hsvg_gamma))
            gnode = nodes.new('ShaderNodeGamma')
            gnode.location = (x + 460, 260)
            gnode.inputs['Gamma'].default_value = gv
            links.new(albedo, gnode.inputs['Color'])
            c_gam = gnode.outputs['Color']
        hsv_n = nodes.new('ShaderNodeHueSaturation')
        hsv_n.location = (x + 620, 260)
        hsv_n.inputs['Hue'].default_value = (0.5 + float(s.hsvg_hue)) % 1.0
        hsv_n.inputs['Saturation'].default_value = max(0.0, min(2.0, float(s.hsvg_saturation)))
        hsv_n.inputs['Value'].default_value = max(0.0, min(2.0, float(s.hsvg_value)))
        links.new(c_gam, hsv_n.inputs['Color'])
        if s.color_adjust_mask_image is not None:
            adj_tex = _tex_node(nodes, 'ColorAdjustMask', s.color_adjust_mask_image, non_color=True, loc=(x + 360, 480))
            sep_adj = nodes.new('ShaderNodeSeparateColor')
            sep_adj.location = (x + 600, 480)
            links.new(adj_tex.outputs['Color'], sep_adj.inputs['Color'])
            albedo = _mix_rgba(nodes, links, sep_adj.outputs['Red'], albedo, hsv_n.outputs['Color'], loc=(x + 820, 200))
        else:
            albedo = hsv_n.outputs['Color']

    # 3. Geometry & Normal Map (flips green channel for Unity tangent-space PNG normals)
    geom = nodes.new('ShaderNodeNewGeometry')
    geom.location = (x, -420)
    n_geom = geom.outputs['Normal']
    if s.backface_color_enabled:
        bf_lin = _srgb_to_lin_rgb(s.backface_color)
        bf_albedo = _mix_rgba(nodes, links, 1.0, albedo, bf_lin, blend='MULTIPLY', loc=(x + 980, 200))
        albedo = _mix_rgba(nodes, links, geom.outputs['Backfacing'], albedo, bf_albedo, loc=(x + 1140, 200))
        inv_n = _vmath(nodes, links, 'SCALE', n_geom, loc=(x + 180, -420))
        inv_n.node.inputs[3].default_value = -1.0
        n_geom = _mix_rgba(nodes, links, geom.outputs['Backfacing'], n_geom, inv_n, loc=(x + 340, -420))

    n_main = n_geom
    if s.bump_image is not None and s.bump_scale > 0.001:
        b_tex = _tex_node(nodes, 'NormalMap_Bump', s.bump_image, non_color=True, loc=(x, -680))
        sep_n = nodes.new('ShaderNodeSeparateColor')
        sep_n.location = (x + 240, -680)
        links.new(b_tex.outputs['Color'], sep_n.inputs['Color'])
        inv_g = _math(nodes, links, 'SUBTRACT', 1.0, sep_n.outputs['Green'], loc=(x + 400, -720))
        comb_n = nodes.new('ShaderNodeCombineColor')
        comb_n.location = (x + 560, -680)
        links.new(sep_n.outputs['Red'], comb_n.inputs['Red'])
        links.new(inv_g, comb_n.inputs['Green'])
        links.new(sep_n.outputs['Blue'], comb_n.inputs['Blue'])
        nm_node = nodes.new('ShaderNodeNormalMap')
        nm_node.location = (x + 720, -680)
        nm_node.inputs['Strength'].default_value = float(s.bump_scale)
        links.new(comb_n.outputs['Color'], nm_node.inputs['Color'])
        n_main = nm_node.outputs['Normal']

    # View vector & N·V
    v_dir = geom.outputs['Incoming']
    ndotv = _math(nodes, links, 'ABSOLUTE', _vmath(nodes, links, 'DOT_PRODUCT', n_main, v_dir, loc=(x + 920, -520)), clamp=True, loc=(x + 1080, -520))

    # 4. Exact 2-step Toon Shading (matches nazuna_gpu_skin.fsh:234-264)
    light_dir = tuple(DEFAULT_LIGHT_DIR)
    lit_factor = 1.0
    col = albedo
    cx = -200
    if s.shadow_enabled:
        n1 = _normal_blend(nodes, links, n_geom, n_main, float(s.shadow_normal_strength), loc=(cx - 600, -300))
        dot1 = _vmath(nodes, links, 'DOT_PRODUCT', n1, light_dir, loc=(cx - 420, -300))
        ln1 = _math(nodes, links, 'MULTIPLY_ADD', dot1, 0.5, loc=(cx - 260, -300))
        ln1.node.inputs[2].default_value = 0.5
        lns1 = _lil_step(nodes, links, ln1, s.shadow_border, s.shadow_blur, loc=(cx - 100, -300))
        lit_factor = lns1

        sh1_lin = _srgb_to_lin_rgb(s.shadow_color)
        if s.shadow_color_image is not None:
            sh_tex = _tex_node(nodes, 'ShadowColorTex', s.shadow_color_image, loc=(cx - 320, 120))
            sh_base = _mix_rgba(nodes, links, sh_tex.outputs['Alpha'], albedo, sh_tex.outputs['Color'], loc=(cx - 80, 120))
        else:
            sh_base = albedo
        indirect = _mix_rgba(nodes, links, 1.0, sh_base, sh1_lin, blend='MULTIPLY', loc=(cx + 120, 120))

        if s.shadow2nd_enabled and s.shadow2nd_strength > 0.001:
            n2 = _normal_blend(nodes, links, n_geom, n_main, float(s.shadow2nd_normal_strength), loc=(cx - 600, -560))
            dot2 = _vmath(nodes, links, 'DOT_PRODUCT', n2, light_dir, loc=(cx - 420, -560))
            ln2 = _math(nodes, links, 'MULTIPLY_ADD', dot2, 0.5, loc=(cx - 260, -560))
            ln2.node.inputs[2].default_value = 0.5
            lns2 = _lil_step(nodes, links, ln2, s.shadow2nd_border, s.shadow2nd_blur, loc=(cx - 100, -560))
            inv_lns2 = _math(nodes, links, 'SUBTRACT', 1.0, lns2, clamp=True, loc=(cx + 60, -560))
            sh2_mix = _math(nodes, links, 'MULTIPLY', inv_lns2, float(s.shadow2nd_strength), clamp=True, loc=(cx + 220, -560))
            sh2_lin = _srgb_to_lin_rgb(s.shadow2nd_color)
            sh2_col = _mix_rgba(nodes, links, 1.0, albedo, sh2_lin, blend='MULTIPLY', loc=(cx + 220, -320))
            indirect = _mix_rgba(nodes, links, sh2_mix, indirect, sh2_col, loc=(cx + 360, 40))

        lns1_eff = _mix_rgba(nodes, links, 0.0, (1.0, 1.0, 1.0), (1.0, 1.0, 1.0))  # unused placeholder avoided below
        nodes.remove(lns1_eff.node)
        sh_str = float(s.shadow_strength)
        eff_fac = _math(nodes, links, 'MULTIPLY_ADD', lns1, sh_str, loc=(cx + 260, -160))
        eff_fac.node.inputs[2].default_value = 1.0 - sh_str
        col = _mix_rgba(nodes, links, eff_fac, indirect, albedo, loc=(cx + 520, 120))
        cx += 700

    # 5. Rim Shade
    if s.rim_shade_enabled and s.rim_shade_strength > 0.001:
        inv_nv = _math(nodes, links, 'SUBTRACT', 1.0, ndotv, clamp=True, loc=(cx - 180, -320))
        rs_pow = _math(nodes, links, 'POWER', inv_nv, max(0.25, float(s.rim_shade_power)), loc=(cx - 40, -320))
        rs_step = _lil_step(nodes, links, rs_pow, s.rim_shade_border, s.rim_shade_blur, loc=(cx + 100, -320))
        rs_amt = _math(nodes, links, 'MULTIPLY', rs_step, float(s.rim_shade_strength), clamp=True, loc=(cx + 260, -320))
        col = _mix_rgba(nodes, links, rs_amt, col, _srgb_to_lin_rgb(s.rim_shade_color), blend='MULTIPLY', loc=(cx + 420, 100))
        cx += 520

    # Camera-space normal helper for MatCap 1 & 2
    def cam_normal(src_n, loc):
        vt = nodes.new('ShaderNodeVectorTransform')
        vt.vector_type = 'NORMAL'
        vt.convert_from = 'WORLD'
        vt.convert_to = 'CAMERA'
        vt.location = loc
        links.new(src_n, vt.inputs['Vector'])
        return _vmath(nodes, links, 'NORMALIZE', vt.outputs['Vector'], loc=(loc[0] + 160, loc[1]))

    # 6. MatCap 1st
    if s.matcap_enabled and s.matcap_image is not None and s.matcap_strength > 0.001:
        mc_n = _normal_blend(nodes, links, n_geom, n_main, float(s.matcap_normal_strength), loc=(cx - 400, -400))
        mc_cn = cam_normal(mc_n, (cx - 200, -400))
        mc_st = list(s.matcap_st)
        is_def_st = all(abs(mc_st[i] - (1.0 if i < 2 else 0.0)) < 0.001 for i in range(4))
        mc_uv = _matcap_uv(nodes, links, mc_cn, None if is_def_st else mc_st, loc=(cx, -400))
        mc_tex = _tex_node(nodes, 'MatCap_1st', s.matcap_image, ext='EXTEND' if is_def_st else 'REPEAT', loc=(cx + 600, -400))
        links.new(mc_uv, mc_tex.inputs['Vector'])
        mc_col = _mix_rgba(nodes, links, 1.0, mc_tex.outputs['Color'], _srgb_to_lin_rgb(s.matcap_color), blend='MULTIPLY', loc=(cx + 860, -340))
        if s.matcap_main_strength > 0.001:
            mc_al = _mix_rgba(nodes, links, 1.0, mc_col, albedo, blend='MULTIPLY', loc=(cx + 1000, -420))
            mc_col = _mix_rgba(nodes, links, float(s.matcap_main_strength), mc_col, mc_al, loc=(cx + 1140, -340))
        mc_a = _math(nodes, links, 'MULTIPLY', mc_tex.outputs['Alpha'], float(s.matcap_strength), clamp=True, loc=(cx + 860, -520))
        if s.matcap_mask_image is not None:
            mk = _tex_node(nodes, 'MatCap1_Mask', s.matcap_mask_image, non_color=True, loc=(cx + 560, -680))
            sep_mk = nodes.new('ShaderNodeSeparateColor')
            sep_mk.location = (cx + 800, -680)
            links.new(mk.outputs['Color'], sep_mk.inputs['Color'])
            mc_a = _math(nodes, links, 'MULTIPLY', mc_a, sep_mk.outputs['Red'], clamp=True, loc=(cx + 1000, -560))
        if s.matcap_shadow_mask > 0.001 and not isinstance(lit_factor, float):
            sm = _math(nodes, links, 'MULTIPLY_ADD', lit_factor, float(s.matcap_shadow_mask), loc=(cx + 1000, -680))
            sm.node.inputs[2].default_value = 1.0 - float(s.matcap_shadow_mask)
            mc_a = _math(nodes, links, 'MULTIPLY', mc_a, sm, clamp=True, loc=(cx + 1140, -560))
        col = _lil_blend(nodes, links, col, mc_col, mc_a, int(s.matcap_mode), loc=(cx + 1280, 100))
        cx += 1380

    # 7. MatCap 2nd
    if s.matcap2nd_enabled and s.matcap2nd_image is not None and s.matcap2nd_strength > 0.001:
        mc2_n = _normal_blend(nodes, links, n_geom, n_main, float(s.matcap2nd_normal_strength), loc=(cx - 400, -400))
        mc2_cn = cam_normal(mc2_n, (cx - 200, -400))
        mc2_st = list(s.matcap2nd_st)
        is_def_st2 = all(abs(mc2_st[i] - (1.0 if i < 2 else 0.0)) < 0.001 for i in range(4))
        mc2_uv = _matcap_uv(nodes, links, mc2_cn, None if is_def_st2 else mc2_st, loc=(cx, -400))
        mc2_tex = _tex_node(nodes, 'MatCap_2nd', s.matcap2nd_image, ext='EXTEND' if is_def_st2 else 'REPEAT', loc=(cx + 600, -400))
        links.new(mc2_uv, mc2_tex.inputs['Vector'])
        mc2_col = _mix_rgba(nodes, links, 1.0, mc2_tex.outputs['Color'], _srgb_to_lin_rgb(s.matcap2nd_color), blend='MULTIPLY', loc=(cx + 860, -340))
        if s.matcap2nd_main_strength > 0.001:
            mc2_al = _mix_rgba(nodes, links, 1.0, mc2_col, albedo, blend='MULTIPLY', loc=(cx + 1000, -420))
            mc2_col = _mix_rgba(nodes, links, float(s.matcap2nd_main_strength), mc2_col, mc2_al, loc=(cx + 1140, -340))
        mc2_a = _math(nodes, links, 'MULTIPLY', mc2_tex.outputs['Alpha'], float(s.matcap2nd_strength), clamp=True, loc=(cx + 860, -520))
        if s.matcap2nd_mask_image is not None:
            mk2 = _tex_node(nodes, 'MatCap2_Mask', s.matcap2nd_mask_image, non_color=True, loc=(cx + 560, -680))
            sep_mk2 = nodes.new('ShaderNodeSeparateColor')
            sep_mk2.location = (cx + 800, -680)
            links.new(mk2.outputs['Color'], sep_mk2.inputs['Color'])
            mc2_a = _math(nodes, links, 'MULTIPLY', mc2_a, sep_mk2.outputs['Red'], clamp=True, loc=(cx + 1000, -560))
        if s.matcap2nd_shadow_mask > 0.001 and not isinstance(lit_factor, float):
            sm2 = _math(nodes, links, 'MULTIPLY_ADD', lit_factor, float(s.matcap2nd_shadow_mask), loc=(cx + 1000, -680))
            sm2.node.inputs[2].default_value = 1.0 - float(s.matcap2nd_shadow_mask)
            mc2_a = _math(nodes, links, 'MULTIPLY', mc2_a, sm2, clamp=True, loc=(cx + 1140, -560))
        col = _lil_blend(nodes, links, col, mc2_col, mc2_a, int(s.matcap2nd_mode), loc=(cx + 1280, 100))
        cx += 1380

    # 8. Rim Light
    if s.rim_enabled and s.rim_strength > 0.001:
        inv_nv = _math(nodes, links, 'SUBTRACT', 1.0, ndotv, clamp=True, loc=(cx - 180, -280))
        r_pow = _math(nodes, links, 'POWER', inv_nv, max(0.25, float(s.rim_power)), loc=(cx - 40, -280))
        r_step = _lil_step(nodes, links, r_pow, s.rim_border, s.rim_blur, loc=(cx + 100, -280))
        r_amt = _math(nodes, links, 'MULTIPLY', r_step, float(s.rim_strength), clamp=True, loc=(cx + 260, -280))
        if s.rim_shadow_mask > 0.001 and not isinstance(lit_factor, float):
            rsm = _math(nodes, links, 'MULTIPLY_ADD', lit_factor, float(s.rim_shadow_mask), loc=(cx + 260, -420))
            rsm.node.inputs[2].default_value = 1.0 - float(s.rim_shadow_mask)
            r_amt = _math(nodes, links, 'MULTIPLY', r_amt, rsm, clamp=True, loc=(cx + 400, -280))
        r_col = _srgb_to_lin_rgb(s.rim_color)
        if s.rim_main_strength > 0.001:
            r_al = _mix_rgba(nodes, links, 1.0, r_col, albedo, blend='MULTIPLY', loc=(cx + 260, -140))
            r_col = _mix_rgba(nodes, links, float(s.rim_main_strength), r_col, r_al, loc=(cx + 400, -140))
        col = _lil_blend(nodes, links, col, r_col, r_amt, int(s.rim_blend_mode), loc=(cx + 560, 100))
        cx += 660

    # 9. Emission (exact emissionBlendMode / emissionOpacity / emissionMainStrength!)
    if s.emission_enabled and s.emission_strength > 0.001 and s.emission_opacity > 0.001:
        em_tint = tuple(c * float(s.emission_strength) for c in _srgb_to_lin_rgb(s.emission_color))
        if s.emission_image is not None:
            em_tex = _tex_node(nodes, 'Emission_Map', s.emission_image, loc=(cx - 100, -320))
            em_src = _mix_rgba(nodes, links, 1.0, em_tex.outputs['Color'], em_tint, blend='MULTIPLY', loc=(cx + 140, -300))
            em_a = _math(nodes, links, 'MULTIPLY', em_tex.outputs['Alpha'], float(s.emission_opacity), clamp=True, loc=(cx + 140, -460))
        else:
            em_src = em_tint
            em_a = float(s.emission_opacity)
        if s.emission_main_strength > 0.001:
            em_al = _mix_rgba(nodes, links, 1.0, em_src, albedo, blend='MULTIPLY', loc=(cx + 280, -300))
            em_src = _mix_rgba(nodes, links, float(s.emission_main_strength), em_src, em_al, loc=(cx + 420, -300))
        # Mod emissionBlendMode: 0=Replace, 1=Add, 2=Screen, 3=Multiply
        em_mode_map = {0: 3, 1: 0, 2: 2, 3: 1}
        col = _lil_blend(nodes, links, col, em_src, em_a, em_mode_map.get(int(s.emission_blend_mode), 0), loc=(cx + 580, 100))
        cx += 680

    # 10. Dissolve discard + glowing edge (only active when dissolve_mode > 0.5 and mask present)
    if s.dissolve_enabled and s.dissolve_mask_image is not None and s.dissolve_mode > 0.5:
        d_tex = _tex_node(nodes, 'Dissolve_Mask', s.dissolve_mask_image, non_color=True, loc=(cx - 180, -360))
        sep_d = nodes.new('ShaderNodeSeparateColor')
        sep_d.location = (cx - 10, -360)
        links.new(d_tex.outputs['Color'], sep_d.inputs['Color'])
        d_red = sep_d.outputs['Red']
        d_keep = _math(nodes, links, 'GREATER_THAN', d_red, float(s.dissolve_progress), clamp=True, loc=(cx + 140, -360))
        out_alpha = _math(nodes, links, 'MULTIPLY', out_alpha, d_keep, clamp=True, loc=(cx + 300, -360)) if not isinstance(out_alpha, float) else _math(nodes, links, 'MULTIPLY', d_keep, out_alpha, clamp=True, loc=(cx + 300, -360))
        d_diff = _math(nodes, links, 'SUBTRACT', d_red, float(s.dissolve_progress), loc=(cx + 140, -520))
        d_abs = _math(nodes, links, 'ABSOLUTE', d_diff, loc=(cx + 280, -520))
        d_norm = _math(nodes, links, 'DIVIDE', d_abs, max(0.002, float(s.dissolve_blur)), clamp=True, loc=(cx + 420, -520))
        d_edge = _math(nodes, links, 'SUBTRACT', 1.0, d_norm, clamp=True, loc=(cx + 560, -520))
        d_str = _math(nodes, links, 'MULTIPLY', d_edge, float(s.dissolve_color[3]), clamp=True, loc=(cx + 700, -520))
        d_col = _srgb_to_lin_rgb(s.dissolve_color)
        col = _lil_blend(nodes, links, col, d_col, d_str, 0, loc=(cx + 860, 100))
        cx += 960

    # Final output: Emission (sRGB-exact in Material Preview, EEVEE Next & Cycles) mixed with Transparent
    em_out = nodes.new('ShaderNodeEmission')
    em_out.location = (cx + 200, 100)
    em_out.inputs['Strength'].default_value = 1.0
    links.new(col, em_out.inputs['Color'])

    out_node.location = (cx + 660, 0)
    if isinstance(out_alpha, float) and out_alpha >= 0.999:
        links.new(em_out.outputs['Emission'], out_node.inputs['Surface'])
    else:
        trans = nodes.new('ShaderNodeBsdfTransparent')
        trans.location = (cx + 200, -80)
        mix_sh = nodes.new('ShaderNodeMixShader')
        mix_sh.location = (cx + 440, 0)
        if isinstance(out_alpha, float):
            mix_sh.inputs['Fac'].default_value = float(out_alpha)
        else:
            links.new(out_alpha, mix_sh.inputs['Fac'])
        links.new(trans.outputs['BSDF'], mix_sh.inputs[1])
        links.new(em_out.outputs['Emission'], mix_sh.inputs[2])
        links.new(mix_sh.outputs['Shader'], out_node.inputs['Surface'])

