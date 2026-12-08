# BlockLift 论文复现

要复现含 **617 条全局最短路径**的新版结果，使用[冻结版及统一入口](../README.zh-CN.md#core-最短性认证冻结版)。本页也保留原限时实验的复现说明。

[English](README.md) · [简体中文](README.zh-CN.md)

解压完整复现包后，在同时含 blocklift/、benchmark/ 和 reproduction/ 的目录执行。
建议使用归档实验环境 Python 3.14.2。首次下载解压后的 CoRe 数据约 300 MB。

~~~sh
python -m pip install -r reproduction/requirements.txt
python -X utf8 download_benchmark.py
python -X utf8 reproduction/verify_paper_witnesses.py --inputs benchmark/instances
python -X utf8 reproduction/paper_comparison.py --output checked/paper-comparison.json
~~~

归档共 627 条合法路径和 66 个不可达证书。15 秒内程序内部完成 688 例，完整 CLI 完成 685 例。
完整 CLI 计入输入、输出和正见证核验，负证书独立核验另计。

~~~sh
python -X utf8 run_benchmark.py --seconds 15 --output fresh-core-693.jsonl
python -X utf8 reproduction/verify_paper_witnesses.py --inputs benchmark/instances --run fresh-core-693.jsonl --allow-variation
~~~

两项消融、核心筛查、核心规模、匹配外围和数学差分实验的命令见英文复现说明。
限时重跑所得时间、路径与覆盖率随机器和负载变化。
