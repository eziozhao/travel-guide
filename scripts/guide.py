#!/usr/bin/env python3
"""Build, check, verify or accept a G318 travel guide. Python 3.9+, offline, no credentials."""
import argparse
from hashlib import sha256
from charts import charts
from route_options import options
from route_media import check_maps, offline_required
from offline_pack import exports, archive
from zipfile import BadZipFile
from elevation import assess, known
from copy import deepcopy
from decimal import InvalidOperation
import json
from pathlib import Path
import sys

from audit_layout import diff, inspect, published, ui_items, review_errors, story_reviews
from audit_trip import audit
from build_guide import build
from components import need
from render_html import render


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n'


def revision_of(data,plan,html):
    source = deepcopy(data)
    for place in source['attractions']:
        for photo in place['images']:
            for field in ('display_verified','visual_verified'):
                photo.pop(field,None)
    digest = sha256()
    for value in (source,plan):
        digest.update(json.dumps(value,sort_keys=True,ensure_ascii=False).encode())
    digest.update(html.encode())
    return digest.hexdigest()


def evidence(record,revision,target):
    need(record['revision']==revision and record['target']==target,'验收对象或版本已变，须重新实测')
    notes = []
    for key,title in [('colors','正文配色'),('columns','图文分栏'),('route','路线图'),('profile','海拔适用性与附图取舍')]:
        try:
            notes.append(known(record.get('evidence',{}).get(key)))
        except ValueError:
            raise ValueError(f'{target} 缺少有效的{title}实测记录 evidence.{key}') from None
    incomplete = ('pending','failed','未通过','没检查','未检查','未验证','未验收','未实测','未完成','失败','未测试')
    need(len(set(notes))==4 and all(x.lower() not in ('pass','ok','通过','已通过','不适用','无需','省略','跳过') and
         not any(word in x.lower() for word in incomplete) for x in notes),
         '请分别记录四项通过后的实测所见或对应截图位置')


def run(args):
    data = read(args.manifest)
    root = args.root or args.manifest.parent
    demo = getattr(args,'demo',False)
    need(data.get('fixture_only',False) is demo, '演示底稿仅限 --demo 模式，不能用于发布')
    checked = deepcopy(data)
    if demo:
        for a in checked['attractions']:
            for im in a['images']:
                im['url'] = 'https://example.invalid/'+im.pop('path')
    else:
        need('example.invalid' not in dump(data),'请先替换示例数据')
    report = audit(checked,root,args.command in ('verify','accept') or getattr(args,'final',False))
    report.pop('rows')
    if args.command=='check' and not demo and not args.final:
        # The source can be inspected before upload. Target rendering can only be checked after it.
        for place in data.get('attractions',[]):
            if isinstance(place,dict) and isinstance(place.get('images'),list):
                for i,photo in enumerate(place['images'],1):
                    if isinstance(photo,dict) and photo.get('visual_verified') is not True:
                        report['errors'].append(f"{place.get('id')} 第 {i} 张实景尚未看图核实")
    report.update(stage=args.command, demo=demo, delivery_ready=False)
    if report['errors']:
        return report
    decision = assess(data)
    report['profile'] = dict(scope=decision.scope,kind=decision.kind,trigger=decision.trigger,
                             dates=list(decision.rows))
    choice = options(data, decision)
    report['route_layout'] = dict(overview=choice.overview, altitude_table=choice.heights,
                                  charts=list(choice.images))
    if not demo:
        check_maps(data, root)
    plan = build(data)
    report['counts'] = inspect(plan,data)
    report['story_review'] = story_reviews(data['attractions'], data['guide'])
    for review in report['story_review']:
        for issue in review['errors']:
            message = f"{review['name']} · 科普{issue}"
            report['warnings' if args.command=='build' else 'errors'].append(message)
    if not demo:
        charts(data,root)
    html = render(plan,root,demo)
    trip = data['trip']
    revision = revision_of(data,plan,html)
    report.update(revision=revision,delivery=trip['delivery'])
    observations = {name:'pending' for name in ui_items(plan)}
    files = {'layout.json':dump(plan),'guide.html':html,'ui-checks.json':dump(observations)}
    for kind in ('html','notion'):
        if trip['delivery'] in (kind,'both') or (kind=='html' and offline_required(data)):
            template = dict(target='guide.html' if kind=='html' else trip['notion_target'],
                            revision=revision,evidence=dict.fromkeys(('colors','columns','route','profile'),''),
                            observations={k:'pending' for k in ui_items(plan,kind=='html')})
            files[kind+'-review.template.json'] = dump(template)
    if not demo and args.command!='verify':
        extra = exports(data, plan, root)
        files.update(extra)
    if args.command=='build':
        args.out.mkdir(parents=True,exist_ok=False)
        for name,value in files.items():
            (args.out/name).write_text(value,encoding='utf8')
    if not demo and args.command!='verify' and offline_required(data):
        archive(args.out, extra, args.command=='build')
    if args.command!='verify':
        report['errors'].extend(diff(plan,read(args.out/'layout.json')))
        for name in files.keys()-{'layout.json'}:
            if (args.out/name).read_text(encoding='utf8')!=files[name]:
                report['errors'].append(name+' 与底稿重建结果不一致')
    if args.command in ('verify','accept'):
        notion = trip['delivery'] in ('notion','both')
        if args.command=='verify' or notion or args.snapshot or args.target:
            need(notion and args.snapshot and args.target==trip['notion_target'],'必须提供授权目标及其实际 Notion 回读')
            snapshot = read(args.snapshot)
            evidence(snapshot,revision,args.target)
            report['errors'].extend(published(plan,snapshot,args.target))
        if args.command=='accept':
            if offline_required(data) or args.html_review:
                need(args.html_review,'缺少 HTML 实测记录')
                html_review = read(args.html_review)
                evidence(html_review,revision,'guide.html')
                report['errors'].extend(review_errors(plan,html_review,True))
            report['delivery_ready'] = not report['errors'] and not report['warnings']
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest='command',required=True)
    for command in ('build','check','verify','accept'):
        p = cmds.add_parser(command)
        p.add_argument('manifest',type=Path)
        p.add_argument('--root',type=Path,help='Local media directory, defaults to manifest directory')
        if command=='verify':
            p.add_argument('snapshot',type=Path)
            p.add_argument('--target',required=True,help='Expected page identifier or local alias')
        elif command=='accept':
            p.add_argument('out',type=Path)
            p.add_argument('--snapshot',type=Path)
            p.add_argument('--target')
            p.add_argument('--html-review',type=Path)
        else:
            p.add_argument('out',type=Path,help='New directory for build, existing directory for check')
            mode = p.add_mutually_exclusive_group()
            mode.add_argument('--demo',action='store_true',help='Use only with the fictional sample')
            if command=='check':
                mode.add_argument('--final',action='store_true',help='Require confirmed photos and display')
    args = parser.parse_args()
    try:
        report = run(args)
    except (BadZipFile,ImportError,OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,InvalidOperation,
            OverflowError,StopIteration,RecursionError) as exc:
        print(dump({'delivery_ready':False,'errors':[f'{type(exc).__name__} {exc}']}),file=sys.stderr)
        return 2
    print(dump(report),end='')
    return 1 if report['errors'] or (args.command=='accept' and not report['delivery_ready']) else 0


if __name__=='__main__':
    sys.exit(main())
