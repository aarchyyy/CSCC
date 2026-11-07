"""学生入口；默认调用SDPA示例，可在本文件实现自己的create_runner。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from example_submission import create_runner
