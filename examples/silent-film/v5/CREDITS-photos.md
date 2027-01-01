# v5 实拍底图来源与许可（2027-01-01）

> 原则：**实拍优先，能用实拍就用实拍**；只有主体是虚构的（卡面 / 概率公示 UI / 金卡 / 排班表）才用生成图。
> 实拍由 `scripts/photo_search.py` 从维基共享资源检索（CC0 / PD / CC BY），按镜头裁切（16:9 → 2400×1371）并在图里调色（压暗 + 冷/暖调）。
> CC BY 2.0 三张需在发布简介或片尾署名「作者 · 许可 · 来源」；CC0 不强制，仍列出。

## 一、实拍（6 张 / 覆盖 17 个镜头）

| v5 文件 | 用在 | 原图（Commons，点开看许可） | 作者 | 许可 | 改动 |
|---|---|---|---|---|---|
| `real-bed11-night.jpg` | 差一点 S0 02:14、S19 问句 | [Woman sitting in the bed in the morning, drinking coffee and scrolling through her phone.jpg](https://commons.wikimedia.org/wiki/File:Woman_sitting_in_the_bed_in_the_morning,_drinking_coffee_and_scrolling_through_her_phone.jpg) | Shixart1985 | **CC BY 2.0** | 裁到手机+手、压暗 0.52、叠 24% 冷蓝 |
| `real-morning11.jpg` | 差一点 S13、S21 落版、S22 尾 | 同上 | Shixart1985 | **CC BY 2.0** | 裁到手机+杯子（留左暗）、压暗 0.92、微暖 |
| `real-room06.jpg` | 值班 S0 23:00、S5 倦怠三词 | [Hospital room – Panorama (Oliksiy Yakovlyev via Poly Haven).jpg](https://commons.wikimedia.org/wiki/File:Hospital_room_%E2%80%93_Panorama_(Oliksiy_Yakovlyev_via_Poly_Haven).jpg) | Oliksiy Yakovlyev | CC0 | 裁 16:9、压暗 0.62、降饱和 0.72、冷调 |
| `real-corr04.jpg` | 值班 S2 18 小时、S6、S12 走廊 | [Corridor on the second level - NÄL hospital 1.jpg](https://commons.wikimedia.org/wiki/File:Corridor_on_the_second_level_-_N%C3%84L_hospital_1.jpg) | W.carter | CC0 | 裁 16:9、压暗 0.68、冷调 |
| `real-coat12.jpg` | 值班 S3 对比条、S7 白大褂、S10 | [Doctor in a clinic smiling while wearing glasses and a white coat with a stethoscope around her neck.jpg](https://commons.wikimedia.org/wiki/File:Doctor_in_a_clinic_smiling_while_wearing_glasses_and_a_white_coat_with_a_stethoscope_around_her_neck.jpg) | Shixart1985 | **CC BY 2.0** | 裁到胸像以下（去脸）、压暗 0.72、冷调 |
| `real-ward09.jpg` | 值班 S11 最长的一个班、S13、S14 落版、S15 | [Medical Care and Compassion in a Hospital Bed provided by Nova Ukraine.jpg](https://commons.wikimedia.org/wiki/File:Medical_Care_and_Compassion_in_a_Hospital_Bed_provided_by_Nova_Ukraine.jpg) | NUSF | CC0 | 裁 16:9、压暗 0.62、冷调 |

**署名写法（CC BY 2.0）**：`图：Shixart1985 / CC BY 2.0 / Wikimedia Commons（已裁切调色）`

## 二、生成图（4 张 / 覆盖 14 个镜头）—— 它们是「虚构物」，没有对应实拍

| 文件 | 用在 | 为什么只能生成 |
|---|---|---|
| `pull-cards.jpg` | 差一点 S2 十连、S6、S9、S11、S20 | 抽卡游戏的卡面美术是虚构的，真实图库只有扑克牌（语义不符）；游戏截图涉版权不能用 |
| `pull-screen.jpg` | 差一点 S1、S4、S7、S10、S12、S17 | 概率公示 / 抽卡记录界面不存在于现实，且游戏 UI 有版权 |
| `pull-gold.jpg` | 差一点 S8 锚词屏、S15 | 金卡是虚构物件 |
| `ward-roster.jpg` | 值班 S1「24 格」、S9「那个名字」 | 排班表内容为虚构（含后续 24 格阵的底纹），实拍排班表会带真实姓名/医院信息 |

**覆盖统计**：两条片共 39 镜（差一点 23 + 值班 16）。**17 镜用实拍底图**（差一点 5：S0/S13/S19/S21/S22；值班 12：S0/S2/S3/S5/S6/S7/S10/S11/S12/S13/S14/S15），**15 镜用生成底图**（全部是抽卡卡面 / 手机 UI / 金卡 / 排班表——虚构物；差一点 13 镜、值班 S1/S9 两镜），其余 7 镜是纯纸面或纯字（无底图）。S8「差一点」锚词屏（金边取景框）是生成图戏份最重的一镜，因为金卡本身不存在实物。

## 三、看过但没用的备选（可随时替换）

- `Poker casino card game.jpg`（dutchman1887, CC0）扑克牌+筹码实拍
- `Hand of cards.jpg`（Nayuki, CC BY 2.0）手持扑克实拍
- `Boy holding a smartphone with purple screen.jpg`（Shixart1985, CC BY 2.0）紫色屏幕光
- `Smartphone display screen.jpg`（Skitterphoto, CC0）手机锁屏特写
- `Hereford at dawn.jpg`（JuxtaposedJacob, CC0）城市清晨
- `Hospital room ubt.jpeg`（Tomasz Sienicki, PD）老式病房
- `A couple sits together on a bed … smartphone.jpg`（Shixart1985, CC BY 2.0）

检索命令：`python3 scripts/photo_search.py "<英文词>" -n 12`（默认只列 CC0/PD/CC BY）。
