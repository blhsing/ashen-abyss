"""Render a clay proof of the exported GLB in a single orthographic pass.
Optional argument after -- is the hero basename without .glb.
"""
import os
import sys
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from anim_ext_motion import (Rig, CLIPS, FPS, RELEASE, CONTACT, SIDES, F, Y, Z, v, norm,
                             audit, sample_export, planted, grip, turn, unit, STAFF_BUTT, STAFF_TOP)

BASE = r"Y:\game\assets\chars"
SHOTS = r"Y:\shots\anim"
COLS, CW, RH = 8, 2.40, 2.88
WIDTH = CW*COLS
PITCH = 13
BEAT = {**RELEASE,**CONTACT}
SPECIAL = {'TwoHand_Swing_A':[0,9,12,15,17,21,27,33],
           'TwoHand_Swing_B':[0,7,10,13,15,19,25,30],
           'LeftHand_Swing':[0,4,7,9,10,12,16,21],
           'Bow_Attack':[0,5,9,13,14,17,23,28],
           'Bow_Draw':[0,4,8,10,14,18,21,26],
           'Bow_Shoot':[0,2,3,5,7,11,16,23],
           'Staff2H_Cast':[0,6,10,13,14,17,23,32]}


def ink(name,rgb,lit=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree=m.node_tree
    tree.nodes.clear()
    out=tree.nodes.new('ShaderNodeOutputMaterial')
    shader=tree.nodes.new('ShaderNodeBsdfDiffuse' if lit else 'ShaderNodeEmission')
    shader.inputs['Color'].default_value=(*rgb,1)
    tree.links.new(shader.outputs[0],out.inputs['Surface'])
    return m


def place(data,mat):
    o=bpy.data.objects.new(data.name,data)
    atlas.collection.objects.link(o)
    o.matrix_world=mat
    return o


def label(msg,x,z,size,material):
    data=bpy.data.curves.new('caption','FONT')
    data.body=msg
    data.size=size
    data.materials.append(material)
    place(data,Matrix.Translation((x,-3,z)) @ Matrix.Rotation(math.pi/2,4,'X'))


class Lines:
    """Batch all grid lines and prop proxies in one mesh per cell."""
    def __init__(self):
        self.verts,self.faces,self.colors=[],[],[]

    def quad(self,points,color):
        j=len(self.verts)
        self.verts.extend(points)
        self.faces.append((j,j+1,j+2,j+3))
        self.colors.append(color)

    def rod(self,a,b,r,color):
        axis=unit(b-a)
        cross=unit(np.cross(axis,Y if abs(axis[1])<.9 else Z))*r
        offsets=[turn(axis,i*45)@cross for i in range(8)]
        for i,u in enumerate(offsets):
            w=offsets[i-1]
            self.quad((a+u,a+w,b+w,b+u),color)

    def finish(self):
        data=bpy.data.meshes.new('guides')
        data.from_pydata(self.verts,[],self.faces)
        for m in palette:
            data.materials.append(m)
        data.polygons.foreach_set('material_index',np.array(self.colors,dtype=np.int32))
        data.update()
        place(data,Matrix.Identity(4))


def guides(name,p,f,rot,org,scale):
    n,speed,d=CLIPS[name]
    batch=Lines()
    def world(pt):
        return org+scale*(rot@pt)
    def rod(a,b,r,c=3):
        batch.rod(world(a),world(b),scale*r,c)
    # Camera-aligned 25 cm grid. The metre marks travel at -velocity in-place.
    origin=rot@(-speed*f/FPS)
    extent=1.16
    tilt=turn(np.array([1.,0.,0.]),PITCH)
    offset=tilt.T@origin*scale
    def floor(x,y):
        return org+tilt@v(x,y,-.014)
    batch.quad([floor(x,y) for x,y in ((-extent,-.89),(extent,-.89),(extent,.98),(-extent,.98))],0)
    for i in range(-24,25):
        x,y=offset[:2]+i*.25*scale
        r,c=(.009,2) if i%4==0 else (.005,1)
        if abs(x)<extent:
            batch.rod(floor(x,-.89)+Z*.01,floor(x,.98)+Z*.01,r,c)
        if -.89<y<.98:
            batch.rod(floor(-extent,y)+Z*.01,floor(extent,y)+Z*.01,r,c)
    for s,k in SIDES:
        if planted(name,f,s):
            ankle,ball='foot_'+k,'ball_'+k
            h=p.p[ankle]+p.r[ankle]@p.g.r[ankle].T@v(0,.038,-p.g.p[ankle][2])
            pt=p.p[ball] if p.p[ball][2]<p.g.p[ball][2]+.00001 else h
            rod(pt-.087*Y,pt+.087*Y,.016,4 if s>0 else 5)
    def mount(s,staff=False):
        b='hand_l' if s>0 else 'hand_r'
        delta,basis=grip(s,staff)
        return p.p[b]+p.r[b]@delta,p.r[b]@basis
    if name.startswith('Bow'):
        a,r=mount(1)
        axis,front=r[:,2],r[:,0]
        for side in (-1,1):
            shoulder=a+side*.34*axis-.022*front
            tip=a+side*.675*axis-.135*front
            rod(a,shoulder,.019)
            rod(shoulder,tip,.012)
        # Rigid string as in the game. The cyan mark is the draw hand.
        rod(a-.675*axis-.135*front,a+.675*axis-.135*front,.005,6)
        b,_=mount(-1)
        rod(b-.035*Z,b+.035*Z,.025,4)
    elif name.startswith('Staff'):
        a,r=mount(-1,True)
        z=r[:,2]
        rod(a-STAFF_BUTT*z,a+(STAFF_TOP-.05)*z,.019)
        rod(a+(STAFF_TOP-.10)*z,a+STAFF_TOP*z,.051,4)
    elif name.startswith('TwoHand'):
        a,r=mount(-1)
        z,x=r[:,2],r[:,0]
        rod(a-.31*z,a+.12*z,.021)
        rod(a+.11*z-.143*x,a+.11*z+.143*x,.02)
        rod(a+.13*z,a+1.10*z,.033,6)
    elif name=='LeftHand_Swing':
        for s in (1,-1):
            a,r=mount(s)
            z,x=r[:,2],r[:,0]
            rod(a-.09*z,a+.08*z,.017)
            rod(a+.08*z-.09*x,a+.08*z+.09*x,.014)
            rod(a+.08*z,a+.73*z,.024,3 if s==1 else 2)
    batch.finish()


def mannequin(hero,rig):
    bpy.ops.import_scene.gltf(filepath=os.path.join(BASE,hero+'.glb'))
    arm,=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    arm.animation_data_clear()
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH' and
            not o.name.lower().startswith(('wpn_','placeholder')) and
            (o.parent==arm or any(m.type=='ARMATURE' and m.object==arm for m in o.modifiers))]
    assert meshes,'No skinned hero meshes'
    for pb in arm.pose.bones:
        b=pb.name
        pb.rotation_mode='QUATERNION'
        pb.matrix_basis=Matrix.Identity(4)
        m=arm.matrix_world@pb.bone.matrix_local
        assert norm(np.array(m.translation)-rig.p[b])<.0002 and norm(np.array(m.to_3x3())-rig.r[b])<.0003,b
    return arm,meshes


def snapshot(arm,meshes,p):
    for pb in arm.pose.bones:
        b=pb.name
        pb.rotation_quaternion=Matrix(p.local_delta(b).tolist()).to_quaternion()
        if b=='pelvis':
            pb.location=Vector((p.g.r[b].T@(p.p[b]-p.g.p[b])).tolist())
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    for b in ('foot_l','hand_r','Head'):
        pos=(arm.matrix_world@arm.pose.bones[b].matrix).translation
        assert norm(np.array(pos)-p.p[b])<.0004,(b,'pose mismatch')
    result=[]
    for mesh in meshes:
        ev=mesh.evaluated_get(dg)
        data=bpy.data.meshes.new_from_object(ev,depsgraph=dg)
        data.materials.clear()
        data.materials.append(clay)
        data.polygons.foreach_set('material_index',np.zeros(len(data.polygons),dtype=np.int32))
        result.append((data,ev.matrix_world.copy()))
    return result


def render(height):
    atlas.render.engine='CYCLES'
    atlas.cycles.device='CPU'
    atlas.cycles.samples=3
    atlas.cycles.max_bounces=0
    atlas.cycles.use_denoising=False
    atlas.view_settings.view_transform='Standard'
    atlas.world=bpy.data.worlds.new('night')
    atlas.world.color=(.017,.025,.046)
    cam=bpy.data.cameras.new('proof')
    cam.type='ORTHO'
    cam.ortho_scale=height
    atlas.camera=place(cam,Matrix.Translation((0,-12,-height/2)) @ Matrix.Rotation(math.pi/2,4,'X'))
    for ray,energy,rgb in [((.45,.69,-.71),3.1,(1,.92,.81)),
                           ((-.81,.32,-.24),1.65,(.61,.82,1)),
                           ((.1,-.92,-.5),2.6,(.65,.84,1))]:
        lamp=bpy.data.lights.new('softbox','SUN')
        lamp.energy=energy
        lamp.color=rgb
        lamp.use_shadow=False
        place(lamp,Vector(ray).to_track_quat('-Z','Y').to_matrix().to_4x4())
    atlas.render.resolution_x=round(WIDTH*120)
    atlas.render.resolution_y=round(height*120)
    atlas.render.resolution_percentage=100
    atlas.render.image_settings.file_format='JPEG'
    atlas.render.image_settings.color_mode='RGB'
    atlas.render.image_settings.quality=96
    atlas.render.filepath=os.path.join(SHOTS,'anim_ext.jpg')
    bpy.ops.render.render(scene=atlas.name,write_still=True)
    print('WROTE',atlas.render.filepath)


def main():
    global atlas,clay,palette
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    hero=args[0] if args else 'hero_hunter_f_base'
    os.makedirs(SHOTS,exist_ok=True)
    g=Rig(os.path.join(BASE,'anim_ext.glb'))
    report=audit(g,exported=True)
    with open(os.path.join(SHOTS,'anim_ext_slide.txt'),'w',encoding='utf8') as out:
        out.write('30 Hz | horizontal heel/ball velocity after adding world travel | rig metres\n')
        out.write('\n'.join(report)+'\n')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps=FPS
    arm,meshes=mannequin(hero,g)
    atlas=bpy.data.scenes.new('Contact Sheet')
    clay=ink('porcelain',(.66,.71,.76),True)
    palette=[ink(str(i),rgb) for i,rgb in enumerate([
        (.028,.044,.071),(.072,.108,.149),(.17,.25,.33),(.96,.52,.16),
        (.18,.9,.81),(.98,.32,.21),(.72,.83,.98)])]
    left=-WIDTH/2+.09
    label('ASHEN ABYSS     /     HERO MOTION      +      30 FPS',left,-.30,.242,palette[6])
    label('GRID   25 cm      /      METRE LINES     +     WORLD TRAVEL',-.5,-.28,.142,palette[6])
    label('L   SUPPORT',4.87,-.28,.132,palette[4])
    label('R   SUPPORT',6.38,-.28,.132,palette[5])
    label('STRIKE',8.0,-.28,.132,palette[3])
    row=0
    for name,(n,vel,d) in CLIPS.items():
        poses=list(sample_export(g,name))
        frames=SPECIAL.get(name,[round(n*i/COLS) for i in range(COLS)])
        views=[(0,'FRONT'),(90,'SIDE')] if d else [
            (-48 if name.startswith('Bow') else 29,'3/4')]
        scale=.86 if name.startswith(('Bow','Staff','TwoHand')) else 1.
        if name.startswith('Staff'):
            views=[(0,'FRONT'),(-90,'SIDE')]
            scale=1.
        if name=='Bow_Attack':
            views=[(-48,'3/4'),(-90,'SIDE')]
        if name in CONTACT:
            views=[(0,'FRONT'),(-44,'3/4')]
            scale=.707 if name.startswith('TwoHand') else .83
        for j,(yaw,title) in enumerate(views):
            top=-.46-(row+j)*RH
            label(name,left,top-.17,.19,palette[4])
            label(f'{title}     /     {n} f     /     {n/FPS:.3f} s     /     {norm(vel):.2f} m/s',
                  left+3.5,top-.164,.137,palette[6])
            if name.startswith('Staff'):
                label('1.78 m STAFF    /    1.18 m BELOW GRIP',left+12,top-.164,.136,palette[6])
            if name in BEAT:
                event='CONTACT' if name in CONTACT else 'RELEASE'
                label(f'{event}   f{BEAT[name]}     {BEAT[name]/FPS:.4f} s',
                      left+8,top-.164,.145,palette[3])
        for col,f in enumerate(frames):
            p=poses[f]
            baked=snapshot(arm,meshes,p)
            for j,(yaw,title) in enumerate(views):
                top=-.46-(row+j)*RH
                x=(col-3.5)*CW
                org=v(x,0,top-2.54)
                rot=turn(v(1,0,0),PITCH)@turn(Z,-yaw)
                xf=Matrix.Translation(org.tolist())@Matrix((scale*rot).tolist()).to_4x4()
                for data,base in baked:
                    place(data,xf@base)
                guides(name,p,f,rot,org,scale)
                label(f'{f:02d}',x-1.11,top-.42,.14,palette[3 if BEAT.get(name)==f else 2])
        row+=len(views)
        print('PROOF',row,name,flush=True)
    render(.50+row*RH)


if __name__=='__main__':
    main()
