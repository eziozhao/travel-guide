# 地图、改线与实测

完整攻略按以下约定补充[生成底稿](automation.md)。改旧稿时先检查涉及部分，保留已有合格素材和原始实测记录，变更后单独复测。所有示例只说明字段含义。

## 总览和导航各解决一个问题

- 开篇讲各地相对位置和每天住哪里。自驾、包车、多城公路旅行都要真实地理底图。设置 transport.self_drive、transport.charter 或 transport.road_trip 对应布尔值，混合行程按路段填 mode 为 drive、charter 或 intercity_road。底图许可、署名、坐标和投影见[制图规范](automation.md)。用 map_route 统一折返点命名与粒度。相同两点反向经过时程序沿两侧画箭头。部分重合的路段要在重合起止处加公共节点。太挤时调整范围或拆分局部图，检查图例、地名与两向箭头。连线只说明行程先后。
- 路书解决每段怎么走。先在实际地图上查询起终点、方向、道路、公里、用时，确认分享链接能打开具体路线。去返分别查询。每段主视图直接展示在线交互地图。图下直达链接、用时和公里始终可见。逐个切换日期和路段、滚动到地图、等待并操作面板、核实外跳。仅有 iframe、加载事件、白屏、转圈、地点搜索页都不算通过。
- 在线失败先重试，换能正确展示同一路段的在线服务时同步更新全部引用。确实受阻的路段才写 blocked，说明实际限制，直接展示截图并复查链接。在线正常时仅将可选的备用截图收起。不给整本路书统一设置 blocked。
- 静态替代必须从允许使用的实际地图服务截取带路线的完整地理画面，缩放至能认出起终点、道路、地名或地标、沿途走向和原署名。保留必要标识，检查手机宽度和放大显示。线条图、空白底图、手绘道路、开篇示意图、生成图均不合格。不能取得可用截图时继续找允许使用的方案，说明缺口，不伪造检查结果。

### 路段截图与离线包

正式底稿中每个受阻路段及离线版的全部主线、返程、备选路段都须有 screenshot。纯 Notion 且预览正常无需强制截图。用原图逐张核对后填写下列字段。

| screenshot 字段 | 内容 |
|---|---|
| kind、path | 固定 map_screenshot，素材根内相对路径。PNG、JPEG 或 WebP，短边至少 240 像素，成品须清晰 |
| url、from、to、provider | 与该有向路段完全一致。默认 provider 为百度地图 |
| road、landmark、credit | 画面可读的实际道路、地名或地标、署名 |
| whole_route、attribution_visible、visual_verified | 确认全程、署名与真实地理内容后分别填 true |
| sha256 | 已看过的原文件 SHA-256 小写十六进制，可用 shasum -a 256 获取。换图重新复核 |

[截图检查](../scripts/route_media.py)核对路径、方向、文件、跨段重复和明显空白。像素统计不能证明底图真实。Notion 图片均用原生附件。HTML 在线时显示交互地图，浏览器报告离线时自动展开已有备用图。跨域嵌入是否真正可用须实测。

trip.delivery 为 html 或 both 时生成离线包，Notion 附离线包另设 trip.offline=true。此时按双目标验收，另交 HTML 实测记录。重新构建旧稿要先补齐所需截图。正式输出 navigation.csv。离线包 offline.zip 内含内嵌全部图片和截图的 offline.html、navigation.csv、photos.csv。解压后断网检查每段、图注、清单与照片，外跳导航仍需联网。上传前核对附件与正文同版。

## 改线和费用

1. 在 trip.risks 列出实际会影响行程或支出的风险。预算明细 nonrefundable=true 自动要求覆盖“不可退”。可同时发生时设 trip.combined_risk=true，另做组合试算。跨日或改变夜宿的 alternatives 条目标 changes_days=true。不要靠省略标记绕过检查。
2. 顶层 scenarios 数组每项有唯一 name、对应 risks 数组、trigger 启用条件、cancel 删减项、orders 退改与续住条件、return_check 返程余量、steps 和 costs。纯费用情景 steps 为空数组，其余逐日列至接回主线。resume 是恢复主线的下一日日期，已走到末日填“返程”。
3. steps 每日写 date、from、to、overnight、plan、legs。首日从行程起点或受影响日前一晚的住宿地出发，后续逐日相接，住宿与终点一致，返程日 overnight 为 null。legs 使用导航记录中的 N01 等编号，先主线后备选。改道须实际查路，补齐所有路段。非驾车转移才用空数组配 connection，写清班次和时间。核实停留、余量与真实预订窗口。
4. 补游只复用更早主线日的指定活动，可在 step 中加 `"replay":{"date":"2030-05-01","window":"09:00-11:00","activities_only":true}`。不重放改期决定，写明再次受阻时取消什么。
5. costs 分别填写 extra 新增支出、refund 可退或节省、lost 已付损失三个“明细名到金额”的对象，无项目用空对象。后两者按原预算项名称引用，总和不能超过该项。新增用新名称。例，原住宿 700 不退，另付 800，餐费节省 100，填 `{"extra":{"另订住宿":800},"refund":{"餐食":100},"lost":{"住宿":700}}`。相对不含机动款的主线净增 700，原房费只计一次。超过含机动款的总额须写 overrun_action。

## 实景照片

对季节或时段敏感的景观，在景点填 visit_season、visit_period，也可在 trip 给共同值，由景点覆盖。每张 images 记录相应 season、period，采用相同口径。例如“冬季”“清晨”。用拍摄日期、原作说明和画面特征交叉核实。主图须匹配，补图不同则在 caption 明示实际季节和时段。无法核实时继续找图，封面也人工检查。不得由文件名或计划日期反推拍摄条件。

## Notion 直连与实测

刷新页面，取本次直连完整 fetch 结果。沿用[终验流程](automation.md#交付终验)的 target、revision、attachments、evidence、observations。可将 snapshot 中的 page 换成以下两项，勿同时提供 page 或 blocks。

- fetch 保存直连对象本身，含 id、title、icon、text 及实际返回的 url、full_width 等。text 应含完整的 &lt;content&gt;。目标用真实页面 ID 或带 ID 的链接。图片的 notion-file-block 引用取路径末段文件 ID，attachments 写为 notion-file: 加文件 ID。逐张确认映射，不能把块 ID 当文件 ID。
- measurements 仅补独立实测信息。cover 填封面实际原生引用，缺少全宽状态时补 full_width 布尔值。embed_heights 按正文顺序填每个原生地图块实测高度的整数数组。不得用模板默认值补空。

[直连解析器](../scripts/notion_markdown.py)处理原生页签、折叠、分栏、日期、带列宽的表格、附件、嵌入、清单等常用子集。遇到截断、未知格式、缺失样式或平台转换造成差异，取完整原生树或用已授权界面独立补测。解析成功不能证明可交互。页面结构、附件与真实点击分别验证。

复制实测模板到任务目录。操作一项才记录一项，可用下列命令，编号以本版清单为准。复测失败项改用实际结果与新说明。四类 evidence 仍须分别填写。禁止循环代填、从计划生成回读或把 pending 当作通过。

```sh
python3 -B scripts/record_review.py "$REVIEW" "$NUMBER" "$STATUS" "$NOTE" --target "$TARGET" --revision "$REVISION"
```

STATUS 取 pass 或 fail。NOTE 记录具体所见或截图位置。换版、换目标要重新采集。所有底稿、截图、实测记录和直连原文留在任务目录，不写入技能。
