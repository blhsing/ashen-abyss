"""Build only the extension actions. Invoke via run_blender.ps1, --python-exit-code 1."""
import os
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_ext_motion import Rig, CLIPS, FPS, frame, measure, audit, norm, sample_export, check_join

BASE = r"Y:\game\assets\chars"
SOURCE = os.path.join(BASE,'anim_lib.glb')
OUTPUT = os.path.join(BASE,'anim_ext.glb')


def source_armature(g):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.render.fps_base = FPS, 1.
    sc.frame_start = 0
    sc.frame_end = max(n for n,_,_ in CLIPS.values())
    bpy.ops.import_scene.gltf(filepath=SOURCE)
    arm, = [o for o in bpy.data.objects if o.type=='ARMATURE']
    arm.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a,do_unlink=True)
    # Retain the source's root-weighted placeholder triangle. A skin is needed
    # for Godot to recognize the skeleton even though this is a clip library.
    mesh, = [o for o in bpy.data.objects if o.type=='MESH' and o.parent==arm]
    assert len(mesh.data.vertices)==3
    for obj in list(bpy.data.objects):
        if obj not in (arm,mesh):
            bpy.data.objects.remove(obj,do_unlink=True)
    assert set(arm.data.bones.keys())==set(g.p)
    for pb in arm.pose.bones:
        pb.custom_shape = None
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
        m = arm.matrix_world @ pb.bone.matrix_local
        assert norm(np.array(m.translation)-g.p[pb.name])<.0001, pb.name
        assert norm(np.array(m.to_3x3())-g.r[pb.name])<.0002, (pb.name,'rest orientation')
    sc.frame_set(0)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    return arm


def animate(arm, g, name, count):
    action = bpy.data.actions.new(name)
    slot = action.slots.new(id_type='OBJECT',name=arm.name)
    ad = arm.animation_data_create()
    ad.action = action
    ad.action_slot = slot
    poses = [frame(g,name,i) for i in range(count+1)]
    measure(name,poses)
    for pb in arm.pose.bones:
        b = pb.name
        previous = None
        for i,p in enumerate(poses):
            q = Matrix(p.local_delta(b).tolist()).to_quaternion()
            if previous is not None and previous.dot(q)<0:
                q.negate()
            previous = q
            pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion',frame=i,group=b)
            if b=='pelvis':
                pb.location = Vector((g.r[b].T@(p.p[b]-g.p[b])).tolist())
                pb.keyframe_insert('location',frame=i,group=b)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'LINEAR'
    assert tuple(action.frame_range)==(0.,float(count)), name
    ad.action = None
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name,0,action)
    strip.name = name
    if strip.action_slot is None:
        strip.action_slot = slot
    track.mute = True


def main():
    source = Rig(SOURCE)
    source.prepare_hands()
    arm = source_armature(source)
    for name,(n,_,_) in CLIPS.items():
        animate(arm,source,name,n)
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(0)
    tmp = OUTPUT[:-4]+'.building.glb'
    done = bpy.ops.export_scene.gltf(
        filepath=tmp,export_format='GLB',export_animations=True,
        export_animation_mode='ACTIONS',export_nla_strips=True,export_force_sampling=True,
        export_frame_step=1,export_optimize_animation_size=False,
        export_anim_single_armature=True,export_reset_pose_bones=True,
        export_rest_position_armature=True,export_skins=True,export_def_bones=False,
        export_leaf_bone=False,export_yup=True,export_materials='NONE',
        export_cameras=False,export_lights=False)
    assert 'FINISHED' in done, done
    result = Rig(tmp)
    assert len(result.doc['skins'][0]['joints'])==65 and result.parent==source.parent
    for b in source.p:
        assert norm(source.p[b]-result.p[b])<.0001 and norm(source.r[b]-result.r[b])<.0002, b
    print('EXPORTED GLB / 30 Hz / contact velocities in world space')
    audit(result,exported=True)
    for name in CLIPS:
        for i,p in enumerate(sample_export(result,name)):
            check_join(p,frame(source,name,i),f'{name} f{i} exported vs authored')
    os.replace(tmp,OUTPUT)
    print('WROTE',OUTPUT,len(CLIPS),'actions',os.path.getsize(OUTPUT),'bytes')


if __name__=='__main__':
    main()
