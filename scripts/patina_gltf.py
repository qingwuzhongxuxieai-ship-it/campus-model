"""Standard glTF 2 PBR conversion. Write BLEND first, then simplify in the disposable scene.
UV0 = material repeat (or glass cell), UV1 = spatial wear. No image/data URI dependencies."""
from pathlib import Path
import json,struct
import numpy as np
import bpy

def save_ao(pixels,path,gain,writer):
    # Red stores static occlusion; reserve G and B for the viewer's oxidation & polish.
    stride=max(1,pixels.shape[0]//2048)
    if stride>1:
        n=pixels.shape[0]//stride
        a=pixels.reshape((n,stride,n,stride,3)).mean(axis=(1,3),dtype='f')
    else:a=pixels.astype('f')
    a[:,:,0]=np.clip(255.-gain*.675*a[:,:,0],0,255)
    a[:,:,1:]=np.clip(gain*a[:,:,1:],0,255)
    writer(path,a.astype('uint8'))

def read_glb(f):
    data=f.read_bytes()
    magic,version,n=struct.unpack_from('<4sII',data)
    if magic!=b'glTF' or version!=2 or n!=len(data):raise ValueError('Invalid GLB')
    length,kind=struct.unpack_from('<I4s',data,12)
    if kind!=b'JSON':raise ValueError('Missing JSON chunk')
    gl=json.loads(data[20:20+length])
    n,t=struct.unpack_from('<I4s',data,20+length)
    if t!=b'BIN\0' or 28+length+n!=len(data):raise ValueError('GLB binary size differs')
    return gl,bytearray(data[28+length:])
def store_glb(path,gl,buf):
    gl['buffers'][0]['byteLength']=len(buf)
    j=json.dumps(gl,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')
    j+=b' '*(-len(j)%4)
    buf.extend(b'\0'*(-len(buf)%4))
    with path.open('wb') as f:
        f.write(struct.pack('<4sIII4s',b'glTF',2,len(j)+len(buf)+28,len(j),b'JSON'))
        f.write(j);f.write(struct.pack('<I4s',len(buf),b'BIN\0'));f.write(buf)

def read_rgb(path,limit=1024):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        im.colorspace_settings.name='Non-Color'
        w,h=im.size[:]
        if max(w,h)>limit:
            scale=limit/max(w,h);w,h=round(w*scale),round(h*scale);im.scale(w,h)
        a=np.empty(w*h*4,'f');im.pixels.foreach_get(a)
        return np.ascontiguousarray(a.reshape(h,w,4)[:,:,:3])
    finally:bpy.data.images.remove(im)

def write_jpeg(path,rgb):
    h,w=rgb.shape[:2]
    image=bpy.data.images.new('web-surface',width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    try:
        image.colorspace_settings.name='Non-Color'
        rgba=np.ones((h,w,4),'f');rgba[:,:,:3]=np.clip(rgb,0,1)
        image.pixels.foreach_set(rgba.ravel())
        image.file_format='JPEG';image.filepath_raw=str(path);image.save()
    finally:bpy.data.images.remove(image)
    raw=path.read_bytes()
    if raw[:2]!=b'\xff\xd8':raise ValueError('JPEG encoding failed')
    # Remove application comments (render times and personal file paths).
    dst=bytearray(raw[:2]);i=2
    while i<len(raw):
        if raw[i]!=255:raise ValueError('JPEG structure')
        code=raw[i+1]
        if code==218:
            dst.extend(raw[i:]);break
        size=2+int.from_bytes(raw[i+2:i+4],'big')
        if code!=254 and not 225<=code<=239:dst.extend(raw[i:i+size])
        i+=size
    path.write_bytes(dst)

def export_pbr(sc,recipes,maps,opts,tmp,dest,writer):
    record={}
    # Use linked shader names instead of choosing by digit or building ID.
    for ob in sc.objects:
        if ob.type!='MESH':continue
        me=ob.data
        m=me.materials[0];rec=recipes[m['用途']]
        base,wear=me.uv_layers['V5_METRE'],me.uv_layers['V5_WEAR']
        uv=np.empty(len(me.loops)*2,dtype='f')
        if rec['loc']=='pane':
            wear.data.foreach_get('uv',uv)
        else:
            base.data.foreach_get('uv',uv);uv/=rec['size']
        base.data.foreach_set('uv',uv)
        me.update()
        for m in me.materials:
            if m.name in record:continue
            record[m.name]=recipes[m['用途']]
            m.use_nodes=False
    proxy=tmp/'geometry.glb'
    bpy.ops.export_scene.gltf(filepath=str(proxy),export_format='GLB',export_extras=True,
        export_cameras=False,export_lights=False,export_texcoords=True,export_normals=True,export_materials='EXPORT')
    gl,buf=read_glb(proxy)
    if 'images' in gl:raise ValueError('Expected geometry-only temporary GLB')
    gl['samplers']=[{'wrapS':10497,'wrapT':10497,'magFilter':9729,'minFilter':9987},
                    {'wrapS':33071,'wrapT':33071,'magFilter':9729,'minFilter':9987}]
    gl['textures']=[];gl['images']=[];memo={}
    def texture(name,file,clamp=False):
        if name in memo:return memo[name]
        blob=file.read_bytes()
        if any(b in blob.lower() for b in (b'c:\\users\\',b'c:/users/',b'blender:file:')):
            raise ValueError('Texture contains a local path: '+file.name)
        buf.extend(b'\0'*(-len(buf)%4))
        j=len(gl['bufferViews']);gl['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(blob)))
        buf.extend(blob)
        gl['images'].append({'name':name,'bufferView':j,'mimeType':'image/jpeg' if file.suffix=='.jpg' else 'image/png'})
        idx=len(gl['textures'])
        gl['textures'].append({'source':len(gl['images'])-1,'sampler':int(clamp)})
        memo[name]=idx
        return idx
    def grey_map(s):
        return read_rgb(maps/(s+'.jpg'),768)
    def portable(stem,mode,arr):
        path=tmp/(stem+'-'+mode+'.jpg')
        write_jpeg(path,arr)
        return texture(stem+'-'+mode,path,stem=='glass')
    def fix(name,k):
        return texture(k,maps/(name+'.jpg'),k=='pane_N')
    def color_tex(r):
        prefix=r['pattern'];glass=r['key']=='glass'
        key=prefix+'-C'
        if key in memo:return memo[key]
        if glass:
            room=read_rgb(maps/'rooms_C.jpg',1024)
            dust=read_rgb(maps/'glass.jpg',1024)
            # Room atlas and edge haze are static approximations, not painted reflection rays.
            v=.568+.79*room+.105*dust[:,:,2:3]+.21*dust[:,:,0:1]*opts['age']
        else:
            photo=r['key'] in ('form','road','lawn','plinth')
            base=read_rgb(maps/(prefix+('_Diffuse.jpg' if photo else '_C.jpg')),1536)
            v=base*(.795/np.maximum(.01,np.array(r['mean'],dtype='f')/255.))
            v=.795+(v-.795)*r['mix']
        return portable(prefix,'C',v)
    def rough_tex(r):
        stem=r['pattern'];glass=r['key']=='glass'
        if stem+'-MR' in memo:return memo[stem+'-MR']
        if glass:
            v=grey_map('glass')[:,:,1];ratio=np.clip(.28+.584*v*opts['age'],.21,.98)
        else:
            photo=r['key'] in ('form','road','lawn','plinth')
            v=grey_map(stem+('_Rough' if photo else '_R'))[:,:,0]
            ratio=np.clip(.76+(v-r['r0'])*(.52 if photo else .86),.12,1.)
        return portable(stem,'MR',np.stack([np.ones_like(ratio),ratio,np.ones_like(ratio)],2))
    for m in gl['materials']:
        r=record[m['name']];pane=r['key']=='glass'
        normal='pane_N' if pane else r['pattern']+('_nor_gl' if r['key'] in ('form','road','lawn','plinth') else '_N')
        p=m.setdefault('pbrMetallicRoughness',{})
        p['baseColorFactor']=[min(1.,v/(.47 if pane else .593)) for v in r['color']]+[1.]
        p['baseColorTexture']={'index':color_tex(r)}
        p['roughnessFactor']=min(1.,r['rough']/(.28 if pane else .76))
        p['metallicFactor']=r['metal']
        p['metallicRoughnessTexture']={'index':rough_tex(r)}
        m['normalTexture']={'index':fix(normal,normal),'scale':r['normal']}
        m['extras']={'surface':r['key'],'projection':r['loc'],'weather':opts['age'],'period_m':r['size']}
        if r['loc'] in ('walls','ground'):
            k='masked' if r['loc']=='walls' else 'soil'
            m['occlusionTexture']={'index':texture(k,tmp/(k+'.png'),True),'texCoord':1,'strength':.91}
        if pane:
            m['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':.48,'clearcoatRoughnessFactor':r['rough']}}
            ext=gl.setdefault('extensionsUsed',[])
            if 'KHR_materials_clearcoat' not in ext:ext.append('KHR_materials_clearcoat')
        m['doubleSided']=False
    for mesh in gl['meshes']:
        for p in mesh['primitives']:
            if not {'POSITION','NORMAL','TEXCOORD_0','TEXCOORD_1'}<=p['attributes'].keys():
                raise ValueError('GLB 未保留双 UV：'+mesh.get('name','?'))
    store_glb(dest,gl,buf)
    saved,payload=read_glb(dest)
    if any('uri' in i for i in saved['images']):raise ValueError('外部贴图未内置')
    if not all({'baseColorTexture','metallicRoughnessTexture'} <= set(m['pbrMetallicRoughness']) and 'normalTexture' in m for m in saved['materials']):
        raise ValueError('GLB 材质检查未通过')
    return dict(textures=len(saved['images']),materials=len(saved['materials']),meshes=len(saved['meshes']),dual_uv=True)
