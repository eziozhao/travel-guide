"""G318 presentation components. The output is a portable plan, never an API request."""
import json
from pathlib import Path
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
SPEC = json.loads((ASSETS / 'g318.json').read_text(encoding='utf-8'))


def need(cond, message):
    if not cond:
        raise ValueError(message)


def show_credits(data):
    enabled = data['guide'].get('show_credits', False)
    need(type(enabled) is bool, 'guide.show_credits 必须是布尔值')
    return enabled


def string(value):
    need(isinstance(value, str) and value.strip(), '缺少文字或类型错误')
    return value


def web(url):
    parsed = urlsplit(string(url))
    need(parsed.scheme in ('https', 'http') and parsed.hostname and not parsed.username
         and not any(c.isspace() for c in url), '需要完整的 HTTP(S) 链接')
    return url


def span(text, **marks):
    return dict(text=string(text), **marks)


def rich(value):
    if isinstance(value, list):
        need(value, '空的富文本')
        return [item for part in value for item in (
            [{'text':part}] if isinstance(part,str) and part and not part.strip() else rich(part))]
    if isinstance(value, dict):
        need(set(value) <= {'text', 'bold', 'color', 'link', 'date', 'end'}, '未知文字属性')
        string(value['text'])
        if 'color' in value:
            need(value['color'] in ('teal','gray','orange','blue','red','brown'), '未知文本颜色')
        if 'link' in value:
            web(value['link'])
        return [value]
    return [span(value)]


def date(day, end=None):
    return span(day, date=day, **({'end': end} if end and end != day else {}))


def block(kind, text=None, children=(), **attrs):
    result = {'type': kind, **attrs}
    if text is not None:
        result['text'] = rich(text)
    if children:
        result['children'] = list(children)
    return result


def text(value, **attrs):
    return block('text', value, **attrs)


def label(key, value, color=None):
    return text([span(key, bold=True, **({'color': color} if color else {})), '　', value])


def chapter(tab, n, title=None, suffix='', **values):
    name = title or SPEC['tabs'][tab][2][n-1].format(**values)
    return heading(n, string(name) + suffix)


def heading(n, name):
    return block('sub_header', [span(f'{n:02d}', color='teal'), '　' + name])


def fold(name, children, level=0, **attrs):
    need(children, '折叠内容不能为空')
    return block({0: 'toggle', 2: 'sub_header', 3: 'sub_sub_header'}[level],
                 name, children, collapsible=True, **attrs)


def callout(icon, color, *content):
    return block('callout', children=content, icon=icon, background=color)


def columns(parts, ratios):
    need(len(parts) == len(ratios) and abs(sum(ratios)-1) < 1e-5, '分栏比例不匹配')
    return block('column_list', children=[
        block('column', children=part, ratio=r) for part, r in zip(parts, ratios)])


def cards(key, entries):
    need(len(entries) == 4, '摘要需要四项')
    return columns([[callout(icon, color, text([span(high, bold=True), span('\n'+string(detail), color='gray')]))]
                    for (icon, color), (high, detail) in zip(SPEC['cards'][key], entries)], [.25]*4)


def table(name, rows, *, highlights=None, replace=None):
    color, widths, titles = SPEC['tables'][name]
    titles = [(replace or {}).get(i, s) for i, s in enumerate(titles)]
    need(rows, name + ' 没有正文行')
    out = []
    for i, row in enumerate([titles] + rows):
        need(isinstance(row, (list, tuple)) and len(row) == len(titles), f'{name} 第 {i} 行列数错误')
        bg = color if not i else (highlights or {}).get(i)
        need(bg in (None, 'teal', 'gray', 'blue', 'orange', 'red', 'yellow'), '未知行颜色')
        out.append(block('table_row', cells=[rich(v) for v in row], **({'background': bg} if bg else {})))
    return block('table', children=out, header=True, widths=list(widths), component=name)


def tabs(groups):
    need(groups and len({name for _, name, _ in groups}) == len(groups), '页签缺失或重名')
    return block('tab', children=[block('text', name, content, **({'icon': icon} if icon else {}))
                                  for icon, name, content in groups])


def image(item):
    return block('image', asset=string(item['path']), caption=string(item['caption']))


def knowledge(topic, sections):
    need(2 <= len(sections) <= 3, '科普需要 2—3 节')
    body = []
    for head, paragraph in sections:
        body.extend([text(span(head, color='blue', bold=True)), text(paragraph)])
    return fold(span(topic, color='blue'), body)


def sight(a, index, altitude_notes=None):
    role = {'main':'主线', 'enroute':'途经', 'optional':'顺路', 'backup':'备选'}[a['role']]
    need(a.get('layout','columns') in ('columns','panorama'), '未知景点布局')
    pics = [image(v) for v in a['images']]
    heading = block('sub_sub_header', [span(f'{index:02d}', color='teal'),
                                        '　'+a['name']+'  ·  '+string(a['focus'])])
    when = text([span(role, color='teal' if role in ('主线','顺路') else 'orange', bold=True),
                 '　', span(a['when'], color='gray')])
    story = knowledge(a['topic'], a['story'])
    practical = [label(name,a[k]) for k,name in [('entry','入口与停车'),('fees','费用')] if a.get(k)]
    access = fold('入口、停车与费用', practical+[text(span('查看地点',link=a['location_url']))])
    summary = text(a['summary'])
    if altitude_notes:
        summary = text([a['summary'], span('\n'+'\n'.join(altitude_notes))],component='sight_altitude')
    body = [summary, label('拍摄建议', a['photo_spot'], 'teal'), story, access]
    images = pics[:1] + ([fold(a['name']+' · 更多实景', pics[1:])] if len(pics)>1 else [])
    sides, widths = [images, [heading, when, *body]], SPEC['photo_columns']
    if index % 2 == 0:
        sides, widths = sides[::-1], widths[::-1]
    return [columns(sides, widths)]


def checklist(items):
    need(isinstance(items, list) and items, '清单不能为空')
    result = []
    for item in items:
        value = {'text':item} if isinstance(item, str) else item
        checked = value.get('checked', False)
        need(type(checked) is bool, '待办状态必须为布尔值')
        result.append(block('to_do', value['text'], checked=checked))
    return result


def leg_map(leg, credits):
    url = web(leg['url'])
    frame = block('embed', url=url, height=SPEC['map_height'], caption=leg['pair'])
    link = text([span('在'+leg.get('provider','百度地图')+'打开 ↗', link=url),
                 '　·　'+leg['time']+'　·　'+leg['distance']+'公里'])
    if 'screenshot' not in leg:
        need(not leg.get('blocked'), '预览受阻须补真实地图截图')
        return [frame,link]
    shot = leg['screenshot']
    caption = leg['pair']+('　·　'+string(shot['credit']) if credits else '')
    photo = block('image',asset=string(shot['path']),caption=caption,component='route_capture')
    if leg.get('blocked'):
        return [photo, link, text(span('在线预览受限 · '+string(leg['blocked']),color='gray'))]
    return [frame,link,fold('查看备用地图截图 · '+leg['pair'],[photo],component='map_backup')]


def map_group(group, credits):
    legs = group['legs']
    result = [text(span(group['route'], bold=True)), text(group['note'])]
    if len(legs) == 1:
        result.extend(leg_map(legs[0], credits))
    elif legs:
        result.append(tabs([(None, leg['pair'], leg_map(leg, credits)) for leg in legs]))
    else:
        result.append(text(group['connection']))
    return None, group['label'], result
