"""在源码仓库中运行 python3 demo，无需先安装 Tea Flow。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tea_flow.cli import main

raise SystemExit(main(["web", "--demo", *sys.argv[1:]]))
