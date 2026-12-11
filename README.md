# F05 水中机器鱼仿真组（第三赛季）· 科目一：障碍竞速

本仓库包含 F05 个人赛水中机器鱼仿真组（第三赛季）科目一的策略控制代码、自动化跑批与诊断工具、调参复盘报告以及官方权威成绩表。

## 核心内容

- **最新部署策略**：[新建文件夹/Scripts/project1/test-codex2.py](新建文件夹/Scripts/project1/test-codex2.py)（`clamp20` 基线）
- **科目二框架**：[新建文件夹/Scripts/project2/team1/main.py](新建文件夹/Scripts/project2/team1/main.py)
- **早期版本脚本**：[test-codex1.py](test-codex1.py)、[test-codex2.py](test-codex2.py)
- **官方成绩表**：[新建文件夹/Scripts/project1.csv](新建文件夹/Scripts/project1.csv)（历史最好 `14.33s` / 中位 `14.50s`）
- **调参复盘报告与长期记忆**：`新建文件夹/*.md` 与 `新建文件夹/.workbuddy/memory/`
- **自动化跑批、部署与诊断工具**：`新建文件夹/*.py`（如 `_autorun3.py`、`_deploy.py`、`_sweep.py`、`winctl.py`、`_stat.py` 等）
- **关键里程碑备份**：`新建文件夹/auto/test-codex2.*.bak`、`新建文件夹/auto/opt_summary*.txt`、`新建文件夹/auto/best_params.json`

## 忽略说明

通过 `.gitignore` 排除了体积庞大且非源码产物的本地文件（本地磁盘原文件保持不变）：
- UE4 仿真器官方二进制与地图资产（`新建文件夹/Engine/`、`新建文件夹/Fish427/`、`新建文件夹/Fish427.exe`、`Manifest_*.txt`）
- 海量历史单局逐帧 CSV 与滚动日志（`runs/`、`新建文件夹/auto/*.csv`、`fish_run_log*.csv` 等）
- 自动化界面调试截图（`*.png`）与临时日志/重定向输出（`*.log`、`新建文件夹/_*.txt` 等）
