"""Create a non-destructive, editable V5-style copy from a Campus Model white model.
Requires Blender 4.5 in background; all inputs are local. No texture service required.
"""
from pathlib import Path
from hashlib import sha256
import sys, os, argparse, math, json, tempfile, shutil, struct, zlib
from collections import Counter,defaultdict

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
import bpy
import numpy as np
from mathutils import Vector
import campus
import patina_rules as rules
import patina_nodes as shaders
from patina_wear import atlas,ground

LOOK=HERE.parent/'assets/look'
def digest(f):
    h=sha256()
    with Path(f).open('rb') as stream:
        for b in iter(lambda:stream.read(2**20),b''):h.update(b)
    return h.hexdigest()

def write_png(path,pixels):
    """Lossless RGB, bottom row first input. Avoid quantizing linear mask values as sRGB."""
    H,W,C=pixels.shape
    assert C==3 and pixels.dtype==np.uint8
    def chunk(f,name,b):
        f.write(struct.pack('>I',len(b)));f.write(name);f.write(b)
        f.write(struct.pack('>I',zlib.crc32(b,zlib.crc32(name)) & 0xffffffff))
    with path.open('wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        chunk(f,b'IHDR',struct.pack('>2I5B',W,H,8,2,0,0,0))
        co=zlib.compressobj(3)
        for offset in range(0,H,48):
            data=b''.join(b'\0'+row.tobytes() for row in pixels[::-1][offset:offset+48])
            part=co.compress(data)
            if part:chunk(f,b'IDAT',part)
        chunk(f,b'IDAT',co.flush());chunk(f,b'IEND',b'')

def load_packed(file,color='Non-Color'):
    image=bpy.data.images.load(str(file),check_existing=False)
    image.colorspace_settings.name=color
    image.pack()
    image.filepath='//look/'+file.name
    return image

def reset_browser():
    # Clear Blender's per-screen last-visited directories, including unused bytes.
    for im in bpy.data.images:
        if im.source!='FILE' or not im.packed_file:continue
        name='//look/'+im.name.replace('/', '_').replace(chr(92), '_')
        # Native path buffers may retain bytes after the first NUL. Overwrite
        # the full buffer before assigning a short path, on in-memory copies only.
        im.filepath_raw='/'*1022
        im.filepath_raw=name
        for blob in im.packed_files:
            blob.filepath='/'*1022
            blob.filepath=name
    for screen in bpy.data.screens:
        for a in screen.areas:
            for sp in a.spaces:
                if sp.type=='FILE_BROWSER' and sp.params:
                    sp.params.directory=b'/'*1022
                    sp.params.directory=b'//'

def check_geometry(sc,rows):
    parent={}
    counts=defaultdict(dict)
    for ob in sc.objects:
        if ob.type!='MESH':continue
        if ob.get('id'):
            k=ob['id']
            if k in parent:raise ValueError('主体重复：'+k)
            parent[k]=ob
        if ob.get('building'):
            sub=ob['building'];tag=ob['part']
            if not ob.parent or ob.parent.get('id')!=sub or tag in counts[sub]:
                raise ValueError('细节与楼栋归属错误：'+ob.name)
            counts[sub][tag]=sum(len(f.vertices)-2 for f in ob.data.polygons)
    if set(parent)!={r['id'] for r in rows}:raise ValueError('台账与工程编号不一致')
    for b in rows:
        ob=parent[b['id']]
        verts=[ob.matrix_world @ v.co for v in ob.data.vertices]
        ref=[Vector((x,y,z)) for x,y in campus.corners(b) for z in (b['z'],b['z']+b['h'])]
        if not all(min((v-q).length for v in verts)<.002 for q in ref):raise ValueError('主体角点不符：'+ob.name)
    return dict(counts)

def assign(scene,src,loc,opts):
    recipes=shaders.configure(LOOK,src,loc)
    mats={}
    def mat(name):
        if name not in mats:
            m=bpy.data.materials.new(name);m.use_nodes=True
            r=dict(recipes[name]);r['gain']=min(2.,r['gain']*opts['age'])
            shaders.apply(m,r)
            m['用途']=name;m['相对旧化']=opts['age']
            mats[name]=m
        return mats[name]
    for o in sorted(scene.objects,key=lambda o:o.name):
        if o.type!='MESH':continue
        key=o.get('id') or o.get('building')
        owner=o.parent if o.get('building') else o
        tag=o.get('part','')
        if key:label=rules.choice(owner.get('kind','体量'),tag,opts['walls'].get(key))
        else:label=rules.site_material(o.name)
        me=o.data;me.materials.clear()
        if tag=='窗玻璃':
            for j in range(8):me.materials.append(mat(rules.GLASS+'%02d'%j))
            # One glass tint per solid window, never six random colors per cuboid.
            rng=np.random.default_rng(rules.seed_of(o.name,opts['seed']))
            series=np.repeat(rng.integers(0,8,(len(me.polygons)+5)//6,dtype='i'),6)[:len(me.polygons)]
            me.polygons.foreach_set('material_index',np.ascontiguousarray(series,'i'))
        else:
            me.materials.append(mat(label))
        me.update()
    return recipes,mats

def light(sc,library):
    sky=bpy.data.worlds.new('天穹 | 柔光');sky.use_nodes=True;sc.world=sky
    nt=sky.node_tree;bg=next(n for n in nt.nodes if n.type=='BACKGROUND')
    env=nt.nodes.new('ShaderNodeTexEnvironment');env.location=(-550,100)
    env.image=load_packed(library/'sky.hdr','Linear Rec.709')
    nt.links.new(env.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=.955
    lamps=[o for o in sc.objects if o.type=='LIGHT']
    if not lamps:
        o=bpy.data.objects.new('午后 • 平行光',bpy.data.lights.new('太阳','SUN'));sc.collection.objects.link(o);lamps=[o]
    for lamp in lamps[1:]:lamp.hide_render=True
    sun=lamps[0];sun.name='午后 • 平行光';sun.location=(0,32,170)
    sun.data.type='SUN';sun.rotation_euler=(.821994364,-.00000005,-2.187093258)
    sun.data.color=(1,.917,.792);sun.data.energy=4.29;sun.data.angle=.02234021388
    sc.render.engine='CYCLES'
    cy=sc.cycles;cy.device='CPU';cy.samples=48;cy.seed=221;cy.use_animated_seed=False
    cy.max_bounces=7;cy.diffuse_bounces=3;cy.glossy_bounces=3;cy.transmission_bounces=4
    cy.transparent_max_bounces=9;cy.adaptive_threshold=.026;cy.adaptive_min_samples=0
    cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE'
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.105;sc.view_settings.gamma=1
    sc.render.resolution_x=2560;sc.render.resolution_y=1600;sc.render.resolution_percentage=100
    sc.render.film_transparent=False;sc.render.image_settings.file_format='PNG';sc.render.use_stamp=False
    sc.render.filepath='//render/'
    if hasattr(sc.render,'use_stamp_filename'):sc.render.use_stamp_filename=False
    # The original white scene used square cameras; compensate for the 16:10 gate.
    for ob in sc.objects:
        if ob.type=='CAMERA' and ob.data.type=='ORTHO':
            ob.data.ortho_scale*=1.6
    sc['渲染预设']='Cycles / 48 spp / AgX / OIDN / 2560 × 1600'
    sc['旧化说明']='红：积尘潮痕，绿：氧化土色，蓝：磨亮褪色。污渍由当前模型计算，不是现场测绘。'

def fixed_views(sc,rows):
    """Provide inspectable cameras without hard-coded campus IDs or world coordinates."""
    col=bpy.data.collections.new('05_表面近景')
    sc.collection.children.link(col)
    made=[]
    preferred=[]
    for typ in ('教学楼','宿舍','食堂'):
        group=[b for b in rows if b['kind']==typ]
        if group:preferred.append(max(group,key=lambda b:b['w']*b['d']*b['h']))
    if not preferred:preferred=rows[:1]
    for b in preferred:
        root=next(o for o in sc.objects if o.get('id')==b['id'])
        for mode in ('正门','窗带','屋顶'):
            side=b['doors'][0];v={'南':(0,-1,0),'北':(0,1,0),'西':(-1,0,0),'东':(1,0,0)}[side]
            normal=Vector(v);tangent=Vector((-v[1],v[0],0))
            span=b['d'] if v[1] else b['w']
            width=b['w'] if v[1] else b['d']
            focus=normal*(span*.5)
            if mode=='正门':
                focus.z=min(b['h']*.46,2.4);reach=min(14,max(7,width*.21));eye=focus+normal*reach+tangent*(-reach*.28);eye.z=1.72
            elif mode=='窗带':
                focus.z=b['h']*.56;focus+=tangent*(width*.21);reach=min(13,max(6,width*.165))
                eye=focus+normal*reach-tangent*(reach*.62);eye.z+=reach*.12
            else:
                focus=Vector((0,0,b['h']+.15));eye=focus+normal*(span*.52)+tangent*(width*.38)
                eye.z+=max(width,span)*.63
            p=root.matrix_world @ eye;t=root.matrix_world @ focus
            cam=bpy.data.cameras.new(b['id']+' · '+mode);cam.lens=36 if mode!='屋顶' else 29
            cam.clip_start=.06;cam.clip_end=5000
            ob=bpy.data.objects.new('细看 · '+cam.name,cam);col.objects.link(ob)
            ob.location=p;ob.rotation_euler=(t-p).to_track_quat('-Z','Y').to_euler()
            made.append(ob.name)
    return made

def material_audit(scene):
    mats={m for ob in scene.objects if ob.type=='MESH' for m in ob.data.materials if m}
    imgs=[im for im in bpy.data.images if im.source=='FILE' and im.users]
    if not imgs or not all(i.packed_file for i in imgs):raise ValueError('工程含外部未打包贴图')
    for m in mats:
        if not m.use_nodes:raise ValueError('有材质未启用节点：'+m.name)
        shader=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        if not all(shader.inputs[n].is_linked for n in ('Base Color','Normal','Roughness')):
            raise ValueError('缺少 PBR 通道：'+m.name)
        group=next(n for n in m.node_tree.nodes if n.type=='GROUP')
        if not any(n.type=='NORMAL_MAP' and n.uv_map=='V5_METRE' for n in group.node_tree.nodes):
            raise ValueError('法线缺失：'+m.name)
    meshes=[o.data for o in scene.objects if o.type=='MESH']
    if not all('V5_METRE' in m.uv_layers and 'V5_WEAR' in m.uv_layers for m in meshes):
        raise ValueError('双 UV 检查未通过')
    return dict(materials=len(mats),packed=len(imgs),dual_uv=len(meshes),
                channels=['Base Color','Roughness','Normal'])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--base',type=Path,help='Pre-existing v0.2.0 massing .blend, same project.')
    ap.add_argument('--age',type=float);ap.add_argument('--atlas',type=int);ap.add_argument('--seed',type=int)
    ap.add_argument('--library',choices=['auto','local','portable'],default='auto')
    ap.add_argument('--no-viewer',action='store_true')
    ap.add_argument('--plain-geometry',action='store_true',help='Do not add curtain, base or seam plates')
    arg=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    campus.require(bpy.app.background and not bpy.data.filepath,'请以 Blender --background --factory-startup 运行')
    proj=arg.project.resolve();out=arg.output.resolve()
    if out.exists():raise FileExistsError('请使用新的输出目录：'+str(out))
    data=campus.load(proj);rows=data['buildings']
    opts=rules.options(proj,{b['id'] for b in rows},arg.age,arg.seed,arg.atlas)
    library,preset=rules.resolve_library(LOOK,arg.library)
    if arg.base:
        white=arg.base.resolve(strict=True)
        if not white.is_file() or white.suffix.lower()!='.blend':raise ValueError('工作副本应为 .blend')
        white_hash=digest(white)
    out.mkdir(parents=True)
    campus.draw(data,out/'编号总图.svg')
    if not arg.base:
        stage=out/'白模'
        stage.mkdir()
        results=campus.build(data,stage)
        (stage/'回读检查.txt').write_text('\n'.join(results)+'\n',encoding='utf-8-sig')
        shutil.copyfile(out/'编号总图.svg',stage/'编号总图.svg')
        white=stage/'体量白模.blend';white_hash=digest(white)
    bpy.ops.wm.open_mainfile(filepath=str(white),load_ui=True,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.edit.use_global_undo=False
    sc=bpy.context.scene;bpy.context.view_layer.update()
    original=check_geometry(sc,rows)
    additions={}
    if not arg.plain_geometry:
        from patina_detail import trims
        additions=trims(sc,rows,opts['seed'])
        updated=check_geometry(sc,rows)
        if any(updated[k].get(n)!=v for k,t in original.items() for n,v in t.items()):
            raise ValueError('原始构件发生变化')
        original=updated
    with tempfile.TemporaryDirectory(prefix='campus-render-') as td:
        tmp=Path(td)
        pixels,counts=atlas(sc,opts)
        print('WEAR',counts,flush=True)
        write_png(tmp/'fixings.png',pixels)
        # Smaller PBR fallback to help non-Blender viewers retain anchor shading.
        from patina_gltf import export_pbr,save_ao
        save_ao(pixels,tmp/'masked.png',opts['age'],write_png)
        del pixels
        soil=ground(sc,opts['seed'])
        write_png(tmp/'ground.png',soil)
        save_ao(soil,tmp/'soil.png',opts['age'],write_png)
        images={k:load_packed(tmp/(k+'.png')) for k in ('fixings','ground')}
        recipes,mats=assign(sc,library,images,opts)
        light(sc,library)
        cam_names=fixed_views(sc,rows)
        sc['Campus Model']='v0.3.0';sc['岁月痕迹']=opts['age'];sc['纹理预设']=preset
        sc['材质调整']='材质节点 → V5 → 岁月痕迹。V5_METRE 为米制纹理，V5_WEAR 为局部污渍/窗格。'
        reset_browser()
        bpy.context.view_layer.update()
        dest=out/'校园写实.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
        bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
        sc=bpy.context.scene
        a=material_audit(sc)
        if check_geometry(sc,rows)!=original:raise ValueError('BLEND 构件有变化')
        print('NATIVE',a,flush=True)
        report=dict(version='0.3.0',source_sha256=white_hash,options=opts,profile=preset,
                    buildings=len(rows),detailed=len(original),wear=counts,look=a,views=cam_names,trim=additions,
                    input={name:digest(proj/name) for name in ('场地.json','建筑.csv','材质.json') if (proj/name).is_file()})
        g=export_pbr(sc,recipes,library,opts,tmp,out/'校园写实.glb',write_png)
        report['glb']=g
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(out/'校园写实.glb'))
        if check_geometry(bpy.context.scene,rows)!=original:raise ValueError('GLB 构件有变化')
        if white_hash!=digest(white):raise RuntimeError('输入文件发生变更')
        if not arg.no_viewer:
            from patina_viewer import write_viewer
            write_viewer(data,out,report,original)
        report['sha256']={p.name:digest(p) for p in sorted(out.iterdir()) if p.is_file()}
        (out/'材质核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        lines=[data['title']+' · Campus Model v0.3.0',f"BLEND 与 GLB 均重开：{len(rows)} 组主体，{len(original)} 组细化，ID、体量角点与构件三角面数相符。",
               f"材质库 {preset}；{a['materials']} 种节点材质，{a['packed']} 张内嵌图像；双 UV 网格 {a['dual_uv']} 个。",
               '独立可选面层：'+str(additions),
               f"旧化强度 {opts['age']:g}，种子 {opts['seed']}；局部磨损 {counts['islands']} 个表面，{counts['windows']} 处窗下水痕，{counts['ac']} 处外机。",
               'Cycles · 2560×1600 · 48 samples · AgX · OpenImageDenoise。GLB 为实时近似，玻璃视差和动态反射以 BLEND 为准。',
               '磨损来自参数化模拟，并非现场测绘。构件校验不代表通行或碰撞测试。']
        (out/'回读检查.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8-sig')
        print('PATINA_OK',preset,len(rows),len(original),a['materials'],flush=True)

if __name__=='__main__':main()
