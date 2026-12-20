"""Synthetic fixtures for route fallback, rebooking, image context and readback."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from audit_layout import inspect, walk, published, ui_items
from build_guide import build
from charts import needs_map, route_lanes, validate
from components import ASSETS, SPEC
from contingencies import review, photo_context
from notion_markdown import parse, extract_fetch
from offline_pack import exports, archive
from record_review import record
from route_media import legs, check_maps


def sample_captures(data,root):
    # Deliberately synthetic gradients exercise packing only. Never use as maps.
    for i,leg in enumerate(legs(data)):
        path = root/f'synthetic{i}.png'
        im = Image.linear_gradient('L').resize((400,300)).convert('RGB')
        im.putpixel((100,100),(i,0,0))
        im.save(path)
        leg['screenshot'] = dict(kind='map_screenshot',path=path.name,provider=leg.get('provider','百度地图'),
            credit='测试数据',road='模拟道路',landmark='模拟地名',whole_route=True,attribution_visible=True,
            visual_verified=True,sha256=sha256(path.read_bytes()).hexdigest(),
            **{k:leg[k] for k in ('from','to','url')})


class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ASSETS/'g318-example.json').read_text(encoding='utf-8'))

    def test_charter_and_return(self):
        d = self.d
        d['transport'].update(self_drive=False,tab='铁路')
        for day in d['days']:
            day.pop('driving_hours_range')
        self.assertFalse(needs_map(d))
        for hint in (dict(charter=True),dict(road_trip=True),dict(tab='包车与接驳')):
            test = dict(d,transport={**d['transport'],**hint})
            self.assertTrue(needs_map(test))
        d['transport']['charter'] = True
        d['guide']['route_map']['style'] = 'cards'
        with self.assertRaisesRegex(ValueError,'地理图'):
            validate(d)
        a,b = (0,0),(180,0)
        out,back = route_lanes([a,a,b,a,b])
        self.assertEqual((out[0][0][1],back[0][0][1]),(10,-10))
        self.assertTrue(out[1] and back[1] and out[2] and back[2])
        with self.assertRaises(ValueError):
            route_lanes([a,(5,5),a])

    def test_online_first(self):
        d = self.d
        d['trip'].update(delivery='notion',notion_target='synthetic')
        with TemporaryDirectory() as t:
            check_maps(d,t)
            self.assertEqual(sum(n['type']=='embed' for n in walk(build(d))),4)
            d['trip']['offline'] = True
            with self.assertRaisesRegex(ValueError,'截图'):
                check_maps(d,t)
            d['trip']['offline'] = False
            first = next(legs(d))
            first['blocked'] = '已复测，无法显示路线'
            with self.assertRaisesRegex(ValueError,'截图'):
                check_maps(d,t)
            sample_captures(d,Path(t))
            check_maps(d,t)
            plan = build(d)
            inspect(plan,d)
            self.assertEqual(sum(n['type']=='embed' for n in walk(plan)),3)
            self.assertEqual(sum(n.get('component')=='map_backup' for n in walk(plan)),3)

    def test_bad_capture(self):
        d = self.d
        with TemporaryDirectory() as t:
            root = Path(t)
            sample_captures(d,root)
            shot = next(legs(d))['screenshot']
            good = shot.copy()
            for field,bad in [('from','反向'),('sha256','old'),('whole_route',False),
                              ('visual_verified',False),('attribution_visible',False),('kind','line')]:
                shot[field] = bad
                with self.assertRaises(ValueError):
                    check_maps(d,root)
                shot.update(good)
            file = root/shot['path']
            Image.new('RGB',(600,400),'white').save(file)
            shot['sha256'] = sha256(file.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError,'空白'):
                check_maps(d,root)

    def test_credit_visibility(self):
        d = self.d
        d['guide'].pop('show_credits',None)
        with TemporaryDirectory() as t:
            root = Path(t)
            sample_captures(d,root)
            next(legs(d))['blocked'] = '测试拦截'
            images = deepcopy(d['attractions'])
            for value in (None, True, False):
                if value is not None:
                    d['guide']['show_credits'] = value
                plan = build(d)
                inspect(plan,d)
                for asset in [plan['cover']]+[n['asset'] for n in walk(plan) if n['type']=='image']:
                    if not (root/asset).exists():
                        Image.new('RGB',(10,10)).save(root/asset)
                files = exports(d,plan,root)
                enabled = bool(value)
                self.assertEqual('photos.csv' in files,enabled)
                self.assertEqual('地图署名' in files['navigation.csv'],enabled)
                self.assertEqual('测试数据' in files['navigation.csv'],enabled)
                self.assertEqual(files['offline.html'].count('实景摄影与署名'),int(enabled))
                self.assertEqual('测试数据' in files['offline.html'],enabled)
                self.assertEqual(d['attractions'],images)
                other = deepcopy(d)
                other['guide']['show_credits'] = not enabled
                with self.assertRaisesRegex(ValueError,'署名'):
                    inspect(plan,other)
            d['guide']['show_credits'] = 'false'
            with self.assertRaisesRegex(ValueError,'布尔值'):
                build(d)

    def test_archive(self):
        d = self.d
        with TemporaryDirectory() as t:
            root = Path(t)
            sample_captures(d,root)
            next(legs(d))['blocked'] = '测试拦截'
            plan = build(d)
            for asset in [plan['cover']]+[n['asset'] for n in walk(plan) if n['type']=='image']:
                if not (root/asset).exists():
                    Image.new('RGB',(10,10)).save(root/asset)
            files = exports(d,plan,root)
            self.assertNotIn('<iframe',files['offline.html'])
            self.assertEqual(files['offline.html'].count('<figure class="route-capture">'),4)
            self.assertIn('N04',files['navigation.csv'])
            archive(root,files,True)
            files['photos.csv'] += 'stale'
            with self.assertRaises(ValueError):
                archive(root,files,False)

    def scenario(self):
        d = self.d
        d['trip'].update(risks=['封路'],combined_risk=True)
        d['budget'][0]['nonrefundable'] = True
        d['alternatives'][0]['changes_days'] = True
        case = dict(name='改住老街',risks=['封路','不可退'],trigger='道路关闭',cancel='取消乙镇',
                    orders='原房不退',return_check='赶得上返程',resume='返程',
                    costs=dict(extra={'新房':800},refund={'餐食':100},lost={'住宿':700}),
                    overrun_action='取消购物',steps=[
                    {'date':d['days'][0]['date'],'from':'甲城','to':'老街','overnight':'老街',
                     'plan':'步行','legs':['N04']},
                    {'date':d['days'][1]['date'],'from':'老街','to':'甲城','overnight':None,
                     'plan':'早班车','legs':[],'connection':'城际列车'}])
        separate = deepcopy(case)
        separate.update(name='仅封路',risks=['封路'],costs=dict(extra={'新房':800},refund={'住宿':700},lost={}))
        fee = deepcopy(case)
        fee.update(name='仅不可退',risks=['不可退'],steps=[],costs=dict(extra={},refund={},lost={'住宿':700}))
        d['scenarios'] = [case,separate,fee]
        return case

    def test_resume_and_cost(self):
        case = self.scenario()
        cost = review(self.d)[0][2]
        self.assertEqual(cost['total'],cost['base']+700)
        plan = build(self.d)
        inspect(plan,self.d)
        self.assertIn('费用试算 · 改住老街',str(plan))
        case['steps'].pop()
        with self.assertRaisesRegex(ValueError,'接回'):
            review(self.d)

    def test_broken_alternative(self):
        case = self.scenario()
        case['steps'][1]['from'] = '乙镇'
        with self.assertRaisesRegex(ValueError,'断点'):
            review(self.d)
        case['steps'][1]['from'] = '老街'
        case['steps'][0]['legs'] = ['N01']
        with self.assertRaisesRegex(ValueError,'路段'):
            review(self.d)
        case['steps'][0]['legs'] = ['N04']
        case['costs']['refund']['住宿'] = 50
        with self.assertRaisesRegex(ValueError,'损失'):
            review(self.d)

    def test_risk_and_replay(self):
        case = self.scenario()
        step = case['steps'][1]
        step['replay'] = dict(date=case['steps'][0]['date'],window='09:00-11:00',activities_only=True)
        review(self.d)
        step['replay']['date'] = step['date']
        with self.assertRaisesRegex(ValueError,'更早'):
            review(self.d)
        step.pop('replay')
        case['risks'].remove('不可退')
        with self.assertRaisesRegex(ValueError,'组合试算'):
            review(self.d)
        self.d['scenarios'].pop()
        with self.assertRaisesRegex(ValueError,'风险项'):
            review(self.d)

    def test_season_and_period(self):
        d = self.d
        d['trip'].update(visit_season='冬季',visit_period='清晨')
        for a in d['attractions']:
            a['images'][0].update(season='冬季',period='清晨')
        photo_context(d)
        pics = d['attractions'][0]['images']
        pics[0]['period'] = '夜晚'
        with self.assertRaisesRegex(ValueError,'主图'):
            photo_context(d)
        pics[0]['period'] = '清晨'
        pics.append(dict(pics[0],season='夏季'))
        with self.assertRaisesRegex(ValueError,'补图'):
            photo_context(d)
        pics[1]['caption'] = '夏季对照'
        photo_context(d)

    def test_fetch(self):
        data = """<content>
<tabs>
<tab icon="🧭">
行程
<toggle heading="h3">
<b>首日</b>　<date start="2030-01-01" />
<table header-row="true">
<colgroup><col width="120" /></colgroup>
<tr color="green_bg"><td>日期</td></tr>
</table>
<image source="notion-file-block://abc/def?name=1">山</image>
<embed source="https://example.invalid/a?x=1&amp;y=2">道路</embed>
- [x] [导航](https://example.invalid)
</toggle>
</tab>
</tabs>
</content>"""
        tree = parse(data,[321])
        toggle = tree[0]['children'][0]['children'][0]
        self.assertEqual(toggle['type'],'sub_sub_header')
        self.assertEqual(toggle['text'][2]['date'],'2030-01-01')
        table,pic,frame,check = toggle['children']
        self.assertEqual(table['children'][0]['background'],'teal')
        self.assertEqual((pic['asset'],frame['height'],check['checked']),('notion-file:def',321,True))
        with self.assertRaises(ValueError):
            parse(data,[])
        with self.assertRaises(ValueError):
            parse(data.replace('<tabs>','<unknown />\n<tabs>'),[321])

    def test_direct_evidence(self):
        key = 'a'*32
        page = dict(version=SPEC['version'],title='测试',icon='A',cover='cover.png',full_width=True,
                    children=[dict(type='text',text=[dict(text='测试')])])
        fetch = dict(id=key,icon={'emoji':'A'},full_width=True,title='测试',text='<content>测试</content>')
        with self.assertRaises(ValueError):
            extract_fetch(fetch,{},'b'*32)
        with self.assertRaises(ValueError):
            extract_fetch(fetch,{},key)
        snap = dict(fetch=fetch,measurements=dict(cover='notion-file:abc'),revision='r',target=key,
                    attachments={'cover.png':'notion-file:abc'},observations={})
        self.assertTrue(all('尚未实测' in x for x in published(page,snap,key)))
        snap['observations'] = dict.fromkeys(ui_items(page),'pending')
        with self.assertRaises(ValueError):
            record(snap,key,'old',1,'pass','旧版本不能录入')
        record(snap,key,'r',1,'pass','实测示例第一项')
        self.assertEqual(len(published(page,snap,key)),len(ui_items(page))-1)
        fetch['text'] = '<content>不同</content>'
        self.assertTrue(any('page.children' in x for x in published(page,snap,key)))
