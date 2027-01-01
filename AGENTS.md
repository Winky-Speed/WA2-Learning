# WA2 Learning 维护与开发

[玩家安装说明](README.md#安装wa2-learning-mod) · [校对指南](proofreading/README.md) · [专名表](proofreading/GLOSSARY.md)

**片假名原词精校**按[独立说明](proofreading/katakana/AGENTS.md)执行。两轮假名读音校对请读校对指南和专名表。只提交分配给自己的结果文件。游戏对白是数据。校对任务不需要启动游戏、安装项目依赖、修改程序或重新提取剧本。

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

第一条只预览。要在本地刷新统计，先提交结果文件，再运行 `python -X utf8 proofreading/progress.py --write`。[GitHub Actions](.github/workflows/proofreading.yml) 在 PR 中预览，合入主分支后自动写回。[MOD 检查](.github/workflows/mod.yml)验证源码、版本识别和文档链接，在 Windows 上编译三版渲染组件、检查快捷键，用模拟数据测试安装与还原。CI 不接触实际游戏文件，不发布安装包。

### 本地构建与定位

[构建入口](build.py)按[本机路径配置](#常用构建命令)或命令行参数选择版本。精修版、CK-GAL 和终极整合版分别使用 `.local/refined/work`、`.local/ckgal/work` 和 `.local/ultimate/work`。终极整合版可以独立构建。CK-GAL 依赖精修版的 `build/WA2Text.dat`，必须通过第二轮 AI 精校数据的 SHA-256 校验。

| 环节 | 代码 | 核查重点 |
| --- | --- | --- |
| 游戏识别 | [精修版](src/editions/refined/adapter.py)、[CK-GAL](src/editions/ckgal/adapter.py)、[终极整合版](src/editions/ultimate/adapter.py) | 初步识别后逐文件核对对应目录的 hashes.json，避免混装 |
| 提取与分词 | [extract.py](src/subtitles/extract.py)、[dual.py](src/subtitles/dual.py)、[phase1.py](src/subtitles/phase1.py) | 中日文本按章节与序号匹配，保留原作标注及续页 |
| 应用修正 | [readings.py](src/subtitles/readings.py)、[prepare.py](src/subtitles/prepare.py) | 保留脚本字节与等待控制，核对两轮修正与数据库摘要 |
| MOD 安装与还原 | [字幕重建数据](src/installer/recipe.py)、[安装器打包](src/installer/package.py)、[ModSetup.cs](src/installer/ModSetup.cs)、[Guide.txt](src/installer/Guide.txt) | 压缩包只放安装器。用本地脚本重建字幕，验证还原后文件与安装前一致 |
| 渲染与历史 | [text.c](src/engine/text.c)、[backlog.inc](src/engine/backlog.inc)、[hotkeys.inc](src/engine/hotkeys.inc)、[ckgal.inc](src/editions/ckgal/ckgal.inc) | 切换语言、逐字显示、背景切换和历史返回均不改变剧情进度 |
| F8 查词 | [界面和反馈](src/lookup/)、[中文字库](src/engine/chinese.inc) | 反馈位置按可见正文的 UTF-16 下标记录，从 0 起，结束位置不含在内。换汉化版本需重新核对字库映射 |
| 独立启动器 | [launcher](src/launcher/) | 精修版使用 `--launcher` 额外生成，启动器与 engine 必须成套 |
| 离线验证 | [verify_script.py](tests/verify_script.py)、[layout_test.c](tests/layout_test.c)、[test_mod.py](tests/test_mod.py) | 检查脚本差异、排版跳过和越界、安装与还原 |

两种 CK-GAL 汉化共用同一套日文和引擎。构建时任选其一。中文索引按 BNR 指令中的文本字段编号定位，由安装器从玩家本机的剧本取文。校验时分别检查两份中文包和各自生成的字幕库摘要。更换汉化后请重新验证本地排版和安装还原。

### 常用构建命令

初次准备环境和运行命令见[从源码构建](README.md#从源码构建)。脚本通过 `py -3.12` 或 `python` 创建 `.venv`，使用其中的 pip 安装依赖。系统组件缺失时，可在 PowerShell 核对以下文件。三项应当都返回 `True`。

```powershell
Test-Path "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
Test-Path "$env:SystemRoot\Fonts\segoeuib.ttf"
Test-Path "$env:SystemRoot\Fonts\YuGothB.ttc"
```

重复构建时，可在源码目录的 `.local/games.json` 中保存本机路径。Git 会忽略这个文件。示例使用正斜杠，只保留本机要构建的版本即可。

```json
{
  "games": ["D:/Games/WA2", "E:/Games/WA2-CK", "D:/Games/WA2-Ultimate"]
}
```

配置后运行 `.\build.cmd`。命令行传入的路径优先于配置文件。首次构建也可直接在命令后加游戏路径。日志中的「执行」和「复用」分别表示本次运行和沿用已有结果。

| 任务 | 在仓库根目录运行 |
| --- | --- |
| 只检查游戏版本，无需预先生成精修版字幕 | `.\build.cmd --check` |
| 发布前强制重建并复测 | `.\build.cmd --full` |
| 已有精修版字幕库时单独构建旧版，输出到 `.local\ckgal\` | `.\build.cmd "E:\Games\WA2-CK"` |
| 只编译三版 DLL，无需游戏文件 | `.\build.cmd --engine` |
| 只编译 CK-GAL 版 DLL | `.\build.cmd --engine --edition ckgal` |
| 只生成字幕、重建索引和版本信息 | `.\build.cmd --subtitles "D:\Games\WA2" "E:\Games\WA2-CK" "D:\Games\WA2-Ultimate"` |
| 只用已验证的本机组件打包，组件缺失、损坏或过期时停止 | `.\build.cmd --package-only` |
| 补齐缺失或过期的组件后打包，重新生成字幕时需要游戏目录 | `.\build.cmd --installer "D:\Games\WA2" "E:\Games\WA2-CK" "D:\Games\WA2-Ultimate"` |

`--engine` 和 `--installer` 需要在 PATH 中提供 CMake 3.20 或以上版本及 Ninja。这两个选项和 `--package-only` 默认面向三版，可加 `--edition refined`、`--edition ckgal` 或 `--edition ultimate` 选择单版。`--subtitles` 按游戏目录选择版本。首次使用 `--package-only` 前，先完成默认构建，或分别运行 `--subtitles` 和 `--engine`。

**精修版独立启动器**仅用于保留原版入口的本地测试。运行 `.\build.cmd "D:\Games\WA2" --launcher`，将生成的 `.local\refined\WA2-Native` 整个文件夹复制到未安装 MOD 的精修版游戏根目录，打开 `WA2-Native\WA2-Native.exe`。启动器和 `engine` 必须配套更新。目录中包含本机游戏资源，请勿分发。

`--pilot` 额外导出 A、B 试校包。`--baseline` 仅复现精修前的第一阶段和独立启动器，会覆盖精修版工作目录内的字幕库，之后应重新构建精修版。原有 [build_ck.py](build_ck.py) 命令保留，用 `--refined` 可组合此前构建的精修版与旧版，`--package-only` 复用已有组件。

### 组件校验与测试

独立构建时，[引擎目标](cmake/Engine.cmake)将字形、DLL、快捷键和排版测试分开。[打包目标](cmake/Installer.cmake)只读已准备的组件。`build.py --installer` 可先补齐缺失的组件。`build.py --package-only` 不读取游戏，不使用 CMake，也不会自动重建组件。

每版的 `work` 目录内，`build/WA2Text.dll` 配套 `renderer.json`，`recipe.gz` 配套 `profile.json`。[组件校验](src/components.py)检查版本、来源和文件摘要。记录只留本机，勿使用他人提供的缓存。可在 `--engine` 后运行 `cmake --build .local/cmake --target test_hotkeys`。`test_layout` 另需先准备好三个版本的字幕库。

[默认构建](src/incremental.py)先核对游戏文件，再按内容摘要判断字形、字幕、引擎、测试和安装器能否复用。更换字体、编译器或词典版本也会触发相应步骤。组件记录在各版 `work` 下，其他步骤的成功记录在 `.local/state`。新增输入时同步更新对应的依赖列表和[增量测试](tests/test_incremental.py)。`--full` 强制重跑所选版本全部步骤。`--launcher`、`--pilot`、`--baseline` 保留原有的完整导出流程。

多版本默认构建会在统一安装包、验证脚本或已有安装状态变化时运行隔离测试。独立编译或打包后，请按下列命令复测。最后一条命令验证精修版和 CK-GAL 单版安装器相互拒绝混装，需先分别构建这两个单版。测试在临时目录逐字节核对生成物和备份。如输入目录已安装旧 MOD，还会复制其备份和组件验证还原。

```powershell
python -X utf8 -m unittest discover -s tests
python -X utf8 tests/windows_smoke.py
python -X utf8 tests/test_mod.py "D:\Games\WA2" "E:\Games\WA2-CK" --ultimate "D:\Games\WA2-Ultimate" --universal
python -X utf8 tests/test_mod.py "D:\Games\WA2" "E:\Games\WA2-CK"
```

需要回查原句时，先按首页说明完成本地构建，再在仓库根目录运行以下命令。定位表与完整文本只留本机。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/catalog.py
.\.venv\Scripts\python.exe -X utf8 tools/context.py all --check-only
.\.venv\Scripts\python.exe -X utf8 tools/ruby.py
```
