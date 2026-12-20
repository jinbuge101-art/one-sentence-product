# 灵感来源与许可记录

依据项目提供的 2026-12-20 同类调研整理。表中的许可是该次调研的记录，未独立核对各项目当前版本。本轮只借鉴方法，脚本、模板、样例均在本项目编写，未引入上游实现、提示词、素材或运行依赖。

| 灵感来源 | 借鉴的做法 | 调研中的许可记录与处理 |
|---|---|---|
| [deepfolio](https://github.com/AnotiaWang/deepfolio) | 区分全文摘录与摘要线索，逐字回查本地原文 | 未见明确许可。只取思路，不复制代码、文本或界面 |
| [ouroboros](https://github.com/Q00/ouroboros) | 制作前确定可检查的验收规格 | MIT，仅借鉴流程 |
| [promptfoo](https://github.com/promptfoo/promptfoo) | 将验收标准拆成断言，并用单点错误做回归测试 | MIT，仅借鉴方法 |
| [SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) | 固定输入和口径，比较改前与改后的表现 | Apache-2.0，仅借鉴评测思路 |
| [Agent Skills 示例](https://github.com/anthropics/skills) | 以 `SKILL.md` 为入口，按需读取参考资料、调用脚本 | 仅采用入口格式，未使用示例内容，不假定全库统一授权 |

调研中另列的 [FishAgent](https://github.com/chemmhi/FishAgent) 标为 AGPL-3.0，[xianyu-auto-listing](https://github.com/achun1107/xianyu-auto-listing) 未见明确许可。两者均未用于实现。本项目不接管平台登录、自动发布或订单操作。

本仓库自身许可见 [LICENSE](../LICENSE)。公开可读不代表已获复用授权。若将来要引入第三方文件，应核对具体版本、文件许可、版权声明和再分发条件，尤其是 AGPL 的网络使用相关条款。许可不明时先取得授权。报告原文、图片、译文与平台素材的使用权限需另行核实。
