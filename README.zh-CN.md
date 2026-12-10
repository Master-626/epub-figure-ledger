# EPUB Figure Ledger · 再版插图审阅台

[English](README.md) · [体验真实示例](https://master-626.github.io/epub-figure-ledger/demo.html) · [下载离线版](https://github.com/Master-626/epub-figure-ledger/releases/tag/v1.0.0) · [操作实录](https://master-626.github.io/epub-figure-ledger/#watch)

![含实际审阅界面的产品封面](docs/media/cover.png)

一本书再版时，**图片没变，不等于图在这一页的作用没变**。本工具给出版编辑逐处对照两版 EPUB 的插图、图注、语言、周边语境和描述引用。可以记录哪些判断仍然适用，哪些要重审；无法唯一配对的候选保留给人，不按章节顺序硬配。

运行时只需要 Python 3.10+ 标准库，无须安装第三方包或启动服务器。从源码目录可直接运行：

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --out my-review
```

每次运行须选择新的输出目录，已有目录不会被覆盖。打开生成的 `index.html` 审阅；同目录的 `ledger.json` 保存完整证据与汇总。

### 从两本可阅读的书开始

下载并解压离线包，双击 **docs/demo.html** 就能看到真实结果。想从输入重做一次，用 Python 3.10 或更新版本执行：

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --out my-review
```

打开 **my-review/index.html**，从有变化的图切入。先看左右两版的图及所在段落，再核对替代文本、装饰用途与长描述。即使同一资源在一本书里重复出现，也要分开判断。输入文件不会被修改。源码检出后将命令开头换为 `python -m figure_ledger` 即可。

### 签核、交接、恢复

1. 在实际出现位置上给出接受、要求修改或暂缓判断，并说明理由。工具不会因图片相同就生成描述或认可语义。
2. 关闭浏览器前导出决策文件。交接件与输入版本绑定；原书、局部预览、摘录和编辑笔记都可能敏感，不是脱敏包。
3. 在另一台离线机器上，用同一对 EPUB 重放。若初次比较使用了旧版审阅记录，重放时也须提供同一份旧记录。将下例中的 `decisions.json` 替换为导出文件名：

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --decisions decisions.json --out replay
```

若版本不符，保留原件，重新比较正确的一对输入，不要改写哈希强行套用旧结论。工具只交付审阅结果，不生成“修好”的 EPUB。

### 不是把已有 alt 当成已签核

运行 `python epub-figure-ledger.pyz prior-template examples/before.epub --out baseline.json` 会生成**未审阅**的基线模板，只填入编辑实际做过的判断。也可在比较命令中加 `--prior examples/prior-reviews.json`，查看示例旧记录：未变的基准尺插图和已经换图的浮标，其旧记录不应得到同样的处置。

### 适合什么任务

[ABE Lab](https://www.abelab.eu/outcomes/guidelines_tools/) 记录了回溯出版物时替代文本修复与人工判断的需要；成熟的 [Ace/SMART](https://smart.daisy.org/user-guide/auto.html) 已能支持单版自动与人工检查。本项目不再做一套通用检查器：它回答的是**两个版次之间，哪一次图像出现还能沿用哪条旧记录**。不自动编造图意，不做合规认证。

包内有两份原创仪器图册、可复建源码、只读引擎、独立 CLI、离线校样台及实录。[样本与独立 EPUB 检查](docs/fixtures.md) · [架构与范围](docs/architecture.md) · [远端验证](https://github.com/Master-626/epub-figure-ledger/actions/workflows/release.yml)

### 脚本读取汇总

新增 `--summary-json` 选项会在报告成功写入后，向标准输出写出一个按键排序的 JSON 对象，内容与 `ledger.json` 的 `summary` 完全一致：

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --out counted-review --summary-json > summary.json
```

该选项也可与 `--prior`、`--decisions` 一起使用，仍生成正常的 `index.html` 和 `ledger.json`。不加选项时保留原来的完成提示；输入或文件系统出错时返回状态码 `2`，错误写入 stderr，不输出成功汇总。

### 开发与验证

离线测试兼容 `unittest` 与 pytest。在包含所有原始素材的完整检出目录中运行：

```sh
python -m unittest discover -s tests -v
python tools/build_demo.py --check
python tools/replay_release.py
python tools/build_release.py new-edition
```

独立的 [Python 检查工作流](https://github.com/Master-626/epub-figure-ledger/actions/workflows/ci.yml) 在 push 和 pull request 时，使用 Ubuntu、Python 3.11/3.13 执行 Ruff 和 pytest。开发检查工具仅在 CI 中安装，不加入应用运行时依赖；本地可在独立开发环境安装相同版本后复现：

```sh
python -m pip install ruff==0.14.7 pytest==8.4.2
python -m ruff check .
python -m pytest
```

未安装 Playwright 或缺少其默认 Chromium 时，可选浏览器测试会跳过；设置 `ATLAS_REQUIRE_BROWSER=1` 或 `LANE_REQUIRE_BROWSER=1` 后则必须成功运行。显式指定 `ATLAS_BROWSER_EXE` 出错或浏览器发生其他启动错误时仍会失败。原有发布工作流的 Windows/Linux 离线检查、必需浏览器检查和 EPUBCheck 验证保持不变。

样例复建需要 `examples/art/`，发布重放还需要 `docs/media/` 中的原始素材；删去图片的源码导出包无法独立完成这些检查。请保留 `RELEASE-FILES.txt` 列出的全部文件。

[MIT 许可](LICENSE)。开发和原创样例设计使用了 AI 辅助；图像、图书与录屏均为本项目自制，不含第三方书稿或私人材料。

