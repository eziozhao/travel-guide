#!/usr/bin/env python3
"""Generate and check a G318 layout from an extended travel manifest."""
import datetime as dt
from charts import validate
from route_options import options, minutes
from contingencies import review, photo_context
from urllib.parse import urlsplit, parse_qs
from decimal import Decimal

from components import (SPEC, block, callout, cards, checklist, date, fold, chapter,
                        heading, image, knowledge, rich, label, map_group, need, sight, span, string,
                        table, tabs, text, web, show_credits)


def duration(minutes):
    hours, mins = divmod(minutes, 60)
    return (f'{hours}小时' if hours else '') + (f'{mins}分' if mins or not hours else '')


def fmt(value):
    return f'{Decimal(str(value)):,.2f}'.rstrip('0').rstrip('.')


def normalize_group(day, *, backup=False):
    legs = []
    for src in day['legs']:
        km, mins = Decimal(str(src['km'])), src['minutes']
        need(km.is_finite() and km > 0 and type(mins) is int and mins > 0,
             '路段需要正数公里和整数分钟')
        url = web(src['url'])
        parsed = urlsplit(url)
        params = parse_qs(parsed.query)
        need('/search' not in parsed.path.lower() and not (
            ('query' in params or 'q' in params) and not any(
                k in params for k in ('origin','destination','saddr','daddr','from','to'))),
            '地点搜索不能替代分段路线')
        need(src['from'] != src['to'], '路段起终点相同')
        if legs and legs[-1]['to'] != src['from']:
            need(day.get('gap'), '路段不连续，填写 gap 说明缺段')
        legs.append(dict(src, pair=string(src['from'])+' → '+string(src['to']),
                         time=duration(mins), distance=fmt(km)))
    when = None if backup else dt.date.fromisoformat(day['date'])
    total = sum(leg['minutes'] for leg in legs)
    km = sum((Decimal(str(leg['km'])) for leg in legs), Decimal(0))
    partial = '（部分）' if day.get('gap') else ''
    nav = duration(total)+partial if legs else '接驳'
    distance = fmt(km)+'公里'+partial if legs else '—'
    route = day['route']
    need(isinstance(route, list) and route, 'route 需要地点列表')
    if not legs:
        need(day.get('connection') and not day.get('driving_hours_range'),
             '无驾车日写明接驳，有驾车必须提供所查路线')
    note = (f'{distance}，导航 {nav}。' if legs else '') + string(day['map_note'])
    if day.get('gap'):
        note += '　未计入：'+string(day['gap'])
    if backup:
        string(day['label'])
    return dict(day, legs=legs, route=' → '.join(map(string, route)), nav=nav,
                distance=distance, note=note, km_total=km, minutes_total=total,
                label=day['label'] if backup else f'{when.month}月{when.day}日')


def prepare(data):
    trip = data['trip']
    need(type(data['transport']['self_drive']) is bool, 'self_drive 必须为布尔值')
    if not data['transport']['self_drive']:
        string(data['transport']['tab'])
        string(data['transport']['icon'])
    days = [normalize_group(x) for x in data['days']]
    if data['transport']['self_drive']:
        need(any(d.get('driving_hours_range') for d in days), '自驾行程需驾驶时间范围')
    for d in days:
        need(d.get('highlight') in (None,'yellow','orange'),'每日强调只用黄或橙')
        hours = d.get('driving_hours_range')
        if hours:
            low, high = [round(h*60) for h in hours]
            need(d['minutes_total'] <= high, d['date']+' 导航时间超出计划上限')
            if 'max_drive_hours' in trip:
                cap = minutes(trip['max_drive_hours'])
                need(hours[1] <= trip['max_drive_hours'], d['date']+f' 超出驾驶限制约 {high-cap} 分钟，请调整路线')
            d['planned'] = duration(low) + ('—'+duration(high) if high != low else '')
        else:
            d['planned'] = string(d['movement'])
    backups = [normalize_group(x, backup=True) for x in data.get('alternatives', [])]
    return days, backups


def time_headers(days):
    driving = [bool(d.get('driving_hours_range')) for d in days]
    if all(driving):
        return {}
    return {3:'预计驾驶／移动时间' if any(driving) else '预计移动时间'}


def route_tab(data, days, decision):
    lay, places = data['guide'], data['attractions']
    drive = any(d.get('driving_hours_range') for d in days)
    choice = options(data, decision)
    section_names = [s.format(count=len(places)) for s in SPEC['tabs'][0][2]]
    if choice.overview == 'none':
        section_names.remove('每日行程')
    if choice.images:
        section_names[1] = choice.title
    else:
        section_names.pop(1)
    titles = iter(heading(i,s) for i,s in enumerate(section_names,1))
    overview_headers = time_headers(days)
    if overview_headers:
        overview_headers[1] = '交通与游览安排'
    out = [next(titles), image(lay['route_map']),
           callout('🚙' if drive else '🚆','teal', text(lay['constraint']))]
    if choice.images:
        out.append(next(titles))
        out.extend(image(lay[k]) for k in choice.images)
    if choice.heights:
        out.append(table('altitudes',list(decision.rows.values())))
    if choice.overview == 'compact':
        rows = [[d['date'][5:].replace('-','.'), d.get('overview',d['route']),
                 d.get('overnight','—')] for d in days]
        out += [next(titles), table('short_overview',rows)]
    elif choice.overview == 'full':
        out += [next(titles),
                table('overview', [[date(d['date']), d.get('overview',d['route']),
                                    d.get('overnight','到家'), d['planned']] for d in days],
                      highlights={i:d.get('highlight') for i,d in enumerate(days,1)},
                      replace=overview_headers),
                text(span(lay['legend'], color='gray'))]
    out += [next(titles),
           text(span('展开蓝色标题看景点科普，入口、导航和费用在各景点下方。',color='gray')),
           knowledge(lay['topic'], lay['story'])]
    for i,a in enumerate(places,1):
        if i>1:
            out.append(block('divider'))
        out.extend(sight(a,i,decision.sight_notes.get(a['id'])))
    if show_credits(data):
        credits = [text([im['caption']+'　', span(im['credit'], link=im['source_url']), '　'+string(im['rights'])])
                   for a in places for im in a['images']]
        out.append(fold('实景摄影与署名', credits))
    out += [next(titles), text(lay['clock'])]
    for i,d in enumerate(days,1):
        if i==1 or d.get('group'):
            out.append(text(span(d['group'],bold=True),background='teal'))
        rows = []
        height = decision.rows.get(d['date'])
        if height or d['legs']:
            changes = {} if d.get('driving_hours_range') else {0:'预计移动'}
            fields = [span(d['planned'],bold=True), d['distance']]
            if height:
                _, peak, high, place, night = height
                fields.extend([peak+' · '+high, place+' · '+night if night!='—' else place])
            else:
                fields.append(d.get('overnight','到家'))
            fields.append(d['nav'] if d['legs'] else d['connection'])
            rows.append(table('metrics_alt' if height else 'metrics',[fields],replace=changes))
        if height and 'note' in d.get('altitude',{}):
            tag = d['altitude']
            rows.append(text([span(tag['type'],bold=True),'　',tag['note']],component='altitude_note'))
        rows += [table('timeline',d['timeline']),label('备选安排',d['fallback'],'orange')]
        for case in data.get('scenarios',[]):
            for step in case['steps']:
                if step['date']==d['date']:
                    rows[-1]['text'].extend(rich('\n'+case['name']+'（'+case['trigger']+'）'+'　'+step['from']+
                                                 ' → '+step['to']+'　'+'、'.join(step['legs'])+'　'+step['plan']+
                                                 '。详见「备选交通」或「备选道路」。'))
        out.append(fold([span(f'DAY {i:02d}',color='teal',bold=True),'　'+d['route']+'　',
                         date(d['date'])], rows, 3))
    return out


def cost_tab(data, days, cases):
    trip, cfg = data['trip'], data['stay']
    unit = '元' if trip['currency']=='CNY' else ' '+string(trip['currency'])
    money = lambda n: fmt(n)+unit
    nights = [d for d in days if d.get('room_count')]
    room_nights = sum(d['room_count'] for d in nights)
    stay_sum, hotel_rows, check_rows = Decimal(0), [], []
    for d in nights:
        h = d['hotel']
        amounts = [Decimal(str(n)) for n in h['rates']]
        need(len(amounts)==d['room_count'] and all(n.is_finite() and n>=0 for n in amounts),
             d['date']+' 每间价格与房数不匹配')
        if trip.get('room_night_cap') is not None:
            need(max(amounts)<=Decimal(str(trip['room_night_cap'])), d['date']+' 单间超过房价上限')
        sub = sum(amounts)
        need(abs(sub-Decimal(str(d['room_rate_estimate']))*len(amounts))<Decimal('0.01'),
             d['date']+' 分房价与当晚均价不一致')
        stay_sum += sub
        hotel_rows.append([d['label']+' '+d['overnight'],span(h['basis'],color='teal'),
                           [span(h['name'],link=h['url']),span('\n'+string(h['rooms']),color='gray')],
                           '／'.join(fmt(n) for n in amounts),span(fmt(sub),bold=True)])
        check_rows.append([d['label'],d['overnight'],h['ask']])
    budget = data['budget']
    need(sum(b.get('category')=='lodging' for b in budget)==int(bool(nights)),
         '有住宿时预算须合并为一条住宿费，无住宿时不要虚构住宿费')
    need(any(b.get('category')!='reserve' for b in budget), '缺少基础预算')
    base = sum(Decimal(str(b['amount'])) for b in budget if b.get('category')!='reserve')
    total = sum(Decimal(str(b['amount'])) for b in budget)
    reserve = total-base
    travelers = trip['travelers']
    paid = [b for b in budget if b.get('category')!='reserve']
    rows = [[b['name'],money(b['amount']),b['basis']] for b in paid]
    rows += [[span(k,bold=True) for k in ('基础合计',money(base),f'{travelers}人合计，不含机动款')]]
    rows += [['机动款',money(reserve),cfg['reserve_note']]]
    rows += [[span(k,bold=True) for k in ('含机动款',money(total),'人均约 '+money(total/travelers))]]
    avg = money(stay_sum/room_nights) if nights else ''
    out = [cards('cost',[(str(room_nights)+' 间夜',cfg['division']),(money(stay_sum),'住宿合计'),
                         (money(base),f'{travelers}人基础预算'),(money(total),'含机动款')]),
           chapter(1,1,suffix=(' · 每间每晚约 '+avg if nights else '')),
           callout('🛏️','teal',text(cfg['policy']))]
    if nights:
        hotel_rows.append([span(f'{len(nights)} 晚',bold=True),f'{room_nights} 间夜',
                           span('住宿合计',bold=True),'约 '+fmt(stay_sum/room_nights),
                           span(fmt(stay_sum),bold=True)])
        room_title = '两间合计' if all(d['room_count']==2 for d in nights) else '当晚合计'
        out.extend([text([span(nights[0]['date'],bold=True),' 入住，',
                          span((dt.date.fromisoformat(nights[-1]['date'])+dt.timedelta(days=1)).isoformat(),bold=True),' 退房，共 ',span(f'{len(nights)} 晚',bold=True),
                          '，',span(f'{room_nights} 间夜',bold=True)]),
                    text([span(cfg['quoted']+'　',color='gray'),
                          span(cfg['platform'],color='gray',link=cfg['url']),
                          span('　'+trip['currency'],color='gray')]),
                    table('hotels',hotel_rows,replace={4:room_title}),text(cfg['cancel'])])
        if cfg.get('pending'):
            out.append(fold('待核报价与房型限制',[text(cfg['pending'])],3))
        if cfg.get('quotes'):
            out.append(fold('查价结果与订房链接',[table('quotes',cfg['quotes'])],3))
        out += [callout('📍','blue',text(cfg['location'])),
                fold('每晚订房前要问什么',[table('checkin',check_rows),text(cfg['question'])],3)]
    need(cfg['meals'], '缺少沿途餐饮')
    out.extend([chapter(1,2),text(cfg['food_budget'])])
    out.extend(block('bulleted_list',[span(place,bold=True),'　',meal]) for place,meal in cfg['meals'])
    out += [chapter(1,3,suffix=' · 预计花费 '+money(base)),
                table('budget',rows,highlights={len(rows)-2:'blue',len(rows):'teal'},
                      replace={1:'两人金额' if travelers==2 else f'{travelers}人金额'}),
                label('含机动款约 '+money(total),cfg['exclusions'])]
    for case,_,cost in cases:
        lines = [text(case['trigger']+'。'+case['orders'])]
        for key,title in [('extra','另付'),('refund','退款或省下'),('lost','原预算内损失，不重复加收')]:
            detail = '、'.join(k+' '+money(v) for k,v in case['costs'][key].items())
            lines.append(label(title,detail or '无'))
        left = cost['left']
        lines.append(label('预计支出 '+money(cost['total']),
                     '剩余 '+money(left) if left>=0 else '超出 '+money(-left)+'。'+case['overrun_action']))
        out.append(fold('费用试算 · '+case['name'],lines))
    return out


def transport_tab(cfg, trip):
    out = [chapter(2,1,cfg.get('heading'))]
    for field, day in [('outbound','start_date'),('return','end_date')]:
        g = cfg[field]
        d = dt.date.fromisoformat(g.get('date',trip[day]))
        name = f'{d.month}月{d.day}日 · 周'+'一二三四五六日'[d.weekday()]+'　'+string(g['direction'])
        replace = {0:'出发',1:'抵达',2:'导航参考',3:'计划与最迟出发'} if cfg.get('self_drive') else {}
        out.extend([block('sub_sub_header',name),table('travel',g['rows'],replace=replace),text(g['note'])])
    out.extend(fold(k,[text(v)],3) for k,v in cfg.get('details',[]))
    out.extend([chapter(2,2,cfg.get('local')),table('transfer',cfg['nodes'],
                highlights={i:'yellow' for i in cfg.get('critical_rows',[])})])
    return out


def book_tab(cfg, days, alternatives, cases, credits):
    dt.date.fromisoformat(cfg['queried'])
    main = [l for d in days for l in d['legs']]
    legs = main+[l for d in alternatives for l in d['legs']]
    partial = '（只计已查路段）' if any(d.get('gap') for d in days) else ''
    km = fmt(sum(d['km_total'] for d in days))
    mins = duration(sum(d['minutes_total'] for d in days))
    intro = f"{cfg['queried']} 查询。主线 {len(main)} 段，备选 {len(legs)-len(main)} 段。"
    if main:
        intro += f'主线合计 {km} 公里，{mins}{partial}。'
    driving = any(d.get('driving_hours_range') for d in days)
    out = [chapter(3,1),text(cfg['queried']+' 查询。'+string(cfg['tip'])),tabs([map_group(g, credits) for g in days+alternatives]),
           block('sub_sub_header','用时怎么读'),
           table('timing',[[date(d['date']),d['route'],d['nav'],d['planned']] for d in days],
                 highlights={i:'yellow' for i,d in enumerate(days,1) if d.get('highlight')=='yellow'},
                 replace=time_headers(days)), text(intro+string(cfg['buffer']))]
    if legs:
        records = [[f'N{i:02d}',l['pair'],l['time'],l['distance'],l['roads'],span('导航',link=l['url'])]
                   for i,l in enumerate(legs,1)]
        out.append(fold('逐段导航记录 · 端点、公里、原始链接',[table('log',records)],2))
    out.append(chapter(3,2))
    for i,d in enumerate(days,1):
        out.extend([block('sub_sub_header',str(i)+'．'+d['label']+'　'+d['route']),text(d['fallback'])])
    out.append(chapter(3,3,None if driving else '备选交通'))
    out.extend(label(a['label'],a['note']) for a in alternatives)
    need(len(cfg['emergency'])>=2, '应急表需要停止和求助条件')
    for case,resume,cost in cases:
        if not case['steps']:
            continue
        lines = [text(case['trigger']),label('取消或替换',case['cancel'])]
        for step in case['steps']:
            route = ' → '.join(step['legs']) or step.get('connection','原地停留')
            info = step['date']+'　'+step['from']+' → '+step['to']
            plan = route+'。'+step['plan']
            if step.get('replay'):
                plan += '。仅复用 '+step['replay']['date']+' 的 '+step['replay']['window']+' 游览时段，不再顺延。'
            if step['overnight']:
                plan += '　住 '+step['overnight']
            lines.append(label(info,plan))
        lines += [label('恢复主线',resume),label('退改',case['orders']),label('返程',case['return_check'])]
        out.append(fold('改线 · '+case['name'],lines))
    out += [text(cfg['alternative_note']),chapter(3,4,cfg.get('risk')),text(cfg['priority']),
            callout('⚠️','orange',text(cfg['warning'])),
            table('emergency',cfg['emergency'],highlights={1:'orange',2:'red'}), chapter(3,5)]
    need(cfg['packing'], '没有行李分组')
    for name, items in cfg['packing'].items():
        out.extend([block('sub_sub_header',name),*checklist(items)])
    return out+[chapter(3,6),*checklist(cfg['checks'])]


def build(data):
    decision = validate(data)
    photo_context(data)
    days, alternatives = prepare(data)
    trip, cfg, transport = data['trip'],data['guide'],data['transport']
    need(len(cfg['metrics']) == 3, '需要三项交通与强度指标')
    top = [text([span(cfg['theme']+'　 /　 '+cfg['route'],bold=True),'　　 ',
                 date(trip['start_date'],trip['end_date'])],color='teal'),
           cards('summary',[(f'{len(days)} 天',cfg['nights']),*cfg['metrics']]),text(cfg['intro'])]
    cases = review(data)
    groups = [route_tab(data,days,decision),cost_tab(data,days,cases),transport_tab(transport,trip),
              book_tab(data['book'],days,alternatives,cases,show_credits(data))]
    labels = [x[:2] for x in SPEC['tabs']]
    labels[2] = [transport.get('icon',labels[2][0]),transport.get('tab',labels[2][1])]
    top.append(tabs([(string(icon),string(name),body) for (icon,name),body in zip(labels,groups)]))
    return dict(version=SPEC['version'], title=string(cfg['title']), icon=string(cfg['icon']),
                full_width=True, cover=string(cfg['cover']), children=top)
