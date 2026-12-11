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
tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(R/'source/ground.jpg'));uv=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeVectorMath');mapping.operation='SCALE';mapping.inputs[3].default_value=12;link.new(uv.outputs['UV'],mapping.inputs[0]);link.new(mapping.outputs[0],tex.inputs['Vector']);link.new(tex.outputs['Color'],b.inputs['Base Color'])
if (R/'source/normal.jpg').exists():
    nt=n.new('ShaderNodeTexImage');nt.image=bpy.data.images.load(str(R/'source/normal.jpg'));nt.image.colorspace_settings.name='Non-Color';link.new(mapping.outputs[0],nt.inputs['Vector']);normal=n.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.8;link.new(nt.outputs['Color'],normal.inputs['Color']);link.new(normal.outputs['Normal'],b.inputs['Normal'])
def h(x,y):
    return .34*noise.fractal(Vector((x*.12,y*.12,1.7)),1.1,2.,4)+.75*math.exp(-((x-11)**2+(y-8)**2)/90)-.16*math.exp(-(x-.7*math.sin(y*.2))**2/3)
N=161; span=48; verts=[(-span/2+span*i/(N-1),-span/2+span*j/(N-1),h(-span/2+span*i/(N-1),-span/2+span*j/(N-1))) for j in range(N) for i in range(N)]
faces=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(N-1) for i in range(N-1)]
mesh=bpy.data.meshes.new('Forest clearing terrain');mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new('Terrain',mesh);s.collection.objects.link(obj);mesh.materials.append(ground)
uvs=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
    p.use_smooth=True
    for li in p.loop_indices:
        v=mesh.vertices[mesh.loops[li].vertex_index].co;uvs.data[li].uv=((v.x+span/2)/span,(v.y+span/2)/span)
def import_template(path):
    prev=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path));bpy.context.view_layer.update()
    new=[o for o in bpy.data.objects if o not in prev];meshes=[o for o in new if o.type=='MESH']
    if not meshes:raise RuntimeError('No source meshes '+str(path))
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
def instance(asset,x,y,z,target,rot,label):
    templates,center,height,count=asset
    M=Matrix.Translation((x,y,z))@Matrix.Rotation(rot,4,'Z')@Matrix.Scale(target/height,4)@Matrix.Translation(-center)
    for k,(data,world) in enumerate(templates):
        o=bpy.data.objects.new(label+'_'+str(k),data);s.collection.objects.link(o);o.matrix_world=M@world
    return count
count=2*(N-1)**2;placed=0;lodcounts=[0,0,0]
points=[(-5,2,7.6),(6,3,8.4),(-4,-1,6.5),(8,0,7.2)]
for j in range(8):
    for i in range(8):
        x=-20+i*5.7+rng.uniform(-1.8,1.8);y=-17+j*5.4+rng.uniform(-1.7,1.7)
        if abs(x-.7*math.sin(y*.2))<2.8 or (y<-1 and abs(x)<5):continue
        if min(math.hypot(x-a,y-b) for a,b,_ in points)<2.8:continue
        points.append((x,y,rng.uniform(5.2,10.5)))
for x,y,target in sorted(points,key=lambda p:math.hypot(p[0],p[1]+9)):
    d=math.hypot(x,y+9);pref=0 if d<10 else 1 if d<19 else 2
    for level in range(pref,3):
        if count+trees[level][3]<=600000:
            count+=instance(trees[level],x,y,h(x,y),target,rng.uniform(0,math.tau),f'Pine_{placed:03d}_LOD{level}')
            placed+=1;lodcounts[level]+=1;break
if placed<8:raise RuntimeError('Too few real tree instances')
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('Alpine atmosphere');w.use_nodes=True;s.world=w;n=w.node_tree.nodes;sky=n.new('ShaderNodeTexSky');sky.sky_type='NISHITA';sky.sun_elevation=math.radians(23);sky.sun_rotation=math.radians(135);sky.sun_disc=False;w.node_tree.links.new(sky.outputs['Color'],n.get('Background').inputs['Color']);n.get('Background').inputs['Strength'].default_value=.35
sun=bpy.data.lights.new('Warm sun','SUN');sun.energy=2.7;sun.angle=math.radians(3);o=bpy.data.objects.new('Warm sun',sun);s.collection.objects.link(o);o.rotation_euler=Vector((.6,.6,-.5)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('Player view');o=bpy.data.objects.new('Player view',cam);s.collection.objects.link(o);s.camera=o;cam.clip_end=160
def render(name,loc,target,lens):
    o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=lens;s.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render('player-view.png',(1,-9,h(1,-9)+1.75),(0,9,2.3),29)
render('tree-closeup.png',(-1,-4,2.4),(-5,2,3.4),35)
o.location=(1,-9,h(1,-9)+1.75);o.rotation_euler=(Vector((0,9,2.3))-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=29
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'forest-review.blend'))
bpy.ops.export_scene.gltf(filepath=str(out/'forest-review.glb'),export_format='GLB',export_cameras=False,export_lights=False)
(out/'review.json').write_text(json.dumps({'source':'https://tevy.dev/models/scots-pine','ground':'https://polyhaven.com/a/forrest_ground_03','license':'CC0','triangles':count,'tree_count':placed,'lod_counts':lodcounts,'source_triangles':[t[3] for t in trees],'visual_approval':False,'notes':'New compact 48m benchmark, not previous Alpine world. Shader mapping may differ in GLB.'},indent=2))
