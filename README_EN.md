# Nurse Shift Scheduling Constraint Solver

An OR-Tools CP-SAT based solver for the nurse scheduling NP-hard problem. Given constraints such as department headcount, night shift interval requirements, and vacation requests, it outputs an optimal shift schedule CSV that satisfies all hard constraints, exportable for head nurses to use.

## Purpose

Designed for the Nursing Department / HR Office to help generate fair and efficient nurse shift schedules.

## Core Features

- **Constraint Solving**: Supports hard constraints (minimum staff per shift, 12-hour night shift interval, maximum shifts per week, etc.) and soft constraints (preference satisfaction, fair night shift distribution)
- **Multi-Shift Support**: Day shift, night shift, on-call shift, reserve shift, and other shift types
- **Leave Management**: Automatic exemption for annual leave / personal leave / sick leave
- **Skill Matching**: Ensures nurses with required skills are assigned to corresponding shifts
- **Multi-Department Coordination**: Supports cross-department staff borrowing
- **CLI Interface**: Colorful command-line output using Rich
- **Report Export**: CSV, HTML calendar, CLI color reports

## Tech Stack

- Python (OR-Tools + pandas + Rich + pydantic)
- CP-SAT constraint programming solver

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Solver

```bash
python -m src.cli.main solve --config data/sample_config.yaml
```

### View Help

```bash
python -m src.cli.main --help
```

## Directory Structure

```
nurse-scheduling-optimizer/
├── data/              # Configuration files and sample data
├── output/             # Solver output
├── src/
│   ├── cli/           # Command-line interface
│   ├── config/        # Configuration loader
│   ├── models/        # Data models
│   ├── reports/       # Report generator
│   ├── solver/        # Constraint solving engine
│   └── validator/     # Conflict detection
└── templates/         # HTML templates
```

## Constraint Types

### Hard Constraints (Must Be Satisfied)

- Minimum staff coverage per shift
- Night shift interval ≥ 12 hours
- Maximum shifts per nurse per week
- Consecutive night shifts ≤ 2 days
- Maternity/sick leave nurses exempted from scheduling

### Soft Constraints (Try to Satisfy)

- Prioritize nurse preferences
- Fair distribution of night shifts

## Command-Line Arguments

### solve subcommand
```bash
python -m src.cli.main solve --config data/sample_config.yaml [-v]
```
- `--config`: Configuration file path (YAML/JSON)
- `-v, --verbose`: Show detailed debug info

### view subcommand
```bash
python -m src.cli.main view -r output/schedule_result.json
```
- `-r, --result`: Result file path (JSON format)

### export subcommand
```bash
python -m src.cli.main export -r output/schedule_result.json [-f csv|html] [-o output.csv]
```
- `-r, --result`: Result file path
- `-f, --format`: Export format (csv or html)
- `-o, --output`: Output file path

### validate subcommand
```bash
python -m src.cli.main validate -c data/sample_config.yaml
```
- `-c, --config`: Configuration file path

## Configuration File Format (config.yaml)

```yaml
# Nurse definitions
nurses:
  - id: "N001"                    # Unique nurse identifier
    name: "Zhang San"              # Nurse name
    department: "Internal Medicine" # Department
    skills: ["Emergency", "Cardiology"]  # Skill list (for skill matching)
    max_shifts_per_week: 5        # Maximum shifts per week
    preferences:                   # Shift preferences (optional)
      - date: "2026-05-25"        # Date
        shift_id: "S001"           # Shift ID
        weight: 1.0                # Weight (higher = higher priority)

# Shift definitions
shifts:
  - id: "S001"
    name: "Day Shift"
    shift_type: "day"             # Shift type: day/night/on_call/reserve
    start_time: "08:00"           # Start time
    end_time: "16:00"             # End time
    required_count: 3             # Minimum number of nurses required

# Department definitions
departments:
  - id: "D001"
    name: "Internal Medicine"
    nurse_ids: ["N001", "N002"]   # List of nurse IDs in this department
    min_coverage: 2               # Minimum coverage

# Constraints
constraints:
  - type: "min_coverage"          # Minimum staff per shift
    hard: true
    parameters:
      min_count: 1
  - type: "rest_between_shifts"   # Night shift interval ≥ 12 hours
    hard: true
    parameters:
      min_hours: 12
  - type: "max_shifts_per_nurse"  # Max shifts per nurse per week
    hard: true
    parameters:
      max_per_week: 5
  - type: "consecutive_night_limit"  # Consecutive night shifts ≤ 2 days
    hard: true
    parameters:
      max_consecutive_nights: 2
  - type: "skill_match"           # Skill matching (nurse skills must cover shift requirements)
    hard: true
    parameters: {}
  - type: "fair_night_distribution"  # Fair night shift distribution (soft constraint)
    hard: false
    parameters:
      weight: 1.0
  - type: "preference"           # Prioritize nurse preferences (soft constraint)
    hard: false
    parameters:
      weight: 1.0

# Leave data
leaves:
  - nurse_id: "N001"
    start_date: "2026-05-22"
    end_date: "2026-05-24"
    leave_type: "annual"          # annual/personal/sick leave

# Solver parameters
solver:
  time_limit_seconds: 60          # Timeout in seconds
  num_workers: 2                 # Number of parallel workers

# Date range
planning:
  start_date: "2026-05-25"      # Planning start date
  end_date: "2026-05-31"         # Planning end date
  department: "all"             # Department (all or specific department ID)

# Multi-objective optimization weights
objectives:
  coverage: 1.0                   # Coverage weight
  fairness: 0.8                   # Fairness weight
  preferences: 0.5               # Preference satisfaction weight
```

## Constraint Type Reference

### Hard Constraints (Must be satisfied, otherwise no solution)

| Constraint Type | Description |
|-----------------|-------------|
| min_coverage | Minimum staff per shift |
| rest_between_shifts | Night shift interval ≥ 12 hours |
| max_shifts_per_nurse | Max shifts per nurse per week |
| consecutive_night_limit | Consecutive night shifts ≤ 2 days |
| skill_match | Nurse skills must cover shift requirements |
| exemption | Maternity/sick leave nurses exempted |

### Soft Constraints (Try to satisfy)

| Constraint Type | Description |
|-----------------|-------------|
| fair_night_distribution | Fair night shift distribution (minimize variance) |
| preference | Prioritize nurse shift preferences |

## Sample Output

Upon successful solving, the following output files are generated:

- `output/schedule_result.csv` - CSV format schedule
- `output/schedule_result.json` - JSON format schedule result
- `output/schedule_history.json` - Solver history

The terminal displays a color statistics report:

```
       Solver Statistics
┌──────────┬─────────┐
│ Metric   │ Value   │
├──────────┼─────────┤
│ Status   │ optimal │
│ Time     │ 0.06s   │
│ Variables│ 210     │
│ Constraints│ 480   │
│ Solutions│ 1       │
└──────────┴─────────┘
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
