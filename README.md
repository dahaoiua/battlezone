# Battlezone for BlueOS Watch

1980 年 Atari 街机《Battlezone》的手表复刻版（蓝河 / BlueOS 应用）。
游戏逻辑与数学移植自开源汇编仓库 [historicalsource/battlezone](https://github.com/historicalsource/battlezone)
（`BZONE.MAC` / `BZMTNS.MAC` / `VGUT.MAC`），渲染层用单色线框 Canvas 重写。
**v1.0.5 起 2D 矢量元素按原版源码精确复刻**：圆形雷达、弯月、大准星（XCROSS/XCROS1）、
坦克生命图标（TANKS）全部取自 `BZMTNS.MAC` 的原始折线数据；3D 模型保留原版拓扑轮廓
（美术细节受 BlueOS 点数红线约束做了精简，见 [RENDERING.md](RENDERING.md) §10）。
**v1.0.7 修复真机画面压扁/卡死**：去掉对 CTM scale 的依赖，放大与清屏移入代理层（见 [RENDERING.md](RENDERING.md) §12）。
**v1.0.8 按「每帧原生绘制总点数」模型做削减**：把游戏帧从 ~130 点/帧压到 ~88 点/帧，`PCAP` 回到 24，
另加自适应降载兜底（见 [OPTIMIZATION.md](OPTIMIZATION.md)、`RENDERING.md` §13）。
**v1.0.9 已回退；v1.0.10 = v1.0.8 的画面 + 新版本号**：v1.0.9 对坦克/准星/BLOCKED 的进一步简化被用户反馈
「一点没流畅，坦克贴脸也看不清了」，已整版撤回（坦克 19 边模型、XCROSS 12 点、BLOCKED 矢量字全部恢复）。
「每帧总点数」假设没能转化为真机体感提升，性能结论需重新评估（见 OPTIMIZATION.md §6）。
**v1.1.0 目标 15fps**：`TICK_MS` 100→67ms；把准星、生命坦克图标搬到 **DOM `<image>` 层**（同原版折线生成的
`hud_cross.png` / `hud_cross1.png` / `hud_life.png`，只在状态变化时更新数据绑定），canvas 每帧只画
场景 + 雷达 + 分数 → 每帧点数 87.7→59.1（-33%）、14.9fps 下每秒点数与原 10fps 基本持平；
坦克模型**不再精简**（原 19 边/24 点保留）、`XCROS1` 进射界图标照旧切换。降载保险丝改为 r>55ms 才降到 ~10fps，
连续 90 个快帧后自动恢复 15fps（见 OPTIMIZATION.md §7）。
**v1.1.1 修复「有坦克非常卡」**：真机日志证明 v1.0.8 起加的自适应降载在坦克战（击杀爆炸帧 took=75ms）触发后，
恢复阈值低于正常基线 → 永久锁在 10fps。已整段删除降载逻辑；坦克帧真机 r≈46~48ms、fps 14~15（见 OPTIMIZATION.md §8）。
**v1.2.0 回退到 v1.0.4 的渲染基线（唯一被用户确认「不卡」的版本）**：v1.1.1 真机测试仍然「画面一有坦克就卡」并卡死（真机日志 00:29:29 在 f75 后彻底中断，无 JS 异常）。
已将 `src/pages/Game/index.ux` 完整恢复为 commit `463c150`（v1.0.4）的代码：旧版 V 楔雷达、4 tick 准星（进射程菱形）、^ 形生命、无月亮、CTM scale(2,2) + lineWidth=1、PCAP=24、10fps，无 DOM HUD / 无降载逻辑。
仅加版本标记：manifest `1.2.0/15`，日志 `BZ boot v1.2.0 render=104`、`BZ start v1.2.0`。见 OPTIMIZATION.md §9。
**v1.2.1 按官方文档做不降画面的微优化**：关闭逐帧/事件日志（只留 boot/start/ERR，日志量 -97%）；加速度计
`interval:'game'`(50Hz)→`'ui'`(≈60ms，文档标准档位)；陀螺仪不再传文档没有的 interval；删 `.page/.game` 冗余
`background-color` 与无用 HUD 图片资源；关日志时不调 `Date.now()`。画面/点数与 v1.2.0 完全一致（见 OPTIMIZATION.md §10）。

## 玩法

- 第一人称坦克对战：在 21 个固定障碍物（大小金字塔 / 立方体，原版 `PTBLX1/PTBLY1` 表）
  与程序化山脉地平线之间行驶、瞄准并击毁敌方机器人坦克。
- 敌方 AI 移植自原版 `ROBOT` 例程：用追踪角（`TRACK`）设定目标朝向、按
  `ACTION` 计时器周期性重新决策（进攻 / 随机游走）、`FIREIT` 的瞄准窗口与开火冷却、
  被障碍物挡住时掉头、击毁后延迟重生。玩家领先越多，机器人瞄准越准（原版 `SKILL` 机制）。
- 得分：机器人坦克 +1（超级坦克 +3），飞碟 +5；每 20 分奖励一条命。
- HUD：顶部雷达（8 边圆环 + 旋转扫线 `SANGLE`、扫过方位时出现 blip 并按距离落点、随时间衰减）、
  分数 / 最高分（矢量笔画字体）、准星（`XCROSS` / 进入射界时切换 `XCROS1`）、
  底部剩余生命（小坦克图标）、方向提示（屏幕两侧折线箭头 / 身后菱形）、
  `BLOCKED`、`GAME OVER` 等提示。

## 操作（单点触控 + 表冠）

| 输入 | 作用 |
| --- | --- |
| 转动手腕 / 倾斜手表 | 转向（加速度计 game 模式倾斜为主，陀螺仪 z 轴角速度为后备，方向已在消费处校准：左倾左转，见 RENDERING.md §7） |
| 表冠旋转 | 前进 / 后退（增量推动：顺时针前进、逆时针后退，转多少走多少，停转即停） |
| 触摸拖动：左右 | 转向（相对拖动，约 95px 打满，与传感器叠加） |
| 触摸拖动：上 / 下 | 前进 / 后退（持续档位，与表冠叠加） |
| 轻点屏幕 | 开火（标题 / 结束画面为开始 / 重开） |
| 实体按键 | 开火 / 开始 |

> 传感器转向需要在 `manifest.json` 声明 `blueos.hardware.sensor.sensor`（已声明，打包后为 `system.sensor`）。
> 若设备无传感器或权限被拒，代码会优雅降级，触摸拖动转向仍可用。
>
> 其他系统行为：**屏幕常亮**（`brightness.setKeepScreenOn`，已声明 `blueos.hardware.display.brightness`）；
> **侧滑返回已关闭**（manifest 页面 `followHand:disable` + `this.$page.setStopGestureQuit(1)`），
> 避免游戏中误触退出。当前版本 `1.2.1`（`versionCode` 16，渲染=v1.0.4 原版 + 官方文档建议的非视觉微优化）。

## 源码映射（porting notes）

| 原版例程 | 本实现 |
| --- | --- |
| `ROTATE` / `ROTPNT` 平移 + 偏航旋转 + 视野剔除 | `drawModel()`：中心平移、按 `cam.pang - yaw` 旋转、透视除法 `FOCAL * l / d`，视锥与远近平面临界剔除 |
| 近平面裁剪 | `drawModel()` 内对每条边做 Sutherland-Hodgman 裁剪到 `NEAR` 平面后再投影 |
| `PNTPUT` / `OBJPNT` / `OBJTBL` | `M_PTS` / `M_ED`：ROCK1/ROCK2/PYRTBL/CUBTBL/SHLTBL/TNKTBL/TREAD4-B/RDRTBL/SAUTBL 原始顶点与连线表（坐标 ×4，与原版世界单位一致） |
| `PTBLO1` / `PTBLX1` / `PTBLY1` | `OBST_RAW`：21 个障碍物位置、朝向、模型 |
| `MTNS` / `MOUNTS` | `MTN_RANGES`：MTN0–MTN7 山脉轮廓 delta 表；按航向无缝滚动（3808 单位一圈） |
| `VOLCNO` | 地平线火山 + 5 颗喷发岩粒（重力回落） |
| `MOTION` / `M.SET` / `M.FOR` / `M.REV` | 玩家移动与转向（`TURN_RATE`、`FWD_SPD` / `REV_SPD`） |
| `ROBOT` / `TRACK` / `REACT` / `FIREIT` | `updateRobot()` / `robotDecide()` / `robotTryFire()` / `robotMove()` |
| `SAUCMV` | `updateSaucer()`：奖励飞碟随机漂移、限时离场 |
| `COLCHK` / `QWIKCK` / `OBJOBJ` | `updateShells()`、`tankBlockedByWorld()`：炮弹-坦克 / 障碍 / 飞碟、坦克-障碍圆形碰撞 |
| `SHUPDT` / `FIRECT` | 双炮弹对象（玩家 / 敌方各一枚），`life` 倒计时 |
| `EXINIT` / `EXPLDE` | `spawnDebris()` / `updateExplosions()`：6 块带 z 速度与重力的碎片 + 膨胀爆闪 |
| `DRADAR` / `SANGLE` / `BLIP` | `drawRadar()` / `updateHud()` |
| `XCROSS` / `XCROS1` / `TSYMBL` | `SH_CROSS` / `SH_FIRE`（十字准星）、底部小坦克生命图标 |
| `DRAW` 的 `TVCTR` / `BVCTR` / `TLABS` | `M_ED` 中的点对序列（连续线段 / 空移后另起线段） |

## 渲染与性能设计

> 完整踩坑记录、红线标定与验证方法见 **[RENDERING.md](RENDERING.md)**（改渲染前必读）。
> 想把这些经验用到**别的项目**，看 **[BLUEOS_CANVAS_RENDERING_GUIDE.md](BLUEOS_CANVAS_RENDERING_GUIDE.md)**
> ——抽象成通用 BlueOS Canvas 实时渲染指南；**[GAME_DEV_PLAYBOOK.md](GAME_DEV_PLAYBOOK.md)**
> ——从零做同类游戏的流程 / 验证 / 效率手册；**[OPTIMIZATION.md](OPTIMIZATION.md)**——不改变画面的优化评估。

- **画布与分辨率**：canvas CSS 320×320，`transform: scale(1.45625)` 显示到 466（`transform-origin: 0px 0px`）；
  代理层把 160 逻辑坐标 ×2 映射到 320 buffer（`GAME_SCALE`，清屏也清整 buffer）。视觉尺寸不变，线框比早期 160 buffer 细腻一倍。
  游戏逻辑坐标始终是 160 空间，无需改动。⚠️ **不用 `ctx.scale(2,2)`**：BlueOS 的 CTM scale 累积不可重置，
  context 重建后会丢失导致画面压扁/残留（v1.0.7 修复，见 RENDERING.md §12）。
- **总绘制点数是主预算（v1.0.8 订正）**：真机数据对比 v1.0.4~v1.0.8 后确认，稳定线是
  **每帧 `moveTo/lineTo` 总点数**：v1.0.4 的 ~90 点/帧 @10fps 流畅，v1.0.5 加完复刻元素后 ~125 点/帧
  即卡死；v1.0.6 只把 `PCAP` 24→72（stroke 8→3 次/帧）但每帧还是 ~128 点，照样卡。
  当前游戏帧 **~88 点/帧 avg / p99 133 / max 148**，与 v1.0.4 同包线或更低。
- **分段 stroke 代理**：`makeCtx` 在 path 点数累积到 `PCAP` 时自动 `stroke()+beginPath()` 重开一条，
  只在 `moveTo`（抬笔）处检查，不切断连续折线。当前 `PCAP=24`：单条 stroke 峰值 33 点（最长 trail 19 点），
  每帧 stroke 平均 3.87 次、max 6（与 v1.0.4 相同）。`PCAP` 调大只能减少 stroke 次数，**减少不了每帧总点数**，
  而 84 点的长 path 反而更慢（v1.0.6/1.0.7 的教训，见 [OPTIMIZATION.md](OPTIMIZATION.md)）。
- **v1.0.8 的减负点**：生命坦克删掉 <1 逻辑像素的舱盖细线（11→7 点/辆）；弯月 21→10 点；
  雷达 13 段→8 段并去掉圆心十字；`LEFT/RIGHT/REAR` 矢量字改成 3 点折线箭头（身后为 5 点菱形）；
  删 `IN RANGE` 文字（大准星切 `XCROS1` 已经表达）；分数不画前导零（0 分 5 点 vs 15 点）。
- **颜色 / 绘制原语**：只用不透明 `#63ff9e`，无 `fill` / 渐变 / 半透明（规避 BlueOS 上渐变卡死、`rgba` 冻结）。
  `strokeStyle/lineWidth` 每帧在 `beginPath()` 前重设（style 不跨帧保持）。
- **预分配 / 每帧零分配**：
  - 顶点表、连线表、障碍物、山脉、字形、HUD 文本笔画全部在模块加载时构建（`makeLabel`、`trailsFromEdges`）；
  - 投影暂存 `V_D / V_L / V_Z`、碎片池 `DEB`、岩粒 `ROCKS`、双炮弹、爆炸状态均为模块级固定对象；
  - `step()` / `render()` 内不创建对象、数组、闭包或拼接字符串，只做数值写回。
- **帧率**：固定步长 100ms（10fps，`setInterval`）；标题 / 结束画面 5fps 重绘。
  提帧前先看每帧总点数、maxPath、stroke 次数三项余量。
  `onHide` / `onDestroy` 清理定时器与传感器订阅，`onShow` 恢复。
- **自适应降载保险丝**：游戏帧连续 6 帧 `r>40ms`（真机流畅帧 3~11ms、卡顿帧 35~61ms）就
  把渲染隔帧做（10fps→5fps），`step(DT)` 仍每 tick 执行保证游戏速度不变，日志 `BZ degrade fps=5`。
  这是静态削减之后的兜底，正常不会触发。

## 应用图标

- `src/assets/images/logo.png`：114×114 RGBA（`manifest.json` 的 `icon` 指向它），
  由 `scripts/make_icon.py` 程序化生成：黑底荧光绿线框（手绘 3/4 侧视坦克 + 履带/负重轮/炮塔/炮管/雷达碟 +
  四角目标框 + 顶部雷达楔形/扫线/blip + 暗色山脉地平线），带距离场描边与外发光。
- 形状对齐模板图标：圆角瓦片矩形 `(11,11)-(103,103)`、圆角半径 18.5、四周透明留白、4× 超采样抗锯齿；
  输出前检查过所有图形元素都在圆角瓦片安全区内。
- 改图标只需重新运行：`python scripts/make_icon.py`（可带输出路径参数做预览），然后重新构建。
-   真机安装：`blueos-device.js install dist/watch-round/release/<rpk> --serial <MAC>`；
  覆盖安装若报 `cert is not same`，先 `bdb -s <MAC> uninstall com.Kyrin.battlezone` 再装。

## 平台踩坑记录

渲染相关的坑（style 不跨帧、path 点数冻死、canvas 父链塌陷、百分比定位失效等）
全部汇总在 **[RENDERING.md](RENDERING.md)**。除此以外：

- 自定义组件（根 div）需要 `requestFocus(true)` 才能收到表冠 `rotation` 事件；
  事件回调参数含 `delta`（顺时针为正）、`velocity`、`state`。
- 模板里触摸事件绑在根 `<div>` 上（`ontouchstart/ontouchmove/ontouchend` + `@rotation`），
  canvas 只负责显示，父子层级保持扁平（不做 absolute 套 absolute）。

## 文件

```
BLUEOS_CANVAS_RENDERING_GUIDE.md  通用 BlueOS Canvas 实时渲染指南（其他项目可复用）
RENDERING.md               本项目画面渲染踩坑、红线标定、验证方法（改渲染前必读）
scripts/make_icon.py       应用图标生成脚本（114×114 RGBA 线框坦克图标），改图标后重跑即可
src/pages/Game/index.ux    游戏全部代码（数据表、逻辑、渲染、输入/生命周期）
src/manifest.json          entry = pages/Game，designWidth = 466，黑色背景
build.config.js / postcss.config.js / tailwind.config.js   模板遗留（未使用 Tailwind 类）
```

## 构建与调试

```bash
# 命令行构建（watch-round）
node <blueos-studio-skill>/scripts/blueos-build.js build --device-type watch-round
# 模拟器操作（Studio 需在运行）
node <blueos-studio-skill>/scripts/blueos-ws.js device watch-round
node <blueos-studio-skill>/scripts/blueos-ws.js shot out.png --delay 300
node <blueos-studio-skill>/scripts/blueos-ws.js tap 233 233      # 开始 / 开火
node <blueos-studio-skill>/scripts/blueos-ws.js crown 10         # 表冠推进（前进/后退）
node <blueos-studio-skill>/scripts/blueos-ws.js swipe 233 380 233 180 500   # 拖动前进
```
