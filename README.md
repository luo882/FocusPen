# 专注记 FocusPen

一台只用来写字的电子本子。打开之后，屏幕上只有纸和笔；你敲下的每个字，笔尖都会飞到那个位置，一笔一笔地写出来。

- 版本：1.4.2
- 平台：Windows 10 / 11（64 位）
- 离线运行，不登录、不联网、不收集数据
- 开源地址：<https://github.com/luo882/FocusPen>
- 代码许可：MIT；字体为 SIL OFL 1.1；笔顺数据为 ARPHIC Public License（见 `THIRD_PARTY.md`）

## 下载与安装

交付安装包：`专注记_v1.4.2_x64_Setup.exe`

1. 双击安装包，按提示完成安装。默认安装到 `D:\software\tools\FocusPen`，可在安装界面修改。
2. 安装完成后，桌面与开始菜单会有「专注记」快捷方式。
3. 双击 `.pen` 文稿可直接打开。

卸载：开始菜单 → 专注记 → 卸载 专注记。卸载不会删除 `文档\专注记` 里的文稿。

## 功能

### 书架

- **封面网格**：每本一张 3:4 纸笺，显示书名（用它自己的手写字体）、正文前两行、标签、页数与最后修改日期；窗口越宽列数越多，纵向滚动。可随时切换为列表视图。
- **文件夹**：左侧可新建、重命名、删除文件夹（仅空文件夹）；把本子拖到文件夹即可移动，拖到「未分类」即可移出。文件夹是「文档\专注记」里的真实目录。
- **标签**：每本最多 8 个自由标签，显示为朱砂小印；顶部可按标签筛选，多选标签为「同时满足」。
- **搜索与排序**：搜索书名、正文与标签；按最近修改、创建时间、书名或手动顺序排列；置顶的本子始终在前。
- **重命名与删除**：F2 / 右键 / 点击书名改名，文件名与历史版本同步；删除先进入软件内回收站，保留 30 天，可恢复或彻底删除。
- **多选与批量**：Ctrl / Shift 多选后批量移动、编辑标签、删除；支持另存副本。
- **最近 / 导入 / 导出**：左侧「最近」记录最近打开的本子；「更多」菜单可导入 `.pen`、导出整库（保留文件夹结构并生成清单）。
- **键盘**：方向键移动，Enter 打开，N 新建，F2 改名，Del 删除，Ctrl + F 搜索，Ctrl + A 全选。

### 界面

- **界面字号**：设置 →「其他」→「界面字号」，可选标准（100%）、较大（115%）、大（130%）、特大（140%）。只放大按钮、设置、书架等界面文字，不改文稿里的字体与排版。

### 写作

- **连续滚动**：页面纵向排列，滚轮平滑上下滑动；也可切换为「双页对开」或「单页专注」。
- **点击即写**：鼠标点在任意一页的任意位置，光标就落到那里；左侧缩略图点击可快速跳页。
- **框选与剪贴板**：鼠标在纸面上拖出选区（琥珀色底），可 Ctrl + C / X 复制 / 剪切、Backspace / Delete 删除，或直接输入替换；Ctrl + V 粘贴纯文本；Ctrl + A 全选；Esc 取消。Shift + 方向键 / Shift + 单击扩展选区，双击选中整句。
- **查找替换**：Ctrl + F 查找、Ctrl + H 替换。所有匹配淡黄高亮，当前匹配琥珀色；Enter / Shift + Enter 跳转，支持替换当前、全部替换与区分大小写。
- **页面预览栏**：左侧缩略图，显示方式可选「常驻 / 自动（靠边滑出）/ 隐藏」，默认「自动」——鼠标靠左边缘滑出、移开滑回；`Ctrl + B` 仍可强制开关。
- **页面管理**：缩略图上右键（或悬停右上角小 ×）可删除本页；右键菜单还可复制本页、在本页之前 / 之后插入空白页；空页以虚线淡化显示。删除会二次确认并预览该页开头文字，均可撤销。
- **从 1 页开始**：新建只有一张纸，写满自动续页，删减自动收页；`Ctrl + Enter` 可主动分页。
- **页码**：可显示 / 隐藏，位置可选底部居中或右下角，格式可选 `1`、`1 / N`、`第 1 页`。
- **10 款字体**：6 款手写 + 4 款印刷，标题栏「字」按钮随时切换。
- **笔的设置**：倾角 15°–75°、右手 / 左手方向、墨色（墨黑 / 墨蓝 / 朱砂 / 铅笔灰）、笔型（钢笔 / 铅笔）。
- **书写轨迹**：设置 →「笔」→「书写轨迹」，可选经典（逐字显现）、笔顺（按真实笔顺逐笔书写，笔身随笔画方向转动）、关闭（直接落字）；默认经典。笔顺数据覆盖约 9,500 个汉字，缺失字符回退经典。
- **竖排（从右往左）**：每个本子可单独设置「书写方向」为竖排；第一列在最右，列内自上而下，写满向左换列、再换页。`Enter` 换列，`Ctrl+Enter` 换页。英文与数字竖排时保持正立；纸张仍为 A4 竖版。
- **六种纸**：横线本、宣纸、方格纸、空白纸、复古信纸、中国稿纸。
- **自动保存**：0.8 秒防抖 + 关窗保存，原子写入并保留 `.bak`；可选每小时自动历史版本。
- **导出 PDF**：A4、矢量字形、内嵌字体，纸张与页码一并还原。设置 →「页面与视图」可选导出清晰度（600 / 900 / 1200 DPI，默认 900）、导出纸张（干净版 / 保留极淡纤维）、是否保留页面外框线。
- **扩展**：专注模式（当前页不随书写滚动，写完最后一行才切页）、单页专注、打字机模式、夜间纸、环境音（雨声 / 笔尖沙沙声）、校对模式（F2）、左手布局、缩略图大小。
- 写作页没有工具栏、没有字数统计；保留撤销 / 重做、复制 / 剪切 / 粘贴与查找替换。书架的管理操作只在书架出现。

## 字体

手写：霞鹜文楷、马善政毛笔、龙藏、志莽行书、刘建毛草、Caveat（英文手写）。
印刷：思源宋体、思源黑体、站酷小薇、Inter（英文印刷）。

以上均为 SIL OFL 1.1 授权，可随软件分发并嵌入 PDF。生僻字若主字体不覆盖，会自动回退到文楷 / 思源字体。

## 笔顺数据

笔顺轨迹使用 hanzi-writer-data 2.0.1 的 `medians` 中心线数据（约 9,500 字），仅提取笔顺坐标，字形仍由随包字体渲染。该数据采用 ARPHIC Public License；许可全文与修改说明随包位于 `assets/licenses/ARPHICPL.TXT` 与 `assets/licenses/stroke-data-NOTICE.txt`。

## 快捷键

| 操作 | 按键 |
| --- | --- |
| 保存 | Ctrl + S |
| 导出 PDF | Ctrl + E |
| 新建 | Ctrl + N |
| 书架 | Ctrl + O |
| 搜索本子（书架） | Ctrl + F |
| 新建一本（书架） | N |
| 重命名（书架） | F2 |
| 删除（书架，按两次） | Delete |
| 全选（书架） | Ctrl + A |
| 多选（书架） | Ctrl / Shift + 单击 |
| 设置 | Ctrl + , |
| 显示 / 隐藏页面预览 | Ctrl + B |
| 复制 / 剪切 / 粘贴（写作页） | Ctrl + C / X / V |
| 全选（写作页） | Ctrl + A |
| 查找（写作页） | Ctrl + F |
| 替换（写作页） | Ctrl + H |
| 扩展选区 | Shift + 方向键 / Shift + 单击 |
| 选中整句 | 双击 |
| 撤销 / 重做 | Ctrl + Z / Ctrl + Shift + Z |
| 换纸 | Ctrl + Shift + P |
| 切换字号 | Ctrl + Shift + = / - |
| 视图缩放 / 复位 | Ctrl + = / - / 0 |
| 主动分页 | Ctrl + Enter |
| 校对模式 | F2 |
| 全屏 | F11（Esc 退出） |
| 翻页 | PageUp / PageDown |
| 行首 / 行尾 | Home / End（Ctrl + Home / End 到全文首尾） |
| 换行 / 换列 / 缩进 | Enter / Tab（竖排时 Enter 换列） |
| 删除 | Backspace / Delete |

## 文稿位置与格式

- 位置：`文档\专注记\书名.pen`；文件夹中的本子在 `文档\专注记\文件夹名\书名.pen`。
- 格式：UTF-8 JSON，正文为纯文本，可直接用任何文本编辑器读取。标签、置顶与手动顺序也写在文件里。
- 每 0.8 秒自动保存；保留上一版 `书名.pen.bak`。
- 历史版本：`文档\专注记\.history\<文稿 id>\`，按小时保留最近 40 份；可在设置中打开文件夹。
- 回收站：`文档\专注记\.trash\`，保留 30 天，可在书架左侧「回收站」恢复或彻底删除。
- 文件夹是一层真实目录，不用索引文件；用资源管理器移动、复制本子，书架重新打开时同步。

## 从源码运行

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple PySide6 pytest pytest-qt pypdf PyMuPDF pyinstaller pillow numpy fonttools reportlab
python main.py
```

## 构建安装包

```bash
pyinstaller --noconfirm --clean --windowed --onedir --name FocusPen ^
  --icon assets/icon.ico --add-data "assets;assets" ^
  --version-file build_tools/version_info.txt ^
  --distpath dist --workpath build main.py

"C:\Program Files (x86)\NSIS\makensis.exe" -INPUTCHARSET UTF8 build_tools/installer.nsi
```

生成 `专注记_v1.4.2_x64_Setup.exe`（默认安装到 `D:\software\tools\FocusPen`、桌面快捷方式、`.pen` 文件关联、卸载程序）。

## 测试与文档

```bash
python -m pytest tests -q          # 96 项自动化测试
python build_tools/perf.py         # 性能测量
python build_tools/snap.py         # 离屏视觉样张
python build_tools/real_snap.py    # 真实窗口检查
python build_tools/make_docs.py    # 生成用户手册与评测报告
python build_tools/verify_docs.py  # PDF 字体完整性自检
```

- `评测报告.pdf`
- `用户手册_中文.pdf`
- `User_Manual_EN.pdf`

## 介绍视频

```bash
python build_tools/make_video.py
```

生成 `视频/专注记_介绍_1分钟.mp4`（1920×1080、30fps、中文配音）。需要 `ffmpeg`、`edge-tts`、`qrcode`；脚本用离屏 Qt 实拍书写过程，并把 GitHub 地址与二维码放进片尾。

## 目录结构

```
main.py                    启动入口
focuspen/
  app.py                   应用初始化、自检、命令行打开 .pen
  config.py                尺寸、字体、纸张、路径常量
  settings.py              全局设置（嵌套默认值）
  core/
    model.py               文档模型
    layout.py              中英文排版、断行禁则、分页符、光标映射
    storage.py             .pen 读写、原子保存、历史版本、文件夹、回收站、导入导出
    undo.py                撤销栈
    export.py              PDF 导出
  ui/
    editor.py              滚动画布、输入法、笔迹动画、自动保存
    page_rail.py           页面预览栏
    settings_overlay.py    设置面板
    pen.py                 钢笔 / 铅笔绘制
    ink.py                 逐字显现遮罩
    glyph_cache.py         字模位图缓存
    paper.py               六种纸张（日间 / 夜间）
    audio.py               环境音
    shelf.py               书架容器：工具条、搜索、标签、文件夹、菜单
    shelf_grid.py          封面网格 / 列表视图、多选、拖拽与手动排序
    folder_rail.py         左侧文件夹栏
    shelf_dialogs.py       改名 / 标签 / 确认对话框
    newdoc.py / chrome.py / main_window.py / icons.py / theme.py / fonts.py
assets/
  fonts/                   10 款字体（SIL OFL 1.1）
  sounds/                  雨声 / 笔尖沙沙声
  icon.ico / icon.png
tests/                     96 项自动化测试
build_tools/               打包、图标、截图、性能、文档脚本
dist/FocusPen/             打包后的程序目录
```

## 字体授权

字体全部为 SIL Open Font License 1.1，许可文本随安装包位于 `assets/fonts/OFL-*.txt`；笔顺数据采用 ARPHIC Public License，见 `assets/licenses/`。

## 已知限制

- 支持横排与竖排；不支持阿拉伯语、印度语系的双向排版。
- 复制 / 剪切 / 粘贴只支持纯文本，不保留字体、纸张与富文本格式。
- 输入法候选框样式取决于系统输入法。
- 竖排时英文与数字保持正立；中文标点的竖排位置为近似处理。
- 笔顺模式下，草书字体的笔尖路径按标准笔顺走，可能与字形笔画略有差异。
- 手写 / 印刷字体对生僻字的覆盖不同，缺字会自动回退，可能造成个别字风格不一致。
- 文件夹只支持一层，不支持嵌套子文件夹。
- 1.4.2 不包含云同步、AI 续写与社交分享。
