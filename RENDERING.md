# Battlezone 画面渲染：踩坑与最终方案

> **想给别的项目复用？** 看同目录的 `BLUEOS_CANVAS_RENDERING_GUIDE.md`——
> 那份把本项目经验抽象成了通用 BlueOS Canvas 实时渲染指南。本文是 Battlezone 案例本身。
>
> 给以后改这个项目渲染的人看。记录 2026-12-20 在 BlueOS 手表（watch-round 466×466 /
> watch-square 390×450）上把 1980 年线框 3D 游戏调通的全过程。
> 所有数字来自**实机/模拟器探针**，不是文档承诺；文档没写或实测不一样的，以本文为准。
> 参考项目：`E:/AI/WorkBuddy/watchbot`（`RENDERING.md` / `HANDOFF.md`）与其配套 skill
> `blueos-ux-pitfalls`。

---

## 1. 一句话结论

**BlueOS 的 canvas 原生绘制层极其脆弱：真正的敌人不是"画得少"，而是
"单次绘制的 path 点数"和"style 属性不跨帧"。** 把整帧线框塞进一条大 path 一次
stroke，即使每帧只有一次原生调用，也会因为点数超限而在几帧内冻死。

Battlezone 是实时 3D（相机/敌人/子弹每帧都变），**不能照搬 watchbot 的
"画一次 + 图层动画"**（那是给表盘/桌宠/表情脸这类状态型 UI 用的）。
能借鉴的是它的两条**防卡死红线**和**分级探针定位法**。

---

## 2. 三条硬红线（实测标定）

| 红线 | 安全 | 死亡 | 怎么测的 |
| --- | --- | --- | --- |
| 单次 stroke/fill 的 path 点数 | ≤44（本项目目标）；96 点实测安全 | 两眼合成一条 192 点 path 几帧内冻死 | watchbot `demo-pathprobe` 8 级分级 |
| 每帧原生绘制次数 × 帧率 | 5fps×17 次/帧（85 次/秒）连跑 40s 正常 | 15fps×17 次/帧（255 次/秒）当场死 | watchbot `demo-eye` v6 只改帧周期对照 |
| 颜色 | 只用不透明 `#rrggbb` | `rgba()` / 8 位 hex → 应用直接冻住；渐变对象 → 后续颜色字符串被静默忽略 | watchbot 单条实测 + 踩坑手册 |

> 注意第二条：单调高频次也会死，但"帧周期太短"本身也是诱因（200ms 稳、66ms 死）。
> 本项目现定 10fps（100ms）+ 每帧 ≤6 次 stroke = 60 次/秒，两条都留余量
> （早期 8fps×5=40 次/秒，分段后提帧到 10fps）。

---

## 3. 踩过的坑（症状 → 根因 → 应对）

### 3.1 黑屏但 JS 还活着：style 不跨帧

- **症状**：模拟器截图全黑，但日志显示 `ctx=true`、帧计数在涨、红色 `fillRect` 探针可见。
- **根因**：在 `onReady` 里设的 `strokeStyle/lineWidth/lineCap` 到帧循环里读回是
  `undefined`，描边退回默认黑色 → 黑底画黑线。JS 无报错。
- **应对**：**每帧 `stroke()` 前重新设置**。引入分段后更要提前——分段 stroke 发生在
  `moveTo` 里，比末尾 stroke 早，所以样式必须提到 `beginPath()` 之前设。

### 3.2 画面静止但 JS 活着：二次 getContext

- **症状**：帧计数在涨、点击还能改 DOM，但画面彻底不动——最像"死机"。
- **根因**：对同一 canvas 二次 `getContext('2d')` 会拿到一块没接到可见画布上的新表面。
- **应对**：canvas 只在 `onReady` 建一次，`setupCanvas()` 开头加幂等守卫；
  `onShow` 里**不要**再调 setupCanvas。本项目 `onReady` 有 `if (CTX) return`。

### 3.3 几帧内冻死：一条 path 塞满整帧

- **症状**：模拟器上能跑（Studio 预览链路慢，掩盖了问题），真机打开就黑屏卡死。
- **根因**：原来把场景 + HUD + 字体的所有线框合进一条 path 一次 `stroke()`，
  harness 实测单次 stroke 峰值 **153 点**（标题 147），正踩在 192 点冻死线附近。
- **应对**：加一层薄代理 `makeCtx(real)`，path 点数累积到 `PCAP=24` 就自动
  `stroke()+beginPath()` 重开一条。只在 `moveTo`（抬笔）处检查，不切断连续折线；
  最长单条 trail ~19 点，`24+19=43 ≤ 44`。见 §4。

### 3.4 只有一半画面：canvas 父链被包裹层塌陷

- **症状**：JS 画了（fill 全部"成功"），屏幕只剩左半边，右边框缺失，无报错。
- **根因**：canvas 外面再套一层 `absolute` 包裹层（absolute 套 absolute），
  canvas 表面宽度塌到 130–160px，落到表面外的图形被静默丢弃。
- **应对**：canvas 父链必须扁平：`.page > canvas`，显式像素定位。触摸层用平级 div 盖上面。

### 3.5 布局类（这个运行时特有的怪癖）

- `left: 50%` 被当成 `left: 50px`，`width/height: 100%` 让页面零尺寸 → 百分比一律不用，
  写死设计宽 466 的绝对像素。
- 绝对定位的裸 `<text>` 不认 `top`（文字下移约 230px），要用 `div` 包一层 flex 居中。
- 绝对定位容器不给 `height` 会下移约 28px / 内容被裁，显式给高度。
- 兄弟节点上的 `show="{{cond}}"` 不可靠（同页另一个却正常），靠空字符串或位置错开常显。

---

## 4. 最终架构（当前代码）

### 4.1 分段 stroke 代理（`src/pages/Game/index.ux`）

```js
var REAL = null;   // 真 context，只在 onReady 建一次
var CTX  = null;   // 代理对象（同时是就绪标志）
var PN = 0;        // 当前 path 已累积点数
var PCAP = 24;     // 在 moveTo 处检查；最长单条 trail ~19 点，24+19=43

function segCheck() {
  if (PN >= PCAP && REAL) {
    REAL.stroke(); REAL.beginPath(); PN = 0; STROKES++;
  }
}
function makeCtx(r) {
  return {
    moveTo:  function (x, y) { segCheck(); r.moveTo(x, y); PN++; },
    lineTo:  function (x, y) { r.lineTo(x, y); PN++; },
    beginPath: function () { r.beginPath(); PN = 0; },
    stroke:  function () { if (PN > 0) { r.stroke(); STROKES++; PN = 0; } },
    clearRect: function () { r.clearRect.apply(r, arguments); },
    set strokeStyle(v) { r.strokeStyle = v; },
    set lineWidth(v) { r.lineWidth = v; },
    set lineCap(v) { r.lineCap = v; }
  };
}
```

`render()` 里的顺序很关键：

```js
CTX.clearRect(0, 0, CW, CH);
CTX.strokeStyle = COL;   // 必须先设！分段 stroke 比末尾 stroke 早
CTX.lineWidth = 1;
CTX.beginPath();
drawTerrain(); ...        // 所有绘制照旧，逻辑坐标不变
CTX.stroke();             // 收尾最后一段
```

### 4.2 高分辨率：160 buffer → 320 buffer

- **原状**：canvas CSS 160×160 + `transform: scale(2.9125)` 放到 466，
  每个逻辑像素撑成 2.9 物理像素，锯齿明显。
- **现状**：CSS width/height 改 **320px**，`transform: scale(1.45625)`（466/320，
  视觉尺寸不变）；`onReady` 里 `real.scale(2,2)` 把 160 逻辑空间映射到 320 buffer。
  **游戏逻辑坐标一行没改**。
- **验证到的平台行为**：
  - BlueOS canvas 的 **buffer 分辨率跟随 CSS 的 width/height**（不是 `canvas.width`
    属性，代码从没设过该属性）；改 CSS 后画面完整无裁切即证明 buffer 变了。
  - `ctx.scale` **跨帧保持**（不像 `strokeStyle` 每帧丢失），只在 onReady 设一次即可。
    若丢失，画面会缩到左上 1/4。
- 没上 466 原生分辨率：buffer 面积会是 320 的 2.1 倍，真机 16MB 内存 + 曾有黑屏史，风险偏高。

### 4.3 其他既定设计（保持不变）

- 顶点/线段/游戏对象全部预分配，每帧零分配（`V_D/V_L/V_Z` 暂存、`DEB/ROCKS` 池、预烘焙 HUD 折线）。
- 边集合初始化时贪心拆成连续 **trail**（1 个 moveTo + N 个 lineTo），模型边数精简。
- 山脉预采样成 `RIDGE[64]` 高度表，每帧只画 13 点。
- 固定 100ms（10fps）tick；标题/结束画面 5fps 重绘。分段后每帧 ≤6 次 stroke，
  10fps×6=60 次/秒仍低于 85 红线（harness 实测）。
- 纯色 `#63ff9e`，无渐变 / 无 rgba / 无 fill。
- 表冠需根 div `requestFocus(true)`；触摸事件绑根 div，canvas 只显示。

---

## 5. 怎么验证（别靠猜）

### 5.1 离线 harness：统计单次 stroke 的点数

`E:/tmp/sim_harness2.js`（Node 桩，假 canvas 统计 beginPath→stroke 间的点数）：

```bash
# 抽取页面脚本（export default 改成 const __PAGE__ =）
python -c "提取 <script> 到 E:/tmp/check_game2.js"
node E:/tmp/sim_harness2.js
```

当前结果（改后）：

| 指标 | 改前 | 改后 | 红线 |
| --- | --- | --- | --- |
| 单次 stroke 点数峰值 | 153 | **33** | 44（实测安全 96） |
| 每帧 stroke | 1 | avg 3.9 / max 6 | 10fps×6=60 次/秒 < 85 |

分段直方图应无 `>44` 段。若出现，说明某条 trail 太长，调小 `PCAP` 或拆模型边。

### 5.2 模拟器实渲

```bash
# 先构建把新代码编进 build/
node <blueos-studio-skill>/scripts/blueos-build.js build -f
node <blueos-studio-skill>/scripts/blueos-ws.js reload
node <blueos-studio-skill>/scripts/blueos-ws.js shot E:/tmp/x.png --delay 1500
node <blueos-studio-skill>/scripts/blueos-ws.js tap 195 225   # 开始游戏
```

- 截图路径给 `E:/...` 绝对路径（传 `/e/tmp/x.png` 会被写到 `E:\e\tmp\x.png`）。
- 标题的 "TAP TO START" 是闪烁的，一次截图可能在暗相位，多截几帧确认。
- 判"画了但看不见"：沿画布四边画探针框 + 上屏 `drawn L+R`，一眼分辨
  「JS 画了但表面收不下」vs「真没画」。
- 判"冻结"：看日志帧计数还在不在涨，不是连拍两张 md5 相同（静态页天然不变）。

### 5.3 真机（若要做）

- 覆盖安装可能失败：`META-INF/CERT` 内含 `build.txt` 哈希，每次构建都变 →
  设备判 `cert is not same` 拒绝覆盖。推包工具只看蓝牙传输 `completed` 会误报成功。
  真机验证前先 `bdb -s <MAC> uninstall com.Kyrin.battlezone` 再装。
- 抓日志确认 `BZ boot` / `BZ f<N> s=<stroke次数>` 探针出现，才算代码真跑起来。

---

## 6. 以后改渲染的检查清单

1. 新动作先问：能不能用图层 `transform` 动画，不重画 canvas？（整体位移/缩放/旋转）
2. 单次 stroke 的 path 点数会不会超 44？新增模型/字形先过 harness。
3. 每帧 stroke 次数 × 帧率是否 ≤85？（当前 10fps，最多留 8 次/帧）
4. 样式是不是在 `beginPath()` 之前设的？（分段 stroke 比末尾早）
5. 有没有二次 `getContext`？canvas 父链是不是扁平的？
6. 颜色是不是纯 `#rrggbb`？有没有混进渐变 / rgba？
7. 有没有用百分比定位？
8. 定时器在 `onHide`/`onDestroy` 收口了没？
9. 传感器在 `onHide`/`onDestroy` 退订了没？（`stopSensors()`）
10. 改完必须：harness 点数验证 + 模拟器截图 + （如果要上真机）卸载重装 + 抓 BZ 探针。

---

## 7. 输入改造：表冠推进 + 传感器转向（v1.0.3）

- **表冠 = 增量推动**（转多少走多少，停转即停）：`onRotate` 把 `delta` 累加到
  `G.crownPush`（乘 `CROWN_PUSH=260`），`step()` 消费后清零。顺时针前进、逆时针后退。
  单帧上限 `FWD_SPD*DT*3` 防表冠事件堆积瞬移；撞墙丢弃该帧推进。
- **转向 = 传感器**：
  - 加速度计 `interval:'game'`（文档唯一确认 20ms 高频模式）为主：以开局静止时 x 轴读数为
    零位（`TILT_CAL`），左右倾斜量减死区后映射到 `[-1,1]`。
  - 陀螺仪 z 轴角速度为后备（文档**无 interval 参数**、约 200ms——传 `interval:'game'` 若被忽略无损）。
  - 两者都写 `TILT_TURN`，`step()` 按帧消费清零，与触摸转向叠加（各用各的速率 `TURN_RATE`/`TILT_RATE`）。
- **方向修正（v1.0.4）**：用户实测手腕左倾时画面右转，方向相反。因加速度计与陀螺仪都汇入
  `TILT_TURN`，在**消费处**统一翻转：`turnRate = G.inTurn*TURN_RATE - TILT_TURN*TILT_RATE`
  （原来是 `+`）。一处改动同时修正两个传感器，避免分别翻符号把两者关系搞乱。
  harness 实测 pang delta 从 `+0.182` → `-0.182`（加速度计和陀螺仪都变负）。
- **manifest**：加 `blueos.hardware.sensor.sensor` feature（打包后规范化为 `system.sensor`）。
- **生命周期**：`onReady`/`onShow` 订阅，`onHide`/`onDestroy` 调 `stopSensors()` 退订。
- **传感器回调的分配**：回调参数 `{x,y,z}` 是系统给的，无法避免小分配；但它 20ms/次、
  与帧循环解耦，不在 `render()`/`step()` 内，不违反"每帧零分配"核心约束。
- 验证（`E:/tmp/harness_input.js`，stub sensor 注入回调）：表冠 delta=5×2 → py 移动 567 单位、
  停转后 crownPush=0；加速度计倾斜 → pang 变化 0.182 rad；陀螺仪 → 0.181 rad；
  maxPath 33、每帧 stroke max 6、无 ERR。模拟器注入 crown 事件截图确认场景前进。

---

## 8. 还没验证 / 已知边界

- 真机上 320 buffer 的帧率与稳定性**未测**（用户尚未在真机装新版），模拟器已验证。
- 466 原生分辨率未尝试（内存 / 黑屏史风险）。
- 分段后每条 stroke 的 lineJoin 在段接缝处不连续（视觉上线框游戏不可见），
  若以后画闭合实心图形需注意。
- watchbot 的图层动画（`@keyframes` / `Element.animate`）本项目未用——实时 3D 每帧重画，
  整体位移可以搬图层但收益有限，暂不引入。

---

## 9. 屏幕常亮 + 关闭侧滑返回（v1.0.4）

- **常亮**：`import brightness from '@blueos.hardware.display.brightness'`，
  `onReady` 调 `brightness.setKeepScreenOn({keepScreenOn:true, fail:...})`，
  `onDestroy` 传 `false` 关闭。manifest 加 `blueos.hardware.display.brightness` feature。
- **关闭侧滑返回**：双保险——manifest 页面配 `"followHand": "disable"`（禁止右滑跟手），
  `onReady` 里 `this.$page.setStopGestureQuit(1)`（屏蔽手势返回，依赖 router feature）。
- 引擎 API 查证自 `blueos-dev` skill 离线文档：
  `docs/api/system/brightness.md`、`docs/reference/configuration/manifest.md`（Page.followHand）、
  `docs/reference/configuration/script.md`（$page.setStopGestureQuit）、
  `docs/api/extend/lifecycle.md`（onBackPress 仅 followHand:disable 时生效）。
- harness 已验证：`keepScreenOn true called: true`、`setStopGestureQuit(1): true`。

---

## 10. 原版 2D 矢量精确复刻（v1.0.5）

用户反馈"画面太简陋、和原版一点都不一样"。根源：早期版本为了防卡死，把原版所有
标志性 2D 矢量元素都简化掉了。查原版源码 `E:/tmp/bz-src/BZMTNS.MAC` 后按原始折线数据补全。

- **数据来源**：`BZMTNS.MAC` 里 `MTN0`（内嵌弯月）、`XCROSS`/`XCROS1`（大准星/开火态）、
  `RDRING`（雷达方位刻度）、`TANKS`（侧视坦克生命图标）。VCTR 是相对矢量指令
  （`CNTR` 归中、`VCTR dx,dy,intensity` 相对画线、intensity=0 为抬笔）；
  `E:/tmp/parse_vctr.py` 解析成折线。注意 `MTN0..7` 在 `.RADIX 16` 区，
  `XCROSS/RDRING/TANKS` 在 `.RADIX 10` 区——**别用错进制**。
- **复刻内容**（`index.ux` 的 `V_MOON/V_CROSS/V_CROSS1/V_RDRING/V_TANK` +
  `drawVPolys(polys,ox,oy,sx,sy)` 统一坐标变换，全部 init 时预分配、每帧零分配）：
  - 弯月：固定世界方位 `MOON_BEAR=0`，随视角滚动，画在地平线上方偏右；
    只保留外弧（原版还有 2 段 crater 细节，因点数预算砍掉，视觉几乎无损）。
  - 准星：原版 XCROSS 大方框十字，开火时切 XCROS1（带内缩角），缩放 0.115。
  - 雷达：顶部圆环（12 段）+ 原版式中心十字 + 旋转扫线 + 距离 blip，取代旧 V 楔形。
  - 生命：原版侧视坦克矢量取代 `^^^`。
- **点数验证**：harness 实测 maxPath **36**（<44）、每帧 stroke max **8**
  （10fps×8=**80 次/秒** < 85 红线）。为压次数砍掉了月亮 crater 段（省 12 点）。
- **3D 模型为何不也"完全照搬"**：原版 `TNKOBJ` 有 47 条线段 + 8 段 `TREADS` 履带，
  照搬会让单次 path 点数与每帧 stroke 双双爆红线 → 真机冻死。当前 3D 模型保留了
  原版顶点拓扑与轮廓（金字塔/立方体/坦克/雷达碟/飞碟），只精简内部细节线，
  是"看起来像"和"跑得动"之间的必要折中。
- 模拟器截图对比：`E:/tmp/replica_play3.png`（圆雷达+弯月+大准星+坦克生命图标齐全）。

---

## 11. 移动卡死修复：PCAP 24→72（v1.0.6）

**症状**：v1.0.5 复刻后，用户反馈"开始后移动几帧会卡死"。

**根因**：不是画面点数问题，而是 **stroke 次数顶格**。v1.0.5 加入了月亮/准星/雷达/坦克
生命图标后，每帧 stroke 从 6 次涨到 **8 次**，10fps×8＝**80 次/秒**，逼近 85 红线；
真机帧周期 100ms 不够画完 8 次原生 stroke，绘制堆积 → 冻死。而 `PCAP=24` 是基于过时的
"单次 path ≤44 点"认知定的——分段过碎，把一帧切成 8 段，纯属自伤。

**关键认知修正**（来自 blueos-ux-pitfalls 真机二次实测）：
- 早期"96 点必死"实为"两眼合成一条 192 点 path"的误判；**≲100 点已验证安全**。
- 所以 `PCAP` 应在"单次 path ≤100"前提下**尽量取大**，而非越小越好。

**修复**：`PCAP` 从 24 提到 72（`PCAP + 最长trail19 = 91 < 100`）。画面点数一个没改，
只减少分段次数。

**验证**（全绿，画面逻辑零改动）：
| 指标 | 修复前 | 修复后 | 红线 |
| --- | --- | --- | --- |
| 单次 stroke 点数峰值 | 36 | 77（压力 84） | ≤100 |
| 每帧 stroke | max 8 | **max 3** | 10fps×3=30/秒 < 85 |
| 600 帧持续移动 | — | 0 帧超 8、无错误 | — |

- 干净模拟器（stop+start，只 reload 一次，排除 reload 竞态假象）受控移动 24 次：
  ErrExit 0，两张连续截图确认画面持续更新（飞碟/扫线/山脉位置变化）。
- harness 与 stress 脚本阈值同步从 44 更新为 100（工具在 `E:/tmp/`）。
- **教训**：点数红线不是唯一约束，"每秒 stroke 次数 × 帧率"同样能卡死；调 `PCAP` 要在
  两条红线之间取平衡，偏向减少 stroke 次数。

---

## 12. 真机卡死真正根因：CTM scale 丢失（v1.0.7）

v1.0.6 的 PCAP 修复**没有解决真机卡死**。用户真机照片给出决定性线索：游戏内容
（准星/山脉/生命/分数，尺寸正常）**被压到屏幕顶部约 1/4**，右下 3/4 残留发散线条，
几秒后卡死。真机日志 `BZ ctx=true w=undefined h=undefined`（BlueOS canvas 无 width/height
属性，属正常）。

**根因**：BlueOS canvas 的 `scale()` 是**累积、不可重置**的（只有 scale/rotate/translate/
shear，没有 setTransform/save/restore）。原代码在 `onReady` 做一次 `real.scale(2,2)`，
每帧 `clearRect(0,0,160,160)` 靠这个 CTM 才等于清 320×320 全屏。**一旦 context 被系统
重建（页面 layout 变化/切后台返回），CTM scale 丢失** → `clearRect(0,0,160,160)` 只清
buffer 左上 1/4 → 新内容挤在左上、右下残留旧帧 → 原生层 eventually 崩溃。这解释了
"画面缩小到左上角 + 右侧发散线条 + 几秒后卡死"三合一症状。

**为何模拟器/前次 harness 没发现**：模拟器 context 稳定不重建；真机（iQOO WATCH GT，
390×450 方屏但项目按 466 圆表布局）才会触发。70 秒真机日志抓到一次完整游戏（f1→f550、
stroke 2-3、r=35~61ms、无异常）没复现——**该问题是间歇性的**，取决于系统是否重建 context。

**修复**：彻底去掉对 CTM scale 的依赖——`makeCtx` 代理层把每个坐标乘 `GAME_SCALE=2`，
`clearRect` 硬编码清整个 buffer（320×320），`onReady` 不再调 `real.scale(2,2)`，
`lineWidth` 显式设为 2 保持线宽。画面像素级不变（harness maxPath 76、3 stroke/帧不变），
但绘制坐标系与 CTM 状态完全解耦——**无论 context 何时重建，画面都不会错位/残留**。

**验证**：harness 点数不变；模拟器截图（标题+游戏）画面铺满、元素齐全、线宽正常。
真机需装 1.0.7 包复测（日志 boot 会打 `BZ boot v1.0.7 scaleInProxy=2` 确认版本）。

**新增红线/设计原则**：**不要把 canvas 变换（scale）当作可靠状态**——BlueOS 上它可能
随 context 重建而丢失。放大、清屏这类"必须生效"的操作要写进绘制逻辑本身（代理层），
不能依赖一次性 CTM 设置。已同步进 BLUEOS_CANVAS_RENDERING_GUIDE.md 与 GAME_DEV_PLAYBOOK.md。

