"""A completely offline single-file viewer, built entirely from the current, tested GLB."""
import base64, json, html, gzip
from pathlib import Path
HERE=Path(__file__).resolve().parent/'viewer'

def write_viewer(data,out,report,original):
    def get(name):return (HERE/name).read_text('utf-8-sig')
    rows=[]
    for b in data['buildings']:
        k=b['id'];d=original.get(k,{})
        rows.append({**{n:b[n] for n in ('id','name','kind','doors','w','d','h','angle','x','y','z','levels')},
                     'parts':{tag:int(n//12) for tag,n in d.items()}})
    # The first frame is selected by physical extent and type, never a campus-specific ID.
    catalog=dict(title=data['title'],bounds=data['bounds'],items=rows,profile=report['profile'],
                 outline=data['border'],paths=data['roads'],
                 age=report['options']['age'],materials=report['look']['materials'],
                 overlays=report['wear']['islands'],roads=len(data['roads']))
    src=out/'校园写实.glb'
    payload=base64.b64encode(gzip.compress(src.read_bytes(),compresslevel=4,mtime=0)).decode('ascii')
    catalog['size']=src.stat().st_size
    def js(name):
        return get(name).replace('</script','<\\/script')
    # Replace literal tokens once, never re-interpolate arbitrary project names.
    import re
    parts={'TITLE':html.escape(data['title']),'STYLE':get('style.css'),
           'CATALOG':json.dumps(catalog,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e'),
           'LIB':js('engine.min.js'),'LICENSE':html.escape(get('THREE-LICENSE.txt')),
           'GLB':payload,'CAMERA':js('camera.js').replace('export function ','function '),
           'APP':js('app.js')}
    doc=re.sub('@@([A-Z]+)@@',lambda m:parts[m.group(1)],get('page.html'))
    target=out/'校园漫游.html'
    target.write_bytes(doc.encode('utf-8'))
    print('VIEWER',target.name,len(rows),src.stat().st_size,flush=True)
