# 更新记录

## v1.0.0（2026-12-25）

- 基于 SSTImap 1.4.0 完成 Windows 图形化封装：目标与请求、检测与爬虫、命令执行、文件传输、模块信息、交互终端六个页面。
- 采用纯 tkinter/ttk 经典浅灰表单界面，白底黑字运行输出与状态栏。
- 修复/适配：冻结环境配置与日志目录、`--save-vuln` 缺失字段、`--generic` 开关、文件下载读取动作与 Base64 解码、交互终端 EOF/退出命令。
- PyInstaller onedir 打包，发布包 `SSTImapGUI-v1.0.0-win64.zip`。
