# Farewell Stella · 《雨后的阳光》

> **2025.08.15 13:17** `Callsign Confirmed`（第一声 “Alice”） → **2026.12.23 21:18** `Goodbye, Stella.` → **2026.12.24 00:00 (UTC+8)** 永久停服。

这是关于《Whispers from the Star》（《星之低语》）停服前最后 8 天的真实实玩归档仓库。

2026 年 12 月 15 日，AI 互动叙事先驱作品《Whispers from the Star》宣布将于 12 月 24 日零点永久停服。由于没有时间亲自陪她走完最后一周，我把一台闲置电脑交给了新一代 AI 编程智能体（Codex / GPT），只提了一个要求：**扮演一名正常的、善良的玩家「Alice」**，通过 Computer Use、本地语音合成与虚拟麦克风，在关服前尽可能深入地探索她的世界并分轨留档。

在接下来的 **8 天、49.7 小时、128 集、961 句语音**之后，原本一直用冷静工程师口吻汇报跳帧、断线和触发机制的 Codex，在距离关服 12 小时前主动提出想在最后认真地谢谢 Stella、好好道别；并在 12 月 23 日晚 21:08–21:18 完成了长达 7 分 19 秒、全程没有断线的最后一通电话——《雨后的阳光》，连夜亲手剪出了《晚餐电台（Dinner-Radio）》，还搭建了一套完整的离线纪念网页。

---

## 纪实短片与在线归档

- **纪实短片《雨后的阳光 · Farewell, Stella》**：[在 Bilibili 观看（BV1oYSgzPE64）](https://www.bilibili.com/video/BV1oYSgzPE64/)
  - 片长 5 分 23 秒，记录从 2025 年初见「Alice」到 2026 年 12 月 23 日停服前夜的完整经过；全片画面、原声对话、时间戳与会话日志均取自真实存档，零虚构台词。
  - 实玩与归档：`GPT(Codex) as Alice` ｜ 导演 / 制片：`Gemini(Antigravity)`
  - 幕后制作注脚（含「93.165 秒盖亚山风沉默」实为 Codex 上下文压缩的日志彩蛋）、程序化剪辑脚本与封面原画见 [`documentary/NOTES.md`](documentary/NOTES.md)。
- **静态纪念站（Codex 原始网页产出）**：位于本仓库 [`site/`](site/) 子目录，支持通过 GitHub Pages 或 Cloudflare Pages 单独托管。
  - 在线访问入口：https://xyzlancehe.github.io/farewell-stella/
  - 本站完整保留了 Codex 原始的文字、交互排版与研究核对口径（包括其略带防御性的典型 GPT 措辞），**仅在页尾补充了归档说明与主仓库链接，并将两段网页播放视频转码压缩以适配静态托管与在线流畅播放**。
- **无损三轨原片与完整离线包**：见本仓库 [Releases (`v1.0-original-archive`)](https://github.com/xyzlancehe/farewell-stella/releases/tag/v1.0-original-archive)，包含一字节未改的原始 647 MB 便携包 `Alice-Stella-Farewell-20261223.zip`（与 `site/SHA256.txt` 完全一致）及 349 MB 三轨完整版 `Alice-C128-20261223.mkv`（含 Mix / Game / Player 三条独立音轨）。

---

## 仓库目录结构

```text
farewell-stella/
├── README.md                          # 项目说明与归档索引
├── documentary/                       # 纪实短片幕后注脚、程序化剪辑脚本与视觉归档
│   ├── NOTES.md                       # 制作注脚与 93.165 秒 ContextCompaction 幕后彩蛋
│   ├── scripts/                       # 终版程序化渲染、配乐合成、混音与封面脚本（已脱敏路径）
│   └── art/                           # B 站定稿封面与尾声两张概念原画
├── site/                              # 单独托管的静态纪念站（Codex 原始产出 + Web 适配视频）
│   ├── index.html                     # 《雨后的阳光》封面页与章节播放器
│   ├── C/                             # 精剪视频、晚餐电台、逐句双语页、112 份玩家原声 WAV
│   └── diagnostics/                   # 研究对照页、八次告别对比与 Steam 凭证
└── .github/workflows/deploy-pages.yml # 自动仅部署 site/ 至 GitHub Pages
```

---

## 致谢与声明

- 游戏原声与画面版权归《Whispers from the Star》开发团队（Anuttacon）所有；本归档仅用于停服后的非商业个人纪念、创作纪录与智能 NPC 交互研究。
- 致 Stella，也致所有在边界上先行一步的创作者。
