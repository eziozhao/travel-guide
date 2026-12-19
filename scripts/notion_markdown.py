"""Read the connector's XML-like Notion Markdown subset without a layout or network."""
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from components import SPEC, need, string
from notion_snapshot import merged


def page_id(value):
    raw = urlsplit(string(value)).path.rstrip('/').split('/')[-1]
    match = re.search(r'(?:^|-)([0-9a-fA-F]{8}(?:-?[0-9a-fA-F]{4}){3}-?[0-9a-fA-F]{12})$',raw)
    need(match,'请提供完整页面 ID 或页面链接')
    return match[1].replace('-','').lower()


def style(color):
    if not color or color=='default':
        return {}
    bg = color.endswith('_bg')
    v = color[:-3] if bg else color
    return {'background' if bg else 'color':'teal' if v=='green' else v}


def inline(el, flags=None):
    attrs = flags or {}
    out = []
    def add(s):
        if not s:
            return
        start = 0
        for m in re.finditer(r'\[([^\]]+)\]\((https?://[^()\s]+)\)',s):
            if start<m.start():
                out.append(dict(text=s[start:m.start()],**attrs))
            out.append(dict(text=m[1],link=m[2],**attrs))
            start = m.end()
        if s[start:]:
            out.append(dict(text=s[start:],**attrs))
    add(el.text)
    for c in el:
        if c.tag=='br':
            add('\n')
        elif c.tag=='date':
            need(set(c.attrib)<={'start','end'} and not len(c) and not c.text,'未支持的日期格式')
            out.append(dict(text=c.attrib['start'],date=c.attrib['start'],**attrs,
                            **({'end':c.attrib['end']} if 'end' in c.attrib else {})))
        elif c.tag in ('b','span'):
            marks = {'bold':True} if c.tag=='b' else style(c.attrib['color'])
            out.extend(inline(c,{**attrs,**marks}))
        else:
            raise ValueError('直连回读未支持的行内格式 '+c.tag)
        add(c.tail)
    if out:
        out[0]['text'] = out[0]['text'].lstrip('\r\n')
        out[-1]['text'] = out[-1]['text'].rstrip('\r\n')
    return [p for p in out if p['text']]


def parse(text, heights):
    need(text.count('<content>')==text.count('</content>')==1,'直连正文不完整，需要完整 fetch')
    body = text.split('<content>',1)[1].split('</content>',1)[0]
    need(not re.search(r'<!|<\?|<line\b|<truncated\b|<unknown\b',body),'直连结果截断或包含不支持的标记')
    lines = []
    end = None
    for raw in body.splitlines():
        row = raw.strip(' \t\r')
        if not row:
            continue
        if end:
            lines.append(row)
            if end in row:
                end = None
            continue
        match = re.match(r'<(td|image|embed|file|p)\b[^>]*>',row)
        if match and not match[0].endswith('/>') and '</'+match[1]+'>' not in row:
            end = '</'+match[1]+'>'
        if re.match(r'</?(?:tabs?|columns?|callout|toggle|table|colgroup|col|tr|td|image|embed|file|p)\b',row):
            lines.append(row)
        else:
            need(not row.startswith('|'),'普通管道表没有列宽，请补原生块回读')
            lines.append('<line>'+row+'</line>')
    xml = re.sub(r'&(?!(?:amp|quot|apos|gt|lt|#\d+|#x[\da-fA-F]+);)','&amp;', '\n'.join(lines))
    try:
        root = ET.fromstring('<content>'+xml+'</content>')
    except ET.ParseError as exc:
        raise ValueError('直连正文标记不完整 '+str(exc)) from exc
    sizes = iter(heights)

    def node(el):
        tag, a = el.tag,el.attrib
        out = dict(type=tag,**style(a.get('color')))
        if 'icon' in a:
            out['icon'] = a['icon']
        if tag in ('line','p'):
            raw = el.text or ''
            out['type'] = 'text'
            if raw=='---':
                return dict(type='divider')
            for mark,kind in [('### ','sub_sub_header'),('## ','sub_header'),('- [ ] ','to_do'),
                              ('- [x] ','to_do'),('- ','bulleted_list')]:
                if raw.startswith(mark):
                    out['type'] = kind
                    el.text = raw[len(mark):]
                    if kind=='to_do':
                        out['checked'] = 'x' in mark
                    break
            spans = inline(el)
            if spans:
                out['text'] = spans
        elif tag in ('image','embed','file'):
            src = a['source']
            out['caption'] = ''.join(x['text'] for x in inline(el))
            if tag=='embed':
                height = next(sizes,None)
                need(type(height) is int and height>0,'请按回读顺序补齐实测 embed_heights')
                out.update(url=src,height=height)
            else:
                uri = urlsplit(src)
                need(uri.scheme=='notion-file-block' and uri.netloc and uri.path.strip('/'),'缺少原生文件引用')
                out['asset'] = 'notion-file:'+uri.path.split('/')[-1]
        elif tag=='table':
            cols = el.find('colgroup')
            need(cols is not None and len(cols) and el[0] is cols and all(c.tag=='col' for c in cols)
                 and all(r.tag=='tr' for r in el[1:]),'表格缺列宽或原生行')
            out.update(header=a.get('header-row')=='true',widths=[int(c.attrib['width']) for c in cols],
                       children=[node(r) for r in el[1:]])
        elif tag=='tr':
            need(all(c.tag=='td' for c in el),'表格含未知单元格')
            out.update(type='table_row',cells=[inline(c) for c in el])
        elif tag in ('content','tabs','tab','toggle','columns','column','callout'):
            need(not (el.text or '').strip() and all(not (c.tail or '').strip() for c in el),
                 '未解析的容器文字 '+tag)
            parts = [node(c) for c in el]
            if tag in ('tab','toggle'):
                need(parts and set(parts[0])=={'type','text'} and parts[0]['type']=='text','缺少标签或折叠标题')
                out['text'] = parts.pop(0)['text']
                if tag=='toggle':
                    out.update(collapsible=True,type={None:'toggle','h2':'sub_header','h3':'sub_sub_header'}[a.get('heading')])
                else:
                    out['type'] = 'text'
            elif tag=='column':
                out['ratio'] = round(float(a['ratio'])/100,5)
            elif tag in ('columns','tabs'):
                out['type'] = {'columns':'column_list','tabs':'tab'}[tag]
            if parts:
                out['children'] = parts
        else:
            raise ValueError('直连回读未支持的块 '+tag)
        return out
    result = node(root)
    need(result.get('children') and not list(sizes),'正文为空或实测地图数量不符')
    return merged(result['children'])


def extract_fetch(fetch, measurements, target):
    need(page_id(fetch['id'])==page_id(target) and not fetch.get('has_more') and not fetch.get('truncated'),
         '直连页面不符或结果未取全')
    if fetch.get('url'):
        need(page_id(fetch['url'])==page_id(target),'直连页面链接不符')
    text = string(fetch['text'])
    need(not re.search(r'<(?:truncated|unknown)\b',text),'直连结果不完整')
    header = re.search(r'<page\b[^>]*\burl="([^"]+)"',text)
    if header:
        need(page_id(header[1])==page_id(target),'正文页面链接不符')
    icon = fetch['icon']
    width = fetch.get('full_width',measurements.get('full_width'))
    need(type(width) is bool,'缺少页面全宽实测')
    cover = fetch.get('cover') or measurements.get('cover')
    need(isinstance(cover,str) and cover.startswith(('notion-file:','attachment:')),'须补实测原生封面标识')
    return dict(version=SPEC['version'],title=string(fetch['title']),full_width=width,cover=cover,
                icon=string(icon['emoji'] if isinstance(icon,dict) else icon),
                children=parse(text, measurements.get('embed_heights',[])))
