"""V5-compatible shader groups, initialized separately for each background build.
Packed images use relative display names; never store the source directory in the model."""
from pathlib import Path
import json
import bpy

LIB = {}
groups = {}
loaded = {}
maps = None
def configure(root, textures, localized):
    global maps
    maps = textures
    groups.clear()
    loaded.clear()
    loaded.update(localized)
    LIB.clear()
    data=json.loads((root/'recipes.json').read_text('utf8'))
    for r in data.values():
        LIB[r['key']]=(r['pattern'],r['size'],r['mean'],r['r0'],r['label'])
    return data

def srgb(rgb):
    return tuple(v/3294.6 if v<=10.31475 else ((v/255+.055)/1.055)**2.4 for v in rgb)

def getimg(stem,color=False):
    if stem in loaded:return loaded[stem]
    path=maps/(stem+'.jpg')
    im=bpy.data.images.load(str(path),check_existing=False)
    im.colorspace_settings.name='sRGB' if color else 'Non-Color'
    im.pack()
    im.filepath='//look/'+path.name
    loaded[stem]=im
    return im

def wire(tree,sock,v):
 if isinstance(v,bpy.types.NodeSocket):tree.links.new(v,sock)
 elif sock.type=='RGBA' and len(v)==3:sock.default_value=tuple(v)+(1,)
 else:sock.default_value=v
def node(tree,ty,label,x,y):
 n=tree.nodes.new(ty if ty.startswith(('Shader','Node')) else 'ShaderNode'+ty)
 n.label=label;n.location=(x,y);return n
def group(key,loc):
 if (key,loc) in groups:return groups[key,loc]
 stem,size,mean,r0,title=LIB[key]
 g=bpy.data.node_groups.new('V5 · '+title+' | '+dict(none='表面',walls='定点',ground='地表',pane='分窗',cloth='编织')[loc],'ShaderNodeTree')
 groups[key,loc]=g
 def p(n,fn=0,ty='Float',out=False,x0=0,x1=1):
  q=g.interface.new_socket(name=n,in_out='OUTPUT' if out else 'INPUT',socket_type='NodeSocket'+ty)
  if ty=='Float':
   q.min_value=x0;q.max_value=x1;q.default_value=fn
 for t,ty in [('基色','Color'),('粗糙度','Float'),('法线','Vector')]:p(t,ty=ty,out=True)
 p('原色',ty='Color');p('纹理混合',.83);p('岁月痕迹',1.,x1=2);p('微观法线',.72,x1=2);p('基准粗糙度',.58)
 inp=node(g,'NodeGroupInput','可调强度',-1940,1180);output=node(g,'NodeGroupOutput','材质通道',1740,320)
 src,tint,age,power,ref=[inp.outputs[i] for i in range(5)]
 def new(ty,lab,x,y):return node(g,ty,lab,x,y)
 def push(n,lst):
  for k,v in enumerate(lst):
   if v is not None:wire(g,n.inputs[k],v)
  return n.outputs[0]
 def pair(a,b,act,x,y,lab=''):
  n=new('Math',lab,x,y);n.operation=act;return push(n,(a,b))
 def times(a,b,x,y,lab=''):return pair(a,b,'MULTIPLY',x,y,lab)
 def plus(a,b,x,y,lab=''):return pair(a,b,'ADD',x,y,lab)
 def mix(a,b,f,act,x,y,label):
  n=new('MixRGB',label,x,y);n.blend_type=act;return push(n,(f,a,b))
 def vec(a,b,op,x,y,label=''):
  n=new('VectorMath',label,x,y);n.operation=op
  return push(n,(a,None,None,b) if op=='SCALE' else (a,b))
 def uv(name,x,y):
  n=new('UVMap','物理米制' if name=='V5_METRE' else '单独定位',x,y);n.uv_map=name;return n.outputs[0]
 def tex(name,uv,x,y,label,colour=False,wrap=True):
  n=new('TexImage',label,x,y);n.image=getimg(name,colour);n.extension='REPEAT' if wrap else 'EXTEND';n.interpolation='Linear';n.width=210
  return push(n,(uv,))
 def sep(a,x,y):
  n=new('SeparateXYZ','沉积  /  氧化  /  磨亮',x,y);push(n,(a,));return n.outputs
 def remap(src,lo,hi,x,y,label=''):
  n=new('MapRange',label,x,y);return push(n,(src,0.,1.,lo,hi))
 def ng(norm,x,y):
  n=new('NormalMap','OpenGL +Y / 切线空间',x,y);n.space='TANGENT';n.uv_map='V5_METRE';return push(n,(power,norm))
 uvm=uv('V5_METRE',-1940,530);uvw=uv('V5_WEAR',-1940,-760)
 if key=='glass':
  # Off-axis view rays offset a secondary, dim room card within each cell, never across cells.
  # Position and identifiers do not animate. Reflections are traced against the real scene.
  geom=new('NewGeometry','视线 / 窗外表面',-1970,100)
  incoming=geom.outputs['Incoming'];no=geom.outputs['Normal']
  hor=vec((0,0,1),no,'CROSS_PRODUCT',-1750,100,'窗横向')
  dot=new('VectorMath','水平视差',-1550,210);dot.operation='DOT_PRODUCT';push(dot,(hor,incoming))
  z=sep(incoming,-1550,-60)[2]
  dd=push(new('CombineXYZ','后景视差',-1320,260),(dot.outputs[1],z,0.))
  dd=vec(dd,-.335,'SCALE',-1120,250)
  cell=vec(uvw,8.,'SCALE',-1740,-480)
  origin=vec(cell,None,'FLOOR',-1510,-640,'每窗单格')
  rel=vec(cell,None,'FRACTION',-1510,-405)
  rel=vec(rel,dd,'ADD',-1100,-210)
  rel=vec(rel,(.018,.018,0.),'MAXIMUM',-920,-225)
  rel=vec(rel,(.982,.982,0.),'MINIMUM',-730,-225)
  rel=vec(origin,rel,'ADD',-530,-250);coord=vec(rel,.125,'SCALE',-330,-270,'8 × 8 单元')
  rooms=tex('rooms_C',coord,-135,110,'室内明暗 / 视差',True,False)
  surface=tex('glass',uvw,-1230,-730,'擦痕与边缘积灰',False,False)
  nm=tex('pane_N',uvw,-1240,-1150,'大板微弯',False,False)
  red,green,blue=sep(surface,-915,-785)
  tint2=remap(blue,.77,1.21,-530,710,'玻璃微色差')
  color=mix(src,tint2,1.,'MULTIPLY',-210,710,'透射底色')
  color=mix(color,rooms,tint,'ADD',191,657,'后景映色')
  dust=times(times(red,age,20,-495),.22,224,-465)
  color=mix(color,(.27,.26,.224),dust,'MIX',515,572,'窗框边缘灰尘')
  gloss=plus(ref,times(times(green,age,-258,-716),.248,-50,-706),350,-690,'清洗水印与雨斑')
  normal=ng(nm,464,-1100)
 else:
  coords=vec(uvm,1./size,'SCALE',-1640,724,'周期 %.2f m'%size)
  photo=key in ('form','road','lawn','plinth')
  c=tex(stem+('_Diffuse' if photo else '_C'),coords,-1400,1040,'实拍漫色' if photo else '材质基色',True)
  rough=tex(stem+('_Rough' if photo else '_R'),coords,-1400,650,'线性粗糙度')
  norm=tex(stem+('_nor_gl' if photo else '_N'),coords,-1400,270,'OpenGL 法线')
  div=[1./max(x,.003) for x in srgb(mean)]
  cv=vec(c,div,'MULTIPLY',-1100,1000,'保留原有色调')
  color=mix(src,cv,tint,'MULTIPLY',-818,1050,'叠合微观细节')
  if photo:
   gloss=remap(rough,-.225,.106,-1070,590,'亮暗分离')
  else:
   gloss=remap(rough,-r0,1-r0,-1070,590,'围绕基准变化')
  gloss=plus(gloss,ref,-807,590,'基础粗糙度')
  isground=loc=='ground';macro='land' if isground else 'flow'
  macro_size=28.9 if isground else 9.11
  mc=vec(uvm,1./macro_size,'SCALE',-1650,-255,'大尺度分布')
  haze=tex(macro,mc,-1390,-185,'大范围干湿斑' if isground else '纵向冲刷')
  if loc in ('walls','ground'):
   mask=tex('ground' if isground else 'fixings',uvw,-1410,-765,'定点磨耗 / '+('路网' if isground else '建筑'),False,False)
   mask=mix(mask,haze,.5 if isground else .66,'ADD',-1020,-350,'定位与打散')
  else:mask=haze
  if key=='road':
   mc=vec(uvm,1./15.7,'SCALE',-1645,-1220,'路面修补范围')
   patch=tex('blacktop',mc,-1410,-1180,'封缝与沥青斑块')
   addn=tex('filler_N',mc,-1410,-1559,'灌缝胶凸起')
   mask=mix(mask,patch,.65,'ADD',-753,-534,'接缝补丁叠加')
   norm=mix(norm,addn,.205,'LINEAR_LIGHT',-752,270,'修复带凹凸')
  if loc=='cloth':mask=vec(mask,.29,'SCALE',-806,-204,'室内留白')
  mask=vec(mask,age,'SCALE',-476,-362,'情境强度')
  a,b,c=sep(mask,-213,-355)
  shade1=(.292,.273,.256);shade2=(.78,.544,.342);polish=(1.32,1.29,1.25)
  if key in ('marsh','lawn'):
   shade1=(.254,.319,.201);shade2=(1.78,.891,.46);polish=(1.5,1.31,.743)
  if key=='court':shade1=(.547,.578,.56);shade2=(.91,.826,.706)
  if key=='mill':
   shade1=(.473,.456,.429);shade2=(.91,.727,.541)
  if key=='road':shade1=(.257,.269,.282);shade2=(1.25,1.11,.923);polish=(1.31,1.3,1.27)
  if key=='roof':shade1=(.245,.257,.262)
  color=mix(color,shade1,a,'MULTIPLY',72,988,'尘垢 / 积水')
  color=mix(color,shade2,b,'MULTIPLY',404,986,'氧化 / 土色')
  if key in ('court','line'):
   color=mix(color,(.44,.391,.311),times(c,.174 if key=='court' else .19,572,237),'MIX',780,982,'日晒褪色')
  else:color=mix(color,polish,c,'MULTIPLY',780,982,'干斑与边缘磨亮')
  g0=times(a,.145 if key not in ('roof','road') else -.155,68,-231)
  g1=times(c,-.228 if key=='granite' else -.105,82,-487)
  gloss=plus(gloss,plus(g0,g1,418,-202),795,415,'反射差异')
  normal=ng(norm,794,-527)
 gloss=push(new('Clamp','物理范围',1250,210),(gloss,.028,.995))
 for i,v in enumerate((color,gloss,normal)):wire(g,output.inputs[i],v)
 g.use_fake_user=False
 return g

def apply(m,r):
 nt=m.node_tree;nt.nodes.clear()
 output=node(nt,'OutputMaterial','Cycles / 输出',564,340)
 p=node(nt,'BsdfPrincipled','表面 | '+r['label'],137,330)
 n=node(nt,'Group','V5   /   '+r['label']+'   ·   可调',-333,329)
 n.node_tree=group(r['key'],r['loc']);n.width=330;n.use_custom_color=True;n.color=(.18,.322,.33)
 for i,v in enumerate((r['color'],r['mix'],r['gain'],r['normal'],r['rough'])):wire(nt,n.inputs[i],v)
 for i,k in enumerate(('Base Color','Roughness','Normal')):wire(nt,p.inputs[k],n.outputs[i])
 wire(nt,output.inputs[0],p.outputs[0])
 metal=r['metal'];m.diffuse_color=tuple(r['color'])+(1.,);m.metallic=metal;m.roughness=r['rough']
 p.inputs['Metallic'].default_value=metal
 p.inputs['IOR'].default_value=1.51 if r['key']=='glass' else 1.46
 if r['key']=='glass':
  p.inputs['Coat Weight'].default_value=.48
  p.inputs['Specular IOR Level'].default_value=.59
  p.inputs['Coat IOR'].default_value=1.517
  wire(nt,p.inputs['Coat Roughness'],n.outputs['粗糙度'])
  wire(nt,p.inputs['Coat Normal'],n.outputs['法线'])
 elif r['key']=='mill':
  p.inputs['Coat Weight'].default_value=.097
  p.inputs['Coat Roughness'].default_value=.212
  if metal>.58:p.inputs['Anisotropic'].default_value=.224
 elif r['key'] in ('marsh','lawn','court','road','plinth','paint','pavers','line'):
  p.inputs['Specular IOR Level'].default_value=.34
 elif r['key']=='cloth':
  p.inputs['Sheen Weight'].default_value=.17
 if r['key']=='line' or m.name=='球场 | 宝蓝':
  # Painted graphics were offset by the blockout; they must not cast a floating shadow.
  ray=node(nt,'LightPath','贴地标线：不投影',218,-630)
  clear=node(nt,'BsdfTransparent','透过投影',545,-425)
  mix=node(nt,'MixShader','避免标线悬浮阴影',833,188);output.location=(1095,276)
  for i,u in enumerate((ray.outputs['Is Shadow Ray'],p.outputs[0],clear.outputs[0])):wire(nt,mix.inputs[i],u)
  wire(nt,output.inputs[0],mix.outputs[0])
 m['V5_材质']=r['label'];m['V5_投影']=r['loc'];m['V5_米制周期']=r['size']
 nt.nodes.active=n
