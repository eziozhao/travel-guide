"""Presentation choices independent of elevation scope. Old manifests retain their layout."""
from dataclasses import dataclass
import math

from components import need, string


@dataclass(frozen=True)
class RouteOptions:
    title: str
    images: tuple
    overview: str
    heights: bool


def options(data, decision):
    g = data['guide']
    for flag in ('altitude_table', 'omit_overview', 'compact_overview'):
        need(flag not in g or type(g[flag]) is bool, flag+' 应为布尔值')
    omit, compact = g.get('omit_overview'), g.get('compact_overview')
    need(not (omit and compact), '已省略行程表，不能同时选择简表')
    overview = 'none' if omit else 'compact' if compact else 'full'
    full = decision.scope == '全程'
    drive = 'driving_chart' in g
    images = () if decision.kind == '省略' else ('profile',)
    title = '沿途海拔' if full else '每日移动强度' if images else ''
    if drive:
        cfg = g['driving_chart']
        need(isinstance(cfg, dict), 'driving_chart 需提供 path 和 caption，不展示时移除该字段')
        string(cfg['caption'])
        need(string(cfg['path']).lower().endswith('.png'), '驾驶图须为独立 PNG')
        need(decision.kind != '移动强度', '自动生成的驾驶图与手工移动强度图只选一个，移除 profile.kind 及旧图配置')
        need(data['transport']['self_drive'] and len(data['days'])>1, '驾驶图只用于多日自驾')
        images += ('driving_chart',)
        title = '沿途海拔与驾驶强度' if full else '每日驾驶强度'
    paths = [g[k]['path'] for k in ('route_map',)+images]
    need(len(paths)==len(set(paths)), '路线图与附图不能共用文件')
    return RouteOptions(title, images, overview, full and g.get('altitude_table', not drive))


def minutes(hours):
    need(type(hours) in (float, int) and math.isfinite(hours) and 0 < hours <= 24,
         '驾驶小时数应大于 0 且不超过 24')
    value = round(hours*60)
    need(value > 0, '驾驶时间须至少一分钟')
    return value


def driving_rows(data):
    """Report signed headroom in whole minutes. Unknown driving time is never a rest day."""
    cap = minutes(data['trip']['max_drive_hours']) if 'max_drive_hours' in data['trip'] else None
    rows = []
    for day in data['days']:
        when = day['date']
        label = day.get('drive_label') or day.get('map_focus') or (day.get('route') or [day.get('connection')])[-1]
        label = string(label).strip()
        need('\n' not in label, when+' 请填写单行 drive_label')
        if 'driving_hours_range' not in day:
            need(day.get('connection') and not day['legs'], when+' 缺少驾驶区间或非自驾接驳说明')
            rows.append((when,label,None,None,None))
            continue
        interval = day['driving_hours_range']
        need(isinstance(interval,list) and len(interval)==2 and day['legs'], when+' 请核对自驾段和区间')
        low, high = map(minutes,interval)
        need(interval[0]<=interval[1], when+' 驾驶区间顺序错误')
        rows.append((when,label,low,high,cap-high if cap else None))
    need(any(r[3] for r in rows),'驾驶图缺少自驾日')
    return cap, rows
