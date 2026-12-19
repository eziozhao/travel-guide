"""Check alternative days as contiguous paths, and price each against the baseline."""
from decimal import Decimal
import re
from components import need, string
from route_media import legs


def amount(v):
    need(type(v) in (int,float),'金额须为数字')
    n = Decimal(str(v))
    need(n.is_finite() and n>=0 and n==n.quantize(Decimal('.01')), '金额须非负且最多两位小数')
    return n


def price(data, case):
    items = {b['name']:amount(b['amount']) for b in data['budget'] if b.get('category')!='reserve'}
    need(len(items)==sum(b.get('category')!='reserve' for b in data['budget']),'试算引用的预算项须唯一')
    reserve = sum((amount(b['amount']) for b in data['budget'] if b.get('category')=='reserve'), Decimal(0))
    base = sum(items.values(),Decimal(0))
    costs = case['costs']
    for key in ('extra','refund','lost'):
        need(isinstance(costs[key],dict),'试算须分列新增、退回或节省、原价内损失')
        for label,n in costs[key].items():
            string(label)
            amount(n)
    extra,refund,lost = (costs[k] for k in ('extra','refund','lost'))
    need(not set(extra).intersection(items),'新增费须另起明细名，不重复列基础项目')
    for key in set(refund)|set(lost):
        need(key in items and amount(refund.get(key,0))+amount(lost.get(key,0))<=items[key],
             '退款与已损失金额之和不能超过该基础项目 '+key)
    inc,back,loss = (sum(map(amount,x.values()), Decimal(0)) for x in (extra,refund,lost))
    total = base+inc-back
    left = base+reserve-total
    if left<0:
        string(case['overrun_action'])
    return dict(base=base,extra=inc,refund=back,lost=loss,total=total,left=left)


def review(data):
    cases = data.get('scenarios',[])
    need(isinstance(cases,list),'scenarios 须为数组')
    days = data['days']
    index = {day['date']:i for i,day in enumerate(days)}
    routes = {f'N{i:02d}':leg for i,leg in enumerate(legs(data),1)}
    def risk_set(obj):
        values = obj.get('risks',[])
        need(isinstance(values,list),'risks 须为数组')
        return {string(x) for x in values}
    risks = risk_set(data['trip'])
    risks.update('不可退' for b in data['budget'] if b.get('nonrefundable') is True)
    need(not risks or cases,'有风险项须填写改线或费用试算')
    covered, names, used = set(), set(), set()
    results = []
    for case in cases:
        name = string(case['name'])
        need(name not in names,'改线或试算重名 '+name)
        names.add(name)
        for key in ('trigger','cancel','orders','return_check'):
            string(case[key])
        covered.update(risk_set(case))
        steps = case['steps']
        need(isinstance(steps,list),'改线逐日填写 steps，纯费用情景用空数组')
        resume = '主线不变'
        if steps:
            start = index.get(steps[0]['date'])
            need(start is not None and start+len(steps)<=len(days),'改线日期超出行程')
            previous = days[start-1]['overnight'] if start else days[0]['route'][0]
            seen = set()
            for j,step in enumerate(steps,start):
                need(step['date']==days[j]['date'] and step['from']==previous,
                     name+' 改线断点，须从前晚住处逐日接续')
                previous = string(step['to'])
                string(step['plan'])
                need(step['overnight']==(previous if j<len(days)-1 else None),
                     name+' 落脚点与当晚住宿不同或返程虚构住宿')
                ids = step['legs']
                need(isinstance(ids,list) and all(v in routes for v in ids),'改线需要已有路段编号')
                used.update(ids)
                if ids:
                    picks = [routes[v] for v in ids]
                    chain = [step['from']]+[p['to'] for p in picks]
                    need(chain==[p['from'] for p in picks]+[previous],name+' 路段起终点或方向不连续')
                    cap = data['trip'].get('max_drive_hours')
                    if cap is not None:
                        need(sum(p['minutes'] for p in picks)<=cap*60,'改线净车程已超每日上限')
                elif step['from']!=previous:
                    string(step['connection'])
                if 'replay' in step:
                    replay = step['replay']
                    src = index.get(replay['date'])
                    need(src is not None and src<j and src not in seen,'补游引用必须指向更早的主线日且只允许一次')
                    seen.add(src)
                    window = string(replay['window'])
                    need(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d[-—](?:[01]\d|2[0-3]):[0-5]\d',window)
                         and window[:5]<window[-5:],'补游须写当天有效的 HH:MM-HH:MM 时段')
                    need(replay.get('activities_only') is True and not replay.get('repeat'),
                         '补游只复制游览时段，禁止重放改期决定')
            end = start+len(steps)
            need(previous==(days[end-1]['overnight'] if end<len(days) else days[-1]['route'][-1]),
                 name+' 尚未接回原住宿地或返程终点，请补下一天')
            resume = (days[end]['date']+' 从'+previous+'恢复主线' if end<len(days) else '按期抵达'+previous)
            need(case['resume']==(days[end]['date'] if end<len(days) else '返程'),'恢复主线日期不符')
        results.append((case,resume,price(data,case)))
    need(risks<=covered,'有风险项缺少对应试算')
    if data['trip'].get('combined_risk'):
        need(all(any(risk_set(c)=={r} for c in cases) for r in risks),'组合试算还须保留各项单独试算')
        need(any(len(risks.intersection(c.get('risks',[])))>=2 for c in cases),'须增加可同时发生的组合试算')
    idx = 1+sum(len(d['legs']) for d in days)
    for alt in data.get('alternatives',[]):
        ids = {f'N{i:02d}' for i in range(idx,idx+len(alt['legs']))}
        if alt.get('changes_days'):
            need(ids and ids<=used,'跨日备选必须有逐日接续方案 '+alt['label'])
        idx += len(ids)
    return results


def photo_context(data):
    for place in data['attractions']:
        main = place['images'][0]
        for field in ('season','period'):
            target = place.get('visit_'+field) or data['trip'].get('visit_'+field)
            if target:
                string(target)
                need(main.get(field)==target,place['name']+' 主图须匹配游览季节、时段 '+target)
                for image in place['images'][1:]:
                    if image.get(field)!=target:
                        actual = string(image.get(field))
                        need(actual in image['caption'],place['name']+' 异季或不同时段补图须在图注明示')
