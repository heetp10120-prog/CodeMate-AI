
import sys
sys.path.append(r"D:\lib\site-packages")

import tkinter as tk
from tkinter import scrolledtext, ttk, filedialog, messagebox, simpledialog
import requests

import config
import subprocess
import tempfile
import os
import re
from datetime import datetime

# CodeMate AI Professional Version 11.0 - Windows 7 compatible
dark_mode = True
last_reply = ""
project_dir = None
tabs = {}
current_tab_id = 0
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CHAT_HISTORY_FILE = os.path.join(APP_DIR, "chat_history.txt")
CHAT_SESSIONS_DIR = os.path.join(APP_DIR, "chat_sessions")

KEYWORDS = {
    "Python": "and as assert break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield print",
    "C": "auto break case char const continue default do double else enum extern float for goto if int long register return short signed sizeof static struct switch typedef union unsigned void volatile while",
    "C++": "auto bool break case char class const continue default delete do double else enum explicit extern float for friend if inline int long namespace new private protected public return short signed sizeof static struct switch template this throw try typedef typename union unsigned using virtual void volatile while",
    "Java": "abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long native new package private protected public return short static super switch synchronized this throw throws transient try void volatile while"
}
EXT_LANG = {".py": "Python", ".c": "C", ".cpp": "C++", ".cc": "C++", ".java": "Java"}

def current_tab():
    selected = notebook.select()
    if not selected:
        return None
    return tabs.get(selected)

def get_code(tab=None):
    tab = tab or current_tab()
    return tab["editor"].get("1.0", "end-1c") if tab else ""

def update_line_numbers(tab=None):
    tab = tab or current_tab()
    if not tab:
        return
    editor = tab["editor"]
    gutter = tab["gutter"]
    line_count = int(editor.index("end-1c").split(".")[0])
    numbers = "\n".join(str(i) for i in range(1, line_count + 1))
    gutter.configure(state=tk.NORMAL)
    gutter.delete("1.0", tk.END)
    gutter.insert("1.0", numbers)
    gutter.configure(state=tk.DISABLED)
    try:
        gutter.yview_moveto(editor.yview()[0])
    except Exception:
        pass


def editor_scroll(tab, *args):
    tab["editor"].vbar.set(*args)
    update_line_numbers(tab)


def save_chat_history():
    """Save the active chat so it is restored when CodeMate AI starts again."""
    try:
        if not os.path.isdir(CHAT_SESSIONS_DIR):
            os.makedirs(CHAT_SESSIONS_DIR)
        with open(CHAT_HISTORY_FILE, "w", encoding="utf-8") as history_file:
            history_file.write(chat.get("1.0", "end-1c"))
    except Exception as error:
        status.config(text="Could not save chat history: " + str(error))


def load_chat_history():
    if os.path.isfile(CHAT_HISTORY_FILE):
        try:
            with open(CHAT_HISTORY_FILE, "r", encoding="utf-8") as history_file:
                saved = history_file.read()
            if saved:
                chat.insert("1.0", saved)
                chat.see(tk.END)
        except Exception as error:
            status.config(text="Could not load chat history: " + str(error))


def archive_current_chat():
    """Keep a timestamped copy before starting or opening another chat."""
    transcript = chat.get("1.0", "end-1c").strip()
    if not transcript:
        return False
    try:
        if not os.path.isdir(CHAT_SESSIONS_DIR):
            os.makedirs(CHAT_SESSIONS_DIR)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(CHAT_SESSIONS_DIR, "Chat_" + stamp + ".txt")
        # Avoid overwriting a session if two chats are created in the same second.
        counter = 1
        while os.path.exists(path):
            path = os.path.join(CHAT_SESSIONS_DIR, "Chat_" + stamp + "_" + str(counter) + ".txt")
            counter += 1
        with open(path, "w", encoding="utf-8") as history_file:
            history_file.write(transcript)
        return True
    except Exception as error:
        messagebox.showerror("Chat History", "Could not archive chat:\n" + str(error))
        return False


def new_chat():
    global last_reply
    if chat.get("1.0", "end-1c").strip():
        if not archive_current_chat():
            return
    chat.delete("1.0", tk.END)
    entry.delete(0, tk.END)
    last_reply = ""
    save_chat_history()
    status.config(text="New chat started. Previous chat saved in Chat History.")


def open_chat_history():
    if not os.path.isdir(CHAT_SESSIONS_DIR):
        messagebox.showinfo("Chat History", "No saved chats yet. Start a new chat to archive the current conversation.")
        return

    files = []
    for filename in os.listdir(CHAT_SESSIONS_DIR):
        if filename.lower().endswith(".txt"):
            full_path = os.path.join(CHAT_SESSIONS_DIR, filename)
            files.append((os.path.getmtime(full_path), filename, full_path))
    files.sort(reverse=True)

    if not files:
        messagebox.showinfo("Chat History", "No saved chats found.")
        return

    window = tk.Toplevel(root)
    window.title("CodeMate AI - Chat History")
    window.geometry("520x360")
    window.transient(root)

    tk.Label(window, text="Saved Chat Sessions", font=("Arial", 11, "bold")).pack(anchor="w", padx=10, pady=8)
    list_frame = tk.Frame(window)
    list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)
    session_list = tk.Listbox(list_frame, font=("Arial", 10), activestyle="dotbox")
    session_scroll = ttk.Scrollbar(list_frame, orient="vertical", command=session_list.yview)
    session_list.configure(yscrollcommand=session_scroll.set)
    session_scroll.pack(side=tk.RIGHT, fill=tk.Y)
    session_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    for _modified, filename, _path in files:
        session_list.insert(tk.END, filename)

    def load_selected_session():
        selection = session_list.curselection()
        if not selection:
            messagebox.showwarning("Chat History", "Select a saved chat first.", parent=window)
            return
        selected_name = session_list.get(selection[0])
        selected_path = os.path.join(CHAT_SESSIONS_DIR, selected_name)
        try:
            with open(selected_path, "r", encoding="utf-8") as history_file:
                transcript = history_file.read()
            if chat.get("1.0", "end-1c").strip():
                if not archive_current_chat():
                    return
            chat.delete("1.0", tk.END)
            chat.insert("1.0", transcript)
            chat.see(tk.END)
            save_chat_history()
            status.config(text="Loaded chat: " + selected_name)
            window.destroy()
        except Exception as error:
            messagebox.showerror("Chat History", "Could not open chat:\n" + str(error), parent=window)

    action_frame = tk.Frame(window)
    action_frame.pack(fill=tk.X, padx=10, pady=8)
    tk.Button(action_frame, text="Open Selected Chat", command=load_selected_session).pack(side=tk.LEFT, padx=3)
    tk.Button(action_frame, text="Close", command=window.destroy).pack(side=tk.RIGHT, padx=3)
    session_list.bind("<Double-Button-1>", lambda _event: load_selected_session())


def auto_save_files():
    """Save changed named files; never opens a Save As dialog for untitled tabs."""
    for tab in list(tabs.values()):
        if tab.get("dirty") and tab.get("path"):
            try:
                with open(tab["path"], "w", encoding="utf-8") as target:
                    target.write(get_code(tab))
                tab["dirty"] = False
                update_tab_title(tab)
            except Exception as error:
                status.config(text="Auto-save failed: " + str(error))
    save_chat_history()
    root.after(30000, auto_save_files)


def find_replace_dialog():
    tab = current_tab()
    if not tab:
        return
    window = tk.Toplevel(root)
    window.title("Find and Replace")
    window.transient(root)
    window.resizable(False, False)
    tk.Label(window, text="Find:").grid(row=0, column=0, padx=8, pady=6, sticky="e")
    find_entry = tk.Entry(window, width=34)
    find_entry.grid(row=0, column=1, padx=8, pady=6)
    tk.Label(window, text="Replace with:").grid(row=1, column=0, padx=8, pady=6, sticky="e")
    replace_entry = tk.Entry(window, width=34)
    replace_entry.grid(row=1, column=1, padx=8, pady=6)

    def find_next():
        needle = find_entry.get()
        if not needle:
            return
        editor = tab["editor"]
        start = editor.index("insert")
        match = editor.search(needle, start, stopindex=tk.END, nocase=True)
        if not match:
            match = editor.search(needle, "1.0", stopindex=tk.END, nocase=True)
        editor.tag_remove("find_match", "1.0", tk.END)
        if match:
            end = "%s+%dc" % (match, len(needle))
            editor.tag_add("find_match", match, end)
            editor.tag_config("find_match", background="#f9e2af", foreground="#111111")
            editor.mark_set("insert", end)
            editor.see(match)
            editor.focus_set()
        else:
            messagebox.showinfo("Find", "Text not found.", parent=window)

    def replace_all():
        needle = find_entry.get()
        replacement = replace_entry.get()
        if not needle:
            return
        editor = tab["editor"]
        content = editor.get("1.0", "end-1c")
        updated = re.sub(re.escape(needle), lambda _m: replacement, content, flags=re.IGNORECASE)
        if updated != content:
            editor.delete("1.0", tk.END)
            editor.insert("1.0", updated)
            mark_dirty(tab=tab)
            update_line_numbers(tab)
        messagebox.showinfo("Replace", "Replace operation completed.", parent=window)

    tk.Button(window, text="Find Next", command=find_next).grid(row=2, column=0, padx=8, pady=8)
    tk.Button(window, text="Replace All", command=replace_all).grid(row=2, column=1, padx=8, pady=8, sticky="w")
    find_entry.focus_set()


def ai_auto_error_fix():
    tab = current_tab()
    if not tab:
        return
    code = get_code(tab).strip()
    output = output_box.get("1.0", "end-1c").strip()
    if not code:
        messagebox.showinfo("AI Auto Error Fix", "Open or write code first.")
        return
    if not output:
        output = "No program output or error is available. Review the code for likely bugs."
    prompt = ("Please debug and fix this " + tab["language"] + " program. "
              "Explain the cause briefly, then provide the complete corrected code in a code block.\n\n"
              "PROGRAM:\n" + code + "\n\nPROGRAM OUTPUT / ERROR:\n" + output)
    entry.delete(0, tk.END)
    entry.insert(0, prompt)
    ask_ai()


def update_tab_title(tab):
    name = os.path.basename(tab["path"]) if tab["path"] else tab["name"]
    prefix = "*" if tab["dirty"] else ""
    notebook.tab(tab["frame"], text=prefix + name)

def highlight_code(tab=None):
    tab = tab or current_tab()
    if not tab:
        return
    widget = tab["editor"]
    content = widget.get("1.0", "end-1c")
    language = tab["language"]
    for tag in ("keyword", "string", "comment", "number"):
        widget.tag_remove(tag, "1.0", tk.END)
    widget.tag_config("keyword", foreground="#569CD6")
    widget.tag_config("string", foreground="#CE9178")
    widget.tag_config("comment", foreground="#6A9955")
    widget.tag_config("number", foreground="#B5CEA8")

    def idx(pos):
        line = content.count("\n", 0, pos) + 1
        last = content.rfind("\n", 0, pos)
        return "%d.%d" % (line, pos - last - 1)

    for word in KEYWORDS.get(language, "").split():
        for match in re.finditer(r"\b" + re.escape(word) + r"\b", content):
            widget.tag_add("keyword", idx(match.start()), idx(match.end()))
    for match in re.finditer(r'(".*?"|\'.*?\')', content):
        widget.tag_add("string", idx(match.start()), idx(match.end()))
    comment_pattern = r"#.*" if language == "Python" else r"//.*|/\*[\s\S]*?\*/"
    for match in re.finditer(comment_pattern, content):
        widget.tag_add("comment", idx(match.start()), idx(match.end()))
    for match in re.finditer(r"\b\d+\b", content):
        widget.tag_add("number", idx(match.start()), idx(match.end()))
    widget.tag_raise("comment")
    widget.tag_raise("string")

def mark_dirty(event=None, tab=None):
    tab = tab or current_tab()
    if not tab:
        return
    if not tab["loading"]:
        tab["dirty"] = True
        update_tab_title(tab)
    highlight_code(tab)

def set_theme():
    bg = "#1e1e2e" if dark_mode else "#ffffff"
    fg = "#ffffff" if dark_mode else "#111111"
    editor_bg = "#313244" if dark_mode else "#f4f4f4"
    root.configure(bg=bg)
    for widget in (title, language_label, status, chat_label,
                   input_label, output_label, ai_label,
                   project_label, project_label2):
        widget.configure(bg=bg, fg=fg)
    for widget in (chat, input_box, output_box, entry):
        widget.configure(bg=editor_bg, fg=fg, insertbackground=fg)
    style = ttk.Style()
    try:
        style.configure("TNotebook", background=bg)
        style.configure("TNotebook.Tab", padding=(8, 4))
        style.configure("Treeview", background=editor_bg, foreground=fg,
                        fieldbackground=editor_bg)
    except Exception:
        pass
    for tab in tabs.values():
        tab["editor"].configure(bg=editor_bg, fg=fg, insertbackground=fg)
        tab["gutter"].configure(bg=bg, fg="#858585" if dark_mode else "#666666")
    for button in buttons:
        button.configure(bg="#45475a" if dark_mode else "#dddddd", fg=fg)

def toggle_theme():
    global dark_mode
    dark_mode = not dark_mode
    set_theme()

def new_file():
    create_tab()

def create_tab(path=None, content="", language=None):
    global current_tab_id
    current_tab_id += 1
    frame = tk.Frame(notebook)
    gutter = tk.Text(frame, width=4, padx=4, takefocus=0, borderwidth=0,
                     font=("Consolas", 10), state=tk.DISABLED,
                     bg="#1e1e2e", fg="#858585", wrap=tk.NONE)
    gutter.pack(side=tk.LEFT, fill=tk.Y)
    editor = scrolledtext.ScrolledText(
        frame, font=("Consolas", 10), wrap=tk.NONE, undo=True,
        bg="#313244", fg="white", insertbackground="white"
    )
    editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    if content:
        editor.insert("1.0", content)
    ext = os.path.splitext(path)[1].lower() if path else ""
    lang = language or EXT_LANG.get(ext, "Python")
    tab = {
        "frame": frame, "editor": editor, "gutter": gutter, "path": path,
        "name": os.path.basename(path) if path else "Untitled%d" % current_tab_id,
        "language": lang, "dirty": False, "loading": True
    }
    tabs[str(frame)] = tab
    notebook.add(frame, text=tab["name"])
    notebook.select(frame)
    editor.configure(yscrollcommand=lambda *args, t=tab: editor_scroll(t, *args))
    editor.bind("<KeyRelease>", lambda event, t=tab: (mark_dirty(event, t), update_line_numbers(t)))
    editor.bind("<MouseWheel>", lambda event, t=tab: root.after_idle(lambda: update_line_numbers(t)))
    editor.bind("<ButtonRelease-1>", lambda event, t=tab: update_line_numbers(t))
    tab["loading"] = False
    language_var.set(lang)
    highlight_code(tab)
    update_line_numbers(tab)
    if "status" in globals():
        status.config(text="New file" if not path else "Opened: " + path)
    return tab

def on_tab_changed(event=None):
    tab = current_tab()
    if tab:
        language_var.set(tab["language"])
        highlight_code(tab)

def open_file(path=None):
    if not path:
        path = filedialog.askopenfilename(
            filetypes=[("Code Files", "*.py *.c *.cpp *.cc *.java"),
                       ("All Files", "*.*")]
        )
    if not path:
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        for tab in tabs.values():
            if tab["path"] and os.path.normcase(tab["path"]) == os.path.normcase(path):
                notebook.select(tab["frame"])
                return
        create_tab(path, content)
    except Exception as e:
        messagebox.showerror("Open Error", str(e))

def save_file(save_as=False):
    tab = current_tab()
    if not tab:
        return
    path = tab["path"]
    if save_as or not path:
        ext = {"Python": ".py", "C": ".c", "C++": ".cpp", "Java": ".java"}.get(tab["language"], ".txt")
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[("Python", "*.py"), ("C", "*.c"),
                       ("C++", "*.cpp"), ("Java", "*.java"), ("All files", "*.*")]
        )
        if not path:
            return
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(get_code(tab))
        tab["path"] = path
        tab["name"] = os.path.basename(path)
        tab["dirty"] = False
        update_tab_title(tab)
        status.config(text="Saved: " + path)
        refresh_project_tree()
    except Exception as e:
        messagebox.showerror("Save Error", str(e))

def close_tab():
    tab = current_tab()
    if not tab:
        return
    if tab["dirty"]:
        answer = messagebox.askyesnocancel("Unsaved changes", "Save changes before closing?")
        if answer is None:
            return
        if answer:
            save_file()
            if tab["dirty"]:
                return
    key = str(tab["frame"])
    notebook.forget(tab["frame"])
    tabs.pop(key, None)
    tab["frame"].destroy()
    if not tabs:
        create_tab()

def choose_project():
    global project_dir
    path = filedialog.askdirectory()
    if path:
        project_dir = path
        project_label.config(text="Project: " + path)
        refresh_project_tree()
        status.config(text="Project opened: " + path)

def refresh_project_tree():
    tree.delete(*tree.get_children())
    if not project_dir or not os.path.isdir(project_dir):
        return
    root_id = tree.insert("", "end", text=os.path.basename(project_dir) or project_dir,
                          values=(project_dir,), open=True)
    add_tree_items(root_id, project_dir)

def add_tree_items(parent, folder):
    try:
        names = sorted(os.listdir(folder), key=lambda x: (os.path.isfile(os.path.join(folder, x)), x.lower()))
        for name in names:
            full = os.path.join(folder, name)
            if name in (".git", "__pycache__"):
                continue
            if os.path.isdir(full):
                node = tree.insert(parent, "end", text=name, values=(full,))
                add_tree_items(node, full)
            else:
                tree.insert(parent, "end", text=name, values=(full,))
    except Exception:
        pass

def tree_open(event=None):
    item = tree.focus()
    values = tree.item(item, "values")
    if not values:
        return
    path = values[0]
    if os.path.isfile(path) and os.path.splitext(path)[1].lower() in EXT_LANG:
        open_file(path)

def clear_chat():
    global last_reply
    chat.delete("1.0", tk.END)
    last_reply = ""
    save_chat_history()
    status.config(text="Chat cleared")

def ask_ai():
    global last_reply
    question = entry.get().strip()
    tab = current_tab()
    language = tab["language"] if tab else language_var.get()
    if not question:
        return
    entry.delete(0, tk.END)
    chat.insert(tk.END, "\nYou (" + language + "): " + question + "\n\nAI: Thinking...\n")
    chat.see(tk.END)
    send_btn.config(state=tk.DISABLED)
    root.update_idletasks()
    try:
        headers = {
            "Authorization": "Bearer " + config.API_KEY,
            "Content-Type": "application/json"
        }
        data = {
            "model": config.MODEL,
            "messages": [
                {"role": "system", "content": "You are CodeMate AI. Help with " + language + " programming. Explain code clearly."},
                {"role": "user", "content": question}
            ]
        }
        response = requests.post(config.API_URL, headers=headers, json=data, timeout=90)
        result = response.json()
        if response.status_code != 200:
            raise Exception(str(result))
        last_reply = result["choices"][0]["message"]["content"]
        chat.insert(tk.END, last_reply + "\n\n")
        status.config(text="AI response received")
    except requests.exceptions.SSLError as e:
        chat.insert(
            tk.END,
            "Secure connection error. Check the Windows date, time, and time zone, "
            "then try again. Do not disable SSL verification.\nDetails: " + str(e) + "\n"
        )
        status.config(text="SSL certificate error - check Windows date/time")
    except Exception as e:
        chat.insert(tk.END, "Error: " + str(e) + "\n")
        status.config(text="Connection error")
    finally:
        send_btn.config(state=tk.NORMAL)
        chat.see(tk.END)
        save_chat_history()

def copy_code():
    if not last_reply:
        messagebox.showinfo("Copy", "No AI reply")
        return
    codes = re.findall(r"```(?:\w+)?\s*\n?(.*?)```", last_reply, re.DOTALL)
    copied = "\n\n".join(codes) if codes else last_reply
    root.clipboard_clear()
    root.clipboard_append(copied)
    status.config(text="Code copied!")

def run_code():
    tab = current_tab()
    if not tab:
        return
    language = tab["language"]
    code = get_code(tab).strip()
    user_input = input_box.get("1.0", tk.END)
    if not code:
        messagebox.showwarning("Run Code", "Write code first.")
        return

    # Clear the previous result so the latest run is easy to identify.
    output_box.delete("1.0", tk.END)
    output_box.insert(tk.END, "Running program...\\n")
    root.update_idletasks()

    temp = tempfile.gettempdir()
    try:
        if language == "Python":
            source = os.path.join(temp, "codemate_run.py")
            with open(source, "w", encoding="utf-8") as f:
                f.write(code)
            command = [r"D:\Python.exe", source]
        elif language == "C":
            source = os.path.join(temp, "codemate_run.c")
            exe = os.path.join(temp, "codemate_run.exe")
            with open(source, "w") as f:
                f.write(code)
            result = subprocess.run([r"D:\Dev-Cpp\TDM-GCC-64\bin\gcc.exe", source, "-o", exe],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if result.returncode:
                raise Exception(result.stdout)
            command = [exe]
        elif language == "C++":
            source = os.path.join(temp, "codemate_run.cpp")
            exe = os.path.join(temp, "codemate_run.exe")
            with open(source, "w") as f:
                f.write(code)
            result = subprocess.run([r"D:\Dev-Cpp\TDM-GCC-64\bin\g++.exe", source, "-o", exe],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if result.returncode:
                raise Exception(result.stdout)
            command = [exe]
        elif language == "Java":
            source = os.path.join(temp, "Main.java")
            with open(source, "w") as f:
                f.write(code)
            result = subprocess.run([r"D:\Java\JDK 8\bin\javac.exe", source],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if result.returncode:
                raise Exception(result.stdout)
            command = [r"D:\Java\JDK 8\bin\java.exe", "-cp", temp, "Main"]
        else:
            raise Exception("Unsupported language")
        result = subprocess.run(command, input=user_input, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, universal_newlines=True, timeout=10)
        output_box.delete("1.0", tk.END)
        text_result = result.stdout or "(Program completed with no output.)"
        output_box.insert(tk.END, text_result)
        output_box.see(tk.END)
        status.config(text=language + " program finished (exit code " + str(result.returncode) + ")")
    except subprocess.TimeoutExpired:
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, "Program timed out after 10 seconds.")
        output_box.see(tk.END)
        status.config(text="Execution timed out")
    except Exception as e:
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, "Execution error:\\n" + str(e))
        output_box.see(tk.END)
        status.config(text="Execution error")

def send_editor_code():
    code = get_code().strip()
    if code:
        entry.delete(0, tk.END)
        entry.insert(0, "Explain and improve this code:\n" + code)
        ask_ai()

def on_language_change(event=None):
    tab = current_tab()
    if tab:
        tab["language"] = language_var.get()
        highlight_code(tab)

def create_new_folder():
    if not project_dir:
        messagebox.showinfo("Project", "First click Open Project.")
        return
    name = simpledialog.askstring("New Folder", "Folder name:")
    if not name:
        return
    path = os.path.join(project_dir, name)
    try:
        os.makedirs(path)
        refresh_project_tree()
    except Exception as e:
        messagebox.showerror("Folder Error", str(e))

def install_shortcuts():
    root.bind_all("<F5>", lambda event: run_code())
    root.bind_all("<Control-s>", lambda event: save_file())
    root.bind_all("<Control-Shift-S>", lambda event: save_file(True))
    root.bind_all("<Control-o>", lambda event: open_file())
    root.bind_all("<Control-n>", lambda event: new_file())
    root.bind_all("<Control-f>", lambda event: find_replace_dialog())
    root.bind_all("<Control-w>", lambda event: close_tab())


# ---------------- Main window ----------------
root = tk.Tk()
root.title("CodeMate AI Professional - Version 11.0")
root.geometry("1100x700")
root.minsize(800, 600)

# One vertical scrollbar for the complete application page.
# All sections stay in their original order; scroll the page instead of
# allowing lower sections to be pushed out of view.
page_shell = tk.Frame(root)
page_shell.pack(fill=tk.BOTH, expand=True)

page_canvas = tk.Canvas(page_shell, highlightthickness=0, borderwidth=0)
page_scrollbar = ttk.Scrollbar(page_shell, orient="vertical", command=page_canvas.yview)
page_canvas.configure(yscrollcommand=page_scrollbar.set)
page_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
page_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

content_frame = tk.Frame(page_canvas)
content_window = page_canvas.create_window((0, 0), window=content_frame, anchor="nw")

def _update_page_scrollregion(_event=None):
    page_canvas.configure(scrollregion=page_canvas.bbox("all"))

def _fit_page_width(event):
    page_canvas.itemconfigure(content_window, width=event.width)

content_frame.bind("<Configure>", _update_page_scrollregion)
page_canvas.bind("<Configure>", _fit_page_width)

def _page_mousewheel(event):
    # Windows mouse wheel: one notch scrolls three lines.
    page_canvas.yview_scroll(int(-1 * (event.delta / 120) * 3), "units")

def _bind_page_wheel(_event=None):
    page_canvas.bind_all("<MouseWheel>", _page_mousewheel)

def _unbind_page_wheel(_event=None):
    page_canvas.unbind_all("<MouseWheel>")

page_canvas.bind("<Enter>", _bind_page_wheel)
page_canvas.bind("<Leave>", _unbind_page_wheel)

title = tk.Label(content_frame, text="CodeMate AI  |  Professional Edition", font=("Arial", 20, "bold"))
title.pack(pady=6)

toolbar = tk.Frame(content_frame)
toolbar.pack(fill=tk.X, padx=8, pady=3)

project_label = tk.Label(toolbar, text="Project: No project opened", anchor="w")
project_label.pack(side=tk.LEFT, padx=5)
project_top_btn = tk.Button(
    toolbar,
    text="Open Project",
    command=choose_project
)
project_top_btn.pack(side=tk.LEFT, padx=10)
language_frame = tk.Frame(content_frame)
language_frame.pack(pady=3)
language_label = tk.Label(language_frame, text="Select Language:", font=("Arial", 10, "bold"))
language_label.pack(side=tk.LEFT, padx=5)
language_var = tk.StringVar(value="Python")
language_menu = ttk.Combobox(language_frame, textvariable=language_var,
                             values=["Python", "C", "C++", "Java"], state="readonly", width=12)
language_menu.pack(side=tk.LEFT)
language_menu.bind("<<ComboboxSelected>>", on_language_change)

main_pane = tk.PanedWindow(content_frame, orient=tk.HORIZONTAL, sashwidth=5, bg="#45475a")
main_pane.pack(fill=tk.X, expand=False, padx=8, pady=4)
main_pane.configure(height=420)
main_pane.pack_propagate(False)

left_frame = tk.Frame(main_pane, width=220)
project_label2 = tk.Label(left_frame, text="PROJECT EXPLORER", font=("Arial", 10, "bold"))
project_label2.pack(anchor="w", padx=5, pady=4)
tree = ttk.Treeview(left_frame, show="tree")
tree.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)
tree.bind("<Double-1>", tree_open)
main_pane.add(left_frame, minsize=150)

right_frame = tk.Frame(main_pane)
notebook = ttk.Notebook(right_frame)
notebook.pack(fill=tk.BOTH, expand=True)
notebook.bind("<<NotebookTabChanged>>", on_tab_changed)
main_pane.add(right_frame, minsize=400)

create_tab()

# Keep run input and output directly below the editor so the result is
# visible without scrolling to the bottom of the window.
output_label = tk.Label(content_frame, text="  PROGRAM OUTPUT  ", font=("Arial", 10, "bold"))
output_label.pack(anchor="w", padx=8, pady=(3, 0))
output_box = scrolledtext.ScrolledText(content_frame, height=5, font=("Consolas", 9), wrap=tk.WORD)
output_box.pack(fill=tk.X, padx=8, pady=2)

input_label = tk.Label(content_frame, text="  PROGRAM INPUT  (one value per line)", font=("Arial", 10, "bold"))
input_label.pack(anchor="w", padx=8)
input_box = scrolledtext.ScrolledText(content_frame, height=3, font=("Consolas", 9), wrap=tk.WORD)
input_box.pack(fill=tk.X, padx=8, pady=2)

status = tk.Label(content_frame, text="Ready  |  Python, C, C++ and Java", anchor="w")
status.pack(fill=tk.X, padx=8)

chat_label = tk.Label(content_frame, text="  AI CHAT  ", font=("Arial", 10, "bold"))
chat_label.pack(anchor="w", padx=10)
chat = scrolledtext.ScrolledText(content_frame, height=7, font=("Consolas", 9), wrap=tk.WORD)
chat.pack(fill=tk.X, expand=False, padx=8, pady=2)

ai_label = tk.Label(content_frame, text="  ASK CODEMATE AI  ", font=("Arial", 10, "bold"))
ai_label.pack(anchor="w", padx=8)
entry_frame = tk.Frame(content_frame)
entry_frame.pack(fill=tk.X, padx=8, pady=3)
entry = tk.Entry(entry_frame, font=("Arial", 11), relief=tk.FLAT, bd=5)
entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
send_btn = tk.Button(entry_frame, text="Send", command=ask_ai, width=9)
send_btn.pack(side=tk.LEFT)

button_frame = tk.Frame(content_frame)
button_frame.pack(fill=tk.X, padx=8, pady=8)

def make_action_button(parent, label, action, row, column):
    button = tk.Button(
        parent, text=label, command=action, width=16,
        font=("Arial", 9, "bold"), relief=tk.FLAT, bd=0,
        padx=6, pady=7, cursor="hand2"
    )
    button.grid(row=row, column=column, padx=3, pady=3, sticky="ew")
    return button

for column in range(8):
    button_frame.grid_columnconfigure(column, weight=1)

new_btn = make_action_button(button_frame, "New File", new_file, 0, 0)
open_btn = make_action_button(button_frame, "Open File", open_file, 0, 1)
project_btn = make_action_button(button_frame, "Open Project", choose_project, 0, 2)
save_btn = make_action_button(button_frame, "Save", save_file, 0, 3)
save_as_btn = make_action_button(button_frame, "Save As", lambda: save_file(True), 0, 4)
close_btn = make_action_button(button_frame, "Close Tab", close_tab, 0, 5)
theme_btn = make_action_button(button_frame, "Dark / Light", toggle_theme, 0, 6)
copy_btn = make_action_button(button_frame, "Copy Code", copy_code, 0, 7)
new_chat_btn = make_action_button(button_frame, "New Chat", new_chat, 1, 0)
history_btn = make_action_button(button_frame, "Chat History", open_chat_history, 1, 1)
clear_btn = make_action_button(button_frame, "Clear Chat", clear_chat, 1, 2)
run_btn = make_action_button(button_frame, "Run Code (F5)", run_code, 1, 3)
ask_btn = make_action_button(button_frame, "Ask AI About Code", send_editor_code, 1, 4)
find_btn = make_action_button(button_frame, "Find / Replace", find_replace_dialog, 1, 5)
fix_btn = make_action_button(button_frame, "AI Auto Error Fix", ai_auto_error_fix, 1, 6)
help_btn = make_action_button(
    button_frame, "About",
    lambda: messagebox.showinfo(
        "About CodeMate AI",
        "CodeMate AI Professional Edition 11.0\\n\\n"
        "A desktop coding assistant for Python, C, C++ and Java."
    ), 1, 7
)
buttons = [new_btn, open_btn, project_btn, save_btn, save_as_btn, close_btn,
           theme_btn, copy_btn, new_chat_btn, history_btn, clear_btn, run_btn,
           ask_btn, find_btn, fix_btn, help_btn]

# Professional application menu
app_menu = tk.Menu(root)
file_menu = tk.Menu(app_menu, tearoff=0)
file_menu.add_command(label="New File", command=new_file, accelerator="Ctrl+N")
file_menu.add_command(label="Open File...", command=open_file, accelerator="Ctrl+O")
file_menu.add_command(label="Open Project...", command=choose_project)
file_menu.add_separator()
file_menu.add_command(label="Save", command=save_file, accelerator="Ctrl+S")
file_menu.add_command(label="Save As...", command=lambda: save_file(True), accelerator="Ctrl+Shift+S")
file_menu.add_separator()
file_menu.add_command(label="Exit", command=root.destroy)
app_menu.add_cascade(label="File", menu=file_menu)

edit_menu = tk.Menu(app_menu, tearoff=0)
edit_menu.add_command(label="Find / Replace", command=find_replace_dialog, accelerator="Ctrl+F")
edit_menu.add_command(label="Copy AI Code", command=copy_code)
app_menu.add_cascade(label="Edit", menu=edit_menu)

run_menu = tk.Menu(app_menu, tearoff=0)
run_menu.add_command(label="Run Current Program", command=run_code, accelerator="F5")
run_menu.add_command(label="Ask AI About Current Code", command=send_editor_code)
run_menu.add_command(label="AI Auto Error Fix", command=ai_auto_error_fix)
app_menu.add_cascade(label="Run", menu=run_menu)

chat_menu = tk.Menu(app_menu, tearoff=0)
chat_menu.add_command(label="New Chat", command=new_chat)
chat_menu.add_command(label="Chat History", command=open_chat_history)
chat_menu.add_command(label="Clear Chat", command=clear_chat)
app_menu.add_cascade(label="Chat", menu=chat_menu)

help_menu = tk.Menu(app_menu, tearoff=0)
help_menu.add_command(label="About CodeMate AI", command=lambda: messagebox.showinfo(
    "About CodeMate AI",
    "CodeMate AI Professional Edition 11.0\\n\\n"
    "Desktop coding assistant for Python, C, C++ and Java."
))
app_menu.add_cascade(label="Help", menu=help_menu)
root.config(menu=app_menu)

def apply_professional_style():
    bg = "#171923"
    panel = "#222638"
    editor_bg = "#292f45"
    field_bg = "#111827"
    fg = "#edf2f7"
    muted = "#aab4c5"
    accent = "#4f8cff"
    root.configure(bg=bg)
    for frame in (content_frame, toolbar, language_frame, left_frame,
                  right_frame, entry_frame, button_frame, page_shell):
        try:
            frame.configure(bg=bg)
        except Exception:
            pass
    for widget in (title, language_label, status, chat_label, input_label,
                   output_label, ai_label, project_label, project_label2):
        try:
            widget.configure(bg=bg, fg=fg)
        except Exception:
            pass
    title.configure(fg="#8db5ff")
    for widget in (chat, input_box, output_box):
        widget.configure(
            bg=field_bg, fg=fg, insertbackground=fg,
            selectbackground=accent, selectforeground="#ffffff",
            relief=tk.FLAT, bd=8, padx=8, pady=7
        )
    entry.configure(
        bg=field_bg, fg=fg, insertbackground=fg,
        selectbackground=accent, selectforeground="#ffffff"
    )
    status.configure(bg=panel, fg=muted, padx=8, pady=6)
    for button in buttons:
        button.configure(
            bg=accent if button is run_btn else panel,
            fg="#ffffff", activebackground="#3975df",
            activeforeground="#ffffff", relief=tk.FLAT,
            bd=0, padx=5, pady=6
        )
    send_btn.configure(
        bg=accent, fg="#ffffff", activebackground="#3975df",
        activeforeground="#ffffff", relief=tk.FLAT, bd=0,
        font=("Arial", 10, "bold"), padx=8, pady=5
    )
    style = ttk.Style()
    try:
        style.theme_use("clam")
        style.configure("TNotebook", background=bg, borderwidth=0)
        style.configure("TNotebook.Tab", background=panel, foreground=fg,
                        padding=(12, 7), font=("Arial", 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", accent)],
                  foreground=[("selected", "#ffffff")])
        style.configure("Treeview", background=editor_bg, foreground=fg,
                        fieldbackground=editor_bg, rowheight=24,
                        font=("Arial", 9))
        style.configure("Treeview.Heading", background=panel, foreground=fg)
        style.configure("TCombobox", fieldbackground=field_bg,
                        background=panel, foreground=fg)
    except Exception:
        pass
    for tab in tabs.values():
        tab["editor"].configure(
            bg=editor_bg, fg=fg, insertbackground=fg,
            selectbackground=accent, selectforeground="#ffffff",
            relief=tk.FLAT, bd=8, padx=8, pady=7
        )
        tab["gutter"].configure(bg=bg, fg=muted)
    page_canvas.configure(bg=bg)

entry.bind("<Return>", lambda event: ask_ai())
apply_professional_style()
set_theme()
load_chat_history()
install_shortcuts()
root.after(30000, auto_save_files)
root.mainloop()
