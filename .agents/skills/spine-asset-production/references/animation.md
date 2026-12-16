# 增量编辑与动作编排

## ANIMATE 起点

1. 检查原始 JSON、Atlas 和各 PNG，先按 [SDK 命令](sdk-guide.md) 运行 toolkit.inspect 和 toolkit.check。保存输入版本与文件哈希，输出到新目录。用 core.spine.load 读原件，保留未编辑对象用于比较。找出目标骨的父链、局部轴、绑定姿势、约束、皮肤、挂点、旧动作及事件默认值。语义不明时先看静姿与相关动作。
2. 明确新增名或获准优化的动作及轨道。新增遇重名先解决冲突，优化仅合并目标键。纯动作编辑原样复制 Atlas 和页纹理。确需新增视觉层才读[特效](effects.md)。不重新采样无关动作，不对整个旧文档调用 spine.clean。
3. 写出前用 core.validation.validate(data, atlas_path)；用 core.spine.save(path,data) 写到新目录。重读核对旧骨与 Slot 数组前缀、IK、各皮肤原附件、旧事件默认值、未知字段及无关动作语义相等。优化时逐项解释目标差异，检查其他轨道。JSON 排版可能变化。再做[运行时与资源验收](quality-gates.md)。

## CREATE 和 ANIMATE 共用

先列准备、释放、接触、持续与恢复时间，连击从各接触帧倒推。先定重心、支撑和主剪影，再给末端与柔性部件相位差、惯性和回收。重复结构按角色意图错峰。检查循环接缝速度与单次动作结束姿势，死亡等停留动作按需求保留末姿。

从 core 导入 animation as a。以下按需选择。

- 新动作使用 clip = a.add(data,name,a.sample(pose,frames,fps=30,loop=False))。pose(t) 的 t 为秒，返回每帧相同骨名集合到 (dx,dy,角度增量,sx,sy) 的映射，缩放中性值为 1。包含两端，loop=True 用首姿替换末姿，播放端循环需另设。自动裁点会略去全中性通道，核对实际时长及接触帧。
- 局部修改取 clip = data["animations"][name]。例如 a.put_key(clip,("bones",bone,"rotate"),a.key(0.25,angle=12))。同时间合并字段保留原曲线；显式改线性对返回键调用 a.set_curve(frame,"linear")。出段也可设 "stepped" 或四元贝塞尔。
- 新事件先 data.setdefault("events",{}).setdefault(event_name,{})，再 a.event(clip,t,event_name,int=segment)。同时间可有多个事件，避免重复插入。复用事件名时按动作与段号区分，按可见接触帧校对。不要依赖被中断动作尚未发出的结束事件。
