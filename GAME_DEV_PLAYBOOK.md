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

三条必须遵守的红线：单次 path ≤100 点、每秒 stroke ≤85 次、只用不透明 `#rrggbb`。

**PCAP 调参原则**（血泪教训）：在"path ≤100"前提下尽量取大。取值公式
`PCAP + 最长单条 trail 点数 ≤ 100`。取太小会把一帧切成十几次 stroke，
stroke 次数×帧率爆红线同样卡死——且画面点数没变、极难定位。

---

## 3. 避坑速查（高频，按症状查）

| 症状 | 首查项 |
| --- | --- |
| 全黑但 JS 活着 | style 不跨帧 → 每帧 beginPath 前重设 strokeStyle |
| 画面静止但能点 | 二次 getContext → onShow 别重建 canvas |
| 几帧内冻死 | 一次 stroke 点数超 100，或 stroke 次数×帧率超 85 |
| 只有一半画面 | canvas 父链套了 absolute 包裹层 → 展平 |
| 移动几帧卡死 | 每帧 stroke 次数顶格 → 调大 PCAP（见 OPTIMIZATION.md） |
| 画面压扁到左上角 + 右下残留线条 + 几秒后卡死 | **CTM scale 丢失**（真机 context 重建）→ 放大/清屏移入代理层，不依赖 scale（见通用指南 §3.8） |
| 模拟器偶发 ErrExit | 反复 reload 的竞态假象 → stop+start，只 reload 一次 |
| 颜色不对/忽明忽暗 | rgba/渐变 → 只用 #rrggbb |

完整版见 `BLUEOS_CANVAS_RENDERING_GUIDE.md` 和 blueos-ux-pitfalls skill。

---

## 4. 验证工具链（别靠猜）

### 4.1 离线 harness
把页面脚本抽成 Node 可跑（`export default` → `const __PAGE__ =`），用假 canvas 统计：
- 单次 stroke 点数峰值（红线 100）
- 每帧 stroke 次数、每秒次数（红线 85）
- 逻辑正确性（转向 delta、移动距离、模式切换）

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
| `RENDERING.md` | 本项目渲染方案与迭代史（§1~§11） |
| `OPTIMIZATION.md` | 本项目优化评估与红线余量 |
| `BLUEOS_CANVAS_RENDERING_GUIDE.md` | 渲染避坑百科（跨项目） |
| `README.md` | 玩家视角的玩法/构建说明 |
| blueos-ux-pitfalls skill | 21 条实测运行时硬约束 |
| blueos-studio skill | 构建/截图/交互/设备命令行 |
