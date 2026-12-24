"""Optional removable surface trims; the original building meshes are never cut.
Project-local coordinates, one mesh per building and material, no school-specific IDs.
"""
import bpy
import numpy as np
from collections import defaultdict,Counter
from patina_rules import seed_of

QUADS=((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
def blocks(me):
    a=np.empty(3*len(me.vertices),dtype='f')
    me.vertices.foreach_get('co',a)
    if len(a)%24:raise ValueError('表面细化需要原版八顶点构件。可加 --plain-geometry 跳过。')
    return a.reshape(-1,8,3)

def trims(sc,rows,seed):
    result=Counter()
    group=bpy.data.collections.new('06_可选面层');sc.collection.children.link(group)
    source={o.get('id'):o for o in sc.objects if o.get('id')}
    for row in rows:
        key=row['id'];ob=source[key];parts={o.get('part'):o for o in ob.children}
        if not parts.get('平屋面'):continue
        rng=np.random.default_rng(seed_of('finish:'+key,seed))
        batches=defaultdict(list)
        w,d,h=row['w'],row['d'],row['h']
        def piece(tag,x,y,z,width,depth,height):
            if min(width,depth,height)<=.0005:return
            batches[tag].extend((x+u*width/2,y+v*depth/2,z+dz) for dz in (0,height)
                                for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)))
        if '窗玻璃' in parts:
            for pane in blocks(parts['窗玻璃'].data):
                a,b=pane.min(0),pane.max(0);x,y,z=(a+b)*.5
                sx,sy,sz=b-a
                # The glazing is opaque in the source assembly. Place a slim drape
                # immediately at its outside face, still *inside* the frame/mullions.
                if min(sx,sy)>.16 or sz<.45 or rng.random()>=({'教学楼':.405,'宿舍':.413,'食堂':.245}.get(row['kind'],.21)):continue
                along_x=sx>sy
                width=(sx if along_x else sy)-.054
                curtain=int(rng.choice(5,p=[.26,.20,.21,.15,.18]))
                if width<.31:continue
                rand=rng.random()
                if rand<.46:drop=rng.uniform(.60,.982);fill=rng.uniform(.79,.995)
                elif rand<.8:drop=rng.uniform(.82,1.);fill=rng.uniform(.28,.67)
                else:drop=rng.uniform(.33,.77);fill=rng.uniform(.5,.99)
                height=max(.16,sz*drop-.044)
                side=1 if rng.random()<.5 else -1
                off=(1-fill)*width*.5*side
                tag='窗帘 %02d'%curtain
                # A narrow gap avoids z-fighting; split surfaces at the sash intersections.
                if along_x:
                    piece(tag,x+off,y+np.sign(y)*(sy*.5+.005),b[2]-.023-height,width*fill,.007,height)
                else:
                    piece(tag,x+np.sign(x)*(sx*.5+.005),y+off,b[2]-.023-height,.007,width*fill,height)
        # Physical laps are set in metres, and sit inside the parapet line.
        if w>=7 and d>=6:
            for axis,span,repeat in [(0,w,2.0),(1,d,2.96)]:
                n=max(1,min(300,round((span+.24)/repeat)))
                for j in range(1,n):
                    pos=(j/n-.5)*(span+.24)
                    if axis==0:piece('卷材压缝',pos,0,h+.119,.036,d-.34,.012)
                    else:piece('卷材压缝',0,pos,h+.119,w-.34,.041,.010)
        # Plinth strips with breaks at real entrance locations. The door's face stays visible.
        for side in '南北东西':
            along=side in '南北';sgn=1 if side in '北东' else -1
            width=w if along else d
            half=0.
            if '门扇' in parts and side in row['doors']:
                for door in blocks(parts['门扇'].data):
                    center=door.mean(axis=0)
                    if sgn*center[1 if along else 0]>(d if along else w)*.5:
                        half=.5*float(np.ptp(door[:,0 if along else 1]))+.53
            height=.43 if row['kind']=='食堂' else .58
            for u,z in ([(-width/2,-half),(half,width/2)] if half else [(-width/2,width/2)]):
                if z-u<.1:continue
                if along:piece('勒脚',(u+z)/2,sgn*(d*.5+.047),.016,z-u+.06,.106,height)
                else:piece('勒脚',sgn*(w*.5+.047),(u+z)/2,.016,.106,z-u+.06,height)
        for tag,vs in batches.items():
            me=bpy.data.meshes.new(key+'_'+tag)
            fs=[tuple(n+v for v in face) for n in range(0,len(vs),8) for face in QUADS]
            me.from_pydata(vs,[],fs);me.update()
            o=bpy.data.objects.new(key+'_'+tag,me);group.objects.link(o)
            o.parent=ob;o['building']=key;o['part']=tag;o['surface_trim']=True
            result['帘片' if tag.startswith('窗帘') else tag]+=len(vs)//8
    bpy.context.view_layer.update()
    return dict(result)
