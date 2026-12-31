# Codex Token 用量面板

从本机 Codex 会话日志生成离线 HTML 面板。支持按日期和模型查询、每日堆叠柱状图、图内横向滚动、模型明细选择和 CSV 导出。采集器使用 Python 标准库，页面无需服务器或第三方前端依赖。

## 数据范围

- 每台设备采集自己的 `CODEX_HOME`（默认 `~/.codex`）中的 `sessions` 和 `archived_sessions`。
- 采集按本机日志中的账户标识筛选。首次安装默认绑定最近一条含账户标识的会话。切换账户后需要重新绑定。
- 统计来自 Codex 日志的累计计数增量，按本机时区和会话模型上下文归属。缓存输入包含在输入中，推理输出包含在输出中。
- 网页 ChatGPT 对话、其他设备的日志及采集前已删除的日志不在本机统计范围内。每台设备独立生成面板，默认不跨设备合并用量。
- 订阅起始日可在页面中手动填写。缺失的历史日志无法由日期推算。

## 安装

先在目标设备登录 Codex 并使用一次，确保本机有包含账户信息的会话。安装 Python 3.10 或更新版本。将本仓库克隆到一个长期保留的目录。

### Windows

在仓库目录的 PowerShell 中运行

~~~powershell
.\setup.ps1
~~~

脚本采集一次并创建当前用户的 Windows 计划任务，在登录时和每小时更新。要求 PowerShell 允许执行本地脚本，并且 `python` 命令可用。打开生成的 `index.html`。

### macOS / Linux

在仓库目录运行

~~~sh
sh setup.sh
~~~

需要 `python3`。macOS 使用当前用户的 LaunchAgent，在加载时和每小时更新。Linux 使用当前用户的 `crontab`，每小时更新，需要系统安装并运行 cron。打开生成的 `index.html`。

### 仅手动采集

~~~sh
python3 collect.py --bind-latest
python3 collect.py
~~~

Windows 可使用 `python` 代替 `python3`。首次命令会绑定最近的本机会话账户。已有绑定时只运行第二条即可。Windows 也可双击 `refresh.cmd`。页面打开后每 5 分钟重新加载，显示最近一次采集结果。

## 账户与维护

指定某个本地会话 UUID 重新绑定

~~~sh
python3 collect.py --bind-session SESSION_UUID
~~~

也可运行 `python3 collect.py --bind-latest` 绑定最近的会话。重新绑定会重建用量缓存。需要保留旧账户历史时，先备份 `.usage-cache.json` 和 `settings.json`。

停止自动更新

~~~powershell
.\remove-task.ps1
~~~

macOS / Linux 使用

~~~sh
python3 install-unix.py --remove
~~~

将目录移到新位置后，先在原位置卸载任务，再在新位置运行安装脚本。采集状态见 `status.txt`。已采集的汇总保存在 `.usage-cache.json`，原日志删除后仍可保留已采集历史。

## 上传 GitHub

本仓库只包含源码、测试和文档。首次使用后生成的 `settings.json`、`.usage-cache.json`、`index.html`、`status.txt` 和锁文件均被 Git 忽略。它们可能包含账户标识哈希或个人用量，请勿强制提交。也不要提交 Codex 日志、登录凭据或 API 密钥。

在 GitHub 创建空仓库后，在本目录执行以下命令，替换远程地址

~~~sh
git init
git add .
git status
git commit -m "Add portable Codex usage dashboard"
git branch -M main
git remote add origin https://github.com/OWNER/REPOSITORY.git
git push -u origin main
~~~

其他设备克隆仓库后执行对应安装步骤即可。GitHub Pages 只能托管静态页面，无法读取设备上的 Codex 日志。此方案在各设备本地采集。

## 开发与测试

- `collect.py` 读取日志、增量采集并生成页面。
- `template.html` 包含页面样式和交互逻辑。
- `setup.ps1`、`setup.sh` 和安装脚本配置各平台定时任务。
- `tests/` 使用合成日志和模拟 DOM 验证采集、账户隔离、滚动和模型选择。

~~~sh
python3 -m unittest discover -s tests -v
node tests/dashboard.test.cjs
~~~

GitHub Actions 会在 Windows、macOS 和 Linux 上运行测试。Node.js 仅用于前端测试。
