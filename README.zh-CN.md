<div align="center">

# Ultra-HD Portrait Skill

**想要多清晰就能做多清晰：从 720p 一路拉到 4K / 8K / 16K（`10 MB` → `30 MB` → `100 MB+` 无损 PNG），放大连皮肤纹理、睫毛和发丝都根根分明。**

给 Claude Code、OpenAI Codex、Cursor、Gemini CLI 与网页端生图用的开源 Agent Skill。靠「语义分区过采样（`q >= 1.0`）+ 本地 1:1 实像素自动质检」打破单次生图 4K 天花板，告别插值假高清、塑料磨皮和乱堆提示词的假毛孔。

[![License: MIT](https://img.shields.io/badge/License-MIT-111827?style=flat-square)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent_Skill-npx_skills_add-0f766e?style=flat-square)](#快速安装)
[![Technical Report](https://img.shields.io/badge/Technical_Report-EN_%7C_%E4%B8%AD%E6%96%87-1d4ed8?style=flat-square)](#完整技术报告)
[![Zero Python Deps](https://img.shields.io/badge/QA_%E8%84%9A%E6%9C%AC-Python_%E6%A0%87%E5%87%86%E5%BA%93_%2B_FFmpeg-334155?style=flat-square)](#本地-11-实像素验图工具)

[English](README.md) | **简体中文**

[快速安装](#快速安装) · [如何打破 4K 上限](#为什么原生-4k-还不够如何做到想要多清晰就多清晰) · [常用引导词](#直接复制就能用的-guide-prompts) · [实拍效果对照](#实拍效果对照) · [完整技术报告](#完整技术报告) · [本地验图工具](#本地-11-实像素验图工具)

</div>

<br>

![左全图右三档脸部皮肤与睫毛微距递进对比：1.84 MB 原图、10.85 MB 原生 4K 与 28.11 MB 语义分区过采样成片](docs/assets/zh/fig0_tier_progression.png)

<p align="center"><em>同一张原图（<code>1189 × 2077</code>，<code>1.84 MB</code> JPEG）的三档真实细节递进实测：<strong>1.84 MB 原图</strong> → <strong>10.85 MB 单次原生 4K</strong>（<code>2176 × 3808</code>）→ <strong>28.11 MB 语义分区过采样大师版</strong>（<code>3680 × 6432</code>，脸部 <code>q = 1.16</code>，按 1:1 原像素直出）。每一档都是真实光学微观细节（单根睫毛、琥珀虹膜放射纹、细腻柔雾定妆微肤质与逆光碎发），绝不靠插值或加噪点虚胖体积。</em></p>

---

## 快速安装

装好之后不用背任何分辨率参数，直接告诉 Agent 你想拉到 **4K / 8K / 16K**，或者直接报目标体积（**10 MB / 30 MB / 100 MB+**）就行：

```bash
npx skills add Undertone0809/ultra-hd-portrait-skill
```

在 **Claude Code**、**OpenAI Codex**、**Cursor** 或 **Gemini CLI** 里直接这样喊它干活：

```text
# 日常快速高清（~10 MB 原生 4K）
用 ultra-hd-portrait 把 photo.jpg 超清化到 10 MB 左右的原生 4K 无损 PNG。

# 高密度微观细节（~30 MB 8K 级，日常最推荐，毛孔发丝和衣料织纹肉眼炸裂）
用 ultra-hd-portrait 把 photo.jpg 走语义分区过采样做到 30 MB 左右的无损 PNG，放大看清皮肤、睫毛和发丝。

# 印刷 / 极致放大级（~100 MB+ 16K 级）
用 ultra-hd-portrait 把 photo.jpg 拉到 16K（~100 MB 无损 PNG）：按语义拆块、每块严格保证 q >= 1.0、无缝拼回并切 1:1 原像素自检后交付。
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

## 为什么原生 4K 还不够？如何做到「想要多清晰就多清晰」

所有生图模型单次直出都有硬天花板（2K 到 4K）。一张全身照或半身照塞进单张 4K 里，分到人脸上的像素也就几百 px，睫毛容易粘连、皮肤容易发蜡、针织和蕾丝照样糊成一片。而普通超分工具（Bicubic / 传统放大器）只是硬撑像素或糊一层假颗粒，放大看根本经不起推敲。

**这套 Skill 把「清晰度」从模型上限变成了按需调节的档位：**

```text
720p / ~2 MB 原图
   │
   ├─► 1. 语义拆块          按头部/眼周、颈肩珠宝、手部、衣料分块（保留 15%–25% 重叠，绝不切穿五官、项链和手指）
   ├─► 2. 超采样重建        每一块都独享完整的原生 4K 生成预算，硬性保证采样覆盖率 q = min(W_gen/W_crop, H_gen/H_crop) / S >= 1.0
   ├─► 3. 精准配准融合      几何对齐、局部曝光与白平衡统一，Smoothstep 无缝拼回 4K / 8K / 16K 无损 PNG 母版
   └─► 4. 1:1 实像素自检    本地调用 scripts/inspect_hd.py 切出原像素切片，逐区查漏、不过线自动局部返工
```

### 按需拉升清晰度档位表（直接报目标分辨率或 MB 数）

只要说明想要的无损 PNG 体积或分辨率档位，Skill 就会自动走对应的真实工程路径，在任意画布倍率下死守 `q >= 1.0`：

| 你的口语目标 | 典型成品分辨率 | Skill 对应执行路线 | 适用场景 |
| --- | --- | --- | --- |
| **`~10 MB` · 原生 4K** | `2160×3840` / `2480×3312` | 原生 4K 单次直出（脸宽 `>= 350 px`） | 日常高清精修、全身穿搭成片、9:16 视频关键帧，速度快且零拼缝风险 |
| **`~30 MB` · 8K 级（最常用）** | `~3680×6432` | 多块语义分区过采样（`q >= 1.0`）+ 局部配准与 Smoothstep 融合 | 720p 糊图救清、大屏 100% 细看皮肤/睫毛/织纹，效果提升最明显 |
| **`~100 MB+` · 16K 级** | `~7200×12800+` | 更细粒度的多轮语义分区过采样（每块均守住 `q >= 1.0`） | 印刷级母片、大幅面展示与深度二次局部裁切 |

> **反假高清硬底线**：这里的 `10 MB` / `30 MB` / `100 MB+` 是**真实微观细节密度**的口语指代，绝不是字节灌水。Skill 严禁靠 Bicubic 硬拉、塞人工噪点或 16-bit 填充凑体积，每块必须过 `q >= 1.0` 与 1:1 实像素盲测。

---

## 直接复制就能用的 Guide Prompts

适配 **Claude Code**、**OpenAI Codex**、**Cursor**、**Gemini CLI**、**ChatGPT / GPT Image**、**Gemini Image** 及本地高分辨率生图管线。

**1. 按目标清晰度真超清化（`10 MB` 4K / `30 MB` 8K / `16K`）**

```text
用 ultra-hd-portrait 把 photo.png 做成 30 MB 左右的 8K 级无损超清 PNG
（日常快出可改为 10 MB 原生 4K）。按语义分区过采样并守住 q >= 1.0，
让脸部柔雾底妆微肤质、单根睫毛、逆光发丝和衣服织纹在 1:1 下全部真实清晰。
严格锁死原本五官和神态，严禁插值或加噪凑体积，交付前必须切 1:1 原像素片验收。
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

## 核心工程架构（4 个模型无关模块）

| 模块 | 文件 | 解决什么问题 |
| --- | --- | --- |
| **主流程与分级规则** | [`SKILL.md`](SKILL.md) | 2K 迭代与 4K/8K/16K 终稿路线、单次直出（脸宽 `>= 350 px`）vs 分区过采样（`< 220 px`）决策树、无损 PNG 交付与去头三视图规范 |
| **8 模块 Prompt 词库** | [`references/prompt-modules.md`](references/prompt-modules.md) | 5 类任务骨架（`Restore` / `Wardrobe` / `Portrait` / `Redraw` / `Region`）、五官锚点锁定、面部与身体肤质分层及 11 类服饰材质微观锚点 |
| **分区预算与 QA 红线** | [`references/regional-hd-and-qa.md`](references/regional-hd-and-qa.md) | `15%–25%` 语义重叠切块、覆盖率公式 `q = min(W_gen/W_crop, H_gen/H_crop) / S >= 1.0`、局部配准约束与 8 区 100% 实像素一票否决清单 |
| **本地 1:1 验图脚本** | [`scripts/inspect_hd.py`](scripts/inspect_hd.py) | 零 Python 第三方依赖，调用本地 `ffprobe` / `ffmpeg` 核对真实解码参数、导出无损 `512–1024 px` 原像素切片、一键拼 `2×2` 质检图与核算 `q` |

---

## 实拍效果对照

### 1. 真结构重建 vs 普通 4× 插值放大

同一块 `640 × 640` 眼周与泪痣 1:1 切片：普通 4× Bicubic 像素翻了 16 倍却零新增细节，只有原生高像素或局部结构重建能保住单根睫毛、虹膜纹理与细腻底妆微纹理：

![同一处眼周与泪痣区域的 100% 实像素三联对比：低清原图、Bicubic 插值假高清与原生高像素细节重建](docs/assets/zh/fig1_strategy_compare.png)

### 2. 分层控肤正例 vs 两类常见坏词翻车实测

化了妆的面部与下颌以下的身体皮肤必须分层控制。下图基于同一张 `2176 × 3808` 母片做 100% 原像素实测，对比正确分层写法（上排）与日常乱堆锐化词/磨皮词诱发的典型失真（下排）：

![同一人物 100% 局部皮肤质感与高光控制四象限实测对照](docs/assets/zh/fig6_skin_quadrant.png)

### 3. 全身 4K 脸部像素密度与「去头三视图」锁脸母表

9:16 全身照里人脸只占画高约 12%，整图从 4K 降到 2K 会让脸部像素面积直接缩水 4 倍。做多套换装或视频锁脸时，裁掉正/侧全身小人头、只留左侧唯一高清正面大头，可避免模型对多张模糊小脸取平均把大头一起拖糊：

![9:16 全身景别 720P vs 2K vs 4K 脸部像素密度与单高清大头加无头三视图锁脸角色母表](docs/assets/zh/fig_2k_vs_4k_and_sheet.png)

### 4. 本地 1:1 实像素切片过检（`scripts/inspect_hd.py`）

聊天窗口默认把图压到 `<= 1024 px`，轻度脸部漂移和衣物发糊根本看不出来。交付前由本地脚本直接切出原像素切片，逐块核验眼部睫毛、发际线碎发、织纹材质与手部交互：

![scripts/inspect_hd.py 100% 实像素质检切片实录](docs/assets/zh/fig_qa_slices.png)

---

## 完整技术报告

本仓库随附完整的中英文双语技术报告，详细记录老图修复实测坐标、采样覆盖率公式 `q`、多尺度光流配准与 Smoothstep 融合参数、完整英文 Prompt 积木、12 项必检清单、7 条一票否决红线与有效交付成本算账：

| 语言版本 | 报告入口 | 配套配图 |
| --- | --- | --- |
| **简体中文** | **[`docs/technical-report.zh-CN.md`](docs/technical-report.zh-CN.md)** | 全套 10 张中文高清配图（`docs/assets/zh/`） |
| **English** | **[`docs/technical-report.md`](docs/technical-report.md)** | 全套 10 张英文高清配图（`docs/assets/en/`） |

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
├── SKILL.md                         # 核心工作流、轻量引导与分级缩放规则
├── references/
│   ├── prompt-modules.md            # 8 模块 Prompt 积木与 11 类材质纹理锚点库
│   └── regional-hd-and-qa.md        # 分区覆盖率预算（q >= 1.0）、融合规范与 8 区 QA 红线
├── scripts/
│   └── inspect_hd.py                # 零依赖 ffprobe/ffmpeg 1:1 实像素验图脚本
├── docs/
│   ├── technical-report.md          # 英文完整技术报告
│   ├── technical-report.zh-CN.md    # 简体中文完整技术报告
│   └── assets/
│       ├── en/                      # 英文版高清配图
│       └── zh/                      # 中文版高清配图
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

## 开源协议、版权说明与社区

本仓库代码、Prompt 模板与技术文档采用 **MIT License** 开源，详见 [LICENSE](LICENSE)。

### 示例图片版权说明

本文档与三档对比示例图中使用的人物形象及原图版权归抖音原创作者 **@曼赤肯**（抖音号：`85342900717`，原创作品《我的发小不好惹》，[作者主页](https://www.douyin.com/user/MS4wLjABAAAAzEwmAzHt7uZ8p9WyMlID6RhQSiWfm5BxhR-mfn8RxTY)）所有。相关示例图仅用于非商业性质的开源技术效果演示，**不包含**在本仓库的 MIT 开源许可范围内，请勿用于商业用途或违规二次创作。如版权方希望下架或替换，请通过 Issue 联系，我们将第一时间配合处理。

[![LINUX DO](https://img.shields.io/badge/LINUX_DO-Community-111827?style=flat-square)](https://linux.do) · [LINUX DO](https://linux.do)
