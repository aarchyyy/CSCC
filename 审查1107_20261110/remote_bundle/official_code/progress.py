"""耗时操作每15秒输出心跳，支持长上下文预填充。"""
import threading
import time
from contextlib import contextmanager


@contextmanager
def heartbeat(label):
    start = time.perf_counter()
    stop = threading.Event()
    def report():
        while not stop.wait(15):
            print(f"[{label}] 仍在运行，已用时{time.perf_counter() - start:.1f}s", flush=True)
    worker = threading.Thread(target=report, daemon=True)
    print(f"[{label}] 开始", flush=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
        print(f"[{label}] 本阶段结束，已用时{time.perf_counter() - start:.1f}s", flush=True)
