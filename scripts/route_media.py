"""A screenshot belongs to one directed route. Human review is mandatory."""
from hashlib import sha256
from pathlib import Path

from components import need, string, web


def legs(data):
    for group in data['days'] + data.get('alternatives', []):
        yield from group['legs']


def offline_required(data):
    trip = data['trip']
    return trip['delivery'] in ('html', 'both') or trip.get('offline') is True


def check_maps(data, root):
    files = {}
    excluded = {p['path'] for a in data['attractions'] for p in a['images']}
    excluded.update([data['guide']['cover'], data['guide']['route_map']['path'],
                     data['guide'].get('profile',{}).get('path')])
    excluded.add(data['guide'].get('driving_chart',{}).get('path'))
    root = Path(root).resolve()
    for i, leg in enumerate(legs(data), 1):
        label = f'N{i:02d} '
        if 'blocked' in leg:
            string(leg['blocked'])
        if 'screenshot' not in leg:
            need(not offline_required(data) and not leg.get('blocked'),
                 label+'离线或预览受阻须提供真实地理地图截图，禁止绘制孤立轨迹代替')
            continue
        shot = leg['screenshot']
        need(isinstance(shot,dict) and shot.get('kind')=='map_screenshot',
             label+'仅接受实际地图服务的路线截图')
        path = Path(string(shot['path']))
        src = (root/path).resolve()
        need(not path.is_absolute() and src.is_relative_to(root) and src.is_file()
             and all(src!=(root/x).resolve() for x in excluded if x),label+'截图路径缺失或误用总图、景点图')
        need(web(shot['url'])==leg['url'] and shot['from']==leg['from'] and shot['to']==leg['to'],
             label+'截图与实际导航网址或端点方向不同')
        need(string(shot['provider'])==leg.get('provider','百度地图'), label+'截图来源不一致')
        for k in ('credit','road','landmark'):
            string(shot[k])
        need(shot.get('visual_verified') is True and shot.get('whole_route') is True
             and shot.get('attribution_visible') is True,
             label+'须看图核对真实底图、地名道路、完整路线、两端与原署名')
        digest = sha256(src.read_bytes()).hexdigest()
        need(shot.get('sha256')==digest,label+'截图已变更，请重新看图核对')
        identity = (leg['url'],leg['from'],leg['to'])
        need(files.setdefault(digest,identity)==identity,label+'不同路线共用同一截图')
        from PIL import Image
        with Image.open(src) as im:
            need(im.format in ('JPEG','PNG','WEBP') and min(im.size)>=240,label+'截图格式或尺寸不适合阅读')
            im.load()
            preview = im.convert('RGB')
            preview.thumbnail((128,128))
            colors = preview.getcolors(32)
            need(colors is None and max(preview.getcolors(16384))[0]<.94*preview.width*preview.height,
                 label+'疑似空白底图或白底线图，需重新截取真实地图')
        # Pixel diversity rejects obvious blanks. It cannot establish geographic accuracy.

