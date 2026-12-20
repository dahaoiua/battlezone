# BlueOS 手表 Canvas 渲染通用指南

> 面向**所有**需要在 BlueOS 手表（watch-round 466×466 / watch-square 390×450）上用
> canvas 做**实时/逐帧重绘**的项目：游戏、动态图表、粒子、模拟等。
>
> 这里的每一条红线、每一个坑，都来自 2026-12 在真机 + Studio 模拟器上的**实测探针**，
> 不是官方文档承诺。官方文档没写、或实测与文档不一致的，以本文为准。
>
> 如果应用是**状态型 UI**（表盘、桌宠、表情脸——内容大部分时间不变），
> 不要在 canvas 上逐帧重画，改用「画一次 + 图层 transform 动画」，参见本文 §9。
>
> 案例工程：本仓库的 Battlezone（1980 街机线框 3D 复刻）。参考项目
> `E:/AI/WorkBuddy/watchbot`（`RENDERING.md` / `HANDOFF.md`）与其配套 skill
> `blueos-ux-pitfalls`。

---

> **⚠️ 2026-12-20 v1.0.8 订正（重要，先读）**：本文 §1/§2/§5 的「红线」来自早期 watchbot 探针，
> 仍然成立但不完整。Battlezone 真机 v1.0.4~v1.0.8 的日志 + 同种子离线 harness 对比显示，主预算是
> **每帧 `moveTo/lineTo` 总点数 × 帧率**：
> v1.0.4（~90 点/帧 @10fps）流畅 → v1.0.5（~125 点/帧）移动几帧卡死 →
> v1.0.6/1.0.7 只把 `PCAP` 24→72，stroke 降到 2~3 次/帧，但每帧总点数还是 126~130、单条 path 涨到 84 点，
> 仍然「特别卡 + 进游戏几秒死机」。v1.0.8 把游戏帧压回 ~88 点/帧、PCAP=24、单条 ≤33 点后回到稳定包线。
>
> **因此：先控每帧总点数（参考包线 avg ≲ 90、p99 ≲ 150、峰值 ≲ 160 @10fps），再在这个总点数内
> 调 PCAP 使单条 path ≤100（更稳是 ≤~35 点）且 stroke ≤~4 次/帧。**
> 「PCAP 越大越好」「PCAP 24 是 v1.0.5 卡死根因」两个说法已被推翻。完整数据见 Battlezone
> `RENDERING.md` §13 / `OPTIMIZATION.md`。
>
> **v1.0.9 补记「按场景分桶」**：总体平均值会掩盖尖峰。Battlezone v1.0.8 总体已 87.7 点/帧，
> 但「机器人坦克真的在画面里」的帧仍是 **106.9 avg / p99 139 / max 148**（v1.0.4 同场景 103.9）——
> 用户体感「坦克出现就掉帧」。原因：坦克模型每帧 +22 点（重绘 24 点的老 19 边模型）、
> 雷达碟 5 点、`BLOCKED` 矢量字一次 40 点（恰在贴脸/撞障碍时闪，把帧顶到 138）。
> v1.0.9 把坦克模型 24→9 点、雷达碟按距离 LOD、`BLOCKED`→4 点 ×、普通准星 12→8 点后：
> 坦克可见帧 **86.8 avg / p99 113 / max 115**（只比无坦克帧高 6.8 点）。
> **做预算时按「最重场景」而不是总体平均；向量文字（每个字 5~7 点）在游戏模式里是昂贵的动态元素。**

## 1. 一句话结论

**BlueOS 的 canvas 原生绘制层极其脆弱。真正的敌人不是"画得少"，而是
"单次绘制的 path 点数超限"和"style 属性不跨帧"。**

把整帧内容塞进一条大 path、一次 `stroke()`，即使每帧只有一次原生调用，也会因为
点数超限在几帧内把应用冻死——而且模拟器上往往正常（Studio 预览链路慢，掩盖问题），
真机才黑屏卡死。

记住两个数字：**单次 path ≤100 点**（保守目标）、**每秒原生绘制 ≤85 次**。
更紧的约束往往是后者——**每帧 stroke 次数 × 帧率**。点数红线经真机二次实测已放宽：
早期"96 点必死"实为"两眼合成一条 192 点 path"的误判，≲100 点已验证安全。

---

## 2. 三条硬红线（实测标定）

| 红线 | 安全区 | 死亡区 | 怎么测的 |
| --- | --- | --- | --- |
| 单次 `stroke`/`fill` 的 path 点数 | ≤100（真机验证安全，保守目标）；96 点逐眼 fill 实测安全 | 一条 192 点 path 几帧内冻死 | 8 级分级 path 探针 + 2026-10-29 真机二次实测修正 |
| 每秒原生绘制次数（帧数 × 每帧绘制次数） | 5fps×17 次/帧＝85 次/秒连跑 40s 正常 | 15fps×17 次/帧＝255 次/秒当场死 | 只改帧周期、其余不变的对照实验 |
| 颜色 | 只用不透明 `#rrggbb` | `rgba()` / 8 位 hex → 应用直接冻住；渐变对象 → 之后所有颜色字符串被静默忽略 | 单条绘制逐个换颜色格式实测 |

补充：

- 第二条里**帧周期本身也是诱因**：200ms 稳、66ms 死，即使每秒总次数相近。
  提帧前先确认单次绘制 budget 有余量。
- 死亡表现是**应用冻死**（帧计数停止、黑屏），不是掉帧。一旦触发，JS 可能还活着，
  但画面永久静止。
- 单行文字用 `fillText` 也可能踩 line-height 坑（中文截断），能用折线字形就自己画。
- **v1.0.8 补充（主预算）**：真机实测里更一致的指标是**每帧 `moveTo/lineTo` 总点数 × 帧率**。
  v1.0.4 ≈ 90 点/帧 @10fps 流畅；v1.0.5 ≈ 125 点/帧卡死；v1.0.6/1.0.7 把 stroke 次数从 5 降到 2~3
  仍卡/死机，因为总点数仍是 126~130（只是从 ~30 点/条 挪到 ~84 点/条）。静态装饰图标是隐形大户：
  月亮 21 点、三辆生命坦克 33 点、雷达环 13 点、方向文字 15~22 点——加起来占游戏帧一半以上。
  压总点数优先于调 PCAP；本项目 v1.0.8 压回 87.7 点/帧（p99 133、max 148）后所有指标 ≤ 已证流畅的 v1.0.4。

---

## 3. 七大踩坑（症状 → 根因 → 应对）

### 3.1 黑屏但 JS 还活着：style 不跨帧

- **症状**：截图全黑，但日志显示 `ctx=true`、帧计数在涨、红色 `fillRect` 探针可见。
- **根因**：在 `onReady` 里设的 `strokeStyle/lineWidth/lineCap` 到帧循环里读回是
  `undefined`，描边退回默认黑色 → 黑底画黑线。**JS 不会报错**。
- **应对**：**每帧 `stroke()` 前重新设置**。若用了分段 stroke（§5），分段发生在
  `moveTo` 里、比末尾 stroke 早，样式必须提到 `beginPath()` 之前设。

### 3.2 画面静止但 JS 活着：二次 getContext

- **症状**：帧计数在涨、点击还能改 DOM，但画面彻底不动——最像"死机"。
- **根因**：对同一 canvas 二次 `getContext('2d')` 会拿到一块没接到可见画布上的新表面。
- **应对**：canvas 只在 `onReady` 建一次，`setupCanvas()` 开头加幂等守卫
  （如 `if (CTX) return`）；`onShow` 里**不要**再调 setupCanvas。

### 3.3 几帧内冻死：一条 path 塞满整帧

- **症状**：模拟器能跑，真机打开就黑屏卡死。
- **根因**：把场景 + HUD + 字形的所有线框合进一条 path 一次 `stroke()`，
  单次点数正踩在 192 点冻死线附近。
- **应对**：加一层薄代理 `makeCtx(real)`（§5），path 点数累积到阈值就自动
  `stroke()+beginPath()` 重开一条。只在 `moveTo`（抬笔）处检查，不切断连续折线。

### 3.4 只有一半画面：canvas 父链塌陷

- **症状**：JS 画了（fill 全部"成功"），屏幕只剩左半边，右边框缺失，无报错。
- **根因**：canvas 外面再套一层 `absolute` 包裹层（absolute 套 absolute），
  canvas 表面宽度塌到 130–160px，落到表面外的图形被静默丢弃。
- **应对**：canvas 父链必须扁平：`.page > canvas`，显式像素定位。触摸层用平级 div 盖上面。

### 3.5 布局类怪癖（这个运行时特有）

- `left: 50%` 被当成 `left: 50px`；`width/height: 100%` 让页面零尺寸 →
  **百分比一律不用**，写死设计宽 466 的绝对像素。
- 绝对定位的裸 `<text>` 不认 `top`（文字下移约 230px）→ 用 `div` 包一层 flex 居中。
- 绝对定位容器不给 `height` 会下移约 28px / 内容被裁 → 显式给高度。
- 兄弟节点上的 `show="{{cond}}"` 不可靠 → 靠空字符串或位置错开常显。
- 中文 `fillText` 有行高截断问题 → 折线字形（自己画线段）更稳。

### 3.6 传感器输入方向反了 / 高频回调

- **症状**：手腕左倾画面右转；或传感器回调把帧循环拖慢。
- **根因**：
  - 传感器坐标轴方向因设备/佩戴方式而异，文档给的是物理轴，不等于用户直觉方向。
  - 加速度计/陀螺仪回调参数 `{x,y,z}` 是系统给的，无法避免小分配。
- **应对**：
  - **在消费处统一翻转符号**：多个传感器汇入同一个变量时，只改一处即可同时修正，
    别在每个回调里分别翻（容易把两者关系搞乱）。
  - 传感器回调频率与帧循环解耦（20ms/次），不在 `render()`/`step()` 内分配对象，
    不违反"每帧零分配"核心约束。
  - `onHide`/`onDestroy` 必须退订，否则后台持续回调。

### 3.7 提分辨率 / 提帧率后突然冻死

- **症状**：低分辨率低帧率正常，一提就死。
- **根因**：buffer 面积翻倍（内存压力）或每秒绘制次数越过 85 红线。
- **应对**：分辨率和帧率**分开单独验证**，别一次改两个；改完重跑 §7 的 harness。

### 3.8 画面压扁到顶部 + 右下残留旧线条 + 几秒后卡死（真机间歇性）

- **症状**：游戏内容挤在屏幕左上 1/4（尺寸正常但只占一小块），右下残留上一次的线条，
  还能操作一两秒，几秒后原生层崩溃。**间歇性**——模拟器常正常，真机才触发。
- **根因**：BlueOS canvas 的 `scale()` 累积且**不可重置**（没有 setTransform/save/restore），
  系统可能在页面 layout 变化/切后台返回时重建 context，丢失 `onReady` 里那一次 scale。
  之后 `clearRect(0,0,W,H)`（逻辑尺寸）只清了 buffer 的 1/4，残留旧帧 → 崩溃。
- **应对**：**不要依赖 CTM 变换作为可靠状态**。把放大倍率做进绘制代理层（坐标 ×S），
  `clearRect` 永远清整个 buffer（W×S, H×S），lineWidth 显式设 S。绘制坐标系与 CTM 解耦，
  context 何时重建都不会错位。真机日志若见 `w=undefined h=undefined` 属正常（canvas 无此属性）。
- **判据**：新代码 boot 日志带版本号，确认真机装的是新版；画面应铺满、无残留。

> **v1.0.8 订正**：CTM scale 丢失解释了「画面缩小到左上 + 残余」，是必须修的真 bug；去掉它后标题页
> 帧耗时从 ~50ms 降到 3~11ms（5fps），但游戏帧 10fps 仍 ~130 点/帧，很快又卡/死机。
> 所以它是「压扁/残留」的根因，不是「很卡/死机」的完整根因；后者见上面的**每帧总点数**预算。

---

## 4. 推荐的渲染架构

```
onReady:  建一次 context + 幂等守卫 → 请求焦点 → 起定时器（放大写进代理层，不依赖 CTM scale，见 §6）
frame:    step(dt) 更新状态 → render() 重画（每帧重设 style + beginPath）
render:   clearRect → 设 style（beginPath 之前）→ beginPath → 画所有线框 → stroke 收尾
onHide:   停定时器 + 退订传感器
onDestroy:停定时器 + 退订传感器 + 释放 context 引用
```

核心原则：

1. **每帧零新建对象**：顶点/线段/游戏对象/暂存数组全部预分配，复用。
2. **连续 trail 而非逐边**：把线框模型初始化时贪心拆成连续 trail
   （1 个 `moveTo` + N 个 `lineTo`），而不是每条边 2 次调用。
3. **字形预烘焙**：静态文字在 init 时烘焙成屏幕坐标折线，帧循环只 `lineTo`。
4. **固定 tick**：用固定间隔（如 100ms）驱动，游戏逻辑按 dt 缩放，静态画面降频重绘。

---

## 5. 分段 stroke 代理（核心武器）

当单帧内容可能超过 100 点时，用一层薄代理把真 context 包起来，自动切分成多条短 path：

```js
var REAL = null;   // 真 context，只在 onReady 建一次
var CTX  = null;   // 代理对象（同时是 context 就绪标志）
var PN = 0;        // 当前 path 已累积点数
var PCAP = 72;     // 在 moveTo 处检查；预留给最长单条 trail 的点数
                   // 兼顾"单次 path ≤100"与"stroke 次数尽量少"两个约束（见下方 ⚠️）

function segCheck() {
  if (PN >= PCAP && REAL) {
    REAL.stroke(); REAL.beginPath(); PN = 0;
  }
}

function makeCtx(r) {
  return {
    moveTo:   function (x, y) { segCheck(); r.moveTo(x, y); PN++; },
    lineTo:   function (x, y) { r.lineTo(x, y); PN++; },
    beginPath: function ()    { r.beginPath(); PN = 0; },
    stroke:   function ()     { if (PN > 0) { r.stroke(); PN = 0; } },
    clearRect: function ()    { r.clearRect.apply(r, arguments); },
    set strokeStyle(v) { r.strokeStyle = v; },
    set lineWidth(v)   { r.lineWidth = v; },
    set lineCap(v)     { r.lineCap = v; }
  };
}
```

关键点：

- **只在 `moveTo`（抬笔）处检查**，不切断连续折线，视觉上无接缝问题（线框游戏）。
- `PCAP` 要预留最长单条 trail 的点数：`PCAP + 最长trail ≤ 100`（真机安全线）。
  例：trail 最长 19 点 → `PCAP=72`（72+19=91）。
- ⚠️ **易踩的反直觉坑：PCAP 不是越小越安全。** 分段发生得越频繁，每帧 `stroke()` 次数越多。
  `PCAP=24` 时一帧可被切成 8 段（10fps×8=80 次/秒，逼近 85 红线），真机帧周期不够画完
  就会卡死——**画面点数一个没变，纯粹是分段太碎把自己吓死了**。把 `PCAP` 提到 72 后
  同样画面只需 3 段（30 次/秒）。
  **⚠️ v1.0.8 订正**：上面这套「PCAP 尽量取大」的结论是错的/不完整——v1.0.6 提到 72 后真机仍然卡死；
  因为 `PCAP` 只改变「同样总点数怎么分桶」，**每帧总点数一点没少**（125→128），单条 path 反而 36→84 点。
  正确做法：**先把每帧总点数降到设备能承受的包线内**（本项目 ≲90 点/帧 @10fps），
  再用 `PCAP=24` 之类把单条 path 控在 ~35 点以内、stroke 次数自然落到 ~4 次/帧。
  v1.0.8 实测：总点数 130.6→87.7，PCAP 72→24，maxPath 84→33，stroke avg 2.25→3.87——真机帧耗时反而大幅下降。
- `render()` 里样式必须提到 `beginPath()` **之前**：

```js
CTX.clearRect(0, 0, CW, CH);
CTX.strokeStyle = COL;   // 必须先设！分段 stroke 比末尾 stroke 早
CTX.lineWidth = 1;
CTX.beginPath();
drawScene();             // 所有绘制照旧，逻辑坐标不变
CTX.stroke();            // 收尾最后一段
```

- 闭合实心图形需注意：分段处 `lineJoin` 不连续；线框游戏不可见，实心图形要另处理。

---

## 6. 高分辨率：低 buffer + CSS 放大

低分辨率 canvas 放大锯齿明显， uphe 分辨率又怕内存/性能。折中方案：

- 逻辑坐标保持不变（如 160×160），游戏逻辑一行不改。
- CSS canvas 尺寸翻倍（如 320px），`transform: scale(466/320)` 显示到目标尺寸。
- **推荐（v1.0.7+）**：把 2× 乘进代理层的坐标/线宽/清屏参数（`x*2, y*2`、`lineWidth=2`、`clearRect(0,0,320,320)`），
  **不要**依赖 `real.scale(2,2)`。早期版本用 CTM scale，真机上 context 重建后该状态会丢，导致画面缩到左上 1/4、
  右下残留旧帧（v1.0.7 修复）。下文是 CTM 版本的实测记录，保留作对照。

实测平台行为：

- **canvas buffer 分辨率跟随 CSS 的 width/height**（不是 `canvas.width` 属性，代码从没设过）。
- **`ctx.scale` 跨帧保持**（不像 `strokeStyle` 每帧丢失），只在 onReady 设一次即可。
  但它在系统重建 context 后**不可靠且不可重置**（没有 setTransform/save/restore）：v1.0.6 真机曾出现画面缩到左上 1/4，
  所以 v1.0.7 起改为把倍率写进代理层（见上）。

风险：buffer 面积翻倍（内存压力）+ 每秒绘制次数不变但单次点数不变，
真机 16MB 内存下要单独验证稳定性。466 原生分辨率 buffer 面积是 320 的 2.1 倍，
黑屏史项目慎上。

---

## 7. 验证方法（别靠猜）

### 7.1 离线 harness：统计单次 stroke 点数

用 Node 的 `vm` 模块 + 假 canvas，把页面脚本抽出来跑，统计 `beginPath→stroke` 间的点数：

1. 抽取页面脚本：读 `.ux` 的 `<script>` 内容，去掉 `import` 行，
   `export default` 改成 `const __PAGE__ =`，追加探针暴露内部状态。
2. 假 CTX 里 `moveTo/lineTo` 累加点数，`stroke` 时记录峰值并清零。
3. sandbox 提供 `sensor`/`brightness`/`setInterval` 等 mock，捕获回调。
4. 跑若干帧，打印：单次 stroke 点数峰值、每帧 stroke 次数、方向 delta、错误。

判据（v1.0.8）：**每帧总点数 avg ≲ 90、p99 ≲ 150、峰值 ≲ 160 @10fps**；单次 stroke 点数 ≤100（更稳 ≤35）；
每帧 stroke 次数 × 帧率 ≤85（更稳 ≤~40）。harness 测试脚本见 `E:/tmp/bz-lab/bench.js`（项目 `RENDERING.md` §13）。

### 7.2 模拟器实渲

```
blueos-build.js build -f
blueos-ws.js reload
blueos-ws.js shot E:/tmp/x.png --delay 1500
```

- 截图路径给 `E:/...` 绝对路径（传 `/e/tmp/x.png` 会被写到 `E:\e\tmp\x.png`）。
- 闪烁文字一次截图可能在暗相位，多截几帧确认。
- 判"画了但看不见"：沿画布四边画探针框，一眼分辨「画了但表面收不下」vs「真没画」。
- 判"冻结"：看日志帧计数还在不在涨，不是连拍两张 md5 相同（静态页天然不变）。

### 7.3 真机

- 覆盖安装可能失败：`META-INF/CERT` 内含 `build.txt` 哈希，每次构建都变 →
  设备判 `cert is not same` 拒绝覆盖。推包工具只看蓝牙传输 `completed` 会误报成功。
  真机验证前先 `bdb -s <MAC> uninstall <package>` 再装。
- 抓日志确认启动探针出现，才算代码真跑起来。

---

## 8. 改渲染的检查清单

1. 新动作先问：能不能用图层 `transform` 动画，不重画 canvas？（整体位移/缩放/旋转）
2. **每帧总点数**（`moveTo+lineTo`）有没有超过 ~90 avg / ~150 p99？新增模型/字形/图标先过 harness 看总点数。
3. 单次 stroke 的 path 点数会不会超 100（更稳 ≤35）？每帧 stroke 次数 × 帧率是否 ≤85（更稳 ≤40）？
4. 样式是不是在 `beginPath()` 之前设的？（分段 stroke 比末尾早）
5. 有没有二次 `getContext`？canvas 父链是不是扁平的？
6. 颜色是不是纯 `#rrggbb`？有没有混进渐变 / rgba？
7. 有没有用百分比定位？中文 `fillText` 有没有截断？
8. 定时器在 `onHide`/`onDestroy` 收口了没？传感器退订了没？
9. 传感器方向对不对？多个传感器汇入的变量在**消费处**统一翻转符号。
10. 分辨率和帧率有没有分开单独验证？
11. 改完必须：harness 点数验证 + 模拟器截图 +（上真机）卸载重装 + 抓启动探针。

---

## 9. 什么时候不该用逐帧 canvas

状态型 UI（表盘、桌宠、表情脸）内容大部分时间不变，逐帧重画是浪费且易踩红线。
watchbot 的架构是：

- **canvas 只在内容真的变了的时候画一次**（换脸、眼神跟随，且跟随要节流）。
- **所有动效交给图层 `transform`**：整块 canvas 用 CSS `@keyframes` 或
  `Element.animate()` 做位移/缩放/旋转/闪烁，不消耗任何 canvas 原生绘制调用。
- 这样每秒原生绘制次数接近 0，彻底绕开红线。

实时 3D（相机/敌人/子弹每帧都变）不能照搬这套，但**能借鉴的是两条防卡死红线和
分级探针定位法**。判断标准：画面内容是否每帧都变？变 → 逐帧 canvas；不变 → 画一次 + 图层动画。

---

## 10. 相关系统能力（游戏/实时应用常用）

这些和渲染无关，但实时应用几乎都要用，一并记下（均已查证 BlueOS 离线文档）：

### 屏幕常亮

```js
import brightness from '@blueos.hardware.display.brightness'
// manifest features: { "name": "blueos.hardware.display.brightness" }
brightness.setKeepScreenOn({
  keepScreenOn: true,
  fail: function (data, code) { console.log('fail ' + code); }
});
```

`onReady`/`onShow` 开、`onDestroy` 关（传 `false`）。

### 关闭侧滑返回

两种方式叠加最稳：

1. manifest 页面配置：`"followHand": "disable"`（禁止右滑跟手，官方声明式开关）。
2. 代码里：`this.$page.setStopGestureQuit(1)`（1 屏蔽 / 0 不屏蔽，依赖 router feature）。

若还想自己接管返回动作，实现 `onBackPress()` 返回 `true`——注意该回调**只有**
在页面配了 `followHand: disable` 时才生效。

### 传感器高频模式

- 加速度计 `sensor.subscribeAccelerometer({interval:'game', ...})` 是文档唯一确认的
  20ms 高频模式。
- 陀螺仪 `sensor.subscribeGyroscope` 文档**无 interval 参数**（约 200ms）；传
  `interval:'game'` 若被忽略也无损。
- 三者都需在 manifest 声明 `{ "name": "blueos.hardware.sensor.sensor" }`，
  打包后规范化为 `system.sensor`。
