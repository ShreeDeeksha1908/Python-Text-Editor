
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, colorchooser, font
import hashlib
import json
import os
import queue
import threading

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None


class FileManager:
    """Handles opening, saving and creating text files."""

    def __init__(self):
        self.current_file = None

    def create_document(self):
        self.current_file = None

    def open_file(self, path):
        with open(path, "r", encoding="utf-8") as file:
            content = file.read()
        self.current_file = path
        return content

    def save_file(self, path, content):
        with open(path, "w", encoding="utf-8") as file:
            file.write(content)
        self.current_file = path


class SpeechEngine:
    """Runs text-to-speech without freezing the Tkinter window."""

    def __init__(self, status_queue):
        self.status_queue = status_queue
        self.engine = None
        self.engine_lock = threading.Lock()

    def speak_text(self, text):
        if pyttsx3 is None:
            self.status_queue.put(
                "ERROR: Install pyttsx3 using: pip install pyttsx3"
            )
            return

        def worker():
            try:
                engine = pyttsx3.init()

                with self.engine_lock:
                    self.engine = engine

                engine.say(text)
                engine.runAndWait()

                with self.engine_lock:
                    self.engine = None

                self.status_queue.put("Finished speaking.")

            except Exception as error:
                self.status_queue.put("Speech error: " + str(error))

        threading.Thread(target=worker, daemon=True).start()

    def stop_speech(self):
        with self.engine_lock:
            engine = self.engine

        if engine is not None:
            try:
                engine.stop()
                self.status_queue.put("Speech stopped.")
            except Exception as error:
                self.status_queue.put("Speech error: " + str(error))


class TextEditorApp:
    """Main GUI and editor features."""

    def __init__(self, root):
        self.root = root
        self.root.title("Simple Text Editor")
        self.root.geometry("900x600")
        self.root.minsize(500, 350)

        self.file_manager = FileManager()
        self.status_queue = queue.Queue()
        self.speech_engine = SpeechEngine(self.status_queue)

        self.is_dark_mode = False
        self.current_font = "Arial"
        self.current_size = 12

        self.is_bold = False
        self.is_italic = False
        self.is_underline = False

        self.password_hash = None

        self.draw_canvas = None
        self.pen_color = "#000000"
        self.pen_size = 3
        self.last_x = None
        self.last_y = None

        # Formatting storage
        self.format_styles = {}
        self.format_tags = {}
        self.format_fonts = {}
        self.format_number = 0

        self.create_widgets()
        self.create_menu()
        self.apply_theme()

        self.root.protocol("WM_DELETE_WINDOW", self.exit_editor)
        self.check_speech_status()

    # ---------------- WIDGETS ----------------

    def create_widgets(self):
        self.text_area = tk.Text(
            self.root,
            wrap="word",
            undo=True,
            font=(self.current_font, self.current_size),
            padx=8,
            pady=8
        )

        self.text_area.pack(fill="both", expand=True)

        self.status = tk.StringVar(value="Ready")

        status_bar = tk.Label(
            self.root,
            textvariable=self.status,
            anchor="w",
            relief="sunken"
        )

        status_bar.pack(side="bottom", fill="x")

    # ---------------- MENU ----------------

    def create_menu(self):
        menu_bar = tk.Menu(self.root)
        self.root.config(menu=menu_bar)

        file_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="File", menu=file_menu)

        file_menu.add_command(
            label="New",
            command=self.new_file,
            accelerator="Ctrl+N"
        )

        file_menu.add_command(
            label="Open",
            command=self.open_file,
            accelerator="Ctrl+O"
        )

        file_menu.add_command(
            label="Save",
            command=self.save_file,
            accelerator="Ctrl+S"
        )

        file_menu.add_command(
            label="Save As",
            command=self.save_as
        )

        file_menu.add_separator()
        file_menu.add_command(
            label="Exit",
            command=self.exit_editor
        )

        edit_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Edit", menu=edit_menu)

        edit_menu.add_command(
            label="Cut",
            command=self.cut_text,
            accelerator="Ctrl+X"
        )

        edit_menu.add_command(
            label="Copy",
            command=self.copy_text,
            accelerator="Ctrl+C"
        )

        edit_menu.add_command(
            label="Paste",
            command=self.paste_text,
            accelerator="Ctrl+V"
        )

        edit_menu.add_separator()

        edit_menu.add_command(
            label="Undo",
            command=self.undo_action,
            accelerator="Ctrl+Z"
        )

        edit_menu.add_command(
            label="Redo",
            command=self.redo_action,
            accelerator="Ctrl+Y"
        )

        edit_menu.add_separator()

        edit_menu.add_command(
            label="Find",
            command=self.find_text
        )

        edit_menu.add_command(
            label="Replace",
            command=self.replace_text
        )

        format_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Format", menu=format_menu)

        format_menu.add_command(
            label="Choose Font",
            command=self.set_font
        )

        format_menu.add_command(
            label="Font Size",
            command=self.set_size
        )

        format_menu.add_command(
            label="Bold",
            command=self.bold_text
        )

        format_menu.add_command(
            label="Italic",
            command=self.italic_text
        )

        format_menu.add_command(
            label="Underline",
            command=self.underline_text
        )

        format_menu.add_command(
            label="Text Colour",
            command=self.change_text_color
        )

        tools_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Tools", menu=tools_menu)

        tools_menu.add_command(
            label="Read Text Aloud",
            command=self.read_aloud
        )

        tools_menu.add_command(
            label="Password Protection",
            command=self.set_password
        )

        tools_menu.add_command(
            label="Drawing Pad",
            command=self.open_drawing_pad
        )

        view_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="View", menu=view_menu)

        view_menu.add_command(
            label="Toggle Light/Dark Theme",
            command=self.toggle_theme
        )

        # Keyboard shortcuts
        self.root.bind(
            "<Control-n>",
            lambda event: self.new_file()
        )

        self.root.bind(
            "<Control-o>",
            lambda event: self.open_file()
        )

        self.root.bind(
            "<Control-s>",
            lambda event: self.save_file()
        )

        self.root.bind(
            "<Control-f>",
            lambda event: self.find_text()
        )

    # ---------------- FILE OPERATIONS ----------------

    def get_content(self):
        return self.text_area.get("1.0", "end-1c")

    def clear_formatting(self):
        for tag in self.text_area.tag_names():
            if tag.startswith("format_"):
                self.text_area.tag_remove(
                    tag,
                    "1.0",
                    "end"
                )

        self.format_styles.clear()
        self.format_tags.clear()
        self.format_fonts.clear()
        self.format_number = 0

    def confirm_unsaved(self):
        if not self.get_content():
            return True

        answer = messagebox.askyesnocancel(
            "Unsaved changes",
            "Do you want to save your changes before continuing?"
        )

        if answer is None:
            return False

        if answer:
            return self.save_file()

        return True

    def new_file(self):
        if not self.confirm_unsaved():
            return

        self.text_area.delete("1.0", "end")
        self.clear_formatting()

        self.file_manager.create_document()
        self.password_hash = None

        self.root.title("Simple Text Editor - Untitled")
        self.status.set("New document")

    def open_file(self):
        if not self.confirm_unsaved():
            return

        path = filedialog.askopenfilename(
            filetypes=[
                ("Text files", "*.txt"),
                ("Python files", "*.py"),
                ("All files", "*.*")
            ]
        )

        if not path:
            return

        lock_path = path + ".lock.json"

        if os.path.exists(lock_path):
            try:
                with open(lock_path, "r", encoding="utf-8") as lock_file:
                    lock_data = json.load(lock_file)

                password = simpledialog.askstring(
                    "Password",
                    "Enter document password:",
                    show="*"
                )

                if password is None:
                    return

                check = hashlib.pbkdf2_hmac(
                    "sha256",
                    password.encode("utf-8"),
                    bytes.fromhex(lock_data["salt"]),
                    200000
                ).hex()

                if check != lock_data["hash"]:
                    messagebox.showerror(
                        "Password",
                        "Incorrect password."
                    )
                    return

                self.password_hash = lock_data

            except (
                OSError,
                ValueError,
                KeyError,
                json.JSONDecodeError
            ) as error:

                messagebox.showerror(
                    "Password",
                    f"Could not check password: {error}"
                )
                return

        try:
            content = self.file_manager.open_file(path)

            self.text_area.delete("1.0", "end")
            self.clear_formatting()
            self.text_area.insert("1.0", content)

            self.root.title(
                "Simple Text Editor - " + os.path.basename(path)
            )

            self.status.set("Opened: " + path)

        except OSError as error:
            messagebox.showerror("Open error", str(error))

    def save_file(self):
        path = self.file_manager.current_file

        if not path:
            return self.save_as()

        try:
            self.file_manager.save_file(
                path,
                self.get_content()
            )

            self.status.set("Saved: " + path)
            return True

        except OSError as error:
            messagebox.showerror("Save error", str(error))
            return False

    def save_as(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[
                ("Text files", "*.txt"),
                ("Python files", "*.py"),
                ("All files", "*.*")
            ]
        )

        if not path:
            return False

        try:
            self.file_manager.save_file(
                path,
                self.get_content()
            )

            self.root.title(
                "Simple Text Editor - " + os.path.basename(path)
            )

            self.status.set("Saved: " + path)
            return True

        except OSError as error:
            messagebox.showerror("Save error", str(error))
            return False

    # ---------------- EDIT OPERATIONS ----------------

    def cut(self):
        try:
            self.text_area.event_generate("<<Cut>>")
        except tk.TclError:
            pass

    def copy(self):
        try:
            self.text_area.event_generate("<<Copy>>")
        except tk.TclError:
            pass

    def paste(self):
        try:
            self.text_area.event_generate("<<Paste>>")
        except tk.TclError:
            pass

    def undo(self):
        try:
            self.text_area.edit_undo()
        except tk.TclError:
            self.status.set("Nothing to undo")

    def redo(self):
        try:
            self.text_area.edit_redo()
        except tk.TclError:
            self.status.set("Nothing to redo")

    def cut_text(self):
        self.cut()

    def copy_text(self):
        self.copy()

    def paste_text(self):
        self.paste()

    def undo_action(self):
        self.undo()

    def redo_action(self):
        self.redo()

    # ---------------- FONT OPERATIONS ----------------

    def get_selected_text_range(self):
        try:
            start = self.text_area.index("sel.first")
            end = self.text_area.index("sel.last")
            return start, end

        except tk.TclError:
            start = "1.0"
            end = self.text_area.index("end-1c")

            if self.text_area.compare(start, ">=", end):
                messagebox.showinfo(
                    "Formatting",
                    "Please enter some text first."
                )
                return None

            return start, end

    def get_character_style(self, index):

        style = {
            "family": self.current_font,
            "size": self.current_size,
            "bold": False,
            "italic": False,
            "underline": False,
            "color": None
        }

        for tag in self.text_area.tag_names(index):

            if tag in self.format_styles:
                style.update(self.format_styles[tag])

        return style

    def apply_format_to_selection(self, option, value=None):

        selection = self.get_selected_text_range()

        if not selection:
            return

        start, end = selection
        index = start

        while self.text_area.compare(index, "<", end):

            next_index = self.text_area.index(index + " + 1c")

            style = self.get_character_style(index)

            if option in ("bold", "italic", "underline"):
                style[option] = not style[option]

            else:
                style[option] = value

            key = tuple(sorted(style.items()))

            tag = self.format_tags.get(key)

            if tag is None:

                self.format_number += 1
                tag = "format_" + str(self.format_number)

                self.format_tags[key] = tag
                self.format_styles[tag] = style.copy()

                text_font = font.Font(
                    root=self.root,
                    family=style["family"],
                    size=style["size"],
                    weight="bold" if style["bold"] else "normal",
                    slant="italic" if style["italic"] else "roman",
                    underline=style["underline"]
                )

                self.format_fonts[tag] = text_font

                self.text_area.tag_configure(
                    tag,
                    font=text_font
                )

                if style["color"]:
                    self.text_area.tag_configure(
                        tag,
                        foreground=style["color"]
                    )

            for old_tag in self.text_area.tag_names(index):

                if old_tag.startswith("format_"):
                    self.text_area.tag_remove(
                        old_tag,
                        index,
                        next_index
                    )

            self.text_area.tag_add(
                tag,
                index,
                next_index
            )

            index = next_index

        self.status.set(
            option.capitalize() + " applied successfully."
        )

    def choose_font(self):

        window = tk.Toplevel(self.root)
        window.title("Choose Font")
        window.geometry("350x350")
        window.transient(self.root)
        window.grab_set()

        families = sorted(set(font.families(self.root)))

        tk.Label(
            window,
            text="Font family:"
        ).pack(padx=10, pady=(10, 2))

        box = tk.Listbox(
            window,
            height=10,
            width=35
        )

        box.pack(padx=10, pady=5)

        for family in families:
            box.insert("end", family)

        if self.current_font in families:
            index = families.index(self.current_font)
            box.selection_set(index)
            box.see(index)

        def apply():

            selection = box.curselection()

            if not selection:
                messagebox.showinfo(
                    "Select Font",
                    "Please select a font."
                )
                return

            self.current_font = box.get(selection[0])

            window.destroy()

            self.apply_format_to_selection(
                "family",
                self.current_font
            )

        tk.Button(
            window,
            text="Apply",
            command=apply
        ).pack(pady=10)

    def choose_size(self):

        size = simpledialog.askinteger(
            "Font Size",
            "Enter font size (6-72):",
            initialvalue=self.current_size,
            minvalue=6,
            maxvalue=72
        )

        if size:
            self.current_size = size

            self.apply_format_to_selection(
                "size",
                size
            )

    def update_font(self):
        pass

    def set_font(self):
        self.choose_font()

    def set_size(self):
        self.choose_size()

    def bold_text(self):
        self.apply_format_to_selection("bold")

    def italic_text(self):
        self.apply_format_to_selection("italic")

    def underline_text(self):
        self.apply_format_to_selection("underline")

    def toggle_bold(self):
        self.bold_text()

    def toggle_italic(self):
        self.italic_text()

    def toggle_underline(self):
        self.underline_text()

    def apply_tag_to_selection(self, tag, enabled):
        if enabled:
            self.apply_format_to_selection(tag)

    def change_text_color(self):

        selected_color = colorchooser.askcolor(
            title="Choose Text Colour"
        )

        if selected_color[1]:
            self.apply_format_to_selection(
                "color",
                selected_color[1]
            )

    # ---------------- FIND AND REPLACE ----------------

    def find_text(self, word=None):

        if word is None:
            word = simpledialog.askstring(
                "Find",
                "Enter text to find:"
            )

        if not word:
            return 0

        self.text_area.tag_remove(
            "found",
            "1.0",
            "end"
        )

        start = "1.0"
        count = 0

        while True:

            position = self.text_area.search(
                word,
                start,
                stopindex="end",
                nocase=True
            )

            if not position:
                break

            finish = f"{position}+{len(word)}c"

            self.text_area.tag_add(
                "found",
                position,
                finish
            )

            start = finish
            count += 1

        self.text_area.tag_config(
            "found",
            background="yellow",
            foreground="black"
        )

        self.status.set(f"Found {count} match(es).")

        return count

    def replace_one(self, old=None, new=None):

        if old is None:
            old = simpledialog.askstring(
                "Replace",
                "Text to find:"
            )

        if old is None or old == "":
            return 0

        if new is None:
            new = simpledialog.askstring(
                "Replace",
                "Replace with:"
            )

        if new is None:
            return 0

        position = self.text_area.search(
            old,
            "1.0",
            stopindex="end",
            nocase=False
        )

        if not position:
            self.status.set("Text not found.")
            return 0

        finish = f"{position}+{len(old)}c"

        self.text_area.delete(position, finish)
        self.text_area.insert(position, new)

        self.status.set("Replaced one occurrence.")
        return 1

    def replace_all(self, old=None, new=None):

        if old is None:
            old = simpledialog.askstring(
                "Replace",
                "Text to find:"
            )

        if old is None or old == "":
            return 0

        if new is None:
            new = simpledialog.askstring(
                "Replace",
                "Replace with:"
            )

        if new is None:
            return 0

        content = self.get_content()
        count = content.count(old)

        self.text_area.delete("1.0", "end")
        self.text_area.insert(
            "1.0",
            content.replace(old, new)
        )

        self.status.set(f"Replaced {count} occurrence(s).")
        return count

    def replace_text(self):

        window = tk.Frame(
            self.root,
            padx=10,
            pady=8,
            relief="ridge",
            borderwidth=2
        )

        window.pack(
            side="top",
            fill="x",
            before=self.text_area
        )

        tk.Label(
            window,
            text="Find Word:"
        ).grid(row=0, column=0, padx=5, pady=5)

        find_entry = tk.Entry(
            window,
            width=20
        )

        find_entry.grid(
            row=0,
            column=1,
            padx=5,
            pady=5
        )

        tk.Label(
            window,
            text="Replace With:"
        ).grid(row=1, column=0, padx=5, pady=5)

        replace_entry = tk.Entry(
            window,
            width=20
        )

        replace_entry.grid(
            row=1,
            column=1,
            padx=5,
            pady=5
        )

        def replace_one_word():

            self.replace_one(
                find_entry.get(),
                replace_entry.get()
            )

        def replace_all_words():

            self.replace_all(
                find_entry.get(),
                replace_entry.get()
            )

        tk.Button(
            window,
            text="Replace",
            command=replace_one_word
        ).grid(
            row=2,
            column=0,
            padx=5,
            pady=5
        )

        tk.Button(
            window,
            text="Replace All",
            command=replace_all_words
        ).grid(
            row=2,
            column=1,
            padx=5,
            pady=5
        )

        tk.Button(
            window,
            text="Close",
            command=window.destroy
        ).grid(
            row=2,
            column=2,
            padx=5,
            pady=5
        )

        find_entry.focus_set()

    # ---------------- THEME OPERATIONS ----------------

    def light_mode(self):
        self.is_dark_mode = False
        self.apply_theme()

    def dark_mode_view(self):
        self.is_dark_mode = True
        self.apply_theme()

    def dark_mode(self):
        self.dark_mode_view()

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        self.apply_theme()

    def apply_theme(self):

        if self.is_dark_mode:
            bg = "#202124"
            fg = "#f1f3f4"
            insert = "white"

        else:
            bg = "white"
            fg = "black"
            insert = "black"

        self.text_area.config(
            bg=bg,
            fg=fg,
            insertbackground=insert
        )

        self.root.config(bg=bg)

    # ---------------- TEXT TO SPEECH ----------------

    def read_aloud(self):

        try:
            content = self.text_area.get(
                "sel.first",
                "sel.last"
            ).strip()

        except tk.TclError:
            content = self.get_content().strip()

        if not content:
            messagebox.showinfo(
                "Text to Speech",
                "There is no text to read."
            )
            return

        self.status.set("Speaking...")
        self.speech_engine.speak_text(content)

    def check_speech_status(self):

        try:
            while True:

                message = self.status_queue.get_nowait()

                if message.startswith("ERROR:"):
                    messagebox.showerror(
                        "Text to Speech",
                        message[6:].strip()
                    )

                self.status.set(message)

        except queue.Empty:
            pass

        self.root.after(
            200,
            self.check_speech_status
        )

    # ---------------- PASSWORD PROTECTION ----------------

    def set_password(self, password=None):

        if not self.file_manager.current_file:

            messagebox.showinfo(
                "Password Protection",
                "Save the document first."
            )

            if not self.save_as():
                return

        if password is None:

            password = simpledialog.askstring(
                "Set Password",
                "Create a password:",
                show="*"
            )

            if not password:
                return

            confirm = simpledialog.askstring(
                "Set Password",
                "Confirm password:",
                show="*"
            )

            if password != confirm:
                messagebox.showerror(
                    "Password",
                    "Passwords do not match."
                )
                return

        salt = os.urandom(16)

        hashed = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            200000
        ).hex()

        lock_data = {
            "salt": salt.hex(),
            "hash": hashed
        }

        try:

            with open(
                self.file_manager.current_file + ".lock.json",
                "w",
                encoding="utf-8"
            ) as lock_file:

                json.dump(lock_data, lock_file)

            self.password_hash = lock_data

            messagebox.showinfo(
                "Password Protection",
                "Password set. Note: this protects opening through "
                "this editor only; the text file itself is NOT encrypted."
            )

        except OSError as error:

            messagebox.showerror(
                "Password",
                str(error)
            )

    def verify_password(self, password):

        if not self.file_manager.current_file:
            return False

        lock_path = (
            self.file_manager.current_file + ".lock.json"
        )

        try:

            with open(
                lock_path,
                "r",
                encoding="utf-8"
            ) as lock_file:

                lock_data = json.load(lock_file)

            check = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(lock_data["salt"]),
                200000
            ).hex()

            return check == lock_data["hash"]

        except (
            OSError,
            ValueError,
            KeyError,
            json.JSONDecodeError
        ):
            return False

    def protect_note(self):
        self.set_password()

    # ---------------- DRAWING PAD ----------------

    def open_drawing_pad(self):

        window = tk.Toplevel(self.root)
        window.title("Drawing Pad")
        window.geometry("650x450")

        controls = tk.Frame(window)
        controls.pack(
            side="top",
            fill="x"
        )

        self.draw_canvas = tk.Canvas(
            window,
            bg="white",
            cursor="cross"
        )

        self.draw_canvas.pack(
            side="top",
            fill="both",
            expand=True
        )

        self.pen_color = "#000000"
        self.pen_size = 3

        self.last_x = None
        self.last_y = None

        color_button = tk.Button(
            controls,
            text="Pen Colour: Black",
            bg="#000000",
            fg="white"
        )

        color_button.pack(
            side="left",
            padx=5,
            pady=5
        )

        def choose_color():

            chosen = colorchooser.askcolor(
                color=self.pen_color,
                title="Choose pen colour",
                parent=window
            )

            if chosen and chosen[1]:

                self.pen_color = chosen[1]

                red, green, blue = chosen[0]

                brightness = (
                    red * 299 +
                    green * 587 +
                    blue * 114
                ) / 1000

                color_button.config(
                    text="Pen Colour: " + self.pen_color,
                    bg=self.pen_color,
                    fg="black" if brightness > 145 else "white"
                )

        color_button.config(command=choose_color)

        tk.Button(
            controls,
            text="Clear",
            command=self.clear_canvas
        ).pack(
            side="left",
            padx=5,
            pady=5
        )

        tk.Label(
            controls,
            text="Pen size:"
        ).pack(
            side="left",
            padx=(12, 2)
        )

        size_var = tk.IntVar(value=3)

        def update_size(*_):

            try:
                self.pen_size = max(
                    1,
                    min(30, int(size_var.get()))
                )

            except (ValueError, tk.TclError):
                self.pen_size = 3

        tk.Spinbox(
            controls,
            from_=1,
            to=30,
            width=4,
            textvariable=size_var,
            command=update_size
        ).pack(
            side="left",
            padx=3
        )

        size_var.trace_add(
            "write",
            update_size
        )

        self.draw_canvas.bind(
            "<Button-1>",
            self.start_draw
        )

        self.draw_canvas.bind(
            "<B1-Motion>",
            self.draw
        )

        self.draw_canvas.bind(
            "<ButtonRelease-1>",
            self.stop_draw
        )

    def start_draw(self, event):

        self.last_x = event.x
        self.last_y = event.y

        radius = max(
            1,
            self.pen_size / 2
        )

        self.draw_canvas.create_oval(
            event.x - radius,
            event.y - radius,
            event.x + radius,
            event.y + radius,
            fill=self.pen_color,
            outline=self.pen_color
        )

    def draw(self, event):

        if (
            self.last_x is not None and
            self.last_y is not None
        ):

            self.draw_canvas.create_line(
                self.last_x,
                self.last_y,
                event.x,
                event.y,
                fill=self.pen_color,
                width=self.pen_size,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
                smooth=True
            )

        self.last_x = event.x
        self.last_y = event.y

    def stop_draw(self, event):
        self.last_x = None
        self.last_y = None

    def clear_canvas(self):

        if self.draw_canvas is not None:
            self.draw_canvas.delete("all")

    # ---------------- EXIT ----------------

    def exit_editor(self):

        if self.confirm_unsaved():
            self.root.destroy()


# ---------------- MAIN PROGRAM ----------------

if __name__ == "__main__":

    root = tk.Tk()

    app = TextEditorApp(root)

    root.mainloop()
