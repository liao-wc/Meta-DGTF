# 长期记忆召回评测

生成：2026-12-01T18:30:05

recall@1 = 1.000
recall@3 = 1.000
answer_accuracy = 1.000

| 问题 | 期望 keys | pos | answer |
|---|---|---|---|
| 项目有多少个 Python 文件？ | code.file_count,project.architecture | 0 | True |
| 项目里一共有多少个 API 接口？ | project.api_map | 0 | True |
| 项目有多少个测试用例文件？ | code.tests | 0 | True |
| 本机操作系统是什么？ | hardware.os | 0 | True |
| 本机有多少个逻辑 CPU？ | hardware.cpu | 0 | True |
| 本机总内存是多少 GB？ | hardware.memory | 0 | True |
| 本机显卡型号是什么？ | hardware.gpu,body.gpu | 0 | True |
| 当前 Python 版本是多少？ | dev.python | 0 | True |
| 当前 Git 版本是多少？ | dev.git | 0 | True |
| 项目 README 有多少字符？ | project.overview | 0 | True |
| 项目累计有多少个 App 发布版本？ | project.overview | 0 | True |
| 项目证据里有多少份报告？ | project.evidence | 0 | True |