<div align="center">

# Ultra-HD Portrait Skill

**原生 4K AI 人像超清修复、生成与换装 Agent Skill，内置本地 1:1 实像素验收工具。**

面向 Claude Code、OpenAI Codex、Cursor、Gemini CLI 与网页端生图工作流，解决插值假高清、塑料磨皮和乱堆提示词诱发的粗糙颗粒。

[![License: MIT](https://img.shields.io/badge/License-MIT-111827?style=flat-square)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent_Skill-npx_skills_add-0f766e?style=flat-square)](#快速安装)
[![Technical Report](https://img.shields.io/badge/Technical_Report-EN_%7C_%E4%B8%AD%E6%96%87-1d4ed8?style=flat-square)](#完整技术报告)
[![Zero Python Deps](https://img.shields.io/badge/QA_%E8%84%9A%E6%9C%AC-Python_%E6%A0%87%E5%87%86%E5%BA%93_%2B_FFmpeg-334155?style=flat-square)](#本地-11-实像素验图工具)

[English](README.md) | **简体中文**

[快速安装](#快速安装) · [功能与实用引导词](#核心功能与实用引导词guide-prompts) · [实拍效果对照](#实拍效果对照) · [完整技术报告](#完整技术报告) · [本地验图工具](#本地-11-实像素验图工具) · [参与贡献](#参与贡献)

</div>

<br>

![同一处眼周与泪痣区域的 100% 实像素三联对比：低清原图、Bicubic 插值假高清与原生高像素细节重建](docs/assets/zh/fig1_strategy_compare.png)

<p align="center"><em>同一张 <code>2176 × 3808</code> 人像的 <code>640 × 640</code> 眼周与泪痣 1:1 原像素切片对比：普通 4× Bicubic 像素翻了 16 倍却零新增细节，只有原生高像素或局部结构重建才能在 100% 放大下保留单根睫毛、虹膜纹理与细腻定妆微纹理。</em></p>

---

## 快速安装

适配 **Claude Code**、**OpenAI Codex**、**Cursor**、**Gemini CLI**、**ChatGPT / GPT Image**、**Gemini Image** 以及本地高分辨率生图管线（与底层模型完全解耦）。

```bash
npx skills add Undertone0809/ultra-hd-portrait-skill
```

<details>
<summary><strong>手动克隆安装（Claude Code / Codex / .agents）与网页端对话用法</strong></summary>

### 手动克隆

```bash
# Claude Code
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.claude/skills/ultra-hd-portrait

# OpenAI Codex
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.codex/skills/ultra-hd-portrait

# 通用 .agents 目录
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.agents/skills/ultra-hd-portrait
```

### 网页端使用（ChatGPT / Gemini / Claude 网页版）

下载本仓库的 [`SKILL.md`](SKILL.md)、[`references/prompt-modules.md`](references/prompt-modules.md) 与 [`references/regional-hd-and-qa.md`](references/regional-hd-and-qa.md)，直接上传进对话或放入 Project 知识库即可生效。

</details>

---

## 核心功能与实用引导词（Guide Prompts）

### 核心功能一览

- **按目标清晰度/体积档位真超清化（`10 MB` / `20–30 MB` 无损 PNG）**：不用死记像素宽高，直接告诉 Agent 你要「10 MB 级原生 4K」还是「25–30 MB 级高密度精修」；Skill 会按需走原生 4K 单次直出或语义分区过采样（`q >= 1.0`），严禁靠插值或塞噪点虚胖体积。
- **双图权责隔离的参考图换装**：两阶段稳妥换装，严格隔离人物身份/光线与服装材质参考，不把衣服模特的脸带进原人物。
- **杂志感写真与多镜头角色锁脸**：面部定妆与身体皮纹分层控制、11 类服饰材质微观锚点，以及「单高清大头 + 去头全身三视图」锁脸母表。
- **本地 1:1 实像素过检**：交付前自动用 `ffprobe` / `ffmpeg` 核对真实分辨率、切出无损原像素切片并拼出 `2×2` 质检图。

### 常用体积档位速查（直接用大白话提需求）

日常最省心的用法就是直接报想要的无损 PNG 清晰度档位，Skill 会按下面的工程路线自动落盘：

| 常用口语目标 | Skill 对应执行路线 | 适用场景 |
| --- | --- | --- |
| **`~10 MB` 无损 PNG** | 原生 4K 单次直出（`2160×3840` / `2480×3312`，脸宽 `>= 350 px`） | 日常高清精修、全身穿搭成片、9:16 视频关键帧，零拼接缝风险 |
| **`~15–20 MB` 无损 PNG** | 语义分区过采样重建（`q >= 1.0`）+ 局部光流配准与 Smoothstep 融合 | 低清老图修复、远景镜子自拍（原图人脸 `< 220 px`） |
| **`~25–30 MB` 无损 PNG** | 更细粒度的多块语义过采样重建（更高画布倍率下保住 `q >= 1.0`） | 大屏 100% 细看、印刷级底片与深度二次裁切（只靠真实结构细节，绝不靠插值或加噪凑 MB） |

### 直接复制就能用的 Guide Prompts

安装后，在 Claude Code、Codex、Cursor 或网页端直接套用下面任一条即可：

**1. 指定目标体积的真超清化（`10 MB` 原生 4K / `30 MB` 高密度精修）**

```text
用 ultra-hd-portrait 把 photo.png 做成真正的 10 MB 级原生 4K 无损超清 PNG
（如果原图脸部偏小或需要更高精度，走语义分区过采样做到 25–30 MB 级高密度成片）。
严格锁死原本五官、视线、神态、柔雾定妆粉感和衣服织纹，严禁靠插值或加噪点虚胖体积，
交付前必须切 1:1 原像素片验收。
```

**2. 参考图换装（两阶段防换脸）**

```text
用 ultra-hd-portrait 把 outfit.png 的真丝衬衫换到 subject.png 人物身上
（9:16，输出 10 MB 级原生 4K 无损 PNG）。严格锁死 subject.png 的原本脸部、
身材比例、手部动作与光线，并核验脸部、领口、手部和袖口的 1:1 切片。
```

**3. 杂志感单人写真 / 去头三视图锁脸母表**

```text
用 ultra-hd-portrait 生成一张 2:3 窗边自然光写真（10 MB 级原生 4K 无损 PNG），
保留自然素颜皮纹与亚麻织纹细节；或者帮这位人物生成一套
「左侧高清正面大头 + 右侧去头正/侧/背全身三视图」锁脸母表，完成后过 8 区 100% QA 检查。
```

**4. 锁脸换场景 / 换姿态重绘**

```text
用 ultra-hd-portrait 把 subject.png 重绘到阳光咖啡馆场景中（原生 4K 无损 PNG），
严格保留原本五官特征、泪痣、发缝方向与珍珠配饰。
```

**5. 给任意已有 AI 人像做 1:1 实像素体检**

```text
用 ultra-hd-portrait 调用 scripts/inspect_hd.py 对 output.png 切出 2×2 的 1:1 原像素质检图，
按 8 区红线告诉我这张图能不能直接交付，或者具体哪一块需要局部返工。
```

---

## 为什么做这个 Skill

日常做「4K AI 人像」最常在三个地方翻车：

1. **像素虚胖假高清**：低清图硬拉 4K/8K，或者提示词里堆砌 `8K, masterpiece, ultra realistic, hyper detailed`，结果要么放大仍是糊团，要么强拉微对比修出满脸粗糙颗粒。
2. **肤质失真**：把面部定妆和身体皮肤混成一套词写，不是毛孔发糙，就是磨成油腻塑料蜡像。
3. **缩略图骗眼**：聊天窗口和多模态接口默认把预览图压到 `<= 1024 px`，轻度脸部漂移、发际线白边、断链和衣物发糊在交付前根本看不出来。

本仓库把靠运气的盲盒抽卡改成 4 个确定性工程模块：

| 模块 | 文件 | 解决什么问题 |
| --- | --- | --- |
| **主流程与轻量引导** | [`SKILL.md`](SKILL.md) | 2K 迭代与 4K 终稿尺寸表、原生 4K 一次直出（脸宽 `>= 350 px`）vs 分区重建（`< 220 px`）决策树、无损 PNG 交付与去头三视图参考图规范 |
| **8 模块 Prompt 词库** | [`references/prompt-modules.md`](references/prompt-modules.md) | 5 类任务骨架（`Restore` / `Wardrobe` / `Portrait` / `Redraw` / `Region`）、五官锚点锁定、面部与身体肤质分层及 11 类服饰材质微观锚点 |
| **分区预算与 QA 红线** | [`references/regional-hd-and-qa.md`](references/regional-hd-and-qa.md) | `15%–25%` 语义重叠切块、覆盖率公式 `q = min(W_gen/W_crop, H_gen/H_crop) / S >= 1.0`、局部配准约束与 8 区 100% 实像素一票否决清单 |
| **本地 1:1 验图脚本** | [`scripts/inspect_hd.py`](scripts/inspect_hd.py) | 零 Python 第三方依赖，调用本地 `ffprobe` / `ffmpeg` 核对真实解码参数、导出无损 `512–1024 px` 原像素切片、一键拼 `2×2` 质检图与核算 `q` |

---

## 实拍效果对照

### 1. 分层控肤正例 vs 两类常见坏词翻车实测

化了妆的面部与下颌以下的身体皮肤必须分层控制。下图基于同一张 `2176 × 3808` 母片做 100% 原像素实测，对比正确分层写法（上排）与日常乱堆锐化词/磨皮词诱发的典型失真（下排）：

![同一人物 100% 局部皮肤质感与高光控制四象限实测对照](docs/assets/zh/fig6_skin_quadrant.png)

### 2. 全身 4K 脸部像素密度与「去头三视图」锁脸母表

9:16 全身照里人脸只占画高约 12%，整图从 4K 降到 2K 会让脸部像素面积直接缩水 4 倍。做多套换装或视频锁脸时，裁掉正/侧全身小人头、只留左侧唯一高清正面大头，可避免模型对多张模糊小脸取平均把大头一起拖糊：

![9:16 全身景别 720P vs 2K vs 4K 脸部像素密度与单高清大头加无头三视图锁脸角色母表](docs/assets/zh/fig_2k_vs_4k_and_sheet.png)

### 3. 本地 1:1 实像素切片过检（`scripts/inspect_hd.py`）

绝不凭压缩预览图交付。本地直接切出原像素切片，逐块核验眼部睫毛、发际线碎发、织纹材质与手部交互：

![scripts/inspect_hd.py 100% 实像素质检切片实录](docs/assets/zh/fig_qa_slices.png)

---

## 完整技术报告

本仓库随附完整的中英文双语技术报告，详细记录老图修复实测坐标、采样覆盖率公式 `q`、多尺度光流配准与 Smoothstep 融合参数、完整英文 Prompt 积木、12 项必检清单、7 条一票否决红线与有效交付成本算账：

| 语言版本 | 报告入口 | 配套配图 |
| --- | --- | --- |
| **简体中文** | **[`docs/technical-report.zh-CN.md`](docs/technical-report.zh-CN.md)** | 全套 9 张中文高清图（`docs/assets/zh/`） |
| **English** | **[`docs/technical-report.md`](docs/technical-report.md)** | 全套 9 张英文高清图（`docs/assets/en/`） |

---

## 本地 1:1 实像素验图工具

[`scripts/inspect_hd.py`](scripts/inspect_hd.py) 只需本机有 **Python 3.9+** 和 **`ffmpeg` / `ffprobe`**，零第三方 Python 依赖。

```bash
# 1. 查看真实解码宽高、像素格式与文件体积
python3 scripts/inspect_hd.py --file ./output.png

# 2. 导出无损 1:1 切片（默认 768x768）并一键拼成 2x2 质检总览图
python3 scripts/inspect_hd.py --file ./output.png --out-dir ./qa_crops \
  --presets face,upper,lower,center --contact-sheet ./qa_crops/contact_sheet.png

# 3. 按精确坐标（宽x高+x+y）切重点区，或只输出独立质检联系表
python3 scripts/inspect_hd.py --file ./output.png --window 1024 \
  --presets face,upper --rois 560x420+840+330 --contact-sheet ./qa_contact_sheet.png

# 4. 核算分区采样覆盖率 q = min(W_gen/W_crop, H_gen/H_crop) / S
python3 scripts/inspect_hd.py --coverage 900 1200 1536 2048 1.5
```

<details>
<summary><strong>JSON 输出示例</strong></summary>

```json
{
  "coverage": {
    "w_crop": 900.0,
    "h_crop": 1200.0,
    "w_gen": 1536.0,
    "h_gen": 2048.0,
    "scale": 1.5,
    "q": 1.138,
    "meets_target_q_ge_1": true
  }
}
```

</details>

---

## 仓库结构

```text
ultra-hd-portrait-skill/
├── SKILL.md                         # 核心工作流、轻量引导与实操决策规则
├── references/
│   ├── prompt-modules.md            # 8 模块 Prompt 积木与 11 类材质纹理锚点库
│   └── regional-hd-and-qa.md        # 分区覆盖率预算（q >= 1.0）、融合规范与 8 区 QA 红线
├── scripts/
│   └── inspect_hd.py                # 零依赖 ffprobe/ffmpeg 1:1 实像素验图脚本
├── docs/
│   ├── technical-report.md          # 英文完整技术报告
│   ├── technical-report.zh-CN.md    # 简体中文完整技术报告
│   └── assets/
│       ├── en/                      # 英文版 9 张高清配图
│       └── zh/                      # 中文版 9 张高清配图
├── README.md                        # 英文仓库首页
├── README.zh-CN.md                  # 简体中文仓库首页
└── LICENSE                          # MIT
```

---

## 参与贡献

欢迎通过 Issue 或 Pull Request 一起把这套人像超清工程规范补得更扎实，尤其欢迎：

- 更多服装面料、珠宝配饰、光影环境或肤质风格的实测正反 Prompt 锚点
- 带 100% 原像素切片的可复现翻车案例
- 新一代原生高分辨率生图模型的参数适配经验
- 在保持零第三方 Python 依赖前提下改进 `scripts/inspect_hd.py`

## 开源协议与社区

本项目采用 **MIT License** 开源，详见 [LICENSE](LICENSE)。

[![LINUX DO](https://img.shields.io/badge/LINUX_DO-Community-111827?style=flat-square)](https://linux.do) · [LINUX DO](https://linux.do)
