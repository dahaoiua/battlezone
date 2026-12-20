# Battlezone 性能优化记录（v1.0.8）

> 目标：解决真机「很卡 + 进游戏几秒屏幕熄灭/死机」。
> 结论先行：**原生绘制总负载 ≈ 每帧 `moveTo/lineTo` 总点数 × 帧率**，这才是主预算。
> v1.0.8 把游戏帧压回 v1.0.4（用户明确认可「流畅」）的实测包线，并加自适应 5fps 兜底。
>
> ⚠️ 本文件旧版（v1.0.6）的结论「PCAP 24→72 是本次卡死修复 / PCAP 调大是唯一杠杆」**已作废**，
> 见下面第 0 节。

## 0. 为什么前两次「修复」没用

同一套 seeded 离线 harness（`E:/tmp/bz-lab/bench.js`，3000 tick 固定输入，统计真实传给 canvas
的 `moveTo/lineTo/stroke`）跑 v1.0.4~v1.0.8 的结果：

| 版本 | 游戏帧 avg 点数 | p90 / p99 / max | 每帧 stroke avg | 单条 stroke 最大 | 真机结果 |
| --- | ---: | --- | ---: | ---: | --- |
| v1.0.4 | **89.8** | 127 / 152 / 160 | 3.90 | 33 | ✅ 流畅（用户认可） |
| v1.0.5（加 2D 复刻） | 125.5 | 180 / 207 / 223 | 5.1 | 36 | ❌ 移动几帧卡死 |
| v1.0.6（PCAP→72，仍有 CTM scale） | 128.4 | — / — / 217 | 2.2 | 84 | ❌ 仍卡死；真机日志 r=35~61ms |
| v1.0.7（去掉 CTM scale，PCAP=72） | 130.6 | 169 / 207 / 213 | 2.25 | 84 | ❌ 不缩了，但特别卡，进游戏几秒死机 |
| **v1.0.8（本版）** | **87.7** | **107 / 133 / 148** | **3.87** | **33** | ⏳ 离线/模拟器全绿，待真机复测 |

真机日志证据（`%APPDATA%\BlueOS Studio\logs\20261220T225858\window1\output_20261220T225859\project.log`）：

- v1.0.7 标题页：22:59:08 启动 → 23:00:03 最后一帧 f275，每 25 帧正好 5.0s（**5fps** 慢刷），
  `r=3~11ms`，稳定跑了 55 秒；23:00:04 出现新的 `BZ boot v1.0.7`（中间没有 `BZ tap`，可能是表冠/按键开局后重启）。
- 换一个视角看：v1.0.7 标题页 `r=3~11ms`，而 v1.0.6 完整 70 秒游戏会话（f1→f550）里
  **每一帧 r=35~61ms**，`s=2~3`、无任何 JS 异常。说明「把 stroke 次数降到 2~3 次/帧」根本没有让绘制变快。
- v1.0.4 与 v1.0.5 的差别只有约 35 点/帧（月亮 21 点、三辆生命坦克 +24 点、雷达/准星 +6 点），
  却正好让平均每帧点数从 ~90 跨到 ~125。v1.0.6/1.0.7 改 PCAP 只是把同样的点数重新分桶：
  **每帧总点数没降**，单条 path 反而从 36 点涨到 84 点。所以「PCAP 越大越好」「PCAP 24 是根因」都不成立。
- v1.0.7 去掉 CTM scale 确实解决了画面压扁，并把标题页帧耗时从 ~50ms 降到 3~11ms；
  但游戏帧仍是 130.6 点/帧 @10fps（标题是 138 点/帧 @5fps，每秒负载只有游戏帧的 ~53%），
  进入游戏后每秒绘制量翻倍，仍然越过设备能稳定承受的线。

**可操作的红线（本项目实测拟合）**：每帧总点数平均 ≲ 90、峰值 ≲ 150 @10fps；
单条 stroke ≤ ~35 点（硬上限 100）；每帧 stroke ≤ ~4 次；只用不透明色；style 每帧 beginPath 前重设。
在这套包线内，PCAP=24（最长 trail 19 点 → 单条最多 43 点）即可得到与 v1.0.4 完全相同的分桶特征。

## 1. v1.0.8 的改动（只动绘制，不改玩法/手感/逻辑坐标）

| 项目 | 之前 | 现在 | 每帧省 | 视觉影响 |
| --- | --- | --- | ---: | --- |
| 生命坦克图标 `V_TANK` | 每条命 11 点（7 点车身 + 4 点炮塔舱盖线） | 每条命 7 点（删掉舱盖细线那条 polyline） | 3 条命省 12；5 条命省 20 | 舱盖线屏幕高 <1 逻辑像素，几乎不可辨 |
| 弯月 `V_MOON` | 21 点 | 10 点（RDP 抽稀，保留两尖角与外弧） | 11（可见时） | 屏幕上月亮仅 ~9 逻辑像素宽，肉眼无差别 |
| 雷达 `drawRadar` | 12 段圆环 13 点 + 圆心十字 4 点 | 8 段圆环 9 点，去掉圆心十字 | 8 | 线宽 2.9px 下八边形仍显圆；扫线/blip 保留 |
| 方向提示 LEFT/RIGHT/REAR | 矢量字标签 15~22 点/次（闪显） | 3 点折线箭头（左右）/ 5 点菱形（身后） | 平均 ~8 | 功能保留，更直观；这是后来自加的辅助提示，非原版 HUD |
| `IN RANGE` 文字 | 矢量字标签（闪显） | 删除；进入射界时大准星本来就切 `XCROS1` 形态 | 平均 ~4 | 信息由准星形态表达 |
| HUD 分数 `drawDigits` | 固定 3 位（含前导零）=15 点 | 只画有效位（0~9 分 5 点，10+ 10 点） | 0~10 | 只去掉前导零，个位/十位位置不跳 |
| `PCAP` | 72 | **24** | — | 单条最多 43 点、maxPath 回到 33；stroke ≈3.9 次/帧（= v1.0.4） |
| 自适应降载保险丝 | 无 | 连续 6 帧 `r>40ms` → 仅渲染隔帧做（10fps→5fps），`step(DT)` 仍每 tick 推进，游戏速度不变 | — | 正常不触发；日志 `BZ degrade fps=5 ...` |

合计：游戏帧平均 **130.6 → 87.7 点/帧（-33%）**，p99 207→133，峰值 213→148；
平均 stroke 3.87 次/帧、单条最大 33 点——**每一项都不高于 v1.0.4**（标题页永久只有 5fps，负载 650 点/秒，一直稳定）。
HUD 的弯月、圆雷达、大准星、坦克生命图标、分数、BLOCKED 提示全部保留；3D 模型/玩法/物理一行没动。

## 2. 离线验证（v1.0.4 vs v1.0.8，同一 seeded 输入 3000 tick）

| 指标 | v1.0.4（已证流畅） | v1.0.8 | 结论 |
| --- | ---: | ---: | --- |
| 游戏帧平均点数 | 89.8 | **87.7** | 更低 |
| p50 / p90 / p99 / max | 83 / 127 / 152 / 160 | 88 / 107 / 133 / 148 | 中位略高 5 点，尾部/峰值全面更低 |
| 每帧 stroke avg / max | 3.90 / 7 | 3.87 / 6 | 不高于 v1.0.4 |
| 单条 stroke 最大点数 | 33 | 33 | 相同 |
| 单帧 >100 点的帧占比 | 27.4% | 18.0% | 更少 |
| 超过 100 点的帧 | 有 | 有（p90=107 等），但峰值 148 < v1.0.4 的 160 | 与已证流畅版本同一量级 |

- 脚本：`E:/tmp/bz-lab/bench.js`（临时目录，未入库）；输出格式见 `RENDERING.md` §13。
- harness 里 `Math.random` 固定种子，v1.0.4 与 v1.0.8 跑同一串输入（tap/拖动/表冠/开火），
  因此差异只来自绘制。v1.0.8 的探测日志新增 `p=`（本帧 `moveTo+lineTo` 总点数）便于真机对照。
- 模拟器（watch-square 390×450，Studio 2.2.1）实渲：`blueos-build.js build --debug --device-type watch-square`
  成功生成 `dist/watch-square/debug/com.Kyrin.battlezone.debug.1.0.8.rpk`；截图确认标题、游戏、
  表冠推进后的画面（弯月/八边雷达/大准星/坦克生命/分数/山脉障碍）都正常。模拟日志：
  标题 `s=4~6 p=94~147 r=4~8ms`，游戏 `s=4~5 p=89~106 r=4~10ms`，无 `BZ ERR`、无 `BZ degrade`。

## 3. 自适应兜底（防再次死机）

```js
var SLOW_FRAME_MS = 40;       // 真机：流畅帧 r≈3~11ms，卡顿帧 r≈35~61ms
if (!SLOWMODE && G.mode === 1) {
  if (took > SLOW_FRAME_MS) { if (++SLOWCNT >= 6) { SLOWMODE = true; /* 日志 BZ degrade */ } }
  else SLOWCNT = 0;
}
// SLOWMODE 下：隔帧只 step(DT) 不 render；渲染帧才 step+render → 逻辑速度不变、渲染 5fps
```

- 只在 mode=1 评估；新一局 `startGame()` 里复位重测。
- 离线用假慢时钟（每次 `Date.now()` +42ms）验证：第 6 帧触发，40 tick 内渲染 23 帧，
  `G.t` 恰好推进 4.00s（=40×0.1）——游戏速度未被降载改变。
- 静态削减已是主修复；这条只是「万一某台设备/某个场景仍慢，宁可 5fps 也不要死机」的保险丝。

## 4. 没有做的事 / 边界

- **没有降帧率**（游戏仍 10fps、标题 5fps）、**没有降分辨率**（仍 320 buffer × CSS 放大到 466）。
- **没有删**弯月 / 圆雷达 / 准星 / 坦克生命这些原版复刻元素，也没有减 3D 模型与障碍物；
  没动 `OBST_MAX_D`、没动 lineWidth/缓存。
- 离线 harness 只能统计 path 点数/stroke 数，**不能替代真机**。v1.0.8 真机是否彻底不卡/不死，
  以用户装新包后的实际体验和 `BZ f... p=... r=...` 日志为准。
- 以后再加绘制元素：先在 harness 看「平均点数 / p99 / 峰值 / maxPath / strokes」，
  不要只看 stroke 次数，也不要只信「单条 path ≤100 点就安全」。

## 6. v1.0.9 已回退 → v1.0.10（2026-12-21 00:03，用户反馈）

**用户测试 v1.0.9 后的原话**：「改回去吧，一点没流畅，坦克贴脸也看不清了」。

- v1.0.9 把机器人坦克从 24 点缩到 9 点（只剩车体轮廓环 + 一根炮管中线）、普通准星 12→8 点、
  `BLOCKED` 矢量字改成 4 点 ×、雷达碟按距离 LOD——**离线指标全面变低（坦克可见帧 86.8 avg / max 115），
  但用户真机体感是「一点没流畅」，而且坦克贴脸时看不清**。
- 处理：**整版回退 v1.0.9（git revert b2dbcc6），恢复 v1.0.8 的画面**（坦克 19 边模型/24 点、雷达碟始终画、
  `XCROS1` 14 点 + `XCROSS` 12 点、`BLOCKED` 矢量字）。为避免版本号倒退无法覆盖安装，manifest 升到
  **v1.0.10 / versionCode 12**（日志 `BZ boot v1.0.10` / `BZ start v1.0.10`）。代码内容除版本字符串外与 v1.0.8 相同。
- **⚠️ 结论修正**：离线「每帧总点数」模型只解释了 v1.0.4→v1.0.7 的部分现象；把它继续砍 10~20%
  没有带来用户可感知的流畅度提升——说明还有别的瓶颈（或用户设备上的卡顿另有原因）。
  **不要再在没有真机证据的情况下继续砍视觉细节**；后续要先从真机日志/用户复现里找新证据
  （例如：v1.0.10 帧日志的 `p=`、`r=`、是否触发 `BZ degrade fps=5`、掉帧发生的具体场景）。
- 保留 v1.0.8 的自适应降载兜底（正常不触发、不改视觉），作为「万一很慢就 5fps 而不是死机」的保险丝。

## 7. v1.1.0：争取 15fps —— 把静态 HUD 搬出 canvas 到 DOM 图片层

用户（v1.0.10 后）：「还是太卡了，还是优化一下吧，争取15fps」。
前几版只在 canvas 里减点，效果有限；这一版做**结构改动**：

### 7.1 改动

1. **帧率 10→15fps**：`TICK_MS` 100→67ms（`DT=0.067`）。标题 / GAME OVER 仍约 5fps（每 3 tick 画一次 ≈ 201ms）。
2. **准星 + 生命坦克图标搬出 canvas → DOM `<image>`**：
   - `scripts/make_hud_assets.py` 用与 canvas 相同的原版折线生成
     `src/assets/images/hud_cross.png`（XCROSS）、`hud_cross1.png`（XCROS1）、`hud_life.png`（V_TANK）；
   - 模板增加 `<image if="{{crossOn}}" class="hudcross" src="{{crossSrc}}">` 与
     `.lives`（flex 居中）里 `for="{{item in livesArr}}"` 的 `hud_life.png`；
   - `syncDomHud()` 只在状态变化时改数据绑定（进入/离开射界 → `crossSrc`；掉命 → `livesArr`），每帧不做 DOM 操作；
     `dlog('BZ cross=0/1/-')` 只在切换时打一行。
   - canvas 的 `drawLives()` / `drawCrosshair()` 调用已移除（12~14 + 14~21 点/帧）。
3. **BLOCKED 矢量字**（7 字形 ≈ 40 点/次）→ `drawBlockedMark()` 4 点折线 ×（v1.0.9 用过，用户没有反对这个）。
4. **山脊采样** 13→11 列（`sx = 8 + i*14.4`），省 2 点/帧。
5. **降载保险丝重调（重要隐患）**：v1.0.8 的旧阈值是 `r>40ms` → 在 15fps（一帧预算 67ms）下 40~55ms 是正常的，
   会被误降载；改为连续 6 帧 `r>55ms` 才降到 **~10fps 档**（每 3 tick 跳 1 次渲染，`step(DT)` 仍每 tick 跑、速度不变）；
   降载后连续 90 个渲染帧 `r<25ms` 自动恢复 15fps（日志 `BZ degrade fps=10 ...` / `BZ recover fps=15`）。
   `startGame()` 重置这些状态。**这也可能是 v1.0.8~v1.0.10 真机体感「没变流畅」的原因之一：旧阈值若被触发，实际只有 5fps。**
6. **保留**：坦克模型不精简（19 边/24 点原样）、雷达 8 边环/扫线/blip、弯月、分数、方向箭头、320 buffer、PCAP 24。

### 7.2 离线数据（同种子 3000 tick；v1.1.0 每 tick 67ms ⇒ 15fps）

| 版本 | fps | 每帧 avg | p90 / p99 / max | stroke/帧 avg | 每秒点数（avg×fps） |
| --- | ---: | ---: | --- | ---: | ---: |
| v1.0.4 | 10 | 89.8 | 127 / 152 / 160 | 3.90 | 898 |
| v1.0.10 | 10 | 87.7 | 107 / 133 / 148 | 3.87 | 869 |
| **v1.1.0** | **14.9** | **59.1** | **70 / 85 / 94** | **2.59** | **882** |

- 机器人可见帧：avg 74.8、p99 94、max 94（v1.0.10：106.9 / 139 / 148）；机器人仍是原来的 24 点模型（机器人点数 avg 27.8 / max 28）。
- 单帧最大 94（v1.0.10 148）；>100 点的帧 0%（v1.0.10 18%）；maxPath 33 不变。
- 假时钟单测：慢 60ms/tick → 连续 6 帧触发 `BZ degrade fps=10`，40 tick 渲染 28 帧（≈10fps）；`G.t` 速度不变。
- **真机未验证**；仍需看日志 `BZ boot v1.1.0` / `BZ start v1.1.0` / `p=` / `r=` / `degrade` / `recover`。

### 7.3 模拟器验证（Studio watch-square 390×450）

- 构建 `watch-square debug 1.1.0`（versionCode 13）成功；日志标题 f2..f5 间隔 200ms、游戏 f50→f75 用 1.683s（**14.9fps**）、
  `p=55~64`、`s=2~3`，无 `BZ ERR`、无 `BZ degrade`。
- 截图确认：DOM 准星 XCROSS 与 canvas 原版形状一致、3 个生命坦克图标位置对齐；受击后 lives=2→1 → DOM 图标同步变 2→1；
  临时强制 fire 测试（已撤）确认 `cross=1` 时切换 XCROS1 图正常；雷达/分数/山脉/箭头正常。
  截图：`screenshots/watch-square_v1.1.0_play.png`、`watch-square_v1.1.0_lock.png`。
- 产物：`dist/keep/battlezone-1.1.0-watch-square-debug.rpk`。

## 8. v1.1.1：真机日志找到元凶——v1.0.8 起的「自适应降载」在坦克战后把游戏永久锁在 10fps

2026-12-21 00:21 用 `blueos-device.js log --seconds 240 --filter ...`（自然结束，不杀进程）抓到用户真机复现 v1.1.0 的日志：
`E:/tmp/bz-lab/user_repro.log`。关键行（时间均 00:21）：
- `30.078 BZ boot v1.1.0` → `30.961 BZ start v1.1.0`；
- 无坦克游戏帧：f25 `p=60 r=33`、f100 `p=51 r=28`、f125 `p=61 r=36`、f225 `p=46 r=24`、f250 `p=57 r=38` → **r=24~38ms**；
- 坦克在画面：f150 `p=87 r=48`、f175 `p=87 r=46`、f300 `p=95 r=48` → **r=46~48ms**；
- 时间戳 fps：f125 39.111 → f150 40.883 → f175 42.527 → f225 45.838 → f250 47.538 → f300 50.974
  ⇒ 25 帧约 1.64~1.77s = **14.1~15.2fps（坦克在场时也没掉出 ~14fps）**；
- `51.900 BZ kill score=1` → **`52.525 BZ degrade fps=10 took=75`**：击杀爆炸那一帧 took=75ms>55 连续 6 帧 → 降载；
- 降载后 f300 50.974→f350 55.210 = 4.236s/50 帧 = 11.8fps；`r=31, p=59`（已是无坦克轻帧）；
- 恢复要求连续 90 个渲染帧 `r<25ms`，而基线 r=28~38ms 永远达不到 → **一旦碰过坦克/爆炸降载就永久 10fps**。
- 另外 DOM 图像切换日志：`BZ cross=1` 后 0.26~0.28s 出现 `Image apploop: paint new img:hud_cross1.png` + `RenderOpManager op`——有开销但日志 fps 未掉。

**结论**：「画面有坦克非常卡」的直接原因是首次坦克战触发降载后锁死 10fps（不是坦克绘制本身慢到 15fps 都跑不了）。
**v1.1.1 修复**：删除整个自适应降载（`SLOWMODE/SLOW_FRAME_MS/FASTCNT/DEGTICK`、`BZ degrade/recover` 日志），
`frame()` 永远按 `TICK_MS=67` 渲染（标题/结束每 3 tick 画一次）。其余与 v1.1.0 相同（DOM HUD、坦克原模型、点数 avg 59.1/p99 85/max 94）。
版本 1.1.1 / versionCode 14；产物 `dist/keep/battlezone-1.1.1-watch-square-debug.rpk`（120706B）；模拟器 boot v1.1.1 正常、无 ERR。
**教训**：降载保险丝若恢复阈值高于正常基线，就等于永久降级；没有真机 r 数据不要瞎设阈值。这次真机日志是决定性的。

## 9. v1.2.0：回退到 v1.0.4 的渲染基线（用户反复确认「1.0.4 绝对没那么卡」）

- v1.1.1 真机复现（`E:/tmp/bz-lab/user_repro_111.log`，blueos-device.js log 240s）：
  `00:29:22.8 boot v1.1.1` → `00:29:24.39 start v1.1.1` → f1/f3/f4/f5 r=34~53ms（标题）→ `00:29:29.125 f75 s=3 p=72 r=43`（坦克已进画面，无 cross 日志）→ **日志彻底中断**；
  用户：「已复现，这次还卡死了」。无 QuickJS/JSError 报错 → 再次证明这不是 JS 异常；删降载后照样卡死，所以降载只是之前"变卡"的附加原因、不是根因。
- 从 v1.0.5 起新增的内容（月亮/圆雷达/大准星 XCROSS/坦克生命图标 → 后来的精简、DOM HUD、15fps、降载）都没有被真机确认过流畅；
  **唯一被用户确认不卡的是 v1.0.4（463c150）**。因此 v1.2.0 把 `src/pages/Game/index.ux` 完整回退为 v1.0.4：
  旧 V 楔雷达、4 tick 准星（fire→菱形）、^ 形生命、无月亮、IN RANGE/LEFT/RIGHT/REAR 文字、BLOCKED、CTM `real.scale(2,2)`+`lineWidth=1`、PCAP=24、TICK=100（10fps），
  无 DOM HUD、无 sensor 相关新代码变动（保持 v1.0.4 的 keepScreenOn onReady 等）。
- 只加版本标记：manifest `versionName: 1.2.0`, `versionCode: 15`；日志 `BZ boot v1.2.0 render=104`、`BZ start v1.2.0`（在 startGame 开头加一行 dlog）。
- 验证：离线 bench（v120）= v1.0.4 原值（PLAY avg 89.8 / p99 152 / max 160 / stroke 3.90 / maxPath 33）；
  模拟器 build watch-square debug 1.2.0 成功（113421B），reload 后 `BZ boot v1.2.0 render=104`、`BZ start v1.2.0`、标题/开局旧 HUD 截图正常、无 ERR。
  产物 `dist/keep/battlezone-1.2.0-watch-square-debug.rpk`；截图 `screenshots/watch-square_v1.2.0_play.png`。
- **待用户真机验证 v1.2.0**：若回到 1.0.4 仍卡，就不是应用代码差异的问题（要考虑设备/系统/蓝牙日志/其他应用等）；若流畅，则后续任何可视化优化都要以 v1.0.4 为基线逐项真机验证。

## 10. v1.2.1：按官方开发文档做「不降画面」的优化（v1.2.0 基准）

用户：「还是有点卡，基本上确定是性能原因了，查看开发文档，看看有没有办法优化，不能降低画面」。
查阅离线官方文档（`blueos-dev/docs/reference/perf-guide/*`、`api/system/sensor.md`、`api/system/console.md`）后可落地到本项目的条目：

| 文档条目（出处） | 官方说法 | v1.2.1 落地（不改画面/玩法） |
| --- | --- | --- |
| 避免高耗性能操作→**精简打印日志**（perf-dangerous） | 高频/冗余日志会增加运行时内存开销 | `DEBUG_LOG=false`；只保留 boot/start/ERR 三条 console.log。离线 harness 日志行 446→12（-97%）。关日志时 `frame()` 不再调 `Date.now()` 计时 |
| 传感器→**加速度计 interval**（api/system/sensor.md） | `game`≈20ms/次、`ui`≈60ms/次、`normal`≈200ms/次 | 加速度计 `interval:'game'`(50Hz) → **`'ui'`(≈60ms/17Hz)**。游戏帧 10fps=100ms 一帧，50Hz 回调是多余的 3 倍主线程唤醒；60ms 仍细于帧间隔，倾斜转向手感不变 |
| 传感器→**陀螺仪无 interval 参数**（api/system/sensor.md） | subscribeGyroscope 仅 callback/fail | 删掉传给陀螺仪的 `interval:'game'`（文档说会被忽略，不再传） |
| 帧率优化指引→**避免冗余背景声明**（perf-frame-rate） | 黑色是默认背景，不需要再写 background-color；父容器有背景色就不用给子组件重复设 | 删除 `.page` 与 `.game` 的 `background-color:#000000`（默认黑；截图确认画面/背景不变） |
| 帧率优化指引→给 div 宽高 / 使用图片原始尺寸；perf-src→删除冗余图片 | 资源尺寸匹配、删冗余图片 | 删除已不用的 `hud_cross*.png`/`hud_life.png` 与 `scripts/make_hud_assets.py`（v1.2.0 已无 DOM HUD，这些资源仍会被打包）；div/canvas 宽高本就显式写死 |
| 响应式数据优化→消除冗余响应式数据（perf-data） | 非响应式数据用普通变量，不要放 data | `data:{}` 原本就为空，游戏状态全在模块级普通变量——已符合 |
| 运行时性能→避免 CSS ID 选择器 / 组件层级精简（perf-runtime） | CSS 用 class；减少嵌套 | 样式只用 `.page/.game` class（id 仅用于 `$element` 取节点）；模板只有 `page > canvas` 两层——已符合 |
| 退出页面释放监听（perf-subscription） | onDestroy 清 timer / 退订 | `onHide/onDestroy` 已 clearInterval + unsubscribe——已符合 |

**结果**：v1.2.1 的画布内容/坐标/点数与 v1.0.4/v1.2.0 **完全一致**（离线 bench：TITLE avg 123；PLAY avg 89.8 / p99 152 / max 160 / stroke 3.90 / maxPath 33，v120 与 v121 逐项相同）。
只去掉了主线程上的非渲染负担（日志、50Hz 传感器回调、多余 Date.now、冗余背景与无用资源）。
**模拟器**：build watch-square debug 1.2.1 成功；reload 后 `BZ boot v1.2.1 render=104 dbg=off`、tap 后 `BZ start v1.2.1`，旧 HUD 截图正常、无 ERR；逐帧日志已不再输出。
**真机未验证**：产物 `dist/keep/battlezone-1.2.1-watch-square-debug.rpk`；截图 `screenshots/watch-square_v1.2.1_play.png`。
**文档并没有能直接让 canvas 快一倍的 API**（无 requestAnimationFrame/drawImage/离屏/worker 可用，文档里能优化的条目就是上面这些）；若 v1.2.1 仍不够，下一步只能从 v1.2.0 真机日志的 r 值看瓶颈是在 native 绘制还是 JS 逻辑，再定针对性的算法优化。
