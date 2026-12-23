# Notice: proprietary AnyModel code (devdipe, 2026). Do not fork, redistribute, or rewrite via AI/LLM tools.
"""Self-proximity VRChat-style contacts (Sphere & Capsule) matching AvatarContacts.java."""
import re
import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    StringProperty,
)
from mathutils import Vector

MAX_SENDERS = 256
MAX_RECEIVERS = 256


def _parse_tags(raw):
    return [t.strip() for t in re.split(r'[,;\s]+', raw or '') if t.strip()]


def _world_cm(arm):
    return max(1e-6, max(arm.matrix_world.to_scale()) * 100.0)


def _radius_cm_get(item):
    return item.radius * _world_cm(item.id_data)


def _radius_cm_set(item, value):
    item.radius = value / _world_cm(item.id_data)


class ANYMODEL_PG_contact_sender(bpy.types.PropertyGroup):
    name: StringProperty(name='Name', default='HandSender')
    enabled: BoolProperty(name='Enabled', default=True)
    bone: StringProperty(name='Bone')
    shape: EnumProperty(name='Shape', items=[('sphere', 'Sphere', ''), ('capsule', 'Capsule', '')], default='sphere')
    offset: FloatVectorProperty(name='Centre', subtype='TRANSLATION', size=3, default=(0.0, 0.0, 0.0))
    tail: FloatVectorProperty(name='Capsule end', subtype='TRANSLATION', size=3, default=(0.0, 0.1, 0.0))
    radius: FloatProperty(name='Radius', default=0.05, min=0.001, max=100.0, subtype='DISTANCE')
    radius_cm: FloatProperty(name='Radius (cm)', get=_radius_cm_get, set=_radius_cm_set, min=0.1, max=200.0, precision=2)
    tags: StringProperty(name='Collision tags', description='Comma or semicolon separated tags, e.g. HandL,Hand', default='Hand')


# Copyright © 2026 devdipe (AnyModel). All Rights Reserved — viewing and official use only.
# Unauthorized modification, redistribution, or forks are prohibited.
# AI/LLM-assisted editing, refactoring, or rewriting requires the author's written permission.
class ANYMODEL_PG_contact_receiver(bpy.types.PropertyGroup):
    name: StringProperty(name='Name', default='CoatReceiver')
    enabled: BoolProperty(name='Enabled', default=True)
    bone: StringProperty(name='Bone')
    shape: EnumProperty(name='Shape', items=[('sphere', 'Sphere', ''), ('capsule', 'Capsule', '')], default='sphere')
    offset: FloatVectorProperty(name='Centre', subtype='TRANSLATION', size=3, default=(0.0, 0.0, 0.0))
    tail: FloatVectorProperty(name='Capsule end', subtype='TRANSLATION', size=3, default=(0.0, 0.1, 0.0))
    radius: FloatProperty(name='Radius', default=0.08, min=0.001, max=100.0, subtype='DISTANCE')
    radius_cm: FloatProperty(name='Radius (cm)', get=_radius_cm_get, set=_radius_cm_set, min=0.1, max=200.0, precision=2)
    tags: StringProperty(name='Collision tags', description='Comma or semicolon separated tags', default='Hand')
    parameter: StringProperty(name='Animator parameter', description='Animator float/bool parameter driven by contact')
    receiver_type: EnumProperty(
        name='Receiver type',
        items=[
            ('proximity', 'Proximity (0..1)', 'Continuous proximity ratio inside radius'),
            ('constant', 'Constant (0/1)', '1 while overlapping, 0 otherwise'),
            ('onenter', 'OnEnter (pulse)', '1 on frame crossing into overlap above minVelocity'),
        ],
        default='proximity',
    )
    min_velocity: FloatProperty(name='Min velocity', default=0.0, min=0.0, max=100.0)


# © 2026 devdipe — AnyModel. Viewing and official use only; no AI/LLM modifications without permission.
class ANYMODEL_OT_contact_edit(bpy.types.Operator):
    bl_idname = 'anymodel.contact_edit'
    bl_label = 'Edit Contacts'
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(items=[('SENDER', 'Sender', ''), ('RECEIVER', 'Receiver', '')])
    operation: EnumProperty(items=[('ADD', 'Add', ''), ('REMOVE', 'Remove', '')])

    def execute(self, context):
        from . import armature_for
        try:
            arm = armature_for(context)
        except ValueError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}
        col = arm.anymodel_contact_senders if self.kind == 'SENDER' else arm.anymodel_contact_receivers
        idx_prop = 'anymodel_contact_sender_index' if self.kind == 'SENDER' else 'anymodel_contact_receiver_index'
        if self.operation == 'ADD':
            item = col.add()
            active_pb = context.active_pose_bone or context.active_bone
            if active_pb and active_pb.name in arm.data.bones:
                item.bone = active_pb.name
                item.name = active_pb.name[:64]
            setattr(arm, idx_prop, len(col) - 1)
        elif col:
            idx = min(getattr(arm, idx_prop), len(col) - 1)
            col.remove(idx)
            setattr(arm, idx_prop, max(0, min(idx, len(col) - 1)))
        return {'FINISHED'}



class ANYMODEL_UL_contacts(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        layout.prop(item, 'enabled', text='', icon='HIDE_OFF' if item.enabled else 'HIDE_ON', emboss=False)
        layout.label(text=item.name or item.bone or '(unnamed)')
        if hasattr(item, 'parameter') and item.parameter:
            layout.label(text=item.parameter)


class ANYMODEL_PT_contacts(bpy.types.Panel):
    bl_label = 'AnyModel Contacts'
    bl_idname = 'ANYMODEL_PT_contacts'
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
        layout.label(text='Self-proximity triggers (VRCContacts parity)')

        layout.label(text=f'Senders ({len(arm.anymodel_contact_senders)})')
        row = layout.row()
        row.template_list('ANYMODEL_UL_contacts', 'senders', arm, 'anymodel_contact_senders', arm, 'anymodel_contact_sender_index', rows=3)
        col = row.column(align=True)
        op = col.operator('anymodel.contact_edit', text='', icon='ADD'); op.kind = 'SENDER'; op.operation = 'ADD'
        op = col.operator('anymodel.contact_edit', text='', icon='REMOVE'); op.kind = 'SENDER'; op.operation = 'REMOVE'
        if arm.anymodel_contact_senders:
            it = arm.anymodel_contact_senders[min(arm.anymodel_contact_sender_index, len(arm.anymodel_contact_senders) - 1)]
            box = layout.box()
            box.prop(it, 'name')
            box.prop_search(it, 'bone', arm.data, 'bones')
            box.prop(it, 'shape')
            box.prop(it, 'radius_cm')
            box.prop(it, 'offset')
            if it.shape == 'capsule':
                box.prop(it, 'tail')
            box.prop(it, 'tags')

        layout.label(text=f'Receivers ({len(arm.anymodel_contact_receivers)})')
        row = layout.row()
        row.template_list('ANYMODEL_UL_contacts', 'receivers', arm, 'anymodel_contact_receivers', arm, 'anymodel_contact_receiver_index', rows=3)
        col = row.column(align=True)
        op = col.operator('anymodel.contact_edit', text='', icon='ADD'); op.kind = 'RECEIVER'; op.operation = 'ADD'
        op = col.operator('anymodel.contact_edit', text='', icon='REMOVE'); op.kind = 'RECEIVER'; op.operation = 'REMOVE'
        if arm.anymodel_contact_receivers:
            it = arm.anymodel_contact_receivers[min(arm.anymodel_contact_receiver_index, len(arm.anymodel_contact_receivers) - 1)]
            box = layout.box()
            box.prop(it, 'name')
            box.prop_search(it, 'bone', arm.data, 'bones')
            box.prop(it, 'shape')
            box.prop(it, 'radius_cm')
            box.prop(it, 'offset')
            if it.shape == 'capsule':
                box.prop(it, 'tail')
            box.prop(it, 'tags')
            box.prop(it, 'parameter')
            box.prop(it, 'receiver_type')
            if it.receiver_type == 'onenter':
                box.prop(it, 'min_velocity')


def export_contacts(arm, names, globals_, conversion, unit_scale):
    """Export senders and receivers matching AvatarContacts.java schema (cm in bone-local engine space)."""
    senders = []
    receivers = []

    def convert_pt(bone_name, local_pt):
        bone = arm.data.bones[bone_name]
        world = arm.matrix_world @ bone.matrix_local @ Vector(local_pt)
        return list(globals_[bone_name].inverted() @ (conversion @ world))

    for it in getattr(arm, 'anymodel_contact_senders', ()):
        if not it.enabled or len(senders) >= MAX_SENDERS:
            continue
        if it.bone not in globals_:
            raise ValueError('Contact sender bone missing: ' + str(it.bone))
        tags = _parse_tags(it.tags)
        if not tags:
            continue
        off = convert_pt(it.bone, it.offset)
        tail = convert_pt(it.bone, it.tail) if it.shape == 'capsule' else off
        rad = max(0.1, min(200.0, float(it.radius * unit_scale)))
        senders.append({'bone': names[it.bone], 'offset': off, 'tail': tail, 'radius': rad, 'tags': tags})

    for it in getattr(arm, 'anymodel_contact_receivers', ()):
        if not it.enabled or len(receivers) >= MAX_RECEIVERS:
            continue
        if it.bone not in globals_:
            raise ValueError('Contact receiver bone missing: ' + str(it.bone))
        tags = _parse_tags(it.tags)
        param = (it.parameter or '').strip()
        if not tags or not param:
            continue
        off = convert_pt(it.bone, it.offset)
        tail = convert_pt(it.bone, it.tail) if it.shape == 'capsule' else off
        rad = max(0.1, min(200.0, float(it.radius * unit_scale)))
        receivers.append({
            'bone': names[it.bone],
            'offset': off,
            'tail': tail,
            'radius': rad,
            'tags': tags,
            'parameter': param,
            'receiverType': it.receiver_type,
            'minVelocity': max(0.0, float(it.min_velocity)),
        })

    if not senders or not receivers:
        return None
    return {'senders': senders, 'receivers': receivers}


CLASSES = (
    ANYMODEL_PG_contact_sender,
    ANYMODEL_PG_contact_receiver,
    ANYMODEL_UL_contacts,
    ANYMODEL_OT_contact_edit,
    ANYMODEL_PT_contacts,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.anymodel_contact_senders = CollectionProperty(type=ANYMODEL_PG_contact_sender)
    bpy.types.Object.anymodel_contact_receivers = CollectionProperty(type=ANYMODEL_PG_contact_receiver)
    bpy.types.Object.anymodel_contact_sender_index = IntProperty(default=0, min=0)
    bpy.types.Object.anymodel_contact_receiver_index = IntProperty(default=0, min=0)


def unregister():
    for prop in (
        'anymodel_contact_senders',
        'anymodel_contact_receivers',
        'anymodel_contact_sender_index',
        'anymodel_contact_receiver_index',
    ):
        delattr(bpy.types.Object, prop)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

