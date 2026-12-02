import os
import sys

root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, root)
sys.path.insert(0, os.path.join(root, "vendor"))
from makefun_bars import run
from strategy import strategy

run(strategy.on_batch)
