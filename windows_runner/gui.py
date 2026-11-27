from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUI_STATE_PATH = PROJECT_ROOT / "config" / "gui.local.json"
BUILD_DIR = PROJECT_ROOT / "build_artifacts"


class LogiclyBuilderGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Logicly Builder")
        self.geometry("980x720")
        self.minsize(900, 640)

        self.log_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.worker: threading.Thread | None = None
        self.running = False

        self.expression_var = tk.StringVar(value="OUT=((A&B)|!C)^D")
        self.config_var = tk.StringVar(value=str(PROJECT_ROOT / "config" / "calibration.local.json"))
        self.output_var = tk.StringVar()
        self.grid_size_var = tk.StringVar(value="24")
        self.placement_only_var = tk.BooleanVar(value=False)
        self.dry_run_var = tk.BooleanVar(value=False)
        self.resume_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Ready")

        self._load_state()
        self._build_widgets()
        self.after(100, self._drain_log_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_widgets(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ttk.Frame(self, padding=12)
        top.grid(row=0, column=0, sticky="nsew")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="Expression").grid(row=0, column=0, sticky="w", pady=(0, 8))
        expr_entry = ttk.Entry(top, textvariable=self.expression_var)
        expr_entry.grid(row=0, column=1, columnspan=4, sticky="ew", pady=(0, 8))

        ttk.Label(top, text="Config").grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(top, textvariable=self.config_var).grid(row=1, column=1, columnspan=3, sticky="ew", pady=(0, 8))
        ttk.Button(top, text="Browse", command=self._browse_config).grid(row=1, column=4, sticky="ew", pady=(0, 8))

        ttk.Label(top, text="Output").grid(row=2, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(top, textvariable=self.output_var).grid(row=2, column=1, columnspan=3, sticky="ew", pady=(0, 8))
        ttk.Button(top, text="Save As", command=self._browse_output).grid(row=2, column=4, sticky="ew", pady=(0, 8))

        ttk.Label(top, text="Grid").grid(row=3, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.grid_size_var, width=8).grid(row=3, column=1, sticky="w")
        ttk.Checkbutton(top, text="Placement only", variable=self.placement_only_var).grid(row=3, column=2, sticky="w")
        ttk.Checkbutton(top, text="Dry run", variable=self.dry_run_var).grid(row=3, column=3, sticky="w")
        ttk.Checkbutton(top, text="Resume", variable=self.resume_var).grid(row=3, column=4, sticky="w")

        actions = ttk.Frame(self, padding=(12, 0, 12, 12))
        actions.grid(row=1, column=0, sticky="ew")
        for index in range(8):
            actions.columnconfigure(index, weight=1)

        self.quick_calibrate_button = ttk.Button(actions, text="Quick Calibrate", command=self._run_quick_calibrate)
        self.quick_calibrate_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.advanced_calibrate_button = ttk.Button(actions, text="Advanced Calibrate", command=self._run_advanced_calibrate)
        self.advanced_calibrate_button.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.preview_button = ttk.Button(actions, text="Preview", command=self._run_preview)
        self.preview_button.grid(row=0, column=2, sticky="ew", padx=(0, 8))
        self.build_button = ttk.Button(actions, text="Build", command=self._run_build)
        self.build_button.grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Load Expr File", command=self._load_expr_file).grid(row=0, column=4, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Open Artifacts", command=self._open_artifacts).grid(row=0, column=5, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Clear State", command=self._clear_state).grid(row=0, column=6, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Open Config", command=self._open_config_file).grid(row=0, column=7, sticky="ew")

        log_frame = ttk.Frame(self, padding=(12, 0, 12, 12))
        log_frame.grid(row=2, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_text = scrolledtext.ScrolledText(log_frame, wrap="word", font=("Consolas", 10))
        self.log_text.grid(row=0, column=0, sticky="nsew")

        status = ttk.Frame(self, padding=(12, 0, 12, 12))
        status.grid(row=3, column=0, sticky="ew")
        status.columnconfigure(0, weight=1)
        ttk.Label(status, textvariable=self.status_var).grid(row=0, column=0, sticky="w")

    def _load_state(self) -> None:
        if not GUI_STATE_PATH.exists():
            return
        try:
            data = json.loads(GUI_STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return
        self.expression_var.set(data.get("expression", self.expression_var.get()))
        self.config_var.set(data.get("config_path", self.config_var.get()))
        self.output_var.set(data.get("output_path", self.output_var.get()))
        self.grid_size_var.set(str(data.get("grid_size", self.grid_size_var.get())))
        self.placement_only_var.set(bool(data.get("placement_only", self.placement_only_var.get())))
        self.dry_run_var.set(bool(data.get("dry_run", self.dry_run_var.get())))
        self.resume_var.set(bool(data.get("resume", self.resume_var.get())))

    def _save_state(self) -> None:
        GUI_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "expression": self.expression_var.get().strip(),
            "config_path": self.config_var.get().strip(),
            "output_path": self.output_var.get().strip(),
            "grid_size": self.grid_size_var.get().strip(),
            "placement_only": self.placement_only_var.get(),
            "dry_run": self.dry_run_var.get(),
            "resume": self.resume_var.get(),
        }
        GUI_STATE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _browse_config(self) -> None:
        selected = filedialog.askopenfilename(
            title="Choose calibration config",
            initialdir=str(PROJECT_ROOT / "config"),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if selected:
            self.config_var.set(selected)

    def _browse_output(self) -> None:
        selected = filedialog.asksaveasfilename(
            title="Choose Logicly output file",
            initialdir=str(PROJECT_ROOT),
            defaultextension=".logicly",
            filetypes=[("Logicly files", "*.logicly"), ("All files", "*.*")],
        )
        if selected:
            self.output_var.set(selected)

    def _load_expr_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Load expression file",
            initialdir=str(PROJECT_ROOT / "config" / "expressions"),
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not selected:
            return
        try:
            self.expression_var.set(Path(selected).read_text(encoding="utf-8").strip())
        except Exception as exc:
            messagebox.showerror("Load expression", str(exc))

    def _open_artifacts(self) -> None:
        BUILD_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(BUILD_DIR))

    def _open_config_file(self) -> None:
        path = self.config_var.get().strip()
        if not path:
            return
        os.startfile(path)

    def _clear_state(self) -> None:
        state_path = BUILD_DIR / "runtime-state.json"
        if state_path.exists():
            state_path.unlink()
            self._append_log(f"Deleted {state_path}\n")
        else:
            self._append_log("No runtime-state.json to delete\n")

    def _run_quick_calibrate(self) -> None:
        self._run_calibrate("quick")

    def _run_advanced_calibrate(self) -> None:
        self._run_calibrate("advanced")

    def _run_calibrate(self, mode: str) -> None:
        try:
            config_path = self._config_path()
        except ValueError as exc:
            messagebox.showerror("Config", str(exc))
            return
        args = [
            sys.executable,
            "-m",
            "windows_runner.main",
            "calibrate",
            "--config",
            config_path,
            "--mode",
            mode,
        ]
        self._run_interactive_calibration(mode.title(), args)

    def _run_preview(self) -> None:
        expr = self._expression()
        if not expr:
            return
        try:
            grid_size = self._grid_size()
        except ValueError as exc:
            messagebox.showerror("Grid size", str(exc))
            return
        args = [
            sys.executable,
            "-m",
            "cli.main",
            "preview",
            "--expr",
            expr,
            "--grid-size",
            grid_size,
        ]
        self._run_subprocess("Preview", args)

    def _run_build(self) -> None:
        expr = self._expression()
        if not expr:
            return
        try:
            config_path = self._config_path()
            grid_size = self._grid_size()
        except ValueError as exc:
            messagebox.showerror("Build settings", str(exc))
            return
        args = [
            sys.executable,
            "-m",
            "cli.main",
            "build",
            "--expr",
            expr,
            "--config",
            config_path,
            "--grid-size",
            grid_size,
        ]
        output_path = self.output_var.get().strip()
        if output_path:
            args.extend(["--output", output_path])
        if self.placement_only_var.get():
            args.append("--placement-only")
        if self.dry_run_var.get():
            args.append("--dry-run")
        if self.resume_var.get():
            args.append("--resume")
        self._run_subprocess("Build", args)

    def _expression(self) -> str:
        value = self.expression_var.get().strip()
        if not value:
            messagebox.showerror("Expression", "Expression is required.")
            return ""
        return value

    def _config_path(self) -> str:
        value = self.config_var.get().strip()
        if not value:
            raise ValueError("Missing config path")
        return value

    def _grid_size(self) -> str:
        value = self.grid_size_var.get().strip() or "24"
        try:
            int(value)
        except ValueError as exc:
            raise ValueError("Grid size must be an integer") from exc
        return value

    def _run_subprocess(self, label: str, args: list[str]) -> None:
        if self.running:
            messagebox.showinfo("Busy", "Another command is already running.")
            return
        self._save_state()
        self.running = True
        self._set_buttons_state("disabled")
        self.status_var.set(f"{label} running...")
        self._append_log(f"\n$ {' '.join(args)}\n")

        def worker() -> None:
            try:
                process = subprocess.Popen(
                    args,
                    cwd=PROJECT_ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                )
                assert process.stdout is not None
                for line in process.stdout:
                    self.log_queue.put(("log", line))
                code = process.wait()
                self.log_queue.put(("done", f"{label} finished with exit code {code}\n"))
                self.log_queue.put(("status", "Ready" if code == 0 else f"{label} failed"))
            except Exception as exc:
                self.log_queue.put(("done", f"{label} failed: {exc}\n"))
                self.log_queue.put(("status", f"{label} failed"))

        self.worker = threading.Thread(target=worker, daemon=True)
        self.worker.start()

    def _run_interactive_calibration(self, label: str, args: list[str]) -> None:
        if self.running:
            messagebox.showinfo("Busy", "Another command is already running.")
            return
        self._save_state()
        self._append_log(f"\n$ {' '.join(args)}\n")
        if os.name == "nt":
            try:
                subprocess.Popen(
                    args,
                    cwd=PROJECT_ROOT,
                    creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
                )
            except Exception as exc:
                messagebox.showerror(f"{label} Calibrate", str(exc))
                return
            self.status_var.set(f"{label} calibrate opened in a console")
            self._append_log(
                f"{label} calibration opened in a new console window. Follow the prompts there, then return to the GUI.\n"
            )
            messagebox.showinfo(
                f"{label} Calibrate",
                "Calibration was opened in a separate console window.\n"
                "Follow the prompts there, then return to the GUI when it finishes.",
            )
            return
        self._run_subprocess(f"{label} Calibrate", args)

    def _drain_log_queue(self) -> None:
        while True:
            try:
                kind, payload = self.log_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self._append_log(payload)
            elif kind == "done":
                self._append_log(payload)
                self.running = False
                self._set_buttons_state("normal")
            elif kind == "status":
                self.status_var.set(payload)
        self.after(100, self._drain_log_queue)

    def _append_log(self, text: str) -> None:
        self.log_text.insert("end", text)
        self.log_text.see("end")

    def _set_buttons_state(self, state: str) -> None:
        self.quick_calibrate_button.configure(state=state)
        self.advanced_calibrate_button.configure(state=state)
        self.preview_button.configure(state=state)
        self.build_button.configure(state=state)

    def _on_close(self) -> None:
        if self.running:
            if not messagebox.askyesno("Exit", "A command is still running. Close the window anyway?"):
                return
        self._save_state()
        self.destroy()


def main() -> int:
    app = LogiclyBuilderGui()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
