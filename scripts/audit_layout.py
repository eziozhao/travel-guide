"""Independent G318 invariants, structural diff and post-publication evidence checks."""
from collections import Counter
from copy import deepcopy
import re
from components import SPEC, need, string, rich, show_credits
from elevation import assess
from route_options import options
from notion_snapshot import extract, merged
from notion_markdown import extract_fetch


def walk(node):
    if 'type' in node:
        yield node
    for child in node.get('children', []):
        yield from walk(child)


def plain(spans):
    return ''.join(s['text'] for s in spans)


def inspect(plan, data):
    """Check the produced tree against invariants independent of the builder."""
    decision = assess(data)
    choice = options(data, decision)
    top = plan['children']
    need(plan['version']==SPEC['version'] and plan['full_width'] is True, '页面版本或全宽错误')
    need([n['type'] for n in top]==['text','column_list','text','tab'], '首屏结构错误')
    need(top[0].get('color')=='teal' and top[0]['text'][-1]['date']==data['trip']['start_date'],
         '首行颜色或原生日期错误')
    groups = top[3]['children']
    need(len(groups)==4, '主页签应为四个')
    route, cost, transport, book = [g['children'] for g in groups]
    for i,(tab,(icon,name,sections)) in enumerate(zip(groups,SPEC['tabs'])):
        if i==2:
            name = data['transport'].get('tab',name)
            icon = data['transport'].get('icon',icon)
        need(tab['type']=='text' and tab['icon']==icon and plain(tab['text'])==name, '主页签顺序或图标不符')
        heads = [n for n in tab['children'] if n['type']=='sub_header' and not n.get('collapsible')]
        if i==0:
            sections = [v.format(count=len(data['attractions'])) for v in sections]
            if choice.overview=='none':
                sections.remove('每日行程')
            if choice.images:
                sections[1] = choice.title
            else:
                del sections[1]
            need([plain(h['text'][1:]) for h in heads]==['　'+s for s in sections],
                 '路线章节缺失、多余或错序')
            if choice.images:
                start = route.index(heads[1])+1
                for j,key in enumerate(choice.images):
                    chart,ref = route[start+j],data['guide'][key]
                    need(chart['type']=='image' and chart['asset']==ref['path'] and chart['caption']==ref['caption'],
                         '附图位置或说明不符 '+key)
        need(len(heads)==len(sections), name+' 章节数量不符')
        for j,h in enumerate(heads,1):
            need(h['text'][0]=={'text':f'{j:02d}','color':'teal'} and h['text'][1]['text'].startswith('　')
                 and 'color' not in h and all('color' not in s for s in h['text'][1:]),
                 name+' 章节编号或颜色不符')
    for key,node in [('summary',top[1]),('cost',cost[0])]:
        cols = node['children']
        need(node['type']=='column_list' and len(cols)==4,key+' 摘要应为四栏')
        for col,(icon,bg) in zip(cols,SPEC['cards'][key]):
            card, = col['children']
            need(col['type']=='column' and col['ratio']==.25 and card['type']=='callout' and
                 card['background']==bg and card['icon']==icon, key+' 卡片位置或配色不符')
    days, sights = data['days'], data['attractions']
    credits = show_credits(data)
    credit_groups = [n for n in walk(plan) if n['type']=='toggle' and plain(n['text'])=='实景摄影与署名']
    need(len(credit_groups)==int(credits), '摄影署名折叠与展示设置不符')
    if credits:
        need(len(credit_groups[0]['children'])==sum(len(a['images']) for a in sights),'摄影署名条目不完整')
    def dark(node):
        return 'color' not in node and all('color' not in s for s in node.get('text',[]))
    def knowledge(node):
        sections = node['children']
        need('color' not in node and [s.get('color') for s in node['text']]==['blue']
             and len(sections) in (4,6) and all(
                 'color' not in part and (dark(part) if j%2 else
                   all(s.get('color')=='blue' and s.get('bold') for s in part['text']))
                 for j,part in enumerate(sections)), '科普标题蓝色，正文必须默认色')
    need(dark(top[2]),'导语正文必须默认色')
    knowledge(next(n for n in route if n['type']=='toggle'))
    pairs = [n for n in route if n['type']=='column_list']
    need(len(pairs)==len(sights),'每个景点须独占一组图文双栏')
    for i,a in enumerate(sights):
        cols = pairs[i]['children']
        need(len(cols)==2 and all(c['type']=='column' and 'color' not in c for c in cols)
             and 'color' not in pairs[i],a['name']+' 栏位或继承色错误')
        picture, copy = cols[::(-1 if i%2 else 1)]
        images = picture['children']
        need([n['type'] for n in images]==(['image','toggle'] if len(a['images'])>1 else ['image'])
             and (len(images)==1 or all(n['type']=='image' for n in images[1]['children']))
             and not any(n['type'] in ('image','column_list') for n in walk(copy))
             and [picture['ratio'],copy['ratio']]==SPEC['photo_columns'] and
             picture['children'][0]['asset']==a['images'][0]['path'],a['name']+' 主图或左右顺序错误')
        body = copy['children']
        need([n['type'] for n in body]==['sub_sub_header','text','text','text','toggle','toggle']
             and all(n.get('collapsible') for n in body[-2:]) and all(dark(n) for n in walk(body[-1]))
             and len(body[-1]['children'])==1+sum(bool(a.get(k)) for k in ('entry','fees')), a['name']+' 文字栏双折叠错误')
        title,when,summary,spot,story,_ = body
        role = 'teal' if a['role'] in ('main','optional') else 'orange'
        need(title['text'][0]['text']==f'{i+1:02d}' and a['name'] in plain(title['text'])
             and all('color' not in n for n in body)
             and [s.get('color') for s in title['text']]==['teal',None]
             and [s.get('color') for s in when['text']]==[role,None,'gray']
             and when['text'][0].get('bold') and dark(summary)
             and spot['text'][0]==dict(text='拍摄建议',bold=True,color='teal')
             and all('color' not in s for s in spot['text'][1:]), a['name']+' 正文、编号或标签配色错误')
        extra = decision.sight_notes.get(a['id'],[])
        need(plain(summary['text'])==plain(rich(a['summary']))+''.join('\n'+v for v in extra)
             and bool(extra)==(summary.get('component')=='sight_altitude'),
             a['name']+' 局部海拔提示、日期或景点归属错误')
        knowledge(story)
    nodes = list(walk(plan))
    need(all('color' not in n for n in nodes if n is not top[0]),'禁止整块颜色覆盖正文')
    photos = [n['asset'] for n in nodes if n['type']=='image' and n.get('component')!='route_capture']
    paths = ['route_map',*choice.images]
    need(photos==[data['guide'][k]['path'] for k in paths]+
         [p['path'] for a in sights for p in a['images']], '图片与底稿顺序不符')
    tables = [n for n in nodes if n['type']=='table']
    for t in tables:
        key = t['component']
        bg,widths,titles = SPEC['tables'][key]
        need(t['header'] and t['widths']==widths and t['children'][0].get('background')==bg
             and all(len(r['cells'])==len(titles) for r in t['children']),key+' 表头、列宽或底色错误')
    def table(key):
        found = [t for t in tables if t['component']==key]
        need(len(found)==1,key+' 表格缺失或重复')
        return found[0]['children'][1:]
    dates = [d['date'] for d in days]
    keys = [t['component'] for t in tables if t['component'] in ('short_overview','overview')]
    need(keys=={'none':[], 'compact':['short_overview'], 'full':['overview']}[choice.overview],
         '每日行程表与版式选择不符')
    if choice.overview=='compact':
        rows = table('short_overview')
        expected = [[d['date'][5:].replace('-','.'),d.get('overview',' → '.join(d['route'])),
                     d.get('overnight','—')] for d in days]
        need([[plain(c) for c in row['cells']] for row in rows]==expected
             and all('background' not in row for row in rows),'简表的日期、路线、住宿或底色不符')
    for k in (('overview','timing') if choice.overview=='full' else ('timing',)):
        need([r['cells'][0][0]['date'] for r in table(k)]==dates,k+' 日期不一致')
    if not choice.heights:
        need(not any(t['component']=='altitudes' for t in tables),'此版式不生成海拔表')
    else:
        heights = list(decision.rows.values())
        need([r['cells'] for r in table('altitudes')]==[[rich(s) for s in row] for row in heights],
             '逐日最高点与住宿海拔对照表不完整')
    folds = [n for n in route if n['type']=='sub_sub_header' and n.get('collapsible')]
    need(len(folds)==len(days),'DAY 数量不符')
    for i,(fold,d) in enumerate(zip(folds,days),1):
        rows = fold['children']
        height = decision.rows.get(d['date'])
        has_note = height and 'note' in d.get('altitude',{})
        expected = ['metrics_alt'] if height else ['metrics'] if d['legs'] else []
        if has_note:
            expected.append('altitude_note')
        need(fold['text'][0]=={'text':f'DAY {i:02d}','color':'teal','bold':True}
             and fold['text'][-1]['date']==d['date'] and
             [r.get('component',r['type']) for r in rows]==expected+['timeline','text']
             and 'color' not in fold and all('color' not in s for s in fold['text'][1:])
             and rows[-1]['text'][0]==dict(text='备选安排',bold=True,color='orange')
             and all('color' not in s for s in rows[-1]['text'][1:]),d['date']+' DAY 折叠结构错误')
        if has_note:
            tag = d['altitude']
            need(rows[1]['type']=='text' and dark(rows[1]) and
                 plain(rows[1]['text'])==tag['type']+'　'+tag['note'],d['date']+' 海拔活动提示缺失或不符')
        if height:
            _,peak,high,place,night = height
            header,values = rows[0]['children']
            need([plain(c) for c in header['cells'][2:4]]==SPEC['tables']['metrics_alt'][2][2:4],
                 d['date']+' 海拔表头错误')
            cells = values['cells']
            need([plain(c) for c in cells[2:4]]==[peak+' · '+high,place+' · '+night if night!='—' else place],
                 d['date']+' DAY 最高点或夜宿海拔不符')
    need([row.get('background') for row in table('budget')[-3:]]==['blue',None,'teal'],'预算合计强调错误')
    for n in nodes:
        if n['type']=='table' and n['component'] in ('quotes','checkin','log'):
            owner = book if n['component']=='log' else cost
            level = 'sub_header' if owner is book else 'sub_sub_header'
            need(any(x['type']==level and x.get('collapsible') and n in x['children'] for x in owner),
                 n['component']+' 表格折叠层级错误')
    routes = days+data.get('alternatives',[])
    need(book[2]['type']=='tab' and len(book[2]['children'])==len(routes),'日期及备选页签错误')
    urls = []
    for group,src in zip(book[2]['children'],routes):
        body = group['children']
        multi = len(src['legs'])>1
        need((body[-1]['type']=='tab')==multi,'路段页签层级错误')
        chunks = [x['children'] for x in body[-1]['children']] if multi else [body[2:]] if src['legs'] else []
        need(len(chunks)==len(src['legs']),'地图数量不符')
        for chunk,leg in zip(chunks,src['legs']):
            frame,link = chunk[:2]
            need(link['type']=='text' and link['text'][0]['link']==leg['url'],'直达路线错误')
            if leg.get('blocked'):
                need(len(chunk)==3 and chunk[2]['type']=='text' and leg['blocked'] in plain(chunk[2]['text']),
                     '地图受限说明缺失')
                photo = frame
            else:
                need(frame['type']=='embed' and frame['height']==SPEC['map_height'] and
                     frame['url']==leg['url'],'在线地图应直接显示且与导航同向')
                need(len(chunk)==(3 if leg.get('screenshot') else 2),'地图备用区结构错误')
                if leg.get('screenshot'):
                    need(chunk[2]['type']=='toggle' and len(chunk[2]['children'])==1,'备用截图须收起')
                    photo = chunk[2]['children'][0]
            if leg.get('screenshot') or leg.get('blocked'):
                shot = leg['screenshot']
                need(photo.get('component')=='route_capture' and photo['type']=='image' and
                     photo['asset']==shot['path'] and photo['caption']==leg['from']+' → '+leg['to']+
                     ('　·　'+shot['credit'] if credits else ''),'地图截图或图注与展示设置不符')
            urls.append(leg['url'])
    if urls:
        need([(plain(r['cells'][0]),r['cells'][-1][0]['link']) for r in table('log')]==
             [(f'N{i:02d}',u) for i,u in enumerate(urls,1)],'导航记录编号或链接不符')
    tasks = [item for group in data['book']['packing'].values() for item in group]+data['book']['checks']
    need([n['checked'] for n in nodes if n['type']=='to_do']==[
        item.get('checked',False) if isinstance(item,dict) else False for item in tasks], '待办状态不符')
    return dict(tabs=sum(n['type']=='tab' for n in nodes),folds=sum(bool(n.get('collapsible')) for n in nodes),
                tables=len(tables),images=sum(n['type']=='image' for n in nodes),maps=len(urls),tasks=len(tasks))


def diff(expected, actual, path='page'):
    """Report locations, never print private URLs or content."""
    if isinstance(expected,dict) and isinstance(actual,dict):
        for k in sorted(expected.keys() | actual.keys()):
            field = path+'.'+k
            if k not in actual:
                yield field+' 缺失'
            elif k not in expected:
                yield field+' 多余'
            else:
                yield from diff(expected[k],actual[k],field)
    elif isinstance(expected,list) and isinstance(actual,list):
        if len(expected)!=len(actual):
            yield f'{path} 数量应为 {len(expected)}，实际 {len(actual)}'
        for i,(left,right) in enumerate(zip(expected,actual)):
            yield from diff(left,right,f'{path}[{i}]')
    elif type(expected)!=type(actual) or expected!=actual:
        yield path+' 不一致'


# Editorial cues are prompts for close reading, never a factuality score.
_STORY_CUES = {
    '拍摄与机位': re.compile(r'取景|构图|机位|长焦|中焦|广角|收相机|拍人物|禁拍|试着.{0,8}挪'),
    '行程与参观': re.compile(r'退房|入住|停车场|接驳|折返点|提前折返|集合位置|回程时间|回[^，。]{1,8}休息|就该.{0,4}(?:出发|返程|收拾|离开)|预留.{0,5}(?:小时|分钟|半天)'),
    '配图说明': re.compile(r'资料照|旧照片|原照片|配图记录|照片中|照片里|航拍图|旧影像'),
    '观景指引': re.compile(r'不妨|可以先看|先看.{0,16}再|看一看|沿.{1,8}走一段|站在.{0,8}挪|留意.{0,8}差异'),
}


# These are editorial hints. A short title or repeated wording can be intentional.
_GENERIC_TITLE = re.compile(
    r'(?:这里|那里|它|这[里座处片条个些][^，。？]{0,4})?(?:的)?'
    r'(?:历史(?:沿革|背景)?|前世今生|背后的故事|那些故事|自然风光|故事|'
    r'人文历史|由来|文化|简介|概况|地理环境|景点介绍|'
    r'发生了什么|经历了什么|有什么特别(?:之处)?|为何如此|为什么会这样|'
    r'你知道吗|你不知道的事|答案揭晓|今昔对比|新的开始|最后的结局)')
_VAGUE_SECTION = re.compile(
    r'^(?:[一二两三四五六七八九十几数多]+(?:次|个|道|段|处|种)(?:变化|转折|位置|空间|范围|选择)|'
    r'[^，。]{1,7}的(?:背后|故事|秘密|答案|变化|转折|任期|生意|不同)$|'
    r'.{0,8}(?:有多老|属于哪里|说明什么|去了哪儿|从哪里开始)$)')
_YEAR = re.compile(r'(?<!\d)(\d{4})年')


def _subject(title):
    return re.split(r'[｜|]',title,maxsplit=1)[-1].strip('。！？?!')


def _opening(subject):
    # Repeat an entire introductory clause, not just the word “为什么”.
    first, *rest = re.split(r'[，,：:]',subject,maxsplit=1)
    return first if rest and len(first)>=5 else ''


def _title_hints(subject, body, label, section=False):
    if len(subject)<3 or _GENERIC_TITLE.fullmatch(subject):
        yield label+'未点明具体知识，请写出对象和事件或现象'
    elif section and _VAGUE_SECTION.search(subject):
        yield label+'可能含糊，请点明本节新增的事实或因果'
    elif not section and re.match(r'(?:同一个地方|这里|那里|这个地方|这[座条个片]|一[座条个片]).{0,12}[，,]?(?:为何|为什么|怎么|怎样)',subject):
        yield label+'以泛称开头，核对能否直接写出当地人物、事件或现象'
    for year in sorted(set(_YEAR.findall(subject))):
        if year not in body:
            yield f'{label}提及{year}年，核对正文是否交代该年事件'


# Apply only to reader-facing knowledge text. Ambiguous indirect clauses need a human.
_QUESTION_WORD = re.compile(
    r'为什么|为何|怎么|怎样|如何|(?<!任)何(?:时|处|以)|哪(?:里|儿|年|种|条|座|个|一|片|段|些|天|边|方|处|位)|'
    r'什么|谁|多少|几时|有多(?:深|宽|长|高|大|厚|远|久)|是否|能否|是不是|有没有|难道|岂(?:能|不)|'
    r'几(?:年|米|座|个|层|条|公里)$')
_INDIRECT = re.compile(
    r'无论|不论|不管|无须|不知|没有什么|没什么|没怎么|不怎么|难以判断|无法判断|取决于|解释了|记录了|展示了|揭示了|研究了|说明了|了解|尚不清楚|'
    r'仍不清楚|无法确定|难以确定|要看|还得|尚无定论|并不|至今|没有人|很难|都|也不|几乎没怎么')


def _check_statement(value, label, hints, errors):
    if re.search(r'[？?]', value):
        errors.append(label+'含问号，请改为陈述句')
        return
    for sentence in re.split(r'[。！!；;]',value):
        sentence=sentence.rstrip('”’」』）')
        if not sentence:
            continue
        if sentence.endswith(('吗','呢')):
            errors.append(label+'疑似无问号的提问，请直接陈述')
            return
        marker=_QUESTION_WORD.search(sentence)
        if not marker:
            continue
        if (marker[0] not in ('难道','岂能','岂不') and _INDIRECT.search(sentence)) or re.search(r'几(?:年|米|座|个|层|条|公里)$',marker[0]):
            hints.append(label+'核读「'+marker[0]+'」所在句，确认是陈述而非提问')
        else:
            errors.append(label+'疑似无问号的提问「'+marker[0]+'」，请直接陈述')
            return


def story_reviews(places, guide=None):
    """Inspect only the knowledge copy. Keep evidence and editorial decisions out of the published text."""
    def compact(value):
        return ''.join(plain(rich(value)).split())

    reviews = []
    entries = list(places)
    if guide is not None:
        entries.append(dict(name='路线导读',topic=guide['topic'],story=guide['story']))
    subjects = [_subject(compact(item['topic'])) for item in entries]
    repeats = Counter(subjects)
    openings = Counter(map(_opening,subjects))
    for place,subject in zip(entries,subjects):
        paragraphs = [compact(p) for _, p in place['story']]
        size = sum(map(len, paragraphs))
        hints = list(_title_hints(subject,' '.join(paragraphs),'折叠标题'))
        errors = []
        _check_statement(compact(place['topic']),'折叠标题',hints,errors)
        if subject==compact(place['name']):
            hints.append('折叠标题只写了地名，请补具体知识点')
        if repeats[subject]>1:
            hints.append('去掉地名后题目重复，请核对各篇的当地特征')
        opening = _opening(subject)
        if opening and openings[opening]>=3:
            hints.append(f'至少三篇以「{opening}」起句，请核对各篇主题')
        if re.search(r'怎么拍|如何拍|怎样.{0,4}看清|从哪.{0,4}看|哪里拍|怎么玩',place['topic']):
            hints.append('题目偏向游览或摄影，核对能否改问当地历史或形成过程')
        if size > 450:
            hints.append('篇幅较长，核对关联故事是否紧扣主题，删去重复内容')
        heads = [compact(h) for h,_ in place['story']]
        practical = {compact(place[k]) for k in ('summary', 'photo_spot', 'entry', 'fees') if place.get(k)}
        for index, (head, paragraph) in enumerate(zip(heads, paragraphs), 1):
            _check_statement(head,f'第{index}节小标题',hints,errors)
            _check_statement(paragraph,f'第{index}节正文',hints,errors)
            hints.extend(_title_hints(head.rstrip('。！？?!'),paragraph,f'第{index}节小标题「{head}」',section=True))
            if head in heads[:index-1] or head.rstrip('。！？?!')==subject:
                hints.append(f'第{index}节小标题重复，请写出本节新增的知识')
            if paragraph in paragraphs[:index-1]:
                errors.append(f'第{index}节与前文整段重复')
            if paragraph in practical:
                errors.append(f'第{index}节整段照搬简介或实用信息')
            for label, pattern in _STORY_CUES.items():
                match = pattern.search(head + ' ' + paragraph)
                if match:
                    hints.append(f'第{index}节核对{label}「{match.group()}」是否应移出科普')
        reviews.append(dict(name=place['name'], topic=place['topic'], headings=[plain(rich(h)) for h,_ in place['story']],
                            chars=size,
                            hints=hints, errors=errors))
    return reviews


def ui_items(plan, html=False):
    """Produce stable test names even for duplicate toggle titles."""
    targets = []
    nodes = list(walk(plan))
    titles = {plain(n['text']) for n in nodes if n['type']=='sub_header'}
    full = bool(titles & {'02　沿途海拔','02　沿途海拔与驾驶强度'})
    drive = bool(titles & {'02　每日驾驶强度','02　沿途海拔与驾驶强度'})
    has_heights = any(n.get('component')=='altitudes' for n in nodes)
    if drive:
        targets.append('驾驶图逐日核对区间、非自驾日、驾驶上限与余量，改线后已重算')
    local = not full and any(n.get('component')=='altitude_note' for n in nodes)
    movement = any(n['type']=='sub_header' and plain(n['text'])=='02　每日移动强度' for n in nodes)
    for node in nodes:
        if node['type']=='tab':
            targets.extend('切换 '+plain(t['text']) for t in node['children'])
        is_story = node['type']=='toggle' and node['text'][0].get('color')=='blue'
        if node.get('collapsible'):
            if is_story:
                targets.append('科普复核 · 标题独立性 · 收起时能辨主题 · '+plain(node['text']))
            targets.append('展开并收起 '+plain(node['text']))
        if node['type']=='embed':
            targets.append(('联网地图与外跳、离线截图及提示 ' if html else '地图与外跳 ')+node['caption'])
        if node['type']=='image':
            targets.append('加载 '+node['caption'])
            if node.get('component')=='route_capture':
                targets.append('人工核实截图底图、地名道路、两端和完整行驶路线、署名与外跳方向 '+node['caption'])
        if node['type']=='column_list' and len(node['children'])==2:
            title = next(n for n in walk(node) if n['type']=='sub_sub_header')
            targets.append('主图代表性 · 对比候选，指出最能识别本景的特征，核对科普与画面及证据相符 · '+plain(title['text']))
            targets.append('单景点实景季节与时段、一图一文、交替、窄屏归属、双折叠及正文色 '+plain(title['text']))
        if is_story:
            topic = plain(node['text'])
            for check in ('当地独特性 · 换地名不成立，实用提醒已分栏',
                          '历史完整性 · 核对史事取舍、年代及传说与推断',
                          '知识获得感 · 分节标题具体、正文答题，可复述两条有依据的知识',
                          '中文自然度与可读性 · 两级标题和正文无提问，通读检查歧义、指代、因果及术语和数字'):
                targets.append(f'科普复核 · {check} · {topic}')
        if node.get('component')=='sight_altitude':
            targets.append('核景点与局部海拔提示归属 '+node['text'][-1]['text'].strip())
        if local and node['type']=='sub_sub_header' and node.get('collapsible'):
            parts = node['children']
            if parts[0].get('component')=='metrics_alt':
                high,night = parts[0]['children'][1]['cells'][2:4]
                targets.append('核局部 DAY、主线来源、夜宿与活动提示 '+' · '.join(
                    [node['text'][-1]['date'],plain(high),plain(night),plain(parts[1]['text'])]))
        if (full and not has_heights and node['type']=='sub_sub_header' and node.get('collapsible')
                and node.get('children') and node['children'][0].get('component')=='metrics_alt'):
            row = node['children'][0]['children'][1]
            targets.append('核海拔图与 DAY、最高点、夜宿来源 '+node['text'][-1]['date']+' · '+
                           ' · '.join(plain(c) for c in row['cells'][2:4]))
        if full and node.get('component')=='altitude_note':
            targets.append('核全程海拔对应 DAY 活动提示 '+plain(node['text']))
        if node.get('component')=='altitudes':
            for row in node['children'][1:]:
                targets.append('核主线地面最高点、夜宿来源、图表和 DAY '+' · '.join(
                    plain(c) for c in row['cells']))
    targets.extend(['首行、编号、DAY、角色和时间颜色，科普展开正文默认色',
                    '路线图地理位置、指向、日期与住宿、备选区分，非流程图',
                    '图表正常宽度及放大后地名、数值、单位与图例清楚，无重叠截字'])
    targets.append('核对跨日比较价值、住宿与活动类型，排除单日落差误触发及缺数降级')
    if full:
        targets.append('双序列逐日齐全，连住不合并，返程仅地面最高点，无空缺或假零')
    else:
        targets.append('仅相关日期保留局部海拔，未生成全程图表' if local else
                       '已核实全程无需海拔提示，无多余图表或海拔指标')
        if not drive:
            series = '01–04' if '02　每日行程' in titles else '01–03'
            targets.append('移动强度确有比较价值，逐日数值、单位与时间表一致' if movement else
                           f'无需移动强度图，路线页 {series} 连号，无空章、占位或多余附件')
    targets.extend(['封面加载','清单勾选与还原','窄屏布局','刷新并还原首屏'])
    if html:
        targets.append('断网打开 offline.zip 内的 offline.html，逐段核实截图、时间里程与导航清单')
    return [f'{i:03d} {name}' for i,name in enumerate(targets,1)]


def published(plan, snapshot, target):
    """Compare a normalized, observed Notion tree and the operator's separate evidence."""
    want = deepcopy(plan)
    need(snapshot['target']==string(target),'回读目标不符')
    bindings = snapshot['attachments']
    paths = [want['cover']]+[n['asset'] for n in walk(want) if n['type']=='image']
    need(set(paths)==set(bindings),'附件映射不完整')
    need(all(string(ref).startswith(('attachment:','notion-file:')) and ref.split(':',1)[1].strip()
             and '://' not in ref for ref in bindings.values()),'需要原生附件标识')
    need(len(set(bindings.values()))==len(bindings),'不同文件不能绑定同一附件')
    want['cover'] = bindings[want['cover']]
    for node in walk(want):
        node.pop('component',None)
        if node['type']=='image':
            node['asset'] = bindings[node['asset']]
    if 'fetch' in snapshot:
        need('blocks' not in snapshot and 'page' not in snapshot,'请只选一种回读方式')
        actual = extract_fetch(snapshot['fetch'],snapshot.get('measurements',{}),target)
    else:
        actual = snapshot['page']
        if 'blocks' in snapshot:
            actual = extract(actual,snapshot['blocks'])
    errors = list(diff(merged(want),merged(actual)))
    return errors+review_errors(plan,snapshot)


def review_errors(plan,record,html=False):
    results = record['observations']
    expected = ui_items(plan,html)
    errors = [('尚未实测 ' if results.get(key) in (None,'pending') else '实测未通过 ')+key
              for key in expected if results.get(key)!='pass']
    if set(results)-set(expected):
        errors.append('实测记录含额外或过期项目')
    return errors
