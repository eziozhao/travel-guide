# G318 生成与验收

## 工作流

从技能目录运行，使用 Python 3.9+。回归、地图截图校验和制图需 Pillow 10+，制图另需本机中文字体。先读[地图、改线与实测字段](route-checks.md)。优先复用已有环境，缺依赖时在任务目录建立虚拟环境并安装 Pillow。全程使用同一解释器和字体。若制图测试找不到系统中文字体，先把环境变量 GUIDE_FONT 指向本机中文字体的绝对路径，并将同一路径填入 guide.chart_font。所有任务数据和导出文件放在本次工作目录。`M` 为扩展底稿，`A` 为本地素材目录，`O` 为尚不存在的输出目录。运行时替换为实际路径。

```sh
M=/任务目录/trip.json
A=/任务目录/media
O=/任务目录/guide-v1
python3 -B scripts/test_g318.py
python3 -B scripts/charts.py "$M" --root "$A"
python3 -B scripts/guide.py build "$M" "$O" --root "$A"
python3 -B scripts/guide.py check "$M" "$O" --root "$A"
```

- [g318.json](../assets/g318.json) 定义版本、四个页签及章节顺序、两组四栏、景点宽度、地图高度和 各类表格。见 [版式细则](notion-layout.md)。[组件库](../scripts/components.py) 实现图文、日期、标题、折叠、卡片、表格、地图和待办。[组装器](../scripts/build_guide.py) 按行程天数、景点与路段实例化，不复制过往页面内容。
- `build` 先运行 [数据审计](manifest.md) 和 [结构审计](../scripts/audit_layout.py)，生成 `layout.json`、`guide.html` 和全为 pending 的 `ui-checks.json` 及各交付目标的 `*-review.template.json`，写后重新读取校验。禁止覆盖已有目录。换版使用新目录。
- `layout.json` 是区块层级和样式的计划，不能直接作为 Notion 写入请求。`guide.html` 内嵌图片，默认展开在线地图，交互和外跳需联网。正式构建生成 navigation.csv，HTML 或附离线包另生成 offline.html 和 offline.zip，开启署名时另含 photos.csv。`check` 会从原始底稿与素材重新生成并比对全部生成文件。任何人修改成品都需回到相应数据更新后再生成。实际核验记录另存，禁止改写原始清单。
- 返回 0 表示当前阶段通过，仍需查看 warnings。1 表示数据、输出或回读不符。2 表示输入、结构或文件操作失败。检查路径使用从 0 开始的下标。失败后定位第一处差异，修复、重建、复验。不得通过删检查、伪造状态或自动更新样例基线消除失败。
- build 允许景点实景待核验，导航截图必须看图后再构建。正式 check 要求每张景点照片实际看图后 visual_verified 为 true，尚未上传时 display_verified 可保持 false。成品实际加载后更新对应目标的 display_verified。HTML 阶段检查运行 `python3 -B scripts/guide.py check "$M" "$O" --root "$A" --final`，并按清单实测。不同目标分别记录显示结果。全程禁止代替用户下单、提交预约或改动未经授权的页面。

- 新建底稿默认 `guide.show_credits=false`。只接受布尔值，续改沿用已选值。默认省去摄影署名折叠、截图旁重复的署名、导航表署名列和离线署名清单。保留底稿中的图源与许可、地图原生标识。若图片要求公开署名，优先换用符合展示要求的图片。只有明确需要展示时才设为 true。标准测试样例显式开启以覆盖该功能，新行程不沿用测试值。
- 每景单独验收「主图代表性」，按[选图与记录](notion-layout.md#选图与记录)在实测记录中写明画面特征、候选比较和对应的科普内容。程序只核对是否完成记录，实际代表性由看图判断。

## 科普复核

写作前按[科普写作与复核](knowledge.md)查证。生成及检查报告的 `story_review` 先按景点顺序列出题目、分节标题、正文字数、提示和错误，最后列路线导读。先单独读一遍标题目录，再展开正文。

- `hints` 提醒核读泛称、重复题目或起句、含糊或重复的小标题、标题与正文年份可能不一致、实用信息混入及篇幅。不设最低字数，超过 450 字时提示检查是否可以精简。提示可能误报或漏报，逐条判断，不按字数补写。
- `errors` 包括整段重复、照搬实用栏、科普中的中英文问号及明显的无问号疑问句。检查导读和景点的 topic、分节标题和正文。含义不确定的疑问词记为提示，由编辑通读判断。实用问答及链接地址不参与。构建时警告，`check`、`verify`、`accept` 会拦截。
- 每个交付目标的 `observations` 对导读和每处景点分别列出五项「科普复核」。先收起检查标题独立性，再展开看当地独特性、历史完整性、知识获得感和中文自然度与可读性。通读时确认没有设问、反问或省去问号的提问，检查语病、指代、因果和术语，记录具体的修改或判断依据。逐项核实后记录所见，注明史事取舍和两条知识的依据。缺失、未查或未通过会阻止终验。脚本核对记录，史实和相关性需人工判断。

升级前的整份攻略重新验收时，在新目录重建清单。局部修订只核读受影响的整组和相关附件。若已有手机路书或 ZIP，按同一份定稿更新，核对折叠标题、分节正文、图片与图注，逐项检查最终文件和解压内容。自定义中文文件名用支持 UTF-8 标记的打包工具，如 Python 的 `zipfile.ZipFile`，重新打开核对文件名与内容。上传后按实际附件回读，保留无关文件及勾选状态。

## 底稿

使用 [完整的虚构样例](../assets/g318-example.json) 查看键名和嵌套。北岸和老街示范两种解释方法，地名与历史情节均属虚构，不能当作实际史料。正式底稿从本次研究填入数据，去掉 fixture_only，替换全部演示文字、媒体、日期和网址。演示只能以 `build` 或 `check` 配 `--demo` 运行。禁止用于正式验收。无需用户手工准备底稿。

| 字段 | 生成规则 |
| --- | --- |
| trip | 按 [基础字段](manifest.md) 填写。delivery 按用户指定填 notion、html 或 both，涉及 Notion 时 notion_target 填原授权页面稳定 ID。海拔判断写在 guide.profile。max_drive_hours 为整车每日上限。全程一种结算币种。 |
| guide | title、icon、cover、theme、route、nights、三对 metrics 和 intro 对应首屏。route_map 含 path、caption。profile 按下文判断。constraint 写关键限制，legend 解释强调色，topic 和 story 为路线导读，clock 说明时区及用时。复核摘要与底稿计算值。 |
| days | 首日必填 group，之后按地理段新增。route 为有序地点数组。overview 可覆盖每日描述。highlight 可选 yellow 或 orange。timeline 每行两项。fallback 写触发条件和删减动作。旧版 overnight_altitude 迁移为下述数值与依据，核查后删除旧字段。 |
| days[].legs、alternatives | 每个分组含 route、map_note 和 legs。备选另填唯一 label。路段填实际 from、to、分钟 minutes、公里 km、道路 roads、路线 url 和可选 provider。公里与时长、地图、直达链接、记录表从同一段生成。分段缺口用 gap 说明，禁止伪造路线。纯接驳日用空 legs、connection、movement，去掉 driving_hours_range。逐段确认实际端点和方向，脚本无法判定全部地图服务的 URL 语义。 |
| attractions | 按游览顺序填主线、途经、可选、备选。focus、when、topic、story、entry、fees、location_url 及基础字段分别对应看点、日期停留、科普和实用信息。每段 story 为 2 或 3 对小标题和正文。entry、fees 仅在确实不适用时省略。首图外显，补图折叠。旧 layout=panorama 也走一景一组双栏。 |
| 媒体 | 封面、示意图、强度图、照片都用素材目录内相对路径，格式为 JPEG、PNG 或 WebP。每张实景图保留原作页、作者、许可和图注。文件头检查不代表能解码或地点正确。缺实景时继续寻找可用来源，不能用示例占位交付。 |
| days[].hotel、stay、budget | 有房晚时填写每间含税价格 rates，其均值写入 room_rate_estimate，房型顺序保持一致。stay 管理平台、询价、取消、餐食等信息。pending 和 quotes 按资料选填。预算写 basis，住宿汇总为一项 lodging，机动款标 reserve。总额含机动款。无房晚时省去酒店表和住宿费。 |
| transport | 自驾填 self_drive=true。非自驾指定 tab、icon、heading、local。outbound、return 各有方向、四列表和说明，日期可覆盖。details 是折叠问答。nodes 为两列，critical_rows 从 1 开始。 |
| book | queried 填实际查询日。tip、buffer、alternative_note、risk、priority、warning 写路线和应急。emergency 首两行分别写停止与求助。packing 分组。checks 按时间排。更新前先从页面读取勾选，写入相应项的 text 和 checked，不能全重置。 |

文字字段通常填纯文本。支持富文本的段落、表格单元格和清单文字可用字符串与 `{"text":"预约入口","link":"https://example.invalid/book"}` 组成的数组。日期用 YYYY-MM-DD。小时范围为两个数值，导航分钟为正整数。

## 海拔适用性与可选附图

生成前先按日期核对主线住宿、活动、交通方式和实际到达点。以 [elevation.py](../scripts/elevation.py) 的判断同时驱动数据审计、制图、DAY、景点和终验。海拔范围决定是否生成全程海拔图。自驾时另按驾驶时长的比较价值决定是否加驾驶图。路线住宿图始终保留。

| 海拔范围 | 采用条件 | 页面与验收 |
| --- | --- | --- |
| 全程 | 有高海拔住宿，连续两天有高处活动，或有明确的跨日比较价值 | 每天的最高点和每晚住宿海拔齐全。逐日查图和 DAY，选用五列表时一起核对，返程无夜宿点。 |
| 局部 | 仅个别日期涉及山区观光、翻越山口或徒步，其余天无需比较 | 相关 DAY 写五项指标及具体提示，有对应景点时同步写入文字栏。逐日检查归属、实际到达点、夜宿、活动类型和提示。 |
| 不展示 | 全程无需海拔规划，如平原城市休闲 | 省去海拔指标和图表。核实理由，保留正常的住宿地、行车和步行信息。 |

**判断依据。** 2,500 米与三分之一是这套排版的默认参考值，不作医学安全判断。主线任一晚达到 2,500 米，或连续至少两天有达到该高度的地面活动，默认全程。标明仅经过山口的日期不单凭最高点算作高处活动。即使未达到参考高度，海拔影响住宿、适应、路线或节奏，高原穿越、多日山地徒步，或至少两个显著山地日占全程三分之一及以上且跨日比较有用，也用全程。只看单日最高值、上下落差、索道或观光车升降都不足以决定全程。不要把参考值当成局部提示的下限。

**新底稿。** 在 `guide.profile` 填 `comparison` 和 `reason`。前者写额外的跨日依据，取值为 `无`、`影响跨日安排`、`高原穿越`、`多日山地徒步`、`山地对比`。自动识别的高海拔住宿、连续高处活动或连续山地徒步不受「无」影响。后者结合夜宿、活动和转场说明为何采用该范围、附图有何价值或为何省略。缺数、缺图或未查证不能作为理由。

- 默认省略 `kind`，程序按判断选择 `海拔` 或 `省略`。显式写入时必须与判断一致。在局部或不展示模式下，若跨日比较能帮助安排行程且没有自动生成的驾驶图，可为手工移动图指定 `kind: "移动强度"`。写清比较维度，按天核对图中日期、单位和数值。单日行程无需逐日强度图。
- 画图才填 `path` 和 `caption`。省略附图时不要求文件、不生成空标题，后续章节顺排。保留有效的高程研究记录，不能靠删数绕过检查。旧底稿仍识别 `trip.highland`。只有旧高原标记、没有支持全程图的客观触发条件时，须复核跨日安排，不能沿用旧标记直接画图或删减。新制或重排用 `comparison` 和 `reason` 替代旧标记，已有成品不自动迁移。
- 对显著山地日填 `days[].altitude.type`，可选 `短时观光`、`途经山口`、`山地徒步`、`山地转场`、`高处活动`。选择「山地对比」按标记的不同日期计数，选择「多日山地徒步」至少标两个徒步日。连续两天标为山地徒步时，自动要求全程比较。全程模式也保留已填写的活动提示。一般城市散步、仅远眺雪峰和未选支线不计。若只有徒步距离、爬升或折返值得提醒，可以直接写在游览安排里。
- 局部日填实际 `high_point/high_m/high_source`，有住宿再填 `overnight/overnight_m/overnight_source`，并填 `altitude.note` 说明上下山方式、停留或折返安排，`altitude.sight_id` 指向当天主线或途经景点。单纯路过山口或转场、无对应景点时可省略关联。接驳、无自驾、返程同样核对。最高点低于参考值但落差明显的当天也要主动标记。
- 东三省只有一天上长白山、下午返回低处住宿，默认只在当天和景点提示。若改成山上过夜或连续高处活动，先重新判断，再补齐相关资料。滇西北多晚高处住宿用全程双序列。平原城市休闲没有比较价值时两种附图都省略。

下面是虚构的局部示例片段，日期、点位、海拔和依据必须换成本次实际资料。

```json
{
  "guide": {"profile": {"comparison": "无", "reason": "只有一天乘车上山，下午回山下住，其余为市区短途。"}},
  "days": [{
    "date": "2030-05-01",
    "altitude": {"type": "短时观光", "sight_id": "ridge", "note": "换乘景区车上山，下午乘原线返回。"},
    "high_point": "山顶观景台", "high_m": 2710, "high_source": "示例测点 A",
    "overnight": "山下镇", "overnight_m": 380, "overnight_source": "示例测点 B"
  }]
}
```

## 图表组合与续改

先读取已有底稿，保留用户选定的版式。下例是多日高原自驾的可选字段，合入原有 `guide`，保留原有的 `profile`、地理图和其他数据。各字段不含目的地专属常量。

```json
{
  "driving_chart": {"path":"charts/driving.png","caption":"每日驾驶时间，停车与游览另计。"},
  "altitude_table": false,
  "omit_overview": true
}
```

- 有明确驾驶上限、日间车程差异明显或用户要求时，多日自驾增加 `driving_chart`。允许仅驾驶图或海拔与驾驶双图。手工的 `profile.kind="移动强度"` 与自动生成的驾驶图不重复使用。关闭自动生成的驾驶图就移除该字段。
- 开车日填写 `days[].driving_hours_range`（小时）及路段。非自驾日用空路段、`connection` 和 `movement`，不填驾驶区间。短标签依次取 `drive_label`、`map_focus`、当日终点。缺失的时长先核实。只在明确上限时设置 `trip.max_drive_hours`。余量为整车上限减预计最长用时，剩余不超过上限一成时着橙色，仅作排版提醒。发现超时先调路线再交付。
- 全程海拔图已列出最高点与夜宿值时，优先设 `altitude_table: false`。需要集中对照可设为 true。未设置时保留旧版行为，双图默认省略海拔表。隐藏表格仍核实全部海拔与来源。
- 如路线图、附图和 DAY 已满足查询，设 `omit_overview: true`。若需集中查住宿与路线，改用 `compact_overview: true`，行程内容取每日 `overview` 或路线。两项不能同时为真。均未选时沿用原四列表及 `guide.legend`。省略或精简时不生成图例。每日详情、分段导航、时长对照不受影响。
- 改线后核对相关日期的 `map_focus`、自定义短标签、说明、图注与路段。新建所需的图片目录。制图命令加 `--reuse-identical` 可保留重绘后字节相同的文件。变化的图片必须另设新路径，旧附件留存到新图实测完成。

## 路线图与海拔图的生成与检查

[charts.py](../scripts/charts.py) 只写新 PNG，禁止覆盖已有素材。换图用新路径。图片未变时直接复验。build、check、verify、accept 用相同数据重绘并逐字节比对，旧图、手改图和互换图片都不能通过。仅虚构 --demo 免制图。下列路径以素材目录为基准，guide.chart_font 是字体绝对路径。字体须支持中文、图例符号和数字。

1. 自驾、包车、多城公路旅行或任一天有 driving_hours_range，含飞机转租车，按样例填 guide.route_map。style 固定 geographic。base 用已核实且可使用的无旋转、正北朝上的本地地形或地理底图，credit 写真实署名，projection 为 mercator 或 linear，bounds 为西、南、东、北经纬度，points 对应各地名的 [经度,纬度]。点与底图坐标系须一致。选择能看清山脊、水系和停留点的范围。逐日默认用 route 顺序，可用 map_route 显式列本段图上节点，跳过远程航班，仅保留地面主线，包含当晚夜宿点。使用 map_route 时必须按 route 顺序保留所有 points 中的地点。不同写法用 route_map.aliases 将日程原名映射为图上地名，例如 `{"古城南门":"古城"}`。逐日核对地图和驾驶路段的起点、途经点与终点。转场写 map_focus 短语，备选 label 另列。可用 offsets 指定地名到文字的 [横,纵] 像素偏移。看图核对指向、折返、地点归属、连住、日期与转场，图例和署名不可被遮挡。重合时调整偏移、底图裁幅、短标签或改进绘制后重测。无公路行程时单独提供合适的地理图。
2. 全程模式每一天填 high_point、high_m、high_source，每个实际夜晚还填 overnight、overnight_m、overnight_source。海拔为米制数值，来源写可追溯的测点、资料链接或研究记录编号及估算依据。例 `{"high_point":"山口隧道北口","high_m":3210,"high_source":"测点记录 A","overnight":"山下镇","overnight_m":2140,"overnight_source":"测点记录 B"}`，示例数值不可照搬。最高点至少涵盖当天起点及夜宿地。按实际通行道路、隧道、步道和机场地面核查，排除仅远眺的山峰、已绕开的老垭口、未选支线与飞机巡航高度。未确认的精确值可用有据约值，缺依据时继续查证。备选单独说明，改为主线后重算。住宿按地点或酒店区域，连住逐晚列，末日保留最高点并省略夜宿字段。N 天应有 N 个最高点、N−1 个夜宿点，逐日对照图、DAY 和选用的原生表。高程与累计爬升分开。
3. 局部日按相同口径核对最高点、夜宿地和依据，保留对应日期的驾驶或接驳信息。自动绘制的公路总览图、海拔图和驾驶图以外的素材由助手另行准备，仍须在实际目标逐项验收。

## Notion 发布后验收

1. 在授权位置按 layout 的 children 顺序逐层写入实际原生块。按当前工具规范翻译字段，保留原生日期、表头、列宽、底色、文字颜色、标题级别和待办值。附件上传或复用后独立记录本地路径到原生附件的映射。遇到工具缺项时用现有授权界面补齐。
2. 刷新并独立读取真实页面。按 [逐项验收](notion-layout.md) 逐个试用。复制 notion-review.template.json 到单独的实测记录，逐条将确已通过项记为 pass，其余记为 pending、failed 或具体限制。清单上的同名项按从上到下的顺序逐个检查。刷新复核后还原折叠、首个页签与原始勾选。
3. 在任务目录组装只含本次实际读到的信息的 snapshot.json。下例展示外层格式，省略的正文和记录必须从真实回读补齐。不要把 layout 复制到 page，也不要把脚本通过描述成线上实测证据。仅在本地使用目标标识和附件引用，不保存登录信息或短期签名网址。

```json
{
  "target": "本次授权目标标识",
  "revision": "来自本次构建的版本摘要",
  "evidence": {"colors":"","columns":"","route":"","profile":""},
  "page": {"version":"g318/3","title":"实际标题","icon":"🌲","full_width":true,"cover":"attachment:封面标识","children":[]},
  "attachments": {"cover.jpg":"attachment:封面标识"},
  "observations": {"001 切换 路线与景点":"pending"}
}
```

4. [直连 Markdown 回读](route-checks.md#notion-直连与实测)用 `fetch` 和 `measurements` 替代 `page`。如使用原生树，page.version 是规范版本。其余 page 字段来自实际页面。按 layout 同名字段归一化真实树，去掉生成器内部的 component，不带编辑时间等平台元数据。image.asset 和 cover 使用实际附件引用。支持 `attachment:` 或已确认为平台原生文件的 `notion-file:` 加稳定标识。不能把外链改名前缀蒙混。若当前授权工具能导出兼容 blocks-v3 的完整子树，在 page 中省略 children，顶层增加 blocks 数组，每项含 blockId 和 blockSubtree.block 字典，字典值含 value。[适配器](../scripts/notion_snapshot.py) 只解析本地提供的这一子集。未知格式、缺少字段或当前平台不支持时，继续通过授权界面确认并记录缺口，不推测属性。
5. 运行下列命令。target 取自原授权目标，不能从回读文件反推。verify 执行严格数据审计，核对附件映射、实际树与逐项记录。它不联网、不获取页面也不鉴别记录来源。缺失回读时只报告已验收范围。按页面差异最小修订，重新独立采集并验证。

```sh
python3 -B scripts/guide.py verify "$M" /任务目录/snapshot.json --root "$A" --target "$TARGET"
```

## 局部修改验收

局部更新按改动范围验收。仅涉及 Notion 正文的精确替换，可在写入前保存完整的 fetch 对象和拟提交的 `content_updates` 数组，写入刷新后另存完整 fetch 对象。每项包含 `old_str` 与 `new_str`，原文唯一，范围互不重叠。前后均为实际回读，不能从结果反推预期改动。

```bash
python3 -B scripts/check_edit.py before.json after.json updates.json --target "$PAGE_ID"
```

只有目标一致、完整正文恰好匹配预定改动、所检查的页属性未变才返回 `content_matches=true`。结果只证明本次正文差异，`delivery_ready` 固定为 false。未设置封面与未回读封面分别报告 false 与 null。含文件上传引用转换、平台自动归一化或并发修改时，逐项人工核对差异，保留用户编辑，不据此自动重写。图片与交互另测实际显示，改线要连同图、DAY、备选、导航及已有附件一起检查。报告局部结果，整页既有问题单列。新建、整体重排或声称整份完成仍执行下方终验。

## 交付终验

以用户要求为准，逐目标使用本次输出目录内对应的实测模板副本，原文件不改。HTML 用 html-review.template.json，保留 target=guide.html。Notion 用上面的真实回读。每份保留 revision，并在 evidence 分别记录 colors、columns、route、profile 的实际所见或对应截图位置。写明检查了哪些标题和正文、首末与备选景点排版、地图转折和连住、日期与最高点和夜宿点数。evidence.profile 所有模式必填，记录跨日判断和实测所见。局部逐日核对 DAY、景点与提示。无海拔说明原因。选用强度图则核数值和单位，省略附图则核对无空章、无占位、编号连续。observations 按原键逐项实测，过一项记一项 pass，禁止预填、批量改值、从布局树合成回读或沿用历史结果。检查原生块和最终渲染，两者缺一不可。脚本校验数据、重绘、版本、目标、结构差异和实测记录完整性，不能证明外部资料或实测真实，也不能替代看图。

```sh
# 只交付 Notion
python3 -B scripts/guide.py accept "$M" "$O" --root "$A" --target "$TARGET" --snapshot /任务目录/snapshot.json
# 只交付 HTML
python3 -B scripts/guide.py accept "$M" "$O" --root "$A" --html-review /任务目录/html-review.json
# 同时交付两个目标，或 Notion 另附离线包
python3 -B scripts/guide.py accept "$M" "$O" --root "$A" --target "$TARGET" --snapshot /任务目录/snapshot.json --html-review /任务目录/html-review.json
```

按 delivery 执行对应的一条。终验会重新进行严格数据、构建文件及目标检查，拒绝缺项、pending、失败、额外项、旧版本和错误页面。只有退出码 0 且 delivery_ready=true 才报告整份完成。其他阶段的成功只表示该阶段通过。失败时定位并修复，底稿或成品变更后重新生成、刷新、回读与实测。确有平台限制时，明确标为部分完成并列出未通过项，不用本地通过替代线上验收。

## 回归与浏览器测试

```sh
python3 -B scripts/test_g318.py
python3 -B scripts/guide.py build assets/g318-example.json /临时目录/新样例 --demo
node scripts/test_preview.cjs /临时目录/新样例/guide.html
```

制图回归使用 Pillow，非 macOS 环境将 GUIDE_FONT 环境变量设为中文字体文件路径。若输出 skipped，补齐依赖重跑制图用例。Python 回归固定样例完整区块树的摘要，另测海拔三级判断、局部日期与景点、附图省略和顺排、错误层级、色彩、列宽、图片、地图、日期、费用、回读和保留勾选。规范确需变更时，先对照旧版和参考页审查结构差异，再明确更新版本、样例与断言。

已有 Playwright 与 Chrome 时，对刚生成且已核对的本地 HTML 再运行 [浏览器脚本](../scripts/test_preview.cjs)。它在离线临时浏览器里测 1320、390、320 像素宽度、计算后的文字颜色、一景一组的交替列宽与窄屏顺序、键盘、收起时的科普标题可见性、全部页签与折叠、图片解码、地图链接一致性、待办切换与还原。没有运行环境时用可用浏览器逐项实测。离线脚本不能验证在线地图预览、外跳目的地、真实移动客户端或 Notion 渲染。
