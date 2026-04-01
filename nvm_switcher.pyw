import queue
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk


CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VERSION_RE = re.compile(r"^\d+(?:\.\d+){1,2}$")
LIST_VERSION_RE = re.compile(r"(\d+(?:\.\d+){1,2})")


@dataclass
class NvmState:
    nvm_version: str
    active_node: str
    versions: list[str]
    current_version: str | None


def run_command(*args: str) -> str:
    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip()).strip()
    if result.returncode != 0:
        raise RuntimeError(output or f"Command failed: {' '.join(args)}")
    return output


def normalize_version(version: str) -> tuple[int, ...]:
    parts = [int(part) for part in version.split(".")]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def parse_nvm_list(output: str) -> tuple[list[str], str | None]:
    versions: list[str] = []
    current_version = None

    for line in output.splitlines():
        match = LIST_VERSION_RE.search(line)
        if not match:
            continue
        version = match.group(1)
        versions.append(version)
        if "*" in line:
            current_version = version

    unique_versions = sorted(set(versions), key=normalize_version, reverse=True)
    return unique_versions, current_version


def detect_active_node() -> str:
    if shutil.which("node"):
        try:
            return run_command("node", "-v").lstrip("v")
        except RuntimeError:
            pass

    current_output = run_command("nvm", "current").strip()
    if "No current version" in current_output:
        return ""

    match = LIST_VERSION_RE.search(current_output)
    if match:
        return match.group(1)

    return ""


def explain_error(message: str) -> str:
    if "Access is denied" in message:
        return (
            f"{message}\n\n"
            "nvm-windows needs administrator permission to update the Node symlink on this machine.\n"
            "Please start the launcher as administrator and try again."
        )
    return message


def query_state() -> NvmState:
    nvm_version = run_command("nvm", "version")
    versions_output = run_command("nvm", "list")
    active_node = detect_active_node()
    versions, current_version = parse_nvm_list(versions_output)
    return NvmState(
        nvm_version=nvm_version,
        active_node=active_node,
        versions=versions,
        current_version=current_version,
    )


class NvmSwitcherApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("NVM Node Version Switcher")
        self.geometry("860x560")
        self.minsize(760, 500)

        self.ui_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.version_items: list[str] = []
        self.busy = False

        self.status_var = tk.StringVar(value="Ready")
        self.active_node_var = tk.StringVar(value="-")
        self.nvm_version_var = tk.StringVar(value="-")
        self.current_version_var = tk.StringVar(value="-")
        self.count_var = tk.StringVar(value="0")
        self.install_var = tk.StringVar()

        self._build_ui()
        self.after(120, self._drain_ui_queue)
        self.refresh_state()

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        header = ttk.Frame(root)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        header.columnconfigure(1, weight=1)

        ttk.Label(header, text="NVM Node Version Switcher", font=("Segoe UI", 16, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(header, textvariable=self.status_var, foreground="#0b5cad").grid(row=0, column=1, sticky="e")

        list_frame = ttk.LabelFrame(root, text="Installed Versions", padding=12)
        list_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        self.version_list = tk.Listbox(
            list_frame,
            activestyle="none",
            exportselection=False,
            font=("Consolas", 11),
        )
        self.version_list.grid(row=0, column=0, sticky="nsew")
        self.version_list.bind("<Double-Button-1>", lambda _: self.use_selected_version())

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.version_list.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.version_list.configure(yscrollcommand=scrollbar.set)

        controls = ttk.Frame(list_frame)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        controls.columnconfigure((0, 1), weight=1)

        self.refresh_button = ttk.Button(controls, text="Refresh", command=self.refresh_state)
        self.refresh_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.use_button = ttk.Button(controls, text="Use Selected", command=self.use_selected_version)
        self.use_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        info_frame = ttk.Frame(root)
        info_frame.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        info_frame.columnconfigure(0, weight=1)
        info_frame.rowconfigure(2, weight=1)

        summary = ttk.LabelFrame(info_frame, text="Current State", padding=12)
        summary.grid(row=0, column=0, sticky="ew")
        summary.columnconfigure(1, weight=1)

        summary_rows = [
            ("Active Node", self.active_node_var),
            ("NVM Version", self.nvm_version_var),
            ("Marked Current", self.current_version_var),
            ("Installed Count", self.count_var),
        ]

        for index, (label, variable) in enumerate(summary_rows):
            ttk.Label(summary, text=f"{label}:").grid(row=index, column=0, sticky="w", padx=(0, 12), pady=4)
            ttk.Label(summary, textvariable=variable).grid(row=index, column=1, sticky="w", pady=4)

        install_frame = ttk.LabelFrame(info_frame, text="Install Version", padding=12)
        install_frame.grid(row=1, column=0, sticky="ew", pady=12)
        install_frame.columnconfigure(0, weight=1)

        ttk.Entry(install_frame, textvariable=self.install_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.install_button = ttk.Button(install_frame, text="Install", command=self.install_version)
        self.install_button.grid(row=0, column=1, sticky="ew")
        ttk.Label(
            install_frame,
            text="Example: 18.17.0 or 22.21.1",
            foreground="#666666",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        log_frame = ttk.LabelFrame(info_frame, text="Output", padding=12)
        log_frame.grid(row=2, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, height=14, wrap="word", state="disabled", font=("Consolas", 10))
        self.log_text.grid(row=0, column=0, sticky="nsew")

        log_scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scrollbar.set)

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.refresh_button.configure(state=state)
        self.use_button.configure(state=state)
        self.install_button.configure(state=state)
        if status:
            self.status_var.set(status)

    def _log(self, message: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                event_type, payload = self.ui_queue.get_nowait()
            except queue.Empty:
                break

            if event_type == "success":
                callback, result = payload
                callback(result)
            elif event_type == "error":
                message = explain_error(str(payload))
                self._log(message)
                self.status_var.set("Operation failed")
                self._set_busy(False)
                messagebox.showerror("NVM Switcher", message)

        self.after(120, self._drain_ui_queue)

    def _run_async(self, status: str, worker, on_success) -> None:
        if self.busy:
            return

        self._set_busy(True, status)
        self._log(status)

        def runner() -> None:
            try:
                result = worker()
            except Exception as exc:  # pragma: no cover - UI path
                self.ui_queue.put(("error", str(exc)))
                return

            self.ui_queue.put(("success", (on_success, result)))

        threading.Thread(target=runner, daemon=True).start()

    def _apply_state(self, state: NvmState) -> None:
        self.version_items = state.versions
        self.version_list.delete(0, "end")

        for version in state.versions:
            marker_version = state.active_node or state.current_version
            marker = "  [current]" if version == marker_version else ""
            self.version_list.insert("end", f"{version}{marker}")

        selected_version = state.active_node or state.current_version
        if selected_version in state.versions:
            index = state.versions.index(selected_version)
            self.version_list.selection_set(index)
            self.version_list.activate(index)

        self.active_node_var.set(state.active_node or "Not available")
        self.nvm_version_var.set(state.nvm_version or "-")
        self.current_version_var.set(state.current_version or "Not set")
        self.count_var.set(str(len(state.versions)))
        self.status_var.set("Ready")
        self._set_busy(False)

        if not state.versions:
            self._log("No installed Node versions were found in nvm.")

    def refresh_state(self) -> None:
        self._run_async(
            "Refreshing nvm state...",
            query_state,
            self._on_refresh_complete,
        )

    def _on_refresh_complete(self, state: NvmState) -> None:
        self._apply_state(state)
        active_node = state.active_node or "Not available"
        self._log(f"Loaded {len(state.versions)} installed versions. Active Node: {active_node}")

    def _get_selected_version(self) -> str | None:
        selection = self.version_list.curselection()
        if not selection:
            return None
        return self.version_items[selection[0]]

    def use_selected_version(self) -> None:
        version = self._get_selected_version()
        if not version:
            messagebox.showwarning("NVM Switcher", "Select a Node version first.")
            return

        def worker():
            output = run_command("nvm", "use", version)
            state = query_state()
            return version, output, state

        self._run_async(
            f"Switching to Node {version}...",
            worker,
            self._on_use_complete,
        )

    def _on_use_complete(self, result) -> None:
        version, output, state = result
        self._apply_state(state)
        self._log(output or f"Switched to Node {version}.")
        if state.active_node == version:
            self.status_var.set(f"Using Node {version}")
        else:
            self.status_var.set("Switch finished, verify output")

    def install_version(self) -> None:
        version = self.install_var.get().strip()
        if not VERSION_RE.match(version):
            messagebox.showwarning("NVM Switcher", "Enter a valid Node version, for example 18.17.0.")
            return

        def worker():
            output = run_command("nvm", "install", version)
            state = query_state()
            return version, output, state

        self._run_async(
            f"Installing Node {version}...",
            worker,
            self._on_install_complete,
        )

    def _on_install_complete(self, result) -> None:
        version, output, state = result
        self._apply_state(state)
        self.install_var.set("")
        self._log(output or f"Installed Node {version}.")
        self.status_var.set(f"Installed Node {version}")


if __name__ == "__main__":
    app = NvmSwitcherApp()
    app.mainloop()
