# Foldplan：提前查出定时任务的跳过时间和重复时间

**受限预发行。** Foldplan 只审计固定本地时刻是否存在、唯一或重复，不判断控制器会不会执行。退出 0 也可能是日期区间内没有计划；如期望有运行，另核对匹配数。结果取决于 IANA 时区库版本；只实测 Linux，不把它当 Windows、macOS、真实集群或托管 CI 的验收。

“纽约时间每天 02:30 跑导入”看起来简单，但 2025 年 3 月 9 日纽约当地的
02:30 根本不存在。秋天拨钟时，01:30 又可能出现两次，对应两个不同的 UTC
时刻。Foldplan 检查选定日期内的这类异常，不替你决定任务如何执行。

## 一分钟体验

需要 Python 3.10 或以上，以及 IANA 时区数据。Linux/macOS 通常自带；
有些 Windows 环境需要先在同一个 Python 环境中运行
`python -m pip install tzdata`。项目目录里运行：

```sh
python examples/demo.py
```

示例用两段历史日期演示缺失和重复，不会安装软件、配置任务或调整系统时钟。

## 检查自己的安排

```sh
python -m pip install .
foldplan --zone America/New_York --from 2025-10-30 --through 2025-11-04 --at 01:30 --anomalies-only
```

- `--on mon,tue,wed,thu,fri` 只检查周一到周五；默认检查每天。
- `--format json` 适合 CI；日期范围包含首尾。
- **0**：无缺失或重复；**1**：至少有一个异常；**2**：参数无效或时区数据缺失。
- `--anomalies-only` 只省略正常条目，仍统计全部选中日期。去掉它即可看到
  各天对应的 UTC 时间；只有偏移量变化不算缺失或重复。

不解析 cron，不调度任务，也不会判断某个任务实际执行了几次。不同调度器可能
在拨钟日跳过或补跑，结果应结合所用调度器规则。详见[格式契约](format.md)。

## RC：直接读取 Kubernetes CronJob

```sh
foldplan --cronjob examples/cronjob-monthly.json --from 2025-03-01 --through 2025-03-31
```

只接受单个 `batch/v1` CronJob 的 JSON（不是 YAML）、显式 `spec.timeZone`，
且只有固定的一个分钟和一个小时。日、月、星期可用数字、列表、递增范围或星号。
数字星期 0 表示周日。若日和星期都有限制，符合任一即可，月份仍必须匹配。
不接受步长、英文月份/星期、宏、时间字段范围、星期 7、暂停任务等。完整规则
和负例见[配置子集](cronjob.md)。

`python examples/cronjob-demo.py` 会复现原反例：纽约每月 10 日 02:30
只选 3 月 10 日，不会把 9 日当成异常；真正选周日的配置则报告 9 日缺失。
结果是本地规则审计，不代表 Kubernetes 控制器实际触发；未连接集群。

## RC2：时区必须明确

`Local`、`localtime`、`posixrules` 是可能指向主机设置的名字，`Factory` 是 tzdb 里的未知时区占位。RC2 对两类都明确退出 2。请选实际业务时区，例如 `America/New_York` 或 `Etc/UTC`，不要用主机默认值代替。支持的 CronJob 日历范围与 JSON 结果结构没有改变。[双人复验记录](zone-boundaries.md)
