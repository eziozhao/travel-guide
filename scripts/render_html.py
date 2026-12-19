"""Offline body, embedded local images and optional live route frames."""
import base64
from html import escape
from pathlib import Path
from components import ASSETS, need, web


def media(root, name):
    path = (root / name).resolve()
    need(not Path(name).is_absolute() and path.is_relative_to(root.resolve()) and path.is_file(),
         '图片缺失或超出资料目录 '+name)
    data = path.read_bytes()
    if data.startswith(b'\xff\xd8\xff') and b'\xff\xd9' in data:
        subtype = 'jpeg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n') and b'IEND' in data:
        subtype = 'png'
    elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        subtype = 'webp'
    else:
        raise ValueError('图片需为 JPEG、PNG 或 WebP '+name)
    return 'data:image/'+subtype+';base64,'+base64.b64encode(data).decode('ascii')


def rich(parts):
    result = []
    for s in parts:
        v = escape(s['text']).replace('\n','<br>')
        if 'date' in s:
            v = '<time>'+escape(s['date'])+(' — '+escape(s['end']) if 'end' in s else '')+'</time>'
        if s.get('bold'):
            v = '<strong>'+v+'</strong>'
        if 'color' in s:
            v = '<span class="'+escape(s['color'])+'">'+v+'</span>'
        if 'link' in s:
            v = '<a target="_blank" rel="noopener noreferrer" href="'+escape(web(s['link']))+'">'+v+'</a>'
        result.append(v)
    return ''.join(result)


def render(page, root, demo=False, offline=False):
    counter = 0

    def pic(asset, caption):
        if demo:
            return '<div class="placeholder">结构示例 · 非实景</div>'
        return '<img alt="'+escape(caption)+'" src="'+media(root,asset)+'">'

    def children(node):
        parts = node.get('children',[])
        output = []
        for i,child in enumerate(parts):
            if child.get('component')=='map_backup':
                if not offline:
                    output.append(draw(child))
            elif child['type']=='embed' and offline:
                need(i+2<len(parts) and parts[i+2].get('component')=='map_backup',
                     '离线版缺少真实地图截图')
                output.append(draw(parts[i+2]['children'][0]))
            else:
                output.append(draw(child))
        return ''.join(output)

    def draw(node):
        nonlocal counter
        k = node['type']
        kids = node.get('children',[])
        title = rich(node.get('text',[]))
        icon = escape(node.get('icon',''))
        cls = ' class="'+node.get('color','')+' bg-'+node.get('background','')+'"'
        if k == 'tab':
            buttons, panels = [], []
            for i, child in enumerate(kids):
                counter += 1
                key = str(counter)
                buttons.append(f'<button role="tab" id="b{key}" aria-controls="p{key}" '
                               f'aria-selected="{str(i==0).lower()}" tabindex="{-1 if i else 0}">'+
                               escape(child.get('icon',''))+' '+rich(child['text'])+'</button>')
                panels.append(f'<section role="tabpanel" id="p{key}" aria-labelledby="b{key}"'+
                              (' hidden' if i else '')+'>'+children(child)+'</section>')
            return '<div class="tabs"><div role="tablist">'+''.join(buttons)+'</div>'+''.join(panels)+'</div>'
        if k == 'column_list':
            sizes = ' '.join(str(x['ratio'])+'fr' for x in kids)
            return '<div class="grid" style="grid-template-columns:'+sizes+'">'+children(node)+'</div>'
        if k == 'column':
            return '<div>'+children(node)+'</div>'
        if k == 'callout':
            return '<aside'+cls+'>'+icon+'<div>'+children(node)+'</div></aside>'
        if k == 'table':
            cols = ''.join(f'<col style="width:{n}px">' for n in node['widths'])
            return f'<div class="scroll"><table style="min-width:{sum(node["widths"])}px"><colgroup>'+cols+'</colgroup>'+''.join(
                row(row_data,i==0) for i,row_data in enumerate(kids))+'</table></div>'
        if k == 'image':
            attr = ' class="route-capture"' if node.get('component')=='route_capture' else ''
            note = '　·　打开导航需联网' if attr else ''
            return '<figure'+attr+'>'+pic(node['asset'],node['caption'])+'<figcaption>'+escape(node['caption'])+note+'</figcaption></figure>'
        if k == 'embed':
            cap = escape(node['caption'])
            frame = ('<div class="placeholder">交互地图示例 · 未联网</div>' if demo else
                     f'<iframe loading="lazy" referrerpolicy="no-referrer" title="{cap}" height="{node["height"]}" '
                     f'src="{escape(web(node["url"]))}"></iframe>')
            return '<figure class="live-map">'+frame+'<figcaption>'+cap+'</figcaption></figure>'
        if k == 'to_do':
            return '<label><input type="checkbox"'+(' checked' if node['checked'] else '')+'><span>'+title+'</span></label>'
        if k == 'divider':
            return '<hr>'
        tag = {'sub_header':'h2','sub_sub_header':'h3','text':'p','toggle':'span','bulleted_list':'li'}[k]
        if node.get('collapsible'):
            attr = ' class="map-backup"' if node.get('component')=='map_backup' else ''
            return '<details'+attr+'><summary'+cls+'><'+tag+'>'+title+'</'+tag+'></summary>'+children(node)+'</details>'
        return '<'+tag+cls+'>'+title+'</'+tag+'>'

    def row(node, header):
        tag = 'th' if header else 'td'
        return '<tr class="bg-'+node.get('background','')+'">'+''.join(
            '<'+tag+'>'+rich(cell)+'</'+tag+'>' for cell in node['cells'])+'</tr>'

    name = escape(page['title'])
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>'+name+'</title><style>'+
            (ASSETS/'guide.css').read_text(encoding='utf8')+'</style><body><header>'+
            pic(page['cover'],name)+'</header><main><h1>'+escape(page['icon'])+' '+name+'</h1>'+
            children(page)+'</main><script>'+(ASSETS/'guide.js').read_text(encoding='utf8')+
            '</script></body></html>\n')
