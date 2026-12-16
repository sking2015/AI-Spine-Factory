# Spine Factory 本地工作台

## 安装与启动

1. 在 Windows 上准备 Python 3.10、Node.js 24 和支持 WebGL 的 Chrome 或 Edge。首次安装需要 pip 和 npm 可访问依赖源。请保留仓库里的 `examples/cerberus/reference/s11/cerberus.{json,atlas,png}`。
2. 在仓库根目录双击 [install.bat](../install.bat)。它会创建或复用 `.venv`，安装 Python 依赖，按 lockfile 安装前端依赖并执行类型检查和生产构建。
3. 双击 [start.bat](../start.bat)。打开 [127.0.0.1:8765](http://127.0.0.1:8765/) 后即可离线使用。日常启动只需要 Python 服务，端口已被本工作台占用时会直接打开页面。运行时保留服务窗口。
4. 启动后如果看到旧界面，请检查浏览器缓存。修改前端源码后在 workbench 目录运行 `npm run build` 并刷新页面。开发时可另开 `npm run dev`，Vite 会将 API 请求代理至上述本机服务。

## M3.1 启动、状态与关闭

| 入口 | 行为 |
|---|---|
| [start.bat](../start.bat) | 启动本项目工作台并打开浏览器。重复启动时直接打开现有服务。 |
| [status.bat](../status.bat) | 显示当前服务地址、PID 或已停止状态。身份不符时报告错误。 |
| [stop.bat](../stop.bat) | 请求本实例退出，等待端口释放。已停止时可重复执行。 |
| [restart.bat](../restart.bat) | 正常停服成功后再启动。若原本已停止则直接启动。 |

关闭浏览器页面只会结束该页面的预览，后台服务继续运行。网页右上角“关闭工作台”需要二次确认，确认后所有标签页都无法继续提交处理任务。建议先导出当前结果。重启后重新打开页面并导入原件。处理任务运行期间服务会拒绝关闭请求，请稍后重试。

本机生产页面使用同源校验，开发服务器下请使用脚本停服。首次从旧版本升级时需先在原服务窗口按 Ctrl+C，重新构建前端并用 start.bat 启动新版。脚本通过 workbench/.workbench.pid 中的项目目录、PID 与随机凭据核对本次启动身份。端口空闲时自动清理残留记录。若端口被未知程序占用或记录不匹配，脚本拒绝关闭，不会强杀进程。请勿共享运行记录。

命令行可用 `start.bat --no-browser` 或 `restart.bat --no-browser` 禁止自动打开页面，`status.bat --no-pause` 和 `stop.bat --no-pause` 可跳过按键等待。

## 预览与处理

- 默认打开 Cerberus S.1.1，停在喷火第 1 秒。拖入文件或用“导入资产”同时选择一个 JSON、一个 Atlas、全部 PNG。浏览器会保留当前原件，刷新页面后回到示例。
- 使用动作列表、播放、重播、循环、速度、时间轴和前后帧按钮。鼠标悬停在事件菱形上查看触发时间，单击定位。底部“动画与事件”可展开查看完整清单。窗口未聚焦输入控件时可以用空格播放、左右方向键步进 1/30 秒。
- 鼠标滚轮缩放，拖动画面同步平移。点击缩放百分比复位。棋盘按钮切换透明棋盘、暗色和浅色。图集视图可按页切换，回到动画视图请点“实际尺寸”或“等大显示”。
- 实际尺寸共用左侧初始画面的取景参数，适合核对 Asset 几何尺寸。等大显示补偿右侧 Asset 缩放，用于比较细节。切换视图不会改动导出文件。
- 调整右侧参数后点“应用参数”。关闭两项处理可查看原件。启用两项时固定先 Resize 再 Pixelate，每次从原件重新计算。滑块不自动提交。仅需降低纹理成本可选 Texture 或 Compact。像素块数字框允许输入超过滑块上限 32 的值。
- 提供轻度、现代、复古像素风和 50% Asset 四种预设。右上角可读取配方、保存当前参数或重置。浏览器仅在本机 localStorage 保存上次成功应用的参数。
- “导出 ZIP”使用右窗当前加载的字节，菜单可选择附带 stats.json、recipe.json。配方字段 resize 和 pixel 表示开关，两者开启时执行顺序固定为 resize → pixel。运行中禁止导出，未应用的修改不进入 ZIP。
- 资源节省按三件套实际总字节数计算，多页时累计所有 PNG。显存为 RGBA8888 基础层估算，不计 mipmap、驱动和运行时额外开销。有效 RGB 只统计区域中 Alpha 大于 0 的颜色。

## 支持范围与限制

Spine 3.8.x JSON、经典 Atlas 和直通 Alpha PNG。使用小写扩展名，纹理文件名与 Atlas 页名完全匹配，平铺在同一目录。拒绝路径成分、绝对路径、Windows 保留名、重复文件、额外纹理和缺失页。多页支持不同文件名。二进制、PMA、九宫格、子目录纹理及其他 Spine 主次版本不在支持范围内。

每次最多 40 MiB，JSON 8 MiB、Atlas 1 MiB、单 PNG 24 MiB，最多 12 页、1024 区域。输入及预计缩放后图集总计不超过 16 × 1024² 像素，单边上限 8192，区域原始面积合计不超过 20 × 1024²，重排输出每页最多 16 × 1024² 像素。缩放 1%～200%，像素块 1～256，色板 2～256 或不限色，Alpha 阈值 1～255。大图处理可能占用较多内存。

服务仅绑定 IPv4 环回地址，检查 Host、Origin 和自定义请求头。请求体使用带 Content-Length 的 multipart。每次请求独立创建临时目录，处理完毕或异常退出处理函数时自动清理。服务不接收本地路径，不提供上传目录静态访问。一次处理一个任务，其他并发提交返回 429。

## 运行时与授权

[渲染模块](src/runtime.ts) 使用 PixiJS 7.4.3 和 [pixi-spine](https://github.com/pixijs-userland/spine) 的 @pixi-spine/base、@pixi-spine/runtime-3.8 4.0.6。版本锁定见 package-lock.json。浏览器本地解析 JSON、Atlas 与纹理，不调用 Cocos。导出的资产 ZIP 不包含运行时。

运行时包声明 SEE SPINE-LICENSE。使用和分发前请核对[上游许可文件](https://github.com/pixijs-userland/spine/blob/master/SPINE-LICENSE)、[Spine Runtimes 许可](https://esotericsoftware.com/spine-runtimes-license)及 [Spine Editor 许可第 2 节](https://esotericsoftware.com/spine-editor-license)。本工具不授予编辑器或第三方资产许可。对外分发包含运行时的构建前，需要确认许可条件，保留适用的许可文本和版权声明。

## 回归

在仓库根目录运行。浏览器验证使用已启动的工作台，需安装 Chrome 或 Edge。

```powershell
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe -m unittest workbench.api_tests
# 独立窗口运行 .\start.bat --no-browser
node workbench/browser-test.mjs
.\.venv\Scripts\python.exe -m workbench.verify
```

浏览器测试使用独立临时浏览器配置，下载及截图落在 build/m3。最后一步使用 CLI 生成独立对照文件并逐字节比较。
