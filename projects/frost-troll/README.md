# 霜脊 · Frost Troll

[查看五个动作的 Creator 录像](qa/v03/creator/preview.mp4)　·　[透明背景大图](qa/v03/review/setup.png)　·　[重击分镜](qa/v03/review/attack.png)　·　[M5 实验报告](M5_REPORT.md)

![Creator 3.8.8 待机画面](qa/v03/creator/0-idle-0.png)

## 交付状态

当前候选为 **v03**。文件校验、双运行时加载、实播、回调、网格、行走支撑和重建一致性已通过。**视觉验收留有一项**，倒地末姿的远侧前臂冰晶越过地面约 16.22 单位。[末帧画面](qa/v03/creator/4-death-53.png)和[验证摘要](qa/v03/verification.json)保留了这个问题。v01、v02 用于复盘，代码入口对应 v03。

## 接入

将 [frost-troll.json](export/v03/frost-troll.json)、[frost-troll.atlas](export/v03/frost-troll.atlas)、[frost-troll.png](export/v03/frost-troll.png) 一起放入 Cocos Creator 3.8.8 的同一资源目录。使用导入的 SkeletonData、REALTIME、直通 Alpha，关闭预乘，纹理缩小和放大均使用 Linear。原始显示比例为 1，近脚基线为根节点 Y=0，朝右，静姿可见高度约 500.5。截图摄像机参数只用于复核。

| 动作 | 秒 | 播放 | 集成要点 |
|---|---:|---|---|
| idle | 3.0 | 循环 | 原地呼吸，下颌、肩晶、须尖错峰 |
| walk | 1.6 | 循环 | 原地走，1 倍速下角色节点向右每秒 140 单位，每周期 224 单位。改变缩放或播放速率时同比调整位移 |
| attack | 1.8 | 单次 | 先撤步重心并举拳，第 24 帧砸地，停压至第 30 帧，再收招。仅触发一次 `attack_hit`，时间 0.8 秒，整数 1。拳心横坐标约 +162.28 |
| hit | 0.6 | 单次 | 踉跄后回到静姿 |
| death | 1.8 | 单次 | 屈膝倒地，眼光熄灭，保留末姿 |

帧号从零开始，30 fps。判定采用事件回调。攻击在接触前被中断时不会产生伤害事件。实测直接切换和 0.1 秒混合，尚未覆盖实际游戏控制器、多轨叠加、原生平台和不同缓存模式。

## 本地复现

从完整 SDK 仓库根运行。使用本机已安装的 Python 3.10 及仓库 requirements、Node 24、Chrome，视觉复核使用 Workbench 已安装的依赖。Creator 3.8.8 和 FFmpeg 用于实机引擎采集及视频。记录环境与提交见 [M5_REPORT.md](M5_REPORT.md)。全程不需下载美术。复现当前版本的文件哈希可直接运行下列命令。

```powershell
.\.venv\Scripts\python.exe -B projects/frost-troll/src/reproduce.py v03
```

如需重新生成独立版本并重跑全流程，使用新的版本名。生成器拒绝覆盖已有版本。每次构建单独使用项目内的 `build/<版本>/`，生成的 Creator 临时工程和视频中间帧无需交付。

```powershell
$version = 'rebuild01'
.\.venv\Scripts\python.exe -B projects/frost-troll/src/generate.py $version
node projects/frost-troll/src/review.mjs $version
.\.venv\Scripts\python.exe -B projects/frost-troll/src/creator_qa.py $version --video
node projects/frost-troll/src/interrupt.mjs $version
.\.venv\Scripts\python.exe -B projects/frost-troll/src/reproduce.py $version
.\.venv\Scripts\python.exe -B projects/frost-troll/src/verify.py $version
```

`generate.py` 内部实际调用 `toolkit.check` 与 `toolkit.inspect --json`。采集若在构建后中断，给 `creator_qa.py` 同一命令追加 `--resume`，脚本会先比对输入哈希。复核脚本发现明显越地时保存 `verification.json` 并以非零码退出，v03 会保留这一警告。换版需重建，切勿复用与资源不匹配的测试工程。

## 目录

- [BRIEF.md](BRIEF.md) 记录制作前假设。[config/preview.json](config/preview.json) 固定取景、动作顺序、循环和 41 个截图帧。
- [src](src/) 中 `paint.py` 定义色阶与冰晶等图案，`bust.py`、`arms.py`、`legs.py`、`impact.py` 绘制原始矢量件，`rig.py` 保存关节和层次，`motion.py` 保存全动作参数。
- [parts/v03](parts/v03/) 存放逐件 SVG、4 倍透明 PNG、[局部矩形](parts/v03/rects.json)和[绑定轴心](parts/v03/anchors.json)。矩形为相对关节的左、上、宽、高，X 向右 Y 向下。骨骼表为 Spine 父骨局部空间，Y 向上。
- [export/v03](export/v03/) 是引擎输入。[qa/v03](qa/v03/) 包含构建与工具记录、[几何数据](qa/v03/review/metrics.json)、[实播](qa/v03/creator/play.json)、[逐帧](qa/v03/creator/sample.json)、[中断测试](qa/v03/creator/interruptions.json)、[复现哈希](qa/v03/reproduction.json)。
- `src/silhouette.py` 是首版矢量拼合预检，未求解运行时姿势。实际裁决采用 Workbench 渲染器与 Creator 的结果。
