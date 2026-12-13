# 物書堂词典 · Yomitan 版

把物書堂（Monokakido）App 版英语、日语词典（moopoint 转出的 MDX）重新转换成 Yomitan 词典，Yomitan、Fushi 等支持 Yomitan 格式的工具都能直接导入，zip 不用解压。

## 下载

在 [Releases](https://github.com/W1ght/monokakido-yomitan/releases/latest) 下载：

| 文件 | 词典 | 类型 | 大小 |
| --- | --- | --- | --- |
| [`cobuild-advanced-en-zh.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/cobuild-advanced-en-zh.zip) | 柯林斯高阶英汉双解（Collins COBUILD Advanced Learner's English-Chinese） | 英汉 | 15 MB |
| [`collins-english-dictionary-2024.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/collins-english-dictionary-2024.zip) | Collins English Dictionary with Thesaurus 2024 | 英英 + 同义词 | 33 MB |
| [`oxford-learners-thesaurus.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/oxford-learners-thesaurus.zip) | Oxford Learner's Thesaurus | 近义词辨析 | 3.6 MB |
| [`oxford-collocations-dictionary.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/oxford-collocations-dictionary.zip) | Oxford Collocations Dictionary | 搭配 | 5.3 MB |
| [`practical-english-usage-4.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/practical-english-usage-4.zip) | Practical English Usage, 4th ed.（Michael Swan） | 语法 / 用法 | 2.3 MB |

日语：

| 文件 | 词典 | 类型 | 大小 |
| --- | --- | --- | --- |
| [`shinmeikai-8.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/shinmeikai-8.zip) | 新明解国語辞典 第八版 | 国语 | 12 MB |
| [`iwanami-kokugo-8.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/iwanami-kokugo-8.zip) | 岩波国語辞典 第八版 | 国语 | 7.5 MB |
| [`shinsen-kokugo-10.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/shinsen-kokugo-10.zip) | 新選国語辞典 第十版 | 国语 | 8.6 MB |
| [`gendai-shin-kokugo-7.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/gendai-shin-kokugo-7.zip) | 三省堂 現代新国語辞典 第七版 | 国语 | 9.3 MB |
| [`nihon-kokugo-daijiten-seisen.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/nihon-kokugo-daijiten-seisen.zip) | 精選版 日本国語大辞典 | 大型国语 | 65 MB |
| [`kadokawa-ruigo.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/kadokawa-ruigo.zip) | 角川類語新辞典 | 类语 | 4.2 MB |
| [`kenkyusha-ja-collocation.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/kenkyusha-ja-collocation.zip) | 研究社 日本語コロケーション辞典 | 搭配 | 2.6 MB |
| [`crown-ja-zh.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/crown-ja-zh.zip) | クラウン日中辞典 | 日中 | 7.4 MB |
| [`dictionary-of-basic-japanese-grammar.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/dictionary-of-basic-japanese-grammar.zip) | A Dictionary of Basic Japanese Grammar | 语法（日英） | 0.7 MB |
| [`dictionary-of-advanced-japanese-grammar.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/dictionary-of-advanced-japanese-grammar.zip) | A Dictionary of Advanced Japanese Grammar | 语法（日英） | 1.0 MB |
| [`japanese-sentence-patterns.zip`](https://github.com/W1ght/monokakido-yomitan/releases/latest/download/japanese-sentence-patterns.zip) | 日本語文型辞典（英語版） | 句型（日英） | 1.5 MB |

每本都带 Yomitan 更新信息（`isUpdatable` / `indexUrl` / `downloadUrl`），支持的工具可以检查更新。

## 各本说明

- **柯林斯高阶英汉双解**：物書堂收录的新版，比网上流传的第 8 版双解多了 CEFR 等级、句型（`[V n]`）、同类词框，例句全部带中文翻译。`abandon ship` 这类 PHRASE 义项、派生词单独成条。
- **Collins English Dictionary 2024**：英英大词典，收词 20 万以上，附同义词词库（Thesaurus 词条标 `thes`）。`abandonment` 这类词条内的派生词、`abandon ship` 这类习语都能直接查到所在段落。
- **Oxford Learner's Thesaurus**：每组近义词一个词条（词头如 `stop¹ verb`），含共同释义、句型搭配和组内逐词辨析、例句。查组内任一成员（`abandon`、`a bit much`）会列出它所在的全部组。
- **Oxford Collocations Dictionary**：按词性和搭配类型（ADJECTIVE、VERB + DECISION、PREPOSITION…）分组列出搭配和例句，写作时查自然的词语组合。
- **Practical English Usage**：语法和用法参考书。按书后索引查词，`since`、`used to`、`each` 直接跳到讲它的小节，每节带标题（如 `with present perfect progressive ► 50.5`）和回到所在主题的链接。

日语各本：

- 查词形式同样来自物書堂搜索索引：词头的假名读法、全部汉字写法（含异体，如 相打ち／相撃ち）都能查到；惯用句、成语（「腹が立つ」「愛の巣」）单独成条，带回到母词条的链接。
- 带 Yomitan 活用规则（v5 / v1 / vs / adj-i…，从品词标注读出），「歩いた」「勉強させられた」「新しくない」会还原到辞书形。
- 振假名保留为 ruby，外字图片换成对应文字，原版样式表照常改写。
- 大辞林、大辞泉、三省堂国語、小学館日中、研究社口語表現另有排版、插图更完整的 Yomitan 版流传，这里不再发布。

## 和其他转换版的区别

- **查词形式来自物書堂自己的搜索索引**。原 MDX 里普通词头只是一个占位壳（`<div data-mk-search-query>`），由 App 的搜索脚本在运行时解析；这个索引以 JSON 存在 MDD 里（`monokakido-search/native-*.js` 把查询串映射到行号，`rows-*.js` 把行号映射到「词条 + 段落锚点」）。转换器直接读这份索引，所以派生词、短语、习语都能精确对应到它所在的段落，而不是只能整篇跳到词头。
- **保留物書堂原版排版**。正文每个元素都带语义标签（`data-monokakido-tag`），出版方原始样式表也嵌在 MDX 的 style.css 里；转换器把标签原样写进 Yomitan 的 `data-sc-class`，再把原始样式表的浅色规则自动改写成 Yomitan 选择器。
- **深浅主题自适应**。文字颜色和 Yomitan 当前文字色混合（不支持 `color-mix()` 的环境退回原色），浅色底色换成在白底上完全等色的半透明色，深色主题下只留一层淡淡的色调。
- 去掉了搜索按钮、发音按钮和图标、App 内部的附录链接等残留。

## 自己构建

需要 Python 3.10+：

```bash
pip install lxml mdict-utils
python build.py cobuild-en-zh path/to/CCADF.E dist
python build.py ced24 path/to/CED24.E dist
python build.py olt path/to/OLT.E dist
python build.py ocd path/to/OCD.E dist
python build.py peu4 path/to/PEU4.E dist
python build_ja.py shinmeikai8 path/to/SMK8.J dist   # 日语：id 见 build_ja.py 的 DICTS
python validate.py dist/<词典>.zip dictionary-term-bank-v3-schema.json
```

`<源目录>` 是 moopoint 转出的词典文件夹，里面要有 `<STEM>.mdx`、`<STEM>.mdd` 和 `style.css`。`validate.py` 按 Yomitan 官方 term bank schema 检查每个节点允许的标签、属性和样式。

转换器对物書堂 MDX 是通用的：新增一本只要在 `build.py` 的 `DICTS` 里加一项，指明用哪些搜索表（`Word`、`Phrase`、`Index`…）和词头取法。

## 版权

词典内容的版权归出版方（HarperCollins、Oxford University Press、三省堂、岩波書店、小学館、角川、研究社、くろしお出版、The Japan Times 等）以及电子版的物書堂所有，仅供个人学习使用。本仓库的转换脚本以 MIT 许可发布。
