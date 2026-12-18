# 东京古典音乐会助手

[English](../README.md) · **简体中文** · [日本語](README.ja.md)

选择你常去的音乐厅和工作日最早能到场的时间。Codex 会核对官方公演日历，整理演出曲目和公开售票信息，在本地生成可搜索的三语 HTML 节目单。

当前为 V1.0 候选版，默认包含东京 11 个场馆和 8 个乐团。部分官网需要人工核对，尚未完成全场馆实网验证。

## 首次使用

1. 下载或克隆项目，在 Codex 中打开包含隐藏目录 `.agents` 的项目根目录。
2. 复制下面这句话。Codex 会检查本地环境，先让你确认偏好。
3. 打开 `runs/demo/dashboard/index.html` 查看虚构样例。示例不会连接官网，也不会修改正式演出记录。

> 请用 $concert-setup 以简体中文初始化，列出场馆让我选，先生成离线示例。

需要实查时再说下面这句。

> 请用 $monthly-concert-search 搜索下个月的古典音乐会，列出曲目、票务依据和未能核实的范围。

## 个人设置

重新运行初始化 Skill 即可修改。个人设置保存在 Git 忽略的 `config/user/profile.yaml`。默认查当月及后两个月，工作日从日本时间 18:00 起，周末和日本法定节假日全天。P0、P1、P2 只决定展示顺序。定时任务默认关闭。

[场馆列表](../config/defaults/venues.yaml) · [手动安装](../README.md#manual-installation-and-offline-preview) · [可选定时任务](../automation/MONTHLY_PROMPT.md)

手动安装时将 `--init en` 换为 `--init zh-CN`。实查使用本机 Chrome 和 Scrapling，调用 Codex 可能产生费用。报告在 `dashboard/index.html`，可切换中文、日文和英文。请核对覆盖缺口和票务时间，单一渠道售完不代表全场售罄。程序不会自动购票。个人配置、采集快照和报告请保留在本地。
