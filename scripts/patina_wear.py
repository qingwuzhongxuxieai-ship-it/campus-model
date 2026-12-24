"""Deterministic wear atlas, driven by real facade corners, sills and mechanical fixtures.
All images are defined in bottom-up Blender UV coordinates. No external packages beyond
the NumPy included in Blender. R = dark deposits, G = ochre/rust, B = rubbed highlights.
"""
import math
import numpy as np
from patina_rules import seed_of

def sat(x):
    return np.clip(x,0.,1.)

def noise(rng,w,h,nx,ny):
    """Bilinear random field with bounded memory even for large municipal sites."""
    nx,ny=min(w,max(2,int(nx))),min(h,max(2,int(ny)))
    v=rng.standard_normal((ny+1,nx+1),dtype=np.float32)
    x=(np.arange(w,dtype=np.float32)+.5)*nx/w
    y=(np.arange(h,dtype=np.float32)+.5)*ny/h
    a=x.astype('i');b=y.astype('i')
    u=x-a.astype('f');t=(y-b.astype('f'))[:,None]
    u=u*u*(3-2*u);t=t*t*(3-2*t)
    row=v[:,a]*(1-u)+v[:,a+1]*u
    return row[b]*(1-t)+row[b+1]*t

def unwrap(ob):
    me=ob.data
    def read(seq,name,n,dtype):
        v=np.empty(len(seq)*n,dtype=dtype);seq.foreach_get(name,v)
        return v.reshape((-1,n)) if n>1 else v
    verts=read(me.vertices,'co',3,'f'); normals=read(me.polygons,'normal',3,'f')
    first=read(me.polygons,'loop_start',1,'i')
    count=read(me.polygons,'loop_total',1,'i')
    ids=read(me.loops,'vertex_index',1,'i')
    M=np.array(ob.matrix_world,dtype='f')
    xyz=(verts@M[:3,:3].T+M[:3,3])[ids]
    N=normals@np.linalg.inv(M[:3,:3])
    N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
    tangent=np.stack([-N[:,1],N[:,0],np.zeros(len(N),'f')],1)
    tangent[np.abs(N[:,2])>.975]=[1,0,0]
    tangent/=np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1e-7)
    up=np.cross(N,tangent);up/=np.maximum(np.linalg.norm(up,axis=1,keepdims=True),1e-7)
    tangent=np.cross(up,N)
    metric=np.column_stack([np.einsum('ij,ij->i',xyz,np.repeat(t,count,axis=0)) for t in (tangent,up)])
    lo=np.minimum.reduceat(metric,first,axis=0); hi=np.maximum.reduceat(metric,first,axis=0)
    centers=(np.minimum.reduceat(xyz,first,axis=0)+np.maximum.reduceat(xyz,first,axis=0))*.5
    return first,count,xyz,N,tangent,metric,lo,hi,centers

def analyse(scene,opts):
    result={};faces=[];anchors={};counts={'panes':0,'facades':0,'roofs':0,'treads':0,'windows':0,'ac':0,'streaks':0,'glass_cells':set()}
    for o in sorted(scene.objects,key=lambda a:a.name):
        if o.type!='MESH':continue
        owner=o.get('building') or o.get('id')
        role=o.get('part','')
        st,n,xyz,normal,tan,uv,lo,hi,mids=unwrap(o)
        size=hi-lo
        second=np.full_like(uv,1.5/opts['atlas'])
        fraction=(uv-np.repeat(lo,n,axis=0))/np.repeat(np.maximum(size,1e-6),n,axis=0)
        if not owner:
            # Independent from any historical campus bounding box.
            second[:]=1.5/opts['atlas']
        elif role in ('窗玻璃','门扇','弧面玻璃','太阳能板'):
            key=np.abs(np.rint(mids@np.array([51.5,192.3,325.1])).astype('int64')+opts['seed']-221)%64
            offsets=np.c_[key%8,7-key//8]
            second[:]=(np.repeat(offsets,n,axis=0)+.012+.976*fraction)/8
            counts['glass_cells'].update(int(x) for x in key)
        if owner and role in ('窗玻璃','空调外机','门扇','弧面玻璃'):
            for i in np.flatnonzero((np.abs(normal[:,2])<.1)&(size[:,0]>.3)&(size[:,1]>.28)):
                # Only the outward face of each cuboid can anchor a drip.
                if np.dot(mids[i]-np.array(o.parent.matrix_world.translation),normal[i])<0:continue
                label='ac' if role=='空调外机' else 'window' if role!='门扇' else 'entry'
                anchors.setdefault(owner,[]).append((label,mids[i],normal[i],size[i]))
                if role=='窗玻璃':counts['panes']+=1
        if owner and role in ('','勒脚','突出墙体','楼梯间','排风机房','门厅','门柱','女儿墙','平屋面','外梯','平台','侧坡道','阳台','栏板','侧栏'):
            surface='tread' if role in ('外梯','平台','侧坡道','阳台') else 'roof' if role=='平屋面' else 'face'
            if surface=='face':
                allowed=(np.abs(normal[:,2])<.035)&(size[:,0]>.5)&(size[:,1]>.45)
            else:
                allowed=(normal[:,2]>.925)&(np.min(size,axis=1)>.18)
            if role in ('阳台','栏板','侧栏'):allowed[:]=False  # Avoid hundreds of tiny decorative UV islands.
            base=float((o.parent if role else o).matrix_world.translation.z)
            for i in np.flatnonzero(allowed):
                faces.append(dict(key=o.name,idx=int(i),owner=owner,normal=normal[i],tan=tan[i],center=mids[i],
                                  lo=lo[i],hi=hi[i],kind=surface,role=role,base=base))
        result[o.name]=(uv,second,st,n,fraction)
    counts['glass_cells']=len(counts['glass_cells'])
    return result,faces,anchors,counts

def pack(faces,D):
    # Fixed border and gutters prevent unrelated windows or roofs bleeding through mip levels.
    pad=3
    def trial(scale):
        rows=[]
        for i,f in enumerate(faces):
            w,h=f['hi']-f['lo']
            ppm={'face':22 if not f['role'] else 13,'roof':15,'tread':72}[f['kind']]
            ppm=min(ppm*scale, (D*.82)/max(w,h),math.sqrt(2800000/(w*h)))
            rows.append((max(4,math.ceil(h*ppm))+pad*2,max(4,math.ceil(w*ppm))+pad*2,i))
        shelves=[];bottom=10;out={}
        for h,w,i in sorted(rows,reverse=True):
            valid=[r for r in shelves if r[0]+w<D-3 and h<=r[2]]
            if valid:row=min(valid,key=lambda r:(r[2]-h)*13+(D-r[0]-w))
            else:
                if bottom+h>=D-3:return None
                row=[5,bottom,h];bottom+=h;shelves.append(row)
            out[i]=(row[0]+pad,row[1]+pad,w-2*pad,h-2*pad)
            row[0]+=w
        return out
    scale=D/4096*1.42
    for _ in range(36):
        tiles=trial(scale)
        if tiles is not None:return tiles,scale
        scale*=.89
    raise ValueError('旧化图不足以容纳所有表面，请增大磨损图尺寸或按区域拆分')

def project(f,anchors):
    h=float(f['hi'][0]-f['lo'][0])
    for kind,center,n,size in anchors.get(f['owner'],[]):
        if n@f['normal']<.92:continue
        plane=float((center-f['center'])@f['normal'])
        if not -.02<plane<1.18:continue
        u=float(center@f['tan']-f['lo'][0])
        z=float(center[2]-.5*size[1]-f['lo'][1])
        if -.05<u<h+.05 and -.10<z<f['hi'][1]-f['lo'][1]+.15:
            yield kind,u,z,float(size[0])

def patch(f,w,h,seed,anchors,stats):
    rng=np.random.default_rng(seed_of(f['key']+':'+str(f['idx']),seed))
    rand=rng.uniform
    W,H=map(float,f['hi']-f['lo'])
    px,py=w/W,h/H
    x=(np.arange(w,dtype='f')+.5)/px
    y=(np.arange(h,dtype='f')[:,None]+.5)/py
    ex=np.minimum(x,W-x);ey=np.minimum(y,H-y)
    big=noise(rng,w,h,W*.9,H*.86);fine=noise(rng,w,h,W*6,H*5)
    grain=rng.standard_normal((h,w),dtype='f');age=sat(.45+.154*big+.125*fine+.06*grain)
    if f['kind']=='face':
        stats['facades']+=1
        z=y+f['lo'][1]-f['base']
        flow=noise(rng,w,h,W*13,H*.91)
        streak=sat(.33+.35*flow+.17*big+.19*fine)
        dust=.027+.095*age+.121*sat(flow-.54)*sat(big+.35)
        root=np.exp(-np.maximum(z-.26,0)/.63)
        dust+=root*(.133+age*.48)+(.28+streak*.43)*np.exp(-np.maximum(z-.11,0)/.096)
        oxide=root*(.037+sat(.25+big*.4+streak*.28)*.277)
        chalk=sat(.5+big*.47+grain*.26)*.28*sat(1-np.abs(z-(.53+fine*.062))/.12)
        if H>1.25:
            dust+=(.19+.49*streak)*np.exp(-(H-y)/(.067+.61*streak))+.08*age*np.exp(-ex/.196)
            # Each sill/AC drip is projected in world metres then clipped on this face.
            def trace(u,z0,length,width,amount,rust=False):
                ia=max(0,int((u-width*3.2)*px-2));ib=min(w,math.ceil((u+width*3.2)*px)+2)
                ja=max(0,int((z0-length)*py));jb=min(h,math.ceil(z0*py))
                if ia>=ib or ja>=jb:return
                area=np.s_[ja:jb,ia:ib];progress=sat((z0-y[ja:jb])/length)
                offset=x[ia:ib]-u+fine[area]*.008+progress*rand(-.022,.022)
                profile=offset/(max(width,.48/px)*(1.015-.49*progress)+.002)
                mask=np.exp(-1.25*profile**2)*(1-progress)**1.55*amount*(.39+.62*streak[area]+.31*age[area])
                dust[area]+=mask*(.62 if rust else .98)
                oxide[area]+=mask*(.68 if rust else .135)
                stats['streaks']+=1
            if not f['role']:
                for ty,u,bottom,width in project(f,anchors):
                    if ty=='window':
                        stats['windows']+=1
                        bottom-=.085
                        i0=max(0,int((u-width/2-.11)*px));i1=min(w,math.ceil((u+width/2+.11)*px))
                        j0=max(0,int((bottom-.68)*py));j1=min(h,math.ceil(bottom*py))
                        if j0<j1 and i0<i1:
                            area=np.s_[j0:j1,i0:i1]
                            dust[area]+=np.exp(-np.maximum(bottom-y[j0:j1],0)/.178)*(.076+.35*streak[area])
                        for sign in (-1,1):
                            xc=u+sign*(width*.5+rand(.014,.096))
                            trace(xc,bottom,rand(.5,1.75),rand(.043,.152),rand(.25,.74))
                            trace(xc+rand(-.043,.043),bottom,rand(.37,1.16),rand(.009,.033),rand(.23,.61),rand()<.066)
                        for _ in range(int(rand(0,1.1)*width)):
                            trace(u+rand(-.46,.46)*width,bottom,rand(.14,.91),rand(.013,.085),rand(.13,.45))
                    elif ty=='ac':
                        stats['ac']+=1
                        for sign in (-1,1):trace(u+sign*.33*width,bottom+.08,rand(.59,1.82),rand(.026,.089),rand(.41,.87),True)
                    else:
                        for sign in (-1,1):trace(u+sign*(width/2+.18),bottom+2.9,1.3,.105,.36)
            # Paint patches, chipped joints and sparse branching hairlines.
            for _ in range(min(110,int(W*H/53+rand()))):
                u,v=rand(0,W),rand(0,H)
                rx,ry=rand(.13,.72),rand(.11,.76)
                i0=max(0,int((u-rx*2)*px));i1=min(w,int((u+rx*2)*px+2))
                j0=max(0,int((v-ry*2)*py));j1=min(h,int((v+ry*2)*py+2))
                a=np.s_[j0:j1,i0:i1]
                local=np.maximum(np.abs(x[i0:i1]-u)/rx,np.abs(y[j0:j1]-v)/ry)
                chalk[a]+=sat((1.05-local+fine[a]*.14)*5)*rand(.12,.41)
            if px>=8:
                for _ in range(min(90,int(W*H/58+rand()))):
                    u,v=rand(0,w),rand(0,h);angle=rand(-math.pi,math.pi)
                    for j in range(int(rand(.24,1.14)*px)):
                        if not (0<=u<w and 0<=v<h):break
                        dust[int(v),int(u)]+=rand(.046,.183)
                        angle+=rand(-.51,.51);u+=math.cos(angle);v+=math.sin(angle)
    elif f['kind']=='roof':
        stats['roofs']+=1
        edge=np.minimum(ex,ey)
        wet=sat((big-.31)*.8+fine*.27)
        dust=.035+.163*age+.295*wet+np.exp(-edge/.78)*(.17+.63*age)
        oxide=.2*wet*age+.17*age*np.exp(-edge/1.3)
        chalk=.29*sat(-big*.68)*age
        def band(x,p):
            return np.abs((x+p*.5)%p-p*.5)
        joint=np.minimum(band(x+.12,(W+.24)/max(1,round((W+.24)/2.0))),band(y+.12,(H+.24)/max(1,round((H+.24)/2.96))))
        dust+=sat(1-joint/.17)*(.07+.18*age)
        for _ in range(min(110,int(W*H/38))):
            xc=rand(0,W);yc=rand(0,H);a=rand(.26,2.56);b=rand(.2,1.64)
            i0=max(0,int((xc-2*a)*px));i1=min(w,math.ceil((xc+2*a)*px))
            j0=max(0,int((yc-2*b)*py));j1=min(h,math.ceil((yc+2*b)*py))
            r=np.s_[j0:j1,i0:i1]
            dust[r]+=sat(1.4-((x[i0:i1]-xc)/a)**2-((y[j0:j1]-yc)/b)**2+fine[r]*.32)*rand(.03,.23)
    else:
        stats['treads']+=1
        along=max(W,H);u,v=(x,y) if W>H else (y,x)
        paths=max(1,min(5,round(along/2.35)))
        worn=sum(np.exp(-((u-along*(j+1)/(paths+1))/.63)**2) for j in range(paths))
        riser=np.minimum(ex,ey);front=np.minimum(v,min(W,H)-v)
        dust=.035+.146*age+.14*(1-worn)+.32*age*np.exp(-riser/.091)
        chalk=sat(.68*worn+.3*np.exp(-np.abs(front-.034)/.03)+.28*(age-.5))
        oxide=.07*age+.21*np.exp(-riser/.08)*age
        for _ in range(min(80,round(along*1.68))):
            dust+=sat(1-np.abs(u-rand(0,along))/rand(.012,.044))*np.exp(-front/rand(.008,.033))*rand(.23,.86)
    return (sat(np.stack([dust,oxide,chalk],axis=2))*255+.5).astype('uint8')

def atlas(scene,opts):
    data,faces,anchors,stats=analyse(scene,opts)
    D=opts['atlas'];tiles,scale=pack(faces,D)
    pixels=np.zeros((D,D,3),np.uint8)
    for j,f in enumerate(faces):
        x,y,w,h=tiles[j]
        val=patch(f,w,h,opts['seed'],anchors,stats)
        pixels[y-3:y+h+3,x-3:x+w+3]=np.pad(val,((3,3),(3,3),(0,0)),mode='edge')
        uv,second,st,n,frac=data[f['key']]
        i=f['idx'];span=slice(st[i],st[i]+n[i])
        second[span]=(np.array([x+.5,y+.5])+frac[span]*np.array([w-1,h-1]))/D
    allpts=[data[o.name][0] for o in scene.objects if o.type=='MESH' and not o.get('building') and not o.get('id')]
    low=np.min([z.min(axis=0) for z in allpts],axis=0) if allpts else np.zeros(2)
    high=np.max([z.max(axis=0) for z in allpts],axis=0) if allpts else np.ones(2)
    for o in (o for o in scene.objects if o.type=='MESH'):
        me=o.data
        uv,second=data[o.name][:2]
        if not o.get('building') and not o.get('id'):
            # Campus ground polygons are horizontal. Normalize to the current project.
            second=.002+.996*(uv-low)/np.maximum(high-low,.001)
        if not np.isfinite(uv).all() or not np.isfinite(second).all():raise ValueError('UV 非有限数：'+o.name)
        for key,coords in [('V5_METRE',uv),('V5_WEAR',second)]:
            layer=me.uv_layers.get(key) or me.uv_layers.new(name=key,do_init=False)
            layer.data.foreach_set('uv',np.ascontiguousarray(coords,'f').ravel())
        me.uv_layers.active_index=me.uv_layers.find('V5_METRE')
        me.uv_layers.active.active_render=True
        me.update()
    stats['islands']=len(tiles);stats['min_scale']=round(scale,5)
    stats['occupancy']=round(sum(a*b for _,_,a,b in tiles.values())/D**2,5)
    return pixels,stats

def ground(scene,seed,D=1024):
    rng=np.random.default_rng(seed_of('ground',seed))
    n=noise(rng,D,D,19,15);d=noise(rng,D,D,87,78);small=noise(rng,D,D,267,352)
    splash=sat(.34*n+.31*d-.14)
    dust=sat(.062+.097*d+.36*splash+.04*small)
    oxide=sat(.095+.15*n+.078*d+.038*small)
    chalk=sat(.14-.185*n+.1*small+.047*d)
    return (np.stack([dust,oxide,chalk],axis=2)*255+.5).astype('uint8')
