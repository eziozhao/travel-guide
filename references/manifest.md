# 数据与审计格式

下例仅供独立数据审计。完整攻略使用 [扩展底稿示例](../assets/g318-example.json) 和 [生成与验收](automation.md)，所有最终图片必须提供本地文件。扩展底稿包含 guide 时，数据审计同步执行[海拔三级判断](automation.md#海拔适用性与可选附图)，检查跨日理由、适用日期、数值与依据和景点关联。

需要逐项检查日期、房数、预算和景点配图时，在当前任务工作目录建立 trip.json。脚本仅用 Python 3.9+ 标准库，无网络访问，不上传资料，不解码图片；文件存在不等于画面正确，人工看图和页面检查仍是必须步骤。

```json
{
  "trip": {
    "destination": "示例目的地",
    "start_date": "2027-02-01",
    "end_date": "2027-02-02",
    "travelers": 2,
    "rooms_per_night": 2,
    "currency": "CNY",
    "room_night_cap": 500
  },
  "days": [
    {
      "date": "2027-02-01",
      "route": ["抵达机场", "湖畔观景台"],
      "overnight": "湖边镇",
      "room_count": 2,
      "room_rate_estimate": 350,
      "driving_hours_range": [1, 2]
    },
    {
      "date": "2027-02-02",
      "route": ["湖边镇", "机场返程"],
      "room_count": 0
    }
  ],
  "attractions": [
    {
      "id": "lake-viewpoint",
      "name": "湖畔观景台",
      "role": "main",
      "day_dates": ["2027-02-01"],
      "summary": "湖面和远山，抵达日下午在开放平台短走。",
      "photo_spot": "公共平台南侧，面向湖湾；实际开放情况核实后填写。",
      "images": [
        {
          "path": "photos/lake.jpg",
          "source_url": "https://example.com/original-work",
          "caption": "湖畔观景台实景，拍摄季节据原作填写",
          "credit": "按原作填写摄影师或机构",
          "rights": "按原作填写许可和必要归属，不推断开放授权",
          "visual_verified": false,
          "display_verified": false
        }
      ]
    }
  ],
  "budget": [
    {"name": "住宿", "category": "lodging", "amount": 700, "status": "estimate"},
    {"name": "其余交通餐饮预留", "category": "other", "amount": 800, "status": "estimate"}
  ],
  "budget_total": 1500
}
```

上面是结构示例，网址与图片须替换成真实已核对资料，不直接当作成品。脚本不会为填写了的文字背书。

- role：main主线、optional顺路可选、enroute途经景观、backup改线备选；每类都要配图。酒店／机场等不属于attractions。
- main必须分配实际行程日期。备选可留空day_dates；正文说明触发条件。摄影构图和介绍可先空，在最终检查前补齐。
- 每晚房数不同，用room_count_note说明；通宵交通可填room_count为0并解释，不假装酒店住宿。最后一天不计间夜；若旅程包含那晚，结束日期应延伸至翌日。
- 图片可用path（相对--root，不能越界）或url（稳定HTTP(S)）。source_url为原始作品页。使用本地与在线双份时可同时记录；脚本优先核对本地文件。
- 只有确实看过画面／最终页面加载，才把visual_verified／display_verified设true。没有权限复用或缺少照片时，保持真实状态并解决，不为通过检查造字段。
- 不同景点共用图片会报错；确实适用时写shared_image_note解释范围和图注，不能用它掩盖错误地点。
- budget.amount是全团该项金额；category=lodging的金额应与每天房数×单价相符，status区分estimate／quoted／booked。一个清单使用同一币种；外币先记录汇率日期和换算口径。

运行命令中的技能路径用实际安装位置替换：

```sh
python3 /绝对路径/travel-guide/scripts/audit_trip.py /任务目录/trip.json --root /任务目录/outputs --csv /任务目录/outputs/景点配图核对表.csv
```

起草时未确认字段作为warnings；交付前加--final，将未完成配图核对、必要图源与缺失房价等视作errors。退出码0仅表示已列入底稿的数据检查通过，不保证没有遗漏正文中的景点，也不代表在线事实或版权已核实；必须对照正文逐项补齐景点台账。
