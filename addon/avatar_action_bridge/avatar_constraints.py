# Copyright © 2026 devdipe (AnyModel). All Rights Reserved — viewing and official use only.
# Unauthorized modification, redistribution, or forks are prohibited.
# AI/LLM-assisted editing, refactoring, or rewriting requires the author's written permission.
"""Export Blender pose-bone transform constraints to AvatarConstraints.java format.

Supports parent (COPY_TRANSFORMS / CHILD_OF), position (COPY_LOCATION),
rotation (COPY_ROTATION), aim (DAMPED_TRACK / TRACK_TO / LOCKED_TRACK),
external world-fixed anchors (bone=-2, worldFixed=true), and animated
freezeToWorld overrides via constraintFloats.
"""
import bpy
from bpy.props import BoolProperty, CollectionProperty, IntProperty, StringProperty
from mathutils import Matrix, Quaternion, Vector

MAX_RULES = 512
MAX_SOURCES = 64

TRACK_AXES = {
    'TRACK_X': (1.0, 0.0, 0.0),
    'TRACK_Y': (0.0, 1.0, 0.0),
    'TRACK_Z': (0.0, 0.0, 1.0),
    'TRACK_NEGATIVE_X': (-1.0, 0.0, 0.0),
    'TRACK_NEGATIVE_Y': (0.0, -1.0, 0.0),
    'TRACK_NEGATIVE_Z': (0.0, 0.0, -1.0),
}
UP_AXES = {
    'UP_X': (1.0, 0.0, 0.0),
    'UP_Y': (0.0, 1.0, 0.0),
    'UP_Z': (0.0, 0.0, 1.0),
}
SUPPORTED_TYPES = ('COPY_TRANSFORMS', 'CHILD_OF', 'COPY_LOCATION', 'COPY_ROTATION', 'DAMPED_TRACK', 'TRACK_TO', 'LOCKED_TRACK')


def rule_key(bone_alias, constraint_name):
    return f'{bone_alias}|{constraint_name}'


def _vec_json(v):
    return {'x': float(v[0]), 'y': float(v[1]), 'z': float(v[2])}


# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
def _quat_json(q):
    qn = q.normalized()
    return {'x': float(qn.x), 'y': float(qn.y), 'z': float(qn.z), 'w': float(qn.w)}


def _axes_mask(c):
    mask = 0
    if getattr(c, 'use_x', True):
        mask |= 1
    if getattr(c, 'use_y', True):
        mask |= 2
    if getattr(c, 'use_z', True):
        mask |= 4
    return mask


# [devdipe / AnyModel] Unauthorized edits, forks, or automated LLM refactoring are not permitted.
def _override_map(arm):
    out = {}
    for item in getattr(arm, 'anymodel_constraint_overrides', ()):
        out[(item.bone, item.constraint)] = item
    return out


def export_constraints(arm, bones, names, globals_, conversion, unit_scale):
    """Collect pose-bone constraints matching AvatarConstraints.java schema."""
    if not getattr(arm, 'anymodel_export_constraints', True):
        return []
    ids = {b.name: i for i, b in enumerate(bones)}
    overrides = _override_map(arm)
    rules = []
    seen_keys = {}
    for b in bones:
        pb = arm.pose.bones.get(b.name)
        if not pb:
            continue
        target_id = ids[b.name]
        t_alias = names[b.name]
        t_global = globals_[b.name]
        t_pos = t_global.translation
        t_rot = t_global.to_quaternion().normalized()
        for c in pb.constraints:
            if len(rules) >= MAX_RULES:
                break
            if c.type not in SUPPORTED_TYPES:
                continue
            ov = overrides.get((b.name, c.name))
            freeze = bool(ov.freeze_to_world) if ov is not None else False
            active_flag = bool(ov.export_active) if (ov is not None and ov.has_export_active) else (not bool(c.mute))
            target_obj = getattr(c, 'target', None)
            subtarget = getattr(c, 'subtarget', '') if target_obj is not None else ''
            source_entry = None
            if target_obj is not None:
                if target_obj == arm and subtarget in ids:
                    s_id = ids[subtarget]
                    s_global = globals_[subtarget]
                    s_pos = s_global.translation
                    s_rot = s_global.to_quaternion().normalized()
                    if c.type in ('COPY_TRANSFORMS', 'CHILD_OF'):
                        rel_pos = s_rot.inverted() @ (t_pos - s_pos)
                        rel_rot = s_rot.inverted() @ t_rot
                        source_entry = {
                            'bone': s_id,
                            'worldFixed': False,
                            'weight': 1.0,
                            'offset': _vec_json(rel_pos),
                            'rotation': _quat_json(rel_rot),
                        }
                    else:
                        source_entry = {
                            'bone': s_id,
                            'worldFixed': False,
                            'weight': 1.0,
                            'offset': _vec_json((0.0, 0.0, 0.0)),
                            'rotation': _quat_json(Quaternion()),
                        }
                elif target_obj != arm:
                    # External object outside armature -> World Fixed Object anchor (bone=-2, worldFixed=true).
                    source_entry = {
                        'bone': -2,
                        'worldFixed': True,
                        'weight': 1.0,
                        'offset': _vec_json((0.0, 0.0, 0.0)),
                        'rotation': _quat_json(Quaternion()),
                    }
            if source_entry is None and not freeze:
                continue

            base_key = rule_key(t_alias, c.name)
            cnt = seen_keys.get(base_key, 0)
            seen_keys[base_key] = cnt + 1
            key = base_key if cnt == 0 else f'{base_key}#{cnt}'

            pos_axes = 0
            rot_axes = 0
            aim_axis = (0.0, 1.0, 0.0)
            up_axis = (0.0, 0.0, 1.0)
            world_up_type = 4
            if c.type in ('COPY_TRANSFORMS', 'CHILD_OF'):
                ctype = 'parent'
                pos_axes = 7
                rot_axes = 7
            elif c.type == 'COPY_LOCATION':
                ctype = 'position'
                pos_axes = _axes_mask(c)
            elif c.type == 'COPY_ROTATION':
                ctype = 'rotation'
                rot_axes = _axes_mask(c)
            else:
                ctype = 'aim'
                rot_axes = 7
                aim_axis = TRACK_AXES.get(getattr(c, 'track_axis', 'TRACK_Y'), (0.0, 1.0, 0.0))
                if c.type == 'TRACK_TO':
                    up_axis = UP_AXES.get(getattr(c, 'up_axis', 'UP_Z'), (0.0, 0.0, 1.0))
                    world_up_type = 0
                elif c.type == 'LOCKED_TRACK':
                    lock = getattr(c, 'lock_axis', 'LOCK_Z')
                    up_axis = {'LOCK_X': (1.0, 0.0, 0.0), 'LOCK_Y': (0.0, 1.0, 0.0), 'LOCK_Z': (0.0, 0.0, 1.0)}.get(lock, (0.0, 0.0, 1.0))
                    world_up_type = 0
                else:
                    world_up_type = 4

            entry = {
                'key': key,
                'type': ctype,
                'active': active_flag,
                'freezeToWorld': freeze,
                'target': target_id,
                'positionAxes': pos_axes,
                'rotationAxes': rot_axes,
                'weight': max(0.0, min(1.0, float(c.influence))),
                'offset': _vec_json((0.0, 0.0, 0.0)),
                'rotation': _quat_json(Quaternion()),
                'sources': [source_entry] if source_entry is not None else [],
            }
            if ctype == 'aim':
                entry['aimAxis'] = _vec_json(aim_axis)
                entry['upAxis'] = _vec_json(up_axis)
                entry['worldUpType'] = world_up_type
                entry['worldUpVector'] = _vec_json((0.0, 1.0, 0.0))
                entry['worldUpBone'] = -1
            rules.append(entry)
    return rules



# Notice: proprietary AnyModel code (devdipe, 2026). Do not fork, redistribute, or rewrite via AI/LLM tools.
def constraint_key_map(arm, names):
    """Return {(bone_name, constraint_name): rule_key} matching export_constraints."""
    result = {}
    seen = {}
    for b in arm.data.bones:
        pb = arm.pose.bones.get(b.name)
        if not pb:
            continue
        alias = names.get(b.name, str(b.get('avatar_bone', b.name)))
        for c in pb.constraints:
            if c.type not in SUPPORTED_TYPES:
                continue
            base = rule_key(alias, c.name)
            cnt = seen.get(base, 0)
            seen[base] = cnt + 1
            result[(b.name, c.name)] = base if cnt == 0 else f'{base}#{cnt}'
    return result


class ANYMODEL_PG_constraint_override(bpy.types.PropertyGroup):
    bone: StringProperty(name='Bone')
    constraint: StringProperty(name='Constraint')
    freeze_to_world: BoolProperty(
        name='Freeze To World (World-Drop)',
        description='When enabled (or keyed to 1), lock this bone in Minecraft world space',
        default=False,
        options={'ANIMATABLE'},
    )
    has_export_active: BoolProperty(default=False, options={'HIDDEN'})
    export_active: BoolProperty(
        name='Active in mod',
        description='Original active state preserved when Blender mutes a constraint to keep rest pose intact',
        default=True,
    )


class ANYMODEL_OT_constraint_override_sync(bpy.types.Operator):
    bl_idname = 'anymodel.constraint_override_sync'
    bl_label = 'Scan Pose Constraints'
    bl_description = 'Populate override rows from supported constraints on this armature'

    def execute(self, context):
        from . import armature_for
        try:
            arm = armature_for(context)
        except ValueError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}
        existing = {(it.bone, it.constraint) for it in arm.anymodel_constraint_overrides}
        added = 0
        for pb in arm.pose.bones:
            for c in pb.constraints:
                if c.type in SUPPORTED_TYPES and (pb.name, c.name) not in existing:
                    it = arm.anymodel_constraint_overrides.add()
                    it.bone = pb.name
                    it.constraint = c.name
                    it.freeze_to_world = False
                    added += 1
        self.report({'INFO'}, f'Found {added} new constraints ({len(arm.anymodel_constraint_overrides)} total)')
        return {'FINISHED'}


class ANYMODEL_OT_constraint_override_clear(bpy.types.Operator):
    bl_idname = 'anymodel.constraint_override_clear'
    bl_label = 'Remove Selected Override'

    def execute(self, context):
        from . import armature_for
        try:
            arm = armature_for(context)
        except ValueError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}
        idx = arm.anymodel_constraint_override_index
        if 0 <= idx < len(arm.anymodel_constraint_overrides):
            arm.anymodel_constraint_overrides.remove(idx)
            arm.anymodel_constraint_override_index = max(0, min(idx, len(arm.anymodel_constraint_overrides) - 1))
        return {'FINISHED'}


class ANYMODEL_PT_constraints(bpy.types.Panel):
    bl_label = 'AnyModel Constraints'
    bl_idname = 'ANYMODEL_PT_constraints'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'AnyModel'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        from . import armature_for
        layout = self.layout
        try:
            arm = armature_for(context)
        except ValueError as ex:
            layout.label(text=str(ex))
            return
        layout.prop(arm, 'anymodel_export_constraints')
        count = sum(1 for pb in arm.pose.bones for c in pb.constraints if c.type in SUPPORTED_TYPES)
        layout.label(text=f'Detected supported constraints: {count}')
        layout.label(text='Copy Loc/Rot/Trans, Child Of, Track/Aim')
        layout.label(text='External target obj = World Fixed anchor.')
        row = layout.row(align=True)
        row.operator('anymodel.constraint_override_sync', icon='FILE_REFRESH')
        row.operator('anymodel.constraint_override_clear', text='', icon='REMOVE')
        if arm.anymodel_constraint_overrides:
            for i, it in enumerate(arm.anymodel_constraint_overrides):
                box = layout.box()
                box.label(text=f'{it.bone} | {it.constraint}')
                box.prop(it, 'freeze_to_world')
            layout.label(text='Key influence, mute or freeze for .avanim.', icon='KEYINGSET')


CLASSES = (
    ANYMODEL_PG_constraint_override,
    ANYMODEL_OT_constraint_override_sync,
    ANYMODEL_OT_constraint_override_clear,
    ANYMODEL_PT_constraints,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.anymodel_export_constraints = BoolProperty(
        name='Export pose constraints',
        description='Export supported pose-bone constraints (parent/position/rotation/aim/worldFixed) into avatar.json',
        default=True,
    )
    bpy.types.Object.anymodel_constraint_overrides = CollectionProperty(type=ANYMODEL_PG_constraint_override)
    bpy.types.Object.anymodel_constraint_override_index = IntProperty(default=0, min=0)


def unregister():
    for prop in ('anymodel_export_constraints', 'anymodel_constraint_overrides', 'anymodel_constraint_override_index'):
        delattr(bpy.types.Object, prop)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

