"""校园体量生成器。普通 Python 执行预检；Blender 后台执行建模、导出和重开检查。"""
import csv, json, math, re, sys
from pathlib import Path
from html import escape
from hashlib import sha256

NUM = '东_m 北_m 基底_m 宽_m 深_m 高_m 旋转_deg'.split()
COLS = ['编号','名称',*NUM,'层数','平面依据','高度依据','入口备注']
def require(q, message):
    if not q: raise ValueError(message)

def nums(seq, n, where):
    require(isinstance(seq, (tuple,list)) and len(seq)==n, f'{where}: 需要 {n} 个数字')
    try: vals = [float(x) for x in seq]
    except (ValueError,TypeError): raise ValueError(where+': 请填数字，单位写在表头')
    require(all(math.isfinite(v) for v in vals), where+': 数值必须有限')
    return vals

def polygon(seq, where):
    require(isinstance(seq,list),where+' 应是点列')
    pts=[nums(row,2,where) for row in seq]
    if pts and pts[0]==pts[-1]: pts.pop()
    require(len(pts)>=3,where+' 至少需要 3 个点')
    area=sum(x*v-y*u for (x,y),(u,v) in zip(pts,pts[1:]+pts[:1]))
    require(abs(area)>0.00001 and len({tuple(p) for p in pts})==len(pts),where+' 面积为零或存在重复点')
    return pts if area>0 else pts[::-1]

def corners(b):
    a=math.radians(b['angle']); c,s=math.cos(a), math.sin(a)
    return [(b['x']+u*b['w']*c/2-v*b['d']*s/2,b['y']+u*b['w']*s/2+v*b['d']*c/2)
            for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]

def load(src):
    meta=json.loads((src/'场地.json').read_text('utf-8-sig'))
    require(meta.get('单位')=='m','请先把坐标换算为米，单位填 m')
    require(all(str(meta.get(k) or '').strip() for k in ('校区','原点')),'场地.json 须填写校区和原点')
    border=polygon(meta['校界'],'校界') if meta.get('校界') else []
    roads=[nums(r,5,f'道路 {i}') for i,r in enumerate(meta.get('道路',[]),1)]
    for i,(x,y,X,Y,w) in enumerate(roads,1):
        require(w>0 and math.hypot(X-x,Y-y)>0,f'道路 {i} 长度和宽度必须大于零')
    zones=[(str(z['名称']),polygon(z['点列'],str(z['名称']))) for z in meta.get('场地',[])]
    buildings=[]; ids=set()
    with (src/'建筑.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        require(set(COLS)<=set(reader.fieldnames or []),'建筑.csv 缺少表头，请从空白项目复制')
        for row in reader:
            loc='建筑.csv 第 %d 行：'%reader.line_num
            if all(not (v or '').strip() for k,v in row.items() if k): continue
            require(None not in row,loc+'列数错误，含英文逗号的文本请加双引号')
            row={k:(v or '').strip() for k,v in row.items()}
            key=row['编号']
            require(re.fullmatch(r'B[0-9]{2,5}',key) and key not in ids, loc+'编号须如 B01 且唯一：'+key)
            ids.add(key)
            require(all(row[k] for k in ('名称','平面依据','高度依据')),loc+'请填名称、平面依据、高度依据；占位也要注明')
            x,y,z,w,d,h,angle=nums([row[k] for k in NUM],7,loc)
            require(min(w,d,h)>0,loc+'宽、深、高必须为正')
            require(not row['层数'] or (row['层数'].isdigit() and int(row['层数'])>0),loc+'层数填正整数或留空')
            buildings.append(dict(id=key,name=row['名称'],x=x,y=y,z=z,w=w,d=d,h=h,angle=angle,
                         levels=row['层数'] or '待核',plan=row['平面依据'],height=row['高度依据'],note=row['入口备注'] or '待核'))
    require(buildings,'建筑.csv 没有体量数据。请先填写至少一行。')
    pts=list(border)+[pt for b in buildings for pt in corners(b)]+[pt for _,p in zones for pt in p]
    for x,y,X,Y,w in roads: pts.extend([(x,y),(X,Y)])
    xs,ys=zip(*pts); bounds=(min(xs), min(ys), max(xs), max(ys))
    return dict(title=meta['校区'],origin=meta['原点'],buildings=buildings,border=border,roads=roads,zones=zones,bounds=bounds)

def draw(data,path):
    x0,y0,x1,y1=data['bounds']; sc=min(722/(x1-x0),1040/(y1-y0))
    def xx(x):return 405+(x-(x0+x1)/2)*sc
    def yy(y):return 644-(y-(y0+y1)/2)*sc
    rows=data['buildings']; n=len(rows); height=max(1270,226+30*n)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1260" height="{height}" viewBox="0 0 1260 {height}">',
         '<style>text{font-family:"Microsoft YaHei","PingFang SC",sans-serif;fill:#183832}.mute{fill:#53716c}.id{fill:#fff;font-family:Consolas,monospace;font-weight:bold}</style>',
         '<rect width="100%" height="100%" fill="#f6f6ef"/>',
         '<path fill="#163f38" d="M0 0H1260V88H0Z"/>',
         f'<text x="36" y="54" font-size="29" font-weight="bold" style="fill:white">{escape(data["title"])}</text>',
         f'<text x="1224" y="53" text-anchor="end" style="fill:#d6e7df" font-size="18">体量校对图　/　{n:02} 组　·　北向上</text>',
         '<rect x="28" y="108" width="754" height="1070" rx="9" fill="#fff"/>',
         '<path d="M51 179 L63 137 L75 179 L63 169Z" fill="#183832"/><text x="56" y="134" font-size="18">N</text>']
    def poly(pts,fill,stroke='none'):
        coords=' '.join('%.2f,%.2f'%(xx(x),yy(y)) for x,y in pts)
        svg.append(f'<polygon points="{coords}" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')
    if data['border']:poly(data['border'],'#e0e9db','#80a391')
    for i,(name,pts) in enumerate(data['zones']):poly(pts,'#b8d2c4' if i%2 else '#d7b998')
    for x,y,X,Y,w in data['roads']:
        svg.append(f'<path d="M{xx(x)} {yy(y)}L{xx(X)} {yy(Y)}" stroke="#fcfbf5" stroke-width="{w*sc}" stroke-linecap="round"/>')
    svg.append('<text x="818" y="136" font-size="16" class="mute">编号　　　楼栋 / 分翼</text><text x="1222" y="136" font-size="16" text-anchor="end" class="mute">模型高度 / m</text>')
    for i,b in enumerate(rows):
        col='#235c53'; x=xx(b['x']); y=yy(b['y']); r=171+30*i; key=b['id']
        poly(corners(b),col,'#fff')
        svg.extend([f'<rect x="{x-13}" y="{y-7}" width="26" height="14" rx="2" fill="{col}"/>',
          f'<text x="{x}" y="{y+4}" font-size="12" class="id" text-anchor="middle">{key}</text>',
          f'<path d="M818 {r-23}h407" stroke="#d8e0d4"/>',
          f'<text x="818" y="{r}" font-size="16" class="mute">{key}</text>',
          f'<text x="889" y="{r}" font-size="16">{escape(b["name"][:15])}</text>',
          f'<text x="1222" y="{r}" text-anchor="end" font-size="16">{b["h"]:g}</text>'])
    length=10**math.floor(math.log10(135/sc))
    for f in [5,2,1]:
        if length*f*sc<=145: length*=f;break
    svg.extend([f'<path stroke="#183832" stroke-width="3" fill="none" d="M45 1190v9h{length*sc}v-9"/>',
      f'<text x="{55+length*sc}" y="1201" font-size="14">{length:g} m</text>',
      f'<text x="45" y="1236" font-size="16">原点：{escape(str(data["origin"]))}　｜　东 +X　北 +Y　上 +Z</text>',
      f'<text x="1222" y="{height-32}" class="mute" text-anchor="end" font-size="14">按台账生成 · 仅供视觉校对，不代表实测</text></svg>'])
    path.write_text('\n'.join(svg),encoding='utf-8')

def build(data,out):
    import bpy
    from mathutils import Vector
    require(bpy.app.background,'仅在独立 Blender 后台进程中运行')
    require(not bpy.data.filepath,'请用 --factory-startup 启动，不加载现有工程')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.unit_settings.system='METRIC'; sc.unit_settings.scale_length=1
    sc['校区']=data['title'];sc['原点']=data['origin'];sc['坐标']='东+X 北+Y 上+Z；米'
    def group(name):
        co=bpy.data.collections.new(name); sc.collection.children.link(co); return co
    site=group('01_场地'); mass=group('02_体量'); cams=group('03_相机与光照')
    def mat(name,c):
        m=bpy.data.materials.new(name); m.diffuse_color=(*c,1); m.roughness=.92; return m
    ground=mat('地块',(.48,.56,.50)); road=mat('路网',(.29,.35,.36)); sports=[mat('运动区',(.59,.47,.37)),mat('内场',(.33,.50,.43))]
    clay=mat('主体白模',(.87,.88,.85))
    def mesh(name,vs,fs,material,collection):
        me=bpy.data.meshes.new(name); me.from_pydata(vs,[],fs); me.update()
        obj=bpy.data.objects.new(name,me); collection.objects.link(obj); me.materials.append(material)
        return obj
    def flat(name,pts,z,material):
        return mesh(name,[(x,y,z) for x,y in pts],[tuple(range(len(pts)))],material,site)
    # Stack intersecting patches, not every patch in the scene. Near-coplanar
    # faces at hundreds of metres from the camera otherwise cause dark stripes.
    patches=[]
    if data['border']:patches.append(('校界地块',data['border'],ground))
    for i,(x,y,X,Y,w) in enumerate(data['roads'],1):
        t=w/2/math.hypot(X-x,Y-y); a,b=-(Y-y)*t,(X-x)*t
        patches.append(('R%03d'%i,[(x-a,y-b),(X-a,Y-b),(X+a,Y+b),(x+a,y+b)],road))
    for i,(name,pts) in enumerate(data['zones']):patches.append(('S%03d_'%(i+1)+name,pts,sports[i%2]))
    stacked=[]
    for name,pts,material in reversed(patches):
        xs,ys=zip(*pts);l,r,b,t=min(xs),max(xs),min(ys),max(ys)
        layer=1+max((k for L,R,B,T,k in stacked if l<=R and r>=L and b<=T and t>=B),default=-1)
        stacked.append((l,r,b,t,layer))
        flat(name,pts,-.008*layer,material)
    for b in data['buildings']:
        w,d,h=b['w']/2,b['d']/2,b['h']
        v=[(x,y,z) for z in (0,h) for x,y in [(-w,-d),(w,-d),(w,d),(-w,d)]]
        f=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        ob=mesh(b['id']+'_'+b['name'],v,f,clay,mass)
        ob.location=(b['x'],b['y'],b['z']);ob.rotation_euler.z=math.radians(b['angle'])
        for k in ['id','name','levels','plan','height','note']: ob[k]=b[k]
        ob['height_m']=h
    x0,y0,x1,y1=data['bounds']; side=max(x1-x0,y1-y0,max(abs(b['z'])+b['h'] for b in data['buildings']))
    aim=Vector(((x0+x1)/2,(y0+y1)/2,0))
    def cam(name,offset,scale):
        ca=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,ca); cams.objects.link(ob)
        ob.location=aim+Vector(offset)*side;ob.rotation_euler=(-Vector(offset)).to_track_quat('-Z','Y').to_euler() if offset[0] else (0,0,0)
        ca.type='ORTHO'; ca.ortho_scale=scale*side; ca.clip_end=max(2000,10*side); ca.clip_start=.01
        return ob
    cam('C01_正射北向上',(0,0,3),1.12);sc.camera=cam('C02_鸟瞰',(-1.45,-.81,1.62),1.50)
    camera=sc.camera
    bpy.context.view_layer.update()
    points=[o.matrix_world @ v.co for o in list(site.objects)+list(mass.objects) for v in o.data.vertices]
    inv=camera.matrix_world.inverted()
    u,v,_=zip(*(inv @ p for p in points))
    camera.data.ortho_scale=1.12*max(max(u)-min(u),max(v)-min(v))
    camera.location+=camera.rotation_euler.to_matrix() @ Vector(((min(u)+max(u))/2,(min(v)+max(v))/2,0))
    sun=bpy.data.lights.new('太阳','SUN');sun.energy=3.4; sun.angle=.09
    lamp=bpy.data.objects.new('太阳',sun);cams.objects.link(lamp);lamp.rotation_euler=(.83,.46,.38)
    sc.world=bpy.data.worlds.new('天光');sc.world.color=(.88,.93,.95)
    sc.render.engine='CYCLES';sc.cycles.samples=8;sc.render.resolution_x=sc.render.resolution_y=1200;sc.render.resolution_percentage=100
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active; sp.clip_end=max(side*15,3000);sp.region_3d.view_distance=side*1.25;sp.region_3d.view_location=aim
                sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
                sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True
    blend=out/'体量白模.blend';glb=out/'体量白模.glb'
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',export_extras=True,export_cameras=False,export_lights=False)
    # Re-open each saved asset independently; check that IDs, dimensions and orientation survived export.
    def verify(label):
        actual=[o for o in bpy.context.scene.objects if o.get('id') and o.type=='MESH']
        idx={o['id']:o for o in actual}
        require(len(idx)==len(actual)==len(data['buildings']),label+' 编号统计不一致')
        for b in data['buildings']:
            ob=idx[b['id']]
            pts=[ob.matrix_world @ v.co for v in ob.data.vertices]
            expected=[Vector((x,y,z)) for x,y in corners(b) for z in (b['z'],b['z']+b['h'])]
            require(pts and all(min((v-q).length for v in pts)<.002 for q in expected),label+' 坐标回读异常：'+b['id'])
        return f'{label}：{len(idx)} 组 ID 与体量角点均回读一致（数值容差 0.002 m，非实测精度）'
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
    result=[verify('BLEND')]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    result.append(verify('GLB'))
    return result

def main():
    inside='--' in sys.argv
    args=sys.argv[sys.argv.index('--')+1:] if inside else sys.argv[1:]
    require(len(args)==(2 if inside else 1),'预检：python campus.py 项目目录；生成：blender -b --factory-startup --python-exit-code 1 -P campus.py -- 项目目录 新输出目录')
    src=Path(args[0]).resolve();data=load(src)
    info=f"{data['title']} | 建筑组 {len(data['buildings'])} | 道路段 {len(data['roads'])} | 场地面 {len(data['zones'])} | 校界点 {len(data['border'])}"
    print(info,flush=True)
    if not inside: return
    out=Path(args[1]).resolve()
    out.mkdir(parents=True,exist_ok=False)
    draw(data,out/'编号总图.svg')
    results=build(data,out)
    notes=[info,'坐标：米，东 +X，北 +Y，上 +Z。原点：'+data['origin'],*results,
        '此为场地与矩形体量，不含窗门、树木、碰撞或写实材质。层数和入口只作元数据。',
        '待人工复核：楼号/照片、道路连通、叠图偏差、进门视线、朝向、相邻体块接缝。','输入摘要 SHA-256：']
    for f in ['建筑.csv','场地.json']: notes.append(f+'  '+sha256((src/f).read_bytes()).hexdigest())
    (out/'回读检查.txt').write_text('\n'.join(notes)+'\n',encoding='utf-8-sig')
    print('CAMPUS_OK '+' / '.join(results),flush=True)

if __name__=='__main__':main()
