"""Stable entry point for installed Codex hooks and existing Python callers."""

if __name__ == "__main__":
    import os
    import runpy
    import signal
    from pathlib import Path

    try:
        signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
        signal.setitimer(signal.ITIMER_REAL, 0.4)
        # Keep python3 -I's search path intact, even in an untrusted project.
        observer = Path(__file__).resolve().parent / "adapters/codex_hook.py"
        runpy.run_path(str(observer), run_name="__main__")
    except (Exception, KeyboardInterrupt):
        pass  # Observation must never affect a hook decision.
else:
    from .adapters.codex import EVENTS, install, status, uninstall

    __all__ = ["EVENTS", "install", "status", "uninstall"]
