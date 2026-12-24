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

def style(row):
    name=row['名称']
    kind=row.get('类型','') or next((k for k,words in [
        ('食堂',('食堂','餐厅')),('宿舍',('宿舍','学生公寓')),
        ('教学楼',('教学楼','教学主楼'))] if any(w in name for w in words)),'体量')
    require(kind in ('体量','教学楼','食堂','宿舍'),'类型应为教学楼、宿舍、食堂或体量')
    faces=row.get('门向','') or '南'
    require(set(faces)<=set('南北东西') and len(set(faces))==len(faces),'门向填南、北、东、西，可连续填写')
    return kind,faces


def decorate(b, parent, mesh, collection, materials):
    """Batch real geometry by component and material, in parent-local metres."""
    kind=b['kind']
    if kind=='体量' or not b['levels'].isdigit():return {}
    W,D,H=b['w'],b['d'],b['h']
    floors=int(b['levels'])
    step=H/floors
    if min(W,D)<6 or step<2.6:return {}
    dorm=kind=='宿舍'
    hall=kind=='食堂'
    parts={}
    turn=0
    def box(tag,material,x,y,z,a,d,h):
        vs,fs=parts.setdefault((tag,material),([],[]))
        n=len(vs)
        for Z in (z,z+h):
            for X,Y in [(x-a/2,y-d/2),(x+a/2,y-d/2),(x+a/2,y+d/2),(x-a/2,y+d/2)]:
                vs.append((X,Y,Z) if turn==0 else (-Y,X,Z) if turn==1 else (-X,-Y,Z) if turn==2 else (Y,-X,Z))
        for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            fs.append(tuple(n+j for j in face))
    def rail(tag,x,y,z,length,rise):
        box(tag,'边',x,y+length/2,z,.065,abs(length),.065)
        vertices=parts[tag,'边'][0]
        for idx in range(len(vertices)-8,len(vertices)):
            X,Y,Z=vertices[idx]
            local_y=(Y,-X,-Y,X)[turn]
            vertices[idx]=(X,Y,Z+rise*(local_y-y)/length)
    for turn,face in enumerate('南东北西'):
        width,depth=(W,D) if turn%2==0 else (D,W)
        y=-depth/2
        door=face in b['doors']
        bays=max(1,round(width/(3.5 if dorm else 4.5 if hall else 3.9)))
        if door and bays%2==0:bays+=1
        pitch=width/bays
        door_w=min(width*.46,5.8 if hall else 2.45 if dorm else 3.85)
        for level in range(floors):
            z=level*step
            box('层带','石',0,y-.045,z+.01,width,.10,.19 if not level else .105)
            for j in range(bays):
                x=(j-(bays-1)/2)*pitch
                a=pitch*(.56 if dorm else .89 if hall else .76)
                if door and level==0 and abs(x)-a/2<door_w/2+.48:continue
                base=z+step*(.15 if hall else .285)
                h=step*(.70 if hall else .51 if dorm else .57)
                box('窗框','边',x,y-.057,base-.06,a+.12,.12,h+.12)
                box('窗玻璃','玻璃',x,y-.125,base,a,.035,h)
                for u in ([0] if dorm else [-.165,.165]):
                    box('窗梃','边',x+a*u,y-.158,base,.052,.06,h)
                box('横梃','边',x,y-.158,base+h*.73,a,.055,.046)
                box('窗台','石',x,y-.14,base-.10,a+.23,.34,.085)
                if dorm and level and width>=depth:
                    box('阳台','石',x,y-.52,z,a+.48,1.08,.13)
                    box('栏板','主色',x,y-1.01,z+.13,a+.48,.10,.51)
                    box('扶手','边',x,y-1.03,z+1,a+.51,.08,.065)
                    for u in range(-2,3):
                        box('栏杆','边',x+u*(a+.4)/4,y-1.03,z+.61,.048,.06,.43)
                    for sign in (-1,1):
                        box('侧栏','石',x+sign*(a+.38)/2,y-.52,z+.1,.1,.98,.91)
                elif not dorm:
                    box('遮阳','主色',x,y-.24,base+h+.07,a+.26,.53 if hall else .32,.085)
        if not door:continue
        a=door_w
        height=min(step*.78,3.45)
        box('门厅','主色',0,y-.16,.34,a+.54,.33,height-.28)
        box('门扇','玻璃',0,y-.34,.45,a,.07,height-.56)
        for i in range(-2,3):
            box('门框','边',a*i/4,y-.4,.45,.065,.08,height-.55)
        box('门楣','边',0,y-.41,height-.49,a,.085,.085)
        for sign in (-1,1):
            box('把手','石',.12*sign,y-.45,1.18,.045,.09,.5)
            box('门柱','石',sign*(a/2+.19),y-1.4,.45,.21,.21,height-.45)
        box('雨棚','主色',0,y-1.01,height,a+.94,2.12,.16)
        box('平台','石',0,y-.87,0,a+.86,1.75,.45)
        for j in range(3):
            box('外梯','石',0,y-1.925-.35*j,0,a+.86,.35,.3375-.1125*j)
        for sign in (-1,1):
            for j in range(4):
                box('梯栏','边',sign*(a/2+.31),y-1.575-.35*j,.45-.1125*j,.06,.06,.87)
            rail('梯扶手',sign*(a/2+.31),y-1.575,1.29,-1.05,-.3375)
    turn=0
    # Separate switchback flights inside the envelope. Hide just the mass to inspect.
    if floors>1:
        n=max(7,math.ceil(step/.36))
        run=min(.29*n,D-2.6)
        x=-W/2+1.8
        for floor in range(floors):
            z=floor*step
            box('楼层平台','石',x,-run/2-.6,z,3,1.2,.12)
            if floor==floors-1:break
            box('折返平台','石',x,run/2+.6,z+step/2,3,1.2,.12)
            for flight,sign in enumerate((1,-1)):
                start=z+flight*step/2
                for j in range(n):
                    y=sign*(-run/2+(j+.5)*run/n)
                    top=start+(j+1)*step/(2*n)+.12
                    box('楼梯踏步','石',x-sign*.75,y,top-.22,1.45,run/n,.22)
                    for edge in (-1,1):
                        box('楼梯立柱','边',x-sign*.75+edge*.66,y,top-.03,.043,.043,.94)
                for edge in (-1,1):
                    rail('楼梯扶手',x-sign*.75+edge*.66,-sign*run/2,start+1.02+step/(4*n),sign*run,step/2)
    box('平屋面','屋面',0,0,H,W+.16,D+.16,.12)
    for sign in [-1,1]:
        box('女儿墙','石',0,sign*(D/2-.08),H+.12,W,.16,.52)
        box('女儿墙','石',sign*(W/2-.08),0,H+.12,.16,D-.32,.52)
    for i in range(max(1,int(W/30))):
        x=W*((i+.5)/max(1,int(W/30))-.5)
        box('排风机房' if hall else '楼梯间','石',x,D*.14,H+.12,3.6,2.8,1.45 if hall else 2.5)
        box('压顶','主色',x,D*.14,H+(1.57 if hall else 2.62),3.88,3.08,.15)
        for j in range(4):
            box('百叶','边',x,D*.14-1.42,H+.48+j*.16,2.36,.09,.08)
        if hall:
            for sign in [-1,1]:
                box('风管','屋面',x+sign*.98,-D*.12,H+.15,.7,D*.31,.61)
                box('排气罩','边',x+sign*.98,-D*.26,H+.76,.93,.92,.35)
    counts={}
    for (tag,key),(vs,fs) in parts.items():
        obj=mesh(b['id']+'_'+tag,vs,fs,materials[key],collection)
        obj.parent=parent
        obj['part']=tag
        obj['building']=b['id']
        counts[tag]=len(vs)//8
    return counts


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
            kind,doors=style(row)
            buildings.append(dict(kind=kind,doors=doors,id=key,name=row['名称'],x=x,y=y,z=z,w=w,d=d,h=h,angle=angle,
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
    detail=group('04_建筑细节')
    palette={k:mat(k,v) for k,v in {'石':(.68,.67,.61),'边':(.12,.18,.22),'玻璃':(.055,.16,.25),'屋面':(.38,.43,.44),'教学楼':(.075,.28,.4),'宿舍':(.56,.21,.11),'食堂':(.08,.38,.29)}.items()}
    expected_parts={}
    details=[]
    for b in data['buildings']:
        w,d,h=b['w']/2,b['d']/2,b['h']
        v=[(x,y,z) for z in (0,h) for x,y in [(-w,-d),(w,-d),(w,d),(-w,d)]]
        f=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        ob=mesh(b['id']+'_'+b['name'],v,f,clay,mass)
        ob.location=(b['x'],b['y'],b['z']);ob.rotation_euler.z=math.radians(b['angle'])
        for k in ['id','name','levels','plan','height','note']: ob[k]=b[k]
        ob['height_m']=h
        ob['kind']=b['kind']
        parts=decorate(b,ob,mesh,detail,dict(palette,主色=palette[b['kind'] if b['kind']!='体量' else '石']))
        if parts:
            expected_parts[b['id']]=parts
            details.append(f"{b['id']} {b['kind']} 门向(局部)={b['doors']} 窗={parts.get('窗玻璃',0)} 门={parts['门扇']} 入口踏步={parts['外梯']} 楼层踏步={parts.get('楼梯踏步',0)} 屋面={parts['平屋面']}")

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
            for space in area.spaces:
                if space.type=='FILE_BROWSER' and space.params:
                    space.params.directory=b'/'*1022
                    space.params.directory=b'//'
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
        got={}
        for part in bpy.context.scene.objects:
            if part.get('building'):
                require(part.parent and part.parent.get('id')==part['building'],label+' 细节归属错误')
                group=got.setdefault(part['building'],{})
                require(part['part'] not in group,label+' 重复构件')
                group[part['part']]=sum(len(f.vertices)-2 for f in part.data.polygons)/12
        require(got==expected_parts,label+' 构件数量或类别不符')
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
    return result+[f'两种格式细节核对通过：{len(details)} 组',*details]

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
        '外立面为参数化示意，含独立楼梯示意，不含房间、可通行门洞及碰撞。',
        '待人工复核：楼号/照片、道路连通、叠图偏差、进门视线、朝向、相邻体块接缝。','输入摘要 SHA-256：']
    for f in ['建筑.csv','场地.json']: notes.append(f+'  '+sha256((src/f).read_bytes()).hexdigest())
    (out/'回读检查.txt').write_text('\n'.join(notes)+'\n',encoding='utf-8-sig')
    print('CAMPUS_OK '+' / '.join(results),flush=True)

if __name__=='__main__':main()
