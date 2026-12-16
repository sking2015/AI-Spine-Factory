# M3 Web Workbench 验收报告

2026-12-16 · Windows · Python 3.10 · Node.js 24 · Chromium WebGL · 1440 × 900

[使用说明](workbench/README.md) · [操作记录](workbench/evidence/browser.json) · [实际文件字节数、SHA-256 和画面测量](workbench/evidence/verified.json)

![S.1.1 原始资产与 Compact 的同帧对比](workbench/evidence/workbench.png)

## 结果

工作台通过 Windows 安装脚本构建，使用 start.bat --no-browser 启动 FastAPI，由同一进程提供生产前端。验收通过本地浏览器访问 127.0.0.1:8765。日常双击启动默认打开浏览器。所有截图来自实际工作台。

| 方案 | 声明尺寸 | 纹理尺寸 | PNG 字节 | 资产总字节 | RGBA8888 估算 | 有效 RGB |
|---|---|---|---:|---:|---:|---:|
| 原始 | 925 × 495 | 2048 × 1600 | 1440016 | 2060161 | 12.50 MiB | 53746 |
| 50% Asset | 462.5 × 247.5 | 1024 × 800 | 567114 | 1196406 | 3.125 MiB | 35251 |
| 4 px、32 色 Compact | 925 × 495 | 509 × 388 | 101148 | 721044 | 771.5 KiB | 32 |
| 先 50% Asset 再 Compact | 462.5 × 247.5 | 256 × 221 | 40148 | 669345 | 221 KiB | 32 |

资源总字节包括 JSON、Atlas 和 PNG，不含 ZIP 容器和可选报告。显存按 RGBA8888 基础层计算。组合方案的总字节减少 67.5%，估算显存减少 98.3%。

## 浏览器实测

- 开发前先使用独立 PixiJS 运行时加载 S.1.1，逐段推进九个动画，观察到 4 条 IK、14 个活动加权 Mesh、7 次动作事件和三束动态火焰。正式界面使用同一个渲染模块，左右各自持有 Spine 实例，使用同一播放时间、速度和观察参数。
- 点击加载示例，使用文件选择器导入和模拟文件拖放。逐段切换 idle、walk、attack_bite、hit、death、attack_breath、roar、run、attack_combo，确认播放时游标推进、暂停后保持。验证重播、2× 播放、关闭循环停在终点、鼠标拖动时间轴、前后步进 1/30 秒。时间轴事件标记来自 Inspector。
- 对比 attack_breath 第 1 秒截图中的高亮轮廓宽度。原件双窗为 472 / 472 px，[50% 实际尺寸](workbench/evidence/resize.png) 为 472 / 236 px，[等大显示](workbench/evidence/equal.png) 为 472 / 472 px，[组合结果](workbench/evidence/combined.png) 为 472 / 235 px。此项为截图宽度检查，未对所有网格顶点做跨引擎比对。
- [图集视图](workbench/evidence/atlas.png) 使用实际 PNG。切换结果时播放时间仍为 1 秒。修改像素块为 8 但未应用时导出 ZIP，配方仍为 4，统计与已应用的图像一致。
- 对四份浏览器下载包逐文件比对，原版与输入、其余三组与相同参数的独立 CLI 输出共 12 个文件逐字节一致。导入前后原始 JSON、Atlas、PNG 字节保持不变。记录见 [verified.json](workbench/evidence/verified.json)。
- 原有 20 项离线测试和独立的 4 项 API 测试通过。覆盖多页、非同名 Atlas、四种处理流程、错误版本、缺图、参数范围、请求大小、路径和来源限制。浏览器交互验收使用单页 Cerberus，未覆盖所有第三方导出器。

## 实现与边界

[后端](workbench/server.py) 直接调用 Inspector、Resize 和 Pixelate，共用按区域处理逻辑。新增可选输出页像素上限，CLI 默认行为保持不变。浏览器持有原件和已应用结果，每次从原件提交。使用手动应用和单任务处理，不后台连续重算。服务端临时目录按请求回收，不持久化上传。

[渲染模块](workbench/src/runtime.ts) 使用 PixiJS 7.4.3、@pixi-spine/runtime-3.8 4.0.6 与 @pixi-spine/base 4.0.6。依赖通过 npm 安装，适用 [pixi-spine 上游许可](https://github.com/pixijs-userland/spine/blob/master/SPINE-LICENSE) 和 [Spine Runtimes 授权条件](https://esotericsoftware.com/spine-runtimes-license)。对外发布前需核对许可与版权声明要求。未在本次工作中发布或部署构建。
