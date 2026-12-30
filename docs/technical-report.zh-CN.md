# 技术报告：AI 人像超清修复与生成的工程化实践

> **语言版本：** [English](technical-report.md) | **简体中文** · [← 返回中文 README](../README.zh-CN.md)

本报告完整记录开源项目 [`ultra-hd-portrait-skill`](../README.md) 背后的方法论、实测数据、失败反例与质检边界。

前阵子处理一张竖构图的镜子自拍，原图 `706 × 1536`，切掉上下黑边后，有效画面只有 `706 × 1254`。第一次我偷了个懒，直接让 AI 整图出了一张 `850 × 1850`，顺手插值拉到 `3529 × 7680`，存成一个 `16.7 MB` 的 PNG。文件体积看着挺唬人，窗口缩略图也像回事，结果双击放大到 100% 一看，睫毛和虹膜照样糊成一团。

后来陆续跑了不少 4K 全身人像和批量换装项目，问题根源才彻底清晰：AI 修人像翻车，要么放大还是「大号糊图」，要么提示词写狠了修出满脸粗糙颗粒和发糙毛孔，要么越修越像换了个人，根子几乎全出在漏掉了几个关键工程动作。比如拿插值像素当有效细节、往提示词里乱塞 `8K / hyper detailed`、盲信被平台压到 `1024 px` 的预览图，以及没分清什么时候原生 4K 一次直出就够、什么时候必须切块重建。

![同一处眼周与泪痣区域的 100% 实像素三联对比：低清原图、Bicubic 插值假高清与原生高像素细节重建](assets/zh/fig1_strategy_compare.png)
*图 1：同一处眼周与泪痣区域的 100% 实像素三联对比（基于 `2176 × 3808` 实拍同区域 `640 × 640` 窗口）*

上面这组 1:1 实像素对比把差距摊得很直白。左侧降采样到 `160 × 160` 后，睫毛、虹膜和泪痣全坍缩成了色块；中间用普通 `4× Bicubic` 硬拉回 `640 × 640`，像素数翻了 16 倍、文件体积大涨，睫毛和虹膜却还是糊团；只有右侧原生高像素或局部细节重建，放大到 100% 才能看见单根渐变睫毛、虹膜放射纹理、精准泪痣以及细腻的柔雾定妆微纹理。

边界要先说清楚：AI 补出来的是「视觉和光学上可信的结构」，你永远无法证明重建出的每一根发丝，都跟当年按下快门那一秒长得一模一样。

吃过第一次糊图亏之后，我把老图修复彻底换成了工程化拆解：整图打底定光影，按人物部位切块独立重建，再做局部配准、低频校色和柔边融合，最后切 1:1 实像素逐块过检。当初那轮老图实测跑了 7 分 31 秒，交出两张真正经得起放大看的成片：

- **镜子自拍**：有效原图 `706 × 1254`，最终输出 `2118 × 3762`（`17.77 MB` PNG）
- **餐桌坐姿人像**：原图 `1024 × 1536`，最终输出 `2240 × 3360`（`16.42 MB` PNG）

同样坦白交代这两张老图的边界：它们本质上是「分区生成 + 局部合成」的结果，非核心背景区域仍然存在重采样，不能吹成单次原生直出的整图 4K。但对真正想把低清人像修清、又不想把人修成陌生人的实际需求来说，这套做法比盲目拉 8K 管用得多。

下面把我跑通的整套方法，连同近期 4K 全身实拍与多角度锁脸攒下的实战避坑经验全部拆开讲透：包含语义裁切坐标、像素预算公式、配准融合参数、正反实测的英文 Prompt 模板、本地 1:1 实像素验图脚本，以及本仓库打包好的开源 Skill 使用说明。

---

## 一、质量优先级：动手前先定规矩，什么算合格，什么算作废

很多人一上手就调参数、换模型、堆提示词，却没想清楚人像超清的评判顺序。如果目标本身是乱的，抽十张盲盒也选不出能交差的那一张。

实战里我按 P0 到 P3 给画质排了个死顺序，前面的没守住，后面的再漂亮都一票否决：

| 优先级 | 核心目标 | 验收硬要求 |
| --- | --- | --- |
| P0 | 人脸一致性 | 五官、神态、脸型、视线方向、笑容与露齿程度不能明显漂移 |
| P0 | 内容一致性 | 衣服款式、姿势、身材比例、构图保持一致（明确要求换装的除外） |
| P1 | 有效分辨率 | 放大到 100% 能看到连贯的结构细节，杜绝像素虚胖 |
| P1 | 自然肤质分层 | 化了妆打粉底的脸部要有细腻定妆粉感，身体手臂等区域保留自然皮纹 |
| P1 | 全局清晰度一致 | 头发、衣服织纹、手部、饰品不能明显落后于脸部 |
| P2 | 摄影真实性 | 保留原图光影方向、景深过渡与材质的物理反光 |
| P3 | 文件规格 | 默认单张无损独立 PNG（老图精修常见 10 到 19 MB，原生 4K 常见 9 到 11 MB），不拼图，也不为凑体积硬涨尺寸 |

这里面最容易被忽略的是「全局清晰度一致」。不少一键修复工具只盯着脸修，修完发到大屏上一看，脸像全画幅单反拍的，旁边的发梢、项链和衣服领口却像转发了五轮的压缩图，割裂感极其出戏。

还有一条底线要刻在脑子里：凡是靠「悄悄换张脸」换来的清晰度，全算失败。

---

## 二、语义分区与区域采样覆盖率 `q`

当单次整图生成撑不起局部细节（典型如低清老图修复或极远景自拍）时，就必须切块重建。切块最忌讳写个脚本按九宫格机械等分：一刀切下去，眼睛被劈成两半，链条包带断成两截，抬起的手指上下错位，后面怎么拼都会穿帮。

更稳的做法是按语义对象和摄影结构来划分区域：

- `Head`：完整发型、脸、耳朵、下巴和一部分脖子（如手贴近脸部，连手一起包进来）
- `Neck`：项链、锁骨、领口与局部肩部
- `Upper`：肩膀、手臂和衣服主体
- `Hands`：手指与握持物体的完整交互关系
- `Lower`：腰部、衣褶、裙摆和腿部
- `Accessories`：手包、鞋子、珠宝等高频细节
- `Background`：保留原图景深，按需补齐环境

相邻区块之间默认留出 `15%–25%` 的重叠区；只要碰到手部、项链、领口或连续花纹，宁可把重叠区大幅拉宽，也绝不把一个完整物件切开。核心原则只有一句：**同一只眼睛、同一只手、同一条包链，必须由同一个裁片完整负责，融合边界尽量退到平缓低纹理处**。

![4K 全身实拍语义分区裁切与 22%–25% 重叠带示意，右侧附三块 100% 原像素局部特写](assets/zh/fig2_tile_partition.png)
*图 2：用 4K 全身实拍（`2160 × 3840`）直观演示语义分区裁切、`22%–25%` 重叠带与右侧三块 100% 原像素局部特写*

图 2 用一张 `2160 × 3840` 的 4K 全身实拍把语义分区画得很直观：

- **A1 `Head & Hand`（蓝框）**：把整脸、双耳、逆光发际线和抬起抚发的右手五指完整包在一个裁片里，融合边避开睫毛、泪痣与指尖，退到低纹理颈肩处；
- **A2 `Upper & Knit`（绿框）**：与 A1 在颈肩低纹理区留出约 `22%`（`240 px`）重叠带，专门消除领口与锁骨处的亮度断层，同时完整收纳巴洛克珍珠吊坠项链、米白细肩带、浅灰罗纹针织连续纱线环与雾面四孔纽扣；
- **A3 `Lower & Bag`（橙框）**：与 A2 在腰线和手腕处留出约 `25%`（`300 px`）重叠带，把米白百褶裙摆、左手五指和菱格珍珠链条包收进同一块，绝不从手腕、手指或包链中间硬切。

上面图 2 演示的是语义分区的划块原则，下面两张表给出我之前实际修复两张低清老图时的完整裁切坐标和像素账（坐标格式为左上角原点 `x, y, width, height`）。

**案例 A：全身镜子自拍**（有效原图 `706 × 1254`，最终成片 `2118 × 3762`，倍率 `S = 3×`）

| 区域 | 原始裁片坐标 | 模型实际返回尺寸 | 工程作用 |
| --- | --- | --- | --- |
| 整图画布 | `0, 0, 706, 1254` | `941 × 1672` | 兜底全局光影、色彩与大构图 |
| A1 头部、手机、项链 | `220, 221, 280, 336` | `1145 × 1374` | 合成回终稿仅占 `840 × 1008`，自带向下超采样锐利度红利 |
| A2 上身、衣服、手 | `131, 414, 442, 544` | `1131 × 1391` | 保住手臂与衣身的完整结构 |
| A3 下半身、裙摆 | `182, 744, 408, 510` | `1122 × 1402` | 与 A2 重叠整整 `214` 个源图像素，保住抓裙子的手不断裂 |

**案例 B：餐桌坐姿人像**（原图 `1024 × 1536`，最终成片 `2240 × 3360`，倍率 `S ≈ 2.19×`）

| 区域 | 原始裁片坐标 | 模型实际返回尺寸 |
| --- | --- | --- |
| 整图画布 | `0, 0, 1024, 1536` | `1024 × 1536` |
| B1 头发、脸、手、项链 | `312, 312, 464, 696` | `1024 × 1536` |
| B2 双臂、礼服 | `256, 800, 640, 560` | `1341 × 1173` |
| B3 白色手包 | `0, 1136, 460, 400` | `1345 × 1169` |

看案例 A 的 A1 头部那一行就能明白为什么切块能把画质拉起来：原图上只裁了 `280 × 336`，模型单独给这一块生成了 `1145 × 1374`。等它拼回 `3×` 放大后的终稿画布时，头部实际只需要 `840 × 1008`，非但没被拉扯，反而多出一截向下超采样缩图的余量。

为了以后不再靠感觉瞎猜「到底该放大几倍、该切多小」，我把这笔像素账写成了一个很好算的指标，叫**区域采样覆盖率 $q_i$**：

$$
q_i = \frac{\min(W_{gen}/W_{crop},\; H_{gen}/H_{crop})}{S}
$$

其中 $W_{gen}$、$H_{gen}$ 是模型给这块裁片实际返回的宽高，$W_{crop}$、$H_{crop}$ 是原图裁切框的宽高，$S$ 是最终成片相对原图的放大倍率。

工程上的硬门槛是：**重要区域尽量把 $q_i$ 控制在 `1.0` 以上，或者非常接近 `1.0`**。拿镜子自拍的实际数据一算，差别马上就出来了：

![镜子自拍在 3.0× 合理输出与 5.9× 盲目拉高下的区域采样覆盖率 q 对比](assets/zh/fig3_pixel_budget.png)
*图 3：镜子自拍在 3.0× 合理输出与 5.9× 盲目拉高下的区域采样覆盖率 $q$ 对比*

定在合理的 `3.0×` 输出（`2118 × 3762`）时，A1 头部的 $q$ 高达 `1.36×`，A2 上身 `0.85×`，A3 裙摆 `0.92×`，核心主体站稳了清晰门槛，整图画布的 `0.44×` 只负责兜底大光影和背景。可要是硬着头皮把目标拉到 `5.9×`（`4165 × 7399`），整图跌到 `0.23×`，连最核心的脸部都只剩 `0.69×`，上身 `0.43×`，裙摆 `0.47×`，全区跌穿 `1.0`，最终必然是一张体积巨大的糊图。

算完发现重点部位的 $q$ 偏低，解法只有两个：要么把这一块的裁切范围收小一点，要么老老实实把最终输出倍率降下来。同样记住边界：$q_i$ 只衡量像素预算够不够，预算够了不代表五官没漂移，也不代表纹理就一定真实。

---

## 三、局部配准、低频校色与柔边融合

切块高清图生成出来，活才干了一半。把独立生成的局部拼回整张画布，最常遇到的翻车有三种：五官微微错位导致整个人看着怪、边缘露出一条明显亮暗色差带、或者接缝处头发叠出重影。

先把人脸一致性的防线划清，不同层级允许模型发挥的空间天差地别：

| 控制层次 | 涉及内容 | 允许变化程度 |
| --- | --- | --- |
| 几何结构 | 脸型、眼距、鼻翼、下巴、五官相对位置 | 极低 |
| 表情结构 | 视线方向、眼皮开合、笑容弧度、露齿程度 | 极低 |
| 微观纹理 | 睫毛、发丝、唇纹、粉底微纹理 | 可合理重建 |

顺带提一句换装场景里的保命经验：用双参考图做换装时，必须在指令里把主次权责写死，千万别让服装参考图里的模特把原人物的脸和身材带跑偏。要是原图的脸本身已经足够清晰，最稳的做法是直接保住原图脸部像素，只重绘服装和遮挡交界带。

把每一块重建好的裁片接回整图，我跑通的完整工程链路长这样：

![分区重建、局部配准、低频校色与 100% 验收完整工程链路](assets/zh/fig4_registration_pipeline.png)
*图 4：分区重建、局部配准、低频校色与 100% 验收完整工程链路*

拆成代码逻辑，核心其实就四步：

```text
reference = original_crop
candidate = generated_crop

flow = estimate_local_displacement(reference, candidate)
aligned = warp(candidate, flow)

color_delta = lowpass(reference - aligned)
corrected = aligned + color_delta

result = mask * corrected + (1 - mask) * previous_canvas
```

在本地 C++ 管线里，这套流程真正跑出稳定效果的参数也直接列出来，省得从头试错：

- **亮度计算权重**：`0.27R + 0.61G + 0.12B`
- **多尺度模糊半径**：`6, 3, 2, 1, 0`（每级常规迭代 4 次，最细尺度迭代 2 次）逐层估计局部光流位移
- **局部窗口最小半径**：脸部收紧到 `5`，其他身体和衣物区域放宽到 `8`
- **低频亮度与色彩匹配半径**：脸部 `6–7`，其他区域 `10`，广域校色半径 `21`（只把大范围曝光和偏色拉齐，不动微观高清纹理）
- **最终重采样与边界过渡**：重采样走 `Bicubic`，遮罩羽化走 `Smoothstep`

这里有两条**绝对不能碰的红线**：

第一，局部配准只用来修正几个像素级的微小几何偏移。只要肉眼看出来某块生成图的眼型、嘴角、鼻子或者脸型已经明显跑偏，立刻作废退回重切或重生成，**绝不能指望靠强行形变（warp）把它硬扯回原位**，硬扯只会让脸看起来像液化失手的灾难现场。

第二，返工永远回到原始裁片重新来。千万别把生成失败的图顺手再喂给模型做第二次、第三次修补，套娃重绘两轮之后，皮肤和发丝会迅速塌成假塑料。

配准和校色都过了之后，最后一步是消掉拼接缝。我用的是平滑的 Smoothstep 过渡权重：

$$
t = \text{clamp}\left(\frac{d - a}{b - a},\; 0,\; 1\right), \quad M = t^2(3 - 2t), \quad I_{out} = M \cdot I_{tile} + (1 - M) \cdot I_{base}
$$

式子里的 $d$ 是当前像素到裁片边界的距离，区间 $[a, b]$ 就是过渡带。典型羽化宽度大概在 `32 px` 左右，实际操作时根据局部纹理复杂度和物体边缘微调。羽化带太窄，接缝处会像贴了一张膏药；拉得太宽，原画布和新裁片两层细微结构叠在一起，又会产生虚影和重影。

![Smoothstep 柔边融合权重曲线与 32 px 典型羽化带示意图](assets/zh/fig5_smoothstep_blend.png)
*图 5：Smoothstep 柔边融合权重曲线与 `32 px` 典型羽化带示意图*

如果想把本地合成引擎再往精里做一层，可以把单层羽化升级成 **Laplacian Pyramid Blending（拉普拉斯金字塔多频段融合）**：低频层只管曝光、色温和大光影过渡，中频层管五官轮廓和衣褶走向，高频层管发丝、织纹和细微高光。各频段分开融合，边界过渡会比普通 alpha 混合自然得多。

---

## 四、坏词实测反例与八段式模块化 Prompt

聊完工程管线，再聊提示词。很多人做人像修复习惯在末尾挂一长串 `8K, masterpiece, ultra realistic, hyper detailed, sharp focus`，觉得写得越狠图越清；或者反过来怕皮肤糙，顺手加上 `beauty filter, porcelain smooth, glossy dewy shine`。

我拿同一张高清参考图实跑了这两类典型「烂提示词」，放到 100% 局部和正确分层控制并排一对比，差别非常直接：

![同一人物 100% 局部皮肤质感与高光控制四象限实测对照：上排正例分层控肤 vs 下排坏 Prompt 诱发的过锐干砾颗粒感与油腻塑料感](assets/zh/fig6_skin_quadrant.png)
*图 6：同一人物 100% 局部皮肤质感与高光控制四象限实测对照（上排为面部定妆与颈部自然皮纹正例，下排为同参考图实跑出的两类日常坏 Prompt 反例）*

看图 6 下排两张实测反例就懂了：

- **左下（过锐粗糙与干砾颗粒感）**：堆砌 `8K, masterpiece, ultra realistic, hyper detailed, sharp focus` 之后，模型没有收到具体的物理材质约束，只能靠强行拉高局部微对比交差，脸颊立刻浮出明显的噪点颗粒、毛孔发糙，把原本细腻的定妆粉感毁得一干二净；
- **右下（油腻塑料蜡感）**：套用 `beauty filter, porcelain smooth, glossy dewy shine` 之后，皮肤微纹理被一刀切抹平，颧骨和鼻梁泛出失真的镜面塑料油光，人瞬间变成蜡像。

反观上排两张合格正例，好照片的皮肤质感本来就是**分层**的：化了妆打粉底的脸（左上），在侧光下保留极克制的柔雾粉感微纹理、眼下细褶和真实泪痣，高光柔和收束；下颌以下的颈部、锁骨和手臂（右上）则独立保留自然身体皮纹与光影过渡，绝不把面部粉底的平滑度照搬到全身。

真正稳定出片的提示词写法，是**八段式模块化结构**，把任务、参考图权威、身份锁定、几何约束、具体材质、光学逻辑、伪影禁用和输出要求拆开写清楚：

```text
TASK
+ REFERENCE AUTHORITY
+ IDENTITY PRESERVATION
+ GEOMETRIC CONSTRAINTS
+ MATERIAL-SPECIFIC DETAIL
+ LIGHTING AND OPTICS
+ ARTIFACT PREVENTION
+ OUTPUT REQUIREMENTS
```

下面这几套英文模板都是我在实操里反复调顺、可以直接拷进工作流的底稿，用的时候按画面实际情况做加减就行。

### 1. 人脸一致性基础模板

```text
Perform faithful photographic restoration of this
exact reference image.

Preserve the original person's identity, facial
geometry and natural asymmetries.

Match the exact face width, cheek fullness,
jawline, chin length, eye spacing, eyelid folds,
eyebrow shape, nose bridge, nostril width,
lip contours and mouth corners.

Preserve the original gaze direction, head angle,
expression, smile and degree of tooth exposure.

Do not enlarge the eyes, narrow the jaw,
reshape the nose, alter the age or apply
beautification filters.

Maintain the existing camera perspective,
framing, lighting direction and depth of field.
```

有个很关键的小动作：每次下锅前，先盯着原图看十秒，挑出这张脸上最容易被模型改坏的一两个神态或辨识锚点补进去。比如原图人物脸颊有颗小泪痣，或者镜子自拍里是「微微眯眼看手机、放松微张略露上牙的笑」，就专门把这几条写进去；可要是手里是一张冷脸闭嘴的棚拍照，千万别无脑把笑容描述也复制过去，不然模型真会强行掰出个笑脸来。

### 2. 皮肤质感分层模板：面部定妆 vs 身体自然肤质

**面部定妆英文模板：**

```text
Finely milled translucent setting powder over
a thin, natural layer of foundation.

Soft satin-matte skin finish with delicate
tonal variation visible through the makeup.

Extremely subtle natural skin microtexture
visible under grazing light.

Retain delicate under-eye folds, fine lip
lines and natural transitions around the
nose and cheeks.

Soft restrained highlights, realistic
subsurface color variation and smooth
tonal roll-off.

No enlarged pores, no artificial stippling,
no coarse grain, no greasy specular glare,
no waxy skin, no porcelain smoothing,
no invented freckles or blemishes.
```

**身体区域（颈部、锁骨、手臂、肩膀、手部）单独英文模板：**

```text
Natural fine skin texture on the neck,
collarbone, arms, shoulders and hands, with
subtle variations in skin tone and realistic
light response.

Preserve delicate skin folds around joints
and natural anatomical transitions.

No exaggerated pores, no artificial grain,
no excessive skin smoothing.
```

### 3. 眼睛、睫毛、眉毛与发丝模板

```text
Preserve the exact original iris diameter,
pupil position and gaze direction.

Retain physically coherent catchlights
matching the existing light sources.

Resolve individual tapered eyelashes with
natural variation in length, spacing and
direction.

Fine eyebrow hairs following their existing
growth pattern.

Resolve grouped hair strands with individual
fine flyaways, original hairline, natural
strand separation and realistic focus falloff.

No glassy eyes, duplicated catchlights,
artificially thick lashes, wire-like hair
or sharpening halos.
```

顺手提醒一句：千万别动不动在 Prompt 里要求「增加明亮眼神光」。很多暗光环境或者室内抓拍里，人物面前根本没有环形灯，硬塞进去两颗亮闪闪的假高光，光学逻辑一破，人眼一眼就能看出这是 AI 假图。

### 4. 服饰与饰品材质词库（按需挑选，切忌全塞）

衣服和饰品最怕模型自由发挥，比如把提花织纹画成廉价印花，或者把针织衫修出摩尔纹。写材质提示词的原则是「画面里有什么就挑什么」，别把九种材质一股脑全塞进去互相串扰：

| 材质 | 正向锚点词 | 必须拦住的失真 |
| --- | --- | --- |
| 棉布 | `fine woven cotton, visible warp and weft` | 砂纸状粗颗粒 |
| 丝绸 | `directional soft sheen, flowing folds` | 塑料反光 |
| 缎面 | `anisotropic highlights, smooth satin weave` | 金属质感 |
| 提花 | `tone-on-tone woven motifs, subtle relief` | 用平面印花替代真实织纹 |
| 针织 | `connected yarn loops, consistent gauge` | 摩尔纹、纹路断裂 |
| 蕾丝 | `continuous openwork pattern, stitched edges` | 随机穿孔、擅自删掉内衬 |
| 珍珠 | `soft nacreous reflection, contact shadows` | 珠子重复粘连、断链 |
| 皮革 | `natural fine grain, precise stitching` | 夸张龟裂纹 |
| 亮片 | `individually attached sequins` | 全局闪粉噪点 |

挑四个最容易修坏的复杂材质，贴上实测好用的完整片段，碰到同类衣服可以直接取用：

**提花礼服：**

```text
Resolve the original ivory-on-ivory floral jacquard woven texture.
Preserve the exact motif scale, fabric weight, seam placement, folds and silhouette.
The woven pattern follows the curvature and tension of the fabric.
Subtle directional sheen reveals the weave without introducing printed patterns, extra embroidery, sequins or decorations.
```

**蕾丝：**

```text
Preserve the exact lace motif, openwork geometry, scalloped edges, stitching, underlying lining and original opacity.
The lace pattern must remain continuous across folds and curved surfaces.
Do not invent new openings, remove existing backing or alter the garment construction.
```

**针织：**

```text
Resolve individual connected yarn loops with consistent stitch size, rib direction and realistic textile thickness.
The knit stretches naturally along actual tension points and compresses at folds.
No disconnected stitches, repeated artificial texture, moiré or oversharpened fibers.
```

**珍珠：**

```text
Preserve the exact number of strands, bead arrangement, clasp and pendant geometry.
Individual pearls show subtle nacreous reflections and small highlights consistent with the existing light sources.
Natural contact shadows between adjacent pearls, without duplication or deformation.
```

---

## 五、生成与审查解耦：本地 1:1 实像素切片验收

一张图修完，在手机小屏或者 AI 聊天窗口里扫一眼就宣布大功告成，踩雷概率极高。

这里有个很多人没意识到的隐藏陷阱：**绝大多数 AI 聊天窗口和多模态视觉接口，默认都会把大图压到长边 `≤ 1024 px` 再展示或送检**。在缩略图里，轻度塑料蜡皮、发际线锐化白边、马海毛断纱、珍珠包柄穿模全被压缩糊平了，你以为过了，发到大屏或交付给客户一眼穿帮。

真正靠谱的验收必须把「生成」和「审查」拆开，并且在本地原图上切出 `512–1024 px` 的 1:1 原像素切片，按三个尺度逐块过检：

1. **Fit to screen（整图适配）**：先看整体第一眼像不像本人，姿态、衣服大形和全局光影有没有跑偏。
2. **100% 实像素（1 图像像素 = 1 显示像素）**：逐块检查妆感、泪痣、睫毛、发际线、织纹、手部交互和拼接带；如果接了多模态模型做自动 QA，也必须喂这种本地裁好的 1:1 切片，不能直接喂整张大图。
3. **200% 诊断尺度**：专门抓肉眼在 100% 容易漏掉的脏东西，比如微弱重影、发际线锐化白边（halo）和周期性重复伪影。

![scripts/inspect_hd.py 100% 实像素质检切片实录：左侧整图缩略图，右侧 4 块 560×420 1:1 原像素切片](assets/zh/fig_qa_slices.png)
*图 7：本地 [`scripts/inspect_hd.py`](../scripts/inspect_hd.py) 对一张 `2160 × 3840`（`10.32 MB` 无损 PNG）切出的 4 块 `560 × 420` 1:1 原像素质检切片实录*

像图 7 这样，我把本地验图写成了仓库自带脚本 [`scripts/inspect_hd.py`](../scripts/inspect_hd.py)。不管是按预设区域一键切脸部/上身/下身，还是指定坐标切眼部、发际线、针织蕾丝和手包交互，甚至顺手算分区像素覆盖率 $q$，四条命令直接跑完：

```bash
# 按预设区域快速切 1:1 原像素质检片
python3 scripts/inspect_hd.py --file final.png --out-dir /tmp/hd_qa --presets face,upper,lower

# 指定精确坐标切重点区域（格式：宽x高+x+y）
python3 scripts/inspect_hd.py --file final.png --out-dir /tmp/hd_qa --rois 560x420+840+330 560x420+880+1040

# 一键把 4 块 1:1 原像素切片拼成 2×2 无损质检总览图
python3 scripts/inspect_hd.py --file final.png --presets face,upper,lower,center --contact-sheet /tmp/qa_sheet.png

# 快速核算单块裁片的区域采样覆盖率 q
python3 scripts/inspect_hd.py --coverage 900 1200 1536 2048 1.5
```

切片导出来以后，每次出片都按这份 **12 项必检清单** 逐条打勾：

1. **五官一致性**：脸型、眼距、鼻翼、嘴角、下巴有没有走形
2. **神态与视线**：眼睛开合度、视线落点、笑容弧度和露齿程度是否一致
3. **面部妆感**：有没有粗大毛孔、蜡像感或莫名其妙的油光
4. **眼睛和睫毛**：有没有双虹膜、重复高光或者睫毛糊成一坨
5. **头发与发际线**：发束自不自然，有没有像铁丝一样僵硬的线条和锐化白边
6. **身体肤质**：手臂和肩颈有没有留住自然皮纹，有没有磨成塑料
7. **手部与交互**：手指数量、指甲形态、握持动作和前后遮挡合不合理
8. **服装结构**：领口、袖长、衣长、缝线和褶皱走向准不准确
9. **面料与饰品**：织纹连不连续，珍珠、纽扣和吊坠有没有变形或断链
10. **融合区域**：过渡带里有没有硬接缝、双影、局部色差或锐度突变
11. **背景和构图**：景深过渡自不自然，主体范围和空间透视对不对
12. **最终文件**：重新打开实际要交付的成片文件，亲自核对一遍分辨率、文件体积和 100% 清晰度

下面这 **7 条是一票否决红线**，只要命中任意一条，不管其他地方修得有多惊艳，都不能靠总分高蒙混过关，直接打回返工：

- 明显不像原人物，或者笑容、视线、嘴巴开合度变了
- 衣服款式、领口、内衬或袖长出现未经要求的改动
- 手指粘连、穿模、多指，或者珍珠、项链、耳饰结构错乱
- 头发边缘出现明显锐化白边，或者「脸很清、头发衣服全糊着」
- 皮肤冒出明显人工粗颗粒，或者糊成油腻蜡感
- 肉眼能看到拼接线或局部重影
- 文件尺寸和 MB 数翻倍了，放大却看不到新增的连贯视觉细节

---

## 六、一线实战的 4 条关键经验

前面讲的语义切块、配准融合是处理低清老图的重武器。但在日常新生图、4K 全身换装和视频制片里，并不是每张图都值得兴师动众切三块再拼。这四条是我真金白银跑出来的一线实战经验，用上能直接省掉一半废片和返工时间。

### 1. 什么时候原生 4K 一次直出就够，什么时候才必须切块？

很多人问：是不是所有高清人像都得切块？不是。关键看**分给脸部的有效像素宽不宽**。

在 9:16 竖屏全身构图里，人脸高度往往只占整个画面的 `12%` 左右。整图降一档分辨率，分到脸上的像素面积直接缩水 4 倍：

- **`720P` 视频底片**：脸宽只有 `~135 px`，眼线发糊、泪痣几乎消失，神态偏软，看着已经有点像换人；
- **`2K (1152 × 2048)` 整图**：脸宽大约 `~215 px`，缩略图看着挺清，一旦放大到 100%，睫毛和唇纹立刻发软；
- **原生 `4K (2160 × 3840)` 整图**：脸宽拉到 `~400 px`，有效像素面积直接是 2K 的 4 倍，配合模块化 Prompt，单次直出就能把泪痣、单根睫毛、发际线碎发和衣服织纹一次锁死。

所以实战分水岭非常清晰：

- **优先一次原生 4K 直出**：做新生图、半身/中景写真，或者全身照直接开原生 4K 能让目标脸宽达到 `≥ 350 px`（常见 `350–500 px`）时，直接一次直出过检，彻底省掉切块拼缝风险；
- **必须进语义分区过采样重建**：处理低清老图修复、或者极远景自拍（原图人脸 `< 220 px`），单次整图预算撑不起细节，就老老实实走第二节的语义切块，把核心区采样覆盖率 $q$ 控在 `1.0` 以上。

### 2. 多角度角色一致性的狠招：「单张高清正面大头 + 去头全身三视图」

如果你要做连续多套换装写真，或者角色一致的短视频，常规做法是先画一张角色母表：左边放一张大头照，右边并排摆正、侧、背全身三视图。

但实测里，这种**「带头全身三视图」反而极其容易把脸拉糊**。原因很反直觉：全身三视图里，正面和侧面那两个小人头在整张母表里往往只有几十像素宽。原生高分辨率生图模型和视频模型在读取参考图时，会同时对图里所有「人脸区域」采样取平均，几十像素的模糊小脸直接把旁边的高清大头特写一起拖糊，结果就是全身景别里泪痣消失、眼距漂移、远景越看越不像本人。

解法简单粗暴但奇效：**把正、侧全身图上的头部干脆裁掉**。像下面图 8 右半边这张 `3840 × 2160` 实拍角色母表一样，左侧只放**唯一一张高像素正面大头特写**做脸部权威，右侧的无头正、侧、背三视图只负责锁身材比例、基础穿搭和背面发型。实测换用这种母表之后，无论是 4K 全身换装还是多镜头视频，脸部锐度和相似度直接上一档。

![一线实战两条硬经验实拍对照：左为 9:16 全身景别 720P vs 2K vs 4K 脸部像素密度实测，右为 3840×2160 单高清大头加无头三视图锁脸母表](assets/zh/fig_2k_vs_4k_and_sheet.png)
*图 8：一线实战两条硬经验实拍对照（左半为 9:16 全身景别下 720P / 2K / 原生 4K 的脸部像素密度差距，右半为「唯一高清正面大头 + 去头全身三视图」锁脸角色母表拆解）*

### 3. 双轨文件策略，顺手防住第三方 API 静默压缩

本地和线上千万别共用同一个文件规格，我现在的标准做法是**双轨存图**：

- **本地归档轨**：永存原生 4K 无损 PNG（通常 `9–11 MB`），所有 100% 切片质检和最终交付全基于这份无损原件；
- **跨平台传输轨**：需要把参考图喂给第三方 API 或多图视频工作流时，在本地用 `Lanczos` 另导一份 `2×` 目标分辨率的高质轻量副本（控制在 `600–900 KB` 左右），既能保住超采样锐度，又能避免文件太大触发上传超时或被中转平台静默乱压。

顺带补一条极易中招的暗坑：**通过第三方 API 或中转渠道上传参考图时，务必在客户端本地校验上传前后的字节大小、宽高尺寸和解码像素**。不少中转链路会在你完全不知情的情况下悄悄把上传图压糊一道，进料先毁了，后面花再多算力、写再细的提示词，都是在帮糊图擦屁股。

### 4. 做换装卡点视频，绝不要让视频模型「边换装边演戏」

如果你后面还要把这些高清人像做成换装卡点视频，千万别把「人物原图 + 空场景图 + 平铺服装图」直接打包塞进视频模型，指望它在一个镜头里同时完成换衣服、保身材、锁脸和做动作。结果大概率是衣服穿模、脸糊成一团。

稳妥的制片链路一定是两步拆开：先用高精生图把每一套造型、带着标志动作的 **4K 实穿定妆照** 拍稳，每一张过完 100% 切片验脸之后，再送进原生 `720P` 视频模型去动起来（顺便核对一下视频接口默认参数，严防踩进默认先出 `360P` 底片再算法放大的陷阱）。

---

## 七、生产管线架构、三大场景 SOP 与有效交付成本

手动敲坐标、跑融合、核清单，修一两张图还行；真要长期稳定出片，就得把这套审美偏好和工程规矩固化成一套可复用的超清生产管线。

拆架构时，最值得做的一步是**把业务流程和底层生图模型解耦**。整条管线拆成职责单一的模块：意图解析、参考图角色管理、原图几何分析、动态切块规划（`tile-planner`）、材质提示词拼装（`prompt-builder`）、模型适配层（`provider-adapter`）、配准校色、遮罩融合、独立视觉 QA 和最终 PNG 导出校验。

解耦有个非常现实的好处：不同时代模型吃的参数完全不一样。不要把传统扩散模型那套 `CFG`、`Steps`、`Denoise` 习惯生搬硬套到新一代原生高分辨率参考图编辑模型接口上。模型适配层单独包一层，以后换更强的新模型时，前面切块、提示词和后面配准验收的逻辑一行都不用重写。

![可复用的全自动人像超清生产管线架构](assets/zh/fig7_production_architecture.png)
*图 9：可复用的全自动人像超清生产管线架构（模型适配层解耦 + 独立视觉 QA）*

落地到日常高频需求，其实就对应三种标准 SOP：

- **场景 A：原图超高清修复**
  读原图，先去黑边建立几何基准，单次高质量整图生成打底；检查细节不足的区域，回到原图按语义独立裁片重建；走局部配准、低频校色和柔边融合；100% 切片验收过关后导出独立 PNG。
- **场景 B：参考图换装（两阶段法）**
  千万别指望一步到位又换装又超清。第一阶段只解决款式、身材适配、手部遮挡和衣料大结构，在指令里把 `Reference 1`（人物身份、姿态、环境）和 `Reference 2`（服装设计与材质）权责彻底隔离，严禁把衣服模特的脸和体型混进原人物；等大形稳了，如果单次原生 4K 仍撑不起局部织纹，第二阶段再切块做局部高清化，并把原服装参考图和成片并排核对细节。
- **场景 C：单人写真与高精人像重绘**
  先锁死人物身份和面部自然不对称特征，再把构图、姿态、表情、环境和服装结构模块化填进去；全身景别优先原生 4K 直出并搭配「单高清大头 + 去头三视图」角色母表，最后验收紧盯合焦平面全局清晰度一致。

顺便说一下怎么衡量这套工程做法值不值。我把从简到繁的方案拆成 A 到 F 六组对照过：

- **A**：整图高质直出
- **B**：整图 + 普通插值放大
- **C**：整图 + 脸部单块重建
- **D**：整图 + 脸、身、衣多块重建
- **E**：语义分区 + 局部配准校色融合
- **F**：在 E 的基础上加上独立视觉 QA 与打回返工

很多人一听要切块、要多次调模型、还要切片质检返工，第一反应是「这也太费钱了」。真算生产账，不能只看单次调用便宜几毛钱，得算**有效交付成本**：

$$
\text{有效交付成本} = \frac{\text{全部生成与返工费用}}{\text{通过验收的成片数量}}
$$

单次生成便宜，但跑十张废九张、脸和衣服全跑偏，真正能交出去的那一张分摊下来反而贵得多。能原生 4K 一次直出的场景绝不折腾切块，必须修老图时把返工收敛在局部单块上，综合成本才是最低的。

---

## 八、在本仓库中直接使用（`ultra-hd-portrait-skill`）

看懂原理是一回事，真修图时每次翻文章抄 Prompt、手算覆盖率 $q$、敲命令切验图，还是太麻烦。本仓库已经把上面整套方法论、材质词库、分区验图红线和本地 1:1 切片脚本整理成了一套与底层生图模型解耦的纯英文开源 Skill，可以直接安装或取用。

按你平时用的工具，有三种上手方式：

**1. Claude Code / Codex / Cursor 等支持 Agent Skills 的工具**

终端直接安装：

```bash
npx skills add Undertone0809/ultra-hd-portrait-skill
```

**2. 手动克隆安装**

把仓库拉到本地对应的 skills 目录里即可自动识别：

```bash
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git
```

放到 `~/.claude/skills/ultra-hd-portrait`、`~/.codex/skills/ultra-hd-portrait` 或 `~/.agents/skills/ultra-hd-portrait` 下（按你使用的客户端选对应目录）。

**3. 网页端用户（ChatGPT / Gemini / Claude 网页版）**

不用命令行也没关系，直接下载本仓库的 [`SKILL.md`](../SKILL.md) 和 `references/` 下的文档，放进对话或 Project 知识库里即可生效。

仓库内直接打包了 4 个现成组件：

1. **[`SKILL.md`](../SKILL.md)**：主流程与轻量偏好引导。启动时会用极短的选项帮你定好任务类型（`Restore / Wardrobe / Portrait / Redraw`）、定妆或素颜肤质、画面比例与分辨率档位，也可以直接按默认开跑。
2. **[`references/prompt-modules.md`](../references/prompt-modules.md)**：前面讲的 8 模块 Prompt 积木和 11 类服饰/材质锚点库，按画面内容直接拼装。
3. **[`references/regional-hd-and-qa.md`](../references/regional-hd-and-qa.md)**：语义分区覆盖率计算规则，以及 8 个核心区域的 100% 验收红线清单。
4. **[`scripts/inspect_hd.py`](../scripts/inspect_hd.py)**：本文图 7 实测同款本地验图脚本，只要本机有 Python 3 和 `ffmpeg`/`ffprobe` 就能直接跑 1:1 实像素切片、一键拼出 2×2 无损质检总览图（`--contact-sheet`）以及核算覆盖率 $q$，不用额外装 Python 第三方包。

---

写到最后，把前面这些坐标、公式、参数、脚本和词库都剥掉，判断一张超清人像成没成的标准其实很朴素。点开 100% 实像素，眼睛里有合乎光线的光学细节，头发有自然的发束与飞丝，皮肤分得清面部的定妆粉感和身体的自然皮纹，衣服看得见真实的织造结构，而所有这些细节都老老实实服从原图原本的长相、神态、身材、服饰和光线。像素再大、体积再重，只要放大看站不住脚，或者把人修成了另一张脸，这一轮就算白跑。
