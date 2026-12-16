# M4 · Spine 资产生产 Skill 验收

2026-12-16 · Windows · 项目级 [spine-asset-production](.agents/skills/spine-asset-production/SKILL.md)

## 交付和来源

[README](README.md) 提供显式调用和可选的用户级安装方法。[项目记录模板](.agents/skills/spine-asset-production/assets/brief.md) 用于恢复阶段状态。入口覆盖五种模式，六份参考分别处理绘图、绑定、动作、特效、工具与验收。保留默认自动发现，普通游戏代码与非 Spine 美术排除在适用范围外。

- 从 [创作记录](CREATIVE_NOTES.md)、[架构](ARCHITECTURE.md)、README 和 [路线图](ROADMAP.md) 提取流程，结合本地 examples/cerberus 下的 art.py、rig.py、increment.py 和 __main__.py 核对案例做法。通用规则不绑定该角色的体型、骨名或配色。
- 对照 [M0～M1](M0_M1_REPORT.md)、[M2.1～2.2](M2_1_M2_2_REPORT.md)、[M2.3](M2_3_REPORT.md) 与 [M3](M3_REPORT.md) 的已有记录，逐项核对 core、toolkit、viewer 源码。历史 Creator 回归未计作本轮实测。
- 当前 Git 只跟踪 examples 下 S.1.1 的 JSON、Atlas 和 PNG。示例生成源码、旧版样本和专属 profile 可能不随克隆提供。Skill 的执行路径不依赖它们、原实验目录或旧会话。

## 格式、发现与调用

使用内置 skill-creator 的 init_skill.py 生成项目结构和 UI 元数据，quick_validate.py 返回 `Skill is valid!`。本机 Codex CLI 0.178.0-alpha.5 的 app-server 在仓库根强制刷新 skills/list，返回同名技能，scope 为 repo，enabled 为 true，无加载错误。验证了 Skill 内相对链接和本机入口。用户级安装仅提供说明，未修改用户环境。

### 独立会话与路由

两名独立代理的初始列表都包含本技能，但直接读取文件时沙箱初始化失败，后续只读请求已中止。改用两个新的只读、临时 Codex CLI 会话，以本机回环 Responses 测试端点检查请求中是否包含完整入口正文。显式输入 `$spine-asset-production PROCESS inspect sample` 时包含完整 SKILL.md，普通游戏按钮防抖请求不包含正文。两次退出码均为 0。该测试只验证加载，不以模拟响应判断模型决策。

另用无历史上下文的代理做行为抽查。显式提供技能名与入口路由摘录后，原创纸鹤选择 CREATE 并指出需澄清 120 px 的尺寸基准，已有角色增加点头选择 ANIMATE 并冻结旧数据，纹理减半选择 PROCESS 并保留显示大小。仅凭初始技能列表进行的独立负例检查中，播放按钮防抖和普通商店图标都未选择本技能。抽查不能保证任意提示都正确路由。当前会话读取完整入口与 SDK 指南后实际执行了 PROCESS。

检查了 Skill 内部、M4 报告、路线图和 README 开头至 M4 的 43 处本地链接及 15 个工具和依赖路径，均存在。README 的旧章节不在链接检查范围内。

## 工具复用实测

使用 [SDK 指南](.agents/skills/spine-asset-production/references/sdk-guide.md) 中的参数，输出位置换为系统临时目录。从受版本控制的 S.1.1 成品直接读取，无重绘或示例重建。

| 操作 | 纹理尺寸 | 结果 |
|---|---|---|
| Inspector 与 check | 2048 × 1600 | 62 骨、44 Slot、14 加权网格、4 IK、9 动作、25 区域 |
| Resize texture 0.5 | 1024 × 800 | JSON 字节不变 |
| Resize asset 0.5 | 1024 × 800 | 喷吐 1 秒处运行时包围盒宽高均减半 |
| Pixelate compact，4 px、32 色 | 509 × 388 | JSON 字节不变，无转换警告 |

三组输出均通过 toolkit.check 和 viewer.project.playback_config，源三件套 SHA-256 前后一致。另用临时 8 × 8 纯色图块、单骨和旋转轨道执行打包示例、写出和重读校验。

通过 core/browser.mjs 在无头浏览器中调用现有 workbench/src/runtime.ts 的 load38 和 Stage。每组以 1/30 秒步长推进九个动作，均收到九次完成回调、七次动作事件。另定位 attack_breath 到 1 秒截图，定位产生的两次事件不计入前述统计。检查三张同帧图，喷流与头部衔接，texture 与 compact 包围盒同宽约 1276.91，asset 约 638.46。临时证据不加入仓库。本轮未重新构建 Creator、核验其事件参数或验收完整角色美术。

## 经验缺口与 M5

- 外部拆分图的原点、密度和遮挡关系仍需按角色确认。尚无通用自动对齐、跨角色动作语义映射或多皮肤复杂约束的充分样本。
- 单页追加要求调用者指定空位。多页追加、旧骨重排后的权重重映射和特殊继承求解不在该流程的已验范围。滑步需结合游戏节点速度，中断和混合需在目标环境确认。
- M5 在独立会话制作新角色，再记录实际耗时、可观测额度、修正轮次和美术品质。本阶段未测量节省比例，未改动 SDK、Workbench 或示例。
