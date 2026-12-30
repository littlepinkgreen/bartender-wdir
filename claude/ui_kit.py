"""界面组件库：基于CustomTkinter的现代化控件与对话框。

业务代码沿用tkinter的 config(state=..., bg=..., fg=...) 写法，由这里的控件转换为统一的新配色，
因此更换界面时不需要改动打印、扫描、数据库等业务逻辑。
"""
import ctypes
import os
import tkinter as tk
from tkinter import ttk
import winsound
import customtkinter as ctk

ctk.set_appearance_mode("light")

FONT = "Microsoft YaHei UI"
MONO = "Consolas"
ICON_FONT = "Segoe MDL2 Assets"

BG = "#F1F5F9"
CARD = "#FFFFFF"
HEADER = "#0F172A"
TEXT = "#1E293B"
MUTED = "#64748B"
BORDER = "#E2E8F0"
INPUT_BORDER = "#CBD5E1"
READONLY_BG = "#F1F5F9"
PRIMARY = "#2563EB"
SUCCESS = "#16A34A"
WARNING = "#D97706"
DANGER = "#DC2626"

# 按钮样式：(底色, 悬停色, 文字色)
BUTTON_KINDS = {
    "primary": (PRIMARY, "#1D4ED8", "white"),
    "success": (SUCCESS, "#15803D", "white"),
    "warning": (WARNING, "#B45309", "white"),
    "danger": (DANGER, "#B91C1C", "white"),
    "neutral": ("#E2E8F0", "#CBD5E1", TEXT),
}
# 业务代码中的颜色 -> 新配色
BUTTON_COLORS = {"#27ae60": "success", "#f39c12": "warning", "#3498db": "primary",
                 "#2ecc71": "success", "#e74c3c": "danger", "#95a5a6": "neutral"}
TEXT_COLORS = {"#27ae60": SUCCESS, "#e74c3c": DANGER, "#7f8c8d": MUTED, "#ff6b6b": "#FCA5A5",
               "green": SUCCESS, "orange": WARNING, "red": DANGER}


def font(size=14, bold=False, family=FONT):
    return ctk.CTkFont(family=family, size=size, weight="bold" if bold else "normal")


def scaling(widget):
    """当前窗口的显示缩放比例，用于无法自动缩放的原生控件"""
    return ctk.ScalingTracker.get_window_dpi_scaling(widget.winfo_toplevel())


def app_is_active():
    """本程序是否为当前活动程序"""
    pid = ctypes.c_ulong()
    user32 = ctypes.windll.user32
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value == os.getpid()


def keep_focus_on_click(window):
    """取消CustomTkinter“点击任意处即转移焦点”的全局绑定，避免误点空白后扫码枪输入丢失"""
    window.unbind_all("<Button-1>")


# ---------------------------- 基础控件 ----------------------------

class Label(ctk.CTkLabel):
    def __init__(self, master, text="", size=14, bold=False, color=TEXT, family=FONT, **kw):
        super().__init__(master, text=text, font=font(size, bold, family), text_color=color, **kw)

    def config(self, **kw):
        kw.pop("bg", None)
        if "fg" in kw:
            color = kw.pop("fg")
            kw["text_color"] = TEXT_COLORS.get(color, color)
        self.configure(**kw)


class Button(ctk.CTkButton):
    def __init__(self, master, text, command, kind="primary", size=14, width=90, height=38, state="normal"):
        self._kind = kind
        super().__init__(master, text=text, command=command, font=font(size, True), width=width, height=height,
                         corner_radius=8, text_color_disabled="#94A3B8")
        self.config(state=state)

    def config(self, **kw):
        # 禁用外观由state决定，灰色底色无需单独处理
        self._kind = BUTTON_COLORS.get(kw.pop("bg", None), self._kind)
        state = kw.get("state", self.cget("state"))
        color, hover, text = BUTTON_KINDS[self._kind]
        disabled = state == "disabled"
        self.configure(fg_color="#E2E8F0" if disabled else color, hover_color=hover, text_color=text,
                       cursor="arrow" if disabled else "hand2", **kw)


class Entry(ctk.CTkEntry):
    DEFAULT_BGS = ("white", "#FAFAFA")

    def __init__(self, master, textvariable=None, size=14, family=FONT, width=140, height=36, state="normal", **kw):
        self._custom_bg = None
        super().__init__(master, textvariable=textvariable, font=font(size, family=family), width=width,
                         height=height, corner_radius=8, border_width=1, border_color=INPUT_BORDER,
                         text_color=TEXT, **kw)
        self.bind("<FocusIn>", lambda e: self.configure(border_color=PRIMARY))
        self.bind("<FocusOut>", lambda e: self.configure(border_color=INPUT_BORDER))
        self.config(state=state)

    def config(self, **kw):
        if "bg" in kw:
            bg = kw.pop("bg")
            self._custom_bg = None if bg in self.DEFAULT_BGS else bg
        state = kw.get("state", self.cget("state"))
        if self._custom_bg:
            color = self._custom_bg
        else:
            color = CARD if state == "normal" else READONLY_BG
        self.configure(fg_color=color, **kw)


class PreviewEntry(ctk.CTkEntry):
    """深色底的序列号预览框，内容可选中复制"""
    def __init__(self, master):
        super().__init__(master, font=font(21, True, MONO), height=36, border_width=0, fg_color=HEADER,
                         text_color="#4ADE80", state="readonly")

    def config(self, **kw):
        self.configure(**kw)


class ResultEntry(Entry):
    """检索结果框：“是/重复/否”以不同颜色显示"""
    def insert(self, index, string):
        if string.startswith("是"):
            color = WARNING if "重复" in string else SUCCESS
        else:
            color = MUTED if string == "否" else TEXT
        self.configure(text_color=color)
        return super().insert(index, string)


class Combobox(ttk.Combobox):
    """只读下拉框（选项较多时可滚动）"""
    def __init__(self, master, textvariable, values, width):
        scale = scaling(master)
        style = ttk.Style(master)
        if style.theme_use() != "clam":
            style.theme_use("clam")
        style.configure("Modern.TCombobox", padding=(round(8 * scale), round(6 * scale)), arrowsize=round(14 * scale),
                        foreground=TEXT, background=CARD, bordercolor=INPUT_BORDER, lightcolor=CARD, darkcolor=CARD,
                        arrowcolor=MUTED, relief="flat")
        style.map("Modern.TCombobox", fieldbackground=[("readonly", CARD)], selectbackground=[("readonly", CARD)],
                  selectforeground=[("readonly", TEXT)], bordercolor=[("focus", PRIMARY)],
                  background=[("active", READONLY_BG)])
        box_font = (FONT, -round(14 * scale))
        root = master.winfo_toplevel()
        root.option_add("*TCombobox*Listbox.font", box_font)
        root.option_add("*TCombobox*Listbox.background", CARD)
        root.option_add("*TCombobox*Listbox.foreground", TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", PRIMARY)
        root.option_add("*TCombobox*Listbox.selectForeground", "white")
        super().__init__(master, textvariable=textvariable, values=values, width=width, state="readonly",
                         font=box_font, style="Modern.TCombobox")
        # 滚动页面时鼠标经过下拉框，不应误改年月等数值
        self.bind("<MouseWheel>", lambda e: "break")


class HistoryList(tk.Listbox):
    def __init__(self, master):
        super().__init__(master, font=(MONO, -round(15 * scaling(master))), width=1, height=1, bd=0, bg=CARD, fg=TEXT,
                         highlightthickness=0, selectbackground="#DBEAFE", selectforeground=TEXT, activestyle="none",
                         takefocus=False)


class OptionGroup(ctk.CTkFrame):
    """单选按钮组：选中项高亮"""
    def __init__(self, master, variable, options, cols, states, command):
        super().__init__(master, fg_color="transparent")
        self.variable, self.command, self.buttons = variable, command, {}
        for i, (text, value) in enumerate(options):
            self.grid_columnconfigure(i % cols, weight=1, uniform="option")
            button = ctk.CTkButton(self, text=text, font=font(13), width=60, height=34, corner_radius=8,
                                   border_width=1, state=states[i], text_color_disabled="#B6C2D1",
                                   command=lambda v=value: self.choose(v))
            button.grid(row=i // cols, column=i % cols, sticky="ew", padx=3, pady=3)
            self.buttons[value] = button
        variable.trace_add("write", lambda *a: self.refresh())
        self.refresh()

    def choose(self, value):
        self.variable.set(value)
        self.command()

    def refresh(self):
        for value, button in self.buttons.items():
            if button.cget("state") == "disabled":
                button.configure(fg_color="#F8FAFC", border_color=BORDER)
            elif value == self.variable.get():
                button.configure(fg_color=PRIMARY, hover_color="#1D4ED8", border_color=PRIMARY, text_color="white")
            else:
                button.configure(fg_color=CARD, hover_color="#EFF6FF", border_color=INPUT_BORDER, text_color=TEXT)


class Stepper(ctk.CTkFrame):
    """数量输入：可直接键入，也可用 -/+ 调整"""
    def __init__(self, master, variable, low=0, high=99):
        super().__init__(master, fg_color="transparent")
        self.variable, self.low, self.high = variable, low, high
        self.minus = Button(self, "－", lambda: self.step(-1), "neutral", width=36, height=36)
        self.plus = Button(self, "＋", lambda: self.step(1), "neutral", width=36, height=36)
        self.minus.pack(side="left")
        Entry(self, textvariable=variable, width=56, justify="center").pack(side="left", padx=4)
        self.plus.pack(side="left")

    def step(self, delta):
        try:
            value = int(self.variable.get()) + delta
        except ValueError:
            value = self.low
        self.variable.set(str(min(max(value, self.low), self.high)))


class StatusBanner(ctk.CTkFrame):
    """扫描状态横幅：业务代码的fg颜色转换为横幅底色；过长内容不会撑开页面"""
    COLORS = {"green": SUCCESS, "orange": WARNING, "red": DANGER}

    def __init__(self, master, height=64):
        super().__init__(master, height=height, corner_radius=12)
        self.text, self.color = "", None
        self.label = Label(self, size=22, bold=True, color="white")
        self.label.place(relx=0.5, rely=0.5, anchor="center")

    def config(self, text=None, fg=None):
        if fg is not None:
            self.color = self.COLORS.get(fg, fg)
            self.configure(fg_color=self.color)
            self.label.configure(bg_color=self.color)
        if text is not None:
            self.text = text
            self.label.configure(text=text if len(text) <= 60 else text[:60] + "…")  # 过长时保留开头的状态文字
        self.update_idletasks()  # 立即重绘，避免报警声播放期间仍显示旧状态


class MenuTile(ctk.CTkFrame):
    """主菜单功能卡片，用法与按钮一致"""
    def __init__(self, master, icon, title, detail, color, command):
        super().__init__(master, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        self.color, self.command, self.state = color, command, "normal"
        self.icon = ctk.CTkLabel(self, text=icon, font=font(30, family=ICON_FONT), text_color="white",
                                 fg_color=color, corner_radius=14, width=68, height=68)
        self.icon.pack(side="left", padx=(28, 20), pady=28)
        texts = ctk.CTkFrame(self, fg_color="transparent")
        texts.pack(side="left", fill="x", expand=True, padx=(0, 20))
        self.title = Label(texts, title, 20, True)
        self.title.pack(anchor="w")
        self.detail = Label(texts, detail, 13, color=MUTED)
        self.detail.pack(anchor="w")
        for widget in (self, self.icon, texts, self.title, self.detail):
            widget.bind("<Button-1>", lambda e: self.invoke())
            widget.bind("<Enter>", lambda e: self.highlight(True))
            widget.bind("<Leave>", lambda e: self.highlight(False))
        self.config(state="normal")

    def invoke(self):
        if self.state != "disabled":
            self.command()

    def highlight(self, on):
        self.configure(border_color=self.color if on and self.state != "disabled" else BORDER)

    def config(self, state=None, bg=None):
        if state is None:
            return
        self.state = state
        disabled = state == "disabled"
        tk.Frame.configure(self, cursor="arrow" if disabled else "hand2")
        self.configure(fg_color="#F8FAFC" if disabled else CARD)
        self.icon.configure(fg_color="#CBD5E1" if disabled else self.color)
        self.title.configure(text_color="#94A3B8" if disabled else TEXT)
        self.detail.configure(text_color="#94A3B8" if disabled else MUTED)


class TabView(ctk.CTkFrame):
    """分段式标签页"""
    def __init__(self, master, titles, on_change):
        super().__init__(master, fg_color="transparent")
        self.on_change = on_change
        self.bar = ctk.CTkSegmentedButton(self, values=titles, command=self.select, font=font(15, True), height=42,
                                          corner_radius=10, fg_color="#E2E8F0", selected_color=PRIMARY,
                                          selected_hover_color="#1D4ED8", unselected_color="#E2E8F0",
                                          unselected_hover_color="#CBD5E1", text_color="white")
        self.bar.pack(anchor="w", pady=(0, 14))
        self.tabs = {title: ctk.CTkFrame(self, fg_color="transparent") for title in titles}
        self.current = None
        self.select(titles[0])

    def select(self, title):
        if self.current:
            self.tabs[self.current].pack_forget()
        self.current = title
        self.tabs[title].pack(fill="both", expand=True)
        self.bar.set(title)
        for name, button in self.bar._buttons_dict.items():
            button.configure(text_color="white" if name == title else TEXT)
        self.on_change()


# ---------------------------- 页面结构 ----------------------------

def page_header(page, title, on_back):
    bar = ctk.CTkFrame(page, fg_color=HEADER, corner_radius=0)
    bar.pack(fill="x")
    Label(bar, title, 20, True, "white").pack(side="left", padx=28, pady=14)
    back = Button(bar, "返回主菜单", on_back, "neutral", width=120)
    back.pack(side="right", padx=28)
    return bar


class ScrollArea(ctk.CTkScrollableFrame):
    """内容区：空间足够时与普通容器相同，屏幕较小时显示滚动条"""
    def __init__(self, master):
        super().__init__(master, fg_color="transparent", corner_radius=0)
        self._parent_canvas.configure(yscrollcommand=self.on_scroll)

    def on_scroll(self, first, last):
        self._scrollbar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self._scrollbar.grid_remove()
        else:
            self._scrollbar.grid()


def page_footer(page):
    Label(page, "出品方：上海锎文电子科技有限公司", 11, color="#94A3B8", height=16).pack(side="bottom", pady=(2, 6))


def card(master, title):
    """白色圆角卡片，返回 (卡片, 内容区)"""
    frame = ctk.CTkFrame(master, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
    Label(frame, title, 15, True, height=22).pack(anchor="w", padx=18, pady=(10, 2))
    body = ctk.CTkFrame(frame, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=18, pady=(2, 12))
    return frame, body


# ---------------------------- 对话框 ----------------------------

class Dialog(tk.Toplevel):
    """模态对话框基类：回车确认，Esc取消"""
    def __init__(self, title, parent=None):
        self.owner = (parent or tk._get_default_root()).winfo_toplevel()
        super().__init__(self.owner, bg=CARD)
        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.result = None
        self.previous_focus = self.owner.focus_lastfor() or self.owner
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.body = ctk.CTkFrame(self, fg_color=CARD, bg_color=CARD, corner_radius=0)
        self.body.pack(padx=0, pady=0)

    def add_buttons(self, buttons):
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(anchor="e", padx=24, pady=(6, 20))
        for text, kind, command in buttons:
            Button(row, text, command, kind, width=96).pack(side="left", padx=(10, 0))

    def close(self, result=None):
        self.result = result
        # 关闭前先把焦点交还主窗口，否则紧接着弹出的对话框或扫描框可能收不到键盘输入
        self.grab_release()
        if self.previous_focus.winfo_exists():
            self.previous_focus.focus_set()
        self.destroy()

    def run(self, focus=None):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        if self.owner.winfo_viewable():
            self.transient(self.owner)
            x = self.owner.winfo_rootx() + (self.owner.winfo_width() - w) // 2
            y = self.owner.winfo_rooty() + (self.owner.winfo_height() - h) // 2
        else:
            x, y = (self.winfo_screenwidth() - w) // 2, (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        target = focus or self.body
        if app_is_active():
            target.focus_force()  # Windows下连续弹出对话框时，仅focus_set会间歇性收不到键盘输入
        else:
            target.focus_set()    # 其他程序（如Bartender）在前台时不抢占焦点
        self.wait_window()
        return self.result


class ModernMessageBox:
    """与tkinter.messagebox用法相同"""
    ICONS = {"info": ("\uE946", PRIMARY), "warning": ("\uE7BA", WARNING), "error": ("\uEA39", DANGER),
             "question": ("\uE9CE", PRIMARY)}

    @classmethod
    def _show(cls, kind, title, message, parent, confirm, cancel=None):
        dialog = Dialog(title, parent)
        icon, color = cls.ICONS[kind]
        content = ctk.CTkFrame(dialog.body, fg_color="transparent")
        content.pack(fill="x", padx=24, pady=(24, 10))
        ctk.CTkLabel(content, text=icon, font=font(32, family=ICON_FONT), text_color=color).pack(side="left", anchor="n")
        texts = ctk.CTkFrame(content, fg_color="transparent")
        texts.pack(side="left", padx=(18, 0))
        Label(texts, title, 17, True).pack(anchor="w")
        Label(texts, message, 14, color="#475569", justify="left", anchor="w", wraplength=420,
              width=260).pack(anchor="w", pady=(4, 0))
        buttons = [(confirm, "danger" if kind == "error" else "primary", lambda: dialog.close(True))]
        if cancel:
            buttons.insert(0, (cancel, "neutral", lambda: dialog.close(False)))
        dialog.add_buttons(buttons)
        dialog.bind("<Return>", lambda e: dialog.close(True))
        dialog.bind("<Escape>", lambda e: dialog.close(False))
        sound = {"error": winsound.MB_ICONHAND, "warning": winsound.MB_ICONEXCLAMATION}.get(kind, winsound.MB_ICONASTERISK)
        winsound.MessageBeep(sound)
        return bool(dialog.run())

    @classmethod
    def showinfo(cls, title, message, parent=None):
        cls._show("info", title, message, parent, "确定")
        return "ok"

    @classmethod
    def showwarning(cls, title, message, parent=None):
        cls._show("warning", title, message, parent, "确定")
        return "ok"

    @classmethod
    def showerror(cls, title, message, parent=None):
        cls._show("error", title, message, parent, "确定")
        return "ok"

    @classmethod
    def askyesno(cls, title, message, parent=None):
        return cls._show("question", title, message, parent, "是", "否")

    @classmethod
    def askokcancel(cls, title, message, parent=None):
        return cls._show("question", title, message, parent, "确定", "取消")


class ModernSimpleDialog:
    """与tkinter.simpledialog用法相同：确定返回文本，取消或关闭返回None"""
    @staticmethod
    def askstring(title, prompt, show=None, parent=None):
        dialog = Dialog(title, parent)
        Label(dialog.body, prompt, 15, True).pack(anchor="w", padx=24, pady=(22, 8))
        entry = Entry(dialog.body, width=340, height=42, size=15, show="●" if show else "")
        entry.pack(padx=24, pady=(0, 12))
        accept = lambda e=None: dialog.close(entry.get())
        dialog.add_buttons([("取消", "neutral", dialog.close), ("确定", "primary", accept)])
        dialog.bind("<Return>", accept)
        dialog.bind("<Escape>", lambda e: dialog.close())
        return dialog.run(entry)


def show_result(parent, title, text, passed, button_text):
    """比对结果对话框"""
    dialog = Dialog(title, parent)
    color = SUCCESS if passed else DANGER
    ctk.CTkLabel(dialog.body, text="\uE73E" if passed else "\uE711", font=font(44, family=ICON_FONT),
                 text_color="white", fg_color=color, corner_radius=48, width=96, height=96).pack(padx=180, pady=(32, 14))
    Label(dialog.body, text, 28, True, color).pack()
    Button(dialog.body, button_text, dialog.close, "primary", 15, width=160, height=42).pack(pady=(20, 28))
    dialog.run()
