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
def ground_mat(name,color_file,normal_file,tint):
    m=material(name,tint,.91);n=m.node_tree.nodes;link=m.node_tree.links;b=n.get('Principled BSDF')
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(R/'source'/color_file));link.new(tex.outputs['Color'],b.inputs['Base Color'])
    if (R/'source'/normal_file).exists():
        nt=n.new('ShaderNodeTexImage');nt.image=bpy.data.images.load(str(R/'source'/normal_file));nt.image.colorspace_settings.name='Non-Color'
        normal=n.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=1.1;link.new(nt.outputs['Color'],normal.inputs['Color']);link.new(normal.outputs['Normal'],b.inputs['Normal'])
    return m
ground=ground_mat('Continuous blended CC0 ground','ground-atlas.jpg','normal-atlas.jpg',(.1,.08,.05))
def trail(y):
    return 4*math.sin(y*.11)+1.8*math.sin(y*.21)
def h(x,y):
    return .5*noise.fractal(Vector((x*.12,y*.12,1.7)),1.1,2.,4)+1.4*math.exp(-((x-12)**2+(y-8)**2)/90)+5.0*math.exp(-((y-30)/13)**2)*(1-.6*math.exp(-((x-trail(y))/3.7)**2))+3.4*math.exp(-((abs(x)-25)/9)**2)-.23*math.exp(-(x-trail(y))**2/3)
N=221; span=68; verts=[(-span/2+span*i/(N-1),-span/2+span*j/(N-1),h(-span/2+span*i/(N-1),-span/2+span*j/(N-1))) for j in range(N) for i in range(N)]
faces=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(N-1) for i in range(N-1)]
mesh=bpy.data.meshes.new('Forest clearing terrain');mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new('Terrain',mesh);s.collection.objects.link(obj);mesh.materials.append(ground)
uvs=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
    p.use_smooth=True
    for li in p.loop_indices:
        v=mesh.vertices[mesh.loops[li].vertex_index].co;uvs.data[li].uv=((v.x+span/2)/span,(v.y+span/2)/span)
def import_template(path,cap=None,individual=False):
    prev=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path));bpy.context.view_layer.update()
    new=[o for o in bpy.data.objects if o not in prev];meshes=[o for o in new if o.type=='MESH']
    if not meshes:raise RuntimeError('No source meshes '+str(path))
    if individual:
        # Weld coincident split vertices before simplifying stone geometry, retaining loop UVs.
        import bmesh
        for o in meshes:
            bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005);bm.to_mesh(o.data);bm.free();o.data.update()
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
    singles=[]
    if individual:
        for data,world in templates:
            coords=[world@v.co for v in data.vertices]
            if not coords:continue
            mn=Vector([min(v[k] for v in coords) for k in range(3)])
            mx=Vector([max(v[k] for v in coords) for k in range(3)])
            if mx.z-mn.z>.001:
                singles.append(([(data,world)],Vector(((mn.x+mx.x)/2,(mn.y+mx.y)/2,mn.z)),mx.z-mn.z,len(data.loop_triangles)))
    for o in new:bpy.data.objects.remove(o,do_unlink=True)
    return singles if individual else (templates,center,height,count)
trees=[import_template(R/'source'/f'tree{i}.glb') for i in [0,1,2]]
spruce=import_template(R/'source/spruce.glb')
rock_variants=import_template(R/'source/rock_moss_set_01/model.gltf',12000,individual=True)
if not rock_variants:raise RuntimeError('No rock variants')
rocks=rock_variants[0]
ferns=import_template(R/'source/fern_02/model.gltf',800)
shrubs=import_template(R/'source/shrub_04/model.gltf',550)
for m in bpy.data.materials:
    if not m.use_nodes:continue
    nodes=m.node_tree.nodes; bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bs and ('needle' in m.name.lower() or 'leaf' in m.name.lower() or bs.inputs['Alpha'].is_linked):
        base=bs.inputs['Base Color'];em=bs.inputs['Emission Color'];bs.inputs['Emission Strength'].default_value=.12
        if base.is_linked:m.node_tree.links.new(base.links[0].from_socket,em)
        else:em.default_value=base.default_value
    for n in nodes:
        if n.type=='NORMAL_MAP' and m!=ground:n.inputs['Strength'].default_value=.65
def instance(asset,x,y,z,target,rot,label):
    templates,center,height,count=asset
    M=Matrix.Translation((x,y,z))@Matrix.Rotation(rot,4,'Z')@Matrix.Scale(target/height,4)@Matrix.Translation(-center)
    for k,(data,world) in enumerate(templates):
        o=bpy.data.objects.new(label+'_'+str(k),data);s.collection.objects.link(o);o.matrix_world=M@world
    return count
count=2*(N-1)**2;placed=0;lodcounts=[0,0,0];spruce_count=0
# Reserve space for the entire backdrop and for understory, before placing hero trees.
def add_tree(asset,x,y,height,label,limit=450000):
    global count,placed
    if abs(x-trail(y))<3.8:return False
    if count+asset[3]>limit:return False
    count+=instance(asset,x,y,h(x,y)-.03,height,rng.uniform(0,math.tau),label)
    placed+=1
    return True
for j in range(5):
    for i in range(14):
        x=-29+i*4.4+rng.uniform(-1.3,1.3);y=15+j*3.9+rng.uniform(-.9,.9)
        if add_tree(spruce,x,y,rng.uniform(8.2,14.0),f'Backdrop_spruce_{j}_{i}',340000):spruce_count+=1
hero=[(trail(-3)-5,-3,10.6),(trail(1)+5,1,11.4),(trail(5)-6,5,12.5),(trail(6)+5.8,6,10.5)]
for i,(x,y,height) in enumerate(hero):
    level=0 if i==0 else 1
    if add_tree(trees[level],x,y,height,f'Hero_pine_{i}_LOD{level}'):lodcounts[level]+=1
for j in range(8):
    for i in range(14):
        x=-28+i*4.2+rng.uniform(-1.3,1.3);y=-12+j*4.2+rng.uniform(-1.1,1.1)
        if abs(x-trail(y))<3.8 or (y<-4 and abs(x)<3.2):continue
        if min(math.hypot(x-a,y-b) for a,b,_ in hero)<2.8:continue
        if rng.random()<.42:
            if add_tree(spruce,x,y,rng.uniform(5.2,10.0),f'Spruce_{j}_{i}'):spruce_count+=1
        elif add_tree(trees[2],x,y,rng.uniform(8,13),f'Pine_{j}_{i}_LOD2'):lodcounts[2]+=1
if placed<60:raise RuntimeError('Too few trees')
props={'rocks':0,'ferns':0,'shrubs':0,'grass_tufts':0}
for kind,asset,num,lo,hi,limit in [('rocks',rocks,26,.16,.67,490000),('ferns',ferns,45,.28,.65,535000),('shrubs',shrubs,45,.3,.65,550000)]:
    for i in range(num):
        y=rng.uniform(-8,21);side=rng.choice([-1,1]);x=trail(y)+side*rng.uniform(1.9,10)
        if kind=='rocks':asset=rng.choice(rock_variants)
        if count+asset[3]>limit:break
        if abs(x-trail(y))<2.1:continue
        count+=instance(asset,x,y,h(x,y)-.06,rng.uniform(lo,hi),rng.uniform(0,math.tau),f'{kind}_{i:03d}')
        props[kind]+=1
if min(v for k,v in props.items() if k!='grass_tufts')<4:raise RuntimeError('Undergrowth budget exhausted '+str(props))
# Low-poly grass cards, using actual CC0 diffuse and alpha, clustered along trail.
gm=material('Grass CC0 cutout',(.14,.22,.06),.88)
gn=gm.node_tree.nodes;gl=gm.node_tree.links;bs=gn.get('Principled BSDF')
im=gn.new('ShaderNodeTexImage');im.image=bpy.data.images.load(str(R/'source/grass_rgba.png'));gl.new(im.outputs['Color'],bs.inputs['Base Color']);gl.new(im.outputs['Alpha'],bs.inputs['Alpha']);gl.new(im.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.14
# Three curved cards per tuft; alpha is derived from original photographed grass, not a solid polygon blade.
gv=[];gf=[];gu=[]
for j in range(3):
    ang=j*math.pi/3
    for k in range(4):
        t=k/3;w=.19*(1-.32*t);lean=.11*t*t
        for sign in [-1,1]:
            gv.append((sign*w*math.cos(ang)+lean*math.sin(ang),sign*w*math.sin(ang)-lean*math.cos(ang),t*.36))
            gu.append(((sign+1)/2,t))
    for k in range(3):
        q=j*8+k*2;gf.append((q,q+1,q+3,q+2))
gmesh=bpy.data.meshes.new('Grass tuft cards');gmesh.from_pydata(gv,[],gf);gmesh.update();gmesh.materials.append(gm);uv=gmesh.uv_layers.new()
for p in gmesh.polygons:
    for li in p.loop_indices:uv.data[li].uv=gu[gmesh.loops[li].vertex_index]
gmesh.calc_loop_triangles();gt=len(gmesh.loop_triangles)
for i in range(1800):
    y=rng.uniform(-13,26);x=trail(y)+rng.choice([-1,1])*rng.uniform(1.65,8)
    if math.sin(x*1.1+y*.65)+.6*math.sin(y*1.7-x*.8)<-.30:continue
    if count+gt>600000:break
    o=bpy.data.objects.new(f'Grass_{i:04d}',gmesh);s.collection.objects.link(o);o.location=(x,y,h(x,y)-.025);o.rotation_euler.z=rng.uniform(0,math.tau);o.scale=(rng.uniform(.6,1.4),)*3
    count+=gt;props['grass_tufts']+=1
if props['grass_tufts']<100:raise RuntimeError('Insufficient grass coverage')
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=48;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('Alpine atmosphere');w.use_nodes=True;s.world=w;n=w.node_tree.nodes;sky=n.new('ShaderNodeTexSky');sky.sky_type='NISHITA';sky.sun_elevation=math.radians(38);sky.sun_rotation=math.radians(135);sky.sun_disc=False;w.node_tree.links.new(sky.outputs['Color'],n.get('Background').inputs['Color']);n.get('Background').inputs['Strength'].default_value=.65
sun=bpy.data.lights.new('Warm sun','SUN');sun.energy=3.4;sun.angle=math.radians(4);o=bpy.data.objects.new('Warm sun',sun);s.collection.objects.link(o);o.rotation_euler=Vector((-.65,.42,-.69)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('Player view');o=bpy.data.objects.new('Player view',cam);s.collection.objects.link(o);s.camera=o;cam.clip_end=160
def render(name,loc,target,lens):
    o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=lens;s.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render('player-view.png',(trail(-10),-10,h(trail(-10),-10)+1.75),(trail(4),4,2.4),30)
render('tree-closeup.png',(trail(-5),-5,h(trail(-5),-5)+1.7),(trail(3)-3,3,2.1),32)
o.location=(trail(-10),-10,h(trail(-10),-10)+1.75);o.rotation_euler=(Vector((trail(4),4,2.4))-o.location).to_track_quat('-Z','Y').to_euler();cam.lens=30
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'forest-review.blend'))
bpy.ops.export_scene.gltf(filepath=str(out/'forest-review.glb'),export_format='GLB',export_image_format='JPEG',export_jpeg_quality=85,export_cameras=False,export_lights=False)
(out/'review.json').write_text(json.dumps({'source':'https://tevy.dev/models/scots-pine','ground':'https://polyhaven.com/a/forrest_ground_03','license':'CC0','triangles':count,'tree_count':placed,'lod_counts':lodcounts,'source_triangles':[t[3] for t in trees],'props':props,'spruce_count':spruce_count,'additional_sources':['https://polyhaven.com/a/rock_moss_set_01','https://polyhaven.com/a/fern_02','https://polyhaven.com/a/shrub_04','https://polyhaven.com/a/forest_leaves_02','https://polyhaven.com/a/forrest_ground_01','https://tevy.dev/models/norway-spruce','https://polyhaven.com/a/grass_medium_01'],'visual_approval':False,'notes':'68m forest, continuous 2K ground atlas and CC0 grass cards, winding trail with 3.8m tree-center exclusion. Actual canopy clearance and GLB lighting need review.'},indent=2))
