"""Iraq Recovery Crew. Based on the supplied Patrol Soldier. Run with Blender 5.3.1 in background mode.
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
ELEVATION = 50
AZIMUTH = 33
# Distance from the tool grip to the centre of the open end in tailoring space.
JAW = .323
BOX = (.166, .414, .194)
SPAN = (-.172, .389)
def view_direction():
    el,az=map(math.radians,(ELEVATION,AZIMUTH))
    return Vector((cos(el)*sin(az),-cos(el)*cos(az),sin(el)))
V = Vector
pi = math.pi
tau = math.tau
sin, cos = math.sin, math.cos
rng = random.Random(2041)
SCENE = bpy.context.scene


def axis_rotation(axis,degrees):
    return Quaternion(axis,math.radians(degrees))
def turn(x=0,y=0,z=0):
    return axis_rotation((0,0,1),z) @ axis_rotation((0,1,0),y) @ axis_rotation((1,0,0),x)
# Each tool has its own grip frame. Local -Y runs along the handle towards
# the front. Local +Z points towards the back of the gloved knuckles.
carry={'R':turn(x=8,z=-29),'L':turn(z=3)}
palm={'R':V((-.246,-.339,.998)),'L':V((.288,-.103,.874))}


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
    assert bpy.data.objects['Soldier'].matrix_world.translation.length < 1e-6
    assert len(d['materials'])==5 and len(rig.data.bones)==17
    assert all('skin' in node for node in d['nodes'] if 'mesh' in node)
    assert sum(d['accessors'][pr['indices']]['count'] for pr in d['meshes'][0]['primitives'])==3*count
    assert rig.parent.name=='Soldier' and bpy.data.objects['Recovery Crew'].parent==rig
    imported_tex=next(node.image for material in bpy.data.objects['Recovery Crew'].data.materials
                      for node in material.node_tree.nodes if node.type=='TEX_IMAGE')
    assert tuple(imported_tex.size)==(1024,1024)
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               and 'targets' not in p for mesh in d['meshes'] for p in mesh['primitives'])
    assert not any(n.get('camera') is not None for n in d['nodes'])
    assert 'KHR_lights_punctual' not in d.get('extensions',{})
    assert not any(b.constraints for b in rig.pose.bones)
    assert all(o.data.shape_keys is None for o in scene.objects if o.type=='MESH')
    assert set(o.name for o in scene.objects)=={'Soldier','Rig','Recovery Crew'}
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
    direction=view_direction()
    q=direction.to_track_quat('Z','Y');right=q@V((1,0,0));up=q@V((0,1,0))
    x0,x1=min(p.dot(right) for p in points),max(p.dot(right) for p in points)
    y0,y1=min(p.dot(up) for p in points),max(p.dot(up) for p in points)
    team=total=0
    dark_crown_x=[]
    for j in range(360):
        for i in range(240):
            origin=right*(x0+(i+.5)*(x1-x0)/240)+up*(y0+(j+.5)*(y1-y0)/360)+direction*5
            hit,_,idx,_=tree.ray_cast(origin,-direction,10)
            if idx is not None:
                total+=1
                name=m.materials[m.polygons[idx].material_index].name
                team+=name=='TeamColor'
                if hit.z>high[2]-.055 and name=='Dark':
                    dark_crown_x.append(hit.dot(right))
                if hit.z>high[2]-.025:
                    assert name=='Dark', 'The crown has an exposed surface outside the beret.'
    print('TeamColor fraction of visible silhouette:',round(100*team/total,2),'%')
    assert .12 <= team/total <= .18
    # Gear vertices with full hand weights belong to the two tools. Their
    # silhouettes are measured after re-import, independently of the source mesh.
    gear={i for poly in m.polygons if m.materials[poly.material_index].name=='Gear'
          for i in poly.vertices}
    held={}
    for side in ['L','R']:
        group=evaluated.vertex_groups['hand.'+side].index
        held[side]={v.index for v in m.vertices if v.index in gear and
                    any(g.group==group and g.weight>.999 for g in v.groups)}
    def spread(coords):
        a=list(coords)
        return max(a)-min(a)
    def dimensions(side,rotation,coords=points):
        axes=[rotation@V(v) for v in [(1,0,0),(0,-1,0),(0,0,1)]]
        return [spread(coords[i].dot(axis) for i in held[side]) for axis in axes]
    tool_ids=held['L']|held['R']
    body_width=spread(p.x for i,p in enumerate(points) if i not in tool_ids)
    tool_q,box_q=carry['R'],carry['L']
    wrench_length=dimensions('R',tool_q)[1]
    box_width,box_length,with_handle=dimensions('L',box_q)
    unit=(rig.matrix_world @ rig.data.bones['hips'].head_local).z/.905
    # Below the handle, the case and its mounting plates form the top.
    box_top=max(points[i].z for i in held['L'] if points[i].z<unit*(palm['L'].z-.069))
    box_height=box_top-min(points[i].z for i in held['L'])
    print('Body width',body_width,'wrench length',wrench_length,
          'toolbox L W H and height including handle',box_length,box_width,box_height,with_handle)
    case_and_body_width=spread(p.x for i,p in enumerate(points) if i not in held['R'])
    print('Width including the toolbox, excluding the wrench',case_and_body_width)
    assert body_width<=case_and_body_width<=.50 and .39<wrench_length<.42
    assert .29<box_length<.32 and .11<box_width<.14 and .13<box_height<.15
    evaluated.to_mesh_clear()
    team_material=next(v for v in d['materials'] if v['name']=='TeamColor')
    assert all(abs(v-.323143)<.0001 for v in team_material['pbrMetallicRoughness']['baseColorFactor'][:3])
    crown_pixels=(max(dark_crown_x)-min(dark_crown_x))*40/(y1-y0)
    print(f'Dark crown spans {crown_pixels:.1f} pixels at 40 pixels tall')
    # Recover the tool-to-world transforms from the two imported hands.
    # Compare the contact point and wrench angles for every repair sample.
    def hand_matrix(side):
        pb=rig.pose.bones['hand.'+side]
        return rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
    grip=palm['R']
    jaw0=(grip+tool_q@V((0,-JAW,0)))*unit
    axis=tool_q@V((0,-1,0))
    turns=[];travel=[];tilt=[]
    rig.animation_data.action=bpy.data.actions['fire']
    for frame in range(13):
        scene.frame_set(frame)
        matrix=hand_matrix('R')
        vector=matrix.to_3x3()@axis
        travel.append(matrix@jaw0)
        tilt.append((hand_matrix('L').to_3x3()@V((0,0,1))).angle(V((0,0,1))))
        turns.append(math.degrees(math.atan2(vector.x,vector.z)))
    drift=max((p-travel[0]).length for p in travel)
    print('Repair angles (degrees)',[round(dg,1) for dg in turns])
    print('Repair contact',list(travel[0]),'maximum drift',drift)
    assert max(tilt)<.06 and drift<.00001 and travel[0].y<-.35
    assert all(turns[j+3]-turns[j]>50 and turns[j+3]-turns[j+6]>50 for j in (0,6))
    # Check the imported skin itself through every pose. The grip is meant
    # to intersect the glove, so test against everything outside the hands.
    obj=bpy.data.objects['Recovery Crew']
    data=obj.data
    hands={obj.vertex_groups['hand.'+s].index for s in ('R','L')}
    glove_ids={v.index for v in data.vertices if any(g.group in hands for g in v.groups)}
    tool_faces=[p.vertices[:] for p in data.polygons if p.vertices[0] in tool_ids]
    other_faces=[p.vertices[:] for p in data.polygons if p.vertices[0] not in glove_ids]
    worst_floor=0.
    for clip,period in periods.items():
        rig.animation_data.action=bpy.data.actions[clip]
        for frame in range(period+1):
            scene.frame_set(frame)
            ev=obj.evaluated_get(deps)
            coords=[ev.matrix_world@v.co for v in ev.data.vertices]
            tools=BVHTree.FromPolygons(coords,tool_faces,all_triangles=True)
            kit=BVHTree.FromPolygons(coords,other_faces,all_triangles=True)
            assert not tools.overlap(kit), ('tool clipping',clip,frame)
            worst_floor=max(worst_floor,abs(min(p.z for p in coords)))
    print('Tool clearance passed. Largest ground offset of lower boot:',worst_floor)
    assert worst_floor<.001
    rig.animation_data.action=bpy.data.actions['idle']
    scene.frame_set(0)
    size=GLB.stat().st_size
    def triples(xyz):
        return ', '.join(f'{(0 if abs(v)<1e-6 else v):.5f}' for v in xyz)
    bone_list=', '.join(f'`{bone.name}`' for bone in rig.data.bones)
    note=f'''# Iraq Recovery Crew

The crewman carries a forged combination wrench in his right hand and a red-brown steel toolbox in his left. Smoke-tinted safety goggles sit on the dark beret. The scarf, field uniform, face and skeleton come from the supplied Patrol Soldier. The body is fitted to the requested 1.30 tiles. There is no backpack.

## Export measurements

| Property | Verified value |
| --- | --- |
| Geometry | {count:,} triangles in one skinned mesh |
| Standing height | {high[2]-low[2]:.5f} tiles, measured at frame 0 of `idle` |
| Bounding box, Blender XYZ | ({triples(low)}) to ({triples(high)}) tiles |
| Body width | {body_width:.4f} tiles including gloved hands, excluding the two tools |
| Width including toolbox, excluding wrench | {case_and_body_width:.4f} tiles |
| Wrench | {wrench_length:.3f} tiles along the shaft |
| Steel toolbox | {box_length:.3f} × {box_width:.3f} × {box_height:.3f} tiles over the case and fittings, {with_handle:.3f} tiles tall with handle |
| Facing | Blender −Y, exported as glTF +Z |
| GLB size | {size:,} bytes ({size/1024:.1f} KiB) |
| Colour atlas | One baked 1024 × 1024 JPEG, embedded and shared by all five materials through one UV set |
| Scarf coverage | {team/total:.1%} of the visible figure at {ELEVATION}° elevation and {AZIMUTH}° from the front |

## Rig and materials

`Soldier` (ground-level empty) → `Rig` (armature) → `Recovery Crew` (mesh). The wrench follows `hand.R`, the toolbox follows `hand.L`, and the slung carbine and strap follow `chest`. All three are part of the same skin.

**{len(bones)} bones** — {bone_list}.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark` and `TeamColor`. Only the scarf uses `TeamColor`. Its neutral #9A9A9A tint multiplies the woven atlas colour. The beret, boots, goggles, gloves and carbine use `Dark`.

## Animation

| Clip on Rig | Cycle at 24 fps | Keyframe range | Motion |
| --- | ---: | --- | --- |
| `idle` | 48 frames / 2.0 s | 0–48 | Standing carry with breathing and a weight shift |
| `walk` | 24 frames / 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames / 0.5 s | 0–12 | Forward lean with two {turns[3]-turns[0]:.0f}° wrench turns |

The closing sample repeats the opening pose. The audit checks the duration and endpoints of every exported bone channel. The root stays fixed across all three clips. At each sample the tools clear the rest of the figure outside the gloved hands, and the lower boot stays within 0.001 tiles of the ground.

The wrench turns about ({triples(travel[0])}) in Blender XYZ, or ({triples((travel[0].x,travel[0].z,-travel[0].y))}) in glTF XYZ. The contact point moves less than 0.00001 tiles across the repair samples.

## Game-scale check

`preview.png` shows the first idle pose under a warm sun. At 100% image zoom the soldier is 60 pixels tall in the upper inset and 40 pixels tall in the lower inset. Both use the neutral grey scarf. The dark crown spans {crown_pixels:.1f} pixels at the smaller scale.

## Limits

The preview and motion checks run in Blender. In-engine playback, team tint replacement and side-by-side comparison with the complete army lineup were unavailable. The atlas contains the fabric and wear detail. Roughness is constant per material.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this directory. It bakes the atlas, exports the GLB, renders the preview, and launches a fresh Blender process to re-import the file and write these measurements. To repeat just the inspection, append `-- --audit`.
'''
    (HERE/'NOTES.md').write_text(note,encoding='utf-8')
    print('Fresh import passed.',size,'bytes.',flush=True)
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
sw('gloves','Dark','332F29','canvas')
sw('knuckles','Dark','49443B','canvas')
sw('impact','Dark','282622','boot')
sw('knee pad','Gear','51493B','canvas')
sw('pad wear','Gear','6F604A','boot')
sw('band','Dark','38332B','web')
sw('gasket','Dark','242321','plain')
sw('goggle frame','Dark','48443A','canvas')
sw('smoke','Dark','495455','lens')
sw('ridge','Dark','78807C','metal')
sw('enamel','Gear','6E3B2A','paint')
sw('lid','Gear','7A4230','paint')
sw('fold','Gear','512E23','paint')
sw('pressed','Gear','854F3B','paint')
sw('corner','Gear','372F2B','metal')
sw('bail','Gear','454640','metal')
sw('grip','Gear','332E29','canvas')
sw('steel','Gear','6A6A66','forged')
sw('polished','Gear','97978F','forged')
sw('flute','Gear','484946','forged')
sw('hinge','Gear','777368','metal')
sw('leather','Gear','4B382A','canvas')
sw('loop','Gear','826747','web')
sw('graphite','Dark','2E2F2C','metal')
sw('edge','Dark','454640','metal')
sw('polymer','Dark','393934','plain')
sw('slots','Dark','242824','plain')
sw('brass','Gear','746A53','metal')
sw('face','Skin','A47A5E','face')
sw('skin','Skin','AC8165','skin')
sw('lip','Skin','966C5B','skin')
sw('hair','Dark','473F35','plain')
sw('lash','Skin','5C493C')
sw('eye','Skin','948273')
sw('linen','TeamColor','F5F1E9','check')
sw('scarf hem','TeamColor','D0CCC4','check')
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

# Skeleton control points in the neutral carry pose.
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

wrist_local={'R':V((.003,.042,.049)),'L':V((.001,.017,.057))}
wrist={s:palm[s]+carry[s]@wrist_local[s] for s,k in sides}
arm_pole={'R':V((-.31,.46,-1)),'L':V((.42,.7,-1))}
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
    joint('hand.'+s,wrist[s],palm[s]+carry[s]@V((0,-.029,-.012)),'forearm.'+s)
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
    # Wrap-around padded knee cups. Both attachment straps and the layered
    # shell follow the same thigh-to-shin blend as the fabric underneath.
    for zz,rx,ry in [(.445,.065,.071),(.538,.069,.077)]:
        band=[]
        for z in (zz-.011,zz+.011):
            c=leg_at(z)
            band.append(oval(c.x,c.y-.004,z,rx,ry,12,.83))
        f=max(0,min(1,(zz-kn.z+.062)/.13))
        loft(band,'webbing',{shin:1-f,thigh:f},True,False)
    def knee_cup(profile, main, side):
        rings=[]; rweights=[]
        for wide,high,depth in profile:
            ring=[];rw=[]
            for u,v in [(1,.58),(.64,1),(-.64,1),(-1,.58),(-1,-.54),(-.56,-1),(.56,-1),(1,-.54)]:
                z=.494+v*high
                c=leg_at(z)
                ring.append(V((c.x+u*wide,c.y-depth+.028*u*u+.008*v*v,z)))
                f=max(0,min(1,(z-kn.z+.062)/.13))
                rw.append({shin:1-f,thigh:f})
            rings.append([vertex(pt,w) for pt,w in zip(ring,rw)])
        for r1,r2 in zip(rings,rings[1:]):
            for i in range(8):
                j=(i+1)%8
                face([r1[i],r1[j],r2[j],r2[i]],side,[(0,0),(.045,0),(.045,.015),(0,.015)],True)
        cap=vertex(leg_at(.494)+V((0,-profile[-1][2]-.001,0)),{shin:.61,thigh:.39})
        for i in range(8):
            section_ids=(rings[-1][i],rings[-1][(i+1)%8],cap)
            face(section_ids,main,[(verts[t].x,verts[t].z) for t in section_ids],True)
    knee_cup([(.069,.080,.068),(.071,.077,.091),(.062,.069,.099)],'knee pad','leather')
    knee_cup([(.053,.058,.097),(.045,.046,.110)],'pad wear','knee pad')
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
        verts[i]=center+(verts[i]-center)*.89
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
    # Cuffed work gloves. Four curled fingers, an opposing thumb, and a
    # reinforced back wrap around the handle in its own local coordinate system.
    def hp(x,y,z):
        return palm[s]+carry[s]@V((x,y,z))
    section(e,w,[(.804,.039,.038),(.85,.041,.040),(.90,.038,.037)],8,
            'band',fore,rm=['knuckles','impact'])
    cord(e.lerp(w,.97),w.lerp(palm[s],.24),.034,'gloves',hand,9,.035)
    section(w,hp(.006*k,.002,.014),[(0,.032,.032),(.65,.043,.036),(1,.040,.035)],9,'gloves',hand)
    section(hp(.013*k,.044,.012),hp(.013*k,-.045,.008),
            [(0,.024,.026),(.2,.032,.034),(.81,.034,.034),(1,.026,.029)],9,'gloves',hand,power=.78)
    for j in range(4):
        y=-.034+j*.022
        start=hp(.034*k,y,.015)
        end=hp(-.011*k,y,-.026+.004*abs(1-j))
        section(start,end,[(0,.012,.015),(.45,.013,.016),(1,.010,.013)],6,'knuckles',hand,power=.77)
        cord(end,hp(-.027*k,y,-.006),.0115,'gloves',hand,6,.010)
    section(hp(-.020*k,.020,.024),hp(-.028*k,-.030,-.008),
            [(0,.016,.017),(.6,.017,.018),(1,.012,.013)],7,'knuckles',hand)
    case(hp(.035*k,0,.024),(.018,.070,.023),'impact',hand,.006,carry[s]@turn(y=-k*26),True,True)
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
# Low tool belt, double-fold leather pockets with webbing lids and riveted
# tongues. Offset their positions to clear the gloved hands as the arms swing.
garment([(0,.008,.986,.170,.109),(0,.008,1.002,.171,.110),
         (0,.008,1.049,.162,.105),(0,.008,1.058,.160,.104)],16,'leather','hips',.78,
        rm=['shadow canvas','webbing','leather'])
for s,k in sides:
    yaw=k*44
    r=turn(z=yaw)
    origin=V((k*.128,-.083,.984))
    def carrier(offset,size,material,b=.005,bev=False):
        case(origin+r@V(offset),size,material,'hips',b,r,bev,True)
    carrier((0,0,.004),(.113,.064,.142),'leather',.010,True)
    carrier((0,-.026,.002),(.109,.033,.118),'canvas',.007,True)
    carrier((0,-.024,.049),(.116,.054,.046),'pouch',.009,True)
    carrier((0,-.051,.013),(.023,.009,.084),'loop')
    carrier((0,-.057,-.005),(.025,.006,.020),'brass')
    # Tucked pliers and a pair of narrow leather loops.
    for j in range(2):
        c=V((k*(.059+j*.031),-.108+j*.006,.999))
        case(c,(.025,.038,.098),'leather','hips',.005,r@turn(z=-yaw*.65))
        cord(c+V((0,0,.036)),c+V((k*.005,0,.096-.015*j)),.009,'edge' if j==0 else 'fold','hips',6,.012)
        case(c+V((0,-.020,.013)),(.024,.006,.036),'loop','hips',.003)
    # Roll pouch behind the belt.
    case((k*.094,.095,.983),(.118,.062,.102),'canvas','hips',.013,turn(z=-k*21),True,True)
    case((k*.100,.118,1.011),(.115,.032,.041),'pouch','hips',.008,turn(z=-k*21),True,True)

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
             if styles[style][0] in {'Uniform','Gear'} and max(verts[i].z for i in f)>1.27]
jacket=BVHTree.FromPolygons(verts,upper_cloth)
scarf_center=V((0,-.014,0))
def scarf_surface(a, t):
    # t=0 at the neck, t=1 at the hem. A bias-folded square gives the
    # back a long, offset point while the side hems just cap the deltoids.
    c,sn=cos(a),sin(a)
    fore=max(0,-sn)
    back=max(0,sn)
    tip_front=max(0,-sin(a-.28))**12
    tip_back=max(0,sin(a+.27))**6
    hem_z=1.449-.046*fore**2-.072*tip_front-.068*back**2-.075*tip_back+.011*sin(3*a+.74)
    hem_x=.246*(1+.029*sin(3*a))
    hem_y=.140+.013*fore+.013*back
    neck_z=1.549+.009*sin(a+.46)
    z=(1-t)*neck_z+t*hem_z+.024*sin(pi*t)*abs(c)**2
    dx=((1-t)*.075+t*hem_x)*sp(c,.90)
    dy=((1-t)*.072+t*hem_y)*sp(sn,.88)
    outward=V((dx,dy,0)).normalized()
    crest=.009*sin(7*a+1.5*t)+.005*cos(12*a-2.2*t)
    crest*=sin(.5*pi*t)
    # Pleats radiate from the wrap, crossing the softer folds around the neck.
    z+=crest*.82+.004*sin(2*a+4*t)*t
    rad=math.hypot(dx,dy)+crest
    origin=V((scarf_center.x,scarf_center.y,z))
    hit,normal,idx,d=jacket.ray_cast(origin+outward*.39,-outward,.39)
    if hit is not None:
        rad=max(rad,.39-d+.003+.007*back+max(0,crest))
    return origin+outward*rad

scarf_segments=40
angles=[pi/2+tau*i/scarf_segments for i in range(scarf_segments)]
def scarf_weight(p):
    # The hem follows the deltoid on each side; the bib stays on the chest.
    influence=max(0,min(.78,(abs(p.x)-.151)/.103)) * max(0,min(1,(1.50-p.z)/.06))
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
            for delta in [-.004,.003]:
                tip=pt+V((delta+.004*cos(a),.007*sin(a),-.013-.006*cos(3*i+delta*80)))
                ribbon([pt+V((delta,0,0)),tip],.0028,'tassel','chest',(1,0,0))
outer=[scarf_surface(a,1) for a in angles]
turned=[p+V((-.005*cos(a),-.005*sin(a),.002)) for p,a in zip(outer,angles)]
rows=[turned,outer]+[[scarf_surface(a,t) for a in angles] for t in (.975,.81,.60,.40,.20,0)]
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

# Low-profile safety goggles carried high, against the front roll of the beret.
# The band changes width where it feeds through the adjusters at the temples.
for s,k in sides:
    # Wrap the webbing over the actual asymmetric fold at each temple. A
    # simple ellipse would bridge the dropped side of the crown in mid-air.
    strap=[]
    for i in range(12 if k<0 else 9,-1,-1):
        idx=-k*i
        a=pi/2+tau*idx/32
        out=V((cos(a),sin(a),0))
        strap.append([rings[j][idx]+out*delta for j,delta in [(2,.0025),(3,.004),(4,.003)]])
    anchor=V((k*.092,-.105,1.737+k*.013))
    strap.insert(0,[anchor+V((0,0,z)) for z in (-.013,0,.013)])
    patch(strap,'band','head')
    buckle=anchor.lerp(strap[1][1],.48)
    if k>0:
        buckle.x-=.003
    spin=turn(z=k*(15 if k>0 else 51),x=-10)
    case(buckle,(.019,.043,.032),'gasket','head',.004,spin,True)
    case(buckle+spin@V((k*.009,0,0)),(.006,.009,.032),'edge','head',.002,spin)
    # Swept rubber gasket, dull rim, recessed smoke lens. Keep the upper edge
    # clear of the crown to retain the asymmetry of the dark beret.
    rim=[(.010,.019),(.022,.030),(.069,.030),(.095,.023),(.104,.009),
         (.100,-.016),(.089,-.027),(.035,-.028),(.022,-.022),(.010,-.006)]
    def lens_point(x,z,offset):
        return V((k*x,-.148+.043*(x/.109)**2+.38*z-offset,
                  1.737+z+k*.14*x))
    rr=[]
    for sc,off in [(.95,-.021),(1.04,-.003),(.97,.003),(.79,.004),(.76,.001)]:
        loop=[lens_point(.055+(x-.055)*sc,z*sc,off) for x,z in rim]
        rr.append(loop[::-1] if k==1 else loop)
    loft(rr,'smoke','head',True,False,['gasket','goggle frame','goggle frame','gasket'])
    center=vertex(lens_point(.055,0,.006),'head')
    vv=[vertex(pt,'head') for pt in rr[-1]]
    for j in range(len(vv)):
        ids=[vv[j-1],vv[j],center]
        face(ids,'smoke',[(verts[i].x,verts[i].z-1.71) for i in ids],True)
    ribbon([lens_point(x,z,.004) for x,z in [(.024,.016),(.043,.021),(.070,.021),(.086,.017)]],
           .003,'ridge','head',(0,.3,1),widths=[.001,.003,.004,.001])
case((0,-.146,1.745),(.037,.020,.026),'goggle frame','head',.008,turn(x=-20),True,True)

# Lift the chin slightly and turn the uncovered face towards the work area.
# This is modeled rest posture, so every clip inherits the same cap/face fit.
gaze=Quaternion((0,0,1),math.radians(13)) @ Quaternion((1,0,0),math.radians(-9))
for i,weight in enumerate(weights):
    if weight.get('head',0)==1:
        verts[i]=head+gaze@(verts[i]-head)+V((0,-.002,.022))

# The formed steel service case is one rigid part of the left-hand skin.
# Local handle centre is the origin. Rolled lips are proud of the enamel.
def carried(side,p):
    return palm[side]+carry[side]@V(p)
def box_point(x,y,z):
    return carried('L',(x,y,z))
def tin(c,size,material,b=.003,bevel=False):
    case(box_point(*c),size,material,'hand.L',b,carry['L'],bevel)

bw,bl,bh=BOX
base_z=-.080-bh
def rim(w,l,z,b=.008):
    return [box_point(x,y,z) for x,y in rect_loop(w,l,b)]
walls=[rim(w,l,base_z+z) for w,l,z in [
    (bw-.014,bl-.015,0),(bw,bl,.007),(bw,bl,.018),
    (bw-.005,bl-.005,.021),(bw-.005,bl-.005,.121),
    (bw,bl,.124),(bw,bl,.138),(bw-.002,bl-.002,.143),
    (bw-.002,bl-.002,.166),(bw-.041,bl-.006,bh)]]
loft(walls,'lid','hand.L',False,True,['corner','corner','fold','enamel','pressed',
                                     'corner','fold','enamel','lid'])
# A shallow folded panel above the lid crease.
tin((0,0,-.080),(.112,.401,.006),'lid',.010)
for k in [-1,1]:
    tin((k*.064,0,-.089),(.006,.392,.007),'pressed')
    tin((k*.082,0,-.214),(.004,.369,.007),'fold')
    tin((k*.082,0,-.163),(.004,.367,.005),'pressed')
    for j in (-1,1):
        tin((k*.080,j*.192,-.201),(.011,.022,.125),'corner')
        tin((k*.068,j*.204,-.201),(.022,.008,.121),'corner')
    tin((0,k*.205,-.195),(.117,.005,.049),'fold')
    tin((0,k*.209,-.195),(.109,.004,.039),'enamel')
    tin((0,k*.210,-.106),(.105,.005,.012),'corner')
    # Pressed toggle latches on the outward face, with dusty catch plates.
    y=k*.124
    tin((.083,y,-.143),(.014,.043,.069),'corner')
    tin((.089,y,-.149),(.010,.033,.046),'hinge',.003)
    tin((.093,y,-.142),(.007,.021,.022),'bail')
    tin((.091,y,-.114),(.010,.036,.012),'brass')
    tin((-.086,y,-.144),(.008,.053,.031),'corner')
    # Foot of handle and rectangular bail, returning into the grip.
    tin((0,k*.088,-.075),(.058,.050,.010),'corner')
    tin((0,k*.088,-.067),(.040,.022,.012),'hinge')
    tin((0,k*.088,-.033),(.017,.014,.065),'bail')
    tin((0,k*.076,0),(.018,.037,.015),'bail')
cord(box_point(0,-.066,0),box_point(0,.066,0),.016,'grip','hand.L',8)
for k in [-1,1]:
    cord(box_point(0,k*.056,0),box_point(0,k*.069,0),.017,'corner','hand.L',8)

# Forged combination wrench. Build the outline in (across, length) space,
# with a true through-hole at the ring end and open space between the jaws.
def wrench(x,d,z):
    return carried('R',(x,-d,z))
def steel_face(pts,material):
    face([vertex(wrench(*p),'hand.R') for p in pts],material,
         [(p[0]+.1,p[1]+.18) for p in pts])
def forged_loop(points,z,material,edge='polished'):
    # Outline is clockwise in the drawing, counterclockwise in local XY.
    for k in [-1,1]:
        steel_face([(x,y,z*k) for x,y in points[::k]],material)
    for i,b in enumerate(points):
        a=points[i-1]
        inner=abs(a[0])<.041 and abs(b[0])<.041 and min(a[1],b[1])>.29
        steel_face([(*a,-z),(*b,-z),(*b,z),(*a,z)],'flute' if inner else edge)
def shank(pairs):
    return [(-w,d) for d,w in pairs]+[(w,d) for d,w in reversed(pairs)]
forged_loop(shank([(-.101,.029),(-.068,.022),(.184,.023),(.227,.028),(.268,.040)]),.013,'steel')
for k in [-1,1]:
    flute=shank([(-.067,.006),(-.058,.012),(.199,.012),(.211,.008)])
    steel_face([(x,y,k*.0136) for x,y in flute[::k]],'flute')
    flute=shank([(-.059,.004),(-.050,.007),(.192,.007),(.202,.005)])
    steel_face([(x,y,k*.014) for x,y in flute[::k]],'steel')
# Broad off-centre nose. A flat-sided notch remains open in silhouette.
nose=[(-.024,.226),(-.063,.263),(-.079,.304),(-.077,.348),
      (-.062,.376),(-.049,SPAN[1]),(-.037,.383),(-.039,.319),
      (.001,.298),(.039,.320),(.039,.378),(.052,.380),
      (.078,.350),(.084,.312),(.075,.282),(.056,.257),(.028,.225)]
forged_loop(nose,.019,'steel')
for k in [-1,1]:
    for path in [nose[1:7],nose[10:16]]:
        for p,q0 in zip(path,path[1:]):
            def inside(v):
                return (v[0]*.916,.308+(v[1]-.308)*.916)
            steel_face([(*pt,.0196*k) for pt in [p,q0,inside(q0),inside(p)][::k]],'polished')
# Twelve sided ring. Both bevels and both faces wind in opposite directions.
def ring_pt(i,r,z):
    a=tau*i/12
    return (r*cos(a),SPAN[0]+.053+r*sin(a),z)
for i in range(12):
    for k in [-1,1]:
        steel_face([ring_pt(j,r,.017*k) for j,r in
                   [(i,.053),(i,.029),(i+1,.029),(i+1,.053)][::k]],'steel')
    for r,material,winding in [(.053,'polished',1),(.029,'flute',-1)]:
        steel_face([ring_pt(j,r,z) for j,z in
                   [(i,-.017),(i,.017),(i+1,.017),(i+1,-.017)][::winding]],material)

# The supplied purely visual prop is worn diagonally across the back.
# Parent to the torso so that the arms are free through the repair stroke.
gunbone='chest'
long_axis=V((.524,.035,-.851)).normalized()
wide_axis=V((0,1,.041)).normalized()
up_axis=wide_axis.cross(-long_axis).normalized()
rest_gun=Matrix((wide_axis,-long_axis,up_axis)).transposed().to_quaternion()
prop_anchor=V((-.062,.164,1.237))
prop_first=len(verts)
def gp(p):
    return prop_anchor+rest_gun@V(p)

def gun_case(p,d,mat,b=.004,bev=False):
    case(gp(p),d,mat,gunbone,b,rest_gun,bev)

def profile_prop(yz,thick,mat):
    # Extruded side-view silhouette. Dimensions are artistic model coordinates.
    loops=[[gp((x,y,z)) for y,z in yz] for x in [-thick/2,thick/2]]
    loft(loops,mat,gunbone,False)

def barrel(y1,y2,z,r,mat,r2=None,n=8):
    cord(gp((0,y1,z)),gp((0,y2,z)),r,mat,gunbone,n,r2)

profile_prop([(.204,.094),(.214,.081),(.225,-.012),(.210,-.026),(.174,-.020),(.066,.033),
              (.027,.039),(.021,.084),(.091,.088)],.038,'polymer')
profile_prop([(.211,.095),(.224,.096),(.237,-.018),(.225,-.028),(.214,-.021)],.043,'rubber')
gun_case((0,-.075,.066),(.047,.222,.066),'graphite',.006,True)
profile_prop([(.026,.043),(.001,.039),(.009,.010),(.035,-.057),(.062,-.053),(.049,-.005)],.035,'polymer')
# Curved magazine and its slightly wider floorplate.
profile_prop([(-.131,.045),(-.083,.045),(-.092,-.015),(-.109,-.065),(-.140,-.117),(-.188,-.105),(-.156,-.047),(-.141,-.002)],.034,'edge')
profile_prop([(-.138,-.111),(-.142,-.122),(-.194,-.111),(-.189,-.100)],.039,'graphite')
# Inset panels catch the light on the broad side of the fixed stock.
for k in [-1,1]:
    yz=[(.190,.073),(.176,.077),(.065,.067),(.047,.052),(.161,.014),(.194,.012)]
    face([vertex(gp((k*.0194,y,z)),gunbone) for y,z in yz],'graphite',yz)
for xx in [-.018,.018]:
    for shift in [0,.016]:
        ribbon([gp((xx,-.099-shift,.018)),gp((xx,-.109-shift,-.023)),gp((xx,-.124-shift,-.060)),gp((xx,-.147-shift,-.096))],
               .004,'graphite',gunbone,rest_gun@V((0,1,0)))
for a,b in [((0,-.048,.038),(0,-.055,-.005)),((0,-.055,-.005),(0,-.001,-.008))]:
    cord(gp(a),gp(b),.004,'graphite',gunbone,5)
gun_case((0,-.253,.069),(.052,.184,.054),'polymer',.007,True)
for j in range(6):
    for k in [-1,1]:
        yy=-.19-j*.024
        prop=[(-.009,-.003),(-.006,.005),(.009,.005),(.006,-.003)]
        face([vertex(gp((k*.0265,yy+a,.074+b)),gunbone) for a,b in prop],'slots',prop)
barrel(-.338,-.507,.076,.012,'edge',.009)
barrel(-.493,-.533,.076,.015,'graphite')
barrel(-.530,-.535,.076,.009,'slots')
gun_case((0,-.155,.107),(.033,.146,.012),'edge')
for yy in [-.070,-.325]:
    gun_case((0,yy,.115),(.024,.016,.046),'graphite')
    gun_case((0,yy,.138),(.030,.018,.007),'edge')
gun_case((-.025,-.075,.079),(.004,.087,.015),'slots')
gun_case((-.030,-.084,.080),(.013,.019,.012),'edge')

for i in range(prop_first,len(verts)):
    offset=rest_gun.inverted()@(verts[i]-prop_anchor)
    verts[i]=prop_anchor+rest_gun@V((offset.x*.91,offset.y*.83,offset.z*.83))
# Flat woven sling under the edge of the shoulder cloth.
ribbon([(-.150,.080,1.447),(-.147,.146,1.402),(-.134,.188,1.365),
        (-.082,.187,1.249),(.030,.194,1.108),(.079,.185,1.036),
        (.106,.129,1.052),(.143,.074,1.104),(.165,.002,1.195)],
        .032,'webbing','chest',(.85,.08,.48))
case((-.081,.191,1.253),(.043,.009,.037),'olive','chest',.005,turn(y=-34))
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
arm=bpy.data.armatures.new('Recovery Skeleton')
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
mesh=bpy.data.meshes.new('Recovery Crew')
mesh.from_pydata([v*scale for v in verts],[],faces)
mesh.update()
body=bpy.data.objects.new('Recovery Crew',mesh)
SCENE.collection.objects.link(body)
body.parent=rig
for name in bones:
    group=body.vertex_groups.new(name=name)
    for i,w in enumerate(weights):
        if w.get(name,0)>.00001: group.add([i],w[name],'REPLACE')
source_names=list(styles)
for name in source_names:
    m=bpy.data.materials.new('Bake | '+name)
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
mod.ratio=min(1.,5940/sum(len(f)-2 for f in faces))
mod.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=mod.name)
mesh=body.data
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
atlas=bpy.data.images.new('Recovery • field atlas',width=1024,height=1024,alpha=False)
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
    if mode in ['web','pouch','canvas','reinforced']:
        step=g.striped(u,171,.65)
        line=g.math('LESS_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',v,.004)),.0009)
        col=g.mix(g.math('MULTIPLY',g.math('MULTIPLY',line,step),.31),col,srgb('A38E71'))
    if mode=='paint':
        # Worn enamel at the corners, dust on the lid and a few hairline
        # scratches in the paint. Bare steel is dull grey.
        scuff=g.ramp(g.noise(geom,38,3),[(.30,gray(.01)),(.65,gray(.095))])
        col=g.mix(scuff,col,srgb('B29173'))
        scrape=g.ramp(g.noise(geom,183,2),[(.71,gray(0)),(.80,gray(.44))])
        col=g.mix(scrape,col,srgb('AA9982'))
        # The enamel thins along the rolled edges and lid corners. Streaks
        # follow the long side of the case in its handle coordinate system.
        local=g.node('ShaderNodeVectorRotate')
        local.rotation_type='Z_AXIS'
        g.plug(local.inputs['Vector'],g.addvec(geom,tuple(-palm['L']*scale)))
        local.inputs['Angle'].default_value=-math.radians(3)
        split=g.node('ShaderNodeSeparateXYZ')
        g.plug(split.inputs[0],local.outputs[0])
        edge_mask=g.math('MAXIMUM',g.math('MULTIPLY',g.math('ABSOLUTE',split.outputs[0]),1/(.080*scale)),
                         g.math('MULTIPLY',g.math('ABSOLUTE',split.outputs[1]),1/(.204*scale)))
        edge_mask=g.ramp(edge_mask,[(.897,gray(0)),(.99,gray(1))])
        scratches=g.node('ShaderNodeVectorMath');scratches.operation='MULTIPLY'
        g.plug(scratches.inputs[0],local.outputs[0]);scratches.inputs[1].default_value=(3.0,.66,3.4)
        mark=g.noise(scratches.outputs[0],54,2)
        chip=g.ramp(mark,[(.60,gray(0)),(.72,gray(.51))])
        col=g.mix(g.math('MULTIPLY',chip,edge_mask),col,srgb('A39077'))
    if mode=='forged':
        oils=g.ramp(g.noise(geom,21,3),[(.32,gray(.52)),(.59,gray(0))])
        col=g.mix(oils,col,srgb('383C39'))
        burnish=g.ramp(g.noise(geom,58,3),[(.54,gray(0)),(.77,gray(.19))])
        col=g.mix(burnish,col,srgb('BBB9AE'))
    if mode=='lens':
        sky=g.ramp(v,[(.004,gray(.02)),(.042,gray(.31)),(.056,gray(.19))])
        col=g.mix(sky,col,srgb('98AAA7'))
    if mode=='skin':
        elbow_dust=g.ramp(z,[(1.01*scale,gray(0)),(1.15*scale,gray(.18)),(1.21*scale,gray(.04))])
        col=g.mix(elbow_dust,col,srgb('B8A080'))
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
    emit=g.node('ShaderNodeEmission');g.plug(emit.inputs['Color'],col)
    out=g.node('ShaderNodeOutputMaterial');g.plug(out.inputs['Surface'],emit.outputs[0])
    target=g.node('ShaderNodeTexImage');target.image=atlas
    t.nodes.active=target

SCENE.render.engine='CYCLES'
SCENE.cycles.samples=2
SCENE.cycles.device='CPU'
SCENE.render.bake.margin=4
SCENE.render.bake.margin_type='EXTEND'
print('Baking base colour atlas',flush=True)
bpy.ops.object.bake(type='EMIT',use_clear=True,margin=4)
# Save the bake as JPEG before assigning it, so the embedded resource is a single JPEG.
with tempfile.TemporaryDirectory(dir=HERE) as directory:
    atlas.filepath_raw=str(Path(directory)/'Recovery Atlas.jpg')
    atlas.file_format='JPEG'
    atlas.save()
    tex=bpy.data.images.load(atlas.filepath_raw)
    tex.name='Recovery Atlas'
    tex.pack()
mesh.uv_layers.remove(mesh.uv_layers['Tailoring'])
mesh.uv_layers.active_index=0
idx_to_group=[styles[name][0] for name in source_names]
material_names=['Uniform','Gear','Skin','Dark','TeamColor']
target_indices=[material_names.index(idx_to_group[p.material_index]) for p in mesh.polygons]
mesh.materials.clear()
for name in material_names:
    mat=bpy.data.materials.new(name)
    t=mat.node_tree;g=Graph(t)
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
def aim(a,b):
    return V(a).normalized().rotation_difference(V(b).normalized())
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

    elif clip=='walk':
        # The pelvis rises above the stance foot and dips on transfer.
        # Opposing shoulder and hip rotations keep the stride balanced.
        hdelta=V((.020*sin(phase),0,.002-.015*cos(2*phase)))
        hpq=turn(y=-1.7*sin(phase),z=-4.5*cos(phase))
        sq=turn(x=3.5,y=1.0*sin(phase),z=-1.4*cos(phase))
        cq=turn(x=4.5,y=1.4*sin(phase),z=3.8*cos(phase))
        nq=turn(x=2.2,y=.7*sin(phase))
        hq=turn(x=2.6,y=.6*sin(phase),z=1.3*cos(phase))
        for s,k in sides:
            p=phase+(0 if s=='L' else pi)
            lift=max(0,-sin(p))
            angle=-10*max(0,cos(p))**4+17*max(0,-cos(p))**4+9*lift**2
            fq[s]=turn(x=angle)
            # Heel/toe roll keeps the active sole tangent to the ground.
            footz=.121*cos(math.radians(angle)) + max(.173*sin(math.radians(angle)),-.068*sin(math.radians(angle)))
            # The planted boot travels backwards at nearly constant speed.
            stride=.70*(2/pi)*math.asin(cos(p))+.30*cos(p) if sin(p)>=0 else cos(p)
            feet[s]=V((k*.102,.002-.204*stride,footz+.058*lift**1.6))
    else:
        # Two six-sample pulls. Wrist, elbow, shoulder and spine work together
        # while the open end stays at one point on the vehicle in front.
        stroke=(0,.27,.83,1,.84,.32)[frame%6]
        hdelta=V((-.014-.008*stroke,-.013,-.035+.006*stroke))
        hpq=turn(x=5,z=3)
        sq=turn(x=12+2*stroke,y=-2,z=6)
        cq=turn(x=17+2*stroke,y=-4+4*stroke,z=8+3*stroke)
        nq=turn(x=21+2*stroke,y=-3,z=-7)
        hq=turn(x=31+3*stroke,y=-1,z=-10)
    h=hips+hdelta
    sp0=h+hpq@(spine-hips)
    ch0=sp0+sq@(chest-spine)
    q={'hips':hpq,'spine':sq,'chest':cq,'neck':nq,'head':hq}
    for s,k in sides:
        a=h+hpq@(hip[s]-hips);b=feet[s]
        assert (b-a).length < .826, (clip,frame,s,(b-a).length)
        mid=solve(a,b,(k*.06,-1,0),.422,.404)
        q['thigh.'+s]=aim(knee[s]-hip[s],mid-a)
        q['shin.'+s]=aim(ankle[s]-knee[s],b-mid)
        q['foot.'+s]=fq[s]
        a=ch0+cq@(shoulder[s]-chest)
        pole=arm_pole[s]
        if clip=='fire' and s=='R':
            tool=turn(x=-90,y=26+57*stroke)
            contact=V((.033,-.548,1.445))
            m=contact-tool@V((0,-JAW,0))
            b=m+tool@wrist_local[s]
            pole=V((-.88,-.06,-1))
        else:
            if clip=='walk':
                swing=(14*cos(phase) if s=='L' else -19*cos(phase)+9)
                # Clear the belt on the return stroke. Rotate the wrench
                # towards the line of travel as the elbow comes back.
                back=.5-.5*cos(phase)
                bank=(3.2+.8*sin(phase) if s=='L' else -4-4.8*back)
                pendulum=turn(x=swing,y=-bank)
                if s=='L':
                    tool=turn(x=.35*swing,y=-1.2,z=-1.5*cos(phase))@carry[s]
                else:
                    tool=turn(x=.58*swing,y=3,z=3+16*back)@carry[s]
            elif clip=='fire':
                pendulum=turn(x=8-.8*stroke,y=-3)
                tool=turn(x=1.8*sin(phase*2),y=-1)@carry[s]
            else:
                pendulum=turn(x=1.2*sin(phase),y=-.7*sin(phase))
                tool=turn(x=1.5*sin(phase),z=k*.9*sin(phase))@carry[s]
            b=a+pendulum@(wrist[s]-shoulder[s])
        assert (b-a).length < .538, (clip,frame,s,(b-a).length)
        mid=solve(a,b,pole,.285,.253)
        q['upper_arm.'+s]=aim(elbow[s]-shoulder[s],mid-a)
        q['forearm.'+s]=aim(wrist[s]-elbow[s],b-mid)
        q['hand.'+s]=tool@carry[s].inverted()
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
    # A single clay-coloured location lit by overhead desert sun. The inset is a
    # second orthographic exposure of this same pose, camera angle, and lighting.
    active(body)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0012))
    ground=bpy.context.object;ground.name='Preview | hardpan'
    mat=bpy.data.materials.new('Preview | sandy silt')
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
    pebs=bpy.data.materials.new('Preview | limestone');stone_bs=pebs.node_tree.nodes.get('Principled BSDF');stone_bs.inputs['Base Color'].default_value=srgb('AC987A');stone_bs.inputs['Roughness'].default_value=.94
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
    world=bpy.data.worlds.new('Preview | sky')
    world.node_tree.nodes['Background'].inputs['Color'].default_value=(.75,.83,1,1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
    SCENE.world=world
    sun=bpy.data.lights.new('Preview | noon sun','SUN');sun.energy=3.25
    sun.color=(1,.934,.823);sun.angle=math.radians(1.6)
    so=bpy.data.objects.new(sun.name,sun);SCENE.collection.objects.link(so)
    so.rotation_euler=V((.15,-1.18,1.50)).to_track_quat('Z','Y').to_euler()
    cam=bpy.data.cameras.new('Preview | observer');cam.type='ORTHO';cam.clip_end=100
    co=bpy.data.objects.new(cam.name,cam);SCENE.collection.objects.link(co);SCENE.camera=co
    direction=view_direction()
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
        take(dest/'study.png',w,h,elevation*w/(h*.87),elevation*.215)
        label_data=bpy.data.curves.new('Preview | scale caption','FONT')
        label=bpy.data.objects.new(label_data.name,label_data)
        SCENE.collection.objects.link(label)
        ink=bpy.data.materials.new('Preview | caption ink')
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
