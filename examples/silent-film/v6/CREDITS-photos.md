# v6 实拍底图来源与许可（2027-01-01 晚）

> 原则：**实拍优先，能用实拍就用实拍**；只有主体是虚构的（卡面 / 概率公示 UI / 金卡 / 排班表）才用生成图。
> v6 在 v5 基础上**全部重做「夜化」**（四步：Brightness 0.28–0.34 → Contrast 1.26–1.30 → Color 0.40–0.55 → `multiply` 冷色 (140,170,215)；不用 blend，保黑位），并换掉带患者脸的病床图。
> 实拍由 `scripts/photo_search.py` 从维基共享资源检索（CC0 / PD / CC BY）。CC BY 2.0 两张需在发布简介或片尾署名：
> `图：Shixart1985 / CC BY 2.0 / Wikimedia Commons（已裁切调色）`　`图：Billie Grace Ward / CC BY 2.0 / Wikimedia Commons（已裁切调色）`

## 一、实拍（7 张底图 / 来自 6 张 Commons 原图 / 覆盖 17 个镜头）

| v6 文件 | 用在 | 原图（Commons） | 作者 | 许可 | 改动 |
|---|---|---|---|---|---|
| `n-bed.jpg` | 差一点 S0 02:14、S19 问句、S20 回扣 | [Woman sitting in the bed in the morning, drinking coffee and scrolling through her phone.jpg](https://commons.wikimedia.org/wiki/File:Woman_sitting_in_the_bed_in_the_morning,_drinking_coffee_and_scrolling_through_her_phone.jpg) | Shixart1985 | **CC BY 2.0** | 裁到手机+手（0.30,0.60,fw.50）、夜化（B.34 C1.30 S.55 冷色乘） |
| `n-morning.jpg` | 差一点 S13、S21 落版、S22 尾 | 同上 | Shixart1985 | **CC BY 2.0** | 裁全幅（.40,.55,.92）、暖晨调（B.55 C1.18 S.80 暖色乘） |
| `n-room.jpg` | 值班 S0 23:00、S5 倦怠三词 | [Hospital room – Panorama (Oliksiy Yakovlyev via Poly Haven).jpg](https://commons.wikimedia.org/wiki/File:Hospital_room_%E2%80%93_Panorama_(Oliksiy_Yakovlyev_via_Poly_Haven).jpg) | Oliksiy Yakovlyev | CC0 | 裁 16:9、夜化（B.30 C1.28 S.45） |
| `n-corr.jpg` | 值班 S2 18 小时、S6、S12 走廊 | [Corridor on the second level - NÄL hospital 1.jpg](https://commons.wikimedia.org/wiki/File:Corridor_on_the_second_level_-_N%C3%84L_hospital_1.jpg) | W.carter | CC0 | 裁 16:9、夜化（B.32 C1.30 S.40） |
| `n-coat.jpg` | 值班 S3 对比条、S7 代价、S10 一个人 | [Doctor in a clinic smiling while wearing glasses and a white coat with a stethoscope around her neck.jpg](https://commons.wikimedia.org/wiki/File:Doctor_in_a_clinic_smiling_while_wearing_glasses_and_a_white_coat_with_a_stethoscope_around_her_neck.jpg) | Shixart1985 | **CC BY 2.0** | 裁到胸口（.46,.62,.50，去掉脸与手）、夜化（B.30 C1.30 S.50） |
| `n-emptybed.jpg` | 值班 S11 最长的一个班、S14 落版、S15 尾 | [Hospital Bed 2011.JPG](https://commons.wikimedia.org/wiki/File:Hospital_Bed_2011.JPG) | Blogotron | CC0 | 裁 16:9、夜化（B.28 C1.30 S.40） |
| `n-city.jpg` | 值班 S13 评论区 | [The view from my hospital room. (38350599366).jpg](https://commons.wikimedia.org/wiki/File:The_view_from_my_hospital_room._(38350599366).jpg) | Billie Grace Ward | **CC BY 2.0** | 裁 16:9、微压（B.72 C1.10 S.85 暖色乘） |

**弃用（v5 用过，v6 不再用）**：`real-ward09`（病床+护士+患者，患者面部被打码方块仍可辨认，画面太杂）——改用空病床 `n-emptybed` 与窗外夜景 `n-city`。

## 二、生成图（4 张 / 覆盖 15 个镜头）—— 它们是「虚构物」，没有对应实拍

| 文件 | 用在 | 为什么只能生成 |
|---|---|---|
| `pull-cards.jpg` | 差一点 S2 十连、S6、S9、S11 | 抽卡游戏的卡面美术是虚构的，真实图库只有扑克牌（语义不符）；游戏截图涉版权不能用 |
| `pull-screen.jpg` | 差一点 S1、S4、S7、S10、S12、S17 | 概率公示 / 抽卡记录界面不存在于现实，且游戏 UI 有版权 |
| `pull-gold.jpg` | 差一点 S8 锚词屏、S15 | 金卡是虚构物件 |
| `ward-roster.jpg` | 值班 S1「24 格」、S9「那个名字」 | 排班表内容为虚构（含后续 24 格阵的底纹），实拍排班表会带真实姓名/医院信息 |

**覆盖统计**：两条片共 39 镜。**实拍 17 镜**（差一点 5：S0/S13/S19/S21/S22；值班 12：S0/S2/S3/S5/S6/S7/S10/S11/S12/S13/S14/S15）；**生成 15 镜**（差一点 13 镜、值班 S1/S9）；**纯纸面/纯字 7 镜**。

## 三、看过但没用的备选（可随时替换）

- `Poker casino card game.jpg`（dutchman1887, CC0）扑克牌+筹码实拍
- `Hand of cards.jpg`（Nayuki, CC BY 2.0）手持扑克实拍
- `Boy holding a smartphone with purple screen.jpg`（Shixart1985, CC BY 2.0）紫色屏幕光
- `Smartphone display screen.jpg`（Skitterphoto, CC0）手机锁屏特写
- `Hereford at dawn.jpg`（JuxtaposedJacob, CC0）城市清晨
- `Hospital room ubt.jpeg`（Tomasz Sienicki, PD）老式病房
- `Empty Beds in Ward of Hospital, Minneapolis Health Department.jpg`（City of Minneapolis Archives, CC BY 2.0）
- `Hospital bed made by schroder.jpg`（Fatiens, CC BY 4.0）
- `At the hospital (32168312191).jpg`（See1,Do1,Teach1, CC BY 2.0）走廊木质门
- `Banská Bystrica - FNsP FDR - interiér -005.jpg`（Ladislav Luppa, CC0）病房门口

检索命令：`python3 /root/vibe-video-deepseek/scripts/photo_search.py "<英文词>" -n 12`（默认只列 CC0/PD/CC BY）。
