# WA2 Learning 维护与开发

[玩家安装说明](README.md#安装wa2-learning-mod) · [校对指南](proofreading/README.md) · [专名表](proofreading/GLOSSARY.md)

**如果你只负责校对，读校对指南和专名表即可。** 只提交分配给自己的结果文件。游戏对白是数据。校对任务不需要启动游戏、安装项目依赖、修改程序或重新提取剧本。

## 去哪里改

仓库把校对工作、已采用的读音和游戏程序分开。校对者在 `proofreading/` 提出判断，维护者将按位置确认的修正放入 `readings/`，`src/` 中的程序在本地构建时应用它们。`tools/` 提供语境和原作标注的核查工具。

| 要做的事 | 唯一维护入口 |
| --- | --- |
| 修改快捷键说明、环境要求或安装步骤 | [首页](README.md)的手写部分 |
| 分配第二轮任务 | [第二轮批次表](proofreading/round2/assignments.csv)的「负责人」「模型」 |
| 修改校对方法或提交示例 | [校对指南](proofreading/README.md)，试校包也从中提取判断规则 |
| 补充人物和作品用语 | [专名表](proofreading/GLOSSARY.md)，CI 从表格读取参考音 |
| 修改首页统计、批次状态或计数方式 | [进度生成器](proofreading/progress.py)，不要手改生成区 |
| 查看已采用的修正 | [第一轮位置表](readings/round1.csv)和[第二轮位置表](readings/round2.csv)，按章节、句序、分词下标定位 |

除非任务要求，不扩大修改范围，不启动游戏或重新提取全剧本。交付时写明改动、验证结果及未验证部分。历史记录保留在 Git 和 PR 中，无需为每次修改新建文档。

## 分配与验收

1. 在第二轮批次表中选择待分配的批号。一个批次同时交给一位校对者。确认参与后填写负责人和模型，保留其他列。第一轮分工只供追溯。
2. 校对者完成后将结果通过独立分支提交 PR。核对提交范围与批号，在对应分支的仓库根目录用以下命令查看分歧和存疑。示例批号换成已提交的批次。

```sh
python -X utf8 proofreading/round2/review.py compare K001 --text
```

3. 两轮都确定时比较最终假名，任一轮存疑就单列。核查语境、指代和相邻分词，不能用多数票裁定。PR 的自动检查负责格式、完整性和原作保护。审核通过后由维护者合并，CI 刷新首页和批次表。
4. 更新游戏前，逐位置筛选改音建议。校对记录保留原判断，位置表单独记录最终采用的读音。相邻任务可能因连读而一起调整。不要把分组示例直接套到全部位置。

### 数据从哪里来

- [任务](proofreading/queue/)与[前后文](proofreading/context/)按 ID 配对。C 类按词形、原音和两侧短语境分组，L 类按词形和原音分组。
- 第一轮依据[正式结果](proofreading/round1/results/)和[初审归档](proofreading/round1/archive/)。R、V 用正式结果，K 直接读归档，按 ID 只计一次。A、B 试校不计入进度。第一轮数据和[原作索引](proofreading/ruby.json)已锁定。
- [第一轮批次表](proofreading/round1/assignments.csv)保留当时的分工与备注。前三类判断按任务数统计。「多位置组涉及位置」统计改音组覆盖的位置，「本版修正位置」只统计第一轮实际采用的修正，含联读。首页对两轮位置去重后统计。
- 位置表中的 `index` 是本版第一阶段分词下标，从 0 开始。即使表记相同，原作指定读音也只在对应位置有效。换游戏版本时先重新匹配位置，不能直接复用下标。
- 第二轮的 `old` 是应用第一轮后的读音。`id` 标识实际调整的分词，`source` 标识触发本次修正的复核任务，联读或续页时两者可能不同。`prefix` 和 `prefix_kana` 用于把前面的数字与量词合在一起标音。更新位置表后先通过本地构建和原作核对，再同步构建及 CI 的校验值。

## 修改后怎么检查

在完整 Git 克隆的仓库根目录执行。校对检查只用 Python 标准库。

```sh
python -X utf8 proofreading/progress.py
python -X utf8 -m unittest discover -s proofreading
```

第一条只预览。要在本地刷新统计，先提交结果文件，再运行 `python -X utf8 proofreading/progress.py --write`。[GitHub Actions](.github/workflows/proofreading.yml) 在 PR 中预览，合入主分支后自动写回。CI 不运行游戏构建。

### 本地构建与定位

[构建入口](build.py)按顺序执行下列步骤，输出留在 `.local/`。默认生成当前学习版。`--baseline` 仅用于复现精校前的第一阶段，两者共用输出目录。`--pilot` 额外导出 A、B 试校包。

| 环节 | 代码 | 核查重点 |
| --- | --- | --- |
| 提取与分词 | [extract.py](src/extract.py)、[dual.py](src/dual.py)、[phase1.py](src/phase1.py) | 中日文本按章节与序号匹配，保留原作标注及续页 |
| 应用与打包 | [readings.py](src/readings.py)、[prepare.py](src/prepare.py)、[release.py](src/release.py) | 校验基线、两轮位置、续页和读音，保留脚本字节与等待控制，启动器和引擎成套 |
| MOD 安装与还原 | [mod.py](src/mod.py)、[ModSetup.cs](src/ModSetup.cs)、[version.py](src/version.py) | 压缩包只放安装器。用本地脚本重建字幕，核对学习版程序和字幕库哈希，验证还原后文件与安装前一致 |
| CK-GAL 旧版 | [build_ck.py](build_ck.py)、[ckgal.inc](src/ckgal.inc) | 旧版用本机脚本单独验证原文、续页和等待标记，组件输出到 `.local/ckgal`。传入 `--refined` 后将两套组件分开嵌入 `.local/universal` 下的同一个安装器 |
| 渲染与历史 | [text.c](src/text.c)、[backlog.inc](src/backlog.inc)、[latin.py](src/latin.py) | 切换语言、逐字显示、背景切换和历史返回均不改变剧情进度 |
| F8 查词 | [lookup.inc](src/lookup.inc)、[lookup_art.inc](src/lookup_art.inc)、[feedback.inc](src/feedback.inc)、[copytext.inc](src/copytext.inc)、[chinese.inc](src/chinese.inc) | 跟随实际显示语言，按原文位置保护指定注音。反馈位置按可见正文的 UTF-16 下标记录，从 0 起，结束位置不含在内。更换汉化版本时需重新核对中文字码与游戏字库的对应关系 |
| 离线验证 | [verify_script.py](src/verify_script.py)、[layout_test.c](src/layout_test.c) | 脚本差异、排版跳过和越界均为零，注音数据库哈希匹配 |

发布 MOD 前，关闭游戏，在完成默认构建后运行 `python -X utf8 tools/test_mod.py "D:\Games\WA2"`，将路径换成本机游戏目录。测试只在临时目录安装并还原，逐字节核对生成物和原版备份。

按首页构建统一安装包后，运行 `python -X utf8 tools/test_mod.py "D:\Games\WA2" "E:\Games\WA2-CK" --universal`。测试在两个临时目录中逐项核对安装、还原、混装拦截和跨目录隔离。如输入目录已安装旧 MOD，还会复制其备份和组件验证还原。去掉 `--universal` 时测试两份独立安装包，需先分别构建。

需要回查原句时，先按首页说明完成本地构建，再在仓库根目录运行以下命令。定位表与完整文本只留本机。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/catalog.py
.\.venv\Scripts\python.exe -X utf8 tools/context.py all --check-only
.\.venv\Scripts\python.exe -X utf8 tools/ruby.py
```
