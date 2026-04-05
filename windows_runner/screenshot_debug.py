from __future__ import annotations

from datetime import datetime
from pathlib import Path


def capture_screenshot(output_dir: str | Path, reason: str) -> Path | None:
    try:
        import pyautogui
    except Exception:
        return None
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_reason = reason.replace(" ", "_").replace("/", "_")
    path = target_dir / f"{stamp}-{safe_reason}.png"
    image = pyautogui.screenshot()
    image.save(path)
    return path

