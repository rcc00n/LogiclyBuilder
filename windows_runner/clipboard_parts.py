from __future__ import annotations


def copy_part(pyautogui_module, *, settle_seconds: float) -> None:
    pyautogui_module.sleep(settle_seconds)
    pyautogui_module.hotkey("ctrl", "c")
    pyautogui_module.sleep(settle_seconds)


def paste_part(pyautogui_module, target_position: tuple[int, int], *, settle_seconds: float) -> None:
    pyautogui_module.click(target_position[0], target_position[1])
    pyautogui_module.hotkey("ctrl", "v")
    pyautogui_module.sleep(settle_seconds)
