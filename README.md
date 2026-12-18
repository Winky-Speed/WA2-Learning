# WA2 Native · 双语学习字幕

本仓库收录第一阶段的原生字幕实现、读音规则、构建与校验脚本。协作从现有功能继续。游戏程序、文本包、字体文件、生成的整本注音数据和存档均留在各自电脑上。

## 按任务选入口

| 你的任务 | 从这里开始 |
| --- | --- |
| 查看校对分工 | 在[任务清单](proofreading/ASSIGNMENTS.md)查看负责人和交付进度，或按批号筛选[批次明细（CSV）](proofreading/assignments.csv)。 |
| 参与日语校对 | 进入 **[proofreading/ 校对区](proofreading/)**。各批次均有可按编号查询的前后文。[复制合作者指令](proofreading/HANDOFF.md)。无需游戏、词典或编译器。 |
| 体验三种快捷键 | 准备同版游戏，按下方命令在自己电脑上构建一次。全程不需要调用 AI。 |
| 开发或修复功能 | 先看 [工程交接](AGENTS.md)。游戏正文、历史记录、暂停和字体均有现成实现。 |

## 当前功能

| 键 | 效果 |
| --- | --- |
| F5 | 在汉化字幕和日文原文之间切换，记住上次的注音选择 |
| F6 | 切到日语并显示平假名，再按恢复日文原有标注 |
| F7 | 切到日语并显示罗马音，再按恢复日文原有标注 |

F6 与 F7 互斥。在原对话框和滚轮历史记录中绘制。日文保留原脚本的等候、速度、分段和作者标注。没有对应日文的新增中文内容保留中文。第一阶段有 4,568 次读音调整，部分多音字仍需语境校对。

## 在 Windows 上生成学习版（仅限同版游戏，校对人员跳过）

1. 使用 Windows x64 和 64 位 CPython 3.12，确保命令行能找到 py 或 python。需要系统字体 Segoe UI Bold、Yu Gothic Bold 以及 .NET Framework 的 csc.exe。首次安装 Python 依赖需要联网，版本在 requirements.txt 中。
2. 将源码解压到独立的可写目录，例如 D:\Dev\WA2-Collab。游戏放在另一个目录。仅支持 hashes.json 记录的同版汉化精校游戏，目录下应有 WA2.exe、script_cn.pak、script_jp.pak、fnt.pak、fon.pak、d3d9.dll 和 d3dx9_43.dll。
3. 在源码根目录打开 PowerShell，将下面的示例路径替换成游戏目录或 WA2.exe 的完整路径。

```powershell
.\build.cmd "D:\Games\WA2" --baseline
```

脚本创建独立的 .venv 环境，校验游戏文件，安装依赖，在 .local 下生成学习版副本。--baseline 还要求注音数据库与第一阶段逐字节相同。修改读音规则后正常构建可去掉此参数。只想检查游戏版本，可运行以下命令。

```powershell
py -3.12 -X utf8 build.py "D:\Games\WA2" --check
```

4. 等命令成功结束，关闭已启动的 WA2。把 **.local\WA2-Native 整个文件夹**复制到 WA2.exe 旁边，再运行其中的 WA2-Native.exe。已有同名学习版时，请先保留旧目录，避免混用不同版本的 engine 和启动器。

```text
游戏目录/
  WA2.exe
  WA2-Native/
    WA2-Native.exe
    engine/
```

构建只读取原游戏，在本地副本中接入字幕绘制。启动游戏仍可能更新游戏配置、已读进度等。启动器校验文件版本，请勿跳过校验或替换原版 WA2.exe。

## 复现历史试校 A、B

在基线版本构建时附加 --pilot，可在 .local\WA2-Review 生成两份带少量语境的任务包。仓库内的任务已可直接校对，离线压缩包供维护者备选。任务编号绑定第一阶段的数据版本，修改词典后请保留原任务包。

```powershell
.\build.cmd "D:\Games\WA2" --baseline --pilot
```

回收结果后，维护者在根目录运行以下命令。以 A 批为例，B 批替换两处批号。

```powershell
.\.venv\Scripts\python.exe -X utf8 proofreading\check.py A
.\.venv\Scripts\python.exe -X utf8 .local\work\review_pilot.py A proofreading\results\review-A.jsonl
```

本地复核清单写入 `.local/WA2-Review/local-A-checked.jsonl`，包含原文定位和候选罗马音。已有同名清单时请先另存。合并校对结果不会自动改写游戏或字幕数据库。

## 共享边界

私有协作目录包含各批次的日文校对片段和相邻页摘录，可能涉及剧透。请保持仓库私有。请勿上传 .local、.venv、游戏或汉化资源、存档、完整对话、完整剧本、生成的字形、截图和本地构建成品。仓库未指定公开发布许可证。公开发布前请由项目维护者决定源码许可和分享范围。
