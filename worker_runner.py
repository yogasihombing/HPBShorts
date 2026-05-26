"""Thin worker wrapper.

- WORKER_MODE=ai_video: uses modular AI Video worker boundary.
- default legacy mode: delegates to archived legacy adapter.
"""

from backend.app.workers.runner import cli


if __name__ == "__main__":
    raise SystemExit(cli())
