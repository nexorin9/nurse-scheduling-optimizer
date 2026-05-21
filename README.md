# 护士值班表约束求解器

用 OR-Tools CP-SAT 求解护士排班 NP 难问题，输入科室人数、夜班间隔要求、假期请求等约束，输出满足所有硬约束的最优值班表 CSV，可导出给护士长使用。

## 用途

面向护理部/人事科，帮助生成公平、高效的护士值班表。

## 核心功能

- **约束求解**：支持硬约束（每班次最少人数、夜班间隔12小时、每周最大班次等）和软约束（偏好满足、夜班公平分配）
- **多班次支持**：白班、夜班、值班、副班等多种班次类型
- **假期管理**：支持年假/事假/病假自动豁免
- **技能匹配**：确保有技能的护士被排到对应班次
- **多科室协调**：支持跨科室人员借调
- **CLI 界面**：使用 Rich 实现彩色命令行输出
- **报告导出**：CSV、HTML 日历、CLI 彩色报告

## 技术栈

- Python（OR-Tools + pandas + Rich + pydantic）
- CP-SAT 约束编程求解器

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行求解

```bash
python -m src.cli.main solve --config data/sample_config.yaml
```

### 查看帮助

```bash
python -m src.cli.main --help
```

## 目录结构

```
nurse-scheduling-optimizer/
├── data/              # 配置文件和示例数据
├── output/             # 求解结果输出
├── src/
│   ├── cli/           # 命令行界面
│   ├── config/        # 配置加载器
│   ├── models/        # 数据模型
│   ├── reports/       # 报告生成器
│   ├── solver/        # 约束求解引擎
│   └── validator/     # 冲突检测
└── templates/         # HTML 模板
```

## 约束类型

### 硬约束（必须满足）

- 每班次最少人数覆盖
- 夜班间隔 ≥ 12 小时
- 每位护士每周 ≤ 最大班次
- 连续夜班 ≤ 2 天
- 产假/病假护士豁免排班

### 软约束（尽量满足）

- 优先满足护士偏好
- 公平分配夜班

## 命令行参数说明

### solve 子命令
```bash
python -m src.cli.main solve --config data/sample_config.yaml [-v]
```
- `--config`: 配置文件路径（YAML/JSON）
- `-v, --verbose`: 显示详细调试信息

### view 子命令
```bash
python -m src.cli.main view -r output/schedule_result.json
```
- `-r, --result`: 结果文件路径（JSON格式）

### export 子命令
```bash
python -m src.cli.main export -r output/schedule_result.json [-f csv|html] [-o output.csv]
```
- `-r, --result`: 结果文件路径
- `-f, --format`: 导出格式（csv 或 html）
- `-o, --output`: 输出文件路径

### validate 子命令
```bash
python -m src.cli.main validate -c data/sample_config.yaml
```
- `-c, --config`: 配置文件路径

## 配置文件格式说明（config.yaml）

```yaml
# 护士定义
nurses:
  - id: "N001"                    # 护士唯一标识
    name: "张三"                   # 护士姓名
    department: "内科"             # 所属科室
    skills: ["急诊", "心内"]       # 技能列表（用于技能匹配约束）
    max_shifts_per_week: 5        # 每周最大班次次数
    preferences:                  # 班次偏好（可选）
      - date: "2026-05-25"        # 日期
        shift_id: "S001"          # 班次ID
        weight: 1.0               # 权重（越高越优先满足）

# 班次定义
shifts:
  - id: "S001"
    name: "白班"
    shift_type: "day"             # 班次类型：day/night/on_call/reserve
    start_time: "08:00"           # 开始时间
    end_time: "16:00"             # 结束时间
    required_count: 3             # 该班次需要的最少护士数

# 科室定义
departments:
  - id: "D001"
    name: "内科"
    nurse_ids: ["N001", "N002"]   # 该科室的护士ID列表
    min_coverage: 2                # 最小覆盖人数

# 约束条件
constraints:
  - type: "min_coverage"          # 每班次最少人数覆盖
    hard: true
    parameters:
      min_count: 1
  - type: "rest_between_shifts"   # 夜班间隔≥12小时
    hard: true
    parameters:
      min_hours: 12
  - type: "max_shifts_per_nurse"  # 每位护士每周≤最大班次
    hard: true
    parameters:
      max_per_week: 5
  - type: "consecutive_night_limit"  # 连续夜班≤2天
    hard: true
    parameters:
      max_consecutive_nights: 2
  - type: "skill_match"           # 技能匹配（护士技能需覆盖班次要求）
    hard: true
    parameters: {}
  - type: "fair_night_distribution"  # 公平分配夜班（软约束）
    hard: false
    parameters:
      weight: 1.0
  - type: "preference"           # 优先满足护士偏好（软约束）
    hard: false
    parameters:
      weight: 1.0

# 假期数据
leaves:
  - nurse_id: "N001"
    start_date: "2026-05-22"
    end_date: "2026-05-24"
    leave_type: "annual"          # 年假/事假/病假

# 求解参数
solver:
  time_limit_seconds: 60          # 超时时间（秒）
  num_workers: 2                 # 并行工作线程数

# 日期范围
planning:
  start_date: "2026-05-25"      # 计划开始日期
  end_date: "2026-05-31"         # 计划结束日期
  department: "全部"             # 科室（全部或指定科室ID）

# 多目标优化权重
objectives:
  coverage: 1.0                   # 覆盖满足权重
  fairness: 0.8                   # 公平性权重
  preferences: 0.5                # 偏好满足权重
```

## 约束类型说明

### 硬约束（必须满足，否则无解）

| 约束类型 | 说明 |
|---------|------|
| min_coverage | 每班次最少人数覆盖 |
| rest_between_shifts | 夜班间隔≥12小时 |
| max_shifts_per_nurse | 每位护士每周≤最大班次 |
| consecutive_night_limit | 连续夜班≤2天 |
| skill_match | 护士技能必须覆盖班次要求 |
| exemption | 产假/病假护士豁免排班 |

### 软约束（尽量满足）

| 约束类型 | 说明 |
|---------|------|
| fair_night_distribution | 公平分配夜班（方差最小化） |
| preference | 优先满足护士班次偏好 |

## 输出报告示例

求解成功后，会生成以下输出文件：

- `output/schedule_result.csv` - CSV格式排班表
- `output/schedule_result.json` - JSON格式排班结果
- `output/schedule_history.json` - 求解历史记录

终端会显示彩色统计报告：

```
       求解统计
┌──────────┬─────────┐
│ 指标     │ 值      │
├──────────┼─────────┤
│ 状态     │ optimal │
│ 求解时间 │ 0.06s   │
│ 变量数   │ 210     │
│ 约束数   │ 480     │
│ 解数量   │ 1       │
└──────────┴─────────┘
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |