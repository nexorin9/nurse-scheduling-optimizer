"""Tests for CLI module."""

import pytest

from src.cli.main import cli, create_parser


class TestCLIHelp:
    """Test CLI help output."""

    def test_main_help(self, capsys):
        """Test that main --help works."""
        with pytest.raises(SystemExit):
            cli(["--help"])
        captured = capsys.readouterr()
        assert "--help" in captured.out
        assert "护士" in captured.out or "nurse" in captured.out.lower()

    def test_solve_help(self, capsys):
        """Test that solve subcommand --help works."""
        with pytest.raises(SystemExit):
            cli(["solve", "--help"])
        captured = capsys.readouterr()
        assert "--config" in captured.out or "-c" in captured.out

    def test_view_help(self, capsys):
        """Test that view subcommand --help works."""
        with pytest.raises(SystemExit):
            cli(["view", "--help"])
        captured = capsys.readouterr()
        assert "--result" in captured.out or "-r" in captured.out

    def test_export_help(self, capsys):
        """Test that export subcommand --help works."""
        with pytest.raises(SystemExit):
            cli(["export", "--help"])
        captured = capsys.readouterr()
        assert "--format" in captured.out or "-f" in captured.out

    def test_validate_help(self, capsys):
        """Test that validate subcommand --help works."""
        with pytest.raises(SystemExit):
            cli(["validate", "--help"])
        captured = capsys.readouterr()
        assert "--config" in captured.out or "-c" in captured.out


class TestCLINoCommand:
    """Test CLI with no subcommand."""

    def test_no_command_shows_help(self, capsys):
        """Test that running without subcommand shows help."""
        result = cli([])
        captured = capsys.readouterr()
        # Should show help and return 0
        assert result == 0
        assert "usage" in captured.out.lower()
        assert "solve" in captured.out and "view" in captured.out


class TestCLIValidate:
    """Test validate subcommand."""

    def test_validate_missing_file(self, capsys):
        """Test validate with non-existent file."""
        result = cli(["validate", "-c", "nonexistent.yaml"])
        captured = capsys.readouterr()
        assert result == 1
        assert "不存在" in captured.out

    def test_validate_empty_file(self, tmp_path, capsys):
        """Test validate with empty config file."""
        config_file = tmp_path / "empty_config.yaml"
        config_file.write_text("", encoding="utf-8")

        result = cli(["validate", "-c", str(config_file)])
        assert result == 1


class TestCLIView:
    """Test view subcommand."""

    def test_view_missing_file(self, capsys):
        """Test view with non-existent file."""
        result = cli(["view", "-r", "nonexistent.json"])
        captured = capsys.readouterr()
        assert result == 1
        assert "不存在" in captured.out

    def test_view_empty_result(self, tmp_path, capsys):
        """Test view with empty result file."""
        result_file = tmp_path / "empty_result.json"
        result_file.write_text("[]", encoding="utf-8")

        result = cli(["view", "-r", str(result_file)])
        captured = capsys.readouterr()
        assert result == 0
        assert "0 条记录" in captured.out or "0 record" in captured.out.lower()


class TestCLIExport:
    """Test export subcommand."""

    def test_export_missing_file(self, capsys):
        """Test export with non-existent file."""
        result = cli(["export", "-r", "nonexistent.json"])
        captured = capsys.readouterr()
        assert result == 1
        assert "不存在" in captured.out

    def test_export_invalid_format_rejected_by_argparse(self, tmp_path, capsys):
        """Test export with invalid format is rejected by argparse."""
        result_file = tmp_path / "result.json"
        result_file.write_text("[]", encoding="utf-8")

        with pytest.raises(SystemExit):
            cli(["export", "-r", str(result_file), "-f", "unknown"])
        # argparse exits with error for invalid choice


class TestParser:
    """Test argument parser."""

    def test_parser_solve_args(self):
        """Test parser accepts solve arguments."""
        parser = create_parser()
        args = parser.parse_args(["solve", "-c", "config.yaml", "-o", "output/"])
        assert args.command == "solve"
        assert args.config == "config.yaml"
        assert args.output == "output/"

    def test_parser_view_args(self):
        """Test parser accepts view arguments."""
        parser = create_parser()
        args = parser.parse_args(["view", "-r", "result.json"])
        assert args.command == "view"
        assert args.result == "result.json"

    def test_parser_export_args(self):
        """Test parser accepts export arguments."""
        parser = create_parser()
        args = parser.parse_args(["export", "-r", "result.json", "-f", "html", "-o", "out.html"])
        assert args.command == "export"
        assert args.result == "result.json"
        assert args.format == "html"
        assert args.output == "out.html"

    def test_parser_validate_args(self):
        """Test parser accepts validate arguments."""
        parser = create_parser()
        args = parser.parse_args(["validate", "-c", "config.yaml"])
        assert args.command == "validate"
        assert args.config == "config.yaml"
