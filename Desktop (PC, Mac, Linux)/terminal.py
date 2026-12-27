import tkinter as tk
from tkinter import font
import os
import sys
import subprocess
import time
import json
import py_compile
import shutil
import threading
import urllib.request

VERSION = "2.2"
VERSION_URL = "https://raw.githubusercontent.com/TurfClemberg/Clemberg-Halo-1/main/version.json"


def parse_ver(v):
    """Converts a version string like '2.0' or '2.2.0' into a comparable tuple."""
    parts = [int(x) for x in str(v).strip().split(".") if x.isdigit()]
    return tuple(parts)


class ClembergCoreApp:
    def __init__(self):
        self.root = tk.Tk()
        self.version = VERSION
        self.root.title(f"Clemberg Modulable v{self.version}")
        
        # --- THE MASTER STYLING ---
        self.root.overrideredirect(True)
        
        # Pull screen metrics dynamically for true fullscreen execution
        self.screen_width = self.root.winfo_screenwidth()
        self.screen_height = self.root.winfo_screenheight()
        self.root.geometry(f"{self.screen_width}x{self.screen_height}+0+0")
        self.root.configure(bg="black")
        
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.is_fullscreen = True
        self.prev_dir = os.getcwd()
        self.in_ec = False
        self.ec_file = None
        self.pending_update = None  # Holds (remote_ver, download_url) while waiting for y/n
        
        self.terminal_font = font.Font(family="Courier", size=13, weight="bold")
        self.logo_font = font.Font(family="Courier", size=48, weight="bold")
        self.logo_sub_font = font.Font(family="Courier", size=40, weight="bold")
        
        # --- TIER 1: THE STATUS BAR FRAME ---
        self.status_frame = tk.Frame(self.root, bg="black", padx=15, pady=10)
        self.status_frame.pack(side="top", fill="x")
        
        self.title_label = tk.Label(
            self.status_frame, 
            text=f"CLEMBERG MODULABLE v{self.version}", 
            fg="#00E5FF", 
            bg="black", 
            font=self.terminal_font
        )
        self.title_label.grid(row=0, column=0, sticky="w")
        
        current_date = time.strftime("%d %B %Y")
        current_time = time.strftime("%H:%M:%S")
        self.time_label = tk.Label(
            self.status_frame, 
            text=f"Date: {current_date}  │  Time: {current_time}", 
            fg="#00E5FF", 
            bg="black", 
            font=self.terminal_font
        )
        self.time_label.grid(row=0, column=1, sticky="e")
        
        self.status_frame.grid_columnconfigure(0, weight=1)
        self.status_frame.grid_columnconfigure(1, weight=1)
        
        for widget in [self.status_frame, self.title_label, self.time_label]:
            widget.bind("<Button-1>", self.start_window_drag)
            widget.bind("<B1-Motion>", self.execute_window_drag)
        
        self.top_divider = tk.Frame(self.root, height=1, bg="#002FB3")
        self.top_divider.pack(side="top", fill="x")
        
        # --- TIER 3: THE COMMAND LINE FRAME ---
        self.input_frame = tk.Frame(self.root, bg="black", padx=15, pady=12)
        self.input_frame.pack(side="bottom", fill="x")
        
        self.bottom_divider = tk.Frame(self.root, height=1, bg="#002FB3")
        self.bottom_divider.pack(side="bottom", fill="x")
        
        self.prompt = tk.Label(self.input_frame, text="> ", fg="#555555", bg="black", font=self.terminal_font)
        self.prompt.pack(side="left")
        
        self.entry = tk.Entry(
            self.input_frame, 
            bg="black", 
            fg="white", 
            insertbackground="#555555", 
            font=self.terminal_font, 
            bd=0, 
            highlightthickness=0
        )
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.focus_set()
        
        # --- TIER 2: THE MAIN CONTAINER VIEWPORT ---
        self.center_container = tk.Frame(self.root, bg="black")
        self.center_container.pack(expand=True, fill="both")
        
        self.logo_canvas = tk.Canvas(self.center_container, bg="black", bd=0, highlightthickness=0)
        self.logo_canvas.pack(expand=True, fill="both")
        
        self.output_zone = tk.Text(
            self.center_container, 
            bg="black", 
            fg="white", 
            font=self.terminal_font, 
            bd=0, 
            highlightthickness=0,
            padx=15,
            pady=15,
            state="disabled"
        )

        # --- BUILT-IN EC (EDIT CONTENTS) TUI FRAME (HIDDEN UNTIL CALLED) ---
        self.ec_frame = tk.Frame(self.center_container, bg="black")
        
        self.ec_header = tk.Label(
            self.ec_frame,
            text="  CLEMBERG EC v1.0",
            bg="#002FB3",
            fg="white",
            font=self.terminal_font,
            anchor="w",
            padx=10,
            pady=4
        )
        self.ec_header.pack(side="top", fill="x")
        
        self.ec_editor = tk.Text(
            self.ec_frame,
            bg="black",
            fg="white",
            insertbackground="#00E5FF",
            font=self.terminal_font,
            bd=0,
            highlightthickness=0,
            padx=15,
            pady=12,
            undo=True
        )
        self.ec_editor.pack(expand=True, fill="both")
        
        self.ec_status = tk.Label(
            self.ec_frame,
            text="  [Ready]",
            bg="black",
            fg="#11FF00",
            font=self.terminal_font,
            anchor="w",
            padx=10,
            pady=2
        )
        self.ec_status.pack(side="bottom", fill="x")
        
        self.ec_bar = tk.Frame(self.ec_frame, bg="#002FB3", padx=10, pady=4)
        self.ec_bar.pack(side="bottom", fill="x")
        
        tk.Label(
            self.ec_bar,
            text="^S Save (Write Out)    ^X Exit    ^Z Undo    ^Y Redo",
            bg="#002FB3",
            fg="white",
            font=self.terminal_font
        ).pack(side="left")
        
        self.ec_editor.bind("<Control-s>", self.ec_save)
        self.ec_editor.bind("<Control-S>", self.ec_save)
        self.ec_editor.bind("<Control-x>", self.ec_exit)
        self.ec_editor.bind("<Control-X>", self.ec_exit)
        
        self.root.update()
        self.draw_vector_logo()
        
        self.entry.bind("<Return>", self.route_input)
        self.root.bind("<Escape>", self.handle_escape)
        
        self.COMMAND_MAP = {
            "list contents":        self.cmd_list_contents,
            "make folder":          self.cmd_make_folder,
            "make file":            self.cmd_make_file,
            "remove":               self.cmd_purge_sector,
            "print working area":   self.cmd_print_working_area,
            "change working area":  self.cmd_change_working_area,
            "show contents":        self.cmd_show_contents,
            "edit contents":        self.cmd_edit_contents,
            "lock":                 self.cmd_lock,
            "unlock":               self.cmd_unlock,
            "clear":                self.cmd_clear_screen,
            "toggle":               self.cmd_toggle_mode,
            "update":               self.cmd_update,
            "help":                 self.cmd_help,
            
            "lc":                   self.cmd_list_contents,
            "mkfol":                self.cmd_make_folder,
            "mkfil":                self.cmd_make_file,
            "rm":                   self.cmd_purge_sector,
            "pwa":                  self.cmd_print_working_area,
            "cwa":                  self.cmd_change_working_area,
            "sc":                   self.cmd_show_contents,
            "ec":                   self.cmd_edit_contents,
            "lk":                   self.cmd_lock,
            "unlk":                 self.cmd_unlock,
            "cls":                  self.cmd_clear_screen,
            "upd":                  self.cmd_update,
            "h":                    self.cmd_help
        }

        self.HELP_DOCS = {
            "list contents": {
                "aliases": "lc",
                "syntax": "list contents | lc",
                "desc": "Lists all files and folders in the current directory."
            },
            "make folder": {
                "aliases": "mkfol",
                "syntax": "make folder <name> | mkfol <name>",
                "desc": "Creates a new directory in the current working area."
            },
            "make file": {
                "aliases": "mkfil",
                "syntax": "make file <name.ext> | mkfil <name.ext>",
                "desc": "Creates a new empty file on disk."
            },
            "remove": {
                "aliases": "rm",
                "syntax": "remove <name> | rm <name>",
                "desc": "Deletes a file or an empty directory."
            },
            "print working area": {
                "aliases": "pwa",
                "syntax": "print working area | pwa",
                "desc": "Displays the full path of the active directory."
            },
            "change working area": {
                "aliases": "cwa",
                "syntax": "cwa <path | .. | ->",
                "desc": "Changes directory. Supports spaces and '-' to go back."
            },
            "show contents": {
                "aliases": "sc",
                "syntax": "show contents <file> | sc <file>",
                "desc": "Displays the text contents of a file inside the terminal."
            },
            "edit contents": {
                "aliases": "ec",
                "syntax": "edit contents <file> | ec <file>",
                "desc": "Opens the built-in TUI text editor (Ctrl+S save, Ctrl+X exit)."
            },
            "lock": {
                "aliases": "lk",
                "syntax": "lock | lk",
                "desc": "Simulates wrapping data inside a five-part JWE container."
            },
            "unlock": {
                "aliases": "unlk",
                "syntax": "unlock | unlk",
                "desc": "Simulates verifying and decrypting a JWE container."
            },
            "clear": {
                "aliases": "cls",
                "syntax": "clear | cls",
                "desc": "Clears all text from the terminal output viewport."
            },
            "toggle": {
                "aliases": "none",
                "syntax": "toggle",
                "desc": "Switches between borderless fullscreen and windowed mode (900x600)."
            },
            "update": {
                "aliases": "upd",
                "syntax": "update | upd",
                "desc": "Checks GitHub for a newer terminal.py release and installs it."
            },
            "help": {
                "aliases": "h",
                "syntax": "help [command] | h [command]",
                "desc": "Lists all commands or shows syntax/details for a specific command."
            }
        }
        
        self.is_boot_state = True
        self.update_live_clock()

        # Run silent background update check shortly after boot
        self.root.after(1500, lambda: self.start_update_check(silent=True))

    # --- INLINE TUI AUTO-UPDATER ---
    def _set_version_display(self, new_ver):
        """Updates the top-left status bar and window title immediately."""
        self.version = str(new_ver).strip()
        self.root.title(f"Clemberg Modulable v{self.version}")
        self.title_label.config(text=f"CLEMBERG MODULABLE v{self.version}")

    def start_update_check(self, silent=False):
        threading.Thread(
            target=self._check_update_worker,
            args=(silent,),
            daemon=True
        ).start()

    def _check_update_worker(self, silent):
        try:
            bust = f"?t={int(time.time())}"
            req = urllib.request.Request(
                VERSION_URL + bust,
                headers={"User-Agent": f"ClembergCore/{self.version}", "Cache-Control": "no-cache"}
            )
            with urllib.request.urlopen(req, timeout=4) as res:
                data = json.loads(res.read().decode("utf-8"))
        except Exception as e:
            if not silent:
                self.root.after(
                    0,
                    lambda err=e: self.print_log_line(
                        f"[-] Update check failed (offline or invalid URL): {err}",
                        "#FF0000"
                    )
                )
            return

        remote_ver = str(data.get("version", self.version)).strip()
        download_url = data.get("desktop_url", "").strip()

        if parse_ver(remote_ver) <= parse_ver(self.version) or not download_url:
            if not silent:
                self.root.after(
                    0,
                    lambda: self.print_log_line(
                        f"[UPDATE] Already on the latest version (v{self.version}).",
                        "#11FF00"
                    )
                )
            return

        self.root.after(0, lambda: self._show_update_tui(remote_ver, download_url))

    def _show_update_tui(self, remote_ver, download_url):
        if self.is_boot_state:
            self.transition_to_terminal()

        self.pending_update = (remote_ver, download_url)
        border = "─" * 52
        self.print_log_line("", "white")
        self.print_log_line(f"┌{border}┐", "#00E5FF")
        self.print_log_line(f"│  {'CLEMBERG UPDATE AVAILABLE':<48}  │", "#00E5FF")
        self.print_log_line(f"├{border}┤", "#002FB3")
        self.print_log_line(f"│  Current Version : v{self.version:<29}  │", "white")
        self.print_log_line(f"│  Latest Version  : v{remote_ver:<29}  │", "#11FF00")
        self.print_log_line(f"│  Backup File     : terminal.py.bak                 │", "white")
        self.print_log_line(f"├{border}┤", "#002FB3")
        self.print_log_line(f"│  Install now & auto-restart?  [ y / n ]            │", "#00E5FF")
        self.print_log_line(f"└{border}┘", "#00E5FF")
        self.entry.focus_set()

    def _download_and_apply_update(self, remote_ver, download_url):
        script_path = os.path.abspath(__file__)
        tmp_path = script_path + ".tmp"
        bak_path = script_path + ".bak"
        try:
            bust = f"?t={int(time.time())}"
            req = urllib.request.Request(
                download_url + bust,
                headers={"User-Agent": f"ClembergCore/{self.version}", "Cache-Control": "no-cache"}
            )
            with urllib.request.urlopen(req, timeout=10) as res:
                new_code = res.read()
            with open(tmp_path, "wb") as f:
                f.write(new_code)

            # Ensure downloaded file is valid Python before replacing
            py_compile.compile(tmp_path, doraise=True)

            shutil.copy2(script_path, bak_path)
            os.replace(tmp_path, script_path)

            def _finish():
                self._set_version_display(remote_ver)
                self.print_log_line(
                    f"[SUCCESS] Updated to v{remote_ver}! Restarting in 1s...",
                    "#11FF00"
                )
                self.root.after(1000, self._restart_app)

            self.root.after(0, _finish)
        except Exception as e:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            self.root.after(
                0,
                lambda err=e: self.print_log_line(
                    f"[-] Update failed; original file kept safe: {err}",
                    "#FF0000"
                )
            )

    def _restart_app(self):
        script_path = os.path.abspath(__file__)
        subprocess.Popen([sys.executable, script_path])
        self.root.destroy()

    def cmd_update(self, args):
        self.print_log_line(f"[UPDATE] Checking for updates (current: v{self.version})...", "#00E5FF")
        self.start_update_check(silent=False)

    # --- UI & CORE ---
    def handle_escape(self, event=None):
        if self.in_ec:
            self.ec_exit()
        else:
            self.root.destroy()

    def draw_vector_logo(self):
        """Draws a clean, solid cobalt blue rectangle layout block with white typography centered inside."""
        cw = self.logo_canvas.winfo_width()
        ch = self.logo_canvas.winfo_height()
        
        cx = cw // 2
        cy = ch // 2
        
        box_width = 500
        box_height = 180
        
        x1 = cx - (box_width // 2)
        y1 = cy - (box_height // 2)
        x2 = cx + (box_width // 2)
        y2 = cy + (box_height // 2)
        
        self.logo_canvas.create_rectangle(
            x1, y1, x2, y2, 
            fill="#0339ff", 
            outline="#0339ff", 
            width=0
        )
        
        self.logo_canvas.create_text(
            cx, cy - 25, 
            text="Clemberg", 
            fill="white", 
            font=self.logo_font, 
            anchor="center"
        )
        self.logo_canvas.create_text(
            cx, cy + 35, 
            text="Modulable", 
            fill="white", 
            font=self.logo_sub_font, 
            anchor="center"
        )

    def transition_to_terminal(self):
        if self.is_boot_state:
            self.logo_canvas.pack_forget()
            self.output_zone.pack(expand=True, fill="both")
            self.is_boot_state = False
            self.cmd_print_working_area(None)

    def update_live_clock(self):
        current_date = time.strftime("%d %B %Y")
        current_time = time.strftime("%H:%M:%S")
        self.time_label.config(text=f"Date: {current_date}  │  Time: {current_time}")
        self.root.after(1000, self.update_live_clock)

    def start_window_drag(self, event):
        if not self.is_fullscreen:
            return
        self.drag_start_x = event.x
        self.drag_start_y = event.y

    def execute_window_drag(self, event):
        if not self.is_fullscreen:
            return
        delta_x = event.x - self.drag_start_x
        delta_y = event.y - self.drag_start_y
        new_x = self.root.winfo_x() + delta_x
        new_y = self.root.winfo_y() + delta_y
        self.root.geometry(f"+{new_x}+{new_y}")

    def print_log_line(self, text, color="white"):
        self.output_zone.config(state="normal")
        tag_name = f"color_{color}"
        self.output_zone.tag_config(tag_name, foreground=color)
        self.output_zone.insert(tk.END, text + "\n", tag_name)
        self.output_zone.see(tk.END)
        self.output_zone.config(state="disabled")

    def route_input(self, event):
        if self.in_ec:
            return

        raw_string = self.entry.get()
        self.entry.delete(0, tk.END)
        cleaned = raw_string.strip()

        # Handle inline TUI update confirmation
        if self.pending_update:
            answer = cleaned.lower()
            remote_ver, download_url = self.pending_update
            self.print_log_line(f"> {raw_string}", "white")
            if answer in ("y", "yes"):
                self.pending_update = None
                self.print_log_line(f"[UPDATE] Downloading v{remote_ver}...", "#00E5FF")
                threading.Thread(
                    target=self._download_and_apply_update,
                    args=(remote_ver, download_url),
                    daemon=True
                ).start()
            elif answer in ("n", "no"):
                self.pending_update = None
                self.print_log_line("[UPDATE] Update skipped. Run 'update' anytime to install.", "white")
            else:
                self.print_log_line("[-] Please type 'y' to install or 'n' to skip.", "#FF0000")
            return
        
        words = cleaned.split()
        if not words:
            return
            
        if self.is_boot_state:
            self.transition_to_terminal()
            
        self.print_log_line(f"> {raw_string}", "white")
        
        if len(words) >= 3:
            three_word_test = f"{words[0]} {words[1]} {words[2]}".lower()
            if three_word_test in self.COMMAND_MAP:
                self.COMMAND_MAP[three_word_test](words[3:])
                return

        if len(words) >= 2:
            two_word_test = f"{words[0]} {words[1]}".lower()
            if two_word_test in self.COMMAND_MAP:
                self.COMMAND_MAP[two_word_test](words[2:])
                return
                
        one_word_test = words[0].lower()
        if one_word_test in self.COMMAND_MAP:
            self.COMMAND_MAP[one_word_test](words[1:])
        else:
            self.print_log_line(f"[-] Input matrix unmapped: '{words[0]}'. Type 'help' for commands.", "#FF0000")

    def cmd_help(self, args):
        if not args:
            self.print_log_line("[HELP] Available Commands:", "#00E5FF")
            self.print_log_line(f"    {'COMMAND (ALIAS)':<28} {'SYNTAX':<36} {'DESCRIPTION'}", "#00E5FF")
            self.print_log_line(f"    {'-'*95}", "#002FB3")
            for cmd, info in self.HELP_DOCS.items():
                label = f"{cmd} ({info['aliases']})" if info['aliases'] != "none" else cmd
                self.print_log_line(f"    {label:<28} {info['syntax']:<36} {info['desc']}", "white")
            self.print_log_line("[TIP] Type 'help <command>' for details on a specific command.", "#00E5FF")
            return

        query = " ".join(args).lower()
        target_cmd = None

        if query in self.HELP_DOCS:
            target_cmd = query
        elif query in self.COMMAND_MAP:
            func = self.COMMAND_MAP[query]
            for name, mapped_func in self.COMMAND_MAP.items():
                if mapped_func == func and name in self.HELP_DOCS:
                    target_cmd = name
                    break

        if target_cmd:
            info = self.HELP_DOCS[target_cmd]
            self.print_log_line(f"[HELP] {target_cmd.upper()}", "#00E5FF")
            self.print_log_line(f"    {'-'*50}", "#002FB3")
            self.print_log_line(f"    Alias(es):   {info['aliases']}", "white")
            self.print_log_line(f"    Syntax:      {info['syntax']}", "white")
            self.print_log_line(f"    Description: {info['desc']}", "white")
        else:
            self.print_log_line(f"[-] No help entry found for '{query}'. Type 'help' to see all commands.", "#FF0000")

    def cmd_list_contents(self, args):
        self.print_log_line("[+] Interrogating active directory track indices...", "#00E5FF")
        try:
            items = os.listdir('.')
            if not items:
                self.print_log_line("    [Sector Empty]", "white")
                return
            
            self.print_log_line(f"    {'ALLOCATED ASSETS':<30} {'TYPE':<10}", "#00E5FF")
            self.print_log_line(f"    {'-'*40}", "#002FB3")
            for item in items:
                item_type = "DIR" if os.path.isdir(item) else "FILE"
                self.print_log_line(f"    {item:<30} {item_type:<10}", "white")
        except Exception as e:
            self.print_log_line(f"[-] Index scan failed: {e}", "#FF0000")

    def cmd_print_working_area(self, args):
        try:
            self.print_log_line(f"[AREA] Active Path: {os.getcwd()}", "white")
        except Exception as e:
            self.print_log_line(f"[-] Path query failed: {e}", "#FF0000")

    def cmd_change_working_area(self, args):
        if not args:
            self.print_log_line("[-] Target area missing. Usage: cwa [path / .. / -]", "#FF0000")
            return
        target = " ".join(args).strip().strip('"').strip("'")
        current_dir = os.getcwd()
        
        if target == "-":
            if not self.prev_dir or not os.path.isdir(self.prev_dir):
                self.print_log_line("[-] No previous working area recorded.", "#FF0000")
                return
            target = self.prev_dir

        try:
            os.chdir(target)
            self.prev_dir = current_dir
            self.print_log_line(f"[SUCCESS] Context shifted. New Path: {os.getcwd()}", "#00E5FF")
        except Exception as e:
            self.print_log_line(f"[-] Navigation aborted. Sector unreachable: {e}", "#FF0000")

    def cmd_show_contents(self, args):
        if not args:
            self.print_log_line("[-] File asset missing. Usage: sc [filename]", "#FF0000")
            return
        target = " ".join(args).strip().strip('"').strip("'")
        if not os.path.exists(target):
            self.print_log_line(f"[-] File not found: '{target}'", "#FF0000")
            return
        if os.path.isdir(target):
            self.print_log_line(f"[-] Cannot show contents of '{target}': is a directory.", "#FF0000")
            return
        try:
            with open(target, 'r', encoding='utf-8') as f:
                content = f.read()
            self.print_log_line(f"[SC] --- {target} ---", "#00E5FF")
            if content:
                for line in content.splitlines():
                    self.print_log_line(line, "white")
            else:
                self.print_log_line("    [File Empty]", "white")
            self.print_log_line(f"[END] {'-'*30}", "#002FB3")
        except UnicodeDecodeError:
            self.print_log_line(f"[-] Cannot display '{target}': binary or non-UTF-8 file.", "#FF0000")
        except Exception as e:
            self.print_log_line(f"[-] Read failed: {e}", "#FF0000")

    def cmd_edit_contents(self, args):
        if not args:
            self.print_log_line("[-] File asset label required. Usage: ec [filename.txt]", "#FF0000")
            return
        target = " ".join(args).strip().strip('"').strip("'")
        if os.path.isdir(target):
            self.print_log_line(f"[-] Cannot edit '{target}': is a directory.", "#FF0000")
            return

        content = ""
        is_new = not os.path.exists(target)
        if not is_new:
            try:
                with open(target, 'r', encoding='utf-8') as f:
                    content = f.read()
            except UnicodeDecodeError:
                self.print_log_line(f"[-] Cannot open '{target}': binary or non-UTF-8 file.", "#FF0000")
                return
            except Exception as e:
                self.print_log_line(f"[-] Failed to open '{target}': {e}", "#FF0000")
                return

        self.in_ec = True
        self.ec_file = target
        self.ec_header.config(text=f"  CLEMBERG EC v1.0   │   File: {target}" + (" [NEW]" if is_new else ""))
        self.ec_status.config(
            text="  [New file - Ctrl+S to save, Ctrl+X to exit]" if is_new else "  [Loaded - Ctrl+S to save, Ctrl+X to exit]",
            fg="#00E5FF"
        )
        
        self.ec_editor.delete("1.0", tk.END)
        self.ec_editor.insert("1.0", content)
        self.ec_editor.edit_reset()
        
        self.output_zone.pack_forget()
        self.input_frame.pack_forget()
        self.bottom_divider.pack_forget()
        self.ec_frame.pack(expand=True, fill="both")
        self.ec_editor.focus_set()

    def ec_save(self, event=None):
        if not self.in_ec or not self.ec_file:
            return "break"
        try:
            text = self.ec_editor.get("1.0", "end-1c")
            with open(self.ec_file, 'w', encoding='utf-8') as f:
                f.write(text)
            line_count = len(text.splitlines()) if text else 0
            self.ec_status.config(
                text=f"  [SAVED] Wrote {line_count} line(s) to '{self.ec_file}'.",
                fg="#11FF00"
            )
        except Exception as e:
            self.ec_status.config(text=f"  [ERROR] Save failed: {e}", fg="#FF0000")
        return "break"

    def ec_exit(self, event=None):
        if not self.in_ec:
            return "break"
        closed_file = self.ec_file
        self.in_ec = False
        self.ec_file = None
        
        self.ec_frame.pack_forget()
        self.input_frame.pack(side="bottom", fill="x")
        self.bottom_divider.pack(side="bottom", fill="x")
        self.output_zone.pack(expand=True, fill="both")
        
        self.print_log_line(f"[EC] Closed editor for '{closed_file}'.", "#00E5FF")
        self.entry.focus_set()
        return "break"

    def cmd_make_folder(self, args):
        if not args:
            self.print_log_line("[-] Folder allocation label required. Usage: mkfol [name]", "#00E5FF")
            return
        try:
            os.mkdir(args[0])
            self.print_log_line(f"[SUCCESS] Directory partition '{args[0]}' provisioned.", "#00E5FF")
        except Exception as e:
            self.print_log_line(f"[-] Allocation failure: {e}", "#FF0000")

    def cmd_make_file(self, args):
        if not args:
            self.print_log_line("[-] File asset label required. Usage: mkfil [name.txt]", "#00E5FF")
            return
        try:
            with open(args[0], 'w') as f:
                pass
            self.print_log_line(f"[SUCCESS] Blank asset sector '{args[0]}' written to disk.", "#00E5FF")
        except Exception as e:
            self.print_log_line(f"[-] Storage write failure: {e}", "#FF0000")

    def cmd_purge_sector(self, args):
        if not args:
            self.print_log_line("[-] Purge target missing. Usage: rm [name]", "#FF0000")
            return
        target = args[0]
        try:
            if os.path.isdir(target):
                os.rmdir(target)
                self.print_log_line(f"[SUCCESS] Directory sector '{target}' permanently wiped.", "#00E5FF")
            else:
                os.remove(target)
                self.print_log_line(f"[SUCCESS] File asset '{target}' completely cleared from disk.", "#00E5FF")
        except Exception as e:
            self.print_log_line(f"[-] Deletion sequence aborted: {e}", "#FF0000")

    def cmd_lock(self, args):
        self.print_log_line("[INIT] Spawning ephemeral cryptographic matrix...", "#00E5FF")
        self.print_log_line("[SUCCESS] Data wrapped securely inside five-part JWE token container.", "#11FF00")

    def cmd_unlock(self, args):
        self.print_log_line("[INIT] Reading target token verification tags...", "#00E5FF")
        self.print_log_line("[SUCCESS] Decryption matrix clear. Integrity authentic.", "#11FF00")

    def cmd_clear_screen(self, args):
        self.output_zone.config(state="normal")
        self.output_zone.delete("1.0", tk.END)
        self.output_zone.config(state="disabled")

    def cmd_toggle_mode(self, args):
        self.is_fullscreen = not self.is_fullscreen
        if self.is_fullscreen:
            self.root.overrideredirect(True)
            self.root.geometry(f"{self.screen_width}x{self.screen_height}+0+0")
            self.print_log_line("[MODE] Switched to borderless fullscreen.", "#00E5FF")
        else:
            w, h = 900, 600
            x = (self.screen_width - w) // 2
            y = (self.screen_height - h) // 2
            self.root.overrideredirect(False)
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.root.resizable(True, True)
            self.print_log_line("[MODE] Switched to windowed (900x600).", "#00E5FF")
        
        self.root.after(50, self.entry.focus_set)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = ClembergCoreApp()
    app.run()
