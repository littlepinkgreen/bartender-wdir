import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
import sqlite3
import json
import os
import subprocess
from datetime import datetime
import csv
import pygetwindow as gw
import pyautogui
from collections import deque
import winsound

# 使用期限配置
EXPIRATION_FILE = "expiration.dat"  # 存储期限日期的文件（加密格式）
RENEW_PASSWORD = "admin990507"      # 续期密码
ENCRYPT_KEY = b"admin990507"   # 加密密钥（仅程序内部使用）

def xor_encrypt(data, key):
    """简单的XOR加密，防止手动修改"""
    return bytes([b ^ key[i % len(key)] for i, b in enumerate(data)])

def load_expiration_date():
    """从加密文件加载期限日期，不存在则返回默认日期"""
    default_date = datetime(2027, 2, 1)
    if os.path.exists(EXPIRATION_FILE):
        try:
            with open(EXPIRATION_FILE, "rb") as f:
                encrypted_data = f.read()
            decrypted_data = xor_encrypt(encrypted_data, ENCRYPT_KEY)
            date_str = decrypted_data.decode("utf-8").strip()
            # 验证格式是否正确
            return datetime.strptime(date_str, "%Y-%m-%d")
        except:
            # 文件被篡改或格式错误，使用默认日期并重新保存
            save_expiration_date(default_date)
            return default_date
    else:
        # 首次运行，保存默认日期
        save_expiration_date(default_date)
        return default_date

def save_expiration_date(date):
    """加密保存期限日期到文件"""
    date_str = date.strftime("%Y-%m-%d")
    encrypted_data = xor_encrypt(date_str.encode("utf-8"), ENCRYPT_KEY)
    with open(EXPIRATION_FILE, "wb") as f:
        f.write(encrypted_data)

def get_days_until_expiration():
    """计算距离期限日期的天数"""
    expiration = load_expiration_date()
    today = datetime.now().date()
    delta = expiration.date() - today
    return delta.days

def renew_expiration():
    """续期一个月并保存"""
    current_date = load_expiration_date()
    import calendar
    year = current_date.year
    month = current_date.month
    # 计算下个月的最后一天
    if month == 12:
        next_month = 1
        next_year = year + 1
    else:
        next_month = month + 1
        next_year = year
    _, last_day = calendar.monthrange(next_year, next_month)
    new_date = datetime(next_year, next_month, last_day)
    save_expiration_date(new_date)
    return new_date

# 关键文件与数据源文件名设置
GLOBAL_CONFIG = "config.json"
PRINT_RECORD_NAME = "print_record.db"
FACTORY_DATA_NAME = "factory_data.db"

# 打开时的窗口（主窗口），主要控制类
class IntegratedApp(tk.Tk):
    def __init__(self):
        super().__init__()
        #窗口标题和大小设置
        self.title("标签集成管理系统 v4.0")
        self.geometry("1400x1024")
        self.admin_password = "kw710825"
        #设置文件加载
        self.config_data = {}
        self.load_global_config()
        #总容器设置（容纳和组织其他控件）
        self.container = tk.Frame(self)
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)
        self.frames = {}
        #迭代功能类
        for F in (MainMenu, SettingsFrame , LabelProductionFrame, LabelScanFrame, DbSearchFrame):
            frame = F(parent=self.container, controller=self)
            self.frames[F.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")
        self.show_frame("MainMenu")
        self.show_unlock_dialog()
        self.refresh_all_frames()
        
        # 设置关闭确认
        self.protocol("WM_DELETE_WINDOW", self.on_closing)


    #不提倡软件exe文件到处换位置，配置文件仅在工作目录生成
    def load_global_config(self):
        if os.path.exists(GLOBAL_CONFIG):
            try:
                with open(GLOBAL_CONFIG, "r", encoding="utf-8") as f:
                    self.config_data = json.load(f)[0]
            except FileNotFoundError or UnicodeDecodeError:
                self.config_data = {}
    # 切换功能页面
    def show_frame(self, page_name):
        self.frames[page_name].tkraise()
        if page_name == "LabelScanFrame":
            self.frames[page_name].entry.focus_set()
        if page_name == "LabelProductionFrame":
            self.frames[page_name].show_unlock_dialog()

    # 检测配置文件是否齐全
    def is_base_config_valid(self):
        return all(self.config_data.get(k) for k in ["work_dir", "bt_exe", "btw_path", "printer"])
    # 刷新数控库文件的路径
    def refresh_all_frames(self):
        # 检查工厂库和打印记录文件是否存在
        if self.config_data.get("db_dir"):
            self.frames["LabelScanFrame"].refresh_db_connection()
    # 输完密码才可以使用软件
    def show_unlock_dialog(self):
        while True:
            pwd = simpledialog.askstring("权限", "请输入总权限密码：", show='*', parent=self)
            if pwd == self.admin_password:
                #self.attributes("-topmost", True)
                self.focus_force()
                return
            else:
                messagebox.showerror("错误", "密码错误", parent=self)
    
    # 关闭窗口确认
    def on_closing(self):
        if messagebox.askokcancel("确认关闭", "确定要关闭系统吗？", parent=self):
            self.destroy()

# ==========================================
# 模块零：主菜单
# ==========================================

class MainMenu(tk.Frame):
    # 将每个框架添加到主容器中, 传递控制器实例，使页面框架能够访问和调用控制器的方法
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.configure(bg="#2c3e50")
        
        # 使用网格布局实现响应式
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=2)
        self.grid_rowconfigure(2, weight=2)
        self.grid_rowconfigure(3, weight=2)
        self.grid_rowconfigure(4, weight=2)
        self.grid_rowconfigure(5, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # 使用期限提示（显示在最上方）
        self.expiration_label = tk.Label(self, font=("微软雅黑", 10), fg="white", bg="#2c3e50", cursor="hand2")
        self.expiration_label.grid(row=0, column=0, pady=10)
        
        # 设置提示文本
        title_label = tk.Label(self, text="端子标签集成管理系统", font=("微软雅黑", 20, "bold"), fg="#ecf0f1", bg="#2c3e50")
        title_label.grid(row=1, column=0)
        
        # 用于后续解包的按钮设置
        button_opt = {
            "font": ("微软雅黑", 12, "bold"),
            "pady": 12,
            "bd": 0,
            "cursor": "hand2"
        }
        
        self.btn_production = tk.Button(self, text="标签批量打印", bg="#3498db", fg="white", **button_opt,
                  command=lambda: self.safe_launch("LabelProductionFrame"), state="normal")
        self.btn_production.grid(row=2, column=0, pady=10, padx=20, sticky="ew")
        
        self.btn_scan = tk.Button(self, text="标签扫描入库", bg="#2ecc71", fg="white", **button_opt,
                  command=lambda: self.safe_launch("LabelScanFrame"), state="normal")
        self.btn_scan.grid(row=3, column=0, pady=10, padx=20, sticky="ew")
        
        self.btn_db_search = tk.Button(self, text="数据库检索", bg="#e67e22", fg="white", **button_opt,
                  command=lambda: self.controller.show_frame("DbSearchFrame"), state="normal")
        self.btn_db_search.grid(row=4, column=0, pady=10, padx=20, sticky="ew")
        
        self.btn_settings = tk.Button(self, text="基本设置", bg="#95a5a6", fg="white", **button_opt,
                  command=lambda: self.controller.show_frame("SettingsFrame"), state="normal")
        self.btn_settings.grid(row=5, column=0, pady=10, padx=20, sticky="ew")
        
        # 退出系统按钮
        btn_quit = tk.Button(self, text="退出系统", bg="#e74c3c", fg="white", **button_opt,
                  command=controller.quit, state="normal")
        btn_quit.grid(row=6, column=0, pady=10, padx=20, sticky="ew")
        
        # 出品方标签
        footer_label = tk.Label(self, text="出品方：上海锎文电子科技有限公司", font=("微软雅黑", 8), fg="#A9A9A9", bg="#2c3e50")
        footer_label.grid(row=7, column=0, pady=5)
        # 按钮创建后再调用更新方法，确保按钮已存在
        self.update_expiration_label()
        self.expiration_label.bind("<Button-1>", self.on_expiration_click)
    # 检测配置文件齐全了才可以运行标签功能
    def safe_launch(self, frame_name):
        if not self.controller.is_base_config_valid():
            messagebox.showwarning("配置不全", "请先完成路径设置！")
            self.controller.show_frame("SettingsFrame")
        else:
            self.controller.show_frame(frame_name)

    def update_expiration_label(self):
        """更新使用期限提示标签"""
        days = get_days_until_expiration()
        if days > 0:
            self.expiration_label.config(text=f"离使用期限还有{days}日")
            self.expiration_label.config(fg="white", cursor="arrow")
            # 启用所有功能按钮
            self.btn_production.config(state="normal", bg="#3498db")
            self.btn_scan.config(state="normal", bg="#2ecc71")
            self.btn_settings.config(state="normal", bg="#95a5a6")
        else:
            self.expiration_label.config(text="已到达使用期限，请出品方输入续期密码")
            self.expiration_label.config(fg="#ff6b6b", cursor="hand2")
            # 禁用所有功能按钮（只保留退出系统可用）
            self.btn_production.config(state="disabled", bg="#7f8c8d")
            self.btn_scan.config(state="disabled", bg="#7f8c8d")
            self.btn_settings.config(state="disabled", bg="#7f8c8d")

    def on_expiration_click(self, event):
        """点击期限提示标签的处理"""
        days = get_days_until_expiration()
        if days <= 0:
            pwd = simpledialog.askstring("续期", "请输入续期密码：", show='*', parent=self)
            if pwd == RENEW_PASSWORD:
                new_date = renew_expiration()
                self.update_expiration_label()
                messagebox.showinfo("成功", f"续期成功！新期限为 {new_date.strftime('%Y年%m月%d日')}", parent=self)
            elif pwd is not None:
                messagebox.showerror("错误", "密码错误", parent=self)

# ==========================================
# 模块三：设置界面
# ==========================================

class SettingsFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.configure(bg="#f0f0f0")
        self.printer_list = self.get_system_printers()
        self.setup_ui()
    # 获取打印机驱动信息
    def get_system_printers(self):
        try:
            # 每一个打印机驱动提取其打印机名称
            cmd = ['powershell', '-Command', 'Get-Printer | ForEach-Object { $_.Name }']
            output = subprocess.check_output(cmd, creationflags=0x08000000)
            printers = output.decode('gbk').splitlines()
            return [p.strip() for p in printers if p.strip()]
        except OSError:
            return ["Microsoft Print to PDF"]
    # 界面UI设置
    def setup_ui(self):
        # 导航栏
        navi_bar = tk.Frame(self, bg="#7f8c8d")
        navi_bar.pack(fill="both")
        navi_bar.grid_columnconfigure(0, weight=1)
        navi_bar.grid_columnconfigure(1, weight=1)
        
        tk.Label(navi_bar, text="系统基本设置", fg="white", bg="#7f8c8d",
                 font=("微软雅黑", 14, "bold")).grid(row=0, column=0, padx=20, sticky="w")
        tk.Button(navi_bar, text="返回主菜单", command=lambda: self.controller.show_frame("MainMenu"),
                  bg="#95a5a6", fg="white", bd=0, padx=20, pady=8,
                  font=("微软雅黑", 12, "bold")).grid(row=0, column=1, padx=20, sticky="e")
        
        # 主内容区
        main_content = tk.Frame(self, bg="#f0f0f0")
        main_content.pack(fill="both", expand=True, padx=20, pady=15)
        
        container = tk.LabelFrame(main_content, text="路径配置",
                                  padx=15, pady=15, bg="#f0f0f0", font=("微软雅黑", 12, "bold"))
        container.pack(fill="both", expand=True)
        
        # 设置网格布局权重
        container.grid_columnconfigure(0, weight=0)
        container.grid_columnconfigure(1, weight=1)
        container.grid_columnconfigure(2, weight=0)
        
        self.entries = {}
        fields = [
            ("工作目录:", "work_dir", "dir"),
            ("BTW模板路径:", "btw_path", "file"),
            ("Bartender程序:", "bt_exe", "file"),
            ("数据库目录:", "db_dir", "dir"),
            ("点检文件路径:", "check_path", "file")
        ]
        for i, (label, key, mode) in enumerate(fields):
            tk.Label(container, text=label, bg="#f0f0f0",
                     font=("微软雅黑", 12)).grid(row=i, column=0, sticky="e", pady=10, padx=5)
            var = tk.StringVar(value=self.controller.config_data.get(key, ""))
            self.entries[key] = var
            entry = tk.Entry(container, textvariable=var, font=("Arial", 10))
            entry.grid(row=i, column=1, padx=10, sticky="we")
            tk.Button(container, text="浏览",
                      command=lambda v=var, m=mode: self.pick_path(v, m),
                      padx=10).grid(row=i, column=2, padx=5)
        
        # 打印机设置
        tk.Label(container, text="默认打印机 (必填):", bg="#f0f0f0",
            font=("微软雅黑", 12)).grid(row=5, column=0, sticky="e", pady=10, padx=5)
        self.printer_var = tk.StringVar(value=self.controller.config_data.get("printer", ""))
        self.printer_combo = ttk.Combobox(container, textvariable=self.printer_var, values=self.printer_list,
                                          state="readonly", font=("Arial", 10))
        self.printer_combo.grid(row=5, column=1, padx=10, sticky="we")
        
        # 保存按钮区域
        button_frame = tk.Frame(main_content, bg="#f0f0f0")
        button_frame.pack(fill="both", pady=15)
        button_frame.grid_columnconfigure(0, weight=1)
        btn_save = tk.Button(button_frame, text="保存配置", command=self.save_settings, bg="#27ae60", fg="white",
                      font=("微软雅黑", 12, "bold"), pady=10, bd=0, cursor="hand2")
        btn_save.grid(row=0, column=0, padx=20, sticky="ew")
        
        # 页脚
        footer_frame = tk.Frame(self, bg="#f0f0f0")
        footer_frame.pack(fill="both", side="bottom")
        tk.Label(footer_frame, text="出品方：上海锎文电子科技有限公司", font=("微软雅黑", 8), fg="#A9A9A9", bg="#f0f0f0").pack(pady=5)
    # 读取路径
    def pick_path(self, var, mode):
        if mode == "dir":
            path = filedialog.askdirectory()
        elif mode == "file":
            path = filedialog.askopenfilename()
        else:
            path = ''
        if path:
            var.set(path)
    # 保存配置
    def save_settings(self):
        new_config = {
            "work_dir": self.entries["work_dir"].get(),
            "btw_path": self.entries["btw_path"].get(),
            "bt_exe": self.entries["bt_exe"].get(),
            "db_dir": self.entries["db_dir"].get(),
            "check_path": self.entries["check_path"].get(),
            "printer": self.printer_var.get()
        }
        if not all([new_config["work_dir"],
                    new_config["btw_path"],
                    new_config["bt_exe"],
                    new_config["printer"]]):
            messagebox.showwarning("提示", "基本设置不能为空！")
            return
        try:
            with open(GLOBAL_CONFIG, "w", encoding="utf-8") as f:
                json.dump([new_config], f, indent=4, ensure_ascii=False)
                self.controller.config_data = new_config
                self.controller.refresh_all_frames()
                messagebox.showinfo("成功", "设置已保存" )
        except Exception as e:
            messagebox.showerror("错误", str(e))

# ==========================================
# 模块一：标签批量打印
# ==========================================
class LabelProductionFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.admin_password = "sah730528"
        self.configure(bg="#f0f0f0")
        # 标签字段变量
        self.vars = {
            "A": tk.StringVar(value="Y"),
            "B": tk.StringVar(value="B5"),
            "C": tk.StringVar(value=datetime.now().strftime("%Y")),
            "D": tk.StringVar(value=datetime.now().strftime("%m")),
            "E": tk.StringVar(value="0"),
            "F": tk.StringVar(value="2"),
            "G": tk.StringVar(value="12"),
            "H_START": tk.StringVar(value="1"),
            "H_AMOUNT": tk.StringVar(value="4000"),
            "I": tk.StringVar(value=""),
            "J": tk.StringVar(value="1"),
            "K": tk.StringVar(value=""),
            "L": tk.StringVar(value=""),
            "EXPORT_START_YEAR": tk.StringVar(value=datetime.now().strftime("%Y")),
            "EXPORT_START_MONTH": tk.StringVar(value=datetime.now().strftime("%m")),
            "EXPORT_START_DAY": tk.StringVar(value=datetime.now().strftime("%d")),
            "EXPORT_END_YEAR": tk.StringVar(value=datetime.now().strftime("%Y")),
            "EXPORT_END_MONTH": tk.StringVar(value=datetime.now().strftime("%m")),
            "EXPORT_END_DAY": tk.StringVar(value=datetime.now().strftime("%d"))
        }
        self.setup_ui()
        self.update_result() #进入程序便自动刷新序列号
    def setup_ui(self):
        label_style = {
            "padx": 10,
            "pady": 5,
            "bg": "#f0f0f0",
            "font": ("微软雅黑", 10, "bold")
        }
        radio_style = {
            "indicatoron": False,
            "relief": "raised",
            "bd": 1,
            "font": ("微软雅黑", 10),
            "selectcolor": "#cfe2ff",
            "pady": 5
        }
        navi_bar = tk.Frame(self, bg="#34495e")
        navi_bar.pack(fill="both")
        navi_bar.grid_columnconfigure(0, weight=1)
        navi_bar.grid_columnconfigure(1, weight=1)
        
        tk.Label(navi_bar, text="标签批量打印", fg="white", bg="#34495e",
                 font=("微软雅黑", 12, "bold")).grid(row=0, column=0, padx=20, sticky="w")
        tk.Button(navi_bar, text="返回主菜单", command=lambda: self.controller.show_frame("MainMenu"),
                  bg="#7f8c8d", fg="white", bd=0, padx=20, pady=8,
                  font=("微软雅黑", 12, "bold")).grid(row=0, column=1, padx=20, sticky="e")
        # 主内容区
        main_content = tk.Frame(self, bg="#f0f0f0")
        main_content.pack(fill="both", expand=True, padx=20, pady=5)
        
        # 基本信息输入框
        data_frame = tk.Frame(main_content, bg="#f0f0f0")
        data_frame.pack(fill = "both", pady=5)
        row1 = tk.Frame(data_frame, bg="#f0f0f0")
        row1.pack(fill = "both", pady=5)
        self.create_entry(row1, "A-端子识别:", self.vars["A"], 8, "disabled")
        self.create_entry(row1, "B-外壳种类:", self.vars["B"], 8, "disabled")
        self.create_combobox(row1, "C-制造年份:", self.vars["C"], [str(date).zfill(4) for date in range(2000,2100)], 4)
        self.create_combobox(row1, "D-制造月份:", self.vars["D"], [str(date).zfill(2) for date in range(1, 13)], 4)
        self.create_entry(row1, "K-电力预留:", self.vars["K"], 8, "normal")
        self.create_entry(row1, "L-东邦预留:", self.vars["L"], 8, "normal")
        # 选项
        for text, var, options, cols in [
            ("E-相线电压", "E",
             [("0: 单相2线 100V", "0"), ("1: 单相2线 200V", "1"), ("2: 单相3线 100/200V", "2"), ("3: 三相3线 200V", "3"),
              ("4: 单相、三相3线 100/200V", "4"), ("5: 单相2线 100V,200V", "5")], 3),
            ("F-容量范围", "F",
             [("1: 5A", "1"), ("2: 30A", "2"), ("3: 60A", "3"), ("4: 120A", "4"), ("5: 200A", "5"), ("6: 250A", "6")], 3),
            ("G-制造商", "G",
             [("12: 厂家12", "12"), ("Z : 厂家Z ", "Z ")], 2),
            ("J-构造类别区分", "J",
             [("1: 单独计器 压线螺丝", "1"), ("2: 120A 端子固定开闭", "2"), ("3: 120A 压接端子", "3"),
              ("4: 250A 5端子", "4"), ("5: 250A 6端子", "5"), ("6: 5A 压线螺丝", "6")], 2)
        ]:
            option_group = tk.LabelFrame(main_content, text=text, **label_style)
            option_group.pack(fill = "both", padx=20, pady=2)
            if var == "E":
                # E-相线电压：启用第1、2、5个选项（索引0、1、4）
                state = ["normal", "normal", "disabled", "disabled", "normal", "disabled"]
            elif var == "F":
                # F-容量范围：启用第2、3、4个选项（索引1、2、3）
                state = ["disabled", "normal", "normal", "normal", "disabled", "disabled"]
            elif var == "J":
                # G-制造商：启用第1个选项（索引0）
                state = ["normal", "disabled", "disabled", "disabled", "disabled", "disabled"]
            else:
                state = "normal"
            self.build_radios(option_group, self.vars[var], options, cols, state, **radio_style)
        # 序号设置
        h_frame = tk.Frame(main_content, bg="#f0f0f0")
        h_frame.pack(fill = "both", padx=20, pady=5)
        row_hi = tk.Frame(h_frame, bg="#f0f0f0")
        row_hi.pack(fill = "both", pady=5)
        self.hstart_entry = self.create_entry(row_hi, "H-起始制造编号:", self.vars["H_START"], 8, "normal")
        self.create_entry(row_hi, "H-连续打印数量:", self.vars["H_AMOUNT"], 8, "normal")
        self.hend_entry = self.create_entry(row_hi, "H-最末制造编号:", tk.StringVar(
            value = str(
                int(self.vars["H_START"].get() if self.vars["H_START"].get() else 0) +
                int(self.vars["H_AMOUNT"].get() if self.vars["H_AMOUNT"].get() else 0) - 1).zfill(7)), 8, "disabled")
        
        # I-型号名自动生成
        self.i_entry = self.create_entry(row_hi, "I-型号名:", tk.StringVar(value=self.calculate_i_value()), 8, "disabled")

        # 导出打印记录按钮
        export_frame = tk.LabelFrame(main_content, text="打印记录导出", **label_style)
        export_frame.pack(fill = "both", padx=20, pady=5)
        tk.Label(export_frame, text="范围:", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_START_YEAR"],
                             [str(date).zfill(4) for date in range(2000, 2100)], 4)
        tk.Label(export_frame, text="年", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_START_MONTH"],
                             [str(date).zfill(2) for date in range(1, 13)], 2)
        tk.Label(export_frame, text="月", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_START_DAY"],
                             [str(date).zfill(2) for date in range(1, 32)], 2)
        tk.Label(export_frame, text="日", bg="#f0f0f0").pack(side="left", padx=5)
        tk.Label(export_frame, text="——", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_END_YEAR"],
                             [str(date).zfill(4) for date in range(2000, 2100)], 4)
        tk.Label(export_frame, text="年", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_END_MONTH"],
                             [str(date).zfill(2) for date in range(1, 13)], 2)
        tk.Label(export_frame, text="月", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(export_frame, "", self.vars["EXPORT_END_DAY"],
                             [str(date).zfill(2) for date in range(1, 32)], 2)
        tk.Label(export_frame, text="日", bg="#f0f0f0").pack(side="left", padx=5)

        tk.Button(export_frame, text="导出打印记录", command=lambda: self.export_record_csv("打印记录"),
                  bg="#9b59b6", fg="white", font=("微软雅黑",12,"bold"), padx=20).pack(side="left", padx=(100,20))
        # 结果序列号与任务按钮
        bottom = tk.Frame(self, bg="#2c3e50", pady=10)
        bottom.pack(fill="both")
        bottom.grid_columnconfigure(0, weight=0)
        bottom.grid_columnconfigure(1, weight=1)
        bottom.grid_columnconfigure(2, weight=0)
        bottom.grid_columnconfigure(3, weight=0)
        
        tk.Label(bottom, text="示例代码", fg="white", bg="#34495e",
                 font=("微软雅黑", 12, "bold")).grid(row=0, column=0, padx=15, sticky="w")
        
        self.result_entry = tk.Entry(bottom, font=("Consolas", 15, "bold"), justify="center", state="readonly",
                                  readonlybackground="#2c3e50", fg="#2ecc71", bd=1, highlightbackground="white", highlightthickness=2)
        self.result_entry.grid(row=0, column=1, padx=10, sticky="we")

        self.button_check = tk.Button(bottom, text="检测重复并生成任务", command=self.check_and_prepare,
                  bg="#f39c12", fg="white", font=("微软雅黑", 12, "bold"), padx=20, pady=10,
                  bd=0, cursor="hand2")
        self.button_check.grid(row=0, column=2, padx=10)
        
        self.button_print = tk.Button(bottom, text="执行Bartender打印", command=self.do_button_print,
                                   state="disabled", bg="#7f8c8d", fg="white", font=("微软雅黑", 12, "bold"), padx=20,
                                   pady=10, bd=0, cursor="hand2")
        self.button_print.grid(row=0, column=3, padx=10)
        tk.Label(self, text="出品方：上海锎文电子科技有限公司", font=("微软雅黑", 8), fg="#A9A9A9", bg="#f0f0f0").pack(side="bottom", pady=5)
    # 快捷创建输入框
    def create_entry(self, container, label, var, width, state):
        tk.Label(container, text=label, font=("微软雅黑", 10), bg="#f0f0f0").pack(side="left", padx=(10, 2))
        entry = tk.Entry(container, textvariable=var, width=width, font=("Arial", 10),
                 state=state)
        entry.pack(side="left", padx=5)
        var.trace_add("write", lambda *a: self.on_change()) # 监听写入事件，当输入框被修改完后调用on_change
        return entry
    # 选项变化时的协调函数
    def on_change(self):
        self.update_result()
        if hasattr(self, "button_print"): # 确保不会随意触发打印按钮
            self.button_print.config(state="disabled", bg="#7f8c8d")
    # 更新生成的序列号
    def calculate_i_value(self):
        e_value = self.vars["E"].get()
        f_value = self.vars["F"].get()
        
        # F选项对应XXX值
        f_map = {
            "2": "030",
            "3": "060",
            "4": "120"
        }
        xxx = f_map.get(f_value, "030")  # 默认值030
        
        # E选项对应Y值
        e_map = {
            "0": "1",
            "1": "2",
            "4": "3"
        }
        y = e_map.get(e_value, "1")  # 默认值1
        
        i_value = f"C{xxx}{y}A"
        self.vars["I"].set(i_value)  # 缓存到vars中
        return i_value
    
    def update_result(self):
        self.hend_entry.config(state="normal")
        self.hend_entry.delete(0, tk.END)
        self.hend_entry.insert(0,str(
                int(self.vars["H_START"].get() if self.vars["H_START"].get() else 0) +
                int(self.vars["H_AMOUNT"].get() if self.vars["H_AMOUNT"].get() else 0) - 1).zfill(7))
        self.hend_entry.config(state="disabled")
        
        # 更新I值
        self.i_entry.config(state="normal")
        self.i_entry.delete(0, tk.END)
        self.i_entry.insert(0, self.calculate_i_value())
        self.i_entry.config(state="disabled")
        
        self.result_entry.config(state="normal")
        self.result_entry.delete(0, tk.END)
        self.result_entry.insert(0, self.get_full_serial(self.vars["H_START"].get()))
        self.result_entry.config(state="readonly")
    # 按钮阵列
    def build_radios(self, container, var, options, cols, state="normal", **style):
        if isinstance(state, (list, tuple)):
            states = state
        else:
            states = [state] * len(options)
        for i, (txt, val) in enumerate(options):
            btn_state = states[i] if i < len(states) else "normal"
            tk.Radiobutton(container, text=txt, variable=var, value=val, command=self.on_change, state=btn_state, **style).grid(
                row=i // cols, column=i % cols, sticky="nsew", padx=2, pady=1)
            container.grid_columnconfigure(i % cols, weight=1)
    #
    def check_and_prepare(self):
        v = self.vars
        start_num = int(v["H_START"].get())
        amount = int(v["H_AMOUNT"].get())
        # 预读取搜索前缀，加速搜索
        prefix = (
                v["A"].get() + v["B"].get() + v["C"].get().zfill(4) + v["D"].get().zfill(2) +
                v["E"].get() + v["F"].get() + v["G"].get().ljust(2)
        )
        suffix = (
                v["I"].get() + v["J"].get() +
                v["K"].get().upper().ljust(5)[:5] + v["L"].get().upper().ljust(6)[:6]
        )
        db_dir = self.controller.config_data.get("db_dir")
        f_db_path = os.path.join(db_dir, FACTORY_DATA_NAME) if db_dir else None
        p_db_path = os.path.join(db_dir, PRINT_RECORD_NAME)
        self.task_serials = [self.get_full_serial(str(i).zfill(7)) for i in range(start_num, start_num + amount)]
        # 查询记录是否在数据库内
        # 检查print_record.db
        with sqlite3.connect(p_db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS printed_serials (serial TEXT PRIMARY KEY, dump_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常打印')")
            # 性能优化，避免逐条查询，使用IN批量查询
            placeholders = ','.join(['?'] * len(self.task_serials))
            query = f"SELECT serial FROM printed_serials WHERE serial IN ({placeholders})"
            has_conflict = conn.execute(query, self.task_serials).fetchone() is not None

            if has_conflict:
                cursor = conn.execute(
                    "SELECT MAX(CAST(SUBSTR(serial, 14, 7) AS INTEGER)) FROM printed_serials WHERE serial LIKE ? AND serial LIKE ?",
                    (f"{prefix}%",f"%{suffix}")
                )
                max_h = cursor.fetchone()[0] or 0
                messagebox.showerror("序列重复",
                                f"与打印记录库存在重复！\n最大重复H序号为:{str(max_h)}\n现将起始序号设为:{str(max_h+1)}")
                self.hstart_entry.delete(0, tk.END)
                self.hstart_entry.insert(0, str(max_h+1))
                return
        # 检查factory_data.db
        if f_db_path and os.path.exists(f_db_path):
            with sqlite3.connect(f_db_path) as conn:
                # 只检查一次表是否存在
                table_exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='valid_serials'").fetchone()
                if table_exists:
                    placeholders = ','.join(['?'] * len(self.task_serials))
                    query = f"SELECT serial FROM valid_serials WHERE serial IN ({placeholders}) LIMIT 1"
                    conflict_in_factory = conn.execute(query, self.task_serials).fetchone()
                if conflict_in_factory:
                    messagebox.showerror("序列重复", f"与扫描登记库冲突！\n代码 {conflict_in_factory[0]} 已入库，禁止打印！")
                    return

        self.save_test_json()
        self.button_print.config(state="normal", bg="#27ae60")
        messagebox.showinfo("打印准备就绪", "校验通过！打印任务准备完毕，请开始打印！")


    # 结果处生成完整序列框
    def get_full_serial(self, h_value):
        v = self.vars
        return (
            v["A"].get() + v["B"].get() + v["C"].get().zfill(4) +
            v["D"].get().zfill(2) + v["E"].get() + v["F"].get() +
            v["G"].get().ljust(2) + str(h_value).zfill(7)[:7] +
            v["I"].get() + v["J"].get() +
            v["K"].get().upper().ljust(5)[:5] + v["L"].get().upper().ljust(6)[:6]
        )
    # 保存连接Bartender的数据库文件（json字段）
    def save_test_json(self):
        v = self.vars
        conf = self.controller.config_data
        data = {
            "A": v["A"].get(), "B": v["B"].get(), "C": v["C"].get().zfill(4),
            "D": v["D"].get().zfill(2),
            "E": v["E"].get(), "F": v["F"].get(),
            "G": v["G"].get().ljust(2), 
            "H": str(int(v["H_START"].get()) + int(v["H_AMOUNT"].get()) - 1).zfill(7)[:7],
            "I": v["I"].get().ljust(6), "J": v["J"].get(),
            "K": v["K"].get().upper().ljust(5)[:5], "L": v["L"].get().upper().ljust(6)[:6],
            "AMOUNT": v["H_AMOUNT"].get(),
            "PRINTER": conf.get("printer"),
        }
        with open(os.path.join(conf.get("work_dir"), "test.json"), "w", encoding="utf-8") as f:
            json.dump([data], f, indent=4, ensure_ascii=False)
    # 开始打印
    def do_button_print(self):
        db_dir = self.controller.config_data.get("db_dir")
        p_db_path = os.path.join(db_dir, PRINT_RECORD_NAME)
        software = self.controller.config_data.get("bt_exe")
        template = self.controller.config_data.get("btw_path")
        # 检查通过后，按下打印按钮，开始存储文件
        with sqlite3.connect(p_db_path) as conn:
            data_to_insert = [(serial,) for serial in self.task_serials]
            conn.executemany("INSERT INTO printed_serials (serial) VALUES (?)", data_to_insert)
            conn.commit()  # 保存更改到本地数据库中
        cmd = f'"{software}" /AF="{template}"'
        subprocess.Popen(cmd, shell=True)
        time.sleep(5)
        # 控制Bartender程序
        bt_flag = False
        while not bt_flag:
            bartender = gw.getWindowsWithTitle("Bartender Designer")[0]
            if bartender:
                bt_flag = True
                if not bartender.isActive:
                    bartender.activate()
                pyautogui.press('enter')
                pyautogui.hotkey('ctrl', 'p')
        self.button_check.config(state="disabled", bg="#7f8c8d")
        self.button_print.config(state="disabled", bg="#7f8c8d")
        check_path = self.controller.config_data.get("check_path")
        if check_path and os.path.exists(check_path):
            if messagebox.askyesno("点检", "已启动Bartender，是否打开点检文件？"):
                os.startfile(check_path)
        messagebox.showwarning("注意","请在打印完毕后关闭Bartender标签软件！")
        self.button_check.config(state="normal", bg="#f39c12")

    # 导出打印数据记录
    def export_record_csv(self, filename_prefix):
        db_dir = self.controller.config_data.get("db_dir")
        start_date = self.vars["EXPORT_START_YEAR"].get() + '-' + self.vars["EXPORT_START_MONTH"].get() + '-' + self.vars["EXPORT_START_DAY"].get()
        end_date = self.vars["EXPORT_END_YEAR"].get() + '-' + self.vars["EXPORT_END_MONTH"].get() + '-' + self.vars["EXPORT_END_DAY"].get()
        default_filename = f"{filename_prefix}-{start_date}至{end_date}.csv"
        # 即使月份输入不严谨，也不会影响输出结果
        p_db_path = os.path.join(db_dir, PRINT_RECORD_NAME)
        if not os.path.exists(p_db_path):
            messagebox.showerror("文件不存在", "打印记录文件不存在，请在完成打印后导出！")
        save_p = filedialog.asksaveasfilename(initialfile=default_filename, defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if not save_p:
            return
        with sqlite3.connect(p_db_path) as conn:
            query = "SELECT serial, datetime(dump_time, 'localtime') AS dump_time, notes FROM printed_serials WHERE strftime('%Y-%m-%d', dump_time, 'localtime') BETWEEN ? AND ?"
            cursor = conn.execute(query, (start_date, end_date))
            with open(save_p, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["打印序列号", "批量打印时间", "打印状态"])

                count = 0
                for row in cursor:
                    writer.writerow(row)
                    count += 1
        messagebox.showinfo("成功", f"范围 {start_date} 至 {end_date} 导出完成。\n共 {count} 条记录。")

    def create_combobox(self, container, label, var, ls, width):
        tk.Label(container, text=label, font=("微软雅黑", 10), bg="#f0f0f0").pack(side="left", padx=(10, 2))
        combobox = ttk.Combobox(container, textvariable=var, values=ls, state="readonly",
                                font=("微软雅黑", 10), width=width)
        combobox.pack(side="left", padx=5)
        var.trace_add("write", lambda *a: self.on_change())  # 监听写入事件，当输入框被修改完后调用on_change
    # 输完密码才可以使用软件
    def show_unlock_dialog(self):
        while True:
            pwd = simpledialog.askstring("权限", "请输入打印权限密码：", show='*', parent=self)
            if pwd == self.admin_password:
                self.focus_force()
                return
            else:
                messagebox.showerror("错误", "密码错误", parent=self)

class LabelScanFrame(tk.Frame):
    # 参与比对的文件类型：(显示名称, 类型标识)
    COMPARE_TYPES = [("绝缘", "check"), ("画像", "portrait"), ("激光", "laser")]

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.admin_password = "asdfgh"
        self.is_locked = False
        self.last_ten = deque(maxlen=10)
        self.vars = {
            "EXPORT_START_YEAR": tk.StringVar(value=datetime.now().strftime("%Y")),
            "EXPORT_START_MONTH": tk.StringVar(value=datetime.now().strftime("%m")),
            "EXPORT_START_DAY": tk.StringVar(value=datetime.now().strftime("%d")),
            "EXPORT_END_YEAR": tk.StringVar(value=datetime.now().strftime("%Y")),
            "EXPORT_END_MONTH": tk.StringVar(value=datetime.now().strftime("%m")),
            "EXPORT_END_DAY": tk.StringVar(value=datetime.now().strftime("%d"))
        }
        self.setup_ui()
    def setup_ui(self):
        label_style = {
            "padx": 10,
            "pady": 5,
            "bg": "#f0f0f0",
            "font": ("微软雅黑", 10, "bold")
        }

        navi_bar = tk.Frame(self, bg="#27ae60")
        navi_bar.pack(fill="both")
        navi_bar.grid_columnconfigure(0, weight=1)
        navi_bar.grid_columnconfigure(1, weight=1)
        
        tk.Label(navi_bar, text="标签扫描入库", fg="white", bg="#27ae60",
                 font=("微软雅黑", 12, "bold")).grid(row=0, column=0, padx=20, sticky="w")
        tk.Button(navi_bar, text="返回主菜单", command=lambda: self.controller.show_frame("MainMenu"),
                  bg="#2ecc71", fg="white", bd=0, padx=20, pady=8,
                  font=("微软雅黑", 12, "bold")).grid(row=0, column=1, padx=20, sticky="e")
        
        # 主内容区
        main_content = tk.Frame(self, bg="#f0f0f0")
        main_content.pack(fill="both", expand=True, padx=20, pady=15)
        main_content.grid_columnconfigure(0, weight=1)
        main_content.grid_rowconfigure(0, weight=0)
        main_content.grid_rowconfigure(1, weight=0)
        main_content.grid_rowconfigure(2, weight=0)
        main_content.grid_rowconfigure(3, weight=2)
        main_content.grid_rowconfigure(4, weight=1)
        main_content.grid_rowconfigure(5, weight=1)
        
        tk.Label(main_content, text="精确长度扫描(38位)", font=("微软雅黑", 12, "bold"), bg="#f0f0f0").grid(row=0, column=0, pady=10)
        
        # 输入框和复位按钮容器
        entry_frame = tk.Frame(main_content, bg="#f0f0f0")
        entry_frame.grid(row=1, column=0, pady=10, padx=20, sticky="we")
        entry_frame.grid_columnconfigure(0, weight=1)
        
        self.entry = tk.Entry(entry_frame, font=("Consolas", 12), bg="#FAFAFA")
        self.entry.grid(row=0, column=0, sticky="we")
        # 扫描最后有一个回车键，调用扫描入库方法
        self.entry.bind('<Return>', self.process_scan)
        
        # 复位按钮
        self.reset_btn = tk.Button(entry_frame, text="复位", command=self.reset_entry,
                                   bg="#95a5a6", fg="white", font=("微软雅黑", 10, "bold"), 
                                   padx=15, pady=2)
        self.reset_btn.grid(row=0, column=1, padx=10)

        self.status_label = tk.Label(main_content, text="● 等待初始化", font=("微软雅黑", 12, "bold"), fg="orange", bg="#f0f0f0")
        self.status_label.grid(row=2, column=0, pady=5)

        # 最近成功记录、装箱数量检测、今日数量容器
        history_container = tk.Frame(main_content, bg="#f0f0f0")
        history_container.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
        history_container.grid_columnconfigure(0, weight=1)
        history_container.grid_columnconfigure(1, weight=1)
        history_container.grid_columnconfigure(2, weight=1)
        history_container.grid_rowconfigure(0, weight=1)
        
        # 最近成功记录
        history_frame = tk.LabelFrame(history_container, text="最近成功记录", padx=10, pady=10, bg="#f0f0f0")
        history_frame.grid(row=0, column=0, padx=10, sticky="nsew")
        history_frame.grid_columnconfigure(0, weight=1)
        history_frame.grid_rowconfigure(0, weight=1)
        self.history_listbox = tk.Listbox(history_frame, font=("Consolas", 12))
        self.history_listbox.grid(row=0, column=0, sticky="nsew")
        
        # 装箱数量检测
        box_count_frame = tk.LabelFrame(history_container, text="装箱数量检测", padx=10, pady=10, bg="#f0f0f0")
        box_count_frame.grid(row=0, column=1, padx=10, sticky="nsew")
        box_count_frame.grid_columnconfigure(0, weight=1)
        box_count_frame.grid_rowconfigure(0, weight=1)
        box_count_frame.grid_rowconfigure(1, weight=1)
        box_count_frame.grid_rowconfigure(2, weight=1)
        
        # 产品类型显示
        self.box_product_type_label = tk.Label(box_count_frame, text="当前产品类型：-", 
                                               font=("微软雅黑", 10), bg="#f0f0f0", fg="#555")
        self.box_product_type_label.grid(row=0, column=0, pady=5)
        
        # 装箱数量显示
        self.box_count_label = tk.Label(box_count_frame, text="0", font=("Consolas", 56, "bold"),
                                        fg="#3498db", bg="#f0f0f0")
        self.box_count_label.grid(row=1, column=0, sticky="nsew", pady=10)
        
        # 清零按钮
        self.box_clear_btn = tk.Button(box_count_frame, text="清零", command=self.clear_box_count,
                                        bg="#e74c3c", fg="white", font=("微软雅黑", 10, "bold"),
                                        padx=10, pady=2)
        self.box_clear_btn.grid(row=1, column=1, sticky="ne", padx=5, pady=5)
        
        # 每箱数量设定
        setting_frame = tk.Frame(box_count_frame, bg="#f0f0f0")
        setting_frame.grid(row=2, column=0, columnspan=2, pady=5)
        
        tk.Label(setting_frame, text="每箱数量设定：", font=("微软雅黑", 10), bg="#f0f0f0").pack(side="left", padx=5)
        self.box_limit_entry = tk.Entry(setting_frame, font=("Consolas", 10), width=8, justify="center")
        self.box_limit_entry.pack(side="left", padx=5)
        self.box_limit_entry.insert(0, "100")
        self.box_lock_btn = tk.Button(setting_frame, text="锁定", command=self.toggle_box_lock,
                                       bg="#f39c12", fg="white", font=("微软雅黑", 10, "bold"),
                                       padx=10, pady=2)
        self.box_lock_btn.pack(side="left", padx=5)
        
        # 初始化装箱相关状态变量
        self.box_current_count = 0
        self.box_limit = 100
        self.is_box_locked = False
        
        # 今日扫描数量
        today_count_frame = tk.LabelFrame(history_container, text="今日成功扫描", padx=10, pady=10, bg="#f0f0f0")
        today_count_frame.grid(row=0, column=2, padx=10, sticky="nsew")
        today_count_frame.grid_columnconfigure(0, weight=1)
        today_count_frame.grid_rowconfigure(0, weight=1)
        
        self.today_count_label = tk.Label(today_count_frame, text="0", font=("Consolas", 56, "bold"), 
                                          fg="#27ae60", bg="#f0f0f0")
        self.today_count_label.grid(row=0, column=0, sticky="nsew")

        # 导出扫描录入记录按钮
        export_time_frame = tk.LabelFrame(main_content, text="扫描入库记录导出", **label_style)
        export_time_frame.grid(row=4, column=0, padx=20, pady=10, sticky="nsew")
        export_time_frame.grid_columnconfigure(0, weight=1)
        
        time_row = tk.Frame(export_time_frame, bg="#f0f0f0")
        time_row.pack(side="top", fill="x", pady=5)
        tk.Label(time_row, text="范围:", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_START_YEAR"],
                             [str(date).zfill(4) for date in range(2000, 2100)], 4)
        tk.Label(time_row, text="年", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_START_MONTH"],
                             [str(date).zfill(2) for date in range(1, 13)], 2)
        tk.Label(time_row, text="月", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_START_DAY"],
                             [str(date).zfill(2) for date in range(1, 32)], 2)
        tk.Label(time_row, text="日", bg="#f0f0f0").pack(side="left", padx=5)
        tk.Label(time_row, text="——", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_END_YEAR"],
                             [str(date).zfill(4) for date in range(2000, 2100)], 4)
        tk.Label(time_row, text="年", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_END_MONTH"],
                             [str(date).zfill(2) for date in range(1, 13)], 2)
        tk.Label(time_row, text="月", bg="#f0f0f0").pack(side="left", padx=5)
        self.create_combobox(time_row, "", self.vars["EXPORT_END_DAY"],
                             [str(date).zfill(2) for date in range(1, 32)], 2)
        tk.Label(time_row, text="日", bg="#f0f0f0").pack(side="left", padx=5)

        export_button_frame = tk.Frame(export_time_frame, bg="#f0f0f0")
        export_button_frame.pack(side="top", pady=10, fill="both")
        export_button_frame.grid_columnconfigure(0, weight=1)
        export_button_frame.grid_columnconfigure(1, weight=1)
        export_button_frame.grid_columnconfigure(2, weight=1)
        
        btn1 = tk.Button(export_button_frame, text="导出录入记录", command=lambda: self.export_record_csv(
            "扫描录入记录","valid_serials", "扫描序列号", "录入状态"),
                  bg="red", fg="white", font=("微软雅黑", 10, "bold"), padx=5)
        btn1.grid(row=0, column=0, padx=5, sticky="ew")
        
        btn2 = tk.Button(export_button_frame, text="导出重复记录", command=lambda: self.export_record_csv(
            "重复废弃记录", "waste_serials", "报错序列号", "报错原因"),
                  bg="orange", fg="white", font=("微软雅黑", 10, "bold"), padx=5)
        btn2.grid(row=0, column=1, padx=5, sticky="ew")
        
        btn3 = tk.Button(export_button_frame, text="导出解锁记录", command=lambda: self.export_record_csv(
            "解锁记录", "unlock_logs", "触发序列号", "解锁人"),
                  bg="blue", fg="white", font=("微软雅黑", 10, "bold"), padx=5)
        btn3.grid(row=0, column=2, padx=5, sticky="ew")

        compare_frame = tk.LabelFrame(main_content, text="入库/绝缘/画像/激光记录比对", **label_style)
        compare_frame.grid(row=5, column=0, padx=20, pady=10, sticky="nsew")
        compare_frame.grid_columnconfigure(0, weight=1)
        
        scan_row = tk.Frame(compare_frame, bg="#f0f0f0")
        scan_row.pack(side="top", fill="x", pady=5)
        tk.Label(scan_row, text="扫描CSV路径:", bg="#f0f0f0", font=("微软雅黑", 10)).pack(side="left", padx=5)
        self.scan_csv_var = tk.StringVar()
        entry1 = tk.Entry(scan_row, textvariable=self.scan_csv_var, font=("Arial", 10))
        entry1.pack(side="left", padx=5, fill="x", expand=True)
        tk.Button(scan_row, text=" 浏览... ", command=lambda: self.pick_csv_file(self.scan_csv_var),
                  padx=5).pack(side="left", padx=5)
        # 绝缘/画像/激光：每类可设定所需文件数量（0表示不参与比对），文件可分多次累计选择
        self.compare_files = {}         # {类型标识: [文件路径]}
        self.compare_count_vars = {}    # {类型标识: 所需数量}
        self.compare_names_vars = {}    # {类型标识: 已选文件名显示}
        self.compare_status_labels = {} # {类型标识: 已选进度标签}
        for type_name, file_type in self.COMPARE_TYPES:
            self.create_compare_row(compare_frame, type_name, file_type)
        compare_button_frame = tk.Frame(compare_frame, bg="#f0f0f0")
        compare_button_frame.pack(side="top", pady=10, fill="both")
        compare_button_frame.grid_columnconfigure(0, weight=1)
        btn_compare = tk.Button(compare_button_frame, text="比对并生成结果文件", command=self.compare_records,
                  bg="#27ae60", fg="white", font=("微软雅黑", 10, "bold"), padx=5)
        btn_compare.grid(row=0, column=0, padx=10, sticky="ew")
        
        # 页脚
        footer_frame = tk.Frame(self, bg="#f0f0f0")
        footer_frame.pack(fill="both", side="bottom")
        tk.Label(footer_frame, text="出品方：上海锎文电子科技有限公司", font=("微软雅黑", 8), fg="#A9A9A9", bg="#f0f0f0").pack(pady=5)

    def reset_entry(self):
        """复位输入框，清空内容并聚焦"""
        self.entry.delete(0, tk.END)
        self.entry.focus_set()

    def pick_csv_file(self, var):
        path = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if path:
            var.set(path)

    def create_compare_row(self, container, type_name, file_type):
        """创建一类比对文件的设置行：所需数量 + 已选进度 + 文件名 + 选择/清空按钮"""
        self.compare_files[file_type] = []
        count_var = tk.StringVar(value="1")
        names_var = tk.StringVar()
        self.compare_count_vars[file_type] = count_var
        self.compare_names_vars[file_type] = names_var

        row = tk.Frame(container, bg="#f0f0f0")
        row.pack(side="top", fill="x", pady=5)
        tk.Label(row, text=f"{type_name}CSV数量:", bg="#f0f0f0", font=("微软雅黑", 10)).pack(side="left", padx=5)
        tk.Spinbox(row, from_=0, to=99, width=4, textvariable=count_var, justify="center",
                   font=("Arial", 10)).pack(side="left", padx=5)
        status_label = tk.Label(row, bg="#f0f0f0", font=("微软雅黑", 10), width=12)
        status_label.pack(side="left", padx=5)
        self.compare_status_labels[file_type] = status_label
        tk.Entry(row, textvariable=names_var, font=("Arial", 10), state="readonly").pack(
            side="left", padx=5, fill="x", expand=True)
        tk.Button(row, text=" 添加... ", command=lambda: self.add_compare_files(type_name, file_type),
                  padx=5).pack(side="left", padx=5)
        tk.Button(row, text=" 清空 ", command=lambda: self.clear_compare_files(file_type),
                  padx=5).pack(side="left", padx=5)

        count_var.trace_add("write", lambda *a: self.update_compare_status(file_type))
        self.update_compare_status(file_type)

    def get_compare_count(self, file_type):
        """读取某类文件的设定数量，输入无效时返回None"""
        try:
            count = int(self.compare_count_vars[file_type].get())
        except ValueError:
            return None
        return count if count >= 0 else None

    def update_compare_status(self, file_type):
        """刷新某类文件的已选进度和文件名"""
        files = self.compare_files[file_type]
        required = self.get_compare_count(file_type)
        self.compare_names_vars[file_type].set("; ".join(os.path.basename(p) for p in files))
        if required is None:
            text, color = "数量无效", "#e74c3c"
        elif required == 0 and not files:
            text, color = "不参与比对", "#7f8c8d"
        else:
            text = f"已选 {len(files)}/{required}"
            color = "#27ae60" if len(files) == required else "#e74c3c"
        self.compare_status_labels[file_type].config(text=text, fg=color)

    def add_compare_files(self, type_name, file_type):
        """累计添加比对文件，可一次多选或分多次选择"""
        required = self.get_compare_count(file_type)
        if required is None:
            messagebox.showwarning("提示", f"{type_name}文件数量必须是0或正整数！", parent=self)
            return
        files = self.compare_files[file_type]
        if len(files) >= required:
            messagebox.showwarning(
                "提示", f"{type_name}文件设定为{required}个，已选{len(files)}个。\n如需更换请先清空，如需增加请先修改数量。", parent=self)
            return
        paths = filedialog.askopenfilenames(parent=self, title=f"选择{type_name}CSV文件（还需{required - len(files)}个）",
                                            filetypes=[("CSV Files", "*.csv")])
        if not paths:
            return
        # 同一文件不重复计数
        known = {os.path.normcase(os.path.abspath(p)) for p in files}
        new_files, duplicates = [], []
        for path in paths:
            key = os.path.normcase(os.path.abspath(path))
            if key in known:
                duplicates.append(os.path.basename(path))
            else:
                known.add(key)
                new_files.append(path)
        if len(files) + len(new_files) > required:
            messagebox.showwarning(
                "提示", f"{type_name}文件还需{required - len(files)}个，本次选择了{len(new_files)}个，未添加，请重新选择。", parent=self)
            return
        files.extend(new_files)
        self.update_compare_status(file_type)
        if duplicates:
            messagebox.showwarning("提示", "以下文件已选择过，未重复添加：\n" + "\n".join(duplicates), parent=self)

    def clear_compare_files(self, file_type):
        self.compare_files[file_type].clear()
        self.update_compare_status(file_type)

    def compare_records(self):
        scan_path = self.scan_csv_var.get()
        if not scan_path:
            messagebox.showwarning("提示", "请选择扫描CSV文件！")
            return
        if not os.path.exists(scan_path):
            messagebox.showerror("错误", "扫描CSV文件不存在！")
            return

        # 每类文件的已选数量必须与设定数量一致
        selected_files = []
        problems = []
        for type_name, file_type in self.COMPARE_TYPES:
            files = self.compare_files[file_type]
            required = self.get_compare_count(file_type)
            if required is None:
                problems.append(f"{type_name}：数量必须是0或正整数")
            elif len(files) != required:
                problems.append(f"{type_name}：需要{required}个，已选{len(files)}个")
            selected_files.extend((type_name, path, file_type) for path in files)
        if problems:
            messagebox.showwarning("提示", "比对文件数量与设定不一致：\n" + "\n".join(problems))
            return
        if not selected_files:
            messagebox.showwarning("提示", "请至少设定并选择一个比对文件（绝缘/画像/激光）！")
            return
        for type_name, path, _ in selected_files:
            if not os.path.exists(path):
                messagebox.showerror("错误", f"{type_name}CSV文件不存在！\n{path}")
                return

        try:
            # 读取扫描数据
            scan_serials = set()
            abnormal_serials = []
            with open(scan_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.reader(f)
                next(reader, None)
                for row in reader:
                    if row:
                        serial = row[0].strip()
                        if len(row) > 2:
                            status = row[2].strip()
                            if status == "正常入库":
                                scan_serials.add(serial)
                            else:
                                abnormal_serials.append((serial, status))
                        else:
                            scan_serials.add(serial)
            
            # 读取各比对文件的序列号
            compare_results = {}  # {类型名称: 序列号集合}，同类多个文件合并为一个集合
            for file_name, file_path, file_type in selected_files:
                serials = compare_results.setdefault(file_name, set())
                with open(file_path, 'r', encoding='utf-8-sig') as f:
                    reader = csv.reader(f)
                    next(reader, None)
                    for row in reader:
                        if row:
                            if file_type == "check":
                                # 绝缘文件：第5-8列为序列号
                                for col_idx in [4, 5, 6, 7]:
                                    if col_idx < len(row) and row[col_idx].strip():
                                        serials.add(row[col_idx].strip())
                            else:
                                # 画像/激光文件：第二列为序列号，第三列为OK时加入
                                if len(row) > 2 and row[2].strip().upper() == "OK":
                                    if len(row) > 1 and row[1].strip():
                                        serials.add(row[1].strip())
            
            # 计算各文件的比对结果
            all_passed = True
            file_results = []  # [(文件名, 合格数量, 未找到数量, 未找到的序列号)]
            for file_name, serials in compare_results.items():
                only_in_scan = scan_serials - serials
                file_passed = len(only_in_scan) == 0
                if not file_passed:
                    all_passed = False
                file_results.append((file_name, len(serials), len(only_in_scan), only_in_scan))
            
            # 显示结果对话框
            self.show_result_dialog(all_passed)
            
            # 保存报告
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"比对结果_{timestamp}.csv"
            save_path = filedialog.asksaveasfilename(initialfile=default_filename, defaultextension=".csv",
                                                     filetypes=[("CSV Files", "*.csv")])
            if not save_path:
                return
            
            with open(save_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["比对结果报告"])
                writer.writerow([f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
                writer.writerow([f"扫描文件: {scan_path}"])
                type_summary = [f"{name}{sum(1 for n, *_ in selected_files if n == name)}个" for name in compare_results]
                writer.writerow([f"参与比对的文件: {', '.join(type_summary)}"])
                writer.writerow([])
                # 写入各比对文件的路径
                for file_name, file_path, _ in selected_files:
                    writer.writerow([f"{file_name}文件: {file_path}"])
                writer.writerow([])
                writer.writerow([f"扫描入库数据共{len(scan_serials)}条"])
                
                # 写入各文件的比对结果
                for file_name, count, missing_count, _ in file_results:
                    writer.writerow([f"{file_name}合格数据共{count}条"])
                
                if all_passed:
                    writer.writerow(["所有扫描入库数据均在参与比对的合格数据中找到"])
                    writer.writerow(["本次比对结果：合格"])
                else:
                    # 收集所有未找到的序列号
                    all_missing = set()
                    missing_by_file = {}
                    for file_name, count, missing_count, missing_serials in file_results:
                        if missing_count > 0:
                            all_missing.update(missing_serials)
                            missing_by_file[file_name] = missing_serials
                    
                    for file_name, missing_serials in missing_by_file.items():
                        writer.writerow([f"扫描入库数据中有{len(missing_serials)}条在{file_name}合格数据中未找到"])
                    
                    writer.writerow([])
                    writer.writerow(["未找到的序列号:"])
                    for s in sorted(all_missing):
                        # 标记该序列号在哪些文件中未找到
                        not_in = [name for name, missing_serials in missing_by_file.items() if s in missing_serials]
                        writer.writerow([s, f"未在{', '.join(not_in)}合格数据中找到"])
                    writer.writerow(["本次比对结果：不合格"])
                
                # 添加非"正常入库"状态的序列号说明
                if abnormal_serials:
                    writer.writerow([])
                    writer.writerow([f"注：扫描文件中有{len(abnormal_serials)}条非\"正常入库\"状态的序列号未参与比对："])
                    writer.writerow(["序列号", "状态"])
                    for serial, status in sorted(abnormal_serials):
                        writer.writerow([serial, status])
        except Exception as e:
            messagebox.showerror("错误", f"比对失败：{str(e)}")

    def show_result_dialog(self, is_passed):
        dialog = tk.Toplevel(self)
        dialog.title("比对结果")
        dialog.geometry("600x300")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        
        # 计算居中位置
        dialog.update_idletasks()
        parent_x = self.winfo_rootx()
        parent_y = self.winfo_rooty()
        parent_width = self.winfo_width()
        parent_height = self.winfo_height()
        dialog_width = dialog.winfo_width()
        dialog_height = dialog.winfo_height()
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        dialog.geometry(f"+{x}+{y}")
        
        label_text = "比对合格" if is_passed else "比对不合格"
        label_color = "#27ae60" if is_passed else "#e74c3c"
        tk.Label(dialog, text=label_text, font=("微软雅黑", 24, "bold"), fg=label_color).pack(expand=True)
        tk.Button(dialog, text="继续导出", command=dialog.destroy, width=15, font=("微软雅黑", 12)).pack(pady=10)
        dialog.wait_window() #阻塞模式

    def get_db_path(self):
        db_dir = self.controller.config_data.get("db_dir")
        return os.path.join(db_dir, FACTORY_DATA_NAME) if db_dir else None

    def refresh_db_connection(self):
        f_db_path = self.get_db_path()
        if not f_db_path:
            return
        try:
            with sqlite3.connect(f_db_path) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS valid_serials (serial TEXT PRIMARY KEY, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常入库')")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS waste_serials (serial TEXT, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '扫描重复')")
                conn.execute(
                    'CREATE TABLE IF NOT EXISTS unlock_logs (serial TEXT, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT)')
                conn.commit()
            self.load_recent_history()
            self.update_today_count()
            self.status_label.config(text="● 系统就绪", fg="green")
        except sqlite3.OperationalError:
            self.status_label.config(text="● 数据库异常", fg="red")

    def update_today_count(self):
        """从数据库读取今日成功扫描数量"""
        f_db_path = self.get_db_path()
        if not f_db_path:
            self.today_count_label.config(text="0")
            return
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            with sqlite3.connect(f_db_path) as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM valid_serials WHERE DATE(scan_time) = ?", (today,))
                count = cursor.fetchone()[0]
                self.today_count_label.config(text=str(count))
        except sqlite3.OperationalError:
            self.today_count_label.config(text="0")

    def toggle_box_lock(self):
        """切换每箱数量输入框的锁定状态"""
        if self.is_box_locked:
            self.box_limit_entry.config(state="normal")
            self.box_lock_btn.config(text="锁定", bg="#f39c12")
            self.is_box_locked = False
        else:
            try:
                self.box_limit = int(self.box_limit_entry.get())
                if self.box_limit <= 0:
                    self.box_limit = 1
                    self.box_limit_entry.delete(0, tk.END)
                    self.box_limit_entry.insert(0, "1")
            except ValueError:
                self.box_limit = 100
                self.box_limit_entry.delete(0, tk.END)
                self.box_limit_entry.insert(0, "100")
            self.box_limit_entry.config(state="disabled")
            self.box_lock_btn.config(text="解锁", bg="#27ae60")
            self.is_box_locked = True

    def clear_box_count(self):
        """清零装箱数量（需确认）"""
        if messagebox.askyesno("确认清零", "确定要将装箱数量清零吗？", parent=self):
            self.box_current_count = 0
            self.box_count_label.config(text="0")

    def update_box_count(self, serial):
        """更新装箱数量和产品类型"""
        if len(serial) >= 38:
            product_type = serial[20:26]
            self.box_product_type_label.config(text=f"当前产品类型：{product_type}")
        
        self.box_current_count += 1
        if self.box_limit > 0 and self.box_current_count > self.box_limit:
            self.box_current_count = 1
        self.box_count_label.config(text=str(self.box_current_count))

    def process_scan(self, event= None):
        if self.is_locked:
            return
        f_db_path = self.get_db_path()
        if not f_db_path:
            return
        serial = self.entry.get()
        self.entry.delete(0, tk.END)
        if not serial:
            return
        if len(serial) != 38:
            self.status_label.config(text=f"拒收({len(serial)}位)：{serial}", fg="orange")
            return
        with sqlite3.connect(f_db_path) as conn:
            try:
                conn.execute("INSERT INTO valid_serials (serial) VALUES (?)", (serial,))
                conn.commit()
                self.last_ten.appendleft(serial)
                self.update_history_ui()
                self.update_today_count()
                self.update_box_count(serial)
                self.status_label.config(text=f"录入成功：{serial}", fg="green")
            except sqlite3.IntegrityError:
                conn.execute("INSERT INTO waste_serials (serial) VALUES (?)", (serial,))
                conn.commit()
                self.lock_system(serial, f"重复码！内容：{serial}")

    def create_combobox(self, container, label, var, ls, width):
        tk.Label(container, text=label, font=("微软雅黑", 12), bg="#f0f0f0").pack(side="left", padx=(10, 2))
        combobox = ttk.Combobox(container, textvariable=var, values=ls, state="readonly",
                                font=("微软雅黑", 10), width=width)
        combobox.pack(side="left", padx=5)
    def load_recent_history(self):
        f_db_path= self.get_db_path()
        if not f_db_path or not os.path.exists(f_db_path):
            return
        with sqlite3.connect(f_db_path) as conn:
            # 扫描是自然按照时间顺序入库的，只要查询最后10条即可
            cursor = conn.execute("SELECT serial FROM valid_serials ORDER BY rowid DESC LIMIT 10")
            self.last_ten = deque([row[0] for row in cursor], maxlen=10)
            self.update_history_ui()

    def update_history_ui(self):
        self.history_listbox.delete(0, tk.END)
        self.history_listbox.insert(tk.END, *self.last_ten)

    def lock_system(self, serial, message):
        self.is_locked = True
        self.entry.config(state='disabled', bg="#FFEBEE")
        self.status_label.config(text=f"锁定：{serial}", fg="red")
        self.play_alarm_sound()
        messagebox.showwarning("重复拦截", message, parent=self)
        self.show_unlock_dialog(serial)
    
    def play_alarm_sound(self):
        import time
        # 高频率尖锐警报声，持续10秒，使用间歇性响铃确保在嘈杂环境中可闻
        start_time = time.time()
        while time.time() - start_time < 10:
            winsound.Beep(3000, 200)  # 高频尖锐声音，持续200ms
            time.sleep(0.1)             # 间隔100ms
            winsound.Beep(4000, 200)  # 更高频率，持续200ms
            time.sleep(0.1)             # 间隔100ms
            winsound.Beep(5000, 200)  # 最高频率，持续200ms
            time.sleep(0.2)             # 间隔200ms
    
    def show_unlock_dialog(self, serial):
        f_db_path = self.get_db_path()
        while True:
            pwd = simpledialog.askstring("验证", "请输入管理员密码：", show='*', parent=self)
            if pwd == self.admin_password:
                name = ""
                while not name:
                    name = simpledialog.askstring("登记", "解锁人姓名/工号：", parent=self)
                    with sqlite3.connect(f_db_path) as conn:
                        conn.execute("INSERT INTO unlock_logs (serial, notes) VALUES (?, ?)",
                                     (serial, name))
                        conn.commit()
                    self.is_locked = False
                    self.entry.config(state='normal', bg="white")
                    self.entry.focus_set()
                    self.status_label.config(text="● 系统就绪", fg="green")
                    return
            else:
                messagebox.showerror("错误", "密码错误", parent=self)
    def export_record_csv(self, filename_prefix, table_name, serial_name, serial_state):
        start_date = self.vars["EXPORT_START_YEAR"].get() + '-' + self.vars["EXPORT_START_MONTH"].get() + '-' + self.vars["EXPORT_START_DAY"].get()
        end_date = self.vars["EXPORT_END_YEAR"].get() + '-' + self.vars["EXPORT_END_MONTH"].get() + '-' + self.vars["EXPORT_END_DAY"].get()
        default_filename = f"{filename_prefix}-{start_date}至{end_date}.csv"
        # 即使月份输入不严谨，也不会影响输出结果
        f_db_path = self.get_db_path()
        if not os.path.exists(f_db_path):
            messagebox.showerror("文件不存在", "扫描录入数据库不存在，请在完成扫描后导出！")
        save_f = filedialog.asksaveasfilename(initialfile=default_filename, defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if not save_f:
            return
        with sqlite3.connect(f_db_path) as conn:
            query = f"SELECT serial, datetime(scan_time, 'localtime') AS scan_time, notes FROM {table_name} WHERE strftime('%Y-%m-%d', scan_time, 'localtime') BETWEEN ? AND ?"
            cursor = conn.execute(query, (start_date, end_date))
            with open(save_f, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow([f"{serial_name}", "录入时间", f"{serial_state}"])
                count = 0
                for row in cursor:
                    writer.writerow(row)
                    count += 1
        messagebox.showinfo("导出成功", f"范围{start_date}至{end_date}的{filename_prefix}导出完成。\n共{count}条记录。")


# ==========================================
# 模块五：数据库检索
# ==========================================
class DbSearchFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        # 导航栏 - 改为橘红色风格
        navi_bar = tk.Frame(self, bg="#e67e22")
        navi_bar.pack(fill="both")
        navi_bar.grid_columnconfigure(0, weight=1)
        navi_bar.grid_columnconfigure(1, weight=0)
        
        tk.Label(navi_bar, text="数据库检索", fg="white", bg="#e67e22",
                 font=("微软雅黑", 14, "bold")).grid(row=0, column=0, padx=20, sticky="w")
        tk.Button(navi_bar, text="返回主菜单", command=lambda: self.controller.show_frame("MainMenu"),
                  bg="#d35400", fg="white", bd=0, padx=20, pady=8,
                  font=("微软雅黑", 12, "bold")).grid(row=0, column=1, padx=20, sticky="e")
        
        # 主内容区 - 增加top间距避免与导航栏重叠
        main_content = tk.Frame(self, bg="#f0f0f0")
        main_content.pack(fill="both", expand=True, padx=20, pady=(60, 20))
        main_content.grid_columnconfigure(0, weight=1)
        
        # 序列号输入区
        search_frame = tk.LabelFrame(main_content, text="序列号检索", padx=15, pady=15, bg="#f0f0f0")
        search_frame.grid(row=0, column=0, pady=(10, 20), sticky="nsew")
        search_frame.grid_columnconfigure(0, weight=1)
        
        self.serial_entry = tk.Entry(search_frame, font=("Consolas", 14), bg="#FAFAFA")
        self.serial_entry.grid(row=0, column=0, pady=10, sticky="ew")
        self.serial_entry.bind('<Return>', self.search_record)
        
        search_btn = tk.Button(search_frame, text="检索记录", command=self.search_record,
                                bg="#e67e22", fg="white", font=("微软雅黑", 12, "bold"),
                                padx=30, pady=5)
        search_btn.grid(row=1, column=0, pady=10)
        
        # 检索结果显示区
        result_frame = tk.LabelFrame(main_content, text="检索结果", padx=15, pady=15, bg="#f0f0f0")
        result_frame.grid(row=1, column=0, pady=(0, 10), sticky="nsew")
        
        # 创建结果行
        self.create_result_row(result_frame, "是否在打印记录内：", 0)
        self.create_result_row(result_frame, "是否在扫描记录内：", 1)
        self.create_result_row(result_frame, "打印录入时间：", 2)
        self.create_result_row(result_frame, "扫描录入时间：", 3)
        self.create_result_row(result_frame, "打印备注：", 4)
        self.create_result_row(result_frame, "扫描备注：", 5)
        
        # 备注编辑按钮区
        button_frame = tk.Frame(result_frame, bg="#f0f0f0")
        button_frame.grid(row=6, column=0, columnspan=2, pady=10)
        
        self.edit_notes_btn = tk.Button(button_frame, text="修改备注", command=self.edit_notes,
                                         bg="#f39c12", fg="white", font=("微软雅黑", 10, "bold"),
                                         padx=20, pady=5, state="disabled")
        self.edit_notes_btn.pack(side="left", padx=10)
        
        self.save_notes_btn = tk.Button(button_frame, text="保存", command=self.save_notes,
                                        bg="#27ae60", fg="white", font=("微软雅黑", 10, "bold"),
                                        padx=20, pady=5, state="disabled")
        self.save_notes_btn.pack(side="left", padx=10)
        
        # 保存当前检索到的序列号和来源信息
        self.current_serial = None
        self.current_print_found = False
        self.current_scan_found = False
    
    def create_result_row(self, parent, label_text, row):
        """创建结果行：标签 + 只读输入框"""
        label = tk.Label(parent, text=label_text, font=("微软雅黑", 10), bg="#f0f0f0", width=18, anchor="e")
        label.grid(row=row, column=0, pady=5, sticky="w")
        
        entry = tk.Entry(parent, font=("微软雅黑", 10), bg="#FAFAFA", state="readonly", readonlybackground="#FAFAFA")
        entry.grid(row=row, column=1, pady=5, padx=10, sticky="ew")
        parent.grid_columnconfigure(1, weight=1)
        
        # 根据标签文本保存entry引用
        if "打印记录" in label_text:
            self.print_record_entry = entry
        elif "扫描记录" in label_text:
            self.scan_record_entry = entry
        elif "打印录入时间" in label_text:
            self.print_time_entry = entry
        elif "扫描录入时间" in label_text:
            self.scan_time_entry = entry
        elif "打印备注" in label_text:
            self.print_notes_entry = entry
        elif "扫描备注" in label_text:
            self.scan_notes_entry = entry
    
    def get_print_db_path(self):
        """获取打印数据库路径"""
        db_dir = self.controller.config_data.get("db_dir")
        if db_dir:
            return os.path.join(db_dir, PRINT_RECORD_NAME)
        return None
    
    def get_scan_db_path(self):
        """获取扫描数据库路径"""
        db_dir = self.controller.config_data.get("db_dir")
        if db_dir:
            return os.path.join(db_dir, FACTORY_DATA_NAME)
        return None
    
    def search_record(self, event=None):
        """检索序列号记录"""
        serial = self.serial_entry.get().strip()
        if not serial:
            messagebox.showwarning("提示", "请输入序列号")
            return
        
        # 清空结果
        self.clear_results()
        
        # 去除空格后的序列号用于匹配
        serial_no_space = serial.replace(" ", "")
        
        # 重置状态
        self.current_serial = serial_no_space
        self.current_print_found = False
        self.current_scan_found = False
        
        # 查询打印记录
        print_db_path = self.get_print_db_path()
        if print_db_path and os.path.exists(print_db_path):
            try:
                with sqlite3.connect(print_db_path) as conn:
                    # 先尝试精确匹配
                    cursor = conn.execute("SELECT dump_time, notes FROM printed_serials WHERE serial = ?", (serial,))
                    row = cursor.fetchone()
                    # 再尝试去除空格后匹配
                    if not row:
                        cursor = conn.execute("SELECT dump_time, notes FROM printed_serials WHERE REPLACE(serial, ' ', '') = ?", (serial_no_space,))
                        row = cursor.fetchone()
                    if row:
                        self.print_record_entry.config(state="normal")
                        self.print_record_entry.insert(0, "是")
                        self.print_record_entry.config(state="readonly")
                        self.print_time_entry.config(state="normal")
                        self.print_time_entry.insert(0, str(row[0]) if row[0] else "")
                        self.print_time_entry.config(state="readonly")
                        self.print_notes_entry.config(state="normal")
                        self.print_notes_entry.insert(0, row[1] if row[1] else "")
                        self.print_notes_entry.config(state="readonly")
                        self.current_print_found = True
                    else:
                        self.print_record_entry.config(state="normal")
                        self.print_record_entry.insert(0, "否")
                        self.print_record_entry.config(state="readonly")
            except sqlite3.OperationalError:
                self.print_record_entry.config(state="normal")
                self.print_record_entry.insert(0, "否")
                self.print_record_entry.config(state="readonly")
        
        # 查询扫描记录
        scan_db_path = self.get_scan_db_path()
        if scan_db_path and os.path.exists(scan_db_path):
            try:
                with sqlite3.connect(scan_db_path) as conn:
                    # 先查valid_serials
                    cursor = conn.execute("SELECT scan_time, notes FROM valid_serials WHERE serial = ?", (serial,))
                    row = cursor.fetchone()
                    if not row:
                        cursor = conn.execute("SELECT scan_time, notes FROM valid_serials WHERE REPLACE(serial, ' ', '') = ?", (serial_no_space,))
                        row = cursor.fetchone()
                    
                    if row:
                        self.scan_record_entry.config(state="normal")
                        self.scan_record_entry.insert(0, "是")
                        self.scan_record_entry.config(state="readonly")
                        self.scan_time_entry.config(state="normal")
                        self.scan_time_entry.insert(0, str(row[0]) if row[0] else "")
                        self.scan_time_entry.config(state="readonly")
                        self.scan_notes_entry.config(state="normal")
                        self.scan_notes_entry.insert(0, row[1] if row[1] else "")
                        self.scan_notes_entry.config(state="readonly")
                        self.current_scan_found = True
                    else:
                        # 查waste_serials
                        cursor = conn.execute("SELECT scan_time, notes FROM waste_serials WHERE serial = ?", (serial,))
                        row = cursor.fetchone()
                        if not row:
                            cursor = conn.execute("SELECT scan_time, notes FROM waste_serials WHERE REPLACE(serial, ' ', '') = ?", (serial_no_space,))
                            row = cursor.fetchone()
                        if row:
                            self.scan_record_entry.config(state="normal")
                            self.scan_record_entry.insert(0, "是（重复）")
                            self.scan_record_entry.config(state="readonly")
                            self.scan_time_entry.config(state="normal")
                            self.scan_time_entry.insert(0, str(row[0]) if row[0] else "")
                            self.scan_time_entry.config(state="readonly")
                            self.scan_notes_entry.config(state="normal")
                            self.scan_notes_entry.insert(0, row[1] if row[1] else "")
                            self.scan_notes_entry.config(state="readonly")
                            self.current_scan_found = True
                        else:
                            self.scan_record_entry.config(state="normal")
                            self.scan_record_entry.insert(0, "否")
                            self.scan_record_entry.config(state="readonly")
            except sqlite3.OperationalError:
                self.scan_record_entry.config(state="normal")
                self.scan_record_entry.insert(0, "否")
                self.scan_record_entry.config(state="readonly")
        
        # 如果找到记录，启用修改备注按钮
        if self.current_print_found or self.current_scan_found:
            self.edit_notes_btn.config(state="normal")
    
    def edit_notes(self):
        """修改备注（需要密码验证）"""
        pwd = simpledialog.askstring("验证", "请输入管理员密码：", show='*', parent=self)
        if pwd is None:
            return
        if pwd == "asdfgh":
            # 启用备注输入框
            if self.current_print_found:
                self.print_notes_entry.config(state="normal", bg="#FFFACD")
            if self.current_scan_found:
                self.scan_notes_entry.config(state="normal", bg="#FFFACD")
            self.save_notes_btn.config(state="normal")
            self.edit_notes_btn.config(state="disabled")
            messagebox.showinfo("提示", "可以修改备注了，修改完成后点击保存。", parent=self)
        else:
            messagebox.showerror("错误", "密码错误", parent=self)
    
    def save_notes(self):
        """保存备注到数据库"""
        if not self.current_serial:
            messagebox.showwarning("提示", "没有可保存的记录", parent=self)
            return
        
        try:
            # 保存打印备注
            if self.current_print_found:
                print_db_path = self.get_print_db_path()
                if print_db_path and os.path.exists(print_db_path):
                    with sqlite3.connect(print_db_path) as conn:
                        new_notes = self.print_notes_entry.get().strip()
                        conn.execute("UPDATE printed_serials SET notes = ? WHERE REPLACE(serial, ' ', '') = ?", 
                                   (new_notes, self.current_serial))
                        conn.commit()
            
            # 保存扫描备注
            if self.current_scan_found:
                scan_db_path = self.get_scan_db_path()
                if scan_db_path and os.path.exists(scan_db_path):
                    with sqlite3.connect(scan_db_path) as conn:
                        new_notes = self.scan_notes_entry.get().strip()
                        # 更新valid_serials
                        conn.execute("UPDATE valid_serials SET notes = ? WHERE REPLACE(serial, ' ', '') = ?", 
                                   (new_notes, self.current_serial))
                        conn.commit()
                        # 如果没有更新到记录，更新waste_serials
                        if conn.execute("SELECT COUNT(*) FROM valid_serials WHERE REPLACE(serial, ' ', '') = ?", 
                                        (self.current_serial,)).fetchone()[0] == 0:
                            conn.execute("UPDATE waste_serials SET notes = ? WHERE REPLACE(serial, ' ', '') = ?", 
                                       (new_notes, self.current_serial))
                            conn.commit()
            
            # 恢复输入框为只读状态
            self.print_notes_entry.config(state="readonly", bg="#FAFAFA")
            self.scan_notes_entry.config(state="readonly", bg="#FAFAFA")
            self.save_notes_btn.config(state="disabled")
            self.edit_notes_btn.config(state="normal")
            
            messagebox.showinfo("成功", "备注已保存", parent=self)
        except Exception as e:
            messagebox.showerror("错误", f"保存失败：{str(e)}", parent=self)
    
    def clear_results(self):
        """清空检索结果"""
        for entry in [self.print_record_entry, self.scan_record_entry, 
                      self.print_time_entry, self.scan_time_entry,
                      self.print_notes_entry, self.scan_notes_entry]:
            entry.config(state="normal", bg="#FAFAFA")
            entry.delete(0, tk.END)
            entry.config(state="readonly")
        # 禁用编辑按钮
        self.edit_notes_btn.config(state="disabled")
        self.save_notes_btn.config(state="disabled")


if __name__ == "__main__":
    IntegratedApp().mainloop()
