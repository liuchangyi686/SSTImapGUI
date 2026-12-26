"""SSTImap 1.4.0 图形化安全测试工具（经典 Windows 浅灰表单界面）。

纯 tkinter / ttk 界面，所有扫描、检测、命令执行、文件传输、模块查询和
交互终端操作都通过内置的 SSTImap 1.4.0 引擎执行。仅用于已获得明确授权的安全测试。
"""
from __future__ import annotations

import os
import queue
import re
import subprocess
import sys
import threading

APP_NAME = "SSTImap 图形化安全测试工具"
APP_VERSION = "1.0.0"
SSTIMAP_VERSION = "1.4.0"


def _resource_base() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


# ---------------------------------------------------------------------------
# 内部 CLI worker 模式（在导入 tkinter 前分发）
# ---------------------------------------------------------------------------
if "--cli" in sys.argv[1:]:
    _idx = sys.argv.index("--cli")
    from sstimap_cli import run_cli

    raise SystemExit(run_cli(sys.argv[_idx + 1:]))

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
import tkinter as tk
from tkinter import filedialog, font as tkfont
from tkinter import ttk

os.environ.setdefault("SSTIMAP_GUI", "1")
BASE_DIR = _resource_base()
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
VENDOR_DIR = os.path.join(BASE_DIR, "vendor", "SSTImap-1.4")

# 经典浅灰表单配色
BG = "#f0f0f0"
WHITE = "#ffffff"
TEXT = "#000000"
GRAY = "#555555"
WARN = "#7a0000"
ERR_RED = "#990000"
OK_GREEN = "#000000"
UI_FONT = ("Microsoft YaHei UI", 9)
UI_FONT_BOLD = ("Microsoft YaHei UI", 9, "bold")
MONO_FONT = ("Consolas", 10)
MONO_FONT_SM = ("Consolas", 9)
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*(?:\x07|\x1b\\)")

TAB_ITEMS = [
    ("target", "目标与请求"),
    ("detect", "检测与爬虫"),
    ("command", "命令执行"),
    ("files", "文件传输"),
    ("modules", "模块信息"),
    ("terminal", "交互终端"),
]

MODULE_NAMES = [
    "list", "Jinja2", "Twig", "Twig_v1", "Smarty", "Freemarker", "Velocity", "Velocity_js", "SpEL", "OGNL",
    "Mako", "Tornado", "Cheetah", "Pybars3", "Templite", "Erb", "Mustache_detect", "Slim", "SSI",
    "Dot", "Dust", "Ejs", "Marko", "Nunjucks", "Pug", "Eval_generic", "Eval_fuzz_generic",
    "Javascript_generic", "Java_EL_generic", "Php_generic", "Python_generic",
    "Javascript", "Java", "Php", "Python", "Ruby",
]


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text or "")


class SstimapApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("%s（SSTImap %s）" % (APP_NAME, SSTIMAP_VERSION))
        self.geometry("1240x820")
        self.minsize(1160, 740)
        self.configure(bg=BG)
        self._set_icon()
        self._setup_style()

        self.current_page = "target"
        self.pages = {}
        self.proc = None
        self.job_queue = queue.Queue()
        self.job_text = []
        self.job_on_done = None
        self.job_interactive = False
        self._cancel_requested = False
        self._decoder = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_notebook()
        self._build_console()
        self._build_status_bar()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(60, self._poll_queue)
        self.append_console("SSTImap 图形化安全测试工具已就绪，内核：SSTImap %s\n" % SSTIMAP_VERSION)
        self.append_console("仅用于已获得明确授权的安全测试、竞赛靶场与学习研究。\n")
        self.set_status("就绪 — 请填写目标 URL，选择功能页进行操作")

    # ------------------------------------------------------------------ style / helpers
    def _set_icon(self):
        try:
            ico = os.path.join(ASSETS_DIR, "app.ico")
            if os.path.isfile(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

    def _setup_style(self):
        style = ttk.Style(self)
        for theme in ("vista", "xpnative", "winnative", "clam", "default"):
            if theme in style.theme_names():
                try:
                    style.theme_use(theme)
                    break
                except Exception:
                    continue
        try:
            style.configure(".", font=UI_FONT)
            style.configure("TButton", font=UI_FONT, padding=(7, 3))
            style.configure("TLabel", font=UI_FONT, background=BG, foreground=TEXT)
            style.configure("TRadiobutton", font=UI_FONT, background=BG, foreground=TEXT)
            style.configure("TCheckbutton", font=UI_FONT, background=BG, foreground=TEXT)
            style.configure("TLabelframe", background=BG)
            style.configure("TLabelframe.Label", font=UI_FONT_BOLD, background=BG, foreground=TEXT)
            style.configure("TEntry", font=UI_FONT)
            style.configure("TCombobox", font=UI_FONT)
            style.configure("TNotebook", background=BG)
            style.configure("TNotebook.Tab", font=UI_FONT, padding=(9, 4))
        except Exception:
            pass
        try:
            tkfont.nametofont("TkDefaultFont").configure(family="Microsoft YaHei UI", size=9)
        except Exception:
            pass

    def _label(self, parent, text="", gray=False, bold=False, warn=False, **kw):
        opts = dict(text=text, bg=BG, fg=TEXT, font=UI_FONT_BOLD if bold else UI_FONT, anchor="w", justify="left")
        if gray:
            opts["fg"] = GRAY
        if warn:
            opts["fg"] = WARN
        opts.update(kw)
        return tk.Label(parent, **opts)

    def _white_text(self, parent, height=4, width=20, editable=True, wrap="none", font=None, **kw):
        return tk.Text(parent, height=height, width=width, bg=WHITE, fg=TEXT, insertbackground=TEXT, relief="solid",
                       borderwidth=1, highlightthickness=0, font=font or MONO_FONT, wrap=wrap, undo=editable,
                       state="normal" if editable else "disabled", padx=4, pady=3, **kw)

    def _browse_open(self, attr, title="选择文件", filetypes=None, directory=False):
        if directory:
            path = filedialog.askdirectory(title=title)
        else:
            path = filedialog.askopenfilename(title=title, filetypes=filetypes or [("所有文件", "*.*")])
        if path:
            widget = getattr(self, attr)
            widget.delete(0, "end")
            widget.insert(0, path)

    def _browse_save(self, attr, title="保存到文件", initialfile="", filetypes=None):
        path = filedialog.asksaveasfilename(title=title, initialfile=initialfile, defaultextension="",
                                            filetypes=filetypes or [("所有文件", "*.*")])
        if path:
            widget = getattr(self, attr)
            widget.delete(0, "end")
            widget.insert(0, path)

    # ------------------------------------------------------------------ notebook / tabs
    def _build_notebook(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=0, column=0, sticky="nsew", padx=10, pady=(8, 4))
        for key, label in TAB_ITEMS:
            tab = ttk.Frame(self.notebook, padding=8)
            self.pages[key] = tab
            self.notebook.add(tab, text=label)
        self._build_target_tab(self.pages["target"])
        self._build_detection_tab(self.pages["detect"])
        self._build_command_tab(self.pages["command"])
        self._build_files_tab(self.pages["files"])
        self._build_modules_tab(self.pages["modules"])
        self._build_terminal_tab(self.pages["terminal"])
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _on_tab_changed(self, _event=None):
        try:
            current = self.notebook.select()
        except Exception:
            return
        for key, tab in self.pages.items():
            if str(tab) == str(current):
                self.current_page = key
                break

    def show_page(self, key):
        if key in self.pages:
            self.notebook.select(self.pages[key])
            self.current_page = key

    # ================================================================== 目标与请求
    def _build_target_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1, uniform="tgt")
        tab.grid_columnconfigure(1, weight=1, uniform="tgt")
        tab.grid_rowconfigure(0, weight=1)

        left = ttk.LabelFrame(tab, text="目标")
        left.grid(row=0, column=0, sticky="nw", padx=(0, 4))
        left.grid_columnconfigure(1, weight=1)

        self._label(left, "目标 URL (-u)").grid(row=0, column=0, sticky="w", padx=6, pady=3)
        self.url_entry = ttk.Entry(left, font=UI_FONT, width=36)
        self.url_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "例如 http://127.0.0.1:8080/page?name=test", gray=True).grid(row=1, column=1, sticky="w", padx=(0, 6))

        self._label(left, "请求方法 (-m)").grid(row=2, column=0, sticky="w", padx=6, pady=3)
        self.method_var = tk.StringVar(value="GET")
        ttk.Combobox(left, textvariable=self.method_var, values=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
                     state="readonly", width=12, font=UI_FONT).grid(row=2, column=1, sticky="w", pady=3)

        self._label(left, "POST 数据 (-d)").grid(row=3, column=0, sticky="nw", padx=6, pady=3)
        self.data_box = self._white_text(left, height=3, width=30, font=MONO_FONT_SM)
        self.data_box.grid(row=3, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "每行一个请求体参数，例如 username=admin", gray=True).grid(row=4, column=1, sticky="w", padx=(0, 6))

        self._label(left, "注入标记 (-M)").grid(row=5, column=0, sticky="w", padx=6, pady=3)
        self.marker_entry = ttk.Entry(left, font=UI_FONT, width=8)
        self.marker_entry.insert(0, "*")
        self.marker_entry.grid(row=5, column=1, sticky="w", pady=3)
        self._label(left, "注入点 (-P)").grid(row=6, column=0, sticky="w", padx=6, pady=3)
        self.injpoints_entry = ttk.Entry(left, font=UI_FONT, width=14)
        self.injpoints_entry.insert(0, "QBHC")
        self.injpoints_entry.grid(row=6, column=1, sticky="w", pady=3)
        self._label(left, "Q=Query B=Body H=Headers C=Cookies，默认 QBHC", gray=True).grid(row=7, column=1, sticky="w", padx=(0, 6))

        self._label(left, "请求体类型").grid(row=8, column=0, sticky="w", padx=6, pady=3)
        self.datatype_var = tk.StringVar(value="auto")
        ttk.Combobox(left, textvariable=self.datatype_var, values=["auto", "form", "json", "xml", "text", "fromfile", "fromhex"],
                     state="readonly", width=12, font=UI_FONT).grid(row=8, column=1, sticky="w", pady=3)
        self._label(left, "模块参数 (--data-params)").grid(row=9, column=0, sticky="nw", padx=6, pady=3)
        self.module_params_box = self._white_text(left, height=2, width=30, font=MONO_FONT_SM)
        self.module_params_box.grid(row=9, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "每行一个 KEY=VALUE，传给插件或请求体数据类型", gray=True).grid(row=10, column=1, sticky="w", padx=(0, 6))

        right = ttk.LabelFrame(tab, text="请求选项")
        right.grid(row=0, column=1, sticky="nw", padx=(4, 0))
        right.grid_columnconfigure(1, weight=1)
        self._label(right, "User-Agent (-a)").grid(row=0, column=0, sticky="w", padx=6, pady=3)
        self.ua_entry = ttk.Entry(right, font=UI_FONT, width=32)
        self.ua_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6), pady=3)
        self.random_ua_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(right, text="随机 User-Agent (-A)", variable=self.random_ua_var).grid(row=1, column=1, sticky="w", pady=1)

        self._label(right, "代理 (-p)").grid(row=2, column=0, sticky="w", padx=6, pady=3)
        self.proxy_entry = ttk.Entry(right, font=UI_FONT, width=32)
        self.proxy_entry.grid(row=2, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(right, "例如 http://127.0.0.1:8080", gray=True).grid(row=3, column=1, sticky="w", padx=(0, 6))

        self._label(right, "请求间隔 --delay").grid(row=4, column=0, sticky="w", padx=6, pady=3)
        self.delay_entry = ttk.Entry(right, font=UI_FONT, width=10)
        self.delay_entry.grid(row=4, column=1, sticky="w", pady=3)
        self._label(right, "秒，留空或 0 表示不延迟", gray=True).grid(row=5, column=1, sticky="w", padx=(0, 6))

        self.verify_ssl_var = tk.BooleanVar(value=False)
        self.log_response_var = tk.BooleanVar(value=False)
        cks = ttk.Frame(right)
        cks.grid(row=6, column=0, columnspan=2, sticky="w", padx=6, pady=3)
        ttk.Checkbutton(cks, text="验证 SSL 证书 (--verify-ssl)", variable=self.verify_ssl_var).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(cks, text="记录响应到日志 (--log-response)", variable=self.log_response_var).pack(side="left")

        self._label(right, "请求头 (-H)").grid(row=7, column=0, sticky="nw", padx=6, pady=3)
        self.headers_box = self._white_text(right, height=3, width=32, font=MONO_FONT_SM)
        self.headers_box.grid(row=7, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(right, "每行一个请求头，例如 X-Forwarded-For: 127.0.0.1", gray=True).grid(row=8, column=1, sticky="w", padx=(0, 6))

        self._label(right, "Cookie (-C)").grid(row=9, column=0, sticky="nw", padx=6, pady=3)
        self.cookies_box = self._white_text(right, height=2, width=32, font=MONO_FONT_SM)
        self.cookies_box.grid(row=9, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(right, "每行一个 Cookie 字段，例如 session=abc", gray=True).grid(row=10, column=1, sticky="w", padx=(0, 6))

        bar = ttk.Frame(tab)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(bar, text="开始扫描检测", width=18, command=self.scan_run).pack(side="left")
        self._label(bar, "检测引擎、爬虫、高级布尔盲注与文件选项在“检测与爬虫”页设置；结果显示在下方运行输出。", gray=True).pack(side="left", padx=(10, 0))

    # ================================================================== 检测与爬虫
    def _build_detection_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1, uniform="det")
        tab.grid_columnconfigure(1, weight=1, uniform="det")
        tab.grid_rowconfigure(0, weight=1)

        left = ttk.LabelFrame(tab, text="检测设置")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        left.grid_columnconfigure(1, weight=1)
        rows = [
            ("模板引擎 (-e)", "engine_entry", "", "留空检测全部；例：* 或 python/Jinja2，逗号分隔"),
            ("检测技术 (-r)", "technique_entry", "REBT", "R=渲染 E=报错 B=布尔盲注 T=时间盲注"),
        ]
        for i, (label, attr, default, hint) in enumerate(rows):
            self._label(left, label).grid(row=i * 2, column=0, sticky="w", padx=6, pady=(3, 0))
            ent = ttk.Entry(left, font=UI_FONT, width=24)
            ent.insert(0, default)
            ent.grid(row=i * 2, column=1, sticky="ew", padx=(0, 6), pady=(3, 0))
            setattr(self, attr, ent)
            self._label(left, hint, gray=True).grid(row=i * 2 + 1, column=1, sticky="w", padx=(0, 6))

        self._label(left, "转义级别 (-l)").grid(row=4, column=0, sticky="w", padx=6, pady=3)
        self.level_var = tk.StringVar(value="1")
        ttk.Combobox(left, textvariable=self.level_var, values=["1", "2", "3", "4", "5"], state="readonly", width=6, font=UI_FONT).grid(row=4, column=1, sticky="w", pady=3)
        self._label(left, "强制级别 (-L LEVEL CLEVEL)").grid(row=5, column=0, sticky="w", padx=6, pady=3)
        fl = ttk.Frame(left)
        fl.grid(row=5, column=1, sticky="w", pady=3)
        self.force_level_entry = ttk.Entry(fl, font=UI_FONT, width=7)
        self.force_level_entry.pack(side="left")
        self._label(fl, " / ").pack(side="left")
        self.clevel_entry = ttk.Entry(fl, font=UI_FONT, width=7)
        self.clevel_entry.pack(side="left")
        self._label(fl, " 通常留空；两项需同时填写", gray=True).pack(side="left", padx=(6, 0))

        self._label(left, "盲注延迟 --blind-delay").grid(row=6, column=0, sticky="w", padx=6, pady=3)
        self.blind_delay_entry = ttk.Entry(left, font=UI_FONT, width=8)
        self.blind_delay_entry.insert(0, "4")
        self.blind_delay_entry.grid(row=6, column=1, sticky="w", pady=3)
        self._label(left, "盲注验证延迟 --verify-blind-delay").grid(row=7, column=0, sticky="w", padx=6, pady=3)
        self.verify_delay_entry = ttk.Entry(left, font=UI_FONT, width=8)
        self.verify_delay_entry.insert(0, "30")
        self.verify_delay_entry.grid(row=7, column=1, sticky="w", pady=3)

        self._label(left, "bool-ok 正则").grid(row=8, column=0, sticky="w", padx=6, pady=3)
        self.bool_ok_entry = ttk.Entry(left, font=UI_FONT, width=24)
        self.bool_ok_entry.grid(row=8, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "bool-err 正则").grid(row=9, column=0, sticky="w", padx=6, pady=3)
        self.bool_err_entry = ttk.Entry(left, font=UI_FONT, width=24)
        self.bool_err_entry.grid(row=9, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "bool-match 匹配项").grid(row=10, column=0, sticky="w", padx=6, pady=3)
        self.bool_match_entry = ttk.Entry(left, font=UI_FONT, width=24)
        self.bool_match_entry.grid(row=10, column=1, sticky="ew", padx=(0, 6), pady=3)
        self._label(left, "bool-match-min").grid(row=11, column=0, sticky="w", padx=6, pady=3)
        self.bool_match_min_entry = ttk.Entry(left, font=UI_FONT, width=8)
        self.bool_match_min_entry.insert(0, "7")
        self.bool_match_min_entry.grid(row=11, column=1, sticky="w", pady=3)

        self._label(left, "bool-fuzzy (2 个浮点)").grid(row=12, column=0, sticky="w", padx=6, pady=3)
        ff = ttk.Frame(left)
        ff.grid(row=12, column=1, sticky="w", pady=3)
        self.bool_fuzzy_a = ttk.Entry(ff, font=UI_FONT, width=7)
        self.bool_fuzzy_a.insert(0, "0.05")
        self.bool_fuzzy_a.pack(side="left")
        self.bool_fuzzy_b = ttk.Entry(ff, font=UI_FONT, width=7)
        self.bool_fuzzy_b.insert(0, "0.1")
        self.bool_fuzzy_b.pack(side="left", padx=(4, 0))
        self._label(left, "bool-samples (3 个整数)").grid(row=13, column=0, sticky="w", padx=6, pady=3)
        fs = ttk.Frame(left)
        fs.grid(row=13, column=1, sticky="w", pady=3)
        self.bool_samples_a = ttk.Entry(fs, font=UI_FONT, width=5)
        self.bool_samples_a.insert(0, "10")
        self.bool_samples_a.pack(side="left")
        self.bool_samples_b = ttk.Entry(fs, font=UI_FONT, width=4)
        self.bool_samples_b.insert(0, "1")
        self.bool_samples_b.pack(side="left", padx=(4, 0))
        self.bool_samples_c = ttk.Entry(fs, font=UI_FONT, width=4)
        self.bool_samples_c.insert(0, "7")
        self.bool_samples_c.pack(side="left", padx=(4, 0))

        self.legacy_var = tk.BooleanVar(value=False)
        self.generic_var = tk.BooleanVar(value=False)
        cks = ttk.Frame(left)
        cks.grid(row=14, column=0, columnspan=2, sticky="w", padx=6, pady=(4, 2))
        ttk.Checkbutton(cks, text="包含旧版载荷 (--legacy)", variable=self.legacy_var).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(cks, text="通用引擎专用载荷 (--generic)", variable=self.generic_var).pack(side="left")
        self._label(left, "布尔盲注高级参数保留默认即可；报错正则与匹配项留空使用内置默认值。", gray=True).grid(row=15, column=0, columnspan=2, sticky="w", padx=6, pady=(2, 4))

        right = ttk.LabelFrame(tab, text="爬虫与文件")
        right.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        right.grid_columnconfigure(1, weight=1)
        self._label(right, "爬取深度 (-c)").grid(row=0, column=0, sticky="w", padx=6, pady=3)
        self.crawl_depth_entry = ttk.Entry(right, font=UI_FONT, width=8)
        self.crawl_depth_entry.insert(0, "0")
        self.crawl_depth_entry.grid(row=0, column=1, sticky="w", pady=3)
        self._label(right, "0 表示不爬取", gray=True).grid(row=0, column=2, sticky="w", padx=(6, 6))

        self._label(right, "爬取域 --crawl-domains").grid(row=1, column=0, sticky="w", padx=6, pady=3)
        self.crawl_domains_var = tk.StringVar(value="S")
        ttk.Combobox(right, textvariable=self.crawl_domains_var, values=["S", "Y", "N"], state="readonly", width=6, font=UI_FONT).grid(row=1, column=1, sticky="w", pady=3)
        self._label(right, "S=子域 Y=其他域 N=仅当前域", gray=True).grid(row=1, column=2, sticky="w", padx=(6, 6))

        self._label(right, "排除正则 --crawl-exclude").grid(row=2, column=0, sticky="w", padx=6, pady=3)
        self.crawl_exclude_entry = ttk.Entry(right, font=UI_FONT)
        self.crawl_exclude_entry.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 6), pady=3)

        self.forms_var = tk.BooleanVar(value=False)
        self.empty_forms_var = tk.BooleanVar(value=False)
        cks2 = ttk.Frame(right)
        cks2.grid(row=3, column=0, columnspan=3, sticky="w", padx=6, pady=3)
        ttk.Checkbutton(cks2, text="扫描页面表单 (-f)", variable=self.forms_var).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(cks2, text="空表单视作 GET (--empty-forms)", variable=self.empty_forms_var).pack(side="left")

        file_rows = [
            ("加载 URL 文件 --load-urls", "load_urls_entry", "open", "选择 URL 列表文件（也可直接输入文件/目录路径）"),
            ("加载 Forms 文件 --load-forms", "load_forms_entry", "open", "选择 forms JSON 文件（也可直接输入文件/目录路径）"),
            ("加载漏洞存档 --load-vuln", "load_vuln_entry", "open", "选择之前保存的漏洞存档，可直接执行命令/文件操作"),
            ("保存漏洞存档 --save-vuln", "save_vuln_entry", "save_json", "检测到漏洞后保存存档，供后续 --load-vuln 复用"),
            ("保存 URLs --save-urls", "save_urls_entry", "save_txt", "爬取到的 URL 列表保存路径"),
            ("保存 Forms --save-forms", "save_forms_entry", "save_json", "扫描到的表单保存为 JSON"),
            ("自定义配置 --config", "config_entry", "open", "自定义 config.json 文件或目录，可留空"),
        ]
        r = 4
        for label, attr, kind, dlg_title in file_rows:
            self._label(right, label).grid(row=r, column=0, sticky="w", padx=6, pady=2)
            ent = ttk.Entry(right, font=UI_FONT, width=26)
            ent.grid(row=r, column=1, sticky="ew", pady=2)
            setattr(self, attr, ent)
            if kind == "open":
                cmd = lambda a=attr, t=dlg_title: self._browse_open(a, title=t)
            elif kind == "save_json":
                cmd = lambda a=attr, t=dlg_title: self._browse_save(a, title=t, initialfile="sstimap_result.json", filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")])
            elif kind == "save_txt":
                cmd = lambda a=attr, t=dlg_title: self._browse_save(a, title=t, initialfile="sstimap_urls.txt", filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
            else:
                cmd = lambda a=attr, t=dlg_title: self._browse_open(a, title=t)
            ttk.Button(right, text="浏览" if kind == "open" else "保存", width=6, command=cmd).grid(row=r, column=2, padx=6, pady=2)
            r += 1
        self._label(right, "文件/目录路径均支持手动输入；保存漏洞存档后可跳过重复检测。", gray=True).grid(row=r, column=0, columnspan=3, sticky="w", padx=6, pady=(4, 4))

    # ================================================================== 命令执行
    def _build_command_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(3, weight=1)
        self._label(tab, "注意：仅对已获得明确授权的目标执行命令或代码。", warn=True).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self._label(tab, "工作方式：先在目标上自动检测模板引擎与注入点，再利用检测结果执行下面输入的代码；结果显示在运行输出最下方。\n"
                         "如果在“检测与爬虫”页填写了“加载漏洞存档 (--load-vuln)”，会直接从存档恢复检测结果。", gray=True).grid(row=1, column=0, sticky="w", pady=(0, 6))

        mode_lf = ttk.LabelFrame(tab, text="执行方式")
        mode_lf.grid(row=2, column=0, sticky="ew")
        self.cmd_mode_var = tk.StringVar(value="os")
        ttk.Radiobutton(mode_lf, text="系统命令 (-S / --os-cmd)", variable=self.cmd_mode_var, value="os").pack(side="left", padx=(8, 18), pady=4)
        ttk.Radiobutton(mode_lf, text="语言代码 (-X / --eval-code)", variable=self.cmd_mode_var, value="eval").pack(side="left", padx=(0, 18), pady=4)
        ttk.Radiobutton(mode_lf, text="模板代码 (-T / --tpl-code)", variable=self.cmd_mode_var, value="tpl").pack(side="left", padx=(0, 8), pady=4)

        editor_lf = ttk.LabelFrame(tab, text="命令 / 代码内容")
        editor_lf.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        editor_lf.grid_columnconfigure(0, weight=1)
        editor_lf.grid_rowconfigure(0, weight=1)
        self.cmd_code_box = self._white_text(editor_lf, height=7, width=40, wrap="word")
        self.cmd_code_box.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        bar = ttk.Frame(tab)
        bar.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(bar, text="检测并执行", width=16, command=self.cmd_run).pack(side="left")
        ttk.Button(bar, text="清空输入", width=10, command=lambda: self.cmd_code_box.delete("1.0", "end")).pack(side="left", padx=(6, 0))
        self._label(bar, "示例：OS 命令 whoami / ls / cat /etc/passwd；语言代码 7*7；模板代码 {{7*7}}", gray=True).pack(side="left", padx=(10, 0))
        self._label(tab, "需要交互式操作系统 Shell、模板 Shell 或反弹 Shell 时，请使用“交互终端”页启动原生交互会话。", gray=True).grid(row=5, column=0, sticky="w", pady=(4, 0))

    # ================================================================== 文件传输
    def _build_files_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1, uniform="file")
        tab.grid_columnconfigure(1, weight=1, uniform="file")
        self._label(tab, "注意：文件读写会在目标服务器上执行实际操作，请仅用于已授权目标与测试环境。", warn=True).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        dl = ttk.LabelFrame(tab, text="下载远程文件（--download REMOTE LOCAL）")
        dl.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        dl.grid_columnconfigure(1, weight=1)
        self._label(dl, "远程文件路径").grid(row=0, column=0, sticky="w", padx=6, pady=3)
        self.dl_remote_entry = ttk.Entry(dl, font=UI_FONT)
        self.dl_remote_entry.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 6), pady=3)
        self._label(dl, "本地保存路径").grid(row=1, column=0, sticky="w", padx=6, pady=3)
        self.dl_local_entry = ttk.Entry(dl, font=UI_FONT)
        self.dl_local_entry.grid(row=1, column=1, sticky="ew", pady=3)
        ttk.Button(dl, text="另存为...", width=9, command=lambda: self._browse_save("dl_local_entry", title="选择本地保存路径", initialfile="downloaded_file.bin")).grid(row=1, column=2, padx=6, pady=3)
        ttk.Button(dl, text="开始下载", width=14, command=self.download_run).grid(row=2, column=1, sticky="w", pady=(6, 8))
        self._label(dl, "例如远程 /etc/passwd 保存到本地 C:\\tmp\\passwd.txt", gray=True).grid(row=3, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 4))

        ul = ttk.LabelFrame(tab, text="上传本地文件（--upload LOCAL REMOTE）")
        ul.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        ul.grid_columnconfigure(1, weight=1)
        self._label(ul, "本地文件路径").grid(row=0, column=0, sticky="w", padx=6, pady=3)
        self.ul_local_entry = ttk.Entry(ul, font=UI_FONT)
        self.ul_local_entry.grid(row=0, column=1, sticky="ew", pady=3)
        ttk.Button(ul, text="浏览...", width=9, command=lambda: self._browse_open("ul_local_entry", title="选择本地要上传的文件")).grid(row=0, column=2, padx=6, pady=3)
        self._label(ul, "远程写入路径").grid(row=1, column=0, sticky="w", padx=6, pady=3)
        self.ul_remote_entry = ttk.Entry(ul, font=UI_FONT)
        self.ul_remote_entry.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(0, 6), pady=3)
        self.force_overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(ul, text="强制覆盖远程文件 (-F / --force-overwrite)", variable=self.force_overwrite_var).grid(row=2, column=1, sticky="w", pady=3)
        ttk.Button(ul, text="开始上传", width=14, command=self.upload_run).grid(row=3, column=1, sticky="w", pady=(6, 8))
        self._label(ul, "例如本地 shell.txt 上传到远程 /tmp/shell.txt", gray=True).grid(row=4, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 4))

        shell_lf = ttk.LabelFrame(tab, text="远程 Shell 设置")
        shell_lf.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        shell_lf.grid_columnconfigure(1, weight=1)
        self._label(shell_lf, "远程 Shell 路径 (--remote-shell)").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.remote_shell_entry = ttk.Entry(shell_lf, font=UI_FONT)
        self.remote_shell_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6), pady=4)
        self._label(shell_lf, "默认 /bin/sh；会传递给交互终端中的 bind_shell / reverse_shell / os_shell 等命令。", gray=True).grid(row=1, column=1, sticky="w", padx=(0, 6), pady=(0, 4))

        self._label(tab, "文件传输同样会先进行注入检测（或从漏洞存档恢复），需要目标支持文件读取/写入能力。", gray=True).grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))

    # ================================================================== 模块信息
    def _build_modules_tab(self, tab):
        tab.grid_columnconfigure(1, weight=1)
        self._label(tab, "模块名称 (--module)").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.module_var = tk.StringVar(value="list")
        self.module_combo = ttk.Combobox(tab, textvariable=self.module_var, values=MODULE_NAMES, font=UI_FONT, width=28)
        self.module_combo.grid(row=0, column=1, sticky="w", pady=4)
        ttk.Button(tab, text="查询模块信息", width=16, command=self.module_run).grid(row=0, column=2, padx=(8, 0), pady=4)
        ttk.Button(tab, text="查看版本", width=10, command=self.version_run).grid(row=0, column=3, padx=(6, 0), pady=4)
        self._label(tab, "说明：输入 list 列出所有已加载的模板引擎插件和请求体数据类型；\n"
                         "输入具体模块名（例如 Jinja2、Twig、Smarty、Python_generic）可查看该插件的描述、适用语言、作者、参考链接与可用选项。\n"
                         "模块下拉框可直接编辑输入其他名称；查询结果输出在下方运行输出。", gray=True).grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

    # ================================================================== 交互终端
    def _build_terminal_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        self._label(tab, "交互终端等价于原版 sstimap.py -i：可在同一会话中反复检测、切换利用方式并保持检测进度。", bold=True).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self._label(tab, "常用原生命令：help 查看帮助、options 查看当前参数、url <URL> 设置目标、run 开始检测、info 查看检测结果、\n"
                         "os_cmd <命令> 执行系统命令、eval_code <代码> 执行语言代码、tpl_code <模板> 注入模板代码；\n"
                         "需要交互式 Shell 时可输入 os_shell / eval_shell / tpl_shell / bind_shell <端口> / reverse_shell <HOST> <PORT>，\n"
                         "upload <本地> <远程> / download <远程> <本地> 进行文件传输。输入输出使用下方运行输出窗口。", gray=True).grid(row=1, column=0, sticky="w", pady=(0, 6))

        ctl = ttk.Frame(tab)
        ctl.grid(row=2, column=0, sticky="ew", pady=(2, 4))
        self.term_start_btn = ttk.Button(ctl, text="启动交互会话", width=16, command=self.term_start)
        self.term_start_btn.pack(side="left")
        self.term_stop_btn = ttk.Button(ctl, text="停止会话", width=12, command=self.stop_job)
        self.term_stop_btn.pack(side="left", padx=(6, 0))
        self.term_run_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(ctl, text="启动后自动检测 (--run)", variable=self.term_run_var).pack(side="left", padx=(12, 0))
        self.term_status_label = self._label(ctl, "状态：未启动", gray=True)
        self.term_status_label.pack(side="left", padx=(14, 0))

        self._label(tab, "启动时会自动带上“目标与请求”“检测与爬虫”页的当前设置（URL、请求头、Cookie、代理、检测引擎等），然后进入 SSTImap> 提示符。", gray=True).grid(row=3, column=0, sticky="w", pady=(0, 6))

        inp = ttk.LabelFrame(tab, text="终端输入")
        inp.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        inp.grid_columnconfigure(1, weight=1)
        self._label(inp, "命令 >").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.term_input = ttk.Entry(inp, font=MONO_FONT, state="disabled")
        self.term_input.grid(row=0, column=1, sticky="ew", pady=6)
        self.term_input.bind("<Return>", lambda _e: self.term_send())
        self.term_send_btn = ttk.Button(inp, text="发送", width=8, command=self.term_send, state="disabled")
        self.term_send_btn.grid(row=0, column=2, padx=(6, 0), pady=6)
        self.term_eof_btn = ttk.Button(inp, text="发送 EOF", width=10, command=self.term_send_eof, state="disabled")
        self.term_eof_btn.grid(row=0, column=3, padx=(6, 6), pady=6)
        self._label(tab, "提示：在终端输入的命令会回显在运行输出中；发送 EOF 会关闭标准输入，SSTImap 交互会话将正常退出；\n"
                         "若进入 os_shell 等嵌套 Shell，可继续在下方输入命令；要强制结束整个会话可点击“停止会话”或“停止任务”。", gray=True).grid(row=5, column=0, sticky="w", pady=(6, 0))

    # ================================================================== 底部运行输出 & 状态栏
    def _build_console(self):
        frame = tk.Frame(self, bg=BG)
        frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(2, 4))
        frame.grid_columnconfigure(0, weight=1)
        head = tk.Frame(frame, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 2))
        head.grid_columnconfigure(0, weight=1)
        self._label(head, "运行输出:").grid(row=0, column=0, sticky="w")
        hb = ttk.Frame(head)
        hb.grid(row=0, column=1, sticky="e")
        for i, (text, cmd) in enumerate((("复制输出", self.copy_console), ("保存输出", self.save_console),
                                         ("清空输出", self.clear_console), ("停止任务", self.stop_job))):
            ttk.Button(hb, text=text, width=10, command=cmd).grid(row=0, column=i, padx=(4, 0))
        self.console_text = self._white_text(frame, height=8, width=40, editable=False, font=MONO_FONT_SM, wrap="word")
        self.console_text.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.console_text.yview)
        sb.grid(row=1, column=1, sticky="ns")
        self.console_text.configure(yscrollcommand=sb.set)

    def _build_status_bar(self):
        self.status_label = tk.Label(self, text="就绪", anchor="w", relief="sunken", bd=1, bg=BG, fg=TEXT,
                                     font=UI_FONT, padx=6, pady=3)
        self.status_label.grid(row=2, column=0, sticky="ew")

    # ------------------------------------------------------------------ console / clipboard
    def log(self, message, tag=None):
        self.append_console(str(message).rstrip("\n") + "\n")

    def copy_to_clipboard(self, text, what="内容"):
        if not text:
            self.log("[剪贴板] 没有可复制的内容")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update_idletasks()
        self.log("[剪贴板] 已复制%s" % what)

    def append_console(self, text, tag=None):
        clean = strip_ansi(str(text)).replace("\r\n", "\n").replace("\r", "")
        if not clean:
            return
        widget = self.console_text
        widget.configure(state="normal")
        widget.insert("end", clean)
        widget.see("end")
        widget.configure(state="disabled")

    def clear_console(self):
        self.console_text.configure(state="normal")
        self.console_text.delete("1.0", "end")
        self.console_text.configure(state="disabled")

    def copy_console(self):
        self.copy_to_clipboard(self.console_text.get("1.0", "end").strip(), "运行输出")

    def save_console(self):
        path = filedialog.asksaveasfilename(title="保存运行输出", defaultextension=".txt", initialfile="sstimap_output.txt",
                                            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.console_text.get("1.0", "end"))
            self.log("[保存] 输出已保存：%s" % path)
        except Exception as exc:
            self.log("[保存失败] %s" % exc)

    def set_status(self, text, color=None):
        self.status_label.configure(text=text)

    # ------------------------------------------------------------------ process engine
    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.job_queue.get_nowait()
                if kind == "chunk":
                    self.job_text.append(payload)
                    self.append_console(payload)
                elif kind == "done":
                    self.proc = None
                    was_interactive = self.job_interactive
                    self.job_interactive = False
                    if was_interactive:
                        self._set_terminal_active(False)
                    if self._cancel_requested:
                        self.set_status("已停止 — 任务已被用户终止")
                        if was_interactive:
                            self.term_status_label.configure(text="状态：已停止")
                    elif payload == 0:
                        self.set_status("完成 — 任务已执行结束")
                        if was_interactive:
                            self.term_status_label.configure(text="状态：会话已结束")
                    else:
                        self.set_status("结束（返回码 %s）" % payload)
                        if was_interactive:
                            self.term_status_label.configure(text="状态：已结束（返回码 %s）" % payload)
                    callback, self.job_on_done = self.job_on_done, None
                    if callback:
                        try:
                            callback("".join(self.job_text), payload)
                        except Exception as exc:
                            self.log("[回调错误] %s" % exc)
                    self._cancel_requested = False
        except queue.Empty:
            pass
        self.after(60, self._poll_queue)

    def _job_command(self, args):
        if _is_frozen():
            return [sys.executable, "--cli"] + list(args)
        return [sys.executable, os.path.join(BASE_DIR, "app.py"), "--cli"] + list(args)

    def run_job(self, args, title="任务", interactive=False, on_done=None):
        if self.proc is not None and self.proc.poll() is None:
            self.log("[提示] 已有任务正在运行，请等待完成，或点击“停止任务”。")
            self.set_status("已有任务在运行")
            return False
        self.job_text = []
        self.job_on_done = on_done
        self.job_interactive = interactive
        self._cancel_requested = False
        self.log("\n> %s" % title)
        self.log("  sstimap " + " ".join(str(a) for a in args))
        self.set_status("运行中 — %s" % title)
        env = os.environ.copy()
        env.update({"SSTIMAP_GUI": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"})
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            self.proc = subprocess.Popen(
                self._job_command(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE if interactive else subprocess.DEVNULL,
                cwd=BASE_DIR, env=env, creationflags=flags, bufsize=0,
            )
        except Exception as exc:
            self.proc = None
            self.job_interactive = False
            self.set_status("启动失败")
            self.log("[启动失败] %s" % exc)
            return False
        if interactive:
            self._set_terminal_active(True)
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        return True

    def _reader(self, proc):
        import codecs
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        rc = -1
        try:
            fd = proc.stdout.fileno()
            while True:
                data = os.read(fd, 4096)
                if not data:
                    tail = decoder.decode(b"", final=True)
                    if tail:
                        self.job_queue.put(("chunk", tail))
                    break
                text = decoder.decode(data)
                if text:
                    self.job_queue.put(("chunk", text))
            rc = proc.wait()
        except Exception:
            try:
                rc = proc.wait()
            except Exception:
                pass
        self.job_queue.put(("done", rc))

    def stop_job(self):
        proc = self.proc
        if proc is None or proc.poll() is not None:
            self.log("[停止] 当前没有正在运行的任务。")
            return
        self._cancel_requested = True
        try:
            if self.job_interactive and proc.stdin:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                proc.terminate()
        except Exception as exc:
            self.log("[停止失败] %s" % exc)

    def _on_close(self):
        try:
            if self.proc is not None and self.proc.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                else:
                    self.proc.terminate()
        except Exception:
            pass
        self.destroy()

    # ------------------------------------------------------------------ argument builder
    def _params_from_base(self):
        """Collect all shared options from 目标与请求 / 检测与爬虫 pages. Returns list of CLI args."""
        g = lambda attr: getattr(self, attr).get().strip()

        def lines(widget):
            return [ln.strip() for ln in widget.get("1.0", "end").splitlines() if ln.strip()]

        args = []
        # ---- target & request
        url = g("url_entry")
        if url:
            args += ["-u", url]
        method = self.method_var.get().strip()
        if method:
            args += ["-m", method]
        for line in lines(self.data_box):
            args += ["-d", line]
        for line in lines(self.headers_box):
            args += ["-H", line]
        for line in lines(self.cookies_box):
            args += ["-C", line]
        marker = g("marker_entry")
        if marker:
            args += ["-M", marker]
        inj = g("injpoints_entry")
        if inj:
            args += ["-P", inj]
        dtype = self.datatype_var.get().strip()
        if dtype:
            args += ["--data-type", dtype]
        for line in lines(self.module_params_box):
            if "=" not in line:
                raise ValueError("模块参数必须是 KEY=VALUE 格式：%s" % line)
            args += ["--data-params", line]
        ua = g("ua_entry")
        if ua:
            args += ["-a", ua]
        if self.random_ua_var.get():
            args.append("-A")
        proxy = g("proxy_entry")
        if proxy:
            args += ["-p", proxy]
        delay = g("delay_entry")
        if delay:
            try:
                float(delay)
            except ValueError:
                raise ValueError("请求间隔 --delay 必须是数字（秒）。")
            args += ["--delay", delay]
        if self.verify_ssl_var.get():
            args.append("--verify-ssl")
        if self.log_response_var.get():
            args.append("--log-response")

        # ---- detection
        engine = g("engine_entry")
        if engine:
            args += ["-e", engine]
        technique = g("technique_entry")
        if technique:
            args += ["-r", technique]
        level = self.level_var.get().strip()
        if level:
            args += ["-l", level]
        f1, f2 = g("force_level_entry"), g("clevel_entry")
        if f1 or f2:
            if not (f1 and f2):
                raise ValueError("强制级别 (-L) 需要同时填写 LEVEL 和 CLEVEL 两个整数，或全部留空。")
            try:
                int(f1); int(f2)
            except ValueError:
                raise ValueError("强制级别 LEVEL / CLEVEL 必须是整数。")
            args += ["-L", f1, f2]
        bd = g("blind_delay_entry")
        if bd:
            try:
                int(bd)
            except ValueError:
                raise ValueError("盲注延迟 --blind-delay 必须是整数秒。")
            args += ["--blind-delay", bd]
        vd = g("verify_delay_entry")
        if vd:
            try:
                int(vd)
            except ValueError:
                raise ValueError("盲注验证延迟 --verify-blind-delay 必须是整数秒。")
            args += ["--verify-blind-delay", vd]
        for attr, flag, name in (("bool_ok_entry", "--bool-ok", "bool-ok 正则"),
                                 ("bool_err_entry", "--bool-err", "bool-err 正则"),
                                 ("bool_match_entry", "--bool-match", "bool-match 匹配项")):
            v = g(attr)
            if v:
                args += [flag, v]
        bm = g("bool_match_min_entry")
        if bm:
            try:
                int(bm)
            except ValueError:
                raise ValueError("bool-match-min 必须是整数。")
            args += ["--bool-match-min", bm]
        fa, fb = g("bool_fuzzy_a"), g("bool_fuzzy_b")
        if fa or fb:
            if not (fa and fb):
                raise ValueError("bool-fuzzy 需要两个浮点数，或全部留空。")
            try:
                float(fa); float(fb)
            except ValueError:
                raise ValueError("bool-fuzzy 必须是两个数字。")
            args += ["--bool-fuzzy", fa, fb]
        sa, sb, sc = g("bool_samples_a"), g("bool_samples_b"), g("bool_samples_c")
        if sa or sb or sc:
            if not (sa and sb and sc):
                raise ValueError("bool-samples 需要 COUNT MIN MAX 三个整数，或全部留空。")
            try:
                int(sa); int(sb); int(sc)
            except ValueError:
                raise ValueError("bool-samples 的三个参数必须是整数。")
            args += ["--bool-samples", sa, sb, sc]
        if self.legacy_var.get():
            args.append("--legacy")
        if self.generic_var.get():
            args.append("--generic")

        # ---- crawler & files
        cd = g("crawl_depth_entry")
        if cd:
            try:
                if int(cd) < 0:
                    raise ValueError
            except ValueError:
                raise ValueError("爬取深度 -c 必须是非负整数。")
            args += ["-c", cd]
        domains = self.crawl_domains_var.get().strip()
        if domains:
            args += ["--crawl-domains", domains]
        ce = g("crawl_exclude_entry")
        if ce:
            args += ["--crawl-exclude", ce]
        if self.forms_var.get():
            args.append("-f")
        if self.empty_forms_var.get():
            args.append("--empty-forms")
        for attr, flag in (("load_urls_entry", "--load-urls"), ("load_forms_entry", "--load-forms"),
                           ("load_vuln_entry", "--load-vuln"), ("save_vuln_entry", "--save-vuln"),
                           ("save_urls_entry", "--save-urls"), ("save_forms_entry", "--save-forms"),
                           ("config_entry", "--config")):
            v = g(attr)
            if v:
                args += [flag, v]
        return args

    def _has_target_source(self):
        return any(getattr(self, a).get().strip() for a in ("url_entry", "load_urls_entry", "load_forms_entry", "load_vuln_entry"))

    # ================================================================== scan
    def scan_run(self):
        try:
            args = self._params_from_base()
        except ValueError as exc:
            self.log("[参数错误] %s" % exc)
            self.set_status("参数错误 — %s" % exc)
            return
        if not self._has_target_source():
            self.log("[扫描检测] 请填写目标 URL（-u），或在“检测与爬虫”页指定 URL 文件 / Forms 文件 / 漏洞存档。")
            self.set_status("扫描检测 — 缺少目标")
            return
        args += ["--no-color"]
        self.run_job(args, title="扫描检测")

    # ================================================================== command execution
    def cmd_run(self):
        code = self.cmd_code_box.get("1.0", "end").strip()
        if not code:
            self.log("[命令执行] 请先输入要执行的系统命令、语言代码或模板代码。")
            self.set_status("命令执行 — 缺少命令或代码")
            return
        if not self._has_target_source():
            self.log("[命令执行] 请先在“目标与请求”页填写目标 URL，或在“检测与爬虫”页指定加载文件/漏洞存档。")
            self.set_status("命令执行 — 缺少目标")
            return
        try:
            args = self._params_from_base()
        except ValueError as exc:
            self.log("[参数错误] %s" % exc)
            self.set_status("参数错误 — %s" % exc)
            return
        mode = self.cmd_mode_var.get()
        flag, label = {"os": ("-S", "系统命令"), "eval": ("-X", "语言代码"), "tpl": ("-T", "模板代码")}.get(mode, ("-S", "系统命令"))
        args += [flag, code, "--no-color"]
        self.run_job(args, title="检测并执行%s" % label)

    # ================================================================== file download / upload
    def download_run(self):
        remote = self.dl_remote_entry.get().strip()
        local = self.dl_local_entry.get().strip()
        if not remote or not local:
            self.log("[下载] 请同时填写远程文件路径和本地保存路径。")
            self.set_status("下载 — 缺少路径")
            return
        if not self._has_target_source():
            self.log("[下载] 请先填写目标 URL 或指定漏洞存档/加载文件。")
            self.set_status("下载 — 缺少目标")
            return
        try:
            args = self._params_from_base()
        except ValueError as exc:
            self.log("[参数错误] %s" % exc)
            return
        args += ["--download", remote, local, "--no-color"]
        self.run_job(args, title="下载远程文件", on_done=lambda text, rc, p=local: self._download_done(text, rc, p))

    def _download_done(self, text, rc, local_path):
        if rc == 0 and os.path.isfile(local_path):
            size = os.path.getsize(local_path)
            self.log("[下载] 已保存到：%s（%d 字节）" % (local_path, size))
            self.set_status("下载完成 — 已保存 %d 字节" % size)
        else:
            self.log("[下载] 未在本地生成目标文件，请查看上方运行输出确认是否检测到可读能力或目标路径是否存在。")
            if rc == 0:
                self.set_status("下载结束 — 未生成本地文件")

    def upload_run(self):
        local = self.ul_local_entry.get().strip()
        remote = self.ul_remote_entry.get().strip()
        if not local or not remote:
            self.log("[上传] 请填写本地文件路径和远程写入路径。")
            self.set_status("上传 — 缺少路径")
            return
        if not os.path.isfile(local):
            self.log("[上传] 本地文件不存在：%s" % local)
            self.set_status("上传 — 本地文件不存在")
            return
        if not self._has_target_source():
            self.log("[上传] 请先填写目标 URL 或指定漏洞存档/加载文件。")
            self.set_status("上传 — 缺少目标")
            return
        try:
            args = self._params_from_base()
        except ValueError as exc:
            self.log("[参数错误] %s" % exc)
            return
        args += ["--upload", local, remote]
        if self.force_overwrite_var.get():
            args.append("-F")
        args.append("--no-color")
        self.run_job(args, title="上传本地文件", on_done=self._upload_done)

    def _upload_done(self, text, rc):
        if rc == 0:
            self.log("[上传] 任务结束；请根据上方运行输出确认是否写入成功（无错误提示通常表示写入完成）。")
            self.set_status("上传任务结束")
        else:
            self.log("[上传] 任务异常结束（返回码 %s），请查看运行输出。" % rc)

    # ================================================================== module info
    def module_run(self):
        name = self.module_var.get().strip() or "list"
        self.run_job(["--module", name, "--no-color"], title="查询模块信息：%s" % name)

    def version_run(self):
        self.run_job(["--version", "--no-color"], title="查看 SSTImap 版本")

    # ================================================================== interactive terminal
    def _set_terminal_active(self, active):
        state = "normal" if active else "disabled"
        try:
            self.term_input.configure(state=state)
            self.term_send_btn.configure(state=state)
            self.term_eof_btn.configure(state=state)
            self.term_start_btn.configure(state="disabled" if active else "normal")
            if active:
                self.term_status_label.configure(text="状态：运行中（输入 help 查看命令）", fg=OK_GREEN)
                self.term_input.focus_set()
        except Exception:
            pass

    def term_start(self):
        if self.proc is not None and self.proc.poll() is None:
            self.log("[交互终端] 当前已有任务在运行，请先等待完成或点击“停止任务”。")
            return
        # 漏洞存档在交互模式中由 InteractiveShell 自己管理，构建参数时排除 --load-vuln
        try:
            cleaned = self._terminal_base_args()
        except ValueError as exc:
            self.log("[参数错误] %s" % exc)
            self.set_status("参数错误 — %s" % exc)
            return
        args = cleaned + ["-i"]
        if self.term_run_var.get():
            args.append("--run")
        args.append("--no-color")
        self.term_status_label.configure(text="状态：正在启动…", fg=GRAY)
        ok = self.run_job(args, title="交互终端（SSTImap>）", interactive=True)
        if not ok:
            self.term_status_label.configure(text="状态：启动失败", fg=ERR_RED)
        else:
            self.log("[交互终端] 会话已启动，请在“命令 >”输入框中输入命令（例如 help、url <URL>、run、os_cmd whoami）。")

    def _terminal_base_args(self):
        """Like _params_from_base but excludes --load-vuln for the interactive shell."""
        saved = None
        try:
            saved = self.load_vuln_entry.get().strip()
            self.load_vuln_entry.delete(0, "end")
            return self._params_from_base()
        finally:
            if saved is not None:
                self.load_vuln_entry.insert(0, saved)

    def term_send(self):
        proc = self.proc
        if proc is None or proc.poll() is not None or not self.job_interactive or not proc.stdin:
            self.log("[交互终端] 当前没有活动的交互会话，请先点击“启动交互会话”。")
            return
        line = self.term_input.get()
        if not line:
            return
        try:
            data = (line + "\n").encode("utf-8")
            proc.stdin.write(data)
            proc.stdin.flush()
            self.append_console("> " + line + "\n")
            self.term_input.delete(0, "end")
        except Exception as exc:
            self.log("[交互终端] 发送失败：%s" % exc)

    def term_send_eof(self):
        proc = self.proc
        if proc is None or proc.poll() is not None or not self.job_interactive or not proc.stdin:
            self.log("[交互终端] 当前没有活动的交互会话。")
            return
        try:
            proc.stdin.close()
            self.log("[交互终端] 已发送 EOF（关闭标准输入），会话将退出。")
        except Exception as exc:
            self.log("[交互终端] 发送 EOF 失败：%s" % exc)


def main():
    app = SstimapApp()
    app.mainloop()


if __name__ == "__main__":
    main()
