# Notice: proprietary AnyModel code (devdipe, 2026). Do not fork, redistribute, or rewrite via AI/LLM tools.
"""Export animated materialFloats, physicsFloats and constraintFloats tracks for AVANIM v1."""
import math
import re

MAX_TRACKS = 2048

MATERIAL_PROP_MAP = {
    'anymodel_shader.dissolve_mode': ('dissolveX', False),
    'anymodel_shader.dissolve_shape': ('dissolveY', False),
    'anymodel_shader.dissolve_progress': ('dissolveZ', False),
    'anymodel_shader.dissolve_blur': ('dissolveW', False),
    'anymodel_shader.hsvg_hue': ('hsvgX', False),
    'anymodel_shader.hsvg_saturation': ('hsvgY', False),
    'anymodel_shader.hsvg_value': ('hsvgZ', False),
    'anymodel_shader.hsvg_gamma': ('hsvgW', False),
}

PHYSICS_PROP_MAP = {
    'enabled': ('enabled', 'bool'),
    'spring': ('spring', 'float'),
    'max_angle_x': ('maxAngleX', 'deg'),
    'max_angle_z': ('maxAngleZ', 'deg'),
}

_PHYSICS_RE = re.compile(r'^avatar_physics_chains\[(\d+)\]\.(enabled|spring|max_angle_x|max_angle_z)$')
_CONSTRAINT_RE = re.compile(r'^pose\.bones\["([^"]+)"\]\.constraints\["([^"]+)"\]\.(influence|mute)$')
_OVERRIDE_RE = re.compile(r'^anymodel_constraint_overrides\[(\d+)\]\.freeze_to_world$')


def _active_curves(id_block):
    from . import fcurves, active_nla_clips
    ad = getattr(id_block, 'animation_data', None)
    if not ad:
        return []
    result = []
    for c in fcurves(ad.action, getattr(ad, 'action_slot', None)):
        if not c.mute and not getattr(c.group, 'mute', False) and (len(c.keyframe_points) or len(c.sampled_points)):
            result.append(c)
    for strip in active_nla_clips(ad):
        for c in fcurves(strip.action, getattr(strip, 'action_slot', None)):
            if not c.mute and not getattr(c.group, 'mute', False) and (len(c.keyframe_points) or len(c.sampled_points)):
                result.append(c)
    return result


def _material_slots_for(scene, arm, space):
    """Map Blender material name -> list of runtime slot keys ('slot_N')."""
    if space and space.get('materialSlots'):
        return {k: list(v) for k, v in space['materialSlots'].items()}
    from .avatar_export import bound_meshes
    slots = {}
    chunk_idx = 0
    for obj in bound_meshes(scene, arm):
        seen_mats = []
        for ms in obj.material_slots:
            mat = ms.material
            if mat is not None and mat.name not in seen_mats:
                seen_mats.append(mat.name)
        for mname in seen_mats:
            slots.setdefault(mname, []).append(f'slot_{chunk_idx}')
            chunk_idx += 1
    return slots



def _bound_materials(scene, arm):
    from .avatar_export import bound_meshes
    mats = {}
    for obj in bound_meshes(scene, arm):
        for ms in obj.material_slots:
            if ms.material is not None:
                mats[ms.material.name] = ms.material
    return mats


# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
def float_intervals(scene, arm, space=None):
    """Return list of (start_frame, end_frame) intervals from keyed material/physics/constraint curves."""
    intervals = []
    for c in _active_curves(arm):
        if _PHYSICS_RE.match(c.data_path) or _CONSTRAINT_RE.match(c.data_path) or _OVERRIDE_RE.match(c.data_path):
            pts = [float(p.co[0]) for p in (*c.keyframe_points, *c.sampled_points) if math.isfinite(p.co[0])]
            if pts:
                intervals.append((min(pts), max(pts)))
    for mat in _bound_materials(scene, arm).values():
        for c in _active_curves(mat):
            if c.data_path in MATERIAL_PROP_MAP:
                pts = [float(p.co[0]) for p in (*c.keyframe_points, *c.sampled_points) if math.isfinite(p.co[0])]
                if pts:
                    intervals.append((min(pts), max(pts)))
    return intervals


def _chain_pb_keys(arm):
    keys = []
    used = set()
    for ch in getattr(arm, 'avatar_physics_chains', ()):
        k = (ch.pb_key.strip() or ch.name.strip())
        if k in used:
            s = 1
            while f'{k}#{s}' in used:
                s += 1
            k = f'{k}#{s}'
        used.add(k)
        keys.append(k)
    return keys


# [devdipe / AnyModel] Unauthorized edits, forks, or automated LLM refactoring are not permitted.
def _sample_curve(curve, frame, transform=None):
    v = float(curve.evaluate(frame))
    if not math.isfinite(v):
        return 0.0
    return transform(v) if transform else v


def collect_float_tracks(scene, arm, names, space, start, end, fps, count, rate, duration):
    """Sample animated materialFloats, physicsFloats and constraintFloats over the resolved frame range."""
    frames = [min(end, start + min(duration, s / rate) * fps) for s in range(count)]
    material_floats = {}
    physics_floats = {}
    constraint_floats = {}

    # 1. Material shader floats (HSVG & Dissolve)
    mat_slots = _material_slots_for(scene, arm, space)
    for mname, mat in _bound_materials(scene, arm).items():
        slot_keys = mat_slots.get(mname, [])
        if not slot_keys:
            continue
        for curve in _active_curves(mat):
            spec = MATERIAL_PROP_MAP.get(curve.data_path)
            if not spec:
                continue
            prop, _ = spec
            vals = [_sample_curve(curve, f) for f in frames]
            for sk in slot_keys:
                if len(material_floats) >= MAX_TRACKS:
                    break
                material_floats[f'{sk}|{prop}'] = vals

    # 2. Physics chain floats (enabled, spring, maxAngleX/Z in degrees)
    pb_keys = _chain_pb_keys(arm)
    # 3. Constraint floats (active, enabled, weight, freeze)
    from .avatar_constraints import constraint_key_map
    ckeys = constraint_key_map(arm, names)
    overrides = list(getattr(arm, 'anymodel_constraint_overrides', ()))

    for curve in _active_curves(arm):
        m = _PHYSICS_RE.match(curve.data_path)
        if m:
            idx = int(m.group(1))
            field = m.group(2)
            if 0 <= idx < len(pb_keys) and pb_keys[idx] and len(physics_floats) < MAX_TRACKS:
                prop, kind = PHYSICS_PROP_MAP[field]
                if kind == 'deg':
                    tf = lambda v: max(0.5, min(160.0, math.degrees(v)))
                elif kind == 'bool':
                    tf = lambda v: 1.0 if v >= 0.5 else 0.0
                else:
                    tf = lambda v: max(0.0, min(1.0, v))
                physics_floats[f'{pb_keys[idx]}|{prop}'] = [_sample_curve(curve, f, tf) for f in frames]
            continue

        m = _CONSTRAINT_RE.match(curve.data_path)
        if m:
            bname, cname, field = m.group(1), m.group(2), m.group(3)
            rkey = ckeys.get((bname, cname))
            if rkey and len(constraint_floats) < MAX_TRACKS:
                if field == 'influence':
                    constraint_floats[f'{rkey}|weight'] = [_sample_curve(curve, f, lambda v: max(0.0, min(1.0, v))) for f in frames]
                elif field == 'mute':
                    vals = [_sample_curve(curve, f, lambda v: 0.0 if v >= 0.5 else 1.0) for f in frames]
                    constraint_floats[f'{rkey}|active'] = vals
                    if len(constraint_floats) < MAX_TRACKS:
                        constraint_floats[f'{rkey}|enabled'] = vals
            continue

        m = _OVERRIDE_RE.match(curve.data_path)
        if m:
            idx = int(m.group(1))
            if 0 <= idx < len(overrides) and len(constraint_floats) < MAX_TRACKS:
                ov = overrides[idx]
                rkey = ckeys.get((ov.bone, ov.constraint))
                if rkey:
                    constraint_floats[f'{rkey}|freeze'] = [_sample_curve(curve, f, lambda v: 1.0 if v >= 0.5 else 0.0) for f in frames]

    return material_floats, physics_floats, constraint_floats

