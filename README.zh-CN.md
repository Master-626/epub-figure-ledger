# EPUB Figure Ledger · 再版插图审阅台

[English](README.md) · [体验真实示例](https://master-626.github.io/epub-figure-ledger/demo.html) · [下载离线版](https://github.com/Master-626/epub-figure-ledger/releases/tag/v1.0.0) · [操作实录](https://master-626.github.io/epub-figure-ledger/#watch)

![含实际审阅界面的产品封面](docs/media/cover.png)

一本书再版时，**图片没变，不等于图在这一页的作用没变**。本工具给出版编辑逐处对照两版 EPUB 的插图、图注、语言、周边语境和描述引用。可以记录哪些判断仍然适用，哪些要重审；无法唯一配对的候选保留给人，不按章节顺序硬配。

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

```sh
python -m unittest discover -s tests -v
python tools/replay_release.py
python tools/build_release.py new-edition
```

[MIT 许可](LICENSE)。开发和原创样例设计使用了 AI 辅助；图像、图书与录屏均为本项目自制，不含第三方书稿或私人材料。

