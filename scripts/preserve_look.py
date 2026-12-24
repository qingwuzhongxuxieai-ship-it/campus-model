"""Preserve supported V5 shader graphs while keeping the original weather registration.
For a trusted, pre-textured V5-compatible .blend only. Never replaces meshes, cameras,
UVs, image datablocks, light rig, render settings or source file. No network calls.
"""
from pathlib import Path
import sys, json, argparse, hashlib
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.dont_write_bytecode=True
from patina import digest,reset_browser,LOOK


def graph(m):
    def section(tree):
        nodes=list(tree.nodes)
        return ([(n.type,n.label,getattr(n,'operation',''),getattr(n,'blend_type',''),getattr(n,'uv_map',''),n.image.name if n.type=='TEX_IMAGE' and n.image else '',section(n.node_tree) if n.type=='GROUP' else None) for n in nodes],
                sorted((nodes.index(l.from_node),l.from_socket.identifier,nodes.index(l.to_node),l.to_socket.identifier) for l in tree.links))
    return hashlib.sha256(json.dumps(section(m.node_tree),ensure_ascii=False).encode()).hexdigest()

def snapshot():
    from array import array
    seen=set();h=hashlib.sha256();meshes=0;layers=0
    for o in sorted(bpy.context.scene.objects,key=lambda o:o.name):
        h.update(repr((o.name,o.type,o.parent.name if o.parent else '',tuple(tuple(r) for r in o.matrix_world))).encode())
        if o.type!='MESH' or o.data in seen:continue
        meshes+=1;me=o.data;seen.add(me)
        for coll,n,field,ty in [(me.vertices,3,'co','f'),(me.loops,1,'vertex_index','i'),(me.polygons,1,'material_index','i')]:
            a=array(ty,[0])*(n*len(coll));coll.foreach_get(field,a);h.update(a.tobytes())
        for uv in me.uv_layers:
            v=array('f',[0])*(2*len(uv.data));uv.data.foreach_get('uv',v)
            h.update(uv.name.encode());h.update(v.tobytes());layers+=1
    return {'meshes':meshes,'layers':layers,'hash':h.hexdigest()}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--age',default=1.,type=float)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not 0<=args.age<=2:raise ValueError('岁月痕迹范围为 0..2')
    src=args.source.resolve(strict=True);out=args.output.resolve()
    if out.exists():raise FileExistsError('请用全新的输出目录')
    if not bpy.app.background or bpy.data.filepath:raise RuntimeError('仅支持独立后台进程')
    before=digest(src)
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=True,use_scripts=False)
    bpy.context.view_layer.update()
    state=snapshot()
    packed={Path(im.name).stem:im for im in bpy.data.images if im.source=='FILE' and im.packed_file}
    if not {'fixings','ground','flow','glass','rooms_C','pane_N'}<=set(packed):
        raise ValueError('此工程没有内嵌的 V5 图集和分窗材质，请走台账写实入口。')
    spec=json.loads((LOOK/"recipes.json").read_text("utf8"))
    rows={}
    for name in sorted(spec):
        m=bpy.data.materials.get(name)
        if not m or not m.use_nodes or not m.get('V5_材质'):continue
        groups=[n for n in m.node_tree.nodes if n.type=='GROUP' and n.inputs.get('岁月痕迹')]
        if len(groups)!=1:continue
        old=graph(m)
        n=groups[0]
        # Keep all authored node defaults, especially drapes, and adjust only requested gain.
        socket=n.inputs['岁月痕迹']
        if args.age!=1.:
            socket.default_value=min(2.,max(0.,socket.default_value*args.age))
        rows[name]={'graph':old,'weather_gain':socket.default_value}
    if not rows:raise ValueError('没有兼容的材质节点')
    reset_browser()
    bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene;sc['Campus Model']='v0.3.0 · 保真重建'
    sc['保真说明']='使用原几何、原双 UV、原地表和墙面磨损图，不随机重排。'
    sc['相对旧化倍率']=args.age
    out.mkdir(parents=True)
    result=out/'原场景-保真重建.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(result),compress=True,relative_remap=False)
    bpy.ops.wm.open_mainfile(filepath=str(result),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    if snapshot()!=state:raise ValueError('重开后几何或 UV 改变')
    for k,v in rows.items():
        if graph(bpy.data.materials[k])!=v['graph']:raise ValueError('重开材质不一致：'+k)
    if digest(src)!=before:raise ValueError('源文件发生了变化')
    report=dict(source_sha256=before,output_sha256=digest(result),geometry=state,age=args.age,
                preserved=len(rows),graphs=rows,images=len(packed))
    (out/'保真核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('PRESERVE_OK',len(rows),len(packed),state,flush=True)
if __name__=='__main__':main()
