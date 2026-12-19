# 《ATRI》· REDMI Watch 5

作者 xuanyide。原版移植、资源转换与构建工具由 OpenAI Codex 实现，**0.2.1 高画质正式版**由 Antigravity 升级完成。维护者已于 2026 年 12 月 19 日确认通过并发布。

[下载 REDMI Watch 5 0.2.1](https://github.com/xuanyide01/atri-rw5/releases/tag/v0.2.1) · [安装说明](docs/INSTALL.md) · [小米手环 8 Pro 版](https://github.com/xuanyide01/atri-rw5/releases/tag/band8pro-v0.1.3)

---

## 画面预览（0.2.1 正式版）

### 标题界面（随通关进度解锁，切换零位移）

| 初始状态（无亚托莉，`title_base.png`） | 全通关后（`allClear` 解锁亚托莉与 `TRUE END`，`title_base2.png`） |
| :---: | :---: |
| ![初始标题界面](docs/screen-title.png) | ![全通关标题界面](docs/screen-title-clear.png) |

### 阅读界面与二级菜单

| 单人立绘与禁则换行（无黑条 / 无章节字样） | 双人立绘（全 7 角色恢复，上半身自然裁剪） |
| :---: | :---: |
| ![单人立绘阅读界面](docs/screen-portrait-long.png) | ![双人立绘阅读界面](docs/screen-portrait.png) |

| `EXTRA` 二级菜单 | 系统设置（声音 / 字号 / 显示与自动速度） |
| :---: | :---: |
| ![EXTRA 二级菜单](docs/screen-extra.png) | ![系统设置界面](docs/screen-config.png) |

| CG 鉴赏（31 组 / 71 张差分） | OP 动画（432×243@5fps，无跳过提示字样） | 存档删除确认（沿用 0.1.9） |
| :---: | :---: | :---: |
| ![CG 鉴赏界面](docs/screen-cg.png) | ![OP 动画界面](docs/screen-op.png) | ![存档删除确认](docs/delete-confirmation.png) |

### 与 0.1.9 轻量版画质对照

![CG 画质对照：0.1.9 vs 0.2.1](docs/compare-cg.png)

![立绘对照：0.1.9 vs 0.2.1 全 7 角色](docs/compare-portrait.png)

---

## 0.2.1 正式版更新内容

- **标题界面重制与双状态还原**：初始无亚托莉（`title_base.png`），全通关 `allClear` 后解锁亚托莉（`title_base2.png`），裁切对齐消除切换位移（实测 `(dx=0, dy=0)`）；顶部采用 `432×243` JPEG `4:4:4 q=96` 锐化与 `224×98` 高清 Logo，`TRUE END` 与其余 4 枚按键统一 `28px` 字高 / `45px` 行距。
- **高清 CG、全 7 角色立绘与 10 张中文化道具图**：背景/CG 提升至 `432×243 JPEG q=80`（405 张，去 `waku`，补齐 `imagenamemap.txt` 中 10 张 `_cn` 日历/道具/亚托莉日记图）；恢复全 7 角色 773 组立绘（751 PNG，零表情删减）：亚托莉保持 `310px` 192 色，其余 6 角色压至 `200px` 128 色（显示仍按 `310px` 顶部对齐不浮空）。
- **无黑条无缝舞台与立绘防闪烁**：上方 CG 调整为 `432×243` 直接衔接屏幕顶部与下方 `432×271` 浅海蓝圆角对话框（彻底去除上下黑条）；快应用新增 3 层双缓冲背景立绘层（`prevBody*`，同位同宽表情切换等待新图 `oncomplete` 后清除），预览端启用持久 DOM、`decode()` 就绪后同帧原子替换、前瞻 5 帧预加载与不可变缓存。
- **标题曲与高清同步 OP 动画**：加入 `BGM20.ogg`（《親愛なるあの日々へ》，32 kbps Opus），仅在 `TITLE` / `TITLE_SUB`（含 `EXTRA`、`系统设置`、鉴赏及标题进读取界面）播放，进入阅读即静音；加入 `OP_cn.wmv`（`432×243 @ 5fps` 464 帧 `q=52` + 32 kbps Opus），去除底部“点击跳过 OP”提示并支持全屏点击跳过；在 `b103:*start` 点击“下一章 ›”会停在 OP 动画等待单独点击跳过后进入 `b111:*start`。
- **`EXTRA` 拆分与系统设置**：标题 `EXTRA` 进入独立二级菜单，包含 `CG 鉴赏`、`OP 动画`、`系统设置` 与 `返回标题`。`系统设置` 可开关 **标题与 OP 声音**、调节 **字号（标准/大）**、**显示速度（即时/逐字）** 与 **自动速度（慢速/标准/快速）**，持久化至 `atri_rw5_settings_v1`。
- **阅读体验优化与修复**：去除文本框右上角章节字样；隐藏滚动条支持直接拖拽滑动且不误触翻页；移植中文禁则逐行预排版（不拆英文/数字词，处理引号首尾归属）；修复 Vela 快应用逐字模式因 `tid="id"` 固定导致仅显示首字的问题。
- **完全兼容 0.1.9 覆盖升级**：沿用包名 `com.codex.atri.rw5`、同一签名证书、存档 `format:1` 与 30 栏位键，保留 0.1.7 放开“捡起鞋子”、0.1.6 三档自动播放与 0.1.9 长按删除存档。

| 项 | 0.1.9 轻量版 | 0.2.1 正式版 |
| --- | --- | --- |
| 包体 / ZIP 条目 | `9,715,617 B` / `1,116` | **`24,757,953 B` / `1,917`**（≤ 25 MB / ≤ 4,100） |
| 证书 SHA-256 | `4e8e1ee2...bdc4585` | 同证书 |
| 安装包 SHA-256 | `a8859a3a...910a1216` | **`9b71c62a7827cae278a1f08f8478feda2c1357fa7790ab38422ea65568b473f9`** |
| 背景 / CG | `320×180 q=70` | **`432×243 q=80`**（405 张，10 张 `_cn` 道具图已中文化） |
| 角色立绘 | 仅亚托莉（216px） | **全 7 角色 773 组（751 PNG）** |
| 标题曲 / OP | 无 | **`BGM20` + `OP_cn`（432×243@5fps）** |
| 剧情 / 选项 / 存档 | 83 节点 / 12,172 条 / 30 栏位 | **完全不变** |

---

## 构建与验证

预转换资源位于 `src/`。构建需要 Node.js 和 npm，编译器版本为 `aiot-toolkit 1.1.0`。

```sh
npm ci --prefix tools/compat-toolkit --ignore-scripts
node --test tests/*.test.cjs
node tools/test-story-engine.cjs
node tools/test-auto-reader.cjs
node tools/test-title-ui.cjs
node tools/build.cjs
python tools/audit-package.py
node tools/preview-server.cjs
```

正式发布包沿用原有 R1 兼容封装与双签名。包体校验与自动化测试结果见 [VALIDATION.json](reports/VALIDATION.json)（`automatedAuditPhysicalDeviceTested: false`）。

## 原作与致谢

原作 [《ATRI -My Dear Moments-》官网](https://atri-mdm.com/)。感谢 [@liuyuze61 的移植](https://github.com/liuyuze61/ATRI-miband)、[《ATRI》1.5.1 分享](https://api.bandbbs.cn/wftools/bandbbs.html?code=A&state=1820673)、[《星空列车与白的旅行》1.0.0 分享](https://api.bandbbs.cn/wftools/bandbbs.html?code=A&state=1841662)及 [表盘自定义工具相关团队](https://www.bandbbs.cn/)。

自编代码采用 [MIT](LICENSE)。原作剧情、美术、音频、标志及截图归原权利人，字体和第三方工具见 [授权说明](licenses/THIRD_PARTY_NOTICES.md)。

问题反馈请使用[仓库 Issues](https://github.com/xuanyide01/atri-rw5/issues)。联系邮箱沿用仓库原有的公开地址 [shining237841@gmail.com](mailto:shining237841@gmail.com)。
