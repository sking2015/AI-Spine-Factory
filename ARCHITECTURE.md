# AI-Spine-Factory 架构

## 依赖方向

```text
examples/cerberus/ ─┬─► core/drawing.py ─► core/browser.mjs ─► Node + Chrome
                    ├─► core/atlas.py ───► Pillow + NumPy
                    ├─► core/rigging.py ─► core/spine.py
                    └─► core/animation.py

toolkit/check.py ─────► core/validation.py ─► core/spine.py + core/atlas.py
viewer/project.py ────► core/validation.py + 本机 Creator 模板
viewer/Lab.ts ────────► 生成的 Settings.ts + Cocos sp.Skeleton
viewer/capture.mjs ───► core/browser.mjs + 本机预览页 + 可选 FFmpeg
```

Core 无示例、播放器或原实验依赖。绘图阶段还使用 NumPy、OpenCV 和 Pillow。JSON 与动画模块可以单独导入，导入时不读工作文件、不创建场景或打开浏览器。Python 包清单仅包含 Core，插件或其他项目可安装同一份实现。示例、测试和预览命令在源码根目录用 `python -m` 或 Node 直接运行。

## 数据约定

### 图像与图集

- `Drawing` 实例保存部件名、局部矩形和 SVG 字符串。SVG 的 X 轴向右，Y 轴向下，矩形 `(x,y,w,h)` 相对关节原点，以场景单位表示。绘图倍率、输出像素密度、场景缩放分开设置。
- 栅格化批次通过标准输入传递部件名。浏览器读取本地 SVG 的数据 URL，在透明 Canvas 上绘制。临时浏览器配置按调用隔离。`prepare` 可在降采样前顺时针旋转，之后只向 Alpha 为零的像素扩散 RGB。
- 图集的 `xy` 是从页左上计的像素坐标。`Region.rect` 考虑旋转后的实际宽高。还原裁边时，`offset` 的纵向偏移从原图底边计算。页和区域分别保留字段字典及原有顺序，读写会规范化排版。
- `pack` 先按最长边稳定排序，再从最靠上、最靠左的空闲矩形分配空间，复制区边缘与留白分别由 `extrusion` 和 `margin` 控制。返回的 `Page` 描述新纹理，调用方保存文本和图像。
- `append` 面向一张已有图集。调用方指定追加坐标。校验重名、边界、区域距离和现有可见像素后才写新文件，要求输出目录与输入目录分离，保留旧 Atlas 字节前缀。示例的预旋转和 UV 变换为配对操作，Atlas 字段保持 `rotate: false`。

### 骨架与绑定

- `spine.load` 读取 3.8.x 为原生字典，`save` 只做格式序列化。未知键以及数组顺序随对象保留。空白、数字文本形式和 Unicode 转义不承诺逐字节往返。`spine.clean` 只在示例生成路径显式使用。
- `Rig` 绑定一个目标文档、一张局部矩形表和一个皮肤名。父骨必须先于子骨建立，索引与绑定姿势保存在实例中。同一批绑定通过同一个 `Rig` 追加。直接改变骨骼数组后请重新构造实例，避免缓存过期。
- Spine 场景坐标 Y 向上，角度为度。采样网格时 `(u,v)` 映射到 `(x+w*u, -y-h*v)`。外轮廓顶点在前，内部顶点在后，`hull` 记录轮廓顶点数。每格两个三角形。
- 普通网格按顶点保存局部 XY。加权网格逐点保存影响数量和若干组 `[boneIndex, x, y, weight]`，其中 XY 位于对应骨骼局部空间。先追加骨骼再编码，禁止在未重映射权重时改变旧索引。
- `world_matrices` 计算普通继承模式下的绑定姿势矩阵，包含平移、旋转、缩放和剪切。`Rig.ik` 输出单骨或双骨约束，真正的约束求解和世界顶点采样交给 Creator。

### 动画与增量

- `animation.sample` 的回调只负责求姿态，位移与角度是相对绑定姿势的增量，缩放以 1 为基准。采样包含起点和终点。循环使用首姿替换末姿，随后跳过全中性的通道并按线性重建误差保留关键帧。位移和旋转的默认容差为 0.08，缩放为 0.002。
- `put_key` 就地插入或合并同一时间的字段。只改数值会保留已有曲线。更换成阶梯或贝塞尔时清理旧控制点，显式恢复线性可用 `set_curve(frame,"linear")`。Spine 3.8 贝塞尔字段为 `curve/c2/c3/c4`。事件采用独立的有序列表，同一时刻允许多条。
- `examples/cerberus/rig.py` 持有身体比例、网格影响函数和五段原动作。`increment.py` 输入原文档与未舍入的绑定姿势，只在数组尾部追加特效骨、Slot，写入新附件、事件定义和四段新动作。旧动作没有重新采样。该示例解算依赖其特定布局。
- 全量重建在 `build/cerberus/s1` 写出基线，再读回它生成 `s11`。增量路径改读随包 S.1 成品和三张已处理图块。两条路径都只从 `reference/s11` 读取期望值做比对。

### 校验与预览

- `validation.validate` 先检查父骨顺序、约束链和骨骼引用，再按所有皮肤枚举附件。允许默认无附件的 Slot。校验普通和加权网格、时间键、动作目标、事件、绘制顺序。提供 Atlas 时再验证页纹理、区域边界和路径。
- `viewer/project.py` 从资产生成动作、事件、IK 和网格列表，合并可选展示参数，同步写出 `Settings.ts` 和 `build/playback.json`。场景、脚本和工程 UUID 在新生成目录内分配并复用。`build/Creator` 存在但无生成标记时拒绝改写。
- `Lab.ts` 使用实时模式和直通 Alpha，切换时清轨并恢复绑定姿势。仅在 `capture=1` 时开放 `window.lab`，包括按钮中心、轨道、播放、回调历史和绘制结束后的步进函数。采集端从场景取按钮位置，用临时本机 HTTP 服务或已有本机编辑器预览。
- 静态检查面向文件语义，实时点击检查输入和回调，固定步长检查世界顶点与 IK。特定动作的验收条件留在 `examples/cerberus/regression.py`。采集结果不进入生成链。
