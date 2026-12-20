"""Render from the itinerary, then independently replay before delivery. No network."""
import argparse
import json
import math
from route_options import options, driving_rows
from io import BytesIO
from pathlib import Path
from components import need, string
from elevation import assess, height_rows, known


def needs_map(data):
    transport = data['transport']
    if transport['self_drive'] or transport.get('road_trip') or transport.get('charter'):
        return True
    if any(x in transport.get('tab','') for x in ('包车','公路旅行','跨城用车')):
        return True
    for day in data['days']:
        if day.get('driving_hours_range') or any(x in day.get('movement','') for x in ('包车','自驾','城际公路')):
            return True
        if any(leg.get('mode') in ('drive','charter','intercity_road') for leg in day['legs']):
            return True
    return False


def validate(data):
    trip, guide = data['trip'], data['guide']
    need(trip.get('delivery') in ('notion','html','both'),'指定实际交付目标 trip.delivery')
    if trip['delivery']!='html':
        known(trip.get('notion_target'))
    decision = assess(data)
    options(data, decision)
    if 'driving_chart' in guide:
        driving_rows(data)
    if needs_map(data):
        m = guide['route_map']
        need(m.get('style')=='geographic','公路行程须为地理图，禁用流程图和九宫格')
        known(m.get('credit'))
        known(m.get('base'))
        need(m['projection'] in ('mercator','linear'),'底图投影错误')
        w,s,e,n = m['bounds']
        need(-180<=w<e<=180 and -90<=s<n<=90 and
             (m['projection']=='linear' or -85.052<s<n<85.052),'底图经纬范围错误')
        names = set()
        for i,d in enumerate(data['days']):
            route = d.get('map_route',d['route'])
            need(isinstance(route,list) and (route or not (d.get('driving_hours_range') or d['legs'])),
                 d['date']+' 公路行车日地图路线不能为空')
            aliases = m.get('aliases',{})
            ordered = [aliases.get(p,p) for p in d['route']]
            if 'map_route' in d:
                need(route==[p for p in ordered if p in m['points']],
                     d['date']+' 地图节点遗漏、顺序或地名与行程不一致，请核对 points 和 aliases')
            if i+1<len(data['days']):
                need(d['overnight'] in route,d['date']+' 地图漏了当晚住宿点')
            names.update(known(p) for p in route)
        need(len(names)>=2,'地理图须包含至少两个线路节点')
        for name in names:
            x,y = m['points'].get(name,(None,None))
            need(type(x) in (int,float) and type(y) in (int,float) and w<=x<=e and s<=y<=n,
                 '缺少底图范围内坐标 '+name)
    return decision


INK, GREEN, RUST, MUTED, PAPER, RULE = '#182f30','#006856','#a3471a','#506761','#fbf9f1','#cddbd3'


def canvas(width,height,font):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise ValueError('制图与复验请用已安装 Pillow 的 Python 环境') from None
    image = Image.new('RGB',(width,height),PAPER)
    g = ImageDraw.Draw(image)
    fonts = {}
    def put(x,y,text,size,color=INK,anchor='lm',limit=None,halo=0):
        if size not in fonts:
            fonts[size] = ImageFont.truetype(str(font),size)
        f = fonts[size]
        if limit and g.textlength(text,font=f)>limit:
            need(size>24,'图中文字过长，请缩短标签 '+text)
            return put(x,y,text,size-1,color,anchor,limit,halo)
        g.text((x,y),text,font=f,fill=color,anchor=anchor,stroke_width=halo,stroke_fill=PAPER)
        return g.textbbox((x,y),text,font=f,anchor=anchor,stroke_width=halo)
    return image,g,put


def profile_image(data,font):
    days = data['days']
    rows = height_rows(data)
    step = max(215,1400//len(days))
    width = 200+step*len(days)
    img,g,put = canvas(width,1030,font)
    put(50,72,'每日最高点与夜宿地',52)
    put(width-740,74,'▲  当日最高点',32,RUST)
    put(width-435,74,'●  夜宿地',32,GREEN)
    put(width-55,74,'约值 / 米',29,MUTED,'rm')
    highs = [d['high_m'] for d in days]
    nights = [d['overnight_m'] for d in days[:-1]]
    values = highs+nights
    interval = next(x for x in (10,20,50,100,200,250,500,1000,2000,2500) if x*5>=max(values)-min(values))
    base = math.floor(min(values)/interval)*interval
    top = max(base+interval*2,math.ceil(max(values)/interval)*interval)
    def y(v):
        return round(560-390*(v-base)/(top-base))
    def x(i):
        return 155+step*i+step//2
    for v in range(base,top+1,interval):
        put(129,y(v),f'{v:,}',26,MUTED,'rm')
        g.line((152,y(v),width-46,y(v)),RULE,2)
    for series,c in [(highs,RUST),(nights,GREEN)]:
        if len(series)>1:
            g.line([(x(i),y(h)) for i,h in enumerate(series)],c,6)
    for i,h in enumerate(highs):
        a,b = x(i),y(h)
        if i<len(nights):
            z = y(nights[i])
            g.ellipse((a-16,z-16,a+16,z+16),GREEN,outline=PAPER,width=4)
            if z-b<27:
                b -= 10
        g.polygon([(a,b-15),(a-14,b+10),(a+14,b+10)],RUST,outline=PAPER,width=2)
        _,peak,_,place,_ = rows[i]
        for pos,txt,size,color in [(661,days[i]['date'][5:].replace('-','.'),33,INK),
            (735,f'{h:,}',40,RUST),(786,peak,31,INK),
            (858,f'{nights[i]:,}' if i<len(nights) else '—',40,GREEN),(909,place,31,INK)]:
            put(a,pos,txt,size,color,'mm',step-12)
    for pos,name,c in [(661,'日期',MUTED),(750,'最高点',RUST),(873,'夜宿地',GREEN)]:
        put(46,pos,name,30,c)
    g.line((45,610,width-45,610),GREEN,3)
    put(46,984,'按主线地面行程估算。连线只比较各日数值，返程不计住宿。',27,MUTED)
    return img


def driving_image(data, font):
    cap, rows = driving_rows(data)
    limit = max(cap or 0, max(r[3] or 0 for r in rows))
    step = next(t for t in (1,2,5,10,15,20,30,45,60,90,120,180,240) if limit <= 6*t)
    ticks = list(range(0,limit+1,step))
    if ticks[-1] != limit:
        if len(ticks)>1 and limit-ticks[-1] < step*0.75:
            ticks.pop()
        ticks.append(limit)
    width, top, stride = 2048, 290, 86
    end = 1750 if cap else 2002
    bottom = top+len(rows)*stride-42
    img, g, put = canvas(width,bottom+110,font)
    def fmt(v):
        return f'{v//60}:{v%60:02d}'
    def x(v):
        return 610+round(v*(end-945)/limit)
    def bar(a,b,y,c):
        if a<b:
            g.rounded_rectangle((a,y-14,b,y+14),min(14,(b-a)//2),fill=c)
    put(48,65,'每日驾驶强度',54)
    put(48,141,'全车累计，含慢行。停车、游览与景区接驳另计。',33,MUTED)
    for left, color, label in [(989,GREEN,'预计下限'),(1250,'#76bbaf','浮动时间')]:
        bar(left,left+58,65,color)
        put(left+77,65,label,33)
    if cap:
        put(width-46,65,'每日上限  '+fmt(cap),37,RUST,'rm')
        put(width-46,141,'橙色表示余量不超过 10% 或预计超时',31,RUST,'rm')
    else:
        put(width-46,65,'未设驾驶上限',34,MUTED,'rm')
    put(48,221,'日期',32,MUTED)
    put(197,221,'当日行程',32,MUTED)
    put(end,221,'预计用时（时:分）',31,MUTED,'rm')
    if cap:
        put(2002,221,'最少余量',31,MUTED,'rm')
    for i,(when,label,lo,hi,remaining) in enumerate(rows):
        y = top+i*stride
        tight = cap and hi and remaining<=cap/10
        if tight:
            g.rounded_rectangle((24,y-39,width-24,y+39),12,fill='#faeade')
        color = RUST if tight else GREEN
        put(48,y,when[5:].replace('-','.'),36,INK if hi else MUTED)
        put(197,y,label,36,INK if hi else MUTED,limit=380)
        if not hi:
            put(end,y,'无自驾',34,MUTED,'rm')
            continue
        bar(x(0),x(hi),y,'#eaaa77' if tight else '#76bbaf')
        bar(x(0),x(lo),y,color)
        put(end,y,fmt(lo) if hi==lo else fmt(lo)+' – '+fmt(hi),39,color,'rm',300)
        if cap:
            suffix = ('超 ' if remaining<0 else '')+fmt(abs(remaining))
            put(2002,y,suffix,37,color,'rm')
    for v in ticks:
        put(x(v),221,fmt(v),31,MUTED,'mm')
        for y in range(top-37,bottom,20):
            g.line((x(v),y,x(v),y+8),RULE,2)
    if cap:
        for y in range(top-37,bottom,21):
            g.line((x(cap),y,x(cap),y+11),RUST,4)
    g.line((48,bottom+8,width-48,bottom+8),RULE,2)
    note = ('最少余量按每日上限减去预计最长驾驶时间计算。换人驾驶仍累计计时。'
            if cap else '横轴以本次最长预计车程为终点。图中时长为行程估算。')
    put(48,bottom+57,note,32,MUTED)
    return img


def route_lanes(points):
    """Deduplicate consecutive visits and separate the two directions in pixels."""
    edges = dict.fromkeys(zip(points, points[1:]))
    lanes = []
    for (x,y),(u,v) in edges:
        length = math.hypot(u-x,v-y)
        if length < 1:
            continue
        paired = ((u,v),(x,y)) in edges
        dx,dy = (u-x)/length,(v-y)/length
        offset = 10 if paired else 0
        def point(t,side=0):
            return (x+dx*t-dy*(offset+side), y+dy*t+dx*(offset+side))
        triangle = []
        if paired:
            need(length>=56,'往返节点太近，请放大地图或合并同城点并补分段图')
        if paired or length>65:
            size = min(11 if paired else 18, (length-40)*0.32)
            mid = length/2 + min(length*.1, max(0,(length-72)/3))
            half = size*.8
            triangle = [point(mid+size),point(mid-size,half),point(mid-size,-half)]
        lanes.append(([point(0),point(length)],triangle,paired))
    return lanes


def route_image(data,font,base):
    days = data['days']
    m = data['guide']['route_map']
    h = max(1360,440+len(days)*116)
    img,g,put = canvas(2340,h,font)
    from PIL import Image
    with Image.open(base) as terrain:
        preview = terrain.convert('RGB')
        preview.thumbnail((128,128))
        need(max(preview.getcolors(16384))[0]<.94*preview.width*preview.height,'疑似空白地理底图')
        scale = min(1400/terrain.width,(h-120)/terrain.height)
        W,H = round(terrain.width*scale),round(terrain.height*scale)
        left,upper = (1400-W)//2, (h-120-H)//2
        img.paste(terrain.convert('RGB').resize((W,H)),(left,upper))
    w,s,e,n = m['bounds']
    def lat(y):
        return math.asinh(math.tan(math.radians(y))) if m['projection']=='mercator' else y
    def pos(name):
        x,y = m['points'][name]
        return left+W*(x-w)/(e-w),upper+H*(lat(n)-lat(y))/(lat(n)-lat(s))
    places = [p for day in days for p in day.get('map_route',day['route'])]
    stops = {day['overnight'] for day in days[:-1]}
    lanes = route_lanes([pos(p) for p in places])
    # Paint all casings first so the return stroke never erases the other arrow.
    for line,triangle,paired in lanes:
        g.line(line,PAPER,14 if paired else 19)
    for line,triangle,paired in lanes:
        g.line(line,GREEN,7 if paired else 10)
    for line,triangle,paired in lanes:
        if triangle:
            g.polygon(triangle,GREEN)
    need(any(tri for _,tri,_ in lanes),'底图比例太小或坐标重复，未能绘制方向箭头')
    labels = [put(58,58,'↑ N',36,halo=4)]
    for p in dict.fromkeys(places):
        x,y = pos(p)
        night = p in stops
        r,c = (19,GREEN) if night else (13,RUST)
        dx,dy = m.get('offsets',{}).get(p,[-30 if x>960 else 30,0])
        if abs(dx)+abs(dy)>54:
            g.line((x,y,x+dx,y+dy),c,3)
        g.ellipse((x-r,y-r,x+r,y+r),c,outline=PAPER,width=4)
        box = put(x+dx,y+dy,p,43 if night else 34,INK if night else c,'lm' if dx>=0 else 'rm',halo=4)
        l,t,r,b = box
        need(l>=0 and t>=0 and r<=1400 and b<h-120 and
             all(r<=a or b<=u or l>=v or t>=z for a,u,v,z in labels),
             p+' 标签重叠或越界，请调整 route_map.offsets 或地图范围')
        labels.append(box)
    put(48,h-86,'青绿为夜宿地，橙色为途经点。连线仅示位置和先后顺序。',28,MUTED)
    put(48,h-39,m['credit'],24,MUTED,limit=1320)
    put(1460,96,data['guide']['theme'],67,limit=810)
    put(1460,199,'日期          当晚住处             沿途看点与转场',32,GREEN)
    g.line((1460,256,2280,256),GREEN,4)
    step = min(150,(h-400)//len(days))
    for i,d in enumerate(days):
        y = 256+step*i
        g.line((1460,y+step,2280,y+step),RULE,2)
        put(1460,y+step//2,d['date'][5:].replace('-','.'),36,GREEN)
        put(1620,y+step//2,d.get('overnight') or '返程',38,limit=218)
        put(1860,y+step//2,d.get('map_focus') or ' · '.join(d['route']),33,limit=420)
    if data.get('alternatives'):
        put(1460,h-75,'备选另列  /  '+'、'.join(a['label'] for a in data['alternatives']),28,RUST,limit=814)
    return img


def charts(data,root,write=False,reuse=False):
    decision = validate(data)
    guide = data['guide']
    drive = needs_map(data)
    high = decision.kind=='海拔'
    if not (drive or high):
        return
    root = root.resolve()
    def local(name):
        path = (root/string(name)).resolve()
        need(not Path(name).is_absolute() and path.is_relative_to(root),'制图文件须在素材目录内')
        return path
    font = Path(string(guide.get('chart_font')))
    need(font.is_file(),'chart_font 需指向本机中文字体文件')
    jobs = {}
    if drive:
        jobs['route_map'] = lambda: route_image(data,font,local(guide['route_map']['base']))
    if high:
        jobs['profile'] = lambda: profile_image(data,font)
    if 'driving_chart' in guide:
        jobs['driving_chart'] = lambda: driving_image(data,font)
    outputs = {}
    for k,draw in jobs.items():
        file = local(guide[k]['path'])
        need(file.suffix.lower()=='.png' and file not in outputs,'图表须使用独立 PNG 文件')
        if write and not reuse:
            need(not file.exists(),'拒绝覆盖已有素材，请换新路径 '+file.name)
        buf = BytesIO()
        draw().save(buf,format='PNG')
        if write and reuse and file.exists():
            need(file.read_bytes()==buf.getvalue(),'已有图表与新数据不符，请换新路径 '+file.name)
            outputs[file] = None
        else:
            outputs[file] = buf.getvalue()
    for file,raw in outputs.items():
        if raw is None:
            continue
        if write:
            with file.open('xb') as out:
                out.write(raw)
        else:
            need(file.read_bytes()==raw,'图表与当日底稿重绘不符，请重新生成 '+file.name)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--root',type=Path)
    parser.add_argument('--reuse-identical',action='store_true',help='复用重绘后完全一致的图，拒绝覆盖旧图')
    args = parser.parse_args()
    charts(json.loads(args.manifest.read_text(encoding='utf-8-sig')),args.root or args.manifest.parent,True,args.reuse_identical)
