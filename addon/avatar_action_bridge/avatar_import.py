# [devdipe / AnyModel] Unauthorized edits, forks, or automated LLM refactoring are not permitted.
"""Data-only MCAVATAR v1 / NZM1–NZM4 importer for Blender 4.2+.

Restores skeleton (with exact export space metadata for roundtrip .avanim/.mcavatar),
skinned meshes with UV/split normals/weights, packed PNG textures, AMOR1 shape keys,
full AvatarMaterial toon shaders, VRChat/Legacy physics & plane colliders, face rig,
constraints (incl. worldFixed/freezeToWorld), and self-proximity contacts.
"""
import hashlib
import json
import math
import os
import re
import struct
import tempfile
import zipfile
from pathlib import Path

import bpy
import numpy as np
from bpy.props import BoolProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Matrix, Quaternion, Vector

from .avatar_export import SPACE_KEY, REQUIRED, OPTIONAL, all_roles, mapping_for, affine

# Engine right-handed Y-up (cm) -> Blender right-handed Z-up (m) facing -Y (Blender Front View):
# (x, y, z) -> (-x, z, y) * 0.01  (det = +1, LeftUpperArm -> +X, RightUpperArm -> -X, forward -> -Y)
E2B_ROT = Matrix((
    (-1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0),
    (0.0, 1.0, 0.0),
))
E2B = Matrix.Scale(0.01, 4) @ E2B_ROT.to_4x4()
B2E = Matrix.Scale(100.0, 4) @ E2B_ROT.inverted().to_4x4()

MAX_ZIP_BYTES = 512 * 1024 * 1024
MAX_MODEL_BYTES = 256 * 1024 * 1024
MAX_MORPH_BYTES = 192 * 1024 * 1024
MAX_PNG_BYTES = 64 * 1024 * 1024


def _safe_read(archive, name, limit):
    if name.startswith('/') or '..' in name or '\\' in name or ':' in name:
        raise ValueError(f'Unsafe archive entry path: {name}')
    info = archive.getinfo(name)
    if info.file_size > limit:
        raise ValueError(f'Archive entry exceeds limit: {name}')
    with archive.open(info) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f'Archive entry exceeds limit: {name}')
    return data


# Copyright © 2026 devdipe (AnyModel). All Rights Reserved — viewing and official use only.
# Unauthorized modification, redistribution, or forks are prohibited.
# AI/LLM-assisted editing, refactoring, or rewriting requires the author's written permission.
def _read_u16_str(buf, off):
    (n,) = struct.unpack_from('<H', buf, off)
    off += 2
    if n > 4096 or off + n > len(buf):
        raise ValueError('Invalid NZM string length')
    return buf[off:off + n].decode('utf-8', errors='replace'), off + n


def _read_u32_str(buf, off):
    (n,) = struct.unpack_from('<I', buf, off)
    off += 4
    if n > 4096 or off + n > len(buf):
        raise ValueError('Invalid morph string length')
    return buf[off:off + n].decode('utf-8', errors='replace'), off + n


def _mat12(vals):
    return Matrix((vals[0:4], vals[4:8], vals[8:12], (0.0, 0.0, 0.0, 1.0)))


# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
def _ortho_matrix4(m):
    """Extract clean rigid transform (translation + normalized rotation) for Blender EditBone."""
    pos = m.translation
    q = m.to_3x3().normalized().to_quaternion()
    if not all(math.isfinite(x) for x in q) or q.magnitude < 1e-6:
        q = Quaternion()
    q.normalize()
    return Matrix.LocRotScale(pos, q, Vector((1.0, 1.0, 1.0)))


def _parse_nzm(data):
    if len(data) < 12 or data[:3] != b'NZM':
        raise ValueError('Unknown model.nzm header')
    ver = chr(data[3])
    if ver not in ('1', '2', '3', '4'):
        raise ValueError(f'Unsupported NZM version: NZM{ver}')
    off = 4
    (bone_count,) = struct.unpack_from('<I', data, off)
    off += 4
    if bone_count < 1 or bone_count > 2048:
        raise ValueError(f'Invalid bone count: {bone_count}')
    bones = []
    for _ in range(bone_count):
        name, off = _read_u16_str(data, off)
        (parent,) = struct.unpack_from('<i', data, off)
        off += 4
        vals = struct.unpack_from('<24f', data, off)
        off += 96
        bones.append({
            'name': name,
            'parent': parent,
            'local': list(vals[:12]),
            'global': list(vals[12:]),
        })
    (tex_count,) = struct.unpack_from('<I', data, off)
    off += 4
    if tex_count < 1 or tex_count > 1024:
        raise ValueError(f'Invalid texture count: {tex_count}')
    textures = []
    for _ in range(tex_count):
        tname, off = _read_u16_str(data, off)
        textures.append(tname)
    (chunk_count,) = struct.unpack_from('<I', data, off)
    off += 4
    if chunk_count < 1 or chunk_count > 4096:
        raise ValueError(f'Invalid chunk count: {chunk_count}')
    ver_num = int(ver)
    id_fmt = '<4H' if ver_num >= 4 else '<4B'
    id_bytes = 8 if ver_num >= 4 else 4
    vert_stride = 32 + id_bytes + 4
    chunks = []
    for idx in range(chunk_count):
        mesh_name, off = _read_u16_str(data, off) if ver_num >= 2 else (f'Chunk_{idx}', off)
        shape_variant, off = _read_u16_str(data, off) if ver_num >= 3 else ('', off)
        tex_idx, vert_count = struct.unpack_from('<II', data, off)
        off += 8
        byte_len = vert_count * vert_stride
        if tex_idx >= tex_count or vert_count < 3 or vert_count % 3 != 0 or off + byte_len > len(data):
            raise ValueError(f'Corrupt chunk {idx}')
        raw = np.frombuffer(data, dtype=np.uint8, count=byte_len, offset=off).reshape(vert_count, vert_stride)
        off += byte_len
        attrs = np.frombuffer(raw[:, :32].tobytes(), dtype='<f4').reshape(vert_count, 8)
        bone_ids = np.frombuffer(raw[:, 32:32 + id_bytes].tobytes(), dtype='<u2' if ver_num >= 4 else 'u1').reshape(vert_count, 4)
        weights = raw[:, 32 + id_bytes:vert_stride].astype(np.float32) / 255.0
        chunks.append({
            'index': idx,
            'meshName': mesh_name,
            'shapeVariant': shape_variant,
            'textureName': textures[tex_idx],
            'attrs': attrs,
            'boneIds': bone_ids,
            'weights': weights,
        })
    return ver_num, bones, textures, chunks


def _parse_morphs(data):
    if len(data) < 9 or data[:5] != b'AMOR1':
        raise ValueError('Unknown morphs.bin header')
    off = 5
    (count,) = struct.unpack_from('<I', data, off)
    off += 4
    if count > 2048:
        raise ValueError(f'Excessive morph targets: {count}')
    targets = []
    for _ in range(count):
        mid, off = _read_u32_str(data, off)
        mname, off = _read_u32_str(data, off)
        mesh, off = _read_u32_str(data, off)
        key, off = _read_u32_str(data, off)
        smin, smax, sbase, parts_count = struct.unpack_from('<3fI', data, off)
        off += 16
        parts = []
        for _ in range(parts_count):
            chunk_idx, n = struct.unpack_from('<II', data, off)
            off += 8
            byte_len = n * 28
            if off + byte_len > len(data):
                raise ValueError('Truncated morphs.bin')
            if n > 0:
                raw = np.frombuffer(data, dtype=np.uint8, count=byte_len, offset=off).reshape(n, 28)
                verts = np.frombuffer(raw[:, :4].tobytes(), dtype='<u4').copy()
                pos_d = np.frombuffer(raw[:, 4:16].tobytes(), dtype='<f4').reshape(n, 3).copy()
                parts.append((chunk_idx, verts, pos_d))
            off += byte_len
        targets.append({
            'id': mid, 'name': mname, 'mesh': mesh, 'key': key,
            'min': float(smin), 'max': float(smax), 'base': float(sbase),
            'parts': parts,
        })
    return targets


def _load_packed_png(archive, tex_name, cache, temp_dir):
    if not tex_name:
        return None
    if tex_name in cache:
        return cache[tex_name]
    entry = f'textures/{tex_name}'
    try:
        png_bytes = _safe_read(archive, entry, MAX_PNG_BYTES)
    except (KeyError, ValueError):
        cache[tex_name] = None
        return None
    tmp_path = temp_dir / f'{hashlib.sha1(tex_name.encode("utf-8")).hexdigest()[:12]}_{Path(tex_name).name}'
    tmp_path.write_bytes(png_bytes)
    img = bpy.data.images.load(str(tmp_path), check_existing=False)
    img.name = Path(tex_name).name
    try:
        img.pack()
    except RuntimeError:
        pass
    cache[tex_name] = img
    return img


def _set_vec(obj, prop, val, size):
    if isinstance(val, (list, tuple)) and len(val) >= size:
        setattr(obj, prop, tuple(float(val[i]) for i in range(size)))


def _apply_material_shader(mat, d, albedo_img, tex_loader):
    from .toon_nodes import build_toon_node_tree
    if not d:
        build_toon_node_tree(mat, albedo_img=albedo_img)
        return

    s = mat.anymodel_shader
    s.enabled = True
    blend = str(d.get('blend', 'cutout')).lower()
    if blend in ('cutout', 'opaque', 'transparent'):
        s.blend = blend
    s.cutoff = max(0.0, min(0.99, float(d.get('cutoff', 0.1))))
    cull_str = str(int(d.get('cull', 0)))
    s.cull = cull_str if cull_str in ('0', '1', '2') else '0'
    _set_vec(s, 'base_color', d.get('color'), 4)

    s.as_unlit = max(0.0, min(1.0, float(d.get('asUnlit', 0.0))))
    s.light_min_limit = max(0.0, min(1.0, float(d.get('lightMinLimit', 0.05))))
    s.bump_scale = max(0.0, min(3.0, float(d.get('bumpScale', 1.0))))
    _set_vec(s, 'bump_st', d.get('bumpMapST'), 4)
    bump_img = tex_loader(d.get('bumpMapTex', ''))
    if bump_img is not None:
        s.bump_image = bump_img

    hsvg = d.get('mainTexHSVG')
    if isinstance(hsvg, (list, tuple)) and len(hsvg) >= 4:
        s.hsvg_hue = max(-1.0, min(1.0, float(hsvg[0])))
        s.hsvg_saturation = max(0.0, min(4.0, float(hsvg[1])))
        s.hsvg_value = max(0.0, min(4.0, float(hsvg[2])))
        s.hsvg_gamma = max(0.0, min(4.0, float(hsvg[3])))
    adj_img = tex_loader(d.get('colorAdjustMaskTex', ''))
    if adj_img is not None:
        s.color_adjust_mask_image = adj_img

    s.shadow_enabled = bool(d.get('shadowEnabled', False))
    _set_vec(s, 'shadow_color', d.get('shadowColor'), 3)
    s.shadow_border = max(0.0, min(1.0, float(d.get('shadowBorder', 0.45))))
    s.shadow_blur = max(0.005, min(1.0, float(d.get('shadowBlur', 0.12))))
    s.shadow_strength = max(0.0, min(1.0, float(d.get('shadowStrength', 0.55))))
    s.shadow_normal_strength = max(0.0, min(1.0, float(d.get('shadowNormalStrength', 1.0))))
    sh_img = tex_loader(d.get('shadowColorTex', ''))
    if sh_img is not None:
        s.shadow_color_image = sh_img

    s.shadow2nd_enabled = bool(d.get('shadow2ndEnabled', False))
    _set_vec(s, 'shadow2nd_color', d.get('shadow2ndColor'), 3)
    s.shadow2nd_border = max(0.0, min(1.0, float(d.get('shadow2ndBorder', 0.25))))
    s.shadow2nd_blur = max(0.005, min(1.0, float(d.get('shadow2ndBlur', 0.15))))
    s.shadow2nd_strength = max(0.0, min(1.0, float(d.get('shadow2ndStrength', 0.45))))
    s.shadow2nd_normal_strength = max(0.0, min(1.0, float(d.get('shadow2ndNormalStrength', 1.0))))

    s.rim_enabled = bool(d.get('rimEnabled', False))
    _set_vec(s, 'rim_color', d.get('rimColor'), 3)
    s.rim_border = max(0.0, min(1.0, float(d.get('rimBorder', 0.55))))
    s.rim_blur = max(0.01, min(1.0, float(d.get('rimBlur', 0.25))))
    s.rim_power = max(0.25, min(16.0, float(d.get('rimPower', 3.0))))
    s.rim_strength = max(0.0, min(2.0, float(d.get('rimStrength', 0.5))))
    rb = str(int(d.get('rimBlendMode', 0)))
    s.rim_blend_mode = rb if rb in ('0', '1', '2', '3') else '0'
    s.rim_shadow_mask = max(0.0, min(1.0, float(d.get('rimShadowMask', 0.0))))
    s.rim_main_strength = max(0.0, min(1.0, float(d.get('rimMainStrength', 0.0))))
    s.rim_enable_lighting = max(0.0, min(1.0, float(d.get('rimEnableLighting', 1.0))))
    s.rim_dir_strength = max(0.0, min(1.0, float(d.get('rimDirStrength', 0.0))))
    s.rim_dir_range = max(-1.0, min(2.0, float(d.get('rimDirRange', 0.0))))
    s.rim_indir_range = max(-1.0, min(2.0, float(d.get('rimIndirRange', 0.0))))
    s.rim_indir_border = max(0.0, min(1.0, float(d.get('rimIndirBorder', 0.5))))
    s.rim_indir_blur = max(0.01, min(1.0, float(d.get('rimIndirBlur', 0.1))))
    _set_vec(s, 'rim_indir_color', d.get('rimIndirColor'), 4)
    s.rim_apply_transparency = bool(d.get('rimApplyTransparency', True))

    s.rim_shade_enabled = bool(d.get('rimShadeEnabled', False))
    _set_vec(s, 'rim_shade_color', d.get('rimShadeColor'), 3)
    s.rim_shade_strength = max(0.0, min(1.0, float(d.get('rimShadeStrength', 0.5))))
    s.rim_shade_border = max(0.0, min(1.0, float(d.get('rimShadeBorder', 0.5))))
    s.rim_shade_blur = max(0.01, min(1.0, float(d.get('rimShadeBlur', 1.0))))
    s.rim_shade_power = max(0.25, min(16.0, float(d.get('rimShadePower', 1.0))))

    s.matcap_enabled = bool(d.get('matcapEnabled', False))
    s.matcap_image = tex_loader(d.get('matcapTex', ''))
    s.matcap_mask_image = tex_loader(d.get('matcapMaskTex', ''))
    _set_vec(s, 'matcap_color', d.get('matcapColor'), 3)
    s.matcap_strength = max(0.0, min(2.0, float(d.get('matcapStrength', 0.5))))
    mm = str(int(d.get('matcapMode', 0)))
    s.matcap_mode = mm if mm in ('0', '1', '2', '3') else '0'
    s.matcap_main_strength = max(0.0, min(1.0, float(d.get('matcapMainStrength', 0.0))))
    s.matcap_shadow_mask = max(0.0, min(1.0, float(d.get('matcapShadowMask', 0.0))))
    s.matcap_enable_lighting = max(0.0, min(1.0, float(d.get('matcapEnableLighting', 1.0))))
    s.matcap_normal_strength = max(0.0, min(1.0, float(d.get('matcapNormalStrength', 1.0))))
    _set_vec(s, 'matcap_st', d.get('matcapST'), 4)
    s.matcap_bump_image = tex_loader(d.get('matcapBumpMapTex', ''))
    s.matcap_bump_scale = max(0.0, min(3.0, float(d.get('matcapBumpScale', 0.0))))
    _set_vec(s, 'matcap_bump_st', d.get('matcapBumpMapST'), 4)
    s.matcap_apply_transparency = bool(d.get('matcapApplyTransparency', True))

    s.matcap2nd_enabled = bool(d.get('matcap2ndEnabled', False))
    s.matcap2nd_image = tex_loader(d.get('matcap2ndTex', ''))
    s.matcap2nd_mask_image = tex_loader(d.get('matcap2ndMaskTex', ''))
    _set_vec(s, 'matcap2nd_color', d.get('matcap2ndColor'), 3)
    s.matcap2nd_strength = max(0.0, min(2.0, float(d.get('matcap2ndStrength', 0.5))))
    mm2 = str(int(d.get('matcap2ndMode', 0)))
    s.matcap2nd_mode = mm2 if mm2 in ('0', '1', '2', '3') else '0'
    s.matcap2nd_main_strength = max(0.0, min(1.0, float(d.get('matcap2ndMainStrength', 0.0))))
    s.matcap2nd_shadow_mask = max(0.0, min(1.0, float(d.get('matcap2ndShadowMask', 0.0))))
    s.matcap2nd_enable_lighting = max(0.0, min(1.0, float(d.get('matcap2ndEnableLighting', 1.0))))
    s.matcap2nd_normal_strength = max(0.0, min(1.0, float(d.get('matcap2ndNormalStrength', 1.0))))
    _set_vec(s, 'matcap2nd_st', d.get('matcap2ndST'), 4)
    s.matcap2nd_apply_transparency = bool(d.get('matcap2ndApplyTransparency', True))

    s.emission_enabled = bool(d.get('emissionEnabled', False))
    em_img = tex_loader(d.get('emissionTex', ''))
    if em_img is not None:
        s.emission_image = em_img
    _set_vec(s, 'emission_color', d.get('emissionColor'), 3)
    s.emission_strength = max(0.0, min(4.0, float(d.get('emissionStrength', 1.0))))
    s.emission_main_strength = max(0.0, min(1.0, float(d.get('emissionMainStrength', 0.0))))
    s.emission_opacity = max(0.0, min(1.0, float(d.get('emissionOpacity', 1.0))))
    emb = str(int(d.get('emissionBlendMode', 1)))
    s.emission_blend_mode = emb if emb in ('0', '1', '2', '3') else '1'
    s.emission_linear = bool(d.get('emissionLinear', False))

    s.backlight_enabled = bool(d.get('backlightEnabled', False))
    _set_vec(s, 'backlight_color', d.get('backlightColor'), 3)
    s.backlight_strength = max(0.0, min(2.0, float(d.get('backlightStrength', 0.35))))
    s.backlight_border = max(0.0, min(1.0, float(d.get('backlightBorder', 0.35))))
    s.backlight_blur = max(0.01, min(1.0, float(d.get('backlightBlur', 0.35))))
    s.backlight_main_strength = max(0.0, min(1.0, float(d.get('backlightMainStrength', 0.0))))
    if 'backfaceColor' in d:
        s.backface_color_enabled = True
        _set_vec(s, 'backface_color', d.get('backfaceColor'), 3)

    s.reflection_enabled = bool(d.get('reflectionEnabled', False))
    s.apply_reflection = bool(d.get('applyReflection', True))
    s.apply_specular = bool(d.get('applySpecular', True))
    s.metallic = max(0.0, min(1.0, float(d.get('metallic', 0.0))))
    s.smoothness = max(0.0, min(1.0, float(d.get('smoothness', 0.5))))
    s.reflectance = max(0.0, min(1.0, float(d.get('reflectance', 0.04))))
    rmb = str(int(d.get('reflectionBlendMode', 0)))
    s.reflection_blend_mode = rmb if rmb in ('0', '1', '2', '3') else '0'
    s.specular_toon = bool(d.get('specularToon', False))
    s.specular_border = max(0.0, min(1.0, float(d.get('specularBorder', 0.5))))
    s.specular_blur = max(0.0, min(1.0, float(d.get('specularBlur', 0.0))))
    _set_vec(s, 'reflection_color', d.get('reflectionColor'), 3)
    s.reflection_strength = max(0.0, min(2.0, float(d.get('reflectionStrength', 1.0))))
    s.reflection_color_image = tex_loader(d.get('reflectionColorTex', ''))
    _set_vec(s, 'reflection_tex_st', d.get('reflectionTexST'), 4)
    s.reflection_cube_override = bool(d.get('reflectionCubeOverride', False))
    _set_vec(s, 'reflection_cube_color', d.get('reflectionCubeColor'), 3)
    s.reflection_cube_enable_lighting = max(0.0, min(1.0, float(d.get('reflectionCubeEnableLighting', 1.0))))
    s.reflection_cube_image = tex_loader(d.get('reflectionCubeTex', ''))
    s.reflection_normal_strength = max(0.0, min(1.0, float(d.get('reflectionNormalStrength', 1.0))))
    s.specular_normal_strength = max(0.0, min(1.0, float(d.get('specularNormalStrength', 1.0))))
    s.gsaa_strength = max(0.0, min(1.0, float(d.get('gsaaStrength', 0.0))))
    s.packed_mask_image = tex_loader(d.get('packedMaskTex', ''))
    s.reflection_apply_transparency = bool(d.get('reflectionApplyTransparency', True))

    s.aniso_enabled = bool(d.get('anisoEnabled', False))
    s.aniso_scale = max(-1.0, min(1.0, float(d.get('anisoScale', 1.0))))
    s.aniso_tangent_width = max(0.05, min(16.0, float(d.get('anisoTangentWidth', 1.0))))
    s.aniso_bitangent_width = max(0.05, min(16.0, float(d.get('anisoBitangentWidth', 1.0))))
    s.aniso_specular_strength = max(0.0, min(4.0, float(d.get('anisoSpecularStrength', 1.0))))
    s.aniso_shift = max(-2.0, min(2.0, float(d.get('anisoShift', 0.0))))

    dis_params = d.get('dissolveParams')
    dis_mask = tex_loader(d.get('dissolveMaskTex', ''))
    if dis_mask is not None or (isinstance(dis_params, (list, tuple)) and len(dis_params) >= 4 and float(dis_params[0]) > 0.0):
        s.dissolve_enabled = True
        if dis_mask is not None:
            s.dissolve_mask_image = dis_mask
        if isinstance(dis_params, (list, tuple)) and len(dis_params) >= 4:
            s.dissolve_mode = max(0.0, min(4.0, float(dis_params[0])))
            s.dissolve_shape = max(-4.0, min(4.0, float(dis_params[1])))
            s.dissolve_progress = max(-4.0, min(4.0, float(dis_params[2])))
            s.dissolve_blur = max(0.002, min(4.0, float(dis_params[3])))
        _set_vec(s, 'dissolve_color', d.get('dissolveColor'), 4)

    s.outline_enabled = bool(d.get('outlineEnabled', True))
    _set_vec(s, 'outline_color', d.get('outlineColor'), 3)
    s.outline_width = max(0.0, min(4.0, float(d.get('outlineWidth', 1.0))))
    s.outline_fix_width = max(0.0, min(1.0, float(d.get('outlineFixWidth', 0.5))))
    out_mask = tex_loader(d.get('outlineWidthMaskTex', ''))
    if out_mask is not None:
        s.outline_width_mask_image = out_mask

    build_toon_node_tree(mat, albedo_img=albedo_img)



def _import_physics(arm, phys, engine_globals, bl_bone_mats, mesh_objects):
    if not phys or not isinstance(phys, dict):
        return
    arm.avatar_physics_solver = 'vrchat' if str(phys.get('solver', '')).lower() == 'vrchat' else 'legacy'
    collider_names = []
    for c in phys.get('colliders', ()):
        bname = c.get('bone', '')
        if bname not in engine_globals or bname not in bl_bone_mats:
            collider_names.append('')
            continue
        item = arm.avatar_physics_colliders.add()
        cname = str(c.get('name', bname))[:80]
        item.name = cname
        item.bone = bname
        shape = str(c.get('shape', 'sphere')).lower()
        item.shape = shape if shape in ('sphere', 'capsule', 'plane') else 'sphere'
        g_eng = engine_globals[bname]
        bl_inv = bl_bone_mats[bname].inverted()
        off_e = Vector(c.get('offset', (0.0, 0.0, 0.0)))
        item.offset = tuple(bl_inv @ (E2B @ (g_eng @ off_e)))
        if shape == 'plane':
            n_src = c.get('normal') or c.get('tail') or (0.0, 1.0, 0.0)
            n_bl = bl_inv.to_3x3() @ (E2B_ROT @ (g_eng.to_3x3() @ Vector(n_src)))
            item.normal = tuple(n_bl.normalized() if n_bl.length_squared > 1e-10 else Vector((0, 0, 1)))
            item.radius = 0.0
        else:
            tail_e = Vector(c.get('tail', off_e))
            item.tail = tuple(bl_inv @ (E2B @ (g_eng @ tail_e)))
            item.radius = max(0.0001, float(c.get('radius', 1.0)) * 0.01)
            item.inside_bounds = bool(c.get('insideBounds', False))
        collider_names.append(cname)

    for ch in phys.get('chains', ()):
        raw_bones = ch.get('bones', [])
        bnames = [b.get('bone', '') for b in raw_bones if b.get('bone', '') in arm.data.bones]
        if not bnames:
            continue
        # Pick shallowest bone in chain as root
        root_name = min(bnames, key=lambda n: len(arm.data.bones[n].parent_recursive))
        root_bone = arm.data.bones[root_name]
        item = arm.avatar_physics_chains.add()
        item.name = str(ch.get('name', root_name))[:80]
        if ch.get('pbKey'):
            item.pb_key = str(ch['pbKey'])
        item.root = root_name
        item.enabled = True
        bset = set(bnames)
        if len(bnames) == 1 and not any(d.name in bset for d in root_bone.children_recursive):
            item.children = False
        else:
            item.children = True
            ignored = []
            for d in root_bone.children_recursive:
                if d.name not in bset and d.parent and d.parent.name in bset:
                    ignored.append(d.name)
            if ignored:
                item.ignore = ';'.join(ignored)
        item.anchor_levels = 0
        item.base_motion = max(0.0, min(1.0, float(ch.get('baseMotion', 0.65))))
        item.tip_motion = max(0.0, min(1.0, float(ch.get('tipMotion', 1.0))))
        item.pull = max(0.0, min(1.0, float(ch.get('pull', 0.25))))
        item.spring = max(0.0, min(1.0, float(ch.get('spring', 0.5))))
        item.stiffness = max(0.0, min(1.0, float(ch.get('stiffness', 0.05))))
        item.gravity = max(-1.0, min(1.0, float(ch.get('gravity', 0.0))))
        item.falloff = max(0.0, min(1.0, float(ch.get('gravityFalloff', 0.8))))
        item.immobile = max(0.0, min(1.0, float(ch.get('immobile', 0.1))))
        item.radius = max(0.0, float(ch.get('radius', 0.7)) * 0.01)
        ang_deg = max(0.0, min(180.0, float(ch.get('maxAngle', 60.0))))
        item.angle = math.radians(ang_deg)
        it = str(ch.get('integrationType', 'advanced')).lower()
        item.integration_type = 'simplified' if it in ('simplified', '0') else 'advanced'
        lt = str(ch.get('limitType', 'angle')).lower()
        item.limit_type = {'none': 'none', '0': 'none', 'hinge': 'hinge', '2': 'hinge', 'polar': 'polar', '3': 'polar'}.get(lt, 'angle')
        item.max_angle_x = math.radians(max(0.0, min(180.0, float(ch.get('maxAngleX', ang_deg)))))
        item.max_angle_z = math.radians(max(0.0, min(180.0, float(ch.get('maxAngleZ', ang_deg)))))
        links = ch.get('colliders', [])
        if not links:
            item.collision = False
        else:
            item.collision = True
            linked = [collider_names[i] for i in links if isinstance(i, int) and 0 <= i < len(collider_names) and collider_names[i]]
            if linked:
                item.colliders = ';'.join(linked)

    pins = phys.get('pins', [])
    if pins:
        p = pins[0]
        obj = mesh_objects.get(p.get('mesh', ''))
        if obj is not None:
            arm.avatar_physics_pin_enabled = True
            arm.avatar_physics_pin_mesh = obj
            top_y = max((B2E @ (obj.matrix_world @ v.co)).y for v in obj.data.vertices)
            end_y = float(p.get('end', top_y))
            start_y = float(p.get('start', end_y - 3.0))
            arm.avatar_physics_pin_depth = max(0.001, (top_y - end_y) * 0.01)
            arm.avatar_physics_pin_feather = max(0.001, (end_y - start_y) * 0.01)


def _import_constraints(context, collection, arm, bones, bl_bone_mats, rules):
    if not rules:
        return
    world_anchor = None
    created = []
    for r in rules:
        t_idx = r.get('target', -1)
        if not (0 <= t_idx < len(bones)):
            continue
        t_name = bones[t_idx]['name']
        pb = arm.pose.bones.get(t_name)
        if pb is None:
            continue
        ctype = str(r.get('type', 'parent')).lower()
        sources = r.get('sources', [])
        src = sources[0] if sources else None
        raw_key = str(r.get('key', ''))
        cname = raw_key.split('|', 1)[1] if '|' in raw_key else (raw_key or f'AnyModel_{ctype}')
        is_world_fixed = bool(src and (src.get('worldFixed') or src.get('bone') == -2))
        orig_active = bool(r.get('active', True))
        if ctype == 'position':
            c = pb.constraints.new('COPY_LOCATION')
            pa = int(r.get('positionAxes', 7))
            c.use_x = bool(pa & 1); c.use_y = bool(pa & 2); c.use_z = bool(pa & 4)
        elif ctype == 'rotation':
            c = pb.constraints.new('COPY_ROTATION')
            ra = int(r.get('rotationAxes', 7))
            c.use_x = bool(ra & 1); c.use_y = bool(ra & 2); c.use_z = bool(ra & 4)
            # Match AvatarConstraints.java / Unity VRCRotationConstraint parent-local ZXY axis masking
            # so turning the hips or bending limbs never injects spurious world-space twist or crushes thighs/sleeves.
            c.owner_space = 'LOCAL'
            c.target_space = 'LOCAL'
            c.euler_order = 'ZXY'
        elif ctype == 'aim':
            c = pb.constraints.new('TRACK_TO' if int(r.get('worldUpType', 4)) == 0 else 'DAMPED_TRACK')
            aim = r.get('aimAxis', {})
            ax, ay, az = float(aim.get('x', 0)), float(aim.get('y', 1)), float(aim.get('z', 0))
            if abs(ax) >= abs(ay) and abs(ax) >= abs(az):
                c.track_axis = 'TRACK_X' if ax >= 0 else 'TRACK_NEGATIVE_X'
            elif abs(az) >= abs(ax) and abs(az) >= abs(ay):
                c.track_axis = 'TRACK_Z' if az >= 0 else 'TRACK_NEGATIVE_Z'
            else:
                c.track_axis = 'TRACK_Y' if ay >= 0 else 'TRACK_NEGATIVE_Y'
            if c.type == 'TRACK_TO':
                up = r.get('upAxis', {})
                ux, uy, uz = float(up.get('x', 0)), float(up.get('y', 0)), float(up.get('z', 1))
                c.up_axis = 'UP_X' if abs(ux) >= max(abs(uy), abs(uz)) else ('UP_Y' if abs(uy) >= abs(uz) else 'UP_Z')
        elif not is_world_fixed and src is not None and isinstance(src.get('bone'), int) and 0 <= src['bone'] < len(bones):
            # CHILD_OF with exact inverse_matrix keeps 0.000m rest displacement while remaining live in Pose Mode!
            c = pb.constraints.new('CHILD_OF')
            s_name = bones[src['bone']]['name']
            c.target = arm
            c.subtarget = s_name
            c.inverse_matrix = bl_bone_mats[s_name].inverted() @ bl_bone_mats[t_name]
        else:
            c = pb.constraints.new('COPY_TRANSFORMS')
        c.name = cname[:63]
        c.influence = max(0.0, min(1.0, float(r.get('weight', 1.0))))
        c.mute = (not orig_active) or is_world_fixed
        if src is not None and c.type != 'CHILD_OF':
            if is_world_fixed:
                if world_anchor is None:
                    world_anchor = bpy.data.objects.new(f'{arm.name}_WorldAnchor', None)
                    world_anchor.empty_display_type = 'PLAIN_AXES'
                    world_anchor.empty_display_size = 0.08
                    world_anchor.hide_viewport = True
                    collection.objects.link(world_anchor)
                c.target = world_anchor
            elif isinstance(src.get('bone'), int) and 0 <= src['bone'] < len(bones):
                c.target = arm
                c.subtarget = bones[src['bone']]['name']
        if r.get('freezeToWorld') or is_world_fixed:
            ov = arm.anymodel_constraint_overrides.add()
            ov.bone = t_name
            ov.constraint = c.name
            ov.freeze_to_world = bool(r.get('freezeToWorld', False))
            ov.has_export_active = True
            ov.export_active = orig_active
        created.append((pb, c, orig_active, bool(r.get('freezeToWorld', False))))

    # Converge muting of any imported helper constraint whose Blender evaluation breaks the avatar
    # rest pose (including cyclic chains) while recording orig_active so re-export stays lossless!
    for _pass in range(4):
        context.view_layer.update()
        muted_this = 0
        for pb, c, orig_active, freeze in created:
            if c.mute:
                continue
            dp = (pb.matrix.translation - pb.bone.matrix_local.translation).length
            dq = abs(pb.matrix.to_quaternion().normalized().dot(pb.bone.matrix_local.to_quaternion().normalized()))
            if dp > 0.0002 or dq < 0.9999:
                c.mute = True
                muted_this += 1
                ov = next((it for it in arm.anymodel_constraint_overrides if it.bone == pb.name and it.constraint == c.name), None)
                if ov is None:
                    ov = arm.anymodel_constraint_overrides.add()
                    ov.bone = pb.name
                    ov.constraint = c.name
                    ov.freeze_to_world = freeze
                ov.has_export_active = True
                ov.export_active = orig_active
        if muted_this == 0:
            break
    context.view_layer.update()


def _import_contacts(arm, contacts, engine_globals, bl_bone_mats):
    if not contacts or not isinstance(contacts, dict):
        return

    def convert_pt(bname, pt):
        return tuple(bl_bone_mats[bname].inverted() @ (E2B @ (engine_globals[bname] @ Vector(pt))))

    for s in contacts.get('senders', ()):
        bname = s.get('bone', '')
        if bname not in engine_globals or bname not in bl_bone_mats:
            continue
        it = arm.anymodel_contact_senders.add()
        it.name = f'{bname}_Snd'[:64]
        it.bone = bname
        off_e = s.get('offset', (0.0, 0.0, 0.0))
        tail_e = s.get('tail', off_e)
        it.offset = convert_pt(bname, off_e)
        it.tail = convert_pt(bname, tail_e)
        it.shape = 'capsule' if (Vector(tail_e) - Vector(off_e)).length_squared > 1e-4 else 'sphere'
        it.radius = max(0.001, float(s.get('radius', 5.0)) * 0.01)
        it.tags = ', '.join(str(t) for t in s.get('tags', ()))

    for r in contacts.get('receivers', ()):
        bname = r.get('bone', '')
        if bname not in engine_globals or bname not in bl_bone_mats:
            continue
        it = arm.anymodel_contact_receivers.add()
        it.name = str(r.get('parameter') or f'{bname}_Rcv')[:64]
        it.bone = bname
        off_e = r.get('offset', (0.0, 0.0, 0.0))
        tail_e = r.get('tail', off_e)
        it.offset = convert_pt(bname, off_e)
        it.tail = convert_pt(bname, tail_e)
        it.shape = 'capsule' if (Vector(tail_e) - Vector(off_e)).length_squared > 1e-4 else 'sphere'
        it.radius = max(0.001, float(r.get('radius', 5.0)) * 0.01)
        it.tags = ', '.join(str(t) for t in r.get('tags', ()))
        it.parameter = str(r.get('parameter', ''))
        rt = str(r.get('receiverType', 'constant')).lower()
        it.receiver_type = rt if rt in ('constant', 'onenter', 'proximity') else 'constant'
        it.min_velocity = max(0.0, float(r.get('minVelocity', 0.0)))


def _import_face(arm, face, mesh_objects):
    if not face or not isinstance(face, dict):
        return
    s = arm.anymodel_face
    if face.get('head', '') in arm.data.bones:
        s.head = face['head']
    for eye in face.get('eyes', ()):
        side = eye.get('side')
        bname = eye.get('bone', '')
        if side in ('left', 'right') and bname in arm.data.bones:
            setattr(s, side, bname)
            q = eye.get('neutral')
            if isinstance(q, (list, tuple)) and len(q) == 4:
                setattr(s, f'{side}_neutral', tuple(float(x) for x in q))
    limits = face.get('limits', {})
    s.max_yaw = max(0.0, min(45.0, float(limits.get('yaw', 12.0))))
    s.max_up = max(0.0, min(35.0, float(limits.get('up', 8.0))))
    s.max_down = max(0.0, min(35.0, float(limits.get('down', 10.0))))
    s.auto_look = bool(face.get('autoLook', True))
    s.auto_blink = bool(face.get('autoBlink', True))
    for prop, key in (('blink', 'blink'), ('blink_left', 'blinkLeft'), ('blink_right', 'blinkRight')):
        desc = face.get(key)
        if isinstance(desc, dict):
            obj = mesh_objects.get(desc.get('mesh', ''))
            if obj is not None:
                s.eyelid_mesh = obj
            if desc.get('key'):
                setattr(s, prop, str(desc['key']))
    vis = face.get('visemes', {})
    if isinstance(vis, dict):
        for vdesc in vis.values():
            if isinstance(vdesc, dict) and vdesc.get('mesh') in mesh_objects:
                s.face_mesh = mesh_objects[vdesc['mesh']]
                break


def import_avatar(
    context,
    filepath,
    *,
    import_textures=True,
    import_shaders=True,
    import_morphs=True,
    import_physics=True,
    import_constraints=True,
    import_contacts=True,
):
    """Import a .mcavatar package into Blender as an editable rigged avatar."""
    path = Path(filepath)
    if not path.is_file():
        raise ValueError(f'Avatar package not found: {path}')
    if path.stat().st_size > MAX_ZIP_BYTES:
        raise ValueError('Avatar package exceeds 512 MiB.')

    active = context.view_layer.objects.active
    if active and active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    scene = context.scene
    e2b_rot_np = np.array([[-1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]], dtype=np.float32)

    with zipfile.ZipFile(path, 'r') as archive:
        manifest = json.loads(_safe_read(archive, 'avatar.json', 4 * 1024 * 1024).decode('utf-8'))
        if manifest.get('version') != 1:
            raise ValueError('Unsupported .mcavatar version')
        nzm_ver, bones, textures, chunks = _parse_nzm(_safe_read(archive, manifest.get('model', 'model.nzm'), MAX_MODEL_BYTES))
        morph_targets = []
        if import_morphs and manifest.get('morphs') == 'morphs.bin':
            try:
                morph_targets = _parse_morphs(_safe_read(archive, 'morphs.bin', MAX_MORPH_BYTES))
            except KeyError:
                morph_targets = []

        avatar_name = str(manifest.get('name') or path.stem).strip()[:80]
        profile = str(manifest.get('id') or f'custom_{re.sub("[^a-z0-9_-]", "_", path.stem.lower())[:48]}')
        slug = profile[7:] if profile.startswith('custom_') else profile

        collection = bpy.data.collections.new(avatar_name)
        scene.collection.children.link(collection)

        # 1. Build Armature from NZM rest hierarchy
        arm_data = bpy.data.armatures.new(f'{avatar_name}_Rig')
        arm = bpy.data.objects.new(avatar_name, arm_data)
        collection.objects.link(arm)
        context.view_layer.objects.active = arm
        arm.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')

        engine_globals = {}
        bl_bone_mats = {}
        children_by_idx = {i: [] for i in range(len(bones))}
        for i, b in enumerate(bones):
            if 0 <= b['parent'] < len(bones):
                children_by_idx[b['parent']].append(i)

        eb_list = []
        for i, b in enumerate(bones):
            g_eng = _mat12(b['global'])
            engine_globals[b['name']] = g_eng
            bl_mat = _ortho_matrix4(E2B @ g_eng)
            bl_bone_mats[b['name']] = bl_mat
            eb = arm_data.edit_bones.new(b['name'])
            pos = bl_mat.translation
            kids = children_by_idx[i]
            if kids:
                dists = [(E2B @ _mat12(bones[k]['global']).translation - pos).length for k in kids]
                # Keep distant hub/gimmick roots compact so octahedral bones never slice through the body.
                is_hub = b['name'].lower().startswith(('gimmic', 'world', 'spanking', 'armature')) or (max(dists) > 0.45 and len(kids) >= 1)
                cap = 0.05 if is_hub else 0.18
                blen = max(0.015, min(cap, sum(dists) / len(dists)))
            elif 0 <= b['parent'] < len(bones):
                blen = max(0.015, min(0.08, eb_list[b['parent']].length))
            else:
                blen = 0.05
            eb.head = pos
            eb.tail = pos + Vector((0.0, blen, 0.0))
            eb.matrix = bl_mat
            eb.length = blen
            eb_list.append(eb)

        for i, b in enumerate(bones):
            if 0 <= b['parent'] < len(bones):
                eb_list[i].parent = eb_list[b['parent']]
                eb_list[i].use_connect = False

        bpy.ops.object.mode_set(mode='OBJECT')
        arm.data.display_type = 'STICK'
        arm.show_in_front = False
        for b in bones:
            bone_obj = arm.data.bones.get(b['name'])
            if bone_obj:
                bone_obj['avatar_bone'] = b['name']

        # 2. Load textures & build materials, then group chunks into Blender Mesh objects
        materials_cfg = manifest.get('materials') if isinstance(manifest.get('materials'), dict) else {}
        slots_by_chunk = bool(manifest.get('materialSlotsByChunk', False))
        visibility_cfg = manifest.get('visibility') if isinstance(manifest.get('visibility'), dict) else {}
        tex_cache = {}
        mat_cache = {}
        material_slots_meta = {}
        chunk_loc = {}  # chunk_index -> (mesh_obj, vert_offset)
        mesh_objects = {}

        with tempfile.TemporaryDirectory(prefix='anymodel_import_') as temp_str:
            temp_dir = Path(temp_str)

            def tex_loader(name):
                if not import_textures or not name:
                    return None
                return _load_packed_png(archive, name, tex_cache, temp_dir)

            def material_for(chunk):
                slot_key = f'slot_{chunk["index"]}'
                md = None
                if materials_cfg:
                    if slots_by_chunk:
                        md = materials_cfg.get(slot_key)
                    else:
                        md = (materials_cfg.get(f'{chunk["meshName"]}::{chunk["textureName"]}')
                              or materials_cfg.get(chunk['textureName'])
                              or materials_cfg.get(chunk['meshName']))
                sig = json.dumps(md, sort_keys=True) if (import_shaders and md) else ''
                cache_key = (chunk['textureName'], sig)
                if cache_key in mat_cache:
                    mat = mat_cache[cache_key]
                else:
                    base_name = Path(chunk['textureName']).stem or f'Mat_{chunk["index"]}'
                    mat = bpy.data.materials.new(name=f'{avatar_name}_{base_name}')
                    _apply_material_shader(mat, md if import_shaders else None, tex_loader(chunk['textureName']), tex_loader)
                    mat_cache[cache_key] = mat
                material_slots_meta.setdefault(mat.name, []).append(slot_key)
                return mat

            grouped = {}
            for chunk in chunks:
                grouped.setdefault(chunk['meshName'], []).append(chunk)

            for mesh_name, mchunks in grouped.items():
                total_verts = sum(len(c['attrs']) for c in mchunks)
                total_tris = total_verts // 3
                coords = np.empty((total_verts, 3), dtype=np.float32)
                normals = np.empty((total_verts, 3), dtype=np.float32)
                uvs = np.empty((total_verts, 2), dtype=np.float32)
                poly_mats = np.empty(total_tris, dtype=np.int32)
                mat_list = []

                v_off = 0
                t_off = 0
                vg_buckets = {}
                for slot_idx, chunk in enumerate(mchunks):
                    mat = material_for(chunk)
                    mat_list.append(mat)
                    n = len(chunk['attrs'])
                    nt = n // 3
                    chunk_loc[chunk['index']] = (mesh_name, v_off)

                    pos_eng = chunk['attrs'][:, :3]
                    nrm_eng = chunk['attrs'][:, 3:6]
                    uv_eng = chunk['attrs'][:, 6:8]

                    coords[v_off:v_off + n] = (pos_eng @ e2b_rot_np.T) * 0.01
                    nrm_bl = nrm_eng @ e2b_rot_np.T
                    lengths = np.linalg.norm(nrm_bl, axis=1, keepdims=True)
                    lengths[lengths < 1e-8] = 1.0
                    normals[v_off:v_off + n] = nrm_bl / lengths
                    uvs[v_off:v_off + n, 0] = uv_eng[:, 0]
                    uvs[v_off:v_off + n, 1] = 1.0 - uv_eng[:, 1]
                    poly_mats[t_off:t_off + nt] = slot_idx

                    bids = chunk['boneIds']
                    wts = chunk['weights']
                    v_indices = np.arange(v_off, v_off + n, dtype=np.int32)
                    for k in range(4):
                        mask = wts[:, k] > 1e-5
                        if not np.any(mask):
                            continue
                        kb = bids[mask, k]
                        kw = wts[mask, k]
                        kv = v_indices[mask]
                        for b_id in np.unique(kb):
                            sel = kb == b_id
                            vg_buckets.setdefault(int(b_id), []).append((kv[sel], kw[sel]))

                    v_off += n
                    t_off += nt

                me = bpy.data.meshes.new(mesh_name)
                me.vertices.add(total_verts)
                me.vertices.foreach_set('co', coords.ravel())
                me.loops.add(total_verts)
                me.loops.foreach_set('vertex_index', np.arange(total_verts, dtype=np.int32))
                me.polygons.add(total_tris)
                me.polygons.foreach_set('loop_start', np.arange(0, total_verts, 3, dtype=np.int32))
                me.polygons.foreach_set('loop_total', np.full(total_tris, 3, dtype=np.int32))
                me.polygons.foreach_set('material_index', poly_mats)
                me.polygons.foreach_set('use_smooth', np.ones(total_tris, dtype=bool))
                for m in mat_list:
                    me.materials.append(m)
                uv_layer = me.uv_layers.new(name='UVMap')
                uv_layer.data.foreach_set('uv', uvs.ravel())
                me.update()
                try:
                    me.normals_split_custom_set(normals)
                except (RuntimeError, ValueError):
                    pass

                obj = bpy.data.objects.new(mesh_name, me)
                obj['avatar_mesh'] = mesh_name
                collection.objects.link(obj)
                obj.parent = arm
                mod = obj.modifiers.new('Armature', 'ARMATURE')
                mod.object = arm

                # Assign skinning vertex groups cleanly
                for b_id, pairs in vg_buckets.items():
                    if not (0 <= b_id < len(bones)):
                        continue
                    vg = obj.vertex_groups.new(name=bones[b_id]['name'])
                    all_v = np.concatenate([p[0] for p in pairs])
                    all_w = np.concatenate([p[1] for p in pairs])
                    # Sum duplicate influences onto same vertex if a chunk repeated a bone slot
                    order = np.argsort(all_v)
                    sv = all_v[order]
                    sw = all_w[order]
                    start_i = 0
                    total_entries = len(sv)
                    while start_i < total_entries:
                        end_i = start_i + 1
                        while end_i < total_entries and sv[end_i] == sv[start_i]:
                            end_i += 1
                        w_sum = float(np.sum(sw[start_i:end_i]))
                        if w_sum > 1e-5:
                            vg.add([int(sv[start_i])], min(1.0, w_sum), 'REPLACE')
                        start_i = end_i

                vis = bool(visibility_cfg.get(mesh_name, True))
                obj.avatar_visible = vis
                obj.hide_viewport = not vis
                obj.hide_render = not vis
                mesh_objects[mesh_name] = obj

        # 3. Apply AMOR1 shape keys onto grouped meshes
        for t in morph_targets:
            by_mesh = {}
            for chunk_idx, v_arr, pos_d in t['parts']:
                loc = chunk_loc.get(chunk_idx)
                if loc is None:
                    continue
                mname, v_off = loc
                by_mesh.setdefault(mname, []).append((v_arr + v_off, (pos_d @ e2b_rot_np.T) * 0.01))
            for mname, deltas in by_mesh.items():
                obj = mesh_objects.get(mname)
                if obj is None:
                    continue
                me = obj.data
                if not me.shape_keys:
                    obj.shape_key_add(name='Basis', from_mix=False)
                basis_co = np.empty(len(me.vertices) * 3, dtype=np.float32)
                me.shape_keys.key_blocks[0].data.foreach_get('co', basis_co)
                basis_co = basis_co.reshape(-1, 3).copy()
                for idx_arr, d_arr in deltas:
                    valid = (idx_arr >= 0) & (idx_arr < len(basis_co))
                    basis_co[idx_arr[valid]] += d_arr[valid]
                kb = obj.shape_key_add(name=t['key'], from_mix=False)
                kb.data.foreach_set('co', basis_co.ravel())
                kb.slider_min = max(-4.0, t['min'])
                kb.slider_max = min(4.0, t['max'])
                kb.value = max(kb.slider_min, min(kb.slider_max, t['base']))

        # 4. Write export space metadata so roundtrip .avanim and update_package work immediately
        space = {
            'version': 1,
            'profile': profile,
            'conversion': [list(row) for row in B2E],
            'unitScale': 100.0,
            'bones': {b['name']: {'name': b['name'], 'rest': b['local'], 'global': b['global']} for b in bones},
            'materialSlots': material_slots_meta,
        }
        arm[SPACE_KEY] = json.dumps(space)
        arm['anymodel_package_path'] = str(path)

        # 5. Populate scene metadata & humanoid mapping
        scene.avatar_model_name = avatar_name
        scene.avatar_model_id = slug
        scene.avatar_action_profile = profile
        scene.avatar_model_height = max(0.2, min(3.0, float(manifest.get('height', 1.8))))
        scene.avatar_humanoid_map.clear()
        hum = manifest.get('humanoid') if isinstance(manifest.get('humanoid'), dict) else {}
        bone_name_set = {b['name'] for b in bones}
        for role in all_roles():
            it = scene.avatar_humanoid_map.add()
            it.role = role
            if role in bone_name_set:
                it.bone = role
            elif role in hum and hum[role] in bone_name_set:
                it.bone = hum[role]
            else:
                it.bone = ''

        # 6. Face, Physics, Constraints, Contacts
        _import_face(arm, manifest.get('face'), mesh_objects)
        if import_physics:
            _import_physics(arm, manifest.get('physics'), engine_globals, bl_bone_mats, mesh_objects)
        if import_constraints:
            _import_constraints(context, collection, arm, bones, bl_bone_mats, manifest.get('constraints', []))
        if import_contacts:
            _import_contacts(arm, manifest.get('contacts'), engine_globals, bl_bone_mats)

        # Match Minecraft/Unity linear->sRGB color presentation instead of AgX hue compression.
        if hasattr(scene, 'view_settings'):
            try:
                scene.view_settings.view_transform = 'Standard'
                scene.view_settings.look = 'None'
            except TypeError:
                pass

        # Select imported armature
        for o in context.selected_objects:
            o.select_set(False)
        arm.select_set(True)
        context.view_layer.objects.active = arm

        return {
            'armature': arm.name,
            'nzmVersion': f'NZM{nzm_ver}',
            'bones': len(bones),
            'meshes': len(mesh_objects),
            'chunks': len(chunks),
            'textures': len(tex_cache),
            'morphs': len(morph_targets),
            'physicsChains': len(arm.avatar_physics_chains),
            'constraints': sum(len(pb.constraints) for pb in arm.pose.bones),
            'contacts': len(arm.anymodel_contact_senders) + len(arm.anymodel_contact_receivers),
        }


# AnyModel (c) 2026 devdipe — All Rights Reserved. Public viewing & official use only.
# AI/LLM-assisted editing, refactoring, or rewriting without written permission is prohibited.
class AVATAR_OT_import_model(bpy.types.Operator, ImportHelper):
    bl_idname = 'import_scene.minecraft_avatar'
    bl_label = 'Import AnyModel Avatar (.mcavatar)'
    bl_description = 'Import a .mcavatar package from AnyModel into Blender with rig, weights, textures, morphs, shaders, physics, constraints and contacts'
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = '.mcavatar'
    filter_glob: StringProperty(default='*.mcavatar', options={'HIDDEN'})

    import_textures: BoolProperty(name='Import & pack textures', default=True)
    import_shaders: BoolProperty(name='Import toon shader settings', default=True)
    import_morphs: BoolProperty(name='Import shape keys (morphs.bin)', default=True)
    import_physics: BoolProperty(name='Import physics & colliders', default=True)
    import_constraints: BoolProperty(name='Import pose constraints', default=True)
    import_contacts: BoolProperty(name='Import self-proximity contacts', default=True)

    def execute(self, context):
        try:
            info = import_avatar(
                context,
                self.filepath,
                import_textures=self.import_textures,
                import_shaders=self.import_shaders,
                import_morphs=self.import_morphs,
                import_physics=self.import_physics,
                import_constraints=self.import_constraints,
                import_contacts=self.import_contacts,
            )
            self.report(
                {'INFO'},
                f"Imported {info['armature']}: {info['bones']} bones, {info['meshes']} meshes, "
                f"{info['morphs']} morphs, {info['physicsChains']} PB chains, {info['constraints']} constraints",
            )
            return {'FINISHED'}
        except Exception as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}


def menu_import(self, context):
    self.layout.operator(AVATAR_OT_import_model.bl_idname, text='AnyModel Avatar (.mcavatar)')


CLASSES = (AVATAR_OT_import_model,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_import.append(menu_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

