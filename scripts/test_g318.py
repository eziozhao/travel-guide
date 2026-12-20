"""Offline contract tests. All verification data here is synthetic."""
from copy import deepcopy
import os
from charts import charts
from elevation import assess
from audit_trip import audit
from base64 import b64decode
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from audit_layout import diff, inspect, published, ui_items, walk, story_reviews
from build_guide import build
from components import ASSETS, SPEC
from guide import dump, read, evidence
from notion_snapshot import extract, spans
from test_routes import TestRoutes, sample_captures
from render_html import media, render

EXAMPLE = ASSETS/'g318-example.json'
CLI = Path(__file__).with_name('guide.py')


def mock_snapshot(page):
    actual = deepcopy(page)
    refs = {actual['cover']:'attachment:cover'}
    actual['cover'] = refs[actual['cover']]
    for node in walk(actual):
        node.pop('component',None)
        if node['type']=='image':
            ref = refs.setdefault(node['asset'],'attachment:'+str(len(refs)))
            node['asset'] = ref
    return dict(target='unit-test',page=actual,attachments=refs,
                observations={name:'pass' for name in ui_items(page)})


class TestG318(unittest.TestCase):
    def setUp(self):
        self.data = read(EXAMPLE)
        self.plan = build(self.data)

    def test_golden(self):
        self.assertEqual(hashlib.sha256(dump(self.plan).encode()).hexdigest(),
                         '94f3e67db8cbcd59d9c2fb347e4b8fc1167f3826740a50b71b77d6485e5f8f12')
        self.assertEqual(inspect(self.plan,self.data),dict(tabs=3,folds=13,tables=15,images=4,maps=4,tasks=5))
        self.assertEqual({n['component'] for n in walk(self.plan) if n['type']=='table'},set(SPEC['tables'])-{'metrics_alt','altitudes','short_overview'})
        count = len(self.data['attractions'])
        self.assertEqual(len(ui_items(self.plan)),42+5*(1+count)+count)
        photo_checks = [k for k in ui_items(self.plan) if '主图代表性' in k]
        self.assertEqual(len(photo_checks),count)
        for place in self.data['attractions']:
            self.assertTrue(any(place['name'] in k for k in photo_checks))
        self.assertTrue(any('跨日比较' in item for item in ui_items(self.plan)))

    def test_story_scope(self):
        lake, lane = self.data['attractions']
        reviews = story_reviews([lake,lane])
        self.assertTrue(all(not item['errors'] for item in reviews))
        self.assertTrue(all(item['chars'] >= 230 for item in reviews))
        # A logistical sentence in a shooting tip is fine. The same advice in
        # the last paragraph deserves review, even in an otherwise long story.
        lake['photo_spot'] = '退房前拍一张。'
        self.assertFalse(story_reviews([lake])[0]['hints'])
        lake['story'][-1][1] += lake['photo_spot']
        flagged = story_reviews([lake])[0]
        self.assertTrue(flagged['hints'])
        self.assertFalse(flagged['errors'])
        lane['story'] = [['旧渡口','渡船曾收取过江费用。'],['新桥','桥通车后渡口停航。']]
        short = story_reviews([lane])[0]
        self.assertFalse(short['errors'])
        self.assertTrue(short['hints'])

    def test_story_duplicate_blocks_check(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lake = self.data['attractions'][0]
            lake['story'][1][1] = lake['story'][0][1]
            lake['story'][2][1] = [{'text':lake['photo_spot'], 'bold':True}]
            manifest = root/'trip.json'
            manifest.write_text(dump(self.data))
            def call(command):
                return subprocess.run([sys.executable,'-B',str(CLI),command,manifest,root/'draft','--demo'],
                                      capture_output=True)
            self.assertEqual(call('build').returncode,0)
            check = call('check')
            self.assertEqual(check.returncode,1,check.stderr)
            report = json.loads(check.stdout)
            self.assertEqual(len(report['story_review'][0]['errors']),2)
            self.assertEqual(report['story_review'][-1]['topic'],self.data['guide']['topic'])
            self.assertEqual(len(report['errors']),2)

    def test_story_review_including_backup(self):
        snap = mock_snapshot(self.plan)
        checks = [k for k in snap['observations'] if '科普复核' in k]
        stories = [self.data['guide']] + self.data['attractions']
        self.assertEqual(len(checks),5*len(stories))
        for story in stories:
            items = [key for key in checks if key.endswith(story['topic'])]
            self.assertEqual(len(items),5)
            self.assertEqual(sum("中文自然度与可读性" in key for key in items),1)
            self.assertTrue(all(key in ui_items(self.plan,True) for key in items))
            open_key=next(key for key in snap['observations'] if key.endswith('展开并收起 '+story['topic']))
            self.assertLess(int(items[0].split()[0]),int(open_key.split()[0]))
            for item in items:
                snap['observations'].pop(item)
                self.assertTrue(published(self.plan,snap,'unit-test'))
                snap['observations'][item]='pending'
                self.assertTrue(published(self.plan,snap,'unit-test'))
                snap['observations'][item]='pass'
        self.assertFalse(published(self.plan,snap,'unit-test'))

    def test_no_direct_questions_in_knowledge(self):
        for q in ('为什么会涨水','水从哪里来','河水如何进湖','冰川怎样造湖','风为何能搬沙',
                  '这条路是哪年通车的','湖水到底有多深','难道这里一直都是湖','会融化吗','雪山呢','是铁锈吗？','古道?'):
            with self.subTest(question=q):
                lake=deepcopy(self.data['attractions'][0])
                guide=deepcopy(self.data['guide'])
                guide['topic']='乙湖｜'+q
                lake['story'][0][0]=q
                lake['story'][1][1]=['晴天。',{'text':q,'bold':True},'。接下来的解释。']
                place,lead=story_reviews([lake],guide)
                self.assertEqual(len(lead['errors']),1)
                self.assertIn('折叠标题',lead['errors'][0])
                self.assertEqual(len(place['errors']),2)
                self.assertIn('第1节小标题',place['errors'][0])
                self.assertIn('第2节正文',place['errors'][1])

    def test_indirect_language_and_logistics(self):
        lake=self.data['attractions'][0]
        lake['entry']='入口在哪里？'
        lake['story'][0][1]=[{'text':'测量记录','link':'https://example.invalid/a?b=c'},
                             '展示了水位如何变化。无论水有多深，水面都能反光。']
        lake['story'][1][1]='谷底的浅水只有几厘米深。附近的石桥一直没怎么变。'
        result=story_reviews([lake])[0]
        self.assertFalse(result['errors'])
        self.assertTrue(any('核读' in note for note in result['hints']))

    def test_collapsed_title_and_section_review(self):
        lake,lane = self.data['attractions']
        guide = self.data['guide']
        initial = story_reviews([lake,lane],guide)
        self.assertEqual(len(initial),3)
        self.assertTrue(all(not r['hints'] and not r['errors'] for r in initial))
        guide['topic']='乙湖｜这里的故事'
        lane['topic']='乙镇老街｜1892 年火灾后的粮行重建'
        lake['story'][1][0]='两次变化，相隔十年'
        report = story_reviews([lake,lane],guide)
        self.assertTrue(all(r['hints'] and not r['errors'] for r in report))
        self.assertIn('1892',str(report[1]['hints']))
        lane['story'][0][1]=[{'text':'1892 年火灾后，粮行重建。'},lane['story'][0][1]]
        self.assertFalse(story_reviews([lane])[0]['hints'])
        lake['story'][1][0]=lake['story'][0][0]
        self.assertTrue(story_reviews([lake])[0]['hints'])

    def test_repeated_questions_and_editorial_length(self):
        places = [deepcopy(self.data['attractions'][0]) for _ in range(3)]
        for place,name in zip(places,['东岸','南岸','西岸']):
            place.update(name=name,topic=name+'｜沿着湖岸向前走，为什么会看到'+name+'的芦苇？')
        self.assertTrue(all(r['hints'] for r in story_reviews(places)))
        places[0]['topic']='东岸｜水位为什么升高？'
        places[1]['topic']='南岸|水位为什么升高'
        r=story_reviews(places)
        self.assertTrue(r[0]['hints'] and r[1]['hints'])
        self.assertFalse(r[2]['hints'])
        for size in (249,250,450,451):
            place = dict(name='河湾',topic='河湾｜江水冲刷外岸',
                         story=[['河床弯曲','甲'*130],['外岸侵蚀','乙'*(size-130)]])
            review = story_reviews([place])[0]
            self.assertEqual(bool(review['hints']),size > 450)
            self.assertFalse(review['errors'])

    def test_short_explanation_needs_readability_review_without_padding(self):
        lake = self.data['attractions'][0]
        lake.update(topic='乙湖｜北岸宽阔的湖滩', story=[
            ['北岸地势平缓','湖水稍微退一点，北岸就会露出一大片浅滩。'],
            ['南岸紧靠石壁','同样的水位变化，在南岸的石壁上只留下一道水痕。']])
        report = story_reviews([lake])[0]
        self.assertFalse(report['errors'] or report['hints'])
        plan = build(self.data)
        for html in (False, True):
            self.assertTrue(any('中文自然度与可读性' in item and item.endswith(lake['topic'])
                                for item in ui_items(plan,html)))

    def test_story_changes_stale_chinese_archive(self):
        from offline_pack import archive
        from zipfile import ZipFile
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            files = {'手机路书.html':render(self.plan,ASSETS,True),'分段导航.csv':'丽江,白沙'}
            archive(folder,files,True)
            with ZipFile(folder/'offline.zip') as package:
                self.assertTrue(all(entry.flag_bits & 0x800 for entry in package.infolist()))
            self.data['attractions'][1]['topic']='乙镇老街｜粮商如何约定共用通廊？'
            files['手机路书.html']=render(build(self.data),ASSETS,True)
            with self.assertRaisesRegex(ValueError,'离线包文件过期'):
                archive(folder,files,False)

    def test_template_invariants(self):
        def table(nodes, name):
            return next(n for n in nodes if n.get('component')==name)
        for fault in ['tab','card','photo','toggle','day','width','color','record','map','todo','date']:
            with self.subTest(fault=fault):
                plan = deepcopy(self.plan)
                nodes = list(walk(plan))
                route = plan['children'][-1]['children'][0]['children']
                pair = next(n for n in route if n['type']=='column_list')['children']
                if fault=='tab': plan['children'][-1]['children'].reverse()
                if fault=='card': plan['children'][1]['children'].reverse()
                if fault=='photo': pair.reverse()
                if fault=='toggle': pair[0]['children'].append(pair[1]['children'].pop())
                if fault=='day': next(n for n in route if n.get('collapsible') and n['type']=='sub_sub_header')['collapsible']=False
                if fault=='width': table(nodes,'hotels')['widths'][0]=1
                if fault=='color': table(nodes,'timeline')['children'][0]['background']='blue'
                if fault=='record': table(nodes,'log')['children'][1]['cells'][-1][0]['link']='bad'
                if fault=='map': next(n for n in nodes if n['type']=='embed')['url']='bad'
                if fault=='todo': next(n for n in nodes if n['type']=='to_do')['checked']=False
                if fault=='date': table(nodes,'timing')['children'][1]['cells'][0][0]['date']='bad'
                self.assertTrue(list(diff(self.plan,plan)))
                with self.assertRaises(ValueError):
                    inspect(plan,self.data)

    def test_style_and_pairs(self):
        for fault in ('twin','copy','blue','role','time','heading','photo','inherit'):
            with self.subTest(fault=fault):
                plan = deepcopy(self.plan)
                route = plan['children'][3]['children'][0]['children']
                first,second = [n['children'] for n in route if n['type']=='column_list']
                body = first[1]['children']
                if fault=='twin': first[1],second[1] = second[1],first[1]
                if fault=='copy': body[2]['text'][0]['color']='gray'
                if fault=='blue': body[-2]['children'][1]['text'][0]['color']='blue'
                if fault=='role': body[1]['text'][0].pop('color')
                if fault=='time': body[1]['text'][2].pop('color')
                if fault=='heading': body[0]['text'][1]['color']='teal'
                if fault=='photo': body[3]['text'][0].pop('color')
                if fault=='inherit': body[-2]['color']='blue'
                with self.assertRaises(ValueError):
                    inspect(plan,self.data)

    def mountain(self):
        data = deepcopy(self.data)
        data['guide']['profile'].update(kind='海拔',caption='主线双海拔',
            comparison='影响跨日安排',reason='翻越山口后改住乙镇，次日从这里下山')
        data['days'][0].update(high_point='山口',high_m=3200,high_source='路线测量',
                               overnight_m=2100,overnight_source='住宿地测量')
        data['days'][1].update(high_point='乙镇',high_m=2100,high_source='离开前地面测量',
                               legs=[],connection='班车',movement='两小时')
        data['days'][1].pop('driving_hours_range')
        return data

    def test_dual_charts_and_table_choices(self):
        from itertools import product
        for drive, heights, mode in product((True,False),(True,False),('full','compact','none')):
            with self.subTest(drive=drive,heights=heights,mode=mode):
                d=self.mountain()
                g=d['guide']
                g.update(altitude_table=heights,compact_overview=mode=='compact',omit_overview=mode=='none')
                if drive:
                    g['driving_chart']=dict(path='time.png',caption='两日驾车时长')
                plan=build(d)
                inspect(plan,d)
                items=list(walk(plan))
                tables=[n['component'] for n in items if n['type']=='table']
                self.assertEqual('altitudes' in tables,heights)
                self.assertEqual('overview' in tables,mode=='full')
                self.assertEqual('short_overview' in tables,mode=='compact')
                self.assertEqual(tables.count('metrics_alt'),len(d['days']))
                self.assertEqual(tables.count('timing'),1)
                self.assertEqual([n['asset'] for n in items if n['type']=='image'][:2+int(drive)],
                                 ['route.png','profile.png']+(['time.png'] if drive else []))
                self.assertTrue(any('双序列' in x for x in ui_items(plan)))
                if not heights:
                    self.assertEqual(sum('核海拔图与 DAY' in x for x in ui_items(plan)),len(d['days']))

    def test_driving_alone_and_invalid_combinations(self):
        d=self.data
        g=d['guide']
        g['driving_chart']=dict(path='time.png',caption='每日驾驶时间')
        with self.assertRaises(ValueError):
            build(d)  # manual movement chart already present
        g['profile']=dict(comparison='无',reason='沿湖低地无需比较海拔')
        g['omit_overview']=True
        plan=build(d)
        inspect(plan,d)
        self.assertIn('time.png',dump(plan))
        self.assertNotIn('每日行程',dump(plan))
        self.assertNotIn('altitudes',dump(plan))
        for k,v in [('compact_overview',True),('omit_overview','false'),('driving_chart',None),
                    ('driving_chart',dict(path='route.png',caption='冲突'))]:
            bad=deepcopy(d)
            bad['guide'][k]=v
            with self.assertRaises(ValueError):
                build(bad)
        d['transport']['self_drive']=False
        with self.assertRaises(ValueError):
            build(d)
        del g['driving_chart']
        d['transport']['self_drive']=True
        inspect(build(d),d)

    def test_drive_minutes_and_missing_data(self):
        from route_options import driving_rows
        d=self.mountain()
        d['trip']['max_drive_hours']=5
        d['days'][0]['driving_hours_range']=[4,5+20/60]
        cap,rows=driving_rows(d)
        self.assertEqual(cap,300)
        self.assertEqual(rows[0][2:],(240,320,-20))
        self.assertEqual(rows[1][2:],(None,None,None))
        with self.assertRaisesRegex(ValueError,'20 分钟'):
            build(d)
        del d['trip']['max_drive_hours']
        self.assertIsNone(driving_rows(d)[0])
        self.assertIsNone(driving_rows(d)[1][0][-1])
        del d['days'][0]['driving_hours_range']
        with self.assertRaises(ValueError):
            driving_rows(d)

    def test_drive_chart_reuse_and_recompute(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('需要 Pillow')
        font=Path(os.environ.get('GUIDE_FONT','/System/Library/Fonts/STHeiti Medium.ttc'))
        if not font.is_file():
            self.skipTest('需要中文字体')
        d=self.mountain()
        d['guide']['chart_font']=str(font)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            Image.linear_gradient('L').resize((800,900)).save(root/'terrain.png')
            charts(d,root,True)
            d['guide']['driving_chart']=dict(path='drive.png',caption='驾驶时间')
            charts(d,root,True,reuse=True)
            original=(root/'drive.png').read_bytes()
            charts(d,root)
            d['trip']['max_drive_hours']=6
            with self.assertRaisesRegex(ValueError,'重绘不符'):
                charts(d,root)
            with self.assertRaisesRegex(ValueError,'不符'):
                charts(d,root,True,reuse=True)
            self.assertEqual((root/'drive.png').read_bytes(),original)

    def test_partial_edit_is_not_delivery(self):
        from check_edit import compare
        target='a'*32
        before=dict(id=target,cover=None,text=f'<page url="https://app.notion.com/p/{target}"><content>表格\n04 景点\n- [x] 相机</content></page>')
        edits=[dict(old_str='表格\n04 景点',new_str='03 景点')]
        after=dict(before,text=before['text'].replace('表格\n04 景点','03 景点'))
        result=compare(before,after,edits,target)
        self.assertTrue(result['content_matches'])
        self.assertFalse(result['delivery_ready'])
        self.assertFalse(result['cover_present'])
        for bad in (before,dict(after,id='b'*32),dict(after,truncated=True),dict(after,cover='new'),
                    dict(after,text=after['text'].replace('[x]','[ ]'))):
            with self.assertRaises(ValueError):
                compare(before,bad,edits,target)
        with self.assertRaises(ValueError):
            compare(before,after,edits+edits,target)

    def test_profile(self):
        data = self.mountain()
        plan = build(data)
        self.assertEqual(inspect(plan,data)['tables'],16)
        metrics = [t for t in walk(plan) if t.get('component')=='metrics_alt']
        self.assertEqual(len(metrics),2)
        self.assertEqual(dump(plan).count('预计驾驶／移动时间'),2)
        self.assertIn('返程无住宿',dump(metrics[1]))
        self.assertIn('2,100 米',dump(metrics[1]))
        metrics[0]['children'][1]['cells'][2][0]['text']='错误值'
        with self.assertRaises(ValueError):
            inspect(plan,data)
        for fault in ('map','coord','single','missing','fake','low','return','source','legacy','rest'):
            with self.subTest(fault=fault):
                d = deepcopy(data)
                day,last = d['days']
                if fault=='map': d['guide']['route_map']['style']='flow'
                if fault=='coord': d['guide']['route_map']['points'].pop('北岸')
                if fault=='single': d['guide']['profile']['kind']='移动强度'
                if fault=='missing': day.pop('overnight_m')
                if fault=='fake': last['overnight_m']=0
                if fault=='low': day['high_m']=2000
                if fault=='return': last['high_m']=0
                if fault=='source': day['overnight_source']='待核'
                if fault=='legacy': day['overnight_altitude']='3,000'
                if fault=='rest': last.pop('high_m')
                with self.assertRaises(ValueError):
                    build(d)

    def outing(self):
        # Fictional altitudes. Day 1 returns to low lodging, day 2 is ordinary.
        data = deepcopy(self.data)
        data['guide']['profile'] = dict(comparison='无',reason='仅首日上山，下午下山住湖畔')
        data['days'][0].update(high_point='山顶观景台', high_m=2710, high_source='景区记录',
            overnight_m=380, overnight_source='镇区记录',
            altitude=dict(type='短时观光',note='从北岸换乘，下午返回山下。',sight_id='lake'))
        return data

    def test_local_optional_chart_and_sight(self):
        for movement in (False,True):
            d = self.outing()
            if movement:
                d['guide']['profile'].update(kind='移动强度',path='walk.png',caption='每日步行公里对比',
                                             reason='只有一天上山，两天步行距离差别大')
            result = assess(d)
            self.assertEqual((result.scope,result.kind),('局部','移动强度' if movement else '省略'))
            plan = build(d)
            self.assertEqual(inspect(plan,d)['images'],3+movement)
            route = plan['children'][3]['children'][0]['children']
            heads = [n for n in route if n['type']=='sub_header']
            self.assertEqual(len(heads),4+movement)
            self.assertEqual(heads[-1]['text'][0]['text'],'05' if movement else '04')
            self.assertEqual(heads[1]['text'][1]['text'].strip(),'每日移动强度' if movement else '每日行程')
            self.assertNotIn('altitudes',dump(plan))
            ui = ui_items(plan)
            self.assertTrue(any('局部 DAY' in t and '2,710' in t and '380' in t for t in ui))
            self.assertEqual(sum('核景点与局部' in t for t in ui),1)
            self.assertFalse(any('双序列' in t for t in ui))
            html = render(plan,ASSETS,True)
            self.assertEqual(html.count('山顶观景台'),2)
            self.assertEqual(html.count('从北岸换乘'),2)
            self.assertEqual(html.count('当日最高点'),2)
            snapshot = mock_snapshot(plan)
            self.assertFalse(published(plan,snapshot,'unit-test'))
            key = next(k for k in snapshot['observations'] if '局部 DAY' in k)
            snapshot['observations'].pop(key)
            self.assertTrue(published(plan,snapshot,'unit-test'))

    def test_local_fail_closed(self):
        for key in ['high_point','high_m','high_source','overnight_m','overnight_source','altitude',
                    'note','type','sight_id','day_dates','backup','known','wrong_chart','reason','comparison']:
            with self.subTest(key=key):
                d = self.outing()
                day,profile = d['days'][0],d['guide']['profile']
                if key in ('note','type','sight_id'): day['altitude'].pop(key)
                elif key=='day_dates': d['attractions'][0]['day_dates']=[d['days'][1]['date']]
                elif key=='backup': day['altitude']['sight_id']='lane'
                elif key=='known': day['overnight_source']='待核'
                elif key=='wrong_chart': profile.update(kind='海拔',path='high.png',caption='误画全程')
                elif key in ('reason','comparison'): profile.pop(key)
                else: day.pop(key)
                with self.assertRaises(ValueError): build(d)
                self.assertTrue(any('海拔' in v for v in audit(d,ASSETS)['errors']))

    def test_local_no_drive_or_last_day(self):
        d = self.outing()
        first,last = d['days']
        first.pop('driving_hours_range')
        first.update(legs=[],movement='步行两小时',connection='景区接驳')
        last.update(high_point='返程山口',high_m=1980,high_source='路线测量',
                    altitude=dict(type='途经山口',note='山口只通过，不停车。'))
        plan = build(d)
        self.assertEqual(inspect(plan,d)['maps'],2)
        self.assertEqual(len(assess(d).rows),2)
        self.assertIn('返程无住宿',dump(plan))
        self.assertNotIn('altitudes',dump(plan))
        last['overnight_m']=0
        with self.assertRaises(ValueError): build(d)

    def test_criteria_and_missing_values(self):
        for case in ['overnight','consecutive','trek','share','plan']:
            d = self.outing()
            p = d['guide']['profile']
            p.update(path='height.png',caption='双海拔')
            a,b = d['days']
            b.update(high_point='观景台',high_m=2500,high_source='路线实测')
            if case=='overnight':
                a.update(overnight_m=2500, high_m=2500)
                b['altitude']=dict(type='途经山口')
            elif case in ('trek','share','plan'):
                a['high_m']=2100
                b.update(high_m=2150,altitude=dict(type='山地徒步'))
                a['altitude']['type']='山地徒步'
                p['comparison']=dict(trek='多日山地徒步',share='山地对比',plan='影响跨日安排')[case]
            with self.subTest(case=case):
                choice=assess(d)
                self.assertEqual((choice.scope,choice.kind,len(choice.rows)),('全程','海拔',2))
                inspect(build(d),d)
                for kind in ('省略','移动强度'):
                    p['kind']=kind
                    with self.assertRaises(ValueError): build(d)
                p.pop('kind')
                b.pop('high_source')
                with self.assertRaises(ValueError): build(d)

    def test_nine_day_outing_and_share_boundary(self):
        d = self.outing()
        p = d['guide']['profile']
        first,last = d['days']
        plain = self.data['days'][0]
        d['days'] = [first]+[dict(plain,date='2030-05-%02d'%i) for i in range(2,9)]+[dict(last,date='2030-05-09')]
        self.assertEqual(list(assess(d).rows),['2030-05-01'])
        d['days'][1].update(high_point='隧道北口',high_m=2650,high_source='道路资料',
            overnight_m=380,overnight_source='镇区记录',altitude=dict(type='途经山口',note='隧道通过'))
        self.assertEqual(assess(d).scope,'局部')
        p.update(comparison='山地对比',path='alt.png',caption='主线')
        with self.assertRaisesRegex(ValueError,'三分之一'): assess(d)
        d['days'][4]['altitude']=dict(type='山地转场')
        with self.assertRaises(ValueError): assess(d)
        for day in d['days'][2:]:
            day.update(high_m=1200,high_source='道路资料',high_point='途经镇')
            if day!=d['days'][-1]:
                day.update(overnight_m=380,overnight_source='镇区记录')
        self.assertEqual(assess(d).trigger,'山地对比')
        self.assertEqual(len(assess(d).rows),9)

    def test_flat_optional_and_legacy(self):
        d = self.data
        d['guide']['profile']=dict(comparison='无',reason='城市平原短途，无需比较')
        d['days'][0].update(high_m=135,high_source='城市记录',high_point='公园')
        self.assertEqual(assess(d).scope,'不展示')
        plan=build(d)
        self.assertEqual(inspect(plan,d)['images'],3)
        self.assertNotIn('海拔',dump(plan))
        self.assertFalse(any('双序列' in x or '强度可读' in x for x in ui_items(plan)))
        self.assertTrue(any('01–04' in x for x in ui_items(plan)))
        self.assertNotIn('profile.png',mock_snapshot(plan)['attachments'])
        d['guide']['profile'].update(kind='移动强度',caption='每日步行距离',path='walk.png')
        self.assertEqual(inspect(build(d),d)['images'],4)
        legacy = self.mountain()
        p = legacy['guide']['profile']
        p.pop('comparison')
        p.pop('reason')
        legacy['trip']['highland']=True
        with self.assertRaisesRegex(ValueError,'highland'): assess(legacy)
        legacy['days'][0]['overnight_m']=2750
        legacy['days'][1]['high_m']=2750
        self.assertEqual(assess(legacy).scope,'全程')
        legacy['guide']['profile']['kind']='省略'
        with self.assertRaises(ValueError): build(legacy)

    def test_local_layout_tampering(self):
        d = self.outing()
        for fault in ['heading','renumber','sight','note','day','photo','extra']:
            with self.subTest(fault=fault):
                plan=build(d)
                route=plan['children'][3]['children'][0]['children']
                item=lambda name: next(n for n in walk(plan) if n.get('component')==name)
                if fault=='heading': route[3]['text'][1]['text']='　沿途海拔'
                if fault=='renumber': route[3]['text'][0]['text']='03'
                if fault=='sight': item('sight_altitude')['text'].pop()
                if fault=='note': item('altitude_note')['text'][-1]['text']='不同提示'
                if fault=='day': item('metrics_alt')['children'][1]['cells'][2][0]['text']='假数据'
                if fault=='photo': route.insert(3,deepcopy(route[1]))
                if fault=='extra': route.append(next(n for n in walk(build(self.mountain())) if n.get('component')=='altitudes'))
                with self.assertRaises(ValueError): inspect(plan,d)

    def test_automatic_multiday_hiking(self):
        d = self.outing()
        d['guide']['profile'].update(path='hiking.png',caption='山地行程')
        first,last = d['days']
        first['altitude']['type']='山地徒步'
        first['high_m']=2250
        last.update(high_point='山道',high_m=2300,high_source='示例测量',altitude=dict(type='山地徒步'))
        self.assertEqual(assess(d).trigger,'连续山地徒步')
        plan=build(d)
        inspect(plan,d)
        self.assertIn('从北岸换乘',render(plan,ASSETS,True))
        self.assertTrue(any('双序列' in name for name in ui_items(plan)))
        self.assertFalse(any('局部 DAY' in name for name in ui_items(plan)))
        d['guide']['profile']['kind']='省略'
        with self.assertRaises(ValueError): build(d)

    def test_reject_missing_basis(self):
        for why in ['缺数据','资料缺失','暂时没有数据','不适用','未查证','待核']:
            d = self.outing()
            d['guide']['profile']['reason']=why
            with self.subTest(reason=why), self.assertRaises(ValueError): assess(d)
        for value in ['未知来源','待验证','未查证','missing','not checked']:
            d = self.outing()
            d['days'][0]['high_source']=value
            with self.subTest(source=value), self.assertRaises(ValueError): assess(d)

    def test_local_and_flat_accept(self):
        for local in [True,False]:
            with self.subTest(local=local), TemporaryDirectory() as temp:
                root=Path(temp)
                d=self.outing() if local else deepcopy(self.data)
                d['guide']['profile']=dict(comparison='无',reason='当天往返' if local else '平原短途')
                d=json.loads(dump(d).replace('example.invalid','example.test'))
                d.pop('fixture_only')
                d['transport'].update(self_drive=False,tab='铁路与接驳',icon='🚆')
                for day in d['days']:
                    day.pop('driving_hours_range')
                    day['movement']='班车两小时'
                for a in d['attractions']:
                    a['images'][0].update(visual_verified=True,display_verified=True)
                pixel=b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
                for file in ['lake.jpg','lane.jpg','cover.jpg','route.png']:
                    (root/file).write_bytes(pixel)
                sample_captures(d,root)
                manifest,out,review=root/'input.json',root/'out',root/'review.json'
                manifest.write_text(dump(d))
                cli=[sys.executable,'-B',str(CLI)]
                subprocess.run([*cli,'build',manifest,out],capture_output=True,check=True)
                rec=read(out/'html-review.template.json')
                rec['evidence']=dict(colors='sample A',columns='sample B',route='sample C',profile='sample D')
                rec['observations']=dict.fromkeys(rec['observations'],'pass')
                def gate(code):
                    review.write_text(dump(rec))
                    result=subprocess.run([*cli,'accept',manifest,out,'--html-review',review],capture_output=True)
                    self.assertEqual(result.returncode,code,result.stdout+result.stderr)
                    self.assertIs(json.loads(result.stdout or result.stderr)['delivery_ready'],code==0)
                gate(0)
                rec['evidence']['profile']='未查证'
                gate(2)
                rec['evidence']['profile']='sample D'
                key=next(k for k in rec['observations'] if ('局部 DAY' if local else '01–04') in k)
                rec['observations'][key]='pending'
                gate(1)
                del rec['observations'][key]
                gate(1)

    def test_route_order_and_review(self):
        for items in [[],['乙镇','北岸','甲城'],['甲城','乙镇']]:
            data = self.mountain()
            data['days'][0]['map_route']=items
            with self.assertRaises(ValueError):
                build(data)
        for note in ('pending colors','失败','未验证','没检查','pass','待核','不通过','没通过','未查证','not checked','missing','不适用'):
            with self.assertRaises(ValueError):
                evidence(dict(revision='1',target='2',evidence=dict(
                    colors=note,columns='图文检查 A',route='地图检查 B',profile='海拔检查 C')),'1','2')

    def test_rendered_charts(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('安装 Pillow 后复验制图')
        font = Path(os.environ.get('GUIDE_FONT','/System/Library/Fonts/STHeiti Medium.ttc'))
        if not font.is_file():
            self.skipTest('设置 GUIDE_FONT 为中文字体路径后复验制图')
        data = self.mountain()
        data['guide']['chart_font'] = str(font)
        data['transport']['self_drive'] = False  # flight tab plus driving days
        with TemporaryDirectory() as path:
            root = Path(path)
            Image.new('RGB',(800,900),'white').save(root/'terrain.png')
            with self.assertRaisesRegex(ValueError,'底图'):
                charts(data,root,True)
            Image.linear_gradient('L').resize((800,900)).save(root/'terrain.png')
            charts(data,root,True)
            charts(data,root)
            with self.assertRaises(ValueError):
                charts(data,root,True)
            for name in ('profile.png','route.png'):
                file = root/name
                original = file.read_bytes()
                file.write_bytes((root/'terrain.png').read_bytes())
                with self.assertRaisesRegex(ValueError,'重绘不符'):
                    charts(data,root)
                file.write_bytes(original)
            data['days'][0]['high_m']+=100
            with self.assertRaisesRegex(ValueError,'重绘不符'):
                charts(data,root)
            data['guide']['route_map']['offsets'] = {'甲城':[-2000,0]}
            with self.assertRaisesRegex(ValueError,'越界'):
                charts(data,root)

    def test_panorama_and_supplement(self):
        place = self.data['attractions'][0]
        place.update(layout='panorama')
        place['images'].append(dict(place['images'][0],path='detail.jpg'))
        self.assertEqual(inspect(build(self.data),self.data)['images'],5)
        place.pop('layout')
        self.assertEqual(inspect(build(self.data),self.data)['folds'],14)

    def test_no_car_no_hotel(self):
        d = self.data
        d['guide']['profile'] = dict(comparison='无',reason='低地单日步行，无跨日比较')
        d['days'] = d['days'][1:]
        day = d['days'][0]
        day.pop('driving_hours_range')
        day.update(legs=[],movement='30 分钟',connection='步行',group='徒步')
        d['trip']['start_date'] = day['date']
        d.update(alternatives=[],budget=d['budget'][1:])
        d['transport'].update(self_drive=False,tab='铁路与接驳',icon='🚆')
        plan = build(d)
        self.assertEqual(inspect(plan,d)['maps'],0)
        self.assertNotIn('hotels',dump(plan))
        self.assertNotIn('逐段导航记录',dump(plan))

    def test_bad_inputs(self):
        for change in ['cap','gap','hours','search','scheme','check','empty','duplicate']:
            with self.subTest(change=change):
                d = deepcopy(self.data)
                day = d['days'][0]
                if change=='cap': day['hotel']['rates']=[200,500]
                if change=='gap': day['legs'][1]['from']='unknown'
                if change=='hours': day['driving_hours_range']=[1,1]
                if change=='search': day['legs'][0]['url']='https://example.invalid/search?q=x'
                if change=='scheme': d['attractions'][0]['location_url']='javascript:alert(1)'
                if change=='check': d['book']['checks']=[dict(text='x',checked='yes')]
                if change=='empty': day['timeline']=[]
                if change=='duplicate': d['alternatives']*=2
                with self.assertRaises(ValueError):
                    build(d)

    def test_preview_escaping(self):
        self.data['guide']['title']='<script>alert("x")</script>'
        html = render(build(self.data),ASSETS,True)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>alert',html)
        self.assertNotIn('<iframe',html)
        self.assertEqual(html.count('<details>'),13)
        self.assertEqual(html.count('role="tablist"'),3)
        self.assertIn('type="checkbox" checked',html)
        for path in ['../SKILL.md','guide.js','absent.png']:
            with self.assertRaises(ValueError):
                media(ASSETS,path)

    def test_publication(self):
        snap = mock_snapshot(self.plan)
        self.assertEqual(published(self.plan,snap,'unit-test'),[])
        for fault in ['image','width','date','link','col','fold','tick','missing']:
            with self.subTest(fault=fault):
                s = deepcopy(snap)
                nodes = list(walk(s['page']))
                item = lambda kind: next(x for x in nodes if x['type']==kind)
                if fault=='image': item('image')['asset']='https://example.invalid'
                if fault=='width': s['page']['full_width']=False
                if fault=='date': item('text')['text'][-1].pop('date')
                if fault=='link': item('embed')['url']='x'
                if fault=='col': item('table')['children'][0]['cells'].reverse()
                if fault=='fold': item('toggle')['type']='sub_header'
                if fault=='tick': item('to_do')['checked']=False
                if fault=='missing': s['observations'].popitem()
                self.assertTrue(published(self.plan,s,'unit-test'))
        with self.assertRaises(ValueError):
            published(self.plan,snap,'wrong-page')
        snap['attachments']['cover.jpg']='https://example.invalid'
        with self.assertRaises(ValueError):
            published(self.plan,snap,'unit-test')

    def test_raw_readback(self):
        date = spans([['‣',[['d',{'start_date':'2030-05-01','end_date':'2030-05-02'}]]]])
        self.assertEqual(date[0]['end'],'2030-05-02')
        raw = {'t':{'type':'table','content':['r'],'format':dict(table_block_column_order=['a','b'],
              table_block_column_header=True,table_block_column_format={'a':{'width':160},'b':{'width':260}})},
               'r':{'type':'table_row','format':{'block_color':'teal_background'},
                    'properties':{'b':[['B']],'a':[['A',[['b']]]]}}}
        blocks = [{'blockId':'t','blockSubtree':{'block':{k:{'value':v} for k,v in raw.items()}}}]
        table = extract({},blocks)['children'][0]
        self.assertEqual(table['widths'],[160,260])
        self.assertEqual(table['children'][0]['background'],'teal')
        self.assertTrue(table['children'][0]['cells'][0][0]['bold'])
        raw['t']['content'] = ['t']
        with self.assertRaises(ValueError):
            extract({},blocks)

    def test_fixture_with_media(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = json.loads(dump(self.data).replace('example.invalid','example.test'))
            data.pop('fixture_only')
            data['transport'].update(self_drive=False,tab='铁路与接驳',icon='🚆')
            data['trip'].update(delivery='both',notion_target='unit-test')
            for day in data['days']:
                day.pop('driving_hours_range')
                day['movement']='三小时'
            # Synthetic single-pixel file for testing the embed path only.
            pixel = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
            sample_captures(data,root)
            snap = mock_snapshot(build(data))
            for asset in snap['attachments']:
                if not (root/asset).exists():
                    (root/asset).write_bytes(pixel)
            trip = root/'trip.json'
            trip.write_text(dump(data))
            result = root/'local'
            script = [sys.executable,'-B',str(CLI)]
            def code(*args):
                return subprocess.run(script+list(args),capture_output=True).returncode
            self.assertEqual(code('build',trip,result),0)
            self.assertEqual((result/'guide.html').read_text().count('data:image/png;base64,'),9)
            self.assertEqual(code('check',trip,result),1)
            for a in data['attractions']:
                a['images'][0].update(visual_verified=True)
            trip.write_text(dump(data))
            self.assertEqual(code('check',trip,result),0)
            self.assertEqual(code('check',trip,result,'--final'),1)
            for a in data['attractions']:
                a['images'][0].update(display_verified=True)
            trip.write_text(dump(data))
            self.assertEqual(code('check',trip,result,'--final'),0)
            observed = root/'observed.json'
            html = root/'review.json'
            record = read(result/'html-review.template.json')
            snap.update(revision=record['revision'],evidence=dict(colors='sample A',columns='sample B',
                        route='sample C',profile='sample D'))
            observed.write_text(dump(snap))
            self.assertEqual(code('verify',trip,observed,'--target','unit-test'),0)
            gate = ('accept',trip,result,'--snapshot',observed,'--target','unit-test','--html-review',html)
            self.assertEqual(code('accept',trip,result,'--html-review',html),2)
            self.assertEqual(code(*gate[:-2]),2)
            record['evidence'] = snap['evidence']
            html.write_text(dump(record))
            self.assertEqual(code(*gate),1)
            record['observations'] = dict.fromkeys(record['observations'],'pass')
            html.write_text(dump(record))
            result_ok = subprocess.run(script+list(gate),capture_output=True)
            self.assertEqual(result_ok.returncode,0,result_ok.stderr)
            self.assertIs(json.loads(result_ok.stdout)['delivery_ready'],True)
            missing = next(k for k in record['observations'] if '历史完整性' in k)
            record['observations'].pop(missing)
            html.write_text(dump(record))
            self.assertEqual(code(*gate),1)
            record['observations'][missing]='pass'
            html.write_text(dump(record))
            observed.write_text(dump(dict(snap,revision='old')))
            self.assertEqual(code(*gate),2)
            observed.write_text(dump(dict(snap,target='wrong')))
            self.assertEqual(code(*gate),2)
            observed.write_text(dump(dict(snap,observations=dict(snap['observations'],extra='failed'))))
            self.assertEqual(code(*gate),1)
            bad = deepcopy(snap)
            bad['page']['children'][2]['color']='orange'
            observed.write_text(dump(bad))
            self.assertEqual(code(*gate),1)
            snap['observations'].popitem()
            observed.write_text(dump(snap))
            self.assertEqual(code('verify',trip,observed,'--target','unit-test'),1)
            self.assertEqual(code(*gate),1)

    def test_cli(self):
        with TemporaryDirectory() as directory:
            out = Path(directory)/'out'
            def call(code,*args):
                result = subprocess.run([sys.executable,'-B',str(CLI),*args],text=True,capture_output=True)
                self.assertEqual(result.returncode,code,result.stdout+result.stderr)
                return json.loads(result.stdout or result.stderr)
            call(2,'build',EXAMPLE,out)
            call(0,'build',EXAMPLE,out,'--demo')
            call(2,'build',EXAMPLE,out,'--demo')
            call(0,'check',EXAMPLE,out,'--demo')
            call(2,'verify',EXAMPLE,out/'layout.json','--target','unit-test')
            (out/'guide.html').write_text('modified')
            bad = read(out/'layout.json')
            bad['children'].pop()
            (out/'layout.json').write_text(dump(bad))
            self.assertEqual(len(call(1,'check',EXAMPLE,out,'--demo')['errors']),2)
            self.data['budget_total']=100
            path = out/'bad.json'
            path.write_text(dump(self.data))
            call(1,'build',path,out/'bad','--demo')
            self.assertFalse((out/'bad').exists())


if __name__=='__main__':
    unittest.main()
