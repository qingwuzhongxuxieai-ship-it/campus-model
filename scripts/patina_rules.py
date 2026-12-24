"""Portable material routing. No scene coordinates or campus-specific IDs."""
from pathlib import Path
from hashlib import sha256
import math
import json
import re

PLASTER='白色外墙漆'
TILE='米白面砖 | 240 × 120'
DORM='浅暖灰面砖'
TRIM='乳白石材压顶'
ALUMINUM='窗框 | 香槟银'
ROOF='平屋顶 | 浅灰'
PAVING='门前铺装 | 灰花岗石'
GLASS='蓝灰反射玻璃 '
WALL_CHOICES={'米白面砖':TILE,'暖灰面砖':DORM,'白色外墙漆':PLASTER,'灰蓝釉砖':'西山墙 | 灰蓝釉砖','模板混凝土':'混凝土 | 模板','灰岩墙裙':'灰岩墙裙'}
SKINS={'教学楼':TILE,'宿舍':DORM,'食堂':PLASTER,'体量':PLASTER}
PARTS={}
for material,words in (
    (TRIM,'层带 女儿墙 压顶 墙顶收边 弧形层板 楼梯间 排风机房 山墙分格 门柱'),
    ('灰岩墙裙','门柱基座 栏板 侧栏'),
    (PLASTER,'门厅 雨棚 遮阳 阳台'),
    ('窗台 | 滴水沿','窗台'),
    (ALUMINUM,'窗框 窗梃 横梃'),
    ('门扇 | 氟碳铝框','门框 门楣'),
    ('门楣 | 深蓝烤漆','门面楣板'),
    ('护栏 | 白色烤漆','栏杆 扶手 防撞条'),
    ('拉丝不锈钢','把手 楼梯扶手 楼梯立柱 梯栏 梯扶手 坡道立柱 坡道扶手'),
    ('深灰钢','弧面横梃 弧面竖梃 弧窗收边 外机面板 外机支架 板栅 顶盖格栅 百叶'),
    ('铝灰','板框 风机罩 光伏支架'),
    ('镀锌钢','风管 排气罩 屋顶风机 外机格栅'),
    ('空调白','空调外机'),
    (PAVING,'外梯 平台 楼梯踏步 楼层平台 折返平台 侧坡道'),
    (ROOF,'平屋面'),
    ('玻璃门 | 烟灰','门扇'),
    ('西楼梯间 | 青灰玻璃','弧面玻璃'),
    (GLASS+'07','太阳能板'),
    (GLASS+'01','窗玻璃'),
):
    for key in words.split():PARTS[key]=material

def choice(kind,tag='',override=None):
    if not tag or tag=='突出墙体':return WALL_CHOICES.get(override,SKINS.get(kind,PLASTER))
    if tag in ('窗帘 00','窗帘 01','窗帘 02','窗帘 03','窗帘 04'):return tag
    if tag=='勒脚':return '灰岩墙裙'
    if tag=='卷材压缝':return '楼顶分格 | 防水条'
    return PARTS.get(tag,TRIM)

def site_material(name):
    if name=='校界地块' or '内场' in name or '草地' in name:return '草地 | 新叶'
    if re.match(r'^R[0-9]+$',name):return '沥青 | 细裂纹'
    if '跑道' in name:return '塑胶面层 | 跑道'
    if '球场' in name:return '球场 | 旧绿'
    return '混凝土 | 模板'

def options(project,ids,age=None,seed=None,atlas=None):
    path=Path(project)/'材质.json'
    obj=json.loads(path.read_text('utf-8-sig')) if path.is_file() else {}
    if not isinstance(obj,dict) or set(obj)-{'岁月痕迹','种子','磨损图尺寸','外墙'}:
        raise ValueError('材质.json 仅支持 岁月痕迹、种子、磨损图尺寸、外墙')
    scale=float(obj.get('岁月痕迹',1.0) if age is None else age)
    if not math.isfinite(scale) or not 0<=scale<=2:raise ValueError('岁月痕迹需在 0 到 2 之间')
    key=seed if seed is not None else obj.get('种子',221)
    res=atlas if atlas is not None else obj.get('磨损图尺寸',4096)
    if not isinstance(key,int) or not 0<=key<2**31:raise ValueError('种子需为 0..2147483647 的整数')
    if res not in (1024,2048,4096,8192):raise ValueError('磨损图尺寸应为 1024 / 2048 / 4096 / 8192')
    by_id=obj.get('外墙',{})
    if not isinstance(by_id,dict):raise ValueError('外墙应为按建筑编号配置的对象')
    for k,v in by_id.items():
        if k not in ids:raise ValueError('材质配置中有未知楼号：'+k)
        if v not in WALL_CHOICES:raise ValueError('外墙样式应为：'+' / '.join(WALL_CHOICES))
    return dict(age=scale,seed=key,atlas=int(res),walls=by_id)

def seed_of(identifier,base):
    return int.from_bytes(sha256((str(base)+'|'+identifier).encode('utf8')).digest()[:4],'little')

def surfaces(folder):
    folder=Path(folder)
    required=set(json.loads((folder/'maps.json').read_text('utf-8-sig')))
    if len(required)!=40 or not all(re.fullmatch('[a-zA-Z0-9_]+',k) for k in required):
        raise ValueError('材质库清单异常')
    return {stem+'.jpg' for stem in required}|{'sky.hdr'}

def resolve_library(root,mode='auto'):
    expected=surfaces(root)
    if mode not in ('auto','local','portable'):raise ValueError('未知材质库')
    local=root.parent/'local-look'
    choose_local=mode=='local' or (mode=='auto' and local.is_dir())
    p=local if choose_local else root
    table=json.loads((p/'hashes.json').read_text('utf-8-sig'))
    if set(table)!=expected:raise ValueError('材质包文件列表不匹配：'+str(p))
    for n in expected:
        if sha256((p/n).read_bytes()).hexdigest()!=table[n]:
            raise ValueError('贴图校验失败：'+n)
    return p,'local' if choose_local else 'portable'
