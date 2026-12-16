# AI-Spine-Factory

M0～M1 将 S.1 和 S.1.1 中的绘图、打包、绑定、动画和校验逻辑抽成 Python SDK。可在本目录独立运行，也可单独安装 Core。示例用两个版本的原始成品做回归，目标数据格式为 Spine 3.8.x JSON。

[架构与数据约定](ARCHITECTURE.md) · [实测报告](M0_M1_REPORT.md) · [路线图](ROADMAP.md) · [创作经验](CREATIVE_NOTES.md)

## M4 Codex Skill

在本仓库开启新 Codex 会话，输入 `$spine-asset-production` 和任务。可直接从已完成阶段继续。详见 [Skill 入口](.agents/skills/spine-asset-production/SKILL.md)、[项目记录模板](.agents/skills/spine-asset-production/assets/brief.md) 和 [M4 验收报告](M4_SKILL_REPORT.md)。

```text
$spine-asset-production CREATE 设计向右飞的原创纸鹤，Spine 3.8.99，Creator 3.8.8，显示宽 120 px，含盘旋和落地。先交付需求表和拆分方案。
$spine-asset-production ANIMATE 为 projects/hero/export/v1/hero.json 新增点头，最低点触发 signal，保留旧数据，另存 v2。
$spine-asset-production PROCESS 将 examples/cerberus/reference/s11/cerberus.json 的纹理缩至 50%，显示大小不变，输出到新的 build/m4-half 目录并验证。
```

RIG 用于已拆分部件的初步绑定，REPAIR 用于定位和局部修复。新角色建议独立放在 `projects/<asset-name>/`，保存 refs、src、parts、config、export 和 qa。使用已有 SDK 和工具，不要求读取旧会话或重建示例。

### 可选的用户级安装

需要在其他项目调用时，从本仓库根用 PowerShell 复制整个 Skill。下例遇到已有安装会停止。请自行选择是否更新已有副本，避免两个版本漂移。

```powershell
$root = (Get-Location).Path
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skills = Join-Path $homeDir 'skills'
$dest = Join-Path $skills 'spine-asset-production'
if (Test-Path -LiteralPath $dest) { throw "已有安装 $dest" }
New-Item -ItemType Directory -Force -Path $skills | Out-Null
Copy-Item -LiteralPath '.agents/skills/spine-asset-production' -Destination $dest -Recurse
$env:AI_SPINE_FACTORY_ROOT = $root
```

从该终端启动 Codex 或在请求里写明 SDK 绝对路径。变量仅在本次进程及其子进程生效，是 Skill 的定位约定。保留完整仓库和依赖，单独安装 Core 不包含 toolkit、viewer 或工作台。外部项目使用绝对路径，工具在 SDK 根运行。

## M3 本地 Web 工作台

首次准备 Python 3.10、Node.js 24 和支持 WebGL 的浏览器，双击 [install.bat](install.bat) 安装依赖并构建前端。以后双击 [start.bat](start.bat) 即可打开 [本机工作台](http://127.0.0.1:8765/)。不需要启动 Creator 或 Codex。

**关闭浏览器标签页会保留后台服务。** 要停止整个工作台，请点击网页右上角“关闭工作台”并确认，或双击 [stop.bat](stop.bat)。[status.bat](status.bat) 查看运行状态和 PID，[restart.bat](restart.bat) 安全重启。处理资产期间会拒绝停止或重启，待完成后再试。

拖入 Spine 3.8.x JSON、经典 Atlas 和全部同目录 PNG，即可同步对比动画。右栏选择缩放或像素化参数，点击“应用参数”，确认右侧预览后导出 ZIP。工作台启动时自动加载 Cerberus S.1.1，保留上次成功应用的配方。

[安装与使用、资源限制和运行时许可](workbench/README.md) · [M3 验收报告](M3_REPORT.md) · [实际截图](workbench/evidence/workbench.png)

## 最短验证路径

仅有 Git 跟踪文件时，先安装下面的 Python 依赖，直接执行 `python -m toolkit.check examples/cerberus/reference/s11/cerberus.json`。下文涉及示例生成、相关回归和专属预览配置的步骤需要本地完整 examples/cerberus 目录。

将整个目录复制到目标位置，在项目根目录打开 PowerShell。以下命令使用 Python 3.10，无需启动 Creator、浏览器或 Node。首次安装依赖需要可用的 Python 包源或本地缓存。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m examples.cerberus --increment-only --verify
.\.venv\Scripts\python.exe -m toolkit.check build/cerberus/s11/cerberus.json
```

- `unittest` 运行 20 项离线测试。涉及 Creator 的测试只读取随附采样记录。
- `--increment-only` 从 `examples/cerberus/reference/s1/` 读取原版，使用 `parts_fx/` 三张已处理的图块，追加四段动作、事件和特效。结果写入 `build/cerberus/s11/`，无需已有 `build/`。
- `--verify` 逐字节比对本次生成的 JSON、Atlas、PNG。引用错误、网格错误或文件差异会返回非零状态。
- 检查其他资产可运行 `python -m toolkit.check path/to/asset.json`。默认查找同名 `.atlas`，也可传 `--atlas path/to/sheet.atlas`。纹理文件名从 Atlas 页头读取。

下文的 `python` 指安装过依赖的解释器。PowerShell 下可以沿用 `.\.venv\Scripts\python.exe`。迁移时只复制源码、样本和清单，在新位置重建虚拟环境。`build/`、`.venv/` 和编辑器缓存均可省略。

## M2.1～M2.2 资产分析与缩放

在仓库根目录安装上述 Python 依赖即可运行，无需 AI、Creator 或浏览器。以下命令使用新的输出目录。已有同名目标文件时工具会退出，重复运行请换目录。

```powershell
$src = 'build/cerberus/s11/cerberus.json'
python -m toolkit.inspect $src
python -m toolkit.inspect $src --json
python -m toolkit.resize $src --mode asset   --scale 1    --output build/m2/control
python -m toolkit.resize $src --mode texture --scale 0.5  --output build/m2/texture50
python -m toolkit.resize $src --mode asset   --scale 0.5  --output build/m2/asset50
python -m toolkit.resize $src --mode asset   --scale 0.25 --output build/m2/asset25
```

- `texture` 原样复制 JSON，仅缩放纹理和 Atlas。适合保持显示尺寸并降低显存占用。
- `asset` 同步缩放骨架、附件、距离型约束参数和动画空间数据。验收时固定相机和节点缩放。比例 1 会逐字节复制所有文件。
- `--scale` 接受有限正数，支持放大。默认使用 Lanczos，可加 `--filter nearest` 选择最近邻重采样。该选项保留 Atlas 的运行时采样设置。
- 两个命令都支持 `--atlas` 指定输入图集，默认读取同名 `.atlas`。输出 Atlas 使用 JSON 主文件名，纹理保留相对路径。`--json` 输出机器可读结果。事件时刻与时长以秒计，体积以字节计，利用率为 0 到 1 的比值。
- 范围限 Spine 3.8.x JSON 和经典文本 Atlas，支持多页、直通 Alpha 的 RGBA8888 PNG、Linear/Nearest、无重复平铺、0° 或 90° 旋转。拒绝 PMA、九宫格、未知附件和无法安全处理的约束。每个区域独立处理并扩边，必要时重新打包。小图和裁边区域受整数像素与留白影响，最终页尺寸以统计结果为准。

可在仓库根目录直接调用 Python API。两个函数均返回可用 `json.dumps` 序列化的字典。独立安装的 Core 包不包含 toolkit。

```python
from toolkit.inspect import inspect
from toolkit.resize import resize

source = "build/cerberus/s11/cerberus.json"
stats = inspect(source)
print(stats["animations"]["attack_breath"], stats["rgba8888Bytes"])
result = resize(source, scale=0.5, mode="texture", output="build/half", filter="lanczos")
print(result["before"]["bytes"], result["after"]["bytes"])
```

详见 [四组资源与 Creator 验收报告](M2_1_M2_2_REPORT.md)。

## M2.3 离线像素美术转换

`toolkit.pixelate` 在仓库根目录运行，沿用 requirements.txt，无需 AI、Creator 或网络。输入范围和防覆盖规则与 Resize 相同。建议从 4 像素、32 或 64 色开始试。每次使用新的输出目录。

```powershell
$src = 'build/cerberus/s11/cerberus.json'
python -m toolkit.pixelate $src --block 4 --colors 64 --mode compact --output build/pixel64
python -m toolkit.pixelate $src --block 4 --colors 32 --dither --mode preserve --output build/pixel32
python -m toolkit.pixelate $src --colors 32 --preserve-alpha --output build/palette --json
python -m toolkit.pixelate $src --alpha-threshold 110 --output build/hard-edge
```

| 参数 | 行为 |
|---|---|
| `--block N` | 正整数，默认 1 关闭分块。2、4、8、16 或自定义，单位为输入部件像素，低分辨率宽高分别取整且至少为 1。 |
| `--colors N` | 2～256，省略或填 `unlimited` 关闭限色。所有页共用一个色板，完全透明像素不参与。无限色仍会因降采样产生平均色。 |
| `--mode preserve` | 默认。每个部件独立 BOX 降采样，再以最近邻放回原部件尺寸。 |
| `--mode compact` | 直接打包降采样部件，减少纹理开销。两种模式都逐字节保留输入 JSON。 |
| `--dither` | 默认关闭。按部件的低分辨率网格叠加固定 4×4 Bayer 亮度偏移，再映射到共享色板。单独开启会产生有序明暗纹理。 |
| `--preserve-alpha` | preserve 模式逐像素恢复输入 Alpha。compact 模式因尺寸变化保留降采样后的连续 Alpha。默认 Alpha 跟随像素块。 |
| `--alpha-threshold N` | 1～255，大于等于阈值变为不透明，其余变透明。与上项互斥。若非空部件将完全消失，保留一个采样点并给出警告。 |
| `--filter nearest` | 默认写入 `Nearest,Nearest`，可选 `linear`。Creator 导入后还需检查 PNG 的 Texture2D Min Filter 和 Mag Filter 都为 Nearest，避免工程设置覆盖采样效果。 |
| `--atlas PATH`、`--output DIR`、`--json` | 可指定非同名输入 Atlas，必须指定输出目录。JSON 模式返回前后统计和警告。 |

```python
from toolkit.pixelate import pixelate

result = pixelate("build/cerberus/s11/cerberus.json", "build/demo-pixel",
                  block=4, colors=32, mode="compact", dither=False,
                  alpha_threshold=None, preserve_alpha=False,
                  atlas_path=None, filter="nearest")
print(result["before"]["paletteSize"], result["after"]["paletteSize"])
print(result["after"]["textures"], result["warnings"])
```

`paletteSize` 统计区域内 Alpha 大于零的不同 RGB 数，忽略透明背景和外扩边。Python 用 `colors=None` 关闭限色。

**与 Resize 组合**。需要改变角色空间尺寸时，建议先用 Asset Resize，再按目标纹理密度像素化。若对已像素化的输出再缩放，选 Resize 的 `--filter nearest`，避免平滑滤波产生中间色。后续缩小仍可能丢失细线或使像素格不均匀。

```powershell
python -m toolkit.resize $src --scale 0.5 --mode asset --output build/pre-half
python -m toolkit.pixelate build/pre-half/cerberus.json --block 4 --colors 32 --output build/half-pixel
python -m toolkit.resize build/pixel64/cerberus.json --scale 0.5 --mode asset --filter nearest --output build/post-half
```

[运行时对照、视频与实测数据](M2_3_REPORT.md)

## 全量重建

额外准备 Node.js 24 和 Chrome。Node 端只用内置模块、fetch 和 WebSocket，无需 `npm install`。

```powershell
python -m examples.cerberus --verify
python -m toolkit.check build/cerberus/s1/cerberus.json
python -m toolkit.check build/cerberus/s11/cerberus.json
```

全量路径从 25 份矢量定义生成 SVG 和透明 PNG，打包原版 22 块纹理，构建 S.1，再以刚生成的 S.1 为输入追加三块纹理和四段动作。基准目录仅在比较时读取。`build/cerberus/` 下的 `raster/`、`parts/`、`rects.json`、`s1/`、`s11/` 都是可重新生成的输出。相同命令会更新这些文件。

| 工具 | 需要时机 | 查找方式 |
| --- | --- | --- |
| Python 3.10 及三项依赖 | Core、示例、校验 | `requirements.txt` 固定实测版本。建议独立环境，避免同时安装两种 OpenCV 包 |
| Node.js 24 | 栅格化和浏览器采集 | 默认 `node`。Python 栅格化入口也支持环境变量 `NODE` |
| Chrome 或 Chromium | 全量重建、采集 | `CHROME` 可指定可执行文件。自动检查常见安装位置与 PATH，Windows 也尝试 Edge |
| Cocos Creator 3.8.8 | 生成或构建预览工程 | `COCOS_HOME` 指向包含 `CocosCreator.exe` 和 `resources` 的目录。也检查 PATH 和系统 ProgramData 下的标准安装位置 |
| FFmpeg，含 libx264 | 录制 MP4 | PATH 中的 `ffmpeg` 或 `FFMPEG` 指定的程序 |

严格的 PNG 对比会受浏览器和栅格化环境影响。重算动作优先使用增量路径。若全量重建出现差异，请先检查 [报告中的版本和定位方法](M0_M1_REPORT.md)，保留原基准。

## Creator 简易预览与录制

已生成 S.1.1 后执行以下命令。若只想看成品，可将资产路径换为 `examples/cerberus/reference/s11/cerberus.json`。

```powershell
python -m viewer.project build/cerberus/s11/cerberus.json --profile examples/cerberus/preview.json --build
node viewer/capture.mjs play
node viewer/capture.mjs sample
python -m examples.cerberus.regression
node viewer/capture.mjs video run
```

1. `viewer.project` 校验输入并从本机 Creator 空白 2D 模板生成 `build/Creator/`。`--build` 触发 Web Desktop 构建，日志在 `build/creator.log`。省略此选项可以手动打开工程的 `assets/Preview.scene`。只在生成目录维护资源副本、脚本和 UUID，重新生成会更新模板文件。
2. `play` 实时点击按钮，`sample` 按固定步长推进组件并截取 PNG。两者检查当前轨道、循环、完成回调、事件名称、时间和整数值。`build/capture/` 保存 `play.json`、`sample.json`、截图和最近一次控制台日志。`examples.cerberus.regression` 检查完整的两份记录，包含示例特效的开关和网格数量。
3. `video run` 输出 `build/capture/preview.mp4`。三个采集模式均可指定单个动作，省略名称即处理全部动作。每次采集会重写该模式的记录，视频模式还会写出 JPEG 帧。
4. 默认使用只监听本机回环地址的临时服务器。也可打开同一生成工程的编辑器预览，设置 `$env:CREATOR_PREVIEW = 'http://127.0.0.1:7456/'`。更新资产或配置后须重新构建或刷新编辑器资源。
5. 使用其他资产时，省略 `--profile` 将按 JSON 顺序播放所有动作，默认单次播放。可参考 [示例配置](examples/cerberus/preview.json) 设置 `order`、`loops`、`title`、`x/y/scale`、`width/height`、`fps`、`shots` 和可选 `ikTolerance`。`order` 必须恰好列出所有动作，截图帧从 0 开始。S.1 只有五段动作，请省略 S.1.1 配置或另配。

[查看本次喷吐截图](examples/cerberus/evidence/5-attack_breath-30.png) · [跑步录制样片](examples/cerberus/evidence/preview.mp4)

## 在其他 Python 项目使用 Core

在本项目根目录执行 `python -m pip install .`，或从其他环境指定本目录路径。安装包 `ai-spine-factory` 映射为 `spine_factory` 命名空间，包含 `core/` 的 Python 模块和 `browser.mjs`。仓库内源码运行时使用 `from core import ...`。示例、校验命令和预览工程随源码目录提供。

以下代码在另一份文件中追加或更新一条旋转时间轴。请传入同目录有配套 Atlas 和纹理的 Spine JSON。已有同名动作的其他轨道和未知字段保留。

```python
from pathlib import Path
from spine_factory import animation as anim, spine, validation

def add_turn(source):
    source = Path(source)
    data = spine.load(source)
    root = data["bones"][0]["name"]
    clips = data.setdefault("animations", {})
    clip = clips["turn"] if "turn" in clips else anim.add(data, "turn")
    track = ("bones", root, "rotate")
    anim.put_key(clip, track, anim.key(0, (0.25, 0, 0.75, 1), angle=0))
    anim.put_key(clip, track, anim.key(0.4, angle=12))
    validation.validate(data, source.with_suffix(".atlas"))
    spine.save(source.with_name(source.stem + "_edited.json"), data)
```

### 常用 API

| 模块 | 入口和约定 |
| --- | --- |
| `drawing` | `Drawing(scale=4)` 的 `start(name,x,y,w,h)` 开始部件，`p/line/dot` 绘制，`grad` 定义渐变，`group/end` 配对局部变换，`finish()` 结束。颜色用无井号十六进制或 `@渐变名`。`rasterize(folder)` 返回图像字典，`prepare(image,size,bleed=4,clockwise=False)` 降采样和扩散透明区 RGB |
| `atlas` | `read(path)` 返回有序 `Page` 列表，`write(path,pages)` 写文本。`Region.rect` 是实际占用矩形，`crop(image,restore=True)` 还原旋转与裁边。`pack(parts,page_name,limit,margin,extrusion,align)` 返回页和 RGBA 图像，调用方保存图像。`append(source,dest,{name:(x,y,image)},gap)` 向另一目录复制并追加 |
| `spine` | `new/load/save` 使用原生字典。`find(items,name)` 返回原对象，可直接更新。`add_bone/add_slot/add_skin/add_attachment` 追加，冲突报错。`clean` 仅用于自愿舍入的新生成数据 |
| `rigging` | `Rig(data,rects,skin="default")` 的 `bone/slot/region/mesh/ik` 就地构建。`grid(rect,nx,ny)` 生成普通网格，追加 `fn,index` 可生成加权网格。`fn(x,y)` 返回若干 `(骨名,局部x,局部y,权重)`。`world_matrices/to_world/to_local` 处理绑定姿势，`blend/encode_weights/clockwise_uv` 处理权重和 UV |
| `animation` | `sample(pose,frames,fps=30,loop=False)` 采样并裁点。`pose(秒)` 返回骨名到 `(x,y,角度,sx,sy)` 的映射。`key` 支持线性、`"stepped"` 和四元贝塞尔，`set_curve` 改已有曲线。`put_key` 按时间插入或局部更新。`attachment/color/draw_order/event` 写专用轨道，`add` 拒绝覆盖同名动作 |
| `validation` | `check(json_path,atlas_path=None)` 检查三件套。`validate(data,atlas_path=None)` 供内存编辑使用，省略图集时只查 JSON。`mesh_stats` 可单独检查网格。返回统计字典，遇错抛出异常 |

动画事件要先在 `data["events"]` 声明默认值。附件键传 `None` 表示卸载。Draw Order 偏移按原 Slot 顺序给出，空列表恢复原顺序。更多可执行用例见 [Core 测试](tests/test_core.py) 和 [成品回归](tests/test_cerberus.py)。
