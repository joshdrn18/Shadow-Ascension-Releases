import bpy, math, random, json
from pathlib import Path
from mathutils import Vector, Matrix, noise
R=Path.cwd(); out=R/'review-output';out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene; rng=random.Random(871)
def material(name,color,rough):
    m=bpy.data.materials.new(name);m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=rough
    return m
ground=material('Forest ground CC0',(.13,.09,.045),.9)
n=ground.node_tree.nodes;link=ground.node_tree.links;b=n.get('Principled BSDF')
tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(R/'source/ground.jpg'));uv=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeVectorMath');mapping.operation='SCALE';mapping.inputs[3].default_value=1;link.new(uv.outputs['UV'],mapping.inputs[0]);link.new(mapping.outputs[0],tex.inputs['Vector']);link.new(tex.outputs['Color'],b.inputs['Base Color'])
if (R/'source/normal.jpg').exists():
    nt=n.new('ShaderNodeTexImage');nt.image=bpy.data.images.load(str(R/'source/normal.jpg'));nt.image.colorspace_settings.name='Non-Color';link.new(mapping.outputs[0],nt.inputs['Vector']);normal=n.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.8;link.new(nt.outputs['Color'],normal.inputs['Color']);link.new(normal.outputs['Normal'],b.inputs['Normal'])
def h(x,y):
    return .5*noise.fractal(Vector((x*.12,y*.12,1.7)),1.1,2.,4)+1.4*math.exp(-((x-12)**2+(y-8)**2)/90)+6.2*math.exp(-((y-34)/11)**2)+2.8*math.exp(-((abs(x)-27)/9)**2)-.23*math.exp(-(x-1.6*math.sin(y*.17))**2/3)
N=181; span=80; verts=[(-span/2+span*i/(N-1),-span/2+span*j/(N-1),h(-span/2+span*i/(N-1),-span/2+span*j/(N-1))) for j in range(N) for i in range(N)]
faces=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(N-1) for i in range(N-1)]
mesh=bpy.data.meshes.new('Forest clearing terrain');mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new('Terrain',mesh);s.collection.objects.link(obj);mesh.materials.append(ground)
uvs=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
    p.use_smooth=True
    for li in p.loop_indices:
        v=mesh.vertices[mesh.loops[li].vertex_index].co;uvs.data[li].uv=((v.x+span/2)/3.8,(v.y+span/2)/3.8)
def import_template(path,cap=None):
    prev=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path));bpy.context.view_layer.update()
    new=[o for o in bpy.data.objects if o not in prev];meshes=[o for o in new if o.type=='MESH']
    if not meshes:raise RuntimeError('No source meshes '+str(path))
    if cap:
        for o in meshes:o.data.calc_loop_triangles()
        total=sum(len(o.data.loop_triangles) for o in meshes)
        if total>cap:
            for o in meshes:
                if len(o.data.loop_triangles)<4:continue
                bpy.context.view_layer.objects.active=o
                mod=o.modifiers.new('Review triangle budget','DECIMATE');mod.ratio=max(.02,min(1,cap/total))
                bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.context.view_layer.update()
    corners=[o.matrix_world@Vector(v) for o in meshes for v in o.bound_box]
    lo=Vector([min(v[k] for v in corners) for k in range(3)]);hi=Vector([max(v[k] for v in corners) for k in range(3)])
    center=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z));height=hi.z-lo.z
    if height<=0:raise RuntimeError('Invalid source bounds')
    templates=[];count=0
    for o in meshes:
        o.data.calc_loop_triangles();count+=len(o.data.loop_triangles);templates.append((o.data,o.matrix_world.copy()))
    for o in new:bpy.data.objects.remove(o,do_unlink=True)
    return templates,center,height,count
trees=[import_template(R/'source'/f'tree{i}.glb') for i in [0,1,2]]
rocks=import_template(R/'source/rock_moss_set_01/model.gltf',3500)
ferns=import_template(R/'source/fern_02/model.gltf',1200)
for m in bpy.data.materials:
    if 'needles' not in m.name.lower() or not m.use_nodes:continue
    nodes=m.node_tree.nodes; bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bs:
        base=bs.inputs['Base Color'];em=bs.inputs['Emission Color'];bs.inputs['Emission Strength'].default_value=.18
        if base.is_linked:m.node_tree.links.new(base.links[0].from_socket,em)
        else:em.default_value=base.default_value
    for n in nodes:
        if n.type=='NORMAL_MAP':n.inputs['Strength'].default_value=.35
def instance(asset,x,y,z,target,rot,label):
    templates,center,height,count=asset
    M=Matrix.Translation((x,y,z))@Matrix.Rotation(rot,4,'Z')@Matrix.Scale(target/height,4)@Matrix.Translation(-center)
    for k,(data,world) in enumerate(templates):
        o=bpy.data.objects.new(label+'_'+str(k),data);s.collection.objects.link(o);o.matrix_world=M@world
    return count
count=2*(N-1)**2;placed=0;lodcounts=[0,0,0]
points=[(-4.2,-2,10.6),(5.5,0,11.4),(-6.2,4,12.5),(8,5,10.5)]
for j in range(13):
    for i in range(14):
        x=-32+i*4.9+rng.uniform(-1.5,1.5);y=-19+j*4.7+rng.uniform(-1.5,1.5)
        if (y<22 and abs(x-1.6*math.sin(y*.17))<2.3) or (y<-4 and abs(x)<3):continue
        if min(math.hypot(x-a,y-b) for a,b,_ in points)<2.8:continue
        points.append((x,y,rng.uniform(8.0,14.5)))
for x,y,target in sorted(points,key=lambda p:math.hypot(p[0],p[1]+9)):
    d=math.hypot(x,y+9);pref=0 if placed<2 else 1 if d<12 and lodcounts[1]<8 else 2
    for level in range(pref,3):
        if count+trees[level][3]<=440000:
            count+=instance(trees[level],x,y,h(x,y),target,rng.uniform(0,math.tau),f'Pine_{placed:03d}_LOD{level}')
            placed+=1;lodcounts[level]+=1;break
if placed<30:raise RuntimeError('Too few real tree instances')
props={'rocks':0,'ferns':0}
for kind,asset,num,lo,hi in [('rocks',rocks,25,.22,1.15),('ferns',ferns,55,.28,.72)]:
    for i in range(num):
        y=rng.uniform(-7,23);side=rng.choice([-1,1]);x=1.6*math.sin(y*.17)+side*rng.uniform(2.2,12)
        if count+asset[3]>600000:break
        count+=instance(asset,x,y,h(x,y)-.025,rng.uniform(lo,hi),rng.uniform(0,math.tau),f'{kind}_{i:03d}')
        props[kind]+=1
if min(props.values())<4:raise RuntimeError('Undergrowth budget exhausted '+str(props))
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('Alpine atmosphere');w.use_nodes=True;s.world=w;n=w.node_tree.nodes;sky=n.new('ShaderNodeTexSky');sky.sky_type='NISHITA';sky.sun_elevation=math.radians(37);sky.sun_rotation=math.radians(135);sky.sun_disc=False;w.node_tree.links.new(sky.outputs['Color'],n.get('Background').inputs['Color']);n.get('Background').inputs['Strength'].default_value=.75
sun=bpy.data.lights.new('Warm sun','SUN');sun.energy=3.4;sun.angle=math.radians(5);o=bpy.data.objects.new('Warm sun',sun);s.collection.objects.link(o);o.rotation_euler=Vector((.48,.35,-.78)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('Player view');o=bpy.data.objects.new('Player view',cam);s.collection.objects.link(o);s.camera=o;cam.clip_end=160
def render(name,loc,target,lens):
    o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=lens;s.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render('player-view.png',(1,-9,h(1,-9)+1.75),(0,10,2.7),32)
render('tree-closeup.png',(-1,-5,1.8),(-4.2,-2,2.2),34)
o.location=(1,-9,h(1,-9)+1.75);o.rotation_euler=(Vector((0,10,2.7))-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=32
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'forest-review.blend'))
bpy.ops.export_scene.gltf(filepath=str(out/'forest-review.glb'),export_format='GLB',export_cameras=False,export_lights=False)
(out/'review.json').write_text(json.dumps({'source':'https://tevy.dev/models/scots-pine','ground':'https://polyhaven.com/a/forrest_ground_03','license':'CC0','triangles':count,'tree_count':placed,'lod_counts':lodcounts,'source_triangles':[t[3] for t in trees],'props':props,'additional_sources':['https://polyhaven.com/a/rock_moss_set_01','https://polyhaven.com/a/fern_02'],'visual_approval':False,'notes':'80m terrain, CC0 forest and undergrowth; rock/fern sets simplified for budget. GLB lighting may differ from Cycles.'},indent=2))
