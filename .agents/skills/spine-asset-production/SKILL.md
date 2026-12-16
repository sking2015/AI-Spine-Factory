---
name: spine-asset-production
description: 用 AI-Spine-Factory 制作原创 Spine 3.8.x 角色资产、绑定拆分美术、增改动画与特效、修复、检查、缩放或像素化 Spine 资源。仅处理资产本身，普通游戏代码、播放逻辑和非 Spine 美术不适用。
---

# Spine 资产生产

先确定交付物与已完成阶段。优先采用用户指定的 SDK 根，否则检查当前项目或上级是否有 `core/spine.py`、`toolkit/inspect.py`、`viewer/project.py`，找不到再用约定环境变量 `AI_SPINE_FACTORY_ROOT` 定位完整源码。找不到时说明缺失路径，先做独立的设计或诊断。命令在 SDK 根运行，外部项目用绝对输入输出路径。以下链接相对本 Skill。

## 按需求选择

- **CREATE** 从描述或参考图制作原创角色，按下表从首个缺失阶段继续。
- **ANIMATE** 已有骨架加动作、优化时间轴或配套特效，先按[增量流程](references/animation.md)冻结输入，仅编辑目标；有新增视觉层再读[特效](references/effects.md)。不重建旧角色。
- **RIG** 已有拆分图无可用绑定，按[绑定](references/rigging.md)核对轴心与图层，从绑定到动画和验收。外部部件接入为初步流程。
- **REPAIR** 先在原件复现，检查引用和问题帧，区分纹理、绑定、时间轴或运行时配置。只对副本做最小修复，复查问题帧与相邻正常动作。仅播放代码问题退出本流程。
- **PROCESS** 统计或确定性转换直接用 [SDK 与命令](references/sdk-guide.md) 的 Inspector、Resize、Pixelate。只读统计返回报告即可，转换后验收。

## CREATE 阶段

| 阶段 | 输入 → 产物 | 通过条件 |
|---|---|---|
| Asset Brief | 需求和可选参考 → [项目记录](assets/brief.md) | 类型、造型、朝向、显示尺寸、动作和引擎版本明确，标出假设 |
| Art Design | brief → [部件与局部矩形](references/art-design.md) | 缩略剪影可读，材质一致，关节有覆盖 |
| Rigging | 部件和轴心 → [骨架、附件、必要的加权网格及 IK](references/rigging.md) | 层级、权重、极限姿势和目标可达性通过 |
| Animation | 绑定与动作表 → [关键姿势、时间轴、事件和二级运动](references/animation.md) | 接触同步，循环或恢复合理 |
| Post Processing | 部件与动作 → [打包三件套及可选转换](references/sdk-guide.md) | 引用完整，显示尺寸、纹理密度符合目标 |
| Visual QA | 最终资源 → [运行时记录](references/quality-gates.md) | 关键帧和连续播放均通过 |
| Delivery | 验收版本 → JSON、Atlas、全部 PNG、源码、配置和证据 | 能从保存的输入和命令复现，明确未验项 |

## 共用约束

- 新项目建议 `projects/<asset-name>/`，原件只读，输出用新目录，禁止默认覆盖。角色专属代码留在项目内，不改 Core 或 Cerberus 基准。优先复用 [Core 与工具链](references/sdk-guide.md)，不重写底层功能；确有缺口再说明最小扩展。
- 只读当前步骤所需资料，不默认读历史报告、重跑 Cerberus 或无关测试。各阶段记下产物、参数、通过项和下一步，预算紧时先保存，恢复时仅重做受影响部分。
- 先看代表动作与关键姿势，默认最多两轮自主视觉修正。所有产出资产按[验收要求](references/quality-gates.md)做完整性与适用的真实运行时验证。超限或环境受阻保留版本，列明未通过项，不宣称验收完成。
