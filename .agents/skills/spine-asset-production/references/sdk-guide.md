# SDK 与命令

在完整源码根使用装有 requirements.txt 的 Python 3.10，下文 python 可替换为 .\.venv\Scripts\python.exe。源码从 core 导入，单独安装的 spine_factory 只含 Core。外部生成脚本可在本次进程的 PYTHONPATH 加入 SDK 根，脚本和输出留在角色目录。环境准备见 SDK 根 README.md。

## PROCESS

PowerShell 示例，换成实际输入，仅运行所需分支，每次指定新输出目录。非同名 Atlas 给各 toolkit 命令加 --atlas 路径。先检查源，转换后核对输出统计与警告并按[验收](quality-gates.md)复查。

```powershell
$src = 'examples/cerberus/reference/s11/cerberus.json'
python -m toolkit.inspect $src --json
python -m toolkit.check $src
python -m toolkit.resize $src --mode texture --scale 0.5 --output build/texture50 --json
python -m toolkit.resize $src --mode asset --scale 0.5 --output build/asset50 --json
python -m toolkit.pixelate $src --block 4 --colors 32 --mode compact --output build/pixel32 --json
```

- 保持显示尺寸、降低纹理开销选 texture，空间尺寸也变选 asset。比例为有限正数。默认 Lanczos。先调空间尺寸再像素化，已像素化再缩放用 --filter nearest。整数取整与重排会影响最终页尺寸。
- Pixelate 的 preserve 放回原部件尺寸，compact 直接打包低分辨率部件。--block 为正整数，--colors 取 2～256 或省略不限色。--dither 可选。--preserve-alpha 与 --alpha-threshold 互斥，只有 preserve 模式可逐像素恢复原 Alpha。检查细线、半透明辉光与小部件警告。示例参数来自 Cerberus，按目标尺寸重选。
- 转换面向 3.8.x JSON、经典文本 Atlas、直通 Alpha RGBA8888 PNG，可含多页。PMA、九宫格、未知附件或不支持的约束先报告具体限制，不强制转换。

## 新建打包

parts 为名称到 Pillow 图像的字典，out 为新建的 pathlib.Path 目录，data 是已绑定的文档。使用同一资源名和匹配的图块路径。

```python
from core import atlas, spine, validation

page, image = atlas.pack(parts, "hero.png", margin=6, extrusion=4)
image.save(out / page.name)
atlas.write(out / "hero.atlas", [page])
validation.validate(data, out / "hero.atlas")
spine.save(out / "hero.json", data)
validation.check(out / "hero.json")
```

pack 返回单页，按纹理预算选择 limit。已有资源用 atlas.read(path) 枚举页，按 page.name 定位图片。Region.crop(image,restore=True) 可还原旋转和裁边。已有资产追加见[特效](effects.md)。
