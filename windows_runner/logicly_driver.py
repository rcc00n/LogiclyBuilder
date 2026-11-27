from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from shared.models import BuildPlan, ComponentPlacement, WireConnection

from .clipboard_parts import copy_part, paste_part
from .screenshot_debug import capture_screenshot
from .validation import validate_build_requirements
from .wire_drawer import compute_pin_position, draw_wire, wire_grab_offset_for_pin


class LogiclyDriver:
    def __init__(
        self,
        *,
        config: dict,
        dry_run: bool,
        log_path: str | Path,
        screenshot_dir: str | Path,
    ) -> None:
        self.config = config
        self.dry_run = dry_run
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.screenshot_dir = screenshot_dir
        self.pyautogui = None
        self.settle_seconds = float(config.get("settle_seconds", 0.15))
        self.single_document_mode = bool(config.get("single_document_mode", True))
        self.use_current_canvas = bool(config.get("use_current_canvas", False))
        self.paste_in_place = bool(config.get("paste_in_place", self.single_document_mode))
        self.paste_spawn_mode = str(config.get("paste_spawn_mode", "canvas_center"))
        self.selection_padding = int(config.get("selection_padding", 18))
        self.duplication_mode = str(config.get("duplication_mode", "copy_paste"))
        self.copy_paste_settle_seconds = float(config.get("copy_paste_settle_seconds", max(self.settle_seconds, 0.3)))
        self.component_source_mode = str(config.get("component_source_mode", "palette"))
        self.dialog_dismiss_pause = float(config.get("dialog_dismiss_pause", max(self.settle_seconds, 0.25)))
        self.placement_phase_pause = float(config.get("placement_phase_pause", max(self.settle_seconds, 0.35)))
        self.wire_phase_start_pause = float(config.get("wire_phase_start_pause", max(self.settle_seconds, 0.6)))
        self.initial_placement_count = int(config.get("initial_placement_count", 8))
        self.initial_placement_pause = float(config.get("initial_placement_pause", max(self.settle_seconds, 0.45)))
        self.initial_palette_pause = float(config.get("initial_palette_pause", max(self.settle_seconds, 0.25)))
        self.canvas_stabilize_clicks = int(config.get("canvas_stabilize_clicks", 2))
        self.canvas_stabilize_pause = float(config.get("canvas_stabilize_pause", max(self.settle_seconds, 0.12)))
        self.palette_auto_scroll = bool(config.get("palette_auto_scroll", False))
        self.wire_move_duration = float(config.get("wire_move_duration", 0.14))
        self.wire_segment_pause = float(config.get("wire_segment_pause", 0.12))
        self.wire_start_pause = float(config.get("wire_start_pause", 0.1))
        self.wire_finish_pause = float(config.get("wire_finish_pause", 0.18))
        self._palette_position = "unknown"
        self._placed_component_count = 0

    def _ensure_gui(self) -> None:
        if self.pyautogui is not None:
            return
        import pyautogui

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = float(self.config.get("pyautogui_pause", 0.05))
        self.pyautogui = pyautogui

    def log(self, action: str, **payload: object) -> None:
        line = {"timestamp": time.time(), "action": action, **payload}
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(line) + "\n")

    def run_with_debug(self, action_name: str, callback):
        try:
            return callback()
        except Exception as exc:
            screenshot = capture_screenshot(self.screenshot_dir, action_name)
            self.log("failure", action=action_name, error=str(exc), screenshot=str(screenshot) if screenshot else None)
            raise

    def build(self, plan: BuildPlan, *, target_path: str | None, state, placement_only: bool = False) -> None:
        self._ensure_gui()
        validate_build_requirements(self.config, plan, placement_only=placement_only)
        self.prepare_documents(target_path=target_path)
        placement_by_id = {placement.component_id: placement for placement in plan.placements}
        for placement in plan.placements:
            if placement.component_id in state.placed_components:
                self.log("skip_component", component_id=placement.component_id)
                continue
            self.run_with_debug("place_component", lambda placement=placement: self.place_component(placement))
            state.mark_component(placement.component_id)
            if hasattr(state, "_persist"):
                state._persist()
        if placement_only:
            self.log("skip_wires", reason="placement_only")
            self.run_with_debug("save_target", lambda: self.save_target())
            return
        self.run_with_debug("prepare_wire_phase", self.prepare_wire_phase)
        for wire in plan.wires:
            if wire.wire_id in state.drawn_wires:
                self.log("skip_wire", wire_id=wire.wire_id)
                continue
            self.run_with_debug(
                "draw_wire",
                lambda wire=wire: self.connect_wire(wire, placement_by_id),
            )
            state.mark_wire(wire.wire_id)
            if hasattr(state, "_persist"):
                state._persist()
        self.run_with_debug("save_target", lambda: self.save_target())

    def prepare_documents(self, *, target_path: str | None) -> None:
        self.log(
            "prepare_documents",
            target_path=target_path,
            single_document_mode=self.single_document_mode,
            use_current_canvas=self.use_current_canvas,
        )
        if self.use_current_canvas:
            self.log("attach_existing_canvas")
        else:
            self.launch_logicly_if_configured()
            resolved_target = self.resolve_working_file(target_path)
            if resolved_target:
                self.open_file(resolved_target)
            elif self.config.get("parts_bank_path"):
                self.open_file(self.config["parts_bank_path"])
        self.focus_logicly()
        time.sleep(self.settle_seconds)

    def launch_logicly_if_configured(self) -> None:
        if self.use_current_canvas:
            self.log("skip_launch_logicly_existing_canvas")
            return
        executable = self.config.get("logicly_executable")
        if not executable:
            return
        if not Path(executable).exists():
            raise FileNotFoundError(f"Configured Logicly executable not found: {executable}")
        if self.dry_run:
            self.log("dry_launch_logicly", executable=executable)
            return
        subprocess.Popen([executable], shell=False)
        self.log("launch_logicly", executable=executable)
        time.sleep(float(self.config.get("launch_wait_seconds", 2.0)))

    def resolve_working_file(self, target_path: str | None) -> str | None:
        if self.single_document_mode:
            template = self.config.get("template_project_path") or self.config.get("parts_bank_path")
            if not template:
                raise FileNotFoundError("single_document_mode requires template_project_path in the calibration config.")
            if target_path:
                return self.copy_template_to_target(template, target_path)
            return template
        if target_path:
            return self.ensure_target_file(target_path)
        return None

    def copy_template_to_target(self, template_path: str, target_path: str) -> str:
        source = Path(template_path)
        if not source.exists():
            raise FileNotFoundError(f"Configured template_project_path not found: {template_path}")
        destination = Path(target_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            self.log("reuse_existing_target", destination=str(destination))
            return str(destination)
        shutil.copyfile(source, destination)
        self.log("copy_template_project", template_project_path=str(source), destination=str(destination))
        return str(destination)

    def ensure_target_file(self, target_path: str) -> str:
        destination = Path(target_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            return str(destination)
        blank = self.config.get("blank_project_path")
        if blank:
            shutil.copyfile(blank, destination)
            self.log("copy_blank_project", blank_project_path=blank, destination=str(destination))
            return str(destination)
        raise FileNotFoundError(
            f"Target file '{destination}' does not exist and no blank_project_path is configured."
        )
        return str(destination)

    def open_file(self, file_path: str) -> None:
        if self.use_current_canvas:
            self.log("skip_open_file_existing_canvas", file_path=file_path)
            return
        if self.dry_run:
            self.log("dry_open_file", file_path=file_path)
            return
        executable = self.config.get("logicly_executable")
        if executable:
            subprocess.Popen([executable, file_path], shell=False)
        else:
            os.startfile(file_path)
        self.log("open_file", file_path=file_path)
        time.sleep(float(self.config.get("open_file_wait_seconds", 1.5)))

    def focus_logicly(self) -> None:
        title = self.config.get("logicly_window_title", "Logicly")
        if self.dry_run:
            self.log("dry_focus_logicly", title=title)
            return
        try:
            from pywinauto import Desktop

            desktop = Desktop(backend="uia")
            candidates = [
                desktop.window(title_re=f".*{re.escape(title)}.*"),
                desktop.window(title_re=r".*Logicly.*"),
            ]
            for window in candidates:
                try:
                    window.wait("visible ready", timeout=5)
                    window.set_focus()
                    self.log("focus_window", title=title, matched=str(window.window_text()))
                    return
                except Exception:
                    continue
            self.log("focus_window_fallback_failed", title=title)
        except Exception as exc:
            self.log("focus_window_exception", title=title, error=str(exc))
        self.focus_logicly_fallback()

    def switch_document(self, which: str) -> None:
        if self.single_document_mode:
            return
        if "document_switch" not in self.config or which not in self.config["document_switch"]:
            raise KeyError(f"Missing document switch calibration for '{which}'")
        point = tuple(self.config["document_switch"][which])
        if self.dry_run:
            self.log("dry_switch_document", document=which, point=point)
            return
        self.pyautogui.click(point[0], point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log("switch_document", document=which, point=point)

    def place_component(self, placement: ComponentPlacement) -> None:
        self.log("place_component", component_id=placement.component_id, component_type=placement.component_type)
        target_position = self.absolute_layout_point((placement.x, placement.y))
        if not self.dry_run:
            self.stabilize_canvas_view(phase="before", placement=placement)
            if placement.component_type == "LABEL":
                self.place_label_from_palette(placement, target_position)
            elif self.component_source_mode == "palette":
                self.place_component_from_palette(placement.component_type, target_position)
            else:
                source_center = tuple(self.config["part_bank"][placement.component_type])
                self.switch_document("parts_bank")
                self.ensure_selection_mode()
                self.select_source_component(source_center, placement.component_type)
                self.switch_document("target")
                duplication_mode = self.duplication_mode_for(placement.component_type)
                if duplication_mode == "ctrl_drag":
                    self.duplicate_component_via_ctrl_drag(source_center, target_position, placement.component_type)
                elif self.paste_in_place:
                    self.copy_selection()
                    self.focus_paste_canvas()
                    self.paste_selection()
                    self.move_recently_pasted_component(target_position, placement.component_type)
                else:
                    self.copy_selection()
                    paste_part(self.pyautogui, target_position, settle_seconds=self.settle_seconds)
            self.stabilize_canvas_view(phase="after", placement=placement)
        self._placed_component_count += 1
        self.log("component_pasted", component_id=placement.component_id, target_position=target_position)
        if placement.component_type in {"INPUT", "OUTPUT"} and self.config.get("enable_component_labels"):
            self.rename_component(placement, absolute_position=target_position)

    def rename_component(self, placement: ComponentPlacement, *, absolute_position: tuple[int, int]) -> None:
        if self.dry_run:
            self.log("dry_rename_component", component_id=placement.component_id, label=placement.label)
            return
        target_position = self.text_edit_point(placement, absolute_position)
        self.pyautogui.doubleClick(target_position[0], target_position[1])
        self.pyautogui.hotkey("ctrl", "a")
        self.pyautogui.press("backspace")
        self.pyautogui.write(placement.label, interval=0.02)
        self.pyautogui.press("enter")
        self.pyautogui.sleep(self.settle_seconds)
        self.log("rename_component", component_id=placement.component_id, label=placement.label, target_position=target_position)

    def text_edit_point(
        self,
        placement: ComponentPlacement,
        absolute_position: tuple[int, int],
    ) -> tuple[int, int]:
        grid = int(self.config.get("grid_size", 24))
        if placement.component_type == "LABEL":
            return (absolute_position[0] + int(grid * 0.8), absolute_position[1])
        return absolute_position

    def connect_wire(self, wire: WireConnection, placements: dict[str, ComponentPlacement]) -> None:
        source = placements[wire.source_component]
        target = placements[wire.target_component]
        grid_size = int(self.config["grid_size"])
        source_offset = tuple(self.config["pin_offsets"][source.component_type][wire.source_pin])
        target_offset = tuple(self.config["pin_offsets"][target.component_type][wire.target_pin])
        start = compute_pin_position(self.absolute_layout_point((source.x, source.y)), source_offset, grid_size)
        end = compute_pin_position(self.absolute_layout_point((target.x, target.y)), target_offset, grid_size)
        route_points = [self.absolute_layout_point(tuple(point)) for point in wire.route_points]
        grab_offset = wire_grab_offset_for_pin(self.config, source.component_type, wire.source_pin)
        self.log("connect_wire", wire_id=wire.wire_id, start=start, end=end, grab_offset=grab_offset)
        if self.dry_run:
            return
        self.deselect_active_component()
        draw_wire(
            self.pyautogui,
            start,
            end,
            route_points,
            grab_offset=grab_offset,
            move_duration=self.wire_move_duration,
            segment_pause=self.wire_segment_pause,
            start_pause=self.wire_start_pause,
            finish_pause=self.wire_finish_pause,
        )
        self.pyautogui.sleep(self.settle_seconds)

    def prepare_wire_phase(self) -> None:
        self.log("prepare_wire_phase")
        if self.dry_run:
            return
        self.pyautogui.sleep(self.placement_phase_pause)
        self.click_selection_tool()
        self.deselect_active_component()
        self.pyautogui.sleep(self.wire_phase_start_pause)

    def stabilize_canvas_view(self, *, phase: str, placement: ComponentPlacement) -> None:
        if self.pyautogui is None:
            return
        focus_point = self.blank_canvas_point()
        early_phase = self._placed_component_count < self.initial_placement_count
        if early_phase and phase == "before":
            self.pyautogui.sleep(self.initial_palette_pause)
        click_count = self.canvas_stabilize_clicks if early_phase else 1
        for _ in range(max(click_count, 0)):
            self.pyautogui.click(focus_point[0], focus_point[1])
            self.pyautogui.sleep(self.canvas_stabilize_pause)
        if early_phase and phase == "after":
            self.pyautogui.sleep(self.initial_placement_pause)
        self.log(
            "stabilize_canvas_view",
            phase=phase,
            component_id=placement.component_id,
            point=focus_point,
            early_phase=early_phase,
            clicks=click_count,
        )

    def save_target(self) -> None:
        if self.dry_run:
            self.log("dry_save_target")
            return
        self.pyautogui.hotkey("ctrl", "s")
        self.pyautogui.sleep(self.settle_seconds)
        self.log("save_target")

    def move_selected_component(self, source_position: tuple[int, int], target_position: tuple[int, int]) -> None:
        self.pyautogui.moveTo(source_position[0], source_position[1], duration=0.05)
        self.pyautogui.dragTo(target_position[0], target_position[1], duration=0.15, button="left")
        self.pyautogui.sleep(self.settle_seconds)
        self.log("move_selected_component", source_position=source_position, target_position=target_position)

    def focus_logicly_fallback(self) -> None:
        if self.pyautogui is None:
            return
        self.pyautogui.hotkey("alt", "tab")
        self.pyautogui.sleep(self.settle_seconds)
        try:
            self.focus_build_area(self.absolute_layout_point((0, 0)))
        except Exception as exc:
            self.log("focus_logicly_fallback_click_failed", error=str(exc))
            return
        self.log("focus_logicly_fallback_click")

    def focus_build_area(self, target_position: tuple[int, int]) -> None:
        if self.single_document_mode:
            self.pyautogui.click(target_position[0], target_position[1])
        else:
            self.pyautogui.click(target_position[0], target_position[1])
        self.pyautogui.sleep(self.settle_seconds)

    def place_component_from_palette(self, component_type: str, target_position: tuple[int, int]) -> None:
        self.ensure_palette_view(component_type)
        source = self.palette_component_point(component_type)
        self.pyautogui.moveTo(source[0], source[1], duration=0.05)
        self.pyautogui.dragTo(target_position[0], target_position[1], duration=0.2, button="left")
        self.pyautogui.sleep(self.settle_seconds)
        self.dismiss_properties_dialog()
        self.log("place_component_from_palette", component_type=component_type, source=source, target_position=target_position)

    def place_label_from_palette(self, placement: ComponentPlacement, target_position: tuple[int, int]) -> None:
        self.ensure_palette_view("LABEL")
        source = self.palette_component_point("LABEL")
        self.pyautogui.moveTo(source[0], source[1], duration=0.05)
        self.pyautogui.dragTo(target_position[0], target_position[1], duration=0.2, button="left")
        self.pyautogui.sleep(self.settle_seconds)
        self.rename_component(placement, absolute_position=target_position)
        self.pyautogui.sleep(self.placement_phase_pause)
        self.log("place_label_from_palette", label=placement.label, source=source, target_position=target_position)

    def ensure_palette_view(self, component_type: str) -> None:
        if not self.palette_auto_scroll:
            return
        desired_position = "bottom" if component_type == "LABEL" else "top"
        if self._palette_position == desired_position:
            return
        point = self.palette_scroll_point()
        self.pyautogui.moveTo(point[0], point[1], duration=0.05)
        for _ in range(int(self.config.get("palette_scroll_to_top_steps", 8))):
            self.pyautogui.scroll(800)
            self.pyautogui.sleep(0.03)
        if desired_position == "bottom":
            for _ in range(int(self.config.get("palette_scroll_to_bottom_steps", 18))):
                self.pyautogui.scroll(-800)
                self.pyautogui.sleep(0.03)
        self.pyautogui.sleep(self.settle_seconds)
        self._palette_position = desired_position
        self.log("normalize_palette_view", point=point, palette_position=desired_position)

    def palette_scroll_point(self) -> tuple[int, int]:
        configured = self.config.get("palette_scroll_point")
        if configured and len(configured) >= 2:
            return (int(configured[0]), int(configured[1]))
        bounds = self.config.get("canvas_bounds")
        if not bounds or len(bounds) < 2:
            raise KeyError("Missing canvas_bounds in calibration config")
        return (int(bounds[0]) - 140, int(bounds[1]) + 120)

    def palette_component_point(self, component_type: str) -> tuple[int, int]:
        configured = self.config.get("palette_points", {}).get(component_type)
        if configured and len(configured) >= 2:
            return (int(configured[0]), int(configured[1]))
        bounds = self.config.get("canvas_bounds")
        if not bounds or len(bounds) < 2:
            raise KeyError("Missing canvas_bounds in calibration config")
        default_offsets = {
            "INPUT": (-220, 48),
            "OUTPUT": (-218, 341),
            "NOT": (-116, 470),
            "AND": (-220, 560),
            "OR": (-220, 645),
            "XOR": (-220, 731),
        }
        if component_type == "LABEL":
            y_offset = min(int(bounds[3]) - 110, 780) if len(bounds) >= 4 else 780
            return (int(bounds[0]) - 220, int(bounds[1]) + y_offset)
        if component_type not in default_offsets:
            raise KeyError(f"No palette point configured for component type '{component_type}'")
        dx, dy = default_offsets[component_type]
        return (int(bounds[0]) + dx, int(bounds[1]) + dy)

    def dismiss_properties_dialog(self) -> None:
        dismissed = False
        try:
            from pywinauto import Desktop

            desktop = Desktop(backend="uia")
            for window in desktop.windows():
                title = (window.window_text() or "").strip()
                if not title or "Properties" not in title:
                    continue
                try:
                    window.set_focus()
                except Exception:
                    pass
                try:
                    window.type_keys("{ESC}")
                    dismissed = True
                    self.pyautogui.sleep(self.settle_seconds)
                except Exception:
                    try:
                        window.close()
                        dismissed = True
                        self.pyautogui.sleep(self.settle_seconds)
                    except Exception:
                        continue
        except Exception as exc:
            self.log("dismiss_properties_dialog_probe_failed", error=str(exc))
        blank_point = self.blank_canvas_point()
        for _ in range(2):
            self.pyautogui.click(blank_point[0], blank_point[1])
            self.pyautogui.sleep(self.dialog_dismiss_pause)
        self.pyautogui.press("esc")
        self.pyautogui.sleep(self.dialog_dismiss_pause)
        self.pyautogui.click(blank_point[0], blank_point[1])
        self.pyautogui.sleep(self.dialog_dismiss_pause)
        self.click_selection_tool()
        self.log("dismiss_properties_dialog", dismissed=dismissed, blank_point=blank_point)

    def focus_paste_canvas(self) -> None:
        point = self.blank_canvas_point()
        self.pyautogui.click(point[0], point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log("focus_paste_canvas", point=point)

    def pasted_component_anchor(self) -> tuple[int, int]:
        if self.paste_spawn_mode == "canvas_center":
            bounds = self.config.get("canvas_bounds")
            if not bounds or len(bounds) < 4:
                raise KeyError("Missing canvas_bounds in calibration config")
            return (int(bounds[0]) + int(bounds[2] / 2), int(bounds[1]) + int(bounds[3] / 2))
        origin = self.config.get("build_origin")
        if origin and len(origin) >= 2:
            return (int(origin[0]), int(origin[1]))
        raise KeyError("Cannot determine pasted component anchor")

    def move_recently_pasted_component(self, target_position: tuple[int, int], component_type: str) -> None:
        anchor = self.pasted_component_anchor()
        self.pyautogui.moveTo(anchor[0], anchor[1], duration=0.05)
        self.pyautogui.dragTo(target_position[0], target_position[1], duration=0.2, button="left")
        self.pyautogui.sleep(self.settle_seconds)
        self.log(
            "move_recently_pasted_component",
            component_type=component_type,
            source_position=anchor,
            target_position=target_position,
        )

    def deselect_active_component(self) -> None:
        focus_point = self.blank_canvas_point()
        self.pyautogui.click(focus_point[0], focus_point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log("deselect_active_component", point=focus_point)

    def blank_canvas_point(self) -> tuple[int, int]:
        bounds = self.config.get("canvas_bounds")
        if bounds and len(bounds) >= 4:
            grid = int(self.config["grid_size"])
            return (int(bounds[0]) + int(bounds[2]) - grid * 3, int(bounds[1]) + grid * 3)
        origin = self.config.get("build_origin")
        if origin and len(origin) >= 2:
            grid = int(self.config["grid_size"])
            return (int(origin[0]) + grid * 2, int(origin[1]) + grid * 4)
        if not bounds or len(bounds) < 2:
            raise KeyError("Cannot determine blank canvas point")
        return (int(bounds[0]) + 100, int(bounds[1]) + 100)

    def select_component_box(self, center: tuple[int, int], component_type: str) -> None:
        left, top, right, bottom = self.component_selection_box(center, component_type)
        self.pyautogui.moveTo(left, top, duration=0.05)
        self.pyautogui.dragTo(right, bottom, duration=0.15, button="left")
        self.pyautogui.sleep(self.settle_seconds)
        self.log(
            "select_component_box",
            component_type=component_type,
            center=center,
            box=[left, top, right, bottom],
        )

    def select_source_component(self, center: tuple[int, int], component_type: str) -> None:
        click_point = self.component_body_click_point(center, component_type)
        self.deselect_active_component()
        self.pyautogui.click(click_point[0], click_point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log(
            "select_source_component",
            component_type=component_type,
            center=center,
            click_point=click_point,
        )

    def reinforce_component_selection(self, center: tuple[int, int], component_type: str) -> None:
        click_point = self.component_body_click_point(center, component_type)
        self.pyautogui.click(click_point[0], click_point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log(
            "reinforce_component_selection",
            component_type=component_type,
            center=center,
            click_point=click_point,
        )

    def component_body_click_point(self, center: tuple[int, int], component_type: str) -> tuple[int, int]:
        body_offsets = {
            "INPUT": (-8, 0),
            "OUTPUT": (0, -18),
            "AND": (-6, 0),
            "OR": (-6, 0),
            "XOR": (-8, 0),
            "NOT": (-8, 0),
        }
        dx, dy = body_offsets.get(component_type, (0, 0))
        return (center[0] + dx, center[1] + dy)

    def component_selection_box(self, center: tuple[int, int], component_type: str) -> tuple[int, int, int, int]:
        offsets = self.config["pin_offsets"].get(component_type, {})
        xs = [0]
        ys = [0]
        for dx, dy in offsets.values():
            xs.append(int(dx))
            ys.append(int(dy))
        half_width, half_height = self.component_body_half_size(component_type)
        left = min(center[0] + min(xs) - self.selection_padding, center[0] - half_width)
        right = max(center[0] + max(xs) + self.selection_padding, center[0] + half_width)
        top = min(center[1] + min(ys) - self.selection_padding, center[1] - half_height)
        bottom = max(center[1] + max(ys) + self.selection_padding, center[1] + half_height)
        return left, top, right, bottom

    def component_body_half_size(self, component_type: str) -> tuple[int, int]:
        defaults = {
            "INPUT": (60, 50),
            "OUTPUT": (45, 70),
            "AND": (55, 38),
            "OR": (55, 38),
            "XOR": (60, 42),
            "NOT": (50, 34),
        }
        return defaults.get(component_type, (50, 40))

    def ensure_selection_mode(self) -> None:
        self.pyautogui.press("esc")
        self.click_selection_tool()
        self.pyautogui.sleep(self.settle_seconds)
        self.log("ensure_selection_mode")

    def click_selection_tool(self) -> None:
        point = self.selection_tool_point()
        self.pyautogui.click(point[0], point[1])
        self.pyautogui.sleep(self.settle_seconds)
        self.log("click_selection_tool", point=point)

    def selection_tool_point(self) -> tuple[int, int]:
        configured = self.config.get("selection_tool_point")
        if configured and len(configured) >= 2:
            return (int(configured[0]), int(configured[1]))
        bounds = self.config.get("canvas_bounds")
        if not bounds or len(bounds) < 2:
            raise KeyError("Missing canvas_bounds in calibration config")
        dx, dy = self.config.get("selection_tool_offset", [-4, -33])
        return (int(bounds[0]) + int(dx), int(bounds[1]) + int(dy))

    def copy_selection(self) -> None:
        self.pyautogui.hotkey("ctrl", "c")
        self.pyautogui.sleep(self.copy_paste_settle_seconds)
        self.log("copy_selection")

    def paste_selection(self) -> None:
        self.pyautogui.hotkey("ctrl", "v")
        self.pyautogui.sleep(self.copy_paste_settle_seconds)
        self.log("paste_selection")

    def invoke_edit_menu(self, key: str) -> None:
        self.pyautogui.hotkey("alt", "e")
        self.pyautogui.sleep(self.settle_seconds / 2)
        self.pyautogui.press(key)
        self.pyautogui.sleep(self.settle_seconds)
        self.log("invoke_edit_menu", key=key)

    def duplicate_component_via_ctrl_drag(
        self,
        source_center: tuple[int, int],
        target_position: tuple[int, int],
        component_type: str,
    ) -> None:
        self.pyautogui.keyDown("ctrl")
        try:
            self.pyautogui.moveTo(source_center[0], source_center[1], duration=0.05)
            self.pyautogui.dragTo(target_position[0], target_position[1], duration=0.2, button="left")
        finally:
            self.pyautogui.keyUp("ctrl")
        self.pyautogui.sleep(self.settle_seconds)
        self.log(
            "duplicate_component_via_ctrl_drag",
            component_type=component_type,
            source_center=source_center,
            target_position=target_position,
        )

    def duplication_mode_for(self, component_type: str) -> str:
        return "copy_paste"

    def absolute_canvas_point(self, point: tuple[int, int]) -> tuple[int, int]:
        bounds = self.config.get("canvas_bounds")
        if not bounds or len(bounds) < 2:
            raise KeyError("Missing canvas_bounds in calibration config")
        return (int(bounds[0]) + int(point[0]), int(bounds[1]) + int(point[1]))

    def absolute_layout_point(self, point: tuple[int, int]) -> tuple[int, int]:
        if self.single_document_mode:
            origin = self.config.get("build_origin")
            if not origin or len(origin) < 2:
                raise KeyError("Missing build_origin in calibration config for single_document_mode")
            return (int(origin[0]) + int(point[0]), int(origin[1]) + int(point[1]))
        return self.absolute_canvas_point(point)
