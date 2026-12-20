# BlueOS 线框游戏开发手册（可复用）

> 面向"以后还要做很多这类手表游戏"的场景。这是**跨项目**的流程与效率手册，
> 与项目内 `RENDERING.md`（本项目渲染细节）、`OPTIMIZATION.md`（本项目优化评估）、
> `BLUEOS_CANVAS_RENDERING_GUIDE.md`（渲染避坑百科）配套。
>
> 用法：新开一个线框游戏时，复制本文件到项目根目录，按 §1 流程走，按 §5 模板记录每次迭代。

---

## 1. 开发流程 SOP（从零到可交付）

1. **定基准**：找原版真实截图/源码，明确"像不像"的判定标准。
   源码优先（矢量数据精确），截图次之。例：Battlezone 用 `historicalsource/battlezone`
   的 `BZONE.MAC`/`BZMTNS.MAC`。
2. **解析原版矢量数据**：写一次性脚本把汇编 `VCTR` 序列转成 JS 折线数组。
   ⚠️ 注意 `.RADIX` 切换——同一文件里可能 16 进制区和 10 进制区混用（踩过）。
3. **搭最小骨架**：单 canvas + 分段 stroke 代理 + 固定 tick（见 §2）。先让一帧画出来。
4. **逐层加内容**：背景（山脉/月亮）→ 3D 模型 → HUD → 输入 → 玩法逻辑。
   每加一层跑一次 harness（§4.1），别等全做完才发现点数爆了。
5. **点数预算分配**：先算总点数/每帧 stroke，再决定哪些细节能留。
   标志性的 2D 元素优先精确复刻，内部细节线可省。
6. **输入接线**：表冠/触摸/传感器。真机传感器需在 manifest 声明 feature。
7. **性能红线复核**：harness + 压力测试 + 干净模拟器实渲（§4）。
8. **固化交付**：版本号、README、截图入库、git 提交、写迭代记录（§5）。

---

## 2. 渲染架构（经实战验证的骨架）

```
160×160 逻辑 buffer  →  CSS 放大到 320（低 buffer + CSS 放大，省内存又清晰）
单 canvas             →  只在 onReady 建一次，onShow 不重建（二次 getContext 会画面静止）
分段 stroke 代理 CTX   →  moveTo 处检查 PCAP，自动切 path（见通用指南 §5）
固定 tick 100ms(10fps) →  标题/结束画面 5fps 重绘
每帧零分配            →  顶点/粒子/字形全部 init 时预分配，帧内只改数值
```

红线（v1.0.8 订正后）：
- **主预算：每帧 `moveTo/lineTo` 总点数 × 帧率**。Battlezone 实测包线（10fps）：
  avg ≲ 90、p99 ≲ 150、峰值 ≲ 160。v1.0.4 ~90 点/帧流畅；v1.0.5 ~125 点/帧卡死；
  v1.0.6/1.0.7 只改 PCAP（stroke 降到 2~3 次/帧）但总点数仍 ~128 → 仍然卡/死机。
- 单次 path ≤100 点（更稳 ≤~35 点）；每秒 stroke ≤85 次（更稳 ≤~40 次/秒）；
  只用不透明 `#rrggbb`；style 每帧在 beginPath 前重设。

**PCAP 调参原则**：PCAP 只决定「同样的总点数怎么分桶」，**减少不了总点数**。
先砍每帧总点数，再取 `PCAP=24` 左右使 `PCAP + 最长单条 trail 点数 ≤ ~43`（本项目 maxPath=33）、
每帧 ≈4 stroke。不要为了少 stroke 把 PCAP 调到 72 让单条 path 涨到 84 点（v1.0.6/1.0.7 的教训）。
再加一条兜底：连续若干帧 `r` 超阈值就只隔帧渲染（10fps→5fps），`step(DT)` 保持每 tick 推进。

---

## 3. 避坑速查（高频，按症状查）

| 症状 | 首查项 |
| --- | --- |
| 全黑但 JS 活着 | style 不跨帧 → 每帧 beginPath 前重设 strokeStyle |
| 画面静止但能点 | 二次 getContext → onShow 别重建 canvas |
| 几帧内冻死 / 越来越卡 | **先看每帧总点数**（avg/p99/峰值），再看单条 path ≤100、stroke×帧率 ≤85 |
| 只有一半画面 | canvas 父链套了 absolute 包裹层 → 展平 |
| 移动几帧卡死 / 进游戏几秒死机 | **每帧总点数超包线**（不是只看 stroke）→ 先砍 HUD/装饰图标点数到 ≤~90 点/帧，再 PCAP=24（见 OPTIMIZATION.md） |
| 画面压扁到左上角 + 右下残留线条 | **CTM scale 丢失**（真机 context 重建）→ 放大/清屏移入代理层；这只修压扁，是否还卡要另看总点数（见通用指南 §3.8） |
| 模拟器偶发 ErrExit | 反复 reload 的竞态假象 → stop+start，只 reload 一次 |
| 颜色不对/忽明忽暗 | rgba/渐变 → 只用 #rrggbb |

完整版见 `BLUEOS_CANVAS_RENDERING_GUIDE.md` 和 blueos-ux-pitfalls skill。

---

## 4. 验证工具链（别靠猜）

### 4.1 离线 harness
把页面脚本抽成 Node 可跑（`export default` → `const __PAGE__ =`），用假 canvas 统计：
- **每帧 `moveTo+lineTo` 总点数 avg/p50/p90/p99/max**（主预算：avg ≲90、p99 ≲150 @10fps）
- 单次 stroke 点数峰值（≤100，稳 ≤35）
- 每帧 stroke 次数、每秒次数（红线 85）
- 逻辑正确性（转向 delta、移动距离、模式切换）

同一串固定种子输入（tap/拖动/表冠/开火）跑新旧版本对比，3000 tick，脚本参考 `E:/tmp/bz-lab/bench.js`。
还要单测自适应降载：把 `Date.now()` mock 成每次 +42ms，确认能触发且 `G.t` 的速度不变。

### 4.2 压力测试
模拟数百帧持续移动 + 开火，找峰值帧。本项目的 `E:/tmp/stress.js` 可直接改。

### 4.3 干净模拟器实渲
```
blueos-sim.js stop
blueos-sim.js start --project <dir> --device watch-round
blueos-ws.js reload            # 只一次
blueos-ws.js tap <x> <y> --delay 800
blueos-ws.js shot <out.png>
blueos-ws.js errors            # 看 getCurrentErrors
```
判冻结唯一可靠判据是**日志帧计数是否还在涨**，不是连拍两张 md5 相同。
注入移动后连续截两张，对比画面元素位置变化确认没停。

### 4.4 真机（如果要上）
先卸载旧包绕开证书覆盖问题；抓 `BZ fN s=N` 探针日志确认代码真跑起来。

---

## 5. 迭代记录模板（每次改动后追加）

```
## vX.Y.Z — 一句话主题
- 改动：改了什么（文件 + 关键函数）
- 动机：解决什么问题 / 新增什么
- 验证：harness 数值 / 压力测试 / 截图路径 / 真机结果
- 红线：maxPath __ / stroke __ 次每帧 / __ 次每秒
- 取舍：有没有牺牲什么，为什么
- 遗留：没验证的、待办的
```

实例见 `RENDERING.md` §7~§11（输入改造、常亮、原版复刻、卡死修复）。

### 实例：v1.0.8 — 从「很卡 + 进游戏几秒死机」回到 v1.0.4 稳定包线

- 症状：v1.0.4（~90 点/帧@10fps）流畅；v1.0.5 加 2D 复刻后 ~125 点/帧 → 卡死；
  v1.0.6 只把 PCAP 24→72（stroke 5→2 次/帧，单条 36→84 点，总点数仍 ~128）→ 仍卡；
  v1.0.7 去掉 CTM scale → 画面不缩了、标题帧耗时 50→5ms，但游戏帧仍 ~130 点/帧 → 「特别卡，进游戏几秒死机」。
- 诊断：用同一套 seeded harness 重放四个版本，**总点数**才与真机表现单调对应；PCAP 只是分桶。
- 改动：只砍绘制点数，不改逻辑/坐标/模型——生命坦克 11→7 点/辆、月亮 21→10 点、雷达环 13→9 点并删圆心十字、
  方向文字→3 点折线箭头、删 IN RANGE 文字（准星 XCROS1 已表达）、分数不画前导零、PCAP 72→24；
  另加「连续 6 帧 r>40ms → 渲染隔帧（5fps），step 仍每 tick」自适应降载。
- 结果（离线/模拟器）：87.7 点/帧 avg、p99 133、max 148、maxPath 33、stroke 3.87/帧——每项 ≤ v1.0.4；
  模拟器标题/游戏/表冠移动截图正常、无 ERR、无 degrade 日志。**真机结果待用户实测。**
- 教训：性能"红线"必须多维看；**总点数**这个维度前两版完全没测。一个小装饰图标（21 点月亮、每辆 11 点坦克 ×N）
  就能把已证流畅的游戏推下悬崖。

### 实例：v1.0.9 — 「坦克一进画面就掉帧」：按场景分桶找尖峰

- 用户反馈：v1.0.8 后总体好多了，但「画面里出现坦克时仍掉帧」。
- 诊断：把 3000 tick 按「`drawRobot` 是否真的向 canvas 输出了点」分桶。v1.0.8 无坦克帧 avg 84.1，
  坦克可见帧 **106.9 / p99 139 / max 148**（v1.0.4 同场景 103.9）——总体平均掩盖了这个尖峰。
  分桶后最大尖峰是 `BLOCKED` 矢量字：7 字形 ≈ 40 点/次，恰在坦克贴脸/撞障碍时闪（帧顶到 138）。
- 改动（只动绘制）：坦克模型 24→9 点（船体轮廓环 7 + 炮管中线 2）；雷达碟只在 `G.dist<7000` 近处画（LOD）；
  `BLOCKED` 字→4 点 ×；普通准星 12→8 点（进射界 `XCROS1` 保留）。
- 结果：坦克可见帧 **86.8 avg / p90 102 / p99 113 / max 115**，只比无坦克帧高 6.8 点；
  总体 81.0 avg / max 120；maxPath 33、stroke 3.58/帧。模拟器正常；真机待复测。
- 教训：**优化要看最重场景/分位数，不要只看总体平均**；逐字绘制的矢量文字（一个 7 字母词 ≈ 40 点）
  是游戏帧里最贵的动态元素，能用 4~5 点图形替代就别用文字。

---

## 6. 效率技巧（省时间的经验）

- **脚本抽取 + Node harness**：比反复构建+截图快一个数量级，点数问题离线就能发现。
- **一次性解析脚本**：原版矢量数据用 Python 解析成 JS 数组，别手抄。
- **git 提交**：先 `git status --short` 确认暂存清单，排除 node_modules/dist/.workbuddy/
  `__pycache__`。沙箱 `git push` 若 schannel 失败，走 Git Data API（github-push-via-git-data-api skill）。
- **GitHub 仓库**：项目根目录即仓库根，避免维护两份副本。
- **记忆沉淀**：每次实质性改动写 `.workbuddy/memory/YYYY-MM-DD.md`，跨项目惯例写
  `~/.workbuddy/MEMORY.md`。

---

## 7. 相关文件索引

| 文件 | 用途 |
| --- | --- |
| `RENDERING.md` | 本项目渲染方案与迭代史（§1~§13，v1.0.8 见 §13） |
| `OPTIMIZATION.md` | 本项目优化评估与红线余量 |
| `BLUEOS_CANVAS_RENDERING_GUIDE.md` | 渲染避坑百科（跨项目） |
| `README.md` | 玩家视角的玩法/构建说明 |
| blueos-ux-pitfalls skill | 21 条实测运行时硬约束 |
| blueos-studio skill | 构建/截图/交互/设备命令行 |
