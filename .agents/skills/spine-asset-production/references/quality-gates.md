# 交付前检查

1. **文件** 对最终导出运行 python -m toolkit.check 路径.json 和 python -m toolkit.inspect 路径.json --json。确认版本、引用、全部页、区域、权重、时间轴与事件，复核警告。保留原件并比较变更范围。静态校验未覆盖所有第三方扩展、复杂约束与 linked mesh 语义。
2. **画面** 优先用现有 Workbench（SDK 根 start.bat，见 workbench/README.md）导入 JSON、经典 Atlas 和所有 PNG，锁定相机和节点缩放，同帧检查轮廓、支撑、最大弯曲、接触和退场，再正常速度看连续动作。texture 和 Pixelate 应保持 JSON 字节与世界几何；asset 的空间数据按比例变化。像素化检查引擎 Min/Mag Filter 是否均为 Nearest（选择最近邻时）。
3. **运行** 所有新改动作都要真实播放，抽查关联旧动作。检查循环、完成回调、事件名、时间与整数值、挂载与中断。需 Creator 或回调、IK、世界顶点证据时用下方 viewer。Workbench 同帧预览不能证明目标引擎回调或游戏混合行为。无动画的静态资产仅验实际加载与静姿，记录不适用项。
4. **变形** 检查世界顶点有限、目标可达。IK 端点误差小仍可能滑步，结合节点速度检查支撑期脚掌相对地面的轨迹。翻面时将对应 UV 三角形映回图块，连过滤边界检查可见 Alpha，换纹理后重查。
5. **留证** 保存工具版本、输入与输出、参数、关键帧、播放结果与未验平台。修正后重验受影响动作与最终文件，无法运行时列明阻塞，不能以静态成功代替。

## Creator 3.8.8 Web Desktop

准备本机 Creator、Node 24、Chrome。用同名 JSON 和 Atlas，在 SDK 根运行，替换路径和动作名。生成工程和采集共用 build/Creator、build/playback.json、build/capture，先归档需保留的旧记录。更换资产或配置后重新构建。

```powershell
python -m viewer.project projects/hero/export/v1/hero.json --build
node viewer/capture.mjs play idle
node viewer/capture.mjs sample idle
```

默认全部动作单次播放。循环和指定截图需给 viewer.project 加 --profile 配置文件路径，例如仅当有 idle 时用 `{"loops":["idle"],"shots":{"idle":[0,5]},"fps":30}`，帧从零开始。提供 order 时恰列全部动作，对照时固定 x、y 和 scale。按需设 ikTolerance。play 实时检查，sample 固定步进并截图，省略动作名处理全部。每次重写对应模式记录，及时复制到项目 qa/。查看器切换会重置姿势，游戏内混合和中断需要在实际目标环境另验。
