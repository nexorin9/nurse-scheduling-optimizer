"""Entry point for running the module directly."""
import sys

from src.cli.main import cli

if __name__ == "__main__":
    sys.exit(cli())