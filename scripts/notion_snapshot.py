"""Offline adapter for an explicitly supplied Notion blocks-v3 subtree export.

No clipboard, browser, account or network access. Unknown variants fail closed.
"""
from components import need, string


def spans(raw):
    parts = []
    for chunk in raw:
        text = chunk[0]
        flags = {}
        for mark in chunk[1] if len(chunk)>1 else []:
            key = mark[0]
            if key=='b':
                flags['bold'] = True
            elif key=='h':
                flags['color'] = mark[1]
            elif key=='a':
                flags['link'] = mark[1]
            elif key=='d':
                text = flags['date'] = mark[1]['start_date']
                if mark[1].get('end_date'):
                    flags['end'] = mark[1]['end_date']
            else:
                raise ValueError('存在未识别的富文本标记 '+key)
        parts.append(dict(text=text,**flags))
    return parts


def merged(obj):
    """Adjacent equal styles can be split differently by Notion."""
    if isinstance(obj,dict):
        return {k:merged(v) for k,v in obj.items()}
    if isinstance(obj,list):
        out = []
        for v in obj:
            v = merged(v)
            if isinstance(v,dict) and isinstance(v.get('text'),str) and 'date' not in v and out and (
                    {k:w for k,w in v.items() if k!='text'}==
                    {k:w for k,w in out[-1].items() if k!='text'}):
                out[-1]['text'] += v['text']
            else:
                out.append(v)
        return out
    return obj


def extract(meta, blocks):
    seen = set()
    records = {}
    for item in blocks:
        for key,entry in item['blockSubtree']['block'].items():
            v = entry['value']
            need(v.get('id',key)==key and (key not in records or records[key]==v),'块标识冲突')
            records[key] = v

    def convert(key, order=None):
        need(key not in seen,'重复块引用或循环')
        seen.add(key)
        raw = records[key]
        kind = raw['type']
        props, form = raw.get('properties',{}),raw.get('format',{})
        children = raw.get('content',[])
        out = {'type':kind}
        color = form.get('block_color')
        if color and color!='default':
            if color.endswith('_background'):
                out['background'] = color[:-11]
            else:
                out['color'] = color
        if form.get('page_icon'):
            out['icon'] = form['page_icon']
        if kind=='toggle' or form.get('toggleable'):
            out['collapsible'] = True
        if kind=='column':
            out['ratio'] = round(form['column_ratio'],5)
        elif kind=='table':
            order = form['table_block_column_order']
            need(len(order)==len(set(order)),'重复的列标识')
            out['header'] = form['table_block_column_header']
            out['widths'] = [form['table_block_column_format'][col]['width'] for col in order]
        elif kind=='table_row':
            need(order,'表格行缺少列顺序')
            out['cells'] = [spans(props.get(col,[])) for col in order]
        elif kind in ('image','embed'):
            source = string(props['source'][0][0])
            out['caption'] = ''.join(s['text'] for s in spans(props['caption']))
            if kind=='image':
                out['asset'] = source
            else:
                out.update(url=source,height=form['block_height'])
        elif kind=='to_do':
            flag = props['checked'][0][0]
            need(flag in ('Yes','No'),'待办状态未知')
            out['checked'] = flag=='Yes'
        if props.get('title') and kind not in ('table_row','image','embed'):
            out['text'] = spans(props['title'])
        if children:
            out['children'] = [convert(k,order) for k in children]
        if kind=='callout' and out.get('text'):
            out.setdefault('children',[]).insert(0,dict(type='text',text=out.pop('text')))
        return out

    need('children' not in meta and blocks,'原生导出需要独立页面元数据与非空正文')
    return dict(meta,children=[convert(item['blockId']) for item in blocks])
