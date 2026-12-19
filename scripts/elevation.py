"""Decide altitude coverage separately from the optional overview graphic."""
from dataclasses import dataclass
from components import need, string, date

REFERENCE_M = 2500  # Editorial default for comparing days, not a health threshold.
ACTIVITIES = ('短时观光', '途经山口', '山地徒步', '山地转场', '高处活动')
PLANNING = ('影响跨日安排', '高原穿越', '多日山地徒步')


@dataclass
class Decision:
    scope: str
    kind: str
    trigger: str
    rows: dict          # date -> date span, high point, height, lodging, height
    sight_notes: dict   # attraction id -> dated local notes


def known(value):
    text = string(value).strip()
    need(text.lower() not in ('—','-','?','待定','未知','暂无','待查','无','pending','tbd','n/a','failed','fail','未通过','失败')
         and not any(s in text for s in ('待核','待补','未核','待确认','待查','未查证','未知来源',
            '来源未知','待验证','未获取','未查到','缺少依据','无法核实','不通过','没通过'))
         and not any(s in text.casefold() for s in ('not checked','unverified','missing','not verified')),
         '图表资料缺失或待核')
    return text


def metres(day, key):
    n = day.get(key+'_m')
    need(type(n) in (int,float) and -500 <= n <= 8900, day['date']+' 缺少有效地面海拔 '+key+'_m')
    try:
        known(day.get(key+'_source'))
    except ValueError:
        raise ValueError(day['date']+' 海拔依据缺失或待核 '+key+'_source') from None
    return f'约 {n:,} 米'


def height_row(days, i):
    day = days[i]
    when = day['date']
    try:
        peak = known(day.get('high_point'))
    except ValueError:
        raise ValueError(when+' 缺少最高点地名 high_point') from None
    high = metres(day,'high')
    if i+1 < len(days):
        place, night = known(day.get('overnight')), metres(day,'overnight')
    else:
        place, night = '返程无住宿','—'
    return [date(when),peak,high,place,night]


def assess(data):
    """Use main-route facts only. Never infer a lowland trip from absent chart files."""
    days, trip, profile = data['days'], data['trip'], data['guide']['profile']
    need(days and isinstance(profile,dict),'须提供行程及 guide.profile 的跨日判断')
    legacy = 'comparison' not in profile
    if 'highland' in trip or legacy:
        need(type(trip.get('highland')) is bool,'须填写 profile.comparison 或旧版 trip.highland 布尔值')
    comparison = profile.get('comparison','无')
    need(comparison in (*PLANNING,'山地对比','无'),'未知的 profile.comparison')
    if not (legacy and trip['highland'] and 'reason' not in profile):
        reason = known(profile.get('reason'))
        need(reason not in ('不适用','无需','跳过','省略','已核实','通过','pass','ok') and not any(
            s in reason for s in ('资料缺失','数据缺失','数据不足','资料不全','缺少数据','没有数据','缺数据','缺图','缺数值','数据不全')),
            '须说明海拔与附图取舍，禁止以缺少数据为理由')
    if comparison in PLANNING:
        need(len(days)>1,'单日行程没有跨日比较，请改用局部提示')
    local, active, mountain, hikes = [], set(), [], set()
    high_night = False
    for i,d in enumerate(days):
        when = d['date']
        need('overnight_altitude' not in d,'旧住宿海拔字段请迁移到数值与来源')
        if i==len(days)-1:
            need(not d.get('overnight') and 'overnight_m' not in d and 'overnight_source' not in d,
                 '返程无住宿，不填虚构夜宿海拔')
        if 'overnight_m' in d or 'overnight_source' in d:
            metres(d,'overnight')
            known(d.get('overnight'))
            high_night |= d['overnight_m'] >= REFERENCE_M
        if any(k in d for k in ('high_m','high_point','high_source')):
            metres(d,'high')
            known(d.get('high_point'))
            need(d['high_m']>=d.get('overnight_m',-500),when+' 最高点低于夜宿地')
            if i:
                need(d['high_m']>=days[i-1].get('overnight_m',-500),when+' 最高点低于出发地')
        tag = d.get('altitude',{})
        need(isinstance(tag,dict) and ('altitude' not in d or tag.get('type') in ACTIVITIES),
             when+' 请区分观光、山口、徒步、山地转场或高处活动')
        if tag:
            mountain.append(i)
        if tag.get('type')=='山地徒步':
            hikes.add(i)
        if d.get('high_m',-500)>=REFERENCE_M:
            if tag.get('type')!='途经山口':
                active.add(i)
            local.append(i)
        elif tag:
            local.append(i)

    if comparison=='多日山地徒步':
        need(len(hikes)>=2,'多日山地徒步须标出至少两个徒步日')
    trigger = ''
    if high_night:
        trigger = '高海拔住宿'
    elif any(i-1 in active for i in active):
        trigger = '连续高处活动'
    elif any(i-1 in hikes for i in hikes):
        trigger = '连续山地徒步'
    elif comparison in PLANNING:
        trigger = comparison
    elif comparison=='山地对比':
        need(len(mountain)>=2 and 3*len(mountain)>=len(days),
             '山地对比须有至少两个显著山地日且占全程至少三分之一')
        trigger = comparison
    if trip.get('highland'):
        need(trigger,'旧版 highland 标记不足以判断全程，须按实际跨日安排复核 profile.comparison 与 reason')
    scope = '全程' if trigger else '局部' if local else '不展示'
    kind = profile.get('kind','海拔' if trigger else '省略')
    need(kind in ('海拔','移动强度','省略'),'profile.kind 仅支持海拔、移动强度或省略')
    need((kind=='海拔')==bool(trigger),
         (trigger+'需要全程双海拔图') if trigger else '缺少跨日比较依据，单日落差不能触发全程海拔图')
    if kind!='省略':
        need(profile.get('path') and profile.get('caption'), (trigger or kind)+'需要'+kind+'图的 path 和 caption')
        known(profile['path'])
        known(profile['caption'])
        need(profile['path']!=data['guide']['route_map']['path'],'路线图和附图不能共用同一文件')
    if kind=='移动强度':
        need(len(days)>1,'单日无需逐日强度对比')
    if trigger:
        rows = {d['date']:height_row(days,i) for i,d in enumerate(days)}
        for d in days:
            tag = d.get('altitude',{})
            if 'note' in tag:
                known(tag['note'])
        return Decision(scope,kind,trigger,rows,{})

    rows, notes = {}, {}
    sights = {a['id']:a for a in data.get('attractions',[])}
    for i in local:
        day = days[i]
        when = day['date']
        tag = day.get('altitude')
        need(tag,when+' 须填写局部海拔活动类型和提示')
        row = rows[when] = height_row(days,i)
        note = known(tag.get('note'))
        sid = tag.get('sight_id')
        if not sid:
            need(tag['type'] in ('途经山口','山地转场'),when+' 局部活动须关联当日景点 sight_id')
            continue
        sight = sights.get(sid)
        need(sight and sight['role'] in ('main','enroute') and when in sight['day_dates'],
             when+' 局部海拔须关联当天主线或途经景点')
        _,peak,high,place,night = row
        stay = place if night=='—' else f'夜宿{place}{night}'
        notes.setdefault(sid,[]).append(f'{when[5:].replace("-", ".")}　当日最高点{peak}{high}，{stay}。{note}')
    return Decision(scope,kind,'单日或分散的山地活动' if local else '无相关活动',rows,notes)


def height_rows(data):
    result = assess(data)
    return list(result.rows.values()) if result.scope=='全程' else []
