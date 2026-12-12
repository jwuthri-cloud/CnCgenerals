"""Iraq Launcher Crew. Adapted from the supplied Iraq Patrol Soldier. Run with Blender 5.3.1 in background mode.
The mesh is built in metre-like tailoring coordinates, then fitted to game tiles.
Use -- --audit to inspect the delivered GLB in a separate factory-startup process.
"""
import bpy
import math
import sys
import json
import random
import struct
import tempfile
import subprocess
from mathutils.bvhtree import BVHTree
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion

HERE = Path(__file__).resolve().parent
GLB = HERE / "soldier.glb"
PREVIEW = HERE / "preview.png"
HEIGHT = 1.30
AZIMUTH = -44
REST_PITCH = 7.0
REST_YAW = 2.0
V = Vector
pi = math.pi
tau = math.tau
sin, cos = math.sin, math.cos
rng = random.Random(2041)
SCENE = bpy.context.scene


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for blocks in (bpy.data.actions, bpy.data.materials, bpy.data.meshes,
                   bpy.data.armatures, bpy.data.cameras, bpy.data.lights):
        for block in list(blocks):
            if block.users == 0:
                blocks.remove(block)


def glb_data():
    with open(GLB, 'rb') as f:
        f.seek(12)
        n, kind = struct.unpack('<II', f.read(8))
        return json.loads(f.read(n))


def audit():
    clear_scene()
    SCENE.render.fps = 24
    bpy.ops.import_scene.gltf(filepath=str(GLB), disable_bone_shape=True, import_pack_images=True)
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    rig.animation_data.action = bpy.data.actions['idle']
    for track in rig.animation_data.nla_tracks:
        track.mute = True
    scene.frame_set(int(rig.animation_data.action.frame_range[0]))
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    points = []
    count = 0
    for ob in scene.objects:
        print('Object', ob.name, 'parent', ob.parent.name if ob.parent else '(none)')
        if ob.type == 'MESH':
            e = ob.evaluated_get(deps)
            mesh = e.to_mesh()
            mesh.calc_loop_triangles()
            count += len(mesh.loop_triangles)
            points.extend(e.matrix_world @ v.co for v in mesh.vertices)
            e.to_mesh_clear()
    low, high = [[fn(p[i] for p in points) for i in range(3)] for fn in (min, max)]
    print('Triangles', count, 'idle bounds in Blender XYZ', low, high)
    print('Bones', len(rig.data.bones), list(rig.data.bones.keys()))
    mats = sorted({m.name for o in scene.objects if o.type=='MESH' for m in o.data.materials})
    print('Materials', mats)
    for a in bpy.data.actions:
        print('Action', a.name, list(a.frame_range))
    d = glb_data()
    assert 3000 <= count <= 6000
    assert abs(low[2]) < 1e-4 and abs(high[2]-HEIGHT) < 1e-4
    assert set(mats) == {'Uniform','Skin','Dark','Gear','TeamColor'}
    assert len(d['images']) == 1 and d['images'][0]['mimeType'] == 'image/jpeg'
    assert sorted(a['name'] for a in d['animations']) == ['fire','idle','walk']
    assert GLB.stat().st_size < 2000000
    assert len(d['textures'])==1 and len(d['skins'])==1
    assert len(d['meshes'])==1 and len(d['skins'][0]['joints'])==17
    assert bpy.data.objects['Soldier'].parent is None
    assert bpy.data.objects['Soldier'].matrix_world.translation.length<1e-6
    assert sum(d['accessors'][p['indices']]['count'] for p in d['meshes'][0]['primitives'])==3*count
    assert rig.parent.name=='Soldier' and bpy.data.objects['Launcher Crew'].parent==rig
    imported_tex=next(node.image for material in bpy.data.objects['Launcher Crew'].data.materials
                      for node in material.node_tree.nodes if node.type=='TEX_IMAGE')
    assert tuple(imported_tex.size)==(1024,1024)
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               and 'targets' not in p for mesh in d['meshes'] for p in mesh['primitives'])
    assert not any(n.get('camera') is not None for n in d['nodes'])
    assert 'KHR_lights_punctual' not in d.get('extensions',{})
    assert not any(b.constraints for b in rig.pose.bones)
    assert all(o.data.shape_keys is None for o in scene.objects if o.type=='MESH')
    assert set(o.name for o in scene.objects)=={'Soldier','Rig','Launcher Crew'}
    for mat in d['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert .69999<=pbr['roughnessFactor']<=.90001
        assert pbr['baseColorTexture']['index']==0
    assert set(bpy.data.actions.keys()) == {'idle','walk','fire'}
    buf = GLB.read_bytes()
    blen = struct.unpack_from('<I',buf,12)[0]
    data_offset = 28 + blen
    def floats(accessor):
        a = d['accessors'][accessor]
        bv = d['bufferViews'][a['bufferView']]
        size = {'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        pos = data_offset + bv.get('byteOffset',0) + a.get('byteOffset',0)
        return [struct.unpack_from('<'+'f'*size,buf,pos+i*bv.get('byteStride',size*4)) for i in range(a['count'])]
    bones = set(rig.data.bones.keys())
    periods={'idle':48,'walk':24,'fire':12}
    for a in d['animations']:
        period=periods[a['name']]
        assert tuple(bpy.data.actions[a['name']].frame_range)==(0,period)
        assert max(d['accessors'][sm['input']]['count'] for sm in a['samplers'])==period+1
        times = []
        for ch in a['channels']:
            assert d['nodes'][ch['target']['node']]['name'] in bones
            sm = a['samplers'][ch['sampler']]
            frames, values = floats(sm['input']), floats(sm['output'])
            times.append(frames[-1][0]-frames[0][0])
            if len(frames)>2:
                assert all(abs(t[0]-i/24)<1e-5 for i,t in enumerate(frames))
            diff=max(abs(x-y) for x,y in zip(values[0],values[-1]))
            assert diff < 1e-4 or (ch['target']['path']=='rotation' and max(abs(x+y) for x,y in zip(values[0],values[-1]))<1e-4)
        assert abs(max(times)-{'idle':2,'walk':1,'fire':.5}[a['name']])<1e-5
    # Count only the closest visible surface for each sample, using the preview angle.
    evaluated=next(o for o in scene.objects if o.type=='MESH').evaluated_get(deps)
    m=evaluated.to_mesh()
    points=[evaluated.matrix_world@v.co for v in m.vertices]
    tree=BVHTree.FromPolygons(points,[p.vertices[:] for p in m.polygons])
    direction=V((-cos(math.radians(50))*sin(math.radians(AZIMUTH)),
                 -cos(math.radians(50))*cos(math.radians(AZIMUTH)),sin(math.radians(50))))
    q=direction.to_track_quat('Z','Y');right=q@V((1,0,0));up=q@V((0,1,0))
    x0,x1=min(p.dot(right) for p in points),max(p.dot(right) for p in points)
    y0,y1=min(p.dot(up) for p in points),max(p.dot(up) for p in points)
    team=total=0
    head_group=evaluated.vertex_groups['head'].index
    cap_faces={f.index for f in m.polygons if any(g.group==head_group for g in m.vertices[f.vertices[0]].groups)}
    dark_crown_x=[]
    for j in range(360):
        for i in range(240):
            origin=right*(x0+(i+.5)*(x1-x0)/240)+up*(y0+(j+.5)*(y1-y0)/360)+direction*5
            hit,_,idx,_=tree.ray_cast(origin,-direction,10)
            if idx is not None:
                total+=1
                name=m.materials[m.polygons[idx].material_index].name
                team+=name=='TeamColor'
                if hit.z>high[2]-.055 and name=='Dark' and idx in cap_faces:
                    dark_crown_x.append(hit.dot(right))
                if hit.z>high[2]-.025:
                    assert name=='Dark', 'The crown has an exposed surface outside the beret.'
    print('TeamColor fraction of visible silhouette:',round(100*team/total,2),'%')
    assert .12 <= team/total <= .18

    # Check a full turn too. The near-side shoulder prop occludes the scarf
    # at some bearings, so keep the preview measurement and mean separate.
    def coverage(azimuth):
        el,az=math.radians(50),math.radians(azimuth)
        view=V((-cos(el)*sin(az),-cos(el)*cos(az),sin(el)))
        q=view.to_track_quat('Z','Y')
        ux=q@V((1,0,0))
        uy=q@V((0,1,0))
        left,right=min(p.dot(ux) for p in points),max(p.dot(ux) for p in points)
        bottom,top=min(p.dot(uy) for p in points),max(p.dot(uy) for p in points)
        visible=coloured=0
        for i in range(112):
            start=view*5+ux*(left+(right-left)*(i+.5)/112)
            for j in range(144):
                _,_,idx,_=tree.ray_cast(start+uy*(bottom+(top-bottom)*(j+.5)/144),-view,10)
                if idx is not None:
                    visible+=1
                    coloured+=m.materials[m.polygons[idx].material_index].name=='TeamColor'
        return coloured/visible
    cover=[coverage(a) for a in range(0,360,15)]
    mean=sum(cover)/len(cover)
    print(f'TeamColor over 24 views: mean {mean:.2%}, range {min(cover):.2%} to {max(cover):.2%}')
    assert .12<=min(cover) and max(cover)<=.18
    rest_axis=Quaternion((0,0,1),math.radians(REST_YAW)) @ (
        Quaternion((1,0,0),math.radians(REST_PITCH)) @ V((0,-1,0)))
    hand_group=evaluated.vertex_groups['hand.R'].index
    along_tube,body_x=[],[]
    for p,v in zip(points,m.vertices):
        if any(g.group==hand_group and g.weight>.99 for g in v.groups):
            along_tube.append(p.dot(rest_axis))
        else:
            body_x.append(p.x)
    tube_length=max(along_tube)-min(along_tube)
    width=max(body_x)-min(body_x)
    print(f'Body and kit width {width:.4f}, launcher length {tube_length:.4f}')
    assert .88 <= tube_length <= .92 and high[0]-low[0] <= .5
    evaluated.to_mesh_clear()
    team_material=next(v for v in d['materials'] if v['name']=='TeamColor')
    assert abs(team_material['pbrMetallicRoughness']['baseColorFactor'][0]-.323143)<.0001
    crown_pixels=(max(dark_crown_x)-min(dark_crown_x))*40/(y1-y0)
    print(f'Dark crown spans {crown_pixels:.1f} pixels at 40 pixels tall')
    # The launcher is part of the hand skin. Reconstruct its rest axis in
    # the re-imported rig to verify the actual exported poses and their recoil.
    def prop_direction(clip,frame):
        rig.animation_data.action=bpy.data.actions[clip]
        scene.frame_set(frame)
        pb=rig.pose.bones['hand.R']
        deform=rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
        return (deform.to_3x3() @ rest_axis).normalized()
    ready=prop_direction('idle',0)
    aim=prop_direction('fire',0)
    kick=prop_direction('fire',1)
    assert ready.y<0 and ready.z<-.05
    assert aim.dot(V((0,-1,0)))>.9999 and kick.z>aim.z+.03
    assert (prop_direction('fire',12)-aim).length<.0001
    # Check the skinned geometry through the entire animation after import.
    # The global minimum should remain on the ground through weight transfers.
    sole_error=0
    skin=bpy.data.objects['Launcher Crew']
    sleeves={skin.vertex_groups['upper_arm.'+s].index for s in ('L','R')}
    def group_name(poly):
        return skin.data.materials[poly.material_index].name
    scarf_tris=[p.vertices[:] for p in skin.data.polygons if group_name(p)=='TeamColor']
    sleeve_tris=[p.vertices[:] for p in skin.data.polygons if group_name(p)=='Uniform' and
                 any(group.group in sleeves for group in skin.data.vertices[p.vertices[0]].groups)]
    sleeve_hits=0
    for clip,end in periods.items():
        rig.animation_data.action=bpy.data.actions[clip]
        for frame in range(end+1):
            scene.frame_set(frame)
            posed=skin.evaluated_get(deps)
            xyz=[posed.matrix_world @ vert.co for vert in posed.data.vertices]
            foot_low=min(v.z for v in xyz)
            scarf_mesh=BVHTree.FromPolygons(xyz,scarf_tris,all_triangles=True)
            arms_mesh=BVHTree.FromPolygons(xyz,sleeve_tris,all_triangles=True)
            sleeve_hits+=len(scarf_mesh.overlap(arms_mesh))
            sole_error=max(abs(foot_low),sole_error)
    print('Scarf and sleeve triangle intersections',sleeve_hits)
    print('Maximum ground contact error',sole_error)
    assert sleeve_hits==0
    assert sole_error<.0001
    prop_direction('idle',0)
    print('Launcher direction, fire frame 0, Blender XYZ',tuple(round(v,5) for v in aim))
    size=GLB.stat().st_size
    def triples(xyz):
        return ', '.join(f'{(0 if abs(v)<1e-6 else v):.5f}' for v in xyz)
    bone_list=', '.join(f'`{bone.name}`' for bone in rig.data.bones)
    note=f'''# Iraq Launcher Crew

The Launcher Crew shares the Patrol Soldier’s beret, face, checked scarf, fatigues, boots and light rig. The sand-olive tube has a charcoal flare over the right shoulder. Two spares sit in a canvas carrier at the left hip. A compact carbine hangs diagonally down the back.

## Export measurements

| Property | Verified value |
| --- | --- |
| Geometry | {count:,} triangles in one skinned mesh |
| Standing height | {high[2]-low[2]:.5f} tiles, measured at frame 0 of `idle` |
| Bounding box, Blender XYZ | ({triples(low)}) to ({triples(high)}) tiles |
| Overall width | {high[0]-low[0]:.4f} tiles including all kit and both hands |
| Launcher length | {tube_length:.3f} tiles along its long axis |
| Facing | Blender −Y, exported as glTF +Z |
| GLB size | {size:,} bytes ({size/1024:.1f} KiB) |
| Colour atlas | One baked 1024 × 1024 JPEG, embedded and shared by all five materials through one UV set |
| Scarf coverage | {team/total:.1%} of the visible figure at 50° elevation and {abs(AZIMUTH)}° from the front |

## Rig and materials

`Soldier` (ground-level empty) → `Rig` (armature) → `Launcher Crew` (mesh). The launcher follows `hand.R`, the carbine follows `chest` and the carrier follows `hips`.

**{len(bones)} bones** — {bone_list}.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark` and `TeamColor`. The scarf uses a neutral #9A9A9A tint multiplied by the woven atlas colour. The beret and boots use `Dark`.

## Animation

| Clip on Rig | Cycle at 24 fps | Keyframe range | Motion |
| --- | ---: | --- | --- |
| `idle` | 48 frames / 2.0 s | 0–48 | Shoulder carry, breathing and weight shift |
| `walk` | 24 frames / 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames / 0.5 s | 0–12 | Level aim, recoil and return |

The closing sample repeats the opening pose. The file audit checks the time and both endpoints of every exported bone channel. The root stays fixed across all three clips. At every sampled frame the lowest sole is within 0.0001 tiles of the ground.

## Game-scale check

`preview.png` shows the first idle pose under a warm sun. At 100% image zoom the soldier is 60 pixels tall in the upper inset and 40 pixels tall in the lower inset. Both use the neutral grey scarf. The dark crown spans {crown_pixels:.1f} pixels at the smaller scale.

Across 24 equally spaced headings at 50° elevation the scarf averages {mean:.1%} of the visible silhouette. The range is {min(cover):.1%} to {max(cover):.1%}. The shoulder prop hides part of the scarf when viewed from the soldier’s right.

## Scope of verification

The build used the supplied Patrol Soldier as its base and set the height to the requested 1.30 tiles. The texture bake succeeded. A triangle intersection check found no scarf clipping through the sleeves at the sampled frames. The scale checks use Blender’s orthographic camera. The game runtime and the other armies’ models were unavailable for an in-engine comparison.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this directory. It bakes the atlas, exports the GLB, renders the preview, and launches a fresh Blender process to re-import the file and write these measurements. To repeat just the inspection, append `-- --audit`.
'''
    (HERE/'NOTES.md').write_text(note,encoding='utf-8')
    print('Fresh import passed.',flush=True)
    return count, low, high


if '--audit' in sys.argv:
    audit()
    sys.exit(0)

clear_scene()
SCENE.render.fps = 24
SCENE.unit_settings.system = 'NONE'

# Source swatches are evaluated on the assembled mesh and baked into one UV atlas.
# The second item is the final game material, independent of the tailoring pieces.
styles = {}
def sw(name, group, base, mode='plain'):
    styles[name] = (group, base, mode)

sw('field','Uniform','76593D','camo')
sw('suncloth','Uniform','826649','camo')
sw('felt','Dark','2E2620','felt')
sw('felt return','Dark','251F1B','felt')
sw('boot tongue','Dark','514336','boot')
sw('beret binding','Dark','231F1D','web')
sw('patched twill','Uniform','896C4C','reinforced')
sw('knees','Uniform','584734','reinforced')
sw('seam','Uniform','4F402E','web')
sw('hems','Uniform','80664A','web')
sw('canvas','Gear','5A4A34','canvas')
sw('shadow canvas','Gear','493B2D','canvas')
sw('pouch','Gear','65543D','pouch')
sw('binding','Gear','847151','web')
sw('webbing','Gear','5B503C','web')
sw('olive','Gear','555347','plain')
sw('sandal','Dark','483A30','boot')
sw('rubber','Dark','342F29','plain')
sw('boot welt','Dark','655440','web')
sw('lace','Dark','4E4132','web')
sw('gloves','Dark','4C463B','canvas')
sw('knuckles','Dark','655B49','canvas')
sw('graphite','Dark','2E2F2C','metal')
sw('edge','Dark','454640','metal')
sw('polymer','Dark','393934','plain')
sw('slots','Dark','242824','plain')
sw('brass','Gear','746A53','metal')
sw('olive paint','Dark','7D7253','enamel')
sw('worn trim','Dark','958769','enamel')
sw('dark olive','Dark','5C553F','enamel')
sw('charcoal','Dark','33332D','metal')
sw('bore shade','Dark','161817')
sw('recess','Dark','242523','plain')
sw('satchel','Gear','493424','duck')
sw('gusset','Gear','392B23','duck')
sw('bag hem','Gear','725637','web')
sw('bag strap','Gear','614831','duck')
sw('cap','Gear','5C5A42','enamel')
sw('face','Skin','A47A5E','face')
sw('skin','Skin','AC8165','skin')
sw('lip','Skin','966C5B','skin')
sw('hair','Dark','473F35','plain')
sw('lash','Skin','5C493C')
sw('eye','Skin','948273')
sw('linen','TeamColor','F5F1E9','check')
sw('scarf hem','TeamColor','BFB9B1','check')
sw('tassel','TeamColor','C8C1B4','web')

verts, faces, face_styles, weights, tailored_uv, smooth = [], [], [], [], [], []
def vertex(p, bone):
    verts.append(V(p))
    weights.append(bone if isinstance(bone,dict) else {bone:1.})
    return len(verts)-1

def face(ids, mat, uvs, soft=False):
    faces.append(tuple(ids))
    face_styles.append(mat)
    tailored_uv.append(uvs)
    smooth.append(soft)


def loft(rings, mat, bone, soft=True, caps=True, row_mats=None, ring_weights=None):
    """Closed-section tailored surface. The seam starts at the back of the piece."""
    n = len(rings[0])
    vv = [[vertex(p, ring_weights[j] if ring_weights else bone) for p in r] for j,r in enumerate(rings)]
    us = [0.]
    for i in range(n):
        us.append(us[-1]+sum((V(r[(i+1)%n])-V(r[i])).length for r in rings)/len(rings))
    vs = [0.]
    for a,b in zip(rings,rings[1:]):
        vs.append(vs[-1]+sum((V(p)-V(q)).length for p,q in zip(a,b))/n)
    for j in range(len(rings)-1):
        for i in range(n):
            k=(i+1)%n
            face((vv[j][i],vv[j][k],vv[j+1][k],vv[j+1][i]),row_mats[j] if row_mats else mat,
                 [(us[i],vs[j]),(us[i+1],vs[j]),(us[i+1],vs[j+1]),(us[i],vs[j+1])],soft)
    if caps:
        for j in (0,len(rings)-1):
            order = list(reversed(range(n))) if j==0 else list(range(n))
            a = V(rings[j][1])-V(rings[j][0])
            normal=a.cross(V(rings[j][n//2])-V(rings[j][0])).normalized()
            a.normalize()
            b=normal.cross(a)
            face([vv[j][k] for k in order], mat, [(V(rings[j][k]).dot(a),V(rings[j][k]).dot(b)) for k in order])
    return vv


def sp(x,p):
    return math.copysign(abs(x)**p,x)

def oval(cx,cy,z,rx,ry,n=12,p=1.0,warp=None):
    r=[]
    for i in range(n):
        a=pi/2+tau*i/n
        x,y=rx*sp(cos(a),p),ry*sp(sin(a),p)
        off=V(warp(a) if warp else (0,0,0))
        r.append(V((cx+x,cy+y,z))+off)
    return r

def garment(profile, n, mat, bone, p=.85, soft=True, rw=None, rm=None):
    return loft([oval(*r,n,p) for r in profile],mat,bone,soft,ring_weights=rw,row_mats=rm)

def basis(direction):
    z = V(direction).normalized()
    a = V((1,0,0)) if abs(z.x)<.91 else V((0,1,0))
    x=(a-z*a.dot(z)).normalized()
    return x,z.cross(x).normalized(),z

def section(p,q,profile,n,mat,bone,soft=True,power=1,rm=None):
    p,q=V(p),V(q)
    x,y,z=basis(q-p)
    rings=[]
    for f,rx,ry in profile:
        c=p.lerp(q,f)
        rings.append([c+x*(rx*sp(cos(tau*i/n),power))+y*(ry*sp(sin(tau*i/n),power)) for i in range(n)])
    return loft(rings,mat,bone,soft,row_mats=rm)

def cord(a,b,r,mat,bone,n=6,r2=None):
    section(a,b,[(0,r,r),(1,r2 or r,r2 or r)],n,mat,bone)

def peb(center,r,mat,bone,n=10,bands=4):
    cx,cy,cz=center
    rx,ry,rz=r
    profile=[]
    for j in range(bands+1):
        a=-pi/2+.14+(pi-.28)*j/bands
        profile.append((cx,cy,cz+rz*sin(a),rx*cos(a),ry*cos(a)))
    garment(profile,n,mat,bone,1)

def rect_loop(w,d,b):
    x,y=w/2,d/2
    if min(w,d)<.012:
        return [(x,y),(-x,y),(-x,-y),(x,-y)]
    b=min(x*.82,y*.82,b)
    return [(x-b,y),(-x+b,y),(-x,y-b),(-x,-y+b),(-x+b,-y),(x-b,-y),(x,-y+b),(x,y-b)]

def case(c,size,mat,bone,b=.008,rot=None,bevel=False,soft=False):
    c=V(c)
    w,d,h=size
    ring=[]
    for z,sc in ([(-h/2,.91),(-h/2+min(b,h*.2),1),(h/2-min(b,h*.2),1),(h/2,.91)] if bevel else [(-h/2,1),(h/2,1)]):
        ring.append([c+(rot@V((sc*x,sc*y,z)) if rot else V((sc*x,sc*y,z))) for x,y in rect_loop(w,d,b)])
    loft(ring,mat,bone,soft)

def ribbon(points,width,mat,bone,orient=(1,0,0),soft=True,widths=None):
    pts=[V(p) for p in points]
    rows=[]
    u=V(orient).normalized()
    distance=0.
    for j,p in enumerate(pts):
        w=widths[j] if widths else width
        if j: distance+=(p-pts[j-1]).length
        rows.append(([vertex(p-u*w/2,bone),vertex(p+u*w/2,bone)],distance))
    for (a,y),(b,z) in zip(rows,rows[1:]):
        face([a[0],a[1],b[1],b[0]],mat,[(0,y),(width,y),(width,z),(0,z)],soft)

# Skeleton control points in the shoulder carry pose.
hips=V((0,.014,.905))
spine=V((0,.008,1.065))
chest=V((0,0,1.236))
neck=V((0,-.008,1.487))
head=V((0,-.022,1.551))
sides=[('R',-1),('L',1)]
shoulder={s:V((k*.174,.004,1.429)) for s,k in sides}
hip={s:V((k*.082,.015,.91)) for s,k in sides}
ankle={'R':V((-.108,.042,.121)),'L':V((.108,-.050,.121))}
def solve(a,b,pole,upper,lower):
    d=(b-a).normalized()
    distance=min(max((b-a).length,.001),upper+lower-.00001)
    t=(upper**2-lower**2+distance**2)/(2*distance)
    v=V(pole)-d*d.dot(V(pole))
    return a+d*t+v.normalized()*math.sqrt(max(0,upper**2-t*t))

def prop_quat(yaw,pitch):
    return Quaternion((0,0,1),math.radians(yaw)) @ Quaternion((1,0,0),math.radians(pitch))
rest_gun=prop_quat(REST_YAW,REST_PITCH)
shoulder_ref=V((-.178,-.008,1.565))
grip_offset=V((0,-.205,-.149))
support_from_grip=V((.008,-.196,-.006))
palm={'R':shoulder_ref+rest_gun@grip_offset}
palm['L']=palm['R']+rest_gun@support_from_grip
wrist_local={'R':V((-.038,.033,-.036)),'L':V((.050,.028,-.032))}
wrist={s:palm[s]+rest_gun@wrist_local[s] for s,k in sides}
arm_pole={'R':V((-.25,.24,-1)),'L':V((1.31,-.48,-1))}
elbow={s:solve(shoulder[s],wrist[s],arm_pole[s],.285,.253) for s,k in sides}
knee={s:solve(hip[s],ankle[s],(k*.06,-1,0),.422,.404) for s,k in sides}
bones={}
def joint(name,a,b,parent=None):
    bones[name]=(V(a),V(b),parent)
joint('hips',hips,spine)
joint('spine',spine,chest,'hips')
joint('chest',chest,neck,'spine')
joint('neck',neck,head,'chest')
joint('head',head,(0,-.022,1.81),'neck')
for s,k in sides:
    joint('upper_arm.'+s,shoulder[s],elbow[s],'chest')
    joint('forearm.'+s,elbow[s],wrist[s],'upper_arm.'+s)
    joint('hand.'+s,wrist[s],palm[s]+rest_gun@V((0,-.045,.017)),'forearm.'+s)
    joint('thigh.'+s,hip[s],knee[s],'hips')
    joint('shin.'+s,knee[s],ankle[s],'thigh.'+s)
    joint('foot.'+s,ankle[s],ankle[s]+V((0,-.14,-.071)),'shin.'+s)

# Fatigues. Profile shifts make the fabric bunch, particularly over the boot tops.
for s,k in sides:
    h,kn,an=hip[s],knee[s],ankle[s]
    thigh,shin,foot='thigh.'+s,'shin.'+s,'foot.'+s
    def leg_at(z):
        a,b=(an,kn) if z<kn.z else (kn,h)
        return a.lerp(b,(z-a.z)/(b.z-a.z))
    cut=[(.157,.062,.061,.0),(.179,.071,.072,.005),(.208,.069,.066,-.001),(.227,.081,.076,.002),
         (.245,.067,.064,.003),(.281,.080,.080,.005),(.353,.074,.075,.009),
         (.433,.061,.063,.005),(.467,.070,.074,-.005),(.498,.073,.083,-.012),
         (.521,.070,.079,-.004),(.573,.079,.082,.003),(.665,.086,.089,.006),
         (.78,.094,.096,.0),(.85,.098,.104,.002),(.933,.089,.099,0)]
    rings=[]
    rw=[]
    for j,(z,rx,ry,dy) in enumerate(cut):
        c=leg_at(z)
        def rumple(a):
            v=.004*sin(3*a+j*.85)+.002*sin(5*a-j*.3)
            return (v*cos(a),v*sin(a),(.006 if .18<z<.53 else .003)*cos(2*a+.8*j))
        rings.append(oval(c.x,c.y+dy,z,rx*.85,ry*.90,12,.83,rumple))
        f=max(0,min(1,(z-kn.z+.062)/.13))
        rw.append({shin:1-f,thigh:f})
    loft(rings,'field',thigh,ring_weights=rw)
    # Reinforced knee panel, laid onto the curved front of the trousers.
    rows=[]
    for zz,extent in [(.427,1.19),(.446,1.72),(.476,1.83),(.511,1.80),(.541,1.64),(.556,1.27)]:
        j=next(j for j in range(len(cut)-1) if cut[j][0]<=zz<=cut[j+1][0])
        t=(zz-cut[j][0])/(cut[j+1][0]-cut[j][0])
        def cloth_point(u):
            index=6+extent*u
            i=int(index)
            r1=rings[j][i].lerp(rings[j][i+1],index-i)
            r2=rings[j+1][i].lerp(rings[j+1][i+1],index-i)
            return r1.lerp(r2,t)+V((u*.0028,-.0035,0))
        rows.append([cloth_point(u) for u in (-1,-.55,0,.55,1)])
    def patch(rows,mat,bone):
        ids=[[vertex(p,bone[j] if isinstance(bone,list) else bone) for p in row] for j,row in enumerate(rows)]
        for j in range(len(rows)-1):
            for i in range(len(rows[0])-1):
                face([ids[j][i],ids[j][i+1],ids[j+1][i+1],ids[j+1][i]],mat,[(u*.027,v*.026) for u,v in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))],True)
    panel_weights=[]
    for row in rows:
        f=max(0,min(1,(row[2].z-kn.z+.062)/.13))
        panel_weights.append({shin:1-f,thigh:f})
    patch(rows,'patched twill',panel_weights)
    for j in [1,len(rows)-2]:
        ribbon([v+V((0,-.0006,.0002)) for v in rows[j]],.0023,'hems',panel_weights[j],(0,0,1))
    # Bellows thigh pocket and stitched flap on each outseam.
    c=leg_at(.716)
    case((c.x+k*.069,c.y,.708),(.033,.113,.128),'suncloth',thigh,.014,bevel=True,soft=True)
    case((c.x+k*.084,c.y-.001,.758),(.015,.120,.038),'hems',thigh,.008,soft=True)
    # Sculpted leather boot, outsole with an arched waist, foxing, tongue and laces.
    boot_first=len(verts)
    X,Y=an.x,an.y
    # The boot maker's last is sampled along its length. The tongue, eyelet
    # quarters, laces, and toe stitching all share the exact same surface.
    last=[(-.173,.018,.058),(-.164,.044,.074),(-.145,.058,.086),(-.121,.062,.093),
          (-.098,.063,.102),(-.077,.059,.115),(-.060,.055,.133),(-.049,.053,.158),
          (-.039,.050,.191),(-.014,.048,.213),(.025,.049,.214),(.050,.047,.199),
          (.063,.039,.172),(.068,.027,.118)]
    cross=[(-1,0),(-1,.31),(-.86,.72),(-.57,.92),(0,1),(.57,.92),(.86,.72),(1,.31),(1,0)]
    outline=[(w,y) for y,w,z in last]+[(-w,y) for y,w,z in reversed(last)]
    rr=[]
    for zz,enlarge in [(0,1.0),(.009,1.022),(.027,1.023),(.033,.995)]:
        rr.append([V((X+x*enlarge,Y+y,zz+(.008 if -.028<y<.032 and zz<.01 else 0))) for x,y in outline])
    loft(rr,'rubber',foot,False,row_mats=['rubber','rubber','boot welt'])
    rows=[[V((X+u*w,Y+y,.032+v*(top-.032))) for u,v in cross] for y,w,top in last]
    loft(rows,'sandal',foot,True)
    def boot_surface(y,x):
        for i,((y1,w1,z1),(y2,w2,z2)) in enumerate(zip(last,last[1:])):
            if y1-1e-5<=y<=y2+1e-5:break
        t=(y-y1)/(y2-y1)
        w=w1+(w2-w1)*t;h=z1+(z2-z1)*t
        frac=abs(x)/w
        edge=[(0,1),(.57,.92),(.86,.72),(1,.31)]
        for (a,zlo),(b,zhi) in zip(edge,edge[1:]):
            if a<=frac<=b:break
        vv=zlo+(zhi-zlo)*(frac-a)/(b-a)
        return V((X+x,Y+y,.034+vv*(h-.032)))
    tongue=[]
    for ya,ww in [(-.132,.028),(-.118,.033),(-.082,.027),(-.061,.022),(-.046,.021)]:
        tongue.append([boot_surface(ya,ww*t0)+V((0,0,.001)) for t0 in [-1,-.45,0,.45,1]])
    patch(tongue,'boot tongue',foot)
    for sign in [-1,1]:
        edge=[]
        for yy,xx in [(-.139,.044),(-.118,.038),(-.095,.035),(-.075,.031),(-.060,.027),(-.049,.024)]:
            edge.append([boot_surface(yy,sign*(xx+d)) for d in [-.005,.004,.011]])
        patch(edge,'boot welt',foot)
    for j in range(4):
        ya,yb=[(-.123,-.104),(-.104,-.087),(-.087,-.072),(-.072,-.059)][j]
        wide=.037-j*.003
        for sign in [-1,1]:
            a=boot_surface(ya,sign*wide)+V((0,0,.003))
            b=boot_surface(yb,-sign*(wide-.003))+V((0,0,.003))
            m=boot_surface((ya+yb)*.5,0)+V((0,0,.004+(.0015 if sign>0 else 0)))
            ribbon([a,m,b],.0053,'lace',foot,(0,1,.4))
    toe=[boot_surface(-.139-.009*(1-t0*t0),t0*.051) for t0 in [-1,-.74,-.48,0,.48,.74,1]]
    ribbon(toe,.004,'boot welt',foot,(0,1,0))
    for sign in [-1,1]:
        ribbon([(X+sign*.061,Y-.119,.056),(X+sign*.063,Y-.098,.058),
                (X+sign*.055,Y-.06,.070),(X+sign*.050,Y-.039,.086),(X+sign*.049,Y+.025,.098)],
               .0045,'boot welt',foot,(0,0,1))

    for i in range(boot_first,len(verts)):
        verts[i].x=X+.93*(verts[i].x-X)

# Shirt, waist and open-sided webbing. No plate-shaped torso pieces.
shirt_begin=len(faces)
garment([(0,.012,.859,.166,.102),(0,.014,.889,.183,.112),(0,.014,.953,.170,.102),
         (0,.009,1.012,.155,.097),(0,.002,1.052,.150,.092),(0,.002,1.108,.160,.100),
         (0,-.005,1.19,.163,.110),(0,0,1.286,.176,.119),(0,.001,1.37,.184,.113),
         (0,.007,1.416,.185,.096),(0,.002,1.459,.153,.082),(0,-.006,1.492,.092,.075)],
        16,'field','chest',.79,rw=['hips','hips','hips','hips','spine','spine',{'spine':.6,'chest':.4},'chest','chest','chest','chest','chest'])
shirt=BVHTree.FromPolygons(verts,faces[shirt_begin:])
def strap_point(x,y,z,offset=.0035):
    sign=1 if y>0 else -1
    hit,_,_,_=shirt.ray_cast(V((x,sign*.3,z)),V((0,-sign,0)),.3)
    if hit is not None:
        return V((x,hit.y+sign*offset,z))
    return V((x,y,z))
# Continuous seat and fly join the two trouser legs under the bloused shirt.
garment([(0,.013,.818,.075,.071),(0,.016,.838,.136,.091),(0,.016,.886,.176,.108),
         (0,.016,.941,.158,.098)],14,'field','hips',.83)
garment([(0,.006,1.013,.158,.101),(0,.006,1.056,.155,.10)],14,'shadow canvas','spine',.78)
case((0,-.100,1.035),(.058,.012,.032),'brass','spine',.004)
case((0,-.109,1.035),(.038,.006,.018),'olive','spine',.003)
for s,k in sides:
    up,fore,hand='upper_arm.'+s,'forearm.'+s,'hand.'+s
    a,e,w=shoulder[s],elbow[s],wrist[s]
    sleeve_first=len(verts)
    section(a,e,[(0,.060,.075),(.12,.089,.083),(.28,.085,.080),(.50,.076,.071),(.65,.077,.073),
                  (.73,.065,.062),(.79,.073,.069),(.84,.070,.064)],12,'field',up)
    section(a,e,[(.74,.073,.072),(.77,.078,.075),(.83,.075,.073),(.88,.076,.071),(.92,.069,.067)],12,
            'suncloth',up,rm=['hems','suncloth','hems','suncloth'])
    # Double-stitched sleeve pocket conforms to the outer arm instead of floating.
    bx,by,bz=basis(e-a)
    panel=[]
    for f,ww in [(.23,.030),(.30,.042),(.52,.040),(.56,.028)]:
        ctr=a.lerp(e,f)
        row=[]
        for t0 in [-1,0,1]:
            da=t0*.54
            row.append(ctr+bx*(k*(.087-(f-.23)*.029)*cos(da))+by*(ww*t0))
        panel.append(row)
    patch(panel,'suncloth',up)
    # Take in the sleeves around the same armature centre line.
    for i in range(sleeve_first,len(verts)):
        center=a+bz*(verts[i]-a).dot(bz)
        t=(center-a).length/.285
        sleeve_fit=.81+.08*min(1,t/.65)
        verts[i]=center+(verts[i]-center)*sleeve_fit
    # Continuous wrist seam. The sleeve hides the upper termination at the elbow.
    fore_start=e.lerp(a,.14)
    bx,by,axis=basis(w-e)
    armrings=[]
    for f,rx,ry in [(-.12,.055,.057),(0,.061,.057),(.19,.063,.059),
                    (.39,.059,.054),(.63,.047,.043),(.805,.0355,.034),(.845,.034,.032)]:
        center=fore_start if f<0 else e.lerp(w,f)
        armrings.append([center+bx*(rx*cos(tau*i/12))+by*(ry*sin(tau*i/12)) for i in range(12)])
    loft(armrings,'skin',fore)
    section(e,w,[(.807,.0368,.0358),(.825,.0385,.0375),(.855,.0385,.0375),
                 (.885,.037,.036),(1.045,.034,.033)],12,'gloves',fore,rm=['lace','lace','gloves','gloves'])
    # The gloves are mirror cuts, with overlapping padded fingers and a worn cuff.
    def hp(x,y,z):
        return palm[s]+rest_gun@V((x*k,y,z))
    section(w,hp(.026,-.010,.014),[(0,.032,.033),(.49,.035,.034),(1,.029,.026)],9,'gloves',hand)
    for j in range(4):
        z=-.028+j*.018
        start,end=hp(.037,-.008,z),hp(-.014,-.029,z+.004)
        section(start,end,[(0,.009,.011),(.46,.010,.012),(1,.008,.010)],7,'knuckles',hand)
    cord(hp(.017,.024,.017),hp(-.020,-.006,.032),.014,'knuckles',hand,8,.011)
    # The open harness crosses on the back and joins the lower rig band.
    # Seat each edge on the slim shirt so the straps lie flat under the cape.
    path=[(k*.134,-.116,1.166),(k*.149,-.112,1.255),(k*.143,-.117,1.346),
          (k*.141,-.089,1.414),(k*.142,-.042,1.457),(k*.141,.021,1.461),
          (k*.130,.081,1.418),(k*.090,.103,1.355),(k*.034,.115,1.295),
          (-k*.030,.113,1.233),(-k*.103,.100,1.153)]
    strap=[]
    for x,y,z in path:
        strand=.006 if s=='L' and y>0 else .003
        strap.append([strap_point(x+u,y,z,strand) if z<1.447 else V((x+u,y,z))
                      for u in (-.018,0,.018)])
    patch(strap,'webbing','chest')
    x,y,z=k*.143,-.12,1.326
    tangent=strap_point(x+.015,y,z)-strap_point(x-.015,y,z)
    buckle_rot=Matrix.Rotation(math.atan2(tangent.y,tangent.x),3,'Z')
    anchor=strap_point(x,y,z)
    case(anchor+buckle_rot@V((0,-.004,0)),(.044,.010,.032),'olive','chest',.005,buckle_rot)
    case(anchor+buckle_rot@V((0,-.010,0)),(.029,.005,.013),'binding','chest',.002,buckle_rot)
# Slim chest rig with three independent canvas cells and tucked pull tabs.
underbust=[]
for z in (1.133,1.169):
    band=[]
    for i in range(24):
        a=pi/2+tau*i/24
        radial=V((cos(a),sin(a),0))
        hit,_,_,_=shirt.ray_cast(V((0,0,z))+radial*.32,-radial,.32)
        band.append(hit+.004*radial)
    underbust.append(band)
loft(underbust,'webbing','chest',True,False)
for j,x in enumerate([-.091,0,.091]):
    yaw=x*2.6
    rot=Matrix.Rotation(yaw,3,'Z')
    c=V((x,-.131+abs(x)*.11,1.217))
    def pocket(off,size,sty,b=.007,bev=False):
        case(c+rot@V(off),size,sty,'chest',b,rot,bev,True)
    pocket((0,0,0),(.086,.052,.151),'pouch',.007,True)
    pocket((0,-.023,.048),(.087,.026,.051),'canvas',.007,True)
    pocket((0,-.032,-.002),(.021,.009,.063),'webbing',.003)
    pocket((0,-.039,.015),(.025,.006,.016),'olive',.003)
    pocket((0,-.039,-.024),(.015,.007,.030),'binding',.002)
# The left hip satchel is assembled after the scarf drape.

# Neck and uncovered face. Facial cross-sections taper to the chin and open at the temples.
garment([(0,-.010,1.450,.062,.062),(0,-.012,1.498,.060,.060),(0,-.016,1.578,.050,.057),
         (0,-.022,1.612,.055,.060)],12,'skin','neck')
# Closely spaced profiles around the eyelids, nose and chin hold the facial
# planes during reduction. The nose is continuous with the cheek surface.
face_profile=[
    (1.535,.034,.057,-.047),(1.545,.051,.068,-.039),(1.556,.058,.075,-.035),
    (1.568,.068,.079,-.030),(1.580,.074,.081,-.028),(1.591,.078,.084,-.025),
    (1.603,.080,.086,-.023),(1.609,.081,.087,-.023),(1.615,.082,.091,-.021),
    (1.621,.084,.092,-.021),(1.628,.086,.092,-.020),(1.639,.087,.094,-.020),
    (1.650,.087,.091,-.022),(1.658,.087,.091,-.021),(1.671,.087,.094,-.022),
    (1.687,.087,.092,-.021),(1.706,.085,.089,-.019),(1.728,.073,.079,-.015),
    (1.744,.050,.061,-.015),(1.749,.026,.037,-.016)]
def facial_section(z):
    for (z0,*lo),(z1,*hi) in zip(face_profile,face_profile[1:]):
        if z0<=z<=z1:
            t=(z-z0)/(z1-z0)
            return [a+t*(b-a) for a,b in zip(lo,hi)]
    return face_profile[-1][1:]
def facial_depth(x,z):
    rx,ry,cy=facial_section(z)
    fraction=min(1,abs(x)/rx)
    front=max(0,1-fraction**(2/.91))**(.91/2)
    def hill(x0,z0,wx,wz):
        return math.exp(-((abs(x)-x0)/wx)**2-((z-z0)/wz)**2)
    malar=.009*hill(.047,1.636,.025,.020)
    brow=.006*hill(.034,1.671,.020,.008)
    socket=-.008*hill(.034,1.654,.022,.009)
    nose=(.016*hill(0,1.620,.015,.012)+.012*hill(0,1.637,.011,.026)
          +.008*hill(.014,1.616,.008,.006))
    chin=.006*hill(0,1.560,.032,.016)
    return cy-front*(ry+malar+brow+socket+nose+chin)
headrings=[]
for z,rx,ry,cy in face_profile:
    ring=[]
    for i in range(44):
        a=pi/2+tau*i/44
        x=rx*sp(cos(a),.91)
        front=max(0,-sin(a))
        y=facial_depth(x,z) if sin(a)<0 else cy+ry*sp(sin(a),.91)
        ring.append(V((x,y,z+max(0,(1.59-z)/.055)*.019*(1-front))))
    headrings.append(ring)
loft(headrings,'face','head')
def on_face(x,z,offset=.0015):
    return (x,facial_depth(x,z)-offset,z)
for s,k in sides:
    peb((k*.083,-.006,1.627),(.014,.019,.029),'skin','head',9,4)
    peb((k*.093,-.009,1.627),(.004,.010,.015),'lip','head',8,3)
    # Narrow almond-shaped lids follow the socket under a low, relaxed brow.
    xs=[k*f for f in (.014,.024,.035,.046,.054)]
    eye_z=[1.653,1.6545,1.6552,1.655,1.654]
    opening=[.0003,.0018,.0027,.0018,.0003]
    eye_top=[on_face(x,z+d,.0022) for x,z,d in zip(xs,eye_z,opening)]
    eye_bottom=[on_face(x,z-d,.0022) for x,z,d in zip(xs,eye_z,opening)]
    patch([eye_bottom,eye_top],'eye','head')
    ribbon(eye_top,.0015,'lash','head',(0,0,1))
    ribbon([on_face(k*x,z,.003) for x,z in [( .031,1.655),(.035,1.655),(.0385,1.655)]],
           .0043,'lash','head',(0,0,1),widths=[.0028,.0054,.0026])
    ribbon([on_face(k*x,z,.0019) for x,z in [(.013,1.669),(.025,1.673),
            (.038,1.674),(.050,1.671),(.058,1.668)]],.004,'hair','head',(0,0,1),
           widths=[.003,.006,.005,.0035,.001])
    ribbon([on_face(k*x,z,.002) for x,z in [(.007,1.6135),(.012,1.6143),(.016,1.614)]],
           .0016,'lip','head',(0,0,1))
lipline=[(-.025,1.589),(-.014,1.5895),(-.005,1.591),(0,1.590),(.005,1.591),
         (.014,1.5895),(.025,1.589)]
ribbon([on_face(x,z) for x,z in lipline],.003,'lip','head',(0,0,1),
       widths=[.0009,.004,.004,.0032,.004,.004,.0009])
ribbon([on_face(x,z-.0017,.0022) for x,z in lipline],.001,'lash','head',(0,0,1))
# Hairline behind the ears and under the hat.
rings=[]
for j in range(3):
    r=[]
    for i in range(18):
        a=pi/2+tau*i/18
        front=max(0,-sin(a))
        z=(1.615+.096*front+.018*abs(cos(a))) if j==0 else (1.703 if j==1 else 1.730)
        r.append(V(((.088 if j!=2 else .065)*cos(a),-.012+(.092 if j!=2 else .070)*sin(a),z)))
    rings.append(r)
loft(rings,'hair','head')

# Drape the shemagh over the shoulders and upper back. Cast against just the
# jacket and upper sleeves to keep the cloth outside the moving shoulder caps.
upper_cloth=[f for f,style in zip(faces,face_styles)
             if styles[style][0] in {'Uniform','Gear'} and max(verts[i].z for i in f)>1.19]
# The left sleeve lies nearly horizontal, so drape that portion from above.
jacket=BVHTree.FromPolygons(verts,[f for f in upper_cloth if 'upper_arm.L' not in weights[f[0]]])
sleeve=BVHTree.FromPolygons(verts,[f for f in upper_cloth if 'upper_arm.L' in weights[f[0]]])
scarf_center=V((0,-.014,0))
def scarf_surface(a, t):
    # t=0 at the neck, t=1 at the hem. A bias-folded square gives the
    # back an offset point. The right side falls farther down the sleeve.
    c,sn=cos(a),sin(a)
    fore=max(0,-sn)
    back=max(0,sn)
    tip_front=max(0,-sin(a-.28))**12
    tip_back=max(0,sin(a+.27))**6
    hem_z=1.449-.046*fore**2-.072*tip_front-.050*back**2-.075*tip_back+.011*sin(3*a+.74)
    # Pull the scarf over the bent sleeves and down the chest. The forward
    # reach of the left arm draws more fabric toward its leading edge.
    hem_z-=.028+.026*c*c-.040*max(0,c)**2*fore+.006*min(0,c)
    hem_z-=.038*max(0,-c)**1.6*min(1,1-sn)
    hem_z+=.014*back**1.6
    hem_z-=.060*fore**2*max(0,min(1,(.36-c)/.5))
    hem_z-=.111*max(0,-c)**3
    hem_x=.264*(1+.023*sin(3*a))+.023*max(0,-c)**2
    hem_y=.148+.035*fore+.013*back+.040*fore*max(0,c)
    neck_z=1.549+.009*sin(a+.46)
    z=(1-t)*neck_z+t*hem_z+.024*sin(pi*t)*abs(c)**2
    dx=((1-t)*.075+t*hem_x)*sp(c,.90)
    dy=((1-t)*.072+t*hem_y)*sp(sn,.88)
    outward=V((dx,dy,0)).normalized()
    crest=.013*sin(7*a+1.5*t)+.006*cos(12*a-2.2*t)
    crest*=sin(.5*pi*t)
    # Pleats radiate from the wrap, crossing the softer folds around the neck.
    z+=crest*.96+.004*sin(2*a+4*t)*t
    rad=math.hypot(dx,dy)+crest
    origin=V((scarf_center.x,scarf_center.y,z))
    hit,normal,idx,d=jacket.ray_cast(origin+outward*.39,-outward,.39)
    if hit is not None:
        rad=max(rad,.39-d+.015+.001*back+max(0,crest))
    bias=.016*max(0,c)**1.6*max(0,-sn+.65)*t*t
    # The angled sleeves lift the cloth off the shoulder caps.
    lift=.018*abs(c)**1.6*sin(pi*t*.84)
    p=origin+outward*rad+V((0,-bias,lift))
    if p.x<-.11:
        # Extra ease under the weight of the prop, against the resting sleeve.
        p.z+=.016*math.exp(-((p.x+.220)/.066)**2-((p.y+.019)/.083)**2)
    if p.x>.025 and p.y<.09:
        for x in (-.018,0,.018):
            top,_,_,_=sleeve.ray_cast(V((p.x+x,p.y,1.6)),V((0,0,-1)),.40)
            if top is not None:
                p.z=max(p.z,top.z+.020+.35*crest)
    # A broader fold lies around the right sleeve under the shoulder prop.
    ease=max(0,-c)**2*t**1.8
    p.x-=.023*ease
    p.y+=.027*ease*sp(sn,.45)
    return p

scarf_segments=40
angles=[pi/2+tau*i/scarf_segments for i in range(scarf_segments)]
def scarf_weight(p):
    # The hem follows the deltoid on each side; the bib stays on the chest.
    influence=max(0,min(.78,(abs(p.x)-.151)/.103)) * max(0,min(1,(1.50-p.z)/.08))
    if p.x<-.18:
        influence=max(influence,min(.97,(-p.x-.18)/.070)*max(0,min(1,(1.46-p.z)/.09)))
    if p.x>.03 and p.y<-.05:
        influence=max(influence,max(0,min(.93,(-p.y-.05)/.15))*min(1,(p.x-.03)/.058))
    return {'chest':1-influence,'upper_arm.'+('L' if p.x>0 else 'R'):influence}
def cloth_mesh(rings,materials,finish=True):
    ids=[];uvs=[]
    for j,ring in enumerate(rings):
        ids.append([vertex(p,scarf_weight(p)) for p in ring])
        # Cut on the bias. Mapping in the flat keeps the woven check broad and
        # continuous from the bib over the shoulder and onto the back.
        uvs.append([(p.x, p.y+(1.54-p.z)*sin(a)*.49) for p,a in zip(ring,angles)])
    for j,mat in enumerate(materials):
        for i in range(len(angles)):
            k=(i+1)%len(angles)
            face((ids[j][i],ids[j][k],ids[j+1][k],ids[j+1][i]),mat,
                 (uvs[j][i],uvs[j][k],uvs[j+1][k],uvs[j+1][i]),True)
    if finish:
        # Short knotted fringe follows the two pointed ends, away from the arms.
        for i,a in enumerate(angles):
            if abs(sin(a))<.74:continue
            pt=rings[1][i]
            if pt.x>.065 and pt.y<0:continue
            for delta in [-.004,.003]:
                tip=pt+V((delta+.004*cos(a),.007*sin(a),-.013-.006*cos(3*i+delta*80)))
                ribbon([pt+V((delta,0,0)),tip],.0028,'tassel',scarf_weight(pt),(1,0,0))
outer=[scarf_surface(a,1) for a in angles]
turned=[p+V((-.005*cos(a),-.005*sin(a),.002)) for p,a in zip(outer,angles)]
rows=[turned,outer]+[[scarf_surface(a,t) for a in angles] for t in (.954,.81,.60,.40,.20,0)]
cloth_mesh(rows,['scarf hem','scarf hem']+['linen']*5)

# A tucked-back leading edge of the same cloth. The diagonal selvedge crosses
# the bib and terminates above the rig. It casts its own narrow shadow.
def scarf_lapel():
    strip=[]
    for j in range(13):
        t=j/12
        a=-1.20-.69*t
        span=.065+.33*sin(pi*t)**.65
        row=[]
        for i in range(6):
            u=i/5
            angle=a+(u-.5)*span
            radius=.13+.81*t+.035*sin(pi*u)*sin(pi*t)
            pt=scarf_surface(angle,radius)
            height=sin(pi*t)**.65*(.003+.011*(1-u)**1.2+.004*sin(pi*u))
            pt+=V((cos(angle)*height,sin(angle)*height,.50*height))
            row.append(vertex(pt,'chest'))
        strip.append(row)
    for j,(lower,upper) in enumerate(zip(strip,strip[1:])):
        for i in range(5):
            ids=[lower[i],upper[i],upper[i+1],lower[i+1]]
            face(ids,'scarf hem' if i==0 else 'linen',
                 [(x*.009,y*.011) for x,y in [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]],True)
scarf_lapel()

# One turn of gathered cloth at the base of the throat. Uneven diagonal ridges
# tuck into the cape; the highest corner sits below the exposed chin.
def neck_fold(j,a):
    rx,ry,z=[(.129,.109,1.500),(.125,.108,1.510),(.116,.097,1.511),
             (.117,.101,1.523),(.108,.095,1.531),(.097,.085,1.530),
             (.099,.088,1.540),(.090,.079,1.550),(.071,.067,1.544)][j]
    dz=.012*sin(a+.33)+.008*cos(2*a+.23*j)+.003*cos(4*a)
    return V(((rx+.007*cos(3*a+j*.4))*cos(a),-.014+(ry+.004*sin(3*a))*sin(a),z+dz))
cloth_mesh([[neck_fold(j,a) for a in angles] for j in range(9)],['linen']*8,False)

# A wool beret built from its leather sweatband out to a low slanted crown.
# The fullness falls over the wearer's right temple. The underside returns
# to the fitted band without a projecting brim.
def beret_ring(cx,cy,rx,ry,z,fall,full):
    ring=[]
    for i in range(32):
        a=pi/2+tau*i/32
        c,sn=cos(a),sin(a)
        drape=max(0,-c)**1.15
        pleat=.005*cos(4*a-.55)+.0035*sin(6*a+.31)
        dz=fall*(.016*c-.037*drape+.006*sn) + full*pleat
        # Shallow trough behind the front roll, deepest above the low temple.
        across=rx*c+.48*ry*sn
        tuck=math.exp(-((across+.047)/.019)**2)*max(0,1-(ry*sn/.112)**2)
        dz-=full*.016*tuck
        r=1+full*(.034*cos(3*a-.65)+.019*cos(5*a+1.0))
        ring.append(V((cx+rx*c*r,cy+ry*sn*r,z+dz)))
    return ring
band=[beret_ring(0,-.017,rx,ry,z,.12,0)
      for rx,ry,z in [(.089,.098,1.691),(.091,.100,1.696),(.091,.100,1.711),(.090,.098,1.715)]]
loft(band,'beret binding','head',True,False)
crown=[(.000,-.017,.091,.100,1.707,.13,.12),
       (-.009,-.016,.106,.106,1.719,.56,.43),
       (-.029,-.013,.125,.116,1.739,1.04,.93),
       (-.029,-.012,.128,.118,1.747,1.05,1.0),
       (-.022,-.014,.124,.114,1.760,.99,1.0),
       (-.014,-.012,.106,.100,1.775,.64,.83),
       (-.006,-.015,.073,.073,1.779,.46,.52),
       (.007,-.016,.039,.039,1.783,.21,.23),
       (.005,-.017,.010,.011,1.783,.06,0)]
# Concentrate a narrow tuck where the loose crown turns over the binding.
# A small return catches shadow under the fold on the low side.
rings=[beret_ring(*v) for v in crown]
for j,ring in enumerate(rings):
    weight=[0,0,.10,.29,.57,1.0,.86,.49,.15][j]
    for pt in ring:
        y=pt.y+.014
        center=-.060+.37*y+.015*cos(17*y)
        crease=math.exp(-((pt.x-center)/.017)**2)
        lip=math.exp(-((pt.x-center+.017)/.016)**2)
        taper=math.exp(-(y/.083)**4)
        pt.z+=weight*taper*(.011*lip-.014*crease)
loft(rings,'felt','head',True,row_mats=['felt return','felt return']+['felt']*6)

# Lift the chin slightly and keep the beret clear of the shoulder prop.
# This is modeled rest posture, so every clip inherits the same cap/face fit.
gaze=Quaternion((0,0,1),math.radians(8)) @ Quaternion((1,0,0),math.radians(-9))
for i,weight in enumerate(weights):
    if weight.get('head',0)==1:
        verts[i]=head+gaze@(verts[i]-head)+V((0,-.002,.022))

# The diagonal suspension strap emerges below the scarf, crosses the rig, and
# continues around the left hip. Each side follows a different part of the torso.
def strap_strip(points,width,sty,across,offset):
    pts=[V(p) for p in points]
    runs=[0]
    for a,b in zip(pts,pts[1:]):runs.append(runs[-1]+(b-a).length)
    rows=[]
    for j,(p,v) in enumerate(zip(pts,runs)):
        side=V(across[j]).normalized()
        f=max(0.,min(1.,(p.z-1.04)/.16))
        w={'chest':f,'hips':1-f}
        rows.append([vertex(p+u*side+V(offset),w) for u in (-width/2,width/2)])
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        face((a[0],a[1],b[1],b[0]),sty,
             [(0,runs[j]),(width,runs[j]),(width,runs[j+1]),(0,runs[j+1])],True)
front=[(-.139,-.088,1.43),(-.107,-.14,1.365),(-.064,-.154,1.321),
       (-.030,-.18,1.29),(.025,-.181,1.237),(.084,-.177,1.187),
       (.144,-.158,1.137),(.183,-.116,1.106),(.225,-.109,1.038)]
back=[(-.14,.078,1.428),(-.119,.105,1.368),(-.059,.126,1.294),(.019,.12,1.222),
      (.090,.106,1.15),(.123,.076,1.08),(.165,.055,1.021),(.207,.088,.993)]
for path,d in [(front,-1),(back,1)]:
    edge=[(.74,0,.71)]*(len(path)-2)+[(.67,-.34*d,.8),(.4,-.58*d,.52)]
    strap_strip(path,.046,'bag strap',edge,(0,0,0))
    for sgn in (-1,1):
        seam=[V(p)+V(e).normalized()*.020*sgn for p,e in zip(path,edge)]
        strap_strip(seam,.0026,'binding',edge,(0,d*.0015,0))
adjust=Matrix.Rotation(math.radians(-46),3,'Y')
case((.058,-.182,1.209),(.055,.013,.037),'brass','chest',.005,adjust)
case((.058,-.190,1.209),(.041,.007,.019),'shadow canvas','chest',.002,adjust)

# A soft double carrier. Puckered side panels, reinforced base, a thick rolled
# binding and contrasting worn leather straps break up the canvas.
bag_pos=V((.233,.004,.907))
bag_rot=Matrix.Rotation(math.radians(-10),3,'X')@Matrix.Rotation(math.radians(5),3,'Y')
def bag(p):return bag_pos+bag_rot@V(p)
def bag_piece(p,d,swatch,b=.004,bev=False):
    case(bag(p),d,swatch,'hips',b,bag_rot,bev)
def bag_loop(z,rx,ry,fold):
    ring=[]
    for i in range(16):
        a=tau*i/16
        wa=.0045*sin(5*a+z*38)+.002*sin(3*a-z*12)
        x=sp(cos(a),.60)*(rx+wa*fold-.007*fold*abs(cos(a))**36)
        y=sp(sin(a),.68)*(ry+fold*wa)
        ring.append(bag((x,y,z+fold*.006*cos(4*a+.42))))
    return ring
bag_shape=[(-.179,.055,.100,.35),(-.164,.076,.118,.4),(-.132,.077,.119,.5),
           (-.116,.074,.116,.82),(-.033,.081,.119,1),(.074,.073,.118,.78),
           (.106,.071,.116,1),(.123,.073,.118,.9),(.134,.069,.112,.65)]
loft([bag_loop(*r) for r in bag_shape],'gusset','hips',True,
     row_mats=['gusset','gusset','bag hem','satchel','satchel','satchel','bag hem','canvas'])
for sign in (-1,1):
    y=sign*.061
    # Blunt, capped silhouettes distinguish the two stowed spare props.
    offset=sign*.018
    rings=[]
    for z,rad in [(0,.051),(.044,.051),(.052,.054),(.066,.054),(.070,.050),
                  (.101+offset,.041),(.131+offset,.026),(.142+offset,.019)]:
        rings.append([bag((rad*cos(tau*i/10),y+rad*sin(tau*i/10),.119+z)) for i in range(10)])
    loft(rings,'edge','hips',True,row_mats=['dark olive','charcoal','edge','worn trim','cap','cap','edge'])
    y=sign*.071
    ribbon([bag((x,y,z)) for x,z in [(.054,-.17),(.075,-.146),(.079,-.112),(.084,-.042),
           (.081,.028),(.076,.104),(.070,.13),(.055,.134)]],.026,'bag strap','hips',bag_rot@V((0,1,0)))
    bag_piece((.080,y,.057),(.011,.038,.032),'brass')
    bag_piece((.086,y,.059),(.006,.027,.015),'gusset')
    bag_piece((.085,y,.014),(.009,.024,.054),'bag hem')
    bag_piece((.084,y,-.098),(.008,.031,.013),'gusset')
    # A seam down the outside of each gusset.
    ribbon([bag((x,.103*sign,z)) for x,z in [(.040,-.157),(.055,-.109),
        (.058,-.038),(.052,.044),(.050,.112)]],.005,'bag hem','hips',bag_rot@V((.7,-sign*.7,0)))
    bag_piece((.006,sign*.115,.113),(.047,.015,.032),'bag strap')
    bag_piece((.006,sign*.122,.122),(.032,.009,.012),'brass')
ribbon([bag((x,0,z)) for x,z in [(.065,-.159),(.075,-.117),(.078,-.036),
        (.069,.055),(.067,.103),(.068,.129)]],.006,'bag hem','hips',bag_rot@V((0,1,0)))

# A compact, low-detail slung carbine. This is a single static silhouette,
# inspired by the supplied patrol prop, tilted down across the back.
sling_q=Matrix.Rotation(math.radians(32),3,'Y')@Matrix(((0,0,1),(1,0,0),(0,1,0)))
def sling(p):
    return V((.034,.140,1.212))+sling_q@V(p)*.82
def cutout(yz,thick,sty):
    loft([[sling((x,y,z)) for y,z in yz] for x in [-thick/2,thick/2]],sty,'chest',False)
def slim(p,d,sty):
    case(sling(p),V(d)*.82,sty,'chest',.006,sling_q)
cutout([(.214,.093),(.232,-.022),(.185,-.025),(.062,.030),(.016,.041),(.017,.083)],.042,'polymer')
cutout([(.216,.095),(.232,.095),(.248,-.023),(.232,-.027)],.049,'rubber')
slim((0,-.077,.061),(.052,.233,.076),'graphite')
cutout([(.016,.038),(-.021,.040),(.019,-.070),(.055,-.062)],.034,'polymer')
cutout([(-.136,.04),(-.078,.04),(-.093,-.041),(-.133,-.109),(-.183,-.094),(-.143,-.016)],.041,'edge')
slim((0,-.245,.069),(.054,.155,.060),'dark olive')
slim((0,-.123,.109),(.032,.168,.015),'edge')
slim((0,-.047,.133),(.028,.027,.035),'graphite')
cord(sling((0,-.309,.074)),sling((0,-.468,.074)),.010,'edge','chest',7)
cord(sling((0,-.456,.074)),sling((0,-.510,.074)),.014,'graphite','chest',7)
ribbon([sling((0,.183,.049)),(.14,.129,1.396),(.132,.076,1.451),
        (.135,-.041,1.433),(.126,-.118,1.331)],.032,'webbing','chest')
ribbon([sling((0,-.275,.067)),(-.147,.112,1.055),(-.164,.053,1.096),(-.148,-.050,1.144)],
       .029,'webbing','chest',(0,0,1))

# Shoulder prop. All surfaces are closed or shallow recesses, with no
# functional internals. The outline, two-tone rim and bell carry at RTS scale.
gunbone='hand.R'
def gp(p):
    return shoulder_ref+rest_gun@V(p)
def prop_box(p,d,sty,b=.004,bev=False):
    case(gp(p),d,sty,gunbone,b,rest_gun,bev)
# One continuous radial surface keeps the band edges clean in profile.
# The third value in each row colours the strip leading to the next row.
profile=[
    (-.480,.061,'recess'),(-.552,.093,'charcoal'),(-.554,.108,'edge'),
    (-.546,.115,'charcoal'),(-.517,.115,'edge'),(-.511,.104,'charcoal'),
    (-.448,.079,'charcoal'),(-.402,.068,'edge'),(-.388,.072,'dark olive'),
    (-.366,.072,'worn trim'),(-.360,.064,'olive paint'),
    (-.258,.064,'dark olive'),(-.231,.064,'olive paint'),
    (-.135,.064,'edge'),(-.124,.071,'dark olive'),(.088,.071,'edge'),
    (.093,.073,'charcoal'),(.120,.073,'edge'),(.125,.064,'olive paint'),
    (.497,.064,'dark olive'),(.531,.064,'olive paint'),
    (.633,.064,'worn trim'),(.640,.069,'dark olive'),(.667,.069,'edge'),
    (.673,.075,'charcoal'),(.693,.075,'edge'),(.698,.070,'edge'),
    (.698,.053,'charcoal'),(.690,.049,'recess'),(.655,.049,None)]
tube_start=len(verts)
radial=14
shell=[[gp((r*cos(tau*i/radial),-d,r*sin(tau*i/radial))) for i in range(radial)] for d,r,sty in profile]
loft(shell,'bore shade',gunbone,True,True,[sty for _,_,sty in profile[:-1]])
tube_end=len(verts)
# Side silhouette of the two grip blocks and a compact hooded sight.
for loc in (grip_offset,grip_offset+support_from_grip):
    x,y,z=loc
    prop_box((x,y,-.075),(.047,.085,.049),'dark olive',.007)
    prop_box((x,y,z+.006),(.037,.045,.133),'charcoal',.006)
    prop_box((x,y,z-.053),(.043,.053,.018),'edge',.004)
prop_box((.021,-.239,.063),(.054,.116,.034),'dark olive',.006)
prop_box((.041,-.241,.095),(.033,.062,.051),'graphite')
prop_box((.043,-.245,.124),(.058,.086,.049),'edge',.008,True)
prop_box((.043,-.291,.125),(.043,.008,.030),'recess',.003)
prop_box((.043,-.201,.125),(.042,.007,.032),'slots',.003)

def srgb(hexcolor):
    a=[int(hexcolor[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a)+(1,)

def active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj

# Assemble rigid and blended tailoring sections into one skinned draw object.
scale=HEIGHT/max(p.z for p in verts)
root=bpy.data.objects.new('Soldier',None)
SCENE.collection.objects.link(root)
arm=bpy.data.armatures.new('Crew Skeleton')
rig=bpy.data.objects.new('Rig',arm)
SCENE.collection.objects.link(rig)
rig.parent=root
active(rig)
bpy.ops.object.mode_set(mode='EDIT')
for name,(a,b,parent) in bones.items():
    eb=arm.edit_bones.new(name)
    eb.head=a*scale
    eb.tail=b*scale
    if parent: eb.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
mesh=bpy.data.meshes.new('Launcher Crew')
mesh.from_pydata([v*scale for v in verts],[],faces)
mesh.update()
body=bpy.data.objects.new('Launcher Crew',mesh)
SCENE.collection.objects.link(body)
body.parent=rig
for name in bones:
    group=body.vertex_groups.new(name=name)
    for i,w in enumerate(weights):
        if w.get(name,0)>.00001: group.add([i],w[name],'REPLACE')
source_names=list(styles)
for name in source_names:
    m=bpy.data.materials.new('Bake | '+name)
    m.use_nodes=True
    mesh.materials.append(m)
uv=mesh.uv_layers.new(name='Tailoring')
for i,p in enumerate(mesh.polygons):
    p.material_index=source_names.index(face_styles[i])
    p.use_smooth=smooth[i]
    for li,co in zip(p.loop_indices,tailored_uv[i]):
        uv.data[li].uv=co
active(body)
# Allocate most geometry to the silhouette. Planar fixes, hidden stock ends and tiny
# hardware yield first. Symmetric/asymmetric soft shapes keep their primary rings.
mod=body.modifiers.new('Game mesh fit','DECIMATE')
body_fit=body.vertex_groups.new(name='Tailored geometry')
body_fit.add(list(range(tube_start))+list(range(tube_end,len(verts))),1.,'REPLACE')
mod.vertex_group=body_fit.name
mod.vertex_group_factor=1
mod.ratio=min(1.,5910/sum(len(f)-2 for f in faces))
mod.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=mod.name)
mesh=body.data
body_fit=body.vertex_groups['Tailored geometry']
tube_indices={v.index for v in mesh.vertices if not any(g.group==body_fit.index for g in v.groups)}
assert len(tube_indices)==tube_end-tube_start
body.vertex_groups.remove(body_fit)
# Preserve crisp paint breaks and the two rim edges while smoothing around
# the circumference. Flat lids pick up no shading from the side of the tube.
axis=rest_gun @ V((0,-1,0))
for edge in mesh.edges:
    i,j=edge.vertices
    if i in tube_indices and abs((mesh.vertices[i].co-mesh.vertices[j].co).dot(axis))<.0001:
        edge.use_edge_sharp=True
if mesh.validate():
    print('Cleaned collapsed faces before UV unwrapping.')
# Edge collapse can nudge a boundary vertex. Fit the final mesh, after reduction.
sole=min(v.co.z for v in mesh.vertices)
cap=max(v.co.z for v in mesh.vertices)
for vert in mesh.vertices:
    vert.co.z=(vert.co.z-sole)*HEIGHT/(cap-sole)
mesh.uv_layers.new(name='Atlas')
mesh.uv_layers.active_index=1
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(65),island_margin=.0025,area_weight=.22,
                         correct_aspect=True,scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
mesh.uv_layers['Atlas'].active_render=True

class Graph:
    """Small wrappers keep the pigment formulas legible."""
    def __init__(self,tree):
        self.t=tree
    def node(self,kind):
        return self.t.nodes.new(kind)
    def plug(self,input,value):
        if isinstance(value,bpy.types.NodeSocket): self.t.links.new(value,input)
        else: input.default_value=value
    def math(self,op,a,b=0):
        n=self.node('ShaderNodeMath');n.operation=op
        self.plug(n.inputs[0],a);self.plug(n.inputs[1],b)
        return n.outputs[0]
    def noise(self,vec,frequency,detail=2,rough=.62):
        n=self.node('ShaderNodeTexNoise')
        self.plug(n.inputs['Vector'],vec)
        n.inputs['Scale'].default_value=frequency
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def mix(self,fac,a,b,op='MIX'):
        n=self.node('ShaderNodeMixRGB');n.blend_type=op
        for slot,value in zip(n.inputs,[fac,a,b]): self.plug(slot,value)
        return n.outputs[0]
    def ramp(self,v,stops):
        n=self.node('ShaderNodeValToRGB')
        r=n.color_ramp
        r.elements[0].position=stops[0][0];r.elements[0].color=stops[0][1]
        r.elements[1].position=stops[-1][0];r.elements[1].color=stops[-1][1]
        for pos,color in stops[1:-1]:r.elements.new(pos).color=color
        self.plug(n.inputs[0],v)
        return n.outputs[0]
    def addvec(self,vec,offset):
        n=self.node('ShaderNodeVectorMath');n.operation='ADD'
        self.plug(n.inputs[0],vec); self.plug(n.inputs[1],offset)
        return n.outputs[0]
    def striped(self,coord,freq,width,phase=0):
        cycle=self.math('ADD',self.math('MULTIPLY',coord,freq),phase)
        return self.math('LESS_THAN',self.math('FRACT',cycle),width)

def gray(x):return (x,x,x,1)
atlas=bpy.data.images.new('Crew • field atlas',width=1024,height=1024,alpha=False)
atlas.generated_color=(.45,.40,.32,1)
for idx,name in enumerate(source_names):
    final,hexcolor,mode=styles[name]
    m=mesh.materials[idx];t=m.node_tree;t.nodes.clear();g=Graph(t)
    geom=g.node('ShaderNodeNewGeometry').outputs['Position']
    uvn=g.node('ShaderNodeUVMap');uvn.uv_map='Tailoring'
    uv=uvn.outputs[0]
    sep=g.node('ShaderNodeSeparateXYZ');g.plug(sep.inputs[0],uv);u,v=sep.outputs[:2]
    xyz=g.node('ShaderNodeSeparateXYZ');g.plug(xyz.inputs[0],geom)
    z=xyz.outputs[2]
    col=srgb(hexcolor)
    if mode in ['camo','reinforced']:
        warp=g.node('ShaderNodeVectorMath');warp.operation='MULTIPLY'
        g.plug(warp.inputs[0],geom);warp.inputs[1].default_value=(1.0,1.12,1.65)
        large=g.noise(warp.outputs[0],11.6,2.5,.58)
        # Broad interlocking shapes stay legible when a trouser leg is only
        # a few pixels wide. The knees have a slightly abraded version of the print.
        sand=g.ramp(large,[(.549,gray(0)),(.572,gray(.93))])
        earth=g.ramp(large,[(.386,gray(.91)),(.418,gray(0))])
        col=g.mix(sand,col,srgb('B39A72' if mode=='camo' else 'B19A78'))
        col=g.mix(earth,col,srgb('4A3626' if mode=='camo' else '614B36'))
        scrub=g.ramp(g.noise(geom,64,2),[(.57,gray(0)),(.65,gray(.13))])
        col=g.mix(scrub,col,srgb('A38B69'))
        dust=g.ramp(z,[(.10,gray(.27)),(.19,gray(.14)),(.35,gray(0))])
        col=g.mix(dust,col,srgb('A48B68'))
        if mode=='camo':
            sunbleach=g.ramp(z,[(1.31*scale,gray(0)),(1.45*scale,gray(.11))])
            col=g.mix(sunbleach,col,srgb('AC9575'))
    if mode=='felt':
        nap=g.ramp(g.noise(geom,43,2),[(.20,gray(.02)),(.78,gray(.27))])
        col=g.mix(nap,col,srgb('4C4036' if name=='felt' else '342C27'))
    if mode in ['camo','reinforced']:
        twill=g.striped(g.math('ADD',u,g.math('MULTIPLY',v,.76)),224,.41)
        col=g.mix(g.math('MULTIPLY',twill,.22),col,gray(.72),'MULTIPLY')
    if mode=='boot':
        powder=g.ramp(g.noise(geom,32,3),[(.27,gray(.02)),(.69,gray(.29))])
        col=g.mix(powder,col,srgb('9C8668'))
    if mode=='check':
        # Jacquard diamonds: paired border threads surround short alternating
        # herringbone runs. The low-contrast weave survives player recolouring.
        uu=g.math('ADD',u,g.math('MULTIPLY',v,.34))
        vv=g.math('SUBTRACT',v,g.math('MULTIPLY',u,.34))
        line=g.math('MAXIMUM',g.striped(uu,28,.072),g.striped(vv,28,.072))
        col=g.mix(line,col,srgb('A5A39E'))
        twin=g.math('MAXIMUM',g.striped(uu,28,.032,.125),g.striped(vv,28,.032,.125))
        col=g.mix(twin,col,srgb('B1B0AC'))
        ru=g.math('FRACT',g.math('MULTIPLY',uu,28))
        rv=g.math('FRACT',g.math('MULTIPLY',vv,28))
        diagonal=g.math('ABSOLUTE',g.math('SUBTRACT',ru,rv))
        diamonds=g.math('LESS_THAN',diagonal,.22)
        jacquard=g.math('MULTIPLY',diamonds,g.striped(vv,121,.55))
        col=g.mix(jacquard,col,srgb('C6C5BF'))
        # Retain small valleys in the woven scarf under flat game lighting.
        depth=g.math('ADD',g.math('MULTIPLY',u,12),g.math('MULTIPLY',v,3.5))
        fold=g.math('SINE',g.math('MULTIPLY',depth,tau))
        dip=g.ramp(g.math('ADD',g.math('MULTIPLY',fold,.48),.5),
                   [(.01,gray(.80)),(.26,gray(.95)),(.95,gray(1.02))])
        col=g.mix(.68,col,dip,'MULTIPLY')
    if mode in ['web','pouch','canvas','reinforced']:
        step=g.striped(u,171,.65)
        line=g.math('LESS_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',v,.004)),.0009)
        col=g.mix(g.math('MULTIPLY',g.math('MULTIPLY',line,step),.31),col,srgb('A38E71'))
    if mode=='duck':
        # Lighter warp threads, dark slubs and dust on the exposed canvas.
        weave=g.striped(g.math('ADD',u,g.math('MULTIPLY',v,.31)),157,.44)
        col=g.mix(g.math('MULTIPLY',weave,.26),col,gray(.62),'MULTIPLY')
        powder=g.ramp(g.noise(geom,49,3),[(.43,gray(.0)),(.73,gray(.14))])
        col=g.mix(powder,col,srgb('AE8D63'))
        # A short row of bleached stitches follows the vertical warp.
        warp_edge=g.striped(u,24,.049)
        thread=g.math('MULTIPLY',warp_edge,g.striped(v,99,.59))
        col=g.mix(g.math('MULTIPLY',thread,.21),col,srgb('A98F6D'))
    if mode=='enamel':
        scuff=g.ramp(g.noise(geom,75,3),[(.58,gray(0)),(.68,gray(.36))])
        col=g.mix(scuff,col,srgb('B6A787'))
        fleck=g.ramp(g.noise(geom,140,1),[(.69,gray(0)),(.74,gray(.66))])
        col=g.mix(fleck,col,srgb('433F36'))
    if mode=='face':
        # Local brow and cheek tones break up the face planes under the noon light.
        skin_tone=g.ramp(g.noise(geom,36,2),[(.27,gray(.03)),(.73,gray(.20))])
        col=g.mix(skin_tone,col,srgb('9C6854'))
        lower=g.ramp(z,[(1.562*scale,gray(.35)),(1.585*scale,gray(.19)),(1.607*scale,gray(.055)),(1.619*scale,gray(0))])
        col=g.mix(lower,col,srgb('736455'))
    rough=g.noise(geom,25 if mode!='metal' else 55,3)
    shade=g.ramp(rough,[(.18,gray(.75)),(.5,gray(.96)),(.84,gray(1.12))])
    col=g.mix(1,col,shade,'MULTIPLY')
    grain=g.noise(geom,700 if mode not in ['metal','face'] else 450,1)
    grain=g.ramp(grain,[(.18,gray(.81)),(.84,gray(1.10))])
    col=g.mix(1,col,grain,'MULTIPLY')
    # A short local occlusion pass keeps seams, overlapping hems and inset
    # details legible at game scale. The atlas contains no directional light.
    ao=g.node('ShaderNodeAmbientOcclusion')
    ao.samples=8
    ao.only_local=True
    ao.inputs['Distance'].default_value=.043
    shade=g.ramp(ao.outputs['AO'],[(0,gray(.62)),(.60,gray(.85)),(1,gray(1))])
    col=g.mix(1,col,shade,'MULTIPLY')
    emit=g.node('ShaderNodeEmission');g.plug(emit.inputs['Color'],col)
    out=g.node('ShaderNodeOutputMaterial');g.plug(out.inputs['Surface'],emit.outputs[0])
    target=g.node('ShaderNodeTexImage');target.image=atlas
    t.nodes.active=target

SCENE.render.engine='CYCLES'
SCENE.cycles.samples=4
SCENE.cycles.device='CPU'
SCENE.render.bake.margin=4
SCENE.render.bake.margin_type='EXTEND'
print('Baking base colour atlas',flush=True)
bpy.ops.object.bake(type='EMIT',use_clear=True,margin=4)
# Save the bake as JPEG before assigning it, so the embedded resource is a single JPEG.
with tempfile.TemporaryDirectory(dir=HERE) as directory:
    atlas.filepath_raw=str(Path(directory)/'Crew Atlas.jpg')
    atlas.file_format='JPEG'
    atlas.save()
    tex=bpy.data.images.load(atlas.filepath_raw)
    tex.name='Crew Atlas'
    tex.pack()
mesh.uv_layers.remove(mesh.uv_layers['Tailoring'])
mesh.uv_layers.active_index=0
idx_to_group=[styles[name][0] for name in source_names]
material_names=['Uniform','Gear','Skin','Dark','TeamColor']
target_indices=[material_names.index(idx_to_group[p.material_index]) for p in mesh.polygons]
mesh.materials.clear()
for name in material_names:
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True;t=mat.node_tree;g=Graph(t)
    bs=t.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.32
    bs.inputs['Roughness'].default_value={'Uniform':.89,'Gear':.85,'Skin':.80,'Dark':.81,'TeamColor':.90}[name]
    tn=g.node('ShaderNodeTexImage');tn.image=tex
    col=tn.outputs['Color']
    if name=='TeamColor':
        mul=g.node('ShaderNodeMix');mul.data_type='RGBA';mul.blend_type='MULTIPLY'
        mul.inputs[0].default_value=1
        g.plug(mul.inputs[6],col);mul.inputs[7].default_value=srgb('9A9A9A')
        col=mul.outputs[2]
        mat.diffuse_color=srgb('9A9A9A')
    g.plug(bs.inputs['Base Color'],col)
    mesh.materials.append(mat)
for p,idx in zip(mesh.polygons,target_indices):p.material_index=idx
mod=body.modifiers.new('Rig','ARMATURE');mod.object=rig

# Offline two-link posing. Only ordinary bone curves are written to the three clips.
def rot(axis,degrees):
    return Quaternion(axis,math.radians(degrees))
def turn(x=0,y=0,z=0):
    return rot((0,0,1),z) @ rot((0,1,0),y) @ rot((1,0,0),x)
def aim(a,b):
    return V(a).normalized().rotation_difference(V(b).normalized())
# Keep the planted foot on the actual reduced outsole, even while it rolls.
sole_rel={}
for side,_ in sides:
    gindex=body.vertex_groups['foot.'+side].index
    sole_rel[side]=[v.co/scale-ankle[side] for v in mesh.vertices
                    if any(g.group==gindex for g in v.groups)]
identity=Quaternion()
def motion(clip,frame,duration):
    phase=tau*frame/duration if frame!=duration else 0.
    hdelta=V((0,0,0))
    hpq=sq=cq=nq=hq=identity
    fq={s:identity for s,k in sides}
    feet={s:ankle[s].copy() for s,k in sides}
    if clip=='idle':
        hdelta=V((.009*sin(phase),.002*sin(phase),.003*(1-cos(phase))))
        hpq=turn(y=.7*sin(phase))
        sq=turn(x=1.0*sin(phase),y=-.65*sin(phase))
        cq=turn(x=1.4*sin(phase),y=-.8*sin(phase),z=.85*sin(phase))
        nq=turn(x=-.6*sin(phase))
        hq=turn(x=-.65*sin(phase),z=1.8*sin(phase))
        gq=prop_quat(REST_YAW+.8*sin(phase),REST_PITCH+1.1*sin(phase))
        perch=shoulder_ref
    elif clip=='walk':
        # The hips cross the supporting foot at mid-stance. The shoulders
        # counter-rotate while the trailing leg rolls off the toe.
        hdelta=V((.024*sin(phase),0,-.024-.014*cos(2*phase)))
        hpq=turn(y=-1.6*sin(phase),z=-5.5*cos(phase))
        sq=turn(x=3.5,y=-1.0*sin(phase),z=-1.4*cos(phase))
        cq=turn(x=4.5,y=-2*sin(phase),z=4.4*cos(phase))
        nq=turn(x=2.2,y=-1.1*sin(phase))
        hq=turn(x=.6,y=-.7*sin(phase),z=1.3*cos(phase))
        for s,k in sides:
            step=(frame+(0 if s=='L' else 12))%24
            roll=[-12,-7,-2,0,0,0,0,0,0,1,4,9,15,20,22,19,14,9,5,0,-4,-8,-11,-13]
            fq[s]=turn(x=roll[step])
            lift=0.
            if step<=12:
                offset=.425*(step/12-.5)
            else:
                swing=(step-12)/12
                offset=.2125*cos(pi*swing)+.034*sin(tau*swing)
                lift=.068*sin(pi*swing)**1.4
            footz=-min((fq[s]@v).z for v in sole_rel[s])
            feet[s]=V((k*.096,.002+offset,footz+lift))
        gq=prop_quat(REST_YAW+3.9*cos(phase),REST_PITCH+3+2.5*sin(phase))
        perch=shoulder_ref+V((.002*cos(phase),.006*sin(phase),.002*cos(2*phase)))
    else:
        # One short, stylised recoil accent with a small overshoot.
        kick=[0,1,.72,.39,.12,-.066,-.08,-.054,-.027,-.010,0,0,0][frame]
        hdelta=V((-.010,.002+.009*kick,-.022+.003*kick))
        hpq=turn(z=-2)
        sq=turn(x=3-1.8*kick,z=-4)
        cq=turn(x=5.5-5*kick,y=-2,z=-6+2.0*kick)
        nq=turn(x=5-2*kick,y=-6,z=-5)
        hq=turn(x=7-2.5*kick,y=-8,z=-9)
        gq=prop_quat(0,-5.6*kick)
        perch=shoulder_ref+V((0,.022*kick,.004*kick))
    h=hips+hdelta
    sp0=h+hpq@(spine-hips)
    ch0=sp0+sq@(chest-spine)
    pivot=ch0+cq@(perch-chest)
    grip=pivot+gq@grip_offset
    q={'hips':hpq,'spine':sq,'chest':cq,'neck':nq,'head':hq}
    for s,k in sides:
        a=h+hpq@(hip[s]-hips);b=feet[s]
        assert (b-a).length<.826, (clip,frame,s,(b-a).length)
        mid=solve(a,b,(k*.06,-1,0),.422,.404)
        q['thigh.'+s]=aim(knee[s]-hip[s],mid-a)
        q['shin.'+s]=aim(ankle[s]-knee[s],b-mid)
        q['foot.'+s]=fq[s]
        a=ch0+cq@(shoulder[s]-chest)
        m=grip if s=='R' else grip+gq@support_from_grip
        b=m+gq@wrist_local[s]
        assert (b-a).length<.538, (clip,frame,s,(b-a).length)
        mid=solve(a,b,arm_pole[s],.285,.253)
        q['upper_arm.'+s]=aim(elbow[s]-shoulder[s],mid-a)
        q['forearm.'+s]=aim(wrist[s]-elbow[s],b-mid)
        q['hand.'+s]=gq@rest_gun.inverted()
    for name,pb in rig.pose.bones.items():
        rq=arm.bones[name].matrix_local.to_quaternion()
        pq=q[pb.parent.name] if pb.parent else identity
        local=rq.inverted() @ pq.inverted() @ q[name] @ rq
        local.normalize()
        if local.w<0:local.negate()
        pb.rotation_quaternion=local
        pb.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
        if name=='hips':
            pb.location=rq.inverted()@(hdelta*scale)
            pb.keyframe_insert(data_path='location',frame=frame,group=name)
rig.animation_data_create()
for anim,period in [('idle',48),('walk',24),('fire',12)]:
    act=bpy.data.actions.new(anim)
    act.use_fake_user=True
    rig.animation_data.action=act
    for f in range(period+1):motion(anim,f,period)
rig.animation_data.action=bpy.data.actions['idle']
SCENE.frame_start=0;SCENE.frame_end=48;SCENE.frame_set(0)
bpy.context.view_layer.update()
active(rig)
bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
    export_apply=True,export_texcoords=True,export_normals=True,export_vertex_color='NONE',
    export_image_format='JPEG',export_jpeg_quality=90,export_skins=True,export_morph=False,
    export_animations=True,export_animation_mode='ACTIONS',export_force_sampling=True,
    export_frame_step=1,export_frame_range=False,export_anim_single_armature=True,
    export_optimize_animation_size=True,export_cameras=False,export_lights=False)

def share_atlas_sampler():
    # Blender can emit one identical glTF texture descriptor per material node.
    # Keep one reference as well as one image so engines can share the GPU resource.
    raw=GLB.read_bytes()
    json_size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+json_size])
    descriptors=doc['textures']
    assert all(item==descriptors[0] for item in descriptors)
    doc['textures']=descriptors[:1]
    for material in doc['materials']:
        material['pbrMetallicRoughness']['baseColorTexture']['index']=0
    encoded=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8')
    encoded+=b' '*(-len(encoded)%4)
    binary=raw[20+json_size:]
    GLB.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(encoded)+len(binary))+
                    struct.pack('<I4s',len(encoded),b'JSON')+encoded+binary)

share_atlas_sampler()

def preview():
    # Render the study and the insets with identical pose, lighting and camera angle.
    active(body)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0012))
    ground=bpy.context.object;ground.name='Preview | hardpan'
    mat=bpy.data.materials.new('Preview | sandy silt');mat.use_nodes=True
    t=mat.node_tree;g=Graph(t);bs=t.nodes.get('Principled BSDF')
    coord=g.node('ShaderNodeNewGeometry').outputs['Position']
    broad=g.noise(coord,1.9,5,.69)
    color=g.ramp(broad,[(.15,srgb('95805F')),(.43,srgb('B19B77')),(.61,srgb('C3AA83')),(.85,srgb('D2BC99'))])
    # Low wind ripples only in patches of fine sand, broken by coarse grit.
    ripples=g.node('ShaderNodeTexWave');ripples.wave_type='BANDS';ripples.bands_direction='DIAGONAL'
    g.plug(ripples.inputs['Vector'],coord)
    ripples.inputs['Scale'].default_value=9
    ripples.inputs['Distortion'].default_value=6.5
    ripples.inputs['Detail Scale'].default_value=.65
    rip=g.math('MULTIPLY',ripples.outputs['Fac'],
               g.ramp(g.noise(coord,2.6,2),[(.31,gray(.02)),(.68,gray(.17))]))
    color=g.mix(rip,color,srgb('A68D69'))
    fines=g.noise(coord,275,2)
    color=g.mix(1,color,g.ramp(fines,[(.16,gray(.61)),(.84,gray(1.16))]),'MULTIPLY')
    g.plug(bs.inputs['Base Color'],color)
    bs.inputs['Roughness'].default_value=.97
    bump=g.node('ShaderNodeBump');bump.inputs['Strength'].default_value=.25;bump.inputs['Distance'].default_value=.0021
    g.plug(bump.inputs['Height'],g.math('ADD',fines,g.math('MULTIPLY',rip,3)));g.plug(bs.inputs['Normal'],bump.outputs[0])
    ground.data.materials.append(mat)
    # Small, wind-scoured shale fragments. All preview scenery comes after export.
    pebs=bpy.data.materials.new('Preview | limestone');pebs.use_nodes=True;stone_bs=pebs.node_tree.nodes.get('Principled BSDF');stone_bs.inputs['Base Color'].default_value=srgb('AC987A');stone_bs.inputs['Roughness'].default_value=.94
    def stone(cx,cy,size):
        z=size*.25
        n=rng.choice([5,6,7])
        aa=rng.random()*tau
        loop=[V((cx+size*cos(aa+tau*i/n)*rng.uniform(.7,1.1),cy+size*.75*sin(aa+tau*i/n)*rng.uniform(.8,1.3),-.001)) for i in range(n)]
        top=[V((cx+(p.x-cx)*.6+.15*size,cy+(p.y-cy)*.73,z*rng.uniform(.4,1.5))) for p in loop]
        ind=len(rockv)
        rockv.extend(loop+top)
        rockf.extend([tuple(ind+i for i in range(n,2*n))]+[(ind+i,ind+(i+1)%n,ind+n+(i+1)%n,ind+n+i) for i in range(n)])
    rockv=[];rockf=[]
    for j in range(200):
        cx,cy=rng.uniform(-6,6),rng.uniform(-6,6)
        for i in range(rng.randint(4,15)):
            stone(cx+rng.gauss(0,.09),cy+rng.gauss(0,.095),rng.uniform(.004,.026)*(1 if i<3 else .48))
    rockmesh=bpy.data.meshes.new('Preview | scree');rockmesh.from_pydata(rockv,[],rockf);rockmesh.materials.append(pebs)
    ob=bpy.data.objects.new('Preview | scree',rockmesh);SCENE.collection.objects.link(ob)
    world=bpy.data.worlds.new('Preview | sky');world.use_nodes=True
    world.node_tree.nodes['Background'].inputs['Color'].default_value=(.79,.86,1,1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value=.51
    SCENE.world=world
    sun=bpy.data.lights.new('Preview | noon sun','SUN');sun.energy=3.25
    sun.color=(1,.934,.823);sun.angle=math.radians(1.6)
    so=bpy.data.objects.new(sun.name,sun);SCENE.collection.objects.link(so)
    so.rotation_euler=V((.25,-.78,1.44)).to_track_quat('Z','Y').to_euler()
    cam=bpy.data.cameras.new('Preview | observer');cam.type='ORTHO';cam.clip_end=100
    co=bpy.data.objects.new(cam.name,cam);SCENE.collection.objects.link(co);SCENE.camera=co
    el,az=math.radians(50),math.radians(AZIMUTH)
    direction=V((-cos(el)*sin(az),-cos(el)*cos(az),sin(el)))
    quat=direction.to_track_quat('Z','Y');co.rotation_euler=quat.to_euler()
    right=quat@V((1,0,0));up=quat@V((0,1,0))
    ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get());points=[ev.matrix_world@v.co for v in ev.data.vertices]
    xp=[p.dot(right) for p in points];yp=[p.dot(up) for p in points]
    mid=right*((max(xp)+min(xp))/2)+up*((max(yp)+min(yp))/2)
    elevation=max(yp)-min(yp)
    SCENE.render.engine='CYCLES';SCENE.cycles.samples=64;SCENE.cycles.use_denoising=True
    SCENE.cycles.max_bounces=5
    SCENE.render.resolution_percentage=100
    SCENE.render.image_settings.file_format='PNG';SCENE.render.image_settings.color_mode='RGB'
    SCENE.view_settings.view_transform='AgX'
    SCENE.view_settings.look='AgX - Medium High Contrast'
    def take(path,w,h,ortho,shift):
        SCENE.render.resolution_x=w;SCENE.render.resolution_y=h
        cam.ortho_scale=ortho;co.location=mid+direction*6+shift*right
        SCENE.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
    # Render the scale samples at their final size to preserve the actual pixel
    # footprint. A typeset caption belongs to each preview exposure only.
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        dest=Path(directory)
        w,h=1040,800
        take(dest/'study.png',w,h,elevation*w/(h*.87),elevation*.15)
        label_data=bpy.data.curves.new('Preview | scale caption','FONT')
        label=bpy.data.objects.new(label_data.name,label_data)
        SCENE.collection.objects.link(label)
        ink=bpy.data.materials.new('Preview | caption ink')
        ink.use_nodes=True
        em=ink.node_tree.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value=srgb('3C352A')
        ink.node_tree.links.new(em.outputs[0],ink.node_tree.nodes['Material Output'].inputs['Surface'])
        label_data.materials.append(ink)
        label.rotation_euler=quat.to_euler()
        for visibility in ['shadow','diffuse','glossy','transmission','volume_scatter']:
            setattr(label,'visible_'+visibility,False)
        swidth,sheight=160,124
        panels=[]
        SCENE.cycles.samples=96
        SCENE.cycles.use_denoising=False
        SCENE.cycles.filter_width=.95
        for pixels in (60,40):
            pitch=elevation/pixels
            label_data.size=13.5*pitch
            label_data.body=f'{pixels} px'
            label.location=mid+direction*4+right*((12-swidth/2)*pitch)+up*((10-sheight/2)*pitch)
            path=dest/f'scale-{pixels}.png'
            take(path,swidth,sheight,pitch*swidth,0)
            panels.append(path)
        composite_png(dest/'study.png',panels,PREVIEW,w-swidth-38,(h-2*sheight)//2)

def composite_png(large,panels,dest,x0,y0):
    import zlib
    def read(path):
        raw=path.read_bytes();i=8;data=bytearray();extra=[]
        while i<len(raw):
            n,=struct.unpack_from('>I',raw,i);typ=raw[i+4:i+8];part=raw[i+8:i+8+n];i+=n+12
            if typ==b'IHDR':
                hdr=part;w,h,depth,mode,*_=struct.unpack('>IIBBBBB',part)
                assert depth==8 and mode==2
            elif typ==b'IDAT':data.extend(part)
            elif typ in [b'sRGB',b'gAMA',b'cHRM',b'iCCP']:extra.append((typ,part))
        raw=zlib.decompress(data);stride=w*3;rows=[];i=0
        for j in range(h):
            f=raw[i];row=bytearray(raw[i+1:i+1+stride]);i+=1+stride
            prior=rows[-1] if j else bytearray(stride)
            for k in range(stride):
                a=row[k-3] if k>=3 else 0;b=prior[k];c=prior[k-3] if k>=3 else 0
                if f==1:pred=a
                elif f==2:pred=b
                elif f==3:pred=(a+b)//2
                elif f==4:
                    p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                    pred=a if pa<=pb and pa<=pc else b if pb<=pc else c
                else:pred=0
                row[k]=(row[k]+pred)&255
            rows.append(row)
        return hdr,extra,w,h,rows
    hdr,extra,w,h,rows=read(large)
    ink=bytes((116,102,81))
    for panel in panels:
        _,_,ww,hh,inset=read(panel)
        outline=ink*(ww+2)
        rows[y0-1][3*(x0-1):3*(x0+ww+1)]=outline
        for j,scanline in enumerate(inset):
            rows[y0+j][3*(x0-1):3*(x0+ww+1)]=ink+scanline+ink
        rows[y0+hh][3*(x0-1):3*(x0+ww+1)]=outline
        y0+=hh+1
    def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    data=b''.join(b'\0'+r for r in rows)
    dest.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',hdr)+b''.join(chunk(*x) for x in extra)+
                     chunk(b'IDAT',zlib.compress(data,8))+chunk(b'IEND',b''))

preview()
print('Wrote',GLB,PREVIEW,flush=True)
subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                '--python',str(Path(__file__).resolve()),'--','--audit'],cwd=HERE,check=True)
