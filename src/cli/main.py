"""Command-line interface for nurse scheduling optimizer."""
import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.config.loader import ConfigValidationError, load_config
from src.solver.scheduler import Scheduler
from src.solver.swap_validator import SwapValidator
from src.history.manager import HistoryManager
from src.models import Swap
from src.models.solve_record import SolveStatsRecord, SolveRecord
from src.validator.conflict_detector import detect_conflicts
from src.notifiers import WechatNotifier, DingtalkNotifier

console = Console()
logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False) -> None:
    """Configure logging level."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%H:%M:%S",
    )


def cmd_solve(args: argparse.Namespace) -> int:
    """Execute scheduling solve command."""
    config_path = Path(args.config)
    if not config_path.exists():
        console.print(f"[red]配置文件不存在: {config_path}[/red]")
        return 1

    output_dir = Path(args.output) if args.output else Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        console.print(f"[cyan]加载配置文件: {config_path}[/cyan]")
        config_data = load_config(config_path)

        nurses = config_data["nurses"]
        shifts = config_data["shifts"]
        departments = config_data.get("departments", [])
        constraints = config_data.get("constraints", [])

        days = args.days if args.days else ["2024-01-0" + str(i) for i in range(1, 8)]

        # Run conflict detection before solving
        console.print("[cyan]检查配置冲突...[/cyan]")
        conflict_report = detect_conflicts(nurses, shifts, departments, constraints, days)
        if conflict_report.has_conflicts:
            console.print(Panel(
                f"[red]发现配置冲突[/red]\n\n{conflict_report.format_report()}",
                title="冲突检测报告",
                border_style="red",
            ))
            if not args.force:
                console.print("[yellow]请先修复上述冲突，或使用 --force 参数强制求解[/yellow]")
                return 1
            console.print("[yellow]警告：强制求解可能无法找到可行解[/yellow]")
        else:
            console.print("[green]✓ 配置检查通过，未发现冲突[/green]")

        time_limit = args.time_limit if args.time_limit else 30

        console.print(f"[cyan]开始求解... (超时: {time_limit}s)[/cyan]")
        console.print(f"护士数量: {len(nurses)}, 班次数量: {len(shifts)}, 天数: {len(days)}")

        scheduler = Scheduler(
            nurses=nurses,
            shifts=shifts,
            departments=departments,
            constraints=constraints,
            day_list=days,
            time_limit_seconds=time_limit,
            num_workers=args.workers or 4,
        )

        results, stats = scheduler.solve()

        table = Table(title="求解统计")
        table.add_column("指标", style="cyan")
        table.add_column("值", style="green")
        table.add_row("状态", stats.status)
        table.add_row("求解时间", f"{stats.solve_time_seconds:.2f}s")
        table.add_row("变量数", str(stats.num_variables))
        table.add_row("约束数", str(stats.num_constraints))
        table.add_row("解数量", str(stats.num_solutions))
        console.print(table)

        if results:
            result_file = output_dir / "schedule_result.csv"
            scheduler.export_results(results, result_file, format="csv")
            console.print(f"[green]排班结果已保存: {result_file}[/green]")

            result_json = output_dir / "schedule_result.json"
            scheduler.export_results(results, result_json, format="json")
            console.print(f"[green]JSON结果已保存: {result_json}[/green]")

            # Save to history
            try:
                history_manager = HistoryManager(output_dir / "history")
                stats_record = SolveStatsRecord(
                    solve_time_seconds=stats.solve_time_seconds,
                    num_variables=stats.num_variables,
                    num_constraints=stats.num_constraints,
                    objective_value=stats.objective_value,
                    status=stats.status,
                    num_solutions=stats.num_solutions,
                    fairness_score=stats.fairness_score,
                    night_shift_distribution=stats.night_shift_distribution,
                )
                record = SolveRecord.create(
                    config_path=str(config_path),
                    stats=stats_record,
                    duration_days=len(days),
                    num_nurses=len(nurses),
                    num_shifts=len(shifts),
                )
                history_manager.save_record(record)
                console.print("[cyan]求解记录已保存到历史记录[/cyan]")
            except Exception as e:
                logger.warning(f"Failed to save history: {e}")

            # Send notification if requested
            if args.notify and args.webhook_url:
                _send_notification(
                    args.notify,
                    args.webhook_url,
                    args.webhook_secret,
                    results,
                    console,
                )

            return 0
        else:
            console.print("[yellow]未找到可行解[/yellow]")
            return 0

    except ConfigValidationError as e:
        console.print(f"[red]配置错误: {e}[/red]")
        return 1
    except Exception as e:
        console.print(f"[red]求解失败: {e}[/red]")
        logger.exception("Solve error")
        return 1


def cmd_view(args: argparse.Namespace) -> int:
    """View scheduling result command."""
    result_path = Path(args.result)
    if not result_path.exists():
        console.print(f"[red]结果文件不存在: {result_path}[/red]")
        return 1

    try:
        import json

        data = json.loads(result_path.read_text(encoding="utf-8"))

        table = Table(title=f"排班结果 - {result_path.name}")
        table.add_column("日期", style="cyan")
        table.add_column("班次", style="magenta")
        table.add_column("护士", style="green")

        for entry in data:
            table.add_row(
                entry.get("date", ""),
                entry.get("shift_id", ""),
                entry.get("nurse_id", ""),
            )

        console.print(table)
        console.print(f"\n[cyan]共 {len(data)} 条记录[/cyan]")
        return 0

    except Exception as e:
        console.print(f"[red]读取结果失败: {e}[/red]")
        return 1


def cmd_export(args: argparse.Namespace) -> int:
    """Export scheduling result command."""
    result_path = Path(args.result)
    if not result_path.exists():
        console.print(f"[red]结果文件不存在: {result_path}[/red]")
        return 1

    output_path = Path(args.output) if args.output else None
    export_format = args.format.lower()

    try:
        import json

        data = json.loads(result_path.read_text(encoding="utf-8"))

        if export_format == "csv":
            if not output_path:
                output_path = result_path.with_suffix(".csv")

            lines = ["date,shift_id,nurse_id,covered"]
            for entry in data:
                lines.append(
                    f"{entry.get('date','')},{entry.get('shift_id','')},"
                    f"{entry.get('nurse_id','')},{entry.get('covered','')}"
                )
            output_path.write_text("\n".join(lines), encoding="utf-8")
            console.print(f"[green]已导出CSV: {output_path}[/green]")

        elif export_format == "html":
            if not output_path:
                output_path = result_path.with_suffix(".html")

            html_content = _generate_html_report(data)
            output_path.write_text(html_content, encoding="utf-8")
            console.print(f"[green]已导出HTML: {output_path}[/green]")

        else:
            console.print(f"[red]未知导出格式: {export_format}[/red]")
            return 1

        return 0

    except Exception as e:
        console.print(f"[red]导出失败: {e}[/red]")
        return 1


def cmd_validate(args: argparse.Namespace) -> int:
    """Validate configuration file command."""
    config_path = Path(args.config)
    if not config_path.exists():
        console.print(f"[red]配置文件不存在: {config_path}[/red]")
        return 1

    try:
        console.print(f"[cyan]验证配置文件: {config_path}[/cyan]")
        config_data = load_config(config_path)

        console.print("[green]✓ 配置文件格式正确[/green]")

        nurses = config_data.get("nurses", [])
        shifts = config_data.get("shifts", [])
        departments = config_data.get("departments", [])
        constraints = config_data.get("constraints", [])

        table = Table(title="配置内容概览")
        table.add_column("类别", style="cyan")
        table.add_column("数量", style="green")
        table.add_row("护士", str(len(nurses)))
        table.add_row("班次", str(len(shifts)))
        table.add_row("科室", str(len(departments)))
        table.add_row("约束", str(len(constraints)))
        console.print(table)

        issues = []
        if len(nurses) == 0:
            issues.append("护士数量为0")
        if len(shifts) == 0:
            issues.append("班次数量为0")
        if issues:
            console.print("\n[yellow]警告:[/yellow]")
            for issue in issues:
                console.print(f"  - {issue}")

        return 0

    except ConfigValidationError as e:
        console.print(f"[red]✗ 配置验证失败: {e}[/red]")
        return 1
    except Exception as e:
        console.print(f"[red]✗ 验证出错: {e}[/red]")
        logger.exception("Validation error")
        return 1


def cmd_history(args: argparse.Namespace) -> int:
    """View scheduling history command."""
    history_dir = Path("output/history")

    try:
        manager = HistoryManager(history_dir)

        if args.compare:
            # Compare last two records
            records = manager.load_history(limit=2)
            if len(records) < 2:
                console.print("[yellow]历史记录少于2条，无法比较[/yellow]")
                return 0

            comparison = manager.compare(records[1], records[0])  # [1] is older, [0] is newer

            console.print(Panel(
                f"[cyan]两次求解对比[/cyan]\n\n"
                f"时间差: {comparison.time_diff:.1f}s\n"
                f"状态: {comparison.status_a} → {comparison.status_b}\n"
                f"解数量: {comparison.solution_count_diff:+d}\n"
                f"公平性评分: {comparison.fairness_score_diff:+.2f}\n"
                f"覆盖数: {comparison.coverage_diff:+d}",
                title="求解对比报告",
            ))
            return 0

        # Show history list
        records = manager.load_history(limit=args.limit)

        if not records:
            console.print("[yellow]暂无求解历史记录[/yellow]")
            return 0

        table = Table(title=f"求解历史记录 (共{len(records)}条)")
        table.add_column("时间", style="cyan")
        table.add_column("配置文件", style="magenta")
        table.add_column("状态", style="green")
        table.add_column("求解时间", style="yellow")
        table.add_column("解数量", style="blue")

        for record in records:
            table.add_row(
                record.timestamp.split("T")[0],
                Path(record.config_path).name,
                record.stats.status,
                f"{record.stats.solve_time_seconds:.2f}s",
                str(record.result_count),
            )

        console.print(table)
        return 0

    except Exception as e:
        console.print(f"[red]读取历史记录失败: {e}[/red]")
        logger.exception("History error")
        return 1


def cmd_serve(args: argparse.Namespace) -> int:
    """Start the FastAPI server."""
    try:
        import uvicorn
        from src.api.routes import app
    except ImportError:
        console.print("[red]FastAPI或uvicorn未安装，请运行: pip install fastapi uvicorn[/red]")
        return 1

    console.print(f"[cyan]启动API服务: http://{args.bind}:{args.port}[/cyan]")
    console.print(f"[cyan]API文档: http://{args.bind}:{args.port}/docs[/cyan]")

    uvicorn.run(
        app,
        host=args.bind,
        port=args.port,
        reload=args.reload,
    )
    return 0


def cmd_swap(args: argparse.Namespace) -> int:
    """Execute shift swap command."""
    result_path = Path(args.result)
    config_path = Path(args.config)
    if not result_path.exists():
        console.print(f"[red]结果文件不存在: {result_path}[/red]")
        return 1
    if not config_path.exists():
        console.print(f"[red]配置文件不存在: {config_path}[/red]")
        return 1

    try:
        import json

        # Load results and config
        result_data = json.loads(result_path.read_text(encoding="utf-8"))
        config_data = load_config(config_path)

        nurses = config_data["nurses"]
        shifts = config_data["shifts"]
        day_list = args.days if args.days else ["2024-01-0" + str(i) for i in range(1, 8)]

        # Build schedule results
        from src.models import ScheduleResult
        existing_results = [
            ScheduleResult(**r) for r in result_data
        ]

        # Create swap
        swap = Swap(
            nurse_a=args.nurse_a,
            nurse_b=args.nurse_b,
            date=args.date,
            shift_id=args.shift,
        )

        # Validate swap
        validator = SwapValidator(nurses, shifts, existing_results, day_list)
        validation_result = validator.validate_swap(swap)

        if validation_result.warnings:
            console.print(Panel(
                "\n".join(f"[yellow]⚠ {w}[/yellow]" for w in validation_result.warnings),
                title="警告",
                border_style="yellow",
            ))

        if not validation_result.valid:
            console.print(Panel(
                "\n".join(f"[red]✗ {c}[/red]" for c in validation_result.conflicts),
                title="调班失败 - 冲突",
                border_style="red",
            ))
            return 1

        console.print("[green]✓ 调班验证通过[/green]")

        if args.execute:
            # Execute the swap
            new_results = validator.execute_swap(swap)

            # Save new results
            output_path = Path(args.output) if args.output else result_path.with_suffix(".swapped.json")
            output_path.write_text(
                json.dumps([r.model_dump() for r in new_results], ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            console.print(f"[green]调班已执行，结果保存到: {output_path}[/green]")

        return 0

    except Exception as e:
        console.print(f"[red]调班失败: {e}[/red]")
        logger.exception("Swap error")
        return 1


def _generate_html_report(data: list[dict]) -> str:
    """Generate HTML calendar view of schedule."""
    rows = []
    for entry in data:
        rows.append(
            f'            <tr>'
            f'<td>{entry.get("date","")}</td>'
            f'<td>{entry.get("shift_id","")}</td>'
            f'<td><span class="nurse-badge">{entry.get("nurse_id","")}</span></td>'
            f'</tr>'
        )

    # Build HTML without using .format() to avoid issues with CSS braces
    html_parts = [
        '<!DOCTYPE html>',
        '<html>',
        '<head>',
        '    <meta charset="utf-8">',
        '    <title>护士排班表</title>',
        '    <style>',
        '        body { font-family: Arial, sans-serif; margin: 20px; }',
        '        h1 { color: #333; }',
        '        table { border-collapse: collapse; width: 100%; margin-top: 20px; }',
        '        th, td { border: 1px solid #ddd; padding: 8px; text-align: center; }',
        '        th { background-color: #4a90d9; color: white; }',
        '        tr:nth-child(even) { background-color: #f9f9f9; }',
        '        .nurse-badge {',
        '            display: inline-block;',
        '            padding: 4px 8px;',
        '            border-radius: 4px;',
        '            font-size: 12px;',
        '            background-color: #e3f2fd;',
        '        }',
        '    </style>',
        '</head>',
        '<body>',
        '    <h1>护士排班表</h1>',
        '    <table>',
        '        <thead>',
        '            <tr>',
        '                <th>日期</th>',
        '                <th>班次</th>',
        '                <th>护士</th>',
        '            </tr>',
        '        </thead>',
        '        <tbody>',
        '\n'.join(rows),
        '        </tbody>',
        '    </table>',
        '</body>',
        '</html>',
    ]

    return '\n'.join(html_parts)


def _send_notification(
    notify_type: str,
    webhook_url: str,
    webhook_secret: str | None,
    results: list,
    console: Console,
) -> None:
    """Send notification after solving.

    Args:
        notify_type: Type of notifier ("wechat" or "dingtalk")
        webhook_url: Webhook URL
        webhook_secret: Webhook secret (for DingTalk signature)
        results: Schedule results
        console: Rich console for output
    """
    if notify_type == "wechat":
        notifier = WechatNotifier(webhook_url=webhook_url)
    elif notify_type == "dingtalk":
        notifier = DingtalkNotifier(webhook_url=webhook_url, secret=webhook_secret)
    else:
        return

    if not notifier.validate_config():
        console.print("[yellow] webhook 未配置或无效，跳过通知[/yellow]")
        return

    # Calculate stats
    total = len(results)
    day_shifts = sum(1 for r in results if "day" in r.get("shift_id", "").lower())
    night_shifts = sum(1 for r in results if "night" in r.get("shift_id", "").lower())
    uncovered = sum(1 for r in results if not r.get("nurse_id"))

    schedule_data = {
        "total_assignments": total,
        "day_shifts": day_shifts,
        "night_shifts": night_shifts,
        "uncovered_shifts": uncovered,
    }

    title, content = notifier.format_schedule_message(schedule_data)
    result = notifier.send(title, content)

    if result.success:
        console.print(f"[green]✓ {result.message}[/green]")
    else:
        console.print(f"[yellow]⚠ 通知发送失败: {result.error or result.message}[/yellow]")


def create_parser() -> argparse.ArgumentParser:
    """Create argument parser."""
    parser = argparse.ArgumentParser(
        description="护士值班表约束求解器 - OR-Tools CP-SAT 排班优化",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细调试信息",
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    solve_parser = subparsers.add_parser("solve", help="执行排班求解")
    solve_parser.add_argument("-c", "--config", required=True, help="配置文件路径")
    solve_parser.add_argument("-o", "--output", help="输出目录路径")
    solve_parser.add_argument("-d", "--days", nargs="+", help="日期列表")
    solve_parser.add_argument("-t", "--time-limit", type=int, help="求解超时秒数")
    solve_parser.add_argument("-w", "--workers", type=int, help="并行工作线程数")
    solve_parser.add_argument("--force", action="store_true", help="强制求解（即使发现配置冲突）")
    solve_parser.add_argument("--notify", choices=["wechat", "dingtalk"], help="求解完成后发送通知")
    solve_parser.add_argument("--webhook-url", help=" webhook URL（企业微信或钉钉）")
    solve_parser.add_argument("--webhook-secret", help=" webhook 密钥（钉钉签名用）")
    solve_parser.set_defaults(func=cmd_solve)

    view_parser = subparsers.add_parser("view", help="查看排班结果")
    view_parser.add_argument("-r", "--result", required=True, help="结果文件路径(JSON)")
    view_parser.set_defaults(func=cmd_view)

    export_parser = subparsers.add_parser("export", help="导出版班结果")
    export_parser.add_argument("-r", "--result", required=True, help="结果文件路径")
    export_parser.add_argument("-f", "--format", default="csv", choices=["csv", "html"], help="导出格式")
    export_parser.add_argument("-o", "--output", help="输出文件路径")
    export_parser.set_defaults(func=cmd_export)

    validate_parser = subparsers.add_parser("validate", help="验证配置文件")
    validate_parser.add_argument("-c", "--config", required=True, help="配置文件路径")
    validate_parser.set_defaults(func=cmd_validate)

    history_parser = subparsers.add_parser("history", help="查看求解历史记录")
    history_parser.add_argument("-l", "--limit", type=int, default=10, help="显示最近N条记录")
    history_parser.add_argument("--compare", action="store_true", help="比较最近两次求解")
    history_parser.set_defaults(func=cmd_history)

    swap_parser = subparsers.add_parser("swap", help="调班（交换两位护士的班次）")
    swap_parser.add_argument("-r", "--result", required=True, help="结果文件路径(JSON)")
    swap_parser.add_argument("-c", "--config", required=True, help="配置文件路径")
    swap_parser.add_argument("-a", "--nurse-a", required=True, help="护士A的ID")
    swap_parser.add_argument("-b", "--nurse-b", required=True, help="护士B的ID")
    swap_parser.add_argument("-d", "--date", required=True, help="调班日期 (YYYY-MM-DD)")
    swap_parser.add_argument("-s", "--shift", required=True, help="班次ID")
    swap_parser.add_argument("-e", "--execute", action="store_true", help="执行调班（默认仅验证）")
    swap_parser.add_argument("-o", "--output", help="输出文件路径")
    swap_parser.add_argument("--days", nargs="+", help="日期列表")
    swap_parser.set_defaults(func=cmd_swap)

    serve_parser = subparsers.add_parser("serve", help="启动FastAPI服务")
    serve_parser.add_argument("-b", "--bind", default="0.0.0.0", help="服务监听地址")
    serve_parser.add_argument("-p", "--port", type=int, default=8000, help="服务监听端口")
    serve_parser.add_argument("--reload", action="store_true", help="启用热重载")
    serve_parser.set_defaults(func=cmd_serve)

    return parser


def cli(args: Optional[list[str]] = None) -> int:
    """Main CLI entry point."""
    parser = create_parser()
    parsed = parser.parse_args(args)

    if parsed.command is None:
        parser.print_help()
        return 0

    setup_logging(parsed.verbose)

    return parsed.func(parsed)


if __name__ == "__main__":
    sys.exit(cli())