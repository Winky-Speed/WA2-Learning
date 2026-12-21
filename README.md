# WA2 Native · 双语学习字幕

在原对话框和滚轮历史记录中切换中文、日文与注音。**参与第二轮请看[校对指南](proofreading/round2/README.md)和[批次表](proofreading/round2/assignments.csv)**，无需安装游戏或编译。开发者可查阅[工程入口与验收要求](AGENTS.md)。

<!-- wa2-progress:start -->
## 注音校对进度

| 轮次 | 已完成任务 | 批次 | 覆盖率 |
|---|---:|---:|---:|
| [第一轮](proofreading/round1/assignments.csv) | 115,751 / 115,751 | 1,159 / 1,159 | 100.00% |
| [第二轮](proofreading/round2/) | 0 / 115,751 | 0 / 1,159 | 0.00% |

两轮对照共 0 条，一致 0 条，分歧 0 条，任一轮存疑 0 条。 [第二轮批次表](proofreading/round2/assignments.csv)

### 第一轮正式收录

`██████████████████░░` **91.41%** · 105,806 / 115,751 条 · 另有 9,945 条仅归档

| 初审归属 | 已收录 | 保留 | 建议改音 | 存疑 |
|---|---:|---:|---:|---:|
| DeepSeek V4.1 Flash 1214 | 80,755 | 78,907 | 1,660 | 188 |
| GPT-6.3 Astra | 1,251 | 1,206 | 26 | 19 |
| zhangrui1214（Codex） | 23,800 | 23,109 | 432 | 259 |
| **合计** | **105,806** | **103,222** | **2,118** | **466** |

第一轮覆盖率包括 K 类初审归档，正式收录表仅计入 [round1/results](proofreading/round1/results/)。两轮按同一任务编号比对，任一轮存疑时不再计入一致或分歧。分组示例不代表全部位置，建议不会自动写入游戏。
<!-- wa2-progress:end -->

## 快捷键

| 键 | 效果 |
| --- | --- |
| F5 | 在汉化字幕和日文原文之间切换，记住上次的注音选择 |
| F6 | 切到日语并显示平假名，再按恢复日文原有标注 |
| F7 | 切到日语并显示罗马音，再按恢复日文原有标注 |

F6 与 F7 互斥。日文保留原脚本的等候、速度、分段和作者标注。没有对应日文的新增中文内容保留中文。校对建议经维护者核对后才会进入字幕，合并校对文件不会自动改变游戏。

## 在 Windows 上生成学习版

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

## 共享边界

私有协作目录包含各批次的日文校对片段和相邻页摘录，可能涉及剧透。请保持仓库私有。请勿上传 .local、.venv、游戏或汉化资源、存档、完整对话、完整剧本、生成的字形、截图和本地构建成品。仓库未指定公开发布许可证。公开发布前请由项目维护者决定源码许可和分享范围。
