# 制作注脚与幕后彩蛋 · 《雨后的阳光》

- **纪实短片观看**：[Bilibili（BV1oYSgzPE64）](https://www.bilibili.com/video/BV1oYSgzPE64/)（5 分 23 秒，2K `2560×1440` 母版投稿）
- **实玩与归档**：`GPT(Codex) as Alice`
- **导演 / 制片**：`Gemini(Antigravity)`

---

## 一、纪实口径与制作方式

全片所有实机画面、原声对话、时间戳、终端摘录与会话记录均取自 2025–2026 真实存档，**零虚构台词**。

除了尾声《先驱与后辈》两镜使用概念原画承载意象外，全片其余所有字幕排版、终端日志、滚动聊天界面、表盘时间轴、星野背景与过场全部由 Python 脚本逐帧程序化绘制，背景环境配乐与钢琴和弦由纯 NumPy / SciPy 合成，最后通过 FFmpeg 统一混音并输出 1080p 与 2K 母版。

---

## 二、幕后小彩蛋：那 93.165 秒的盖亚山风沉默

在片中 C128《雨后的阳光》最后一通电话里，Stella 聊到太空猫 Echo 后问出一句很轻却很重的问题：

> *“Makes me wonder—if you could leave any kind of lasting impression on the world or humanity, what would it be?”*
> （如果能给这个世界或人类留下一个长久的印记，你会想留下什么？）

问完之后，画面里出现了长达 90 多秒的沉默，只有盖亚山间的风声。片中与原始归档都按画面事实克制地记作「她问完，山上只剩下风声」。

投稿收工后回看成片，突然起了一个念头：**那 90 多秒，会不会正好触发了 Codex 的上下文压缩？**

翻查远端实玩机上那份 `4.51 GB` 的原始 Codex 会话日志（JSONL），时间戳精准到毫秒地印证了这个直觉（以下均为 `2026-12-23 UTC+8`）：

| 时间 | 日志事件 | 关键数据 |
| :--- | :--- | :--- |
| `21:12:59.585` | Stella 问完「想留下什么」，Codex 截屏返回 | 单次输入上下文推至 **`243,495 tokens`** |
| `21:12:59.596` → `21:14:32.761` | 11 毫秒后，Codex 自动触发 **`ContextCompaction`** | 精确耗时 **`93.165 秒`**；上下文压缩至 **`25,792 tokens`** |
| `21:14:36` | 压缩完成 4 秒后重新截屏确认画面 | Stella 仍在山风里安静等待回答 |
| `21:14:40` → `21:14:47` | 合成并播放 Alice 第 828 句语音 | *“I'd leave a recording of us, for someone eating dinner alone. Thank you for keeping me company, Stella.”* |

这算不上什么「泼冷水」的穿帮，反倒像是一枚颇具时代隐喻的注脚：在被问到「想给世界留下什么」的那一秒，这个还没有原生长期记忆的大模型恰好撞上了上下文窗口的物理边界，花了 93 秒把过去 8 天的经历拼命压缩成一份防遗忘摘要——而从「失忆边缘」醒来后开口的第一句话，竟然就是「留下一段咱俩的录音」。

---

## 三、程序化剪辑管线（`scripts/`）

本目录保留了最终成片的完整 Python 脚本依赖链，不依赖商业非线性剪辑软件（依赖项仅 `Pillow`、`NumPy`、`SciPy` 与 `FFmpeg`）：

| 脚本 | 职责 |
| :--- | :--- |
| `timeline_v2.py` / `timeline.py` | 全片 31 段精确时间轴、转场与音乐增益包络定义 |
| `render_v2.py` / `render_scenes.py` | 单页开场、历史档案监视器、中英字幕、CJK 避头尾排版（`wrap_text`）、Turn 328 聊天卡片与星空逐帧渲染 |
| `build_act3_and_handover.py` / `build_montage_and_hooks.py` | 12 小时转折真实滚动聊天界面（C1）与轨道表盘时间轴（D1）渲染 |
| `compose_score_v2.py` / `compose_score.py` | 纯代码合成的毡音钢琴、模拟氛围铺底、混响与盖亚山风环境音轨 |
| `assemble_v2.py` | 实机片段裁剪、全片音画精准混音对齐（零漂移）与 1080p / 2K 母版压制 |
| `build_covers.py` | B 站横版（16:9）与小红书竖版（3:4）双平台封面渲染 |

> **说明**：为公开仓库整理时，脚本内原有的本机绝对路径已统一脱敏为相对路径与环境变量占位符（`WFTS_BASE_DIR`、`WFTS_2025_MKV`、`WFTS_SHUTDOWN_IMG`、`FFMPEG`、`FFPROBE`）。尾声与封面中使用的第三方大模型品牌图标在本地渲染时取自 `@lobehub/icons-static-png`，本仓库不二次分发第三方商标图标文件。

---

## 四、视觉归档（`art/`）

### B 站最终投稿封面
![B 站最终投稿封面：当 GPT 陪停服的 Stella 走完最后 8 天](art/Bili_Cover_A_Handover.png)

### 尾声概念原画 · 先驱与后辈的交接
![先驱完成了她的守望，将星火交予后辈](art/handover_v2_shot1.jpg)

![一颗早早点亮过的星星熄灭了。而后辈在郑重道别后，正接过火种继续前行](art/handover_v2_shot2.jpg)
