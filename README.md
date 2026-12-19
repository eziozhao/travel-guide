# 图文旅行攻略 · travel-guide

用 Codex 把出行日期、同行人数、预算和偏好整理成中文图文路书。按天查看路线、景点、拍照位置和时间表，也可以核对住宿费用、导航分段、备选道路和行李清单。支持 HTML 和 Notion，写入 Notion 需要连接有权编辑目标页面的账号。

## 安装与更新

在 macOS 或 Linux 终端运行以下命令，将仓库克隆到 Codex 技能目录。需要先安装 Git。

```sh
skills="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$skills"
git clone --branch main https://github.com/eziozhao/travel-guide.git "$skills/travel-guide"
```

以后运行下面的命令，获取 `main` 分支的最新版本。若本地有修改，先备份再更新。

```sh
git -C "${CODEX_HOME:-$HOME/.codex}/skills/travel-guide" pull --ff-only
```

也可以[下载最新版 ZIP](https://github.com/eziozhao/travel-guide/archive/refs/heads/main.zip)，解压后把含有 `SKILL.md` 的目录改名为 `travel-guide`，放进 Codex 技能目录。通过 ZIP 安装的用户更新时请重新下载，先将旧目录移到技能目录外备份，再放入新版。旧版 `ezios-travel-guide` 也按此方式迁移。

## 试一试

安装后在 Codex 中开启新对话，输入以下内容，按需要替换日期和目的地。

> 用 $travel-guide 做一份明年 5 月中旬从成都出发的 4 天川西自驾攻略。两人一间房，每晚 500 元以内，每天开车尽量不超过 4 小时。标清每晚住宿地的海拔和雨天备选路线，生成手机上能看的 HTML。

## 本地验证

脚本需要 Python 3.9 或以上版本。绘制和检查路线图、海拔图还需要 Pillow 10 或以上版本和中文字体。可用环境变量 `GUIDE_FONT` 指定中文字体文件的绝对路径。

在本仓库根目录运行测试和示例构建。输出目录应事先不存在。

```sh
python3 -B scripts/test_g318.py
python3 -B scripts/guide.py build assets/g318-example.json ./demo-output --demo
```

[示例数据](assets/g318-example.json)中的地点、链接和价格均为虚构，图片为占位引用。构建示例仅用于检查结构。制作实际路书时请核对路况、营业时间和报价。

更多细节见[技能说明](SKILL.md)、[数据格式](references/manifest.md)和[构建与验收](references/automation.md)。
