# SSTImap 图形化安全测试工具（SSTImap 1.4.0）

基于 **SSTImap 1.4.0** 二次开发的 Windows 桌面图形程序。SSTImap 原本是自动检测与利用服务器端模板注入（SSTI）的命令行工具；本项目在不改变核心引擎的前提下，把扫描检测、爬虫、命令执行、文件传输、模块查询和原版交互终端封装成了**纯鼠标 / 键盘操作的经典浅灰表单界面**。


**GitHub 仓库**：https://github.com/liuchangyi686/SSTImapGUI ｜ **发布页 / Windows 下载**：https://github.com/liuchangyi686/SSTImapGUI/releases/latest

界面风格与之前的 JWT 工具 v1.1.0 保持一致：浅灰背景、黑色文字、白色输入框、系统原生 `ttk` 按钮与分组边框，无深色主题、无霓虹配色、无花哨图标。

![目标与请求](screenshots/target.png)

> ⚠ **仅用于已获得明确授权的安全测试、竞赛靶场与学习研究。** 未经授权对目标进行 SSTI 探测、命令执行、文件读写或反弹 Shell 均可能违法。

## 快速开始（发布版）

1. 解压 `SSTImapGUI-v1.0.0-win64.zip`。
2. 进入 `SSTImapGUI` 目录，双击 **`SSTImapGUI.exe`**。
3. 无需安装 Python；首次运行会在可写目录生成 SSTImap 日志/状态目录。

> 请保持 `SSTImapGUI.exe` 与 `_internal` 目录在同一位置。系统要求：Windows 10/11 64 位。
> 打包版优先使用 `%LOCALAPPDATA%\SSTImapGUI\sstimap_home`，不可写时依次回退到 `%APPDATA%`、程序旁 `userdata\sstimap_home`、临时目录。

## 界面布局

- 上方 6 个页签：`目标与请求` / `检测与爬虫` / `命令执行` / `文件传输` / `模块信息` / `交互终端`。
- 底部“运行输出”：白底黑字、已去除 ANSI 颜色的 SSTImap 实时输出，支持复制、保存、清空、停止任务。
- 最底部状态栏：显示 `就绪 / 运行中 / 完成 / 已停止 / 参数错误` 等状态。

### 1. 目标与请求

| 控件 | 对应 SSTImap 参数 | 说明 |
|---|---|---|
| 目标 URL | `-u, --url` | 例如 `http://127.0.0.1:8080/page?name=test` |
| 请求方法 | `-m, --method` | GET / POST / PUT / PATCH / DELETE / HEAD / OPTIONS |
| POST 数据 | `-d, --data` | 每行一个 `param=value`，可多行（Stackable） |
| 注入标记 | `-M, --marker` | 默认 `*` |
| 注入点 | `-P, --injection-points` | 默认 `QBHC`，Q=Query、B=Body、H=Headers、C=Cookies |
| 请求体类型 | `--data-type` | auto / form / json / xml / text / fromfile / fromhex |
| 模块参数 | `--data-params KEY=VALUE` | 每行一个，传给插件或请求体数据类型，例如 `deep_update=False`、`html=True` |
| User-Agent / 随机 UA | `-a, --user-agent` / `-A` | 留空使用内置 `SSTImap/1.4.0` |
| 代理 | `-p, --proxy` | 例如 `http://127.0.0.1:8080` |
| 请求间隔 | `--delay` | 秒，可留空 |
| 验证 SSL / 记录响应 | `--verify-ssl` / `--log-response` | 默认不验证 SSL；勾选日志响应会记录到 SSTImap 日志文件 |
| 请求头 | `-H, --header` | 每行一个，例如 `X-Forwarded-For: 127.0.0.1` |
| Cookie | `-C, --cookie` | 每行一个，例如 `session=abc` |

填好后点击左下方 **“开始扫描检测”** 即可执行 SSTImap 原生检测；检测结果、识别出的模板引擎、注入点、上下文、OS 与能力列表会完整显示在运行输出。

### 2. 检测与爬虫

![检测与爬虫](screenshots/detect.png)

- **检测设置**：模板引擎 `-e`、检测技术 `-r`（默认 REBT）、转义级别 `-l`（1–5）、强制级别 `-L LEVEL CLEVEL`、盲注延迟 `--blind-delay`、盲注验证延迟 `--verify-blind-delay`；布尔盲注高级参数 `--bool-ok`、`--bool-err`、`--bool-match`、`--bool-match-min`、`--bool-fuzzy`、`--bool-samples`；`--legacy` 旧版载荷、`--generic` 通用引擎专用载荷。
- **爬虫与文件**：爬取深度 `-c`、爬取域 `--crawl-domains`（S/Y/N）、排除正则 `--crawl-exclude`、扫描表单 `-f`、空表单视作 GET `--empty-forms`；加载 URL/Forms/漏洞存档 `--load-urls`、`--load-forms`、`--load-vuln`；保存漏洞存档/URLs/Forms `--save-vuln`、`--save-urls`、`--save-forms`；自定义配置 `--config`。路径可直接手动输入文件或目录，也可点“浏览/保存”。

> 批量/表单扫描时可只填 URL 文件或 Forms 文件，不必填单个 URL；检测到漏洞后用 `--save-vuln` 保存，后续“命令执行/文件传输/扫描”会自动从存档恢复，无需重复检测。

### 3. 命令执行

![命令执行](screenshots/command.png)

支持三种非交互式利用方式，点 **“检测并执行”**：

- **系统命令 `-S, --os-cmd`**：例如 `whoami`、`ls`、`cat /etc/passwd`
- **语言代码 `-X, --eval-code`**：模板底层语言表达式，例如 `7*7`
- **模板代码 `-T, --tpl-code`**：模板引擎原生语法，例如 `{{7*7}}`

每次会先自动检测（或从漏洞存档恢复），然后执行并打印结果到运行输出。需要交互式 Shell 时请用“交互终端”。

### 4. 文件传输

![文件传输](screenshots/files.png)

- **下载远程文件 `--download REMOTE LOCAL`**：填远程文件路径与本机保存路径，点“开始下载”；完成后窗口会提示写入字节数。
- **上传本地文件 `--upload LOCAL REMOTE`**：选择本地文件、填远程写入路径，可勾选 `-F, --force-overwrite` 强制覆盖，点“开始上传”。
- **远程 Shell 路径 `--remote-shell`**：默认 `/bin/sh`，会传递给交互终端里的 `bind_shell` / `reverse_shell` / `os_shell` 等命令。

> Windows 目标上的远程路径建议使用正斜杠（例如 `D:/work/file.txt`），因为 SSTImap 会把远程路径嵌入模板载荷字符串；本地路径可正常使用反斜杠。

### 5. 模块信息

![模块信息](screenshots/modules.png)

- 输入 `list` 点“查询模块信息”列出所有已加载的模板引擎插件和请求体数据类型。
- 输入插件名（如 `Jinja2`、`Twig`、`Smarty`、`Python_generic`）可查看描述、适用语言、作者、参考资料与选项；下拉框可手动编辑输入其他名称。
- “查看版本”执行 `--version`。

### 6. 交互终端（等价原版 `sstimap.py -i`）

![交互终端](screenshots/terminal.png)

- 点 **“启动交互会话”**，会自动带上“目标与请求”“检测与爬虫”页的当前设置，进入 `SSTImap (...)>` 提示符；勾选“启动后自动检测 (--run)”等价于 `-i --run`。
- 在“命令 >”输入框逐条输入原版交互命令（Enter 或点“发送”），命令与输出都会显示在运行输出：
  - `help` / `options` / `info` / `modules` / `version`
  - `url <URL>`、`run`、`marker <字符>`、`header <头>`、`cookie <Cookie>`、`proxy <代理>`、`delay <秒>`、`engine <引擎>`、`technique <技术>`、`level <级别>` 等
  - `os_cmd <命令>`、`eval_code <代码>`、`tpl_code <模板>`、`save_vuln <路径>`、`load_vuln <路径>`
  - 交互式 Shell：`os_shell`、`eval_shell`、`tpl_shell`、`bind_shell <端口>`、`reverse_shell <HOST> <PORT>`，以及 `upload <本地> <远程>`、`download <远程> <本地>`
- 输入 `exit` / `quit` 或点“发送 EOF”/“停止会话”可退出会话。进入嵌套 Shell 后仍可在“命令 >”输入框中继续输入命令。

## 二次开发与修复说明

### GUI 封装

- `app.py`：纯 `tkinter` + `ttk`（`vista` 主题）经典浅灰表单界面；子进程任务引擎、实时输出、交互终端输入输出。
- `sstimap_cli.py`：冻结 EXE 的 `--cli` 内部 worker：
  - 为 `--windowed` 进程重新挂接继承的 stdin/stdout/stderr 管道，使日志、扫描输出与交互终端提示符可实时传输；
  - 设置 `SSTIMAP_GUI=1` 与 `SSTIMAP_HOME`（自动选择可写用户数据目录）；
  - 通过 `runpy` 在冻结 EXE 内执行随包携带的原版 `vendor/SSTImap-1.4/sstimap.py`。
- 全部参数通过界面控件组装为 SSTImap 原生命令行参数再由 worker 调用，原版引擎、插件、数据格式与词表均随包保留。

### 对 SSTImap 1.4 的兼容性与缺陷修复

1. **GUI 输出精简**：`sstimap.py` 在 `SSTIMAP_GUI=1` 时不打印彩色 ASCII 大横幅，保持运行输出干净。
2. **冻结环境配置路径**：`utils/config.py` 使用模块文件位置定位 `config.json`，不再依赖 `sys.path[0]`；支持 `SSTIMAP_HOME` 覆盖 `~/.sstimap/`，避免冻结环境写目录失败。
3. **`--save-vuln` 非交互模式崩溃**：在默认参数中补充 `loaded_urls` / `loaded_forms` 空集合，修复序列化时的 `KeyError('loaded_urls')`；实测保存与 `--load-vuln` 复用成功。
4. **`--generic` 命令行参数无效**：`utils/cliparser.py` 由 `store_const const=False` 改为 `store_true`，勾选后能真正启用通用引擎专用载荷。
5. **文件下载/上传**：
   - `core/plugin.py` 的 `read()` 原先误从 `actions['md5']` 取 `read` 载荷，导致返回 `None`、写本地文件时抛 `TypeError`；改为读取 `actions['read']`。
   - `plugins/languages/python.py` 的 `read` 载荷将 `base64.b64encode()` 结果 `.decode()` 为字符串，修复 Jinja2/Python 系插件下载时 `b'...'` 导致 `binascii.Error`。
   - 实测 Jinja2 目标下载/上传内容与校验和一致。
6. **交互模式无法退出**：`core/interactive.py` 增加 `do_EOF` / `do_exit` / `do_quit`，修复管道关闭后 `cmd.Cmd` 把 `EOF` 当作无效命令无限循环的问题；终端可直接用 `exit`/`quit` 或 EOF 正常退出。

## 项目结构

```
sstimap_gui/
├── app.py                     # 经典浅灰 tkinter/ttk GUI + 任务引擎 + --cli 分发
├── sstimap_cli.py             # 冻结版无窗口 worker（stdio 重挂载 / SSTIMAP_HOME / runpy）
├── requirements.txt
├── assets/                    # 朴素浅灰 SSTI 图标（EXE/窗口图标）
├── vendor/SSTImap-1.4/        # SSTImap 1.4.0 源码、插件、词表与兼容补丁
├── screenshots/               # 界面截图
├── dist/SSTImapGUI/           # 构建产物：SSTImapGUI.exe + _internal
├── release/                   # 发布目录与 zip 包
└── README.md
```

## 从源码运行 / 重新构建

```powershell
python -m pip install -r requirements.txt

# 源码启动 GUI
python app.py

# 源码以 worker 方式调用（参数与原版一脉相承）
python app.py --cli --module list --no-color
python app.py --cli -u http://127.0.0.1:8080/page?name=test --no-color -e Jinja2 -r R --os-cmd whoami
```

PyInstaller 打包（采用 `--onedir`，本机环境会拦截 `--onefile` 自解压；解压后双击 exe 即可，不需要 Python）：

```powershell
python -m PyInstaller --noconfirm --clean --onedir --windowed `
  --name SSTImapGUI --icon assets\app.ico `
  --add-data "vendor;vendor" --add-data "assets;assets" `
  --hidden-import sstimap_cli --hidden-import mechanize --hidden-import mechanize._form `
  --hidden-import html5lib --hidden-import requests --hidden-import urllib3 `
  --hidden-import logging.handlers app.py
```

## 验证记录

在本机使用一个**故意存在 Jinja2 SSTI 漏洞的本地 Flask 测试页面**（`render_template_string("Hello, " + name + "!")`）进行回归，不涉及外部目标：

### 源码 GUI 自动化回归（全部 PASS）

| 项目 | 结果 |
|---|---|
| 扫描检测 | 识别出 Jinja2 插件确认注入与注入点 |
| 系统命令 `-S whoami` | 正确返回当前用户 |
| 语言代码 `-X 7*7` | 返回 `49` |
| 模板代码 `-T {{7*7}}` | 返回 `49` |
| 保存漏洞存档 `--save-vuln` | 生成约 9.4KB 存档 |
| 从存档恢复并执行 `-X 6*7` | 跳过重复检测，返回 `42` |
| 模块列表 `--module list` | 列出全部已加载的模板引擎插件与请求体数据类型 |
| 下载远程文件 | 本地文件内容与源文件完全一致 |
| 上传本地文件 `-F` | 目标写入内容与本地文件完全一致 |
| 交互终端启动 / `version` / `run` / `os_cmd echo SSTI_GUI_OK` / EOF 退出 | 全部通过，提示符与输出完整回显，状态显示“会话已结束” |

### 最终冻结 EXE（`SSTImapGUI.exe`）实测

- `--version`、`--module list --no-color` 正常；
- 对本地 Jinja2 靶标扫描检测成功；`--os-cmd "echo FROZEN_SSTI_OK"` 返回预期输出；
- `--save-vuln` 保存成功，`--load-vuln` + `--eval-code 6*7` 返回 `42`；
- `--download` / `--upload` 均成功且字节内容一致；
- `-i` 交互模式提示符、`version` 命令与 EOF 正常退出；
- 冻结 GUI 主窗口实际启动并截图，界面与源码版一致。

> 自动化测试仅在本地运行；发布包不包含测试脚本、测试漏洞应用、日志或用户数据。

## 许可与致谢

- 内核：**SSTImap 1.4.0** © vladko312，基于 Tplmap，GNU GPL-3.0；原始许可证见 `vendor/SSTImap-1.4/LICENSE.md`（发布目录中为 `LICENSE-SSTImap.md`）。
- 界面与二次开发：SSTImap 图形化安全测试工具（Python 标准库 tkinter/ttk + PyInstaller）。
- 请遵守当地法律法规及上游 GPL 许可，仅对授权目标使用。
