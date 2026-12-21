# 日语注音校对

**合作者请从[第二轮独立校对](round2/README.md)开始。** [第二轮批次表](round2/assignments.csv)记录分工，[判断规则](PROMPT.md)和[专名表](GLOSSARY.md)两轮共用。

## 维护与比对

- 维护者只需在第二轮批次表填写「负责人」和「模型」。一个批次同时分给一位校对者。未确认参与的批次留空。完成记录按整批计入，实际模型以提交说明为准。
- 在 `proofreading/` 运行 `python -X utf8 round2/review.py compare K001`，按任务 ID 列出分歧或任一轮存疑的原文片段、两轮判断和理由。仅在独立交付后使用。未收录正式结果的 K 类使用原始初审归档，其他批次用第一轮正式结果。
- 两轮都确定时，比较各自最终假名。任一轮存疑则单列，双方都存疑也只计一次。理由措辞不参与读音比较。维护者结合语境、词典和相邻分词判断，不以多数票自动覆盖任何一轮。
- C 类按词形、旧音和两侧短语境分组，L 类只按词形和旧音分组。每条代表一个示例。应用改音前逐处确认姓名、量词、连浊和送假名。需要定位原句时，在仓库根目录完成基线构建后运行 `python -X utf8 tools/catalog.py` 和 `python -X utf8 tools/context.py all --check-only`。完整剧本及定位表留在本地。

## 第一轮记录

[第一轮批次表](assignments.csv)保留原分工和复核范围。[正式结果](results/)与 [DeepSeek 初审归档](deepseek/)按 ID 去重计算覆盖率。R 为优先疑点，V 为其他改音，K 为保留项。K 类仅归档的判断计入第一轮覆盖率。A、B 是试校，不计入正式任务。第一轮的抽查和追补不计作第二轮独立校对。

## 自动更新

[GitHub Actions](../.github/workflows/proofreading.yml) 在 PR 和主分支校验两轮数据、检查第一轮基线变更、预览进度。专名冲突会提示核对指代。格式通过不保证语义正确。合入 main 后自动刷新首页和两轮批次表，保留手工分工。CI 不负责合并 PR 或修改游戏。

在 `proofreading/` 运行 `python -X utf8 progress.py` 可只读预览。补跑可在 GitHub Actions 选择「注音校对」并在 main 手动运行。完整历史的干净工作区也可用 `python -X utf8 progress.py --write` 重新生成统计。
