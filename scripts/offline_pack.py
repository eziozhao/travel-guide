"""Package the same checked route data in a network-independent reader and CSV."""
import csv
from io import StringIO
from zipfile import ZipFile, ZIP_DEFLATED
from render_html import render
from components import need, show_credits
from route_media import offline_required


def sheet(rows):
    out = StringIO(newline='')
    csv.writer(out,lineterminator="\n").writerows([
        [("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for v in row]
        for row in rows])
    return '\ufeff'+out.getvalue()


def exports(data, plan, root):
    nav = [['编号','日期或备选','起点','终点','公里','分钟','主要道路','导航','地图署名']]
    for group in data['days']+data.get('alternatives',[]):
        for leg in group['legs']:
            nav.append([f'N{len(nav):02d}',group.get('date') or group['label'],leg['from'],leg['to'],
                        leg['km'],leg['minutes'],leg['roads'],leg['url'],leg.get('screenshot',{}).get('credit','')])
    credits = show_credits(data)
    out = {'navigation.csv':sheet(nav if credits else [row[:-1] for row in nav])}
    if offline_required(data):
        out['offline.html'] = render(plan,root,offline=True)
        need('<iframe' not in out['offline.html'] and
             out['offline.html'].count('<figure class="route-capture">')==len(nav)-1,
             '离线路段与静态地图数量不符')
    if credits and offline_required(data):
        out['photos.csv'] = sheet([['地点','图注','作者','出处','许可','季节','时段']]+[
            [p['name'],im['caption'],im['credit'],im['source_url'],im['rights'],
             im.get('season',''),im.get('period','')] for p in data['attractions'] for im in p['images']])
    return out


def archive(folder, files, create):
    path = folder/'offline.zip'
    if create:
        with ZipFile(path,'x',compression=ZIP_DEFLATED) as z:
            for name,value in files.items():
                z.writestr(name,value.encode('utf-8'))
    with ZipFile(path) as z:
        need(sorted(z.namelist())==sorted(files),'离线包目录与本次清单不一致')
        for name,value in files.items():
            if not name.isascii():
                need(z.getinfo(name).flag_bits & 0x800,'离线包文件名缺少 UTF-8 标记 '+name)
            raw = value.encode('utf-8')
            need(z.getinfo(name).file_size==len(raw) and z.read(name)==raw,'离线包文件过期 '+name)
