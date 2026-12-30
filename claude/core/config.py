"""基本设置：保存在工作目录的 config.json 中。"""
import json
import os
import subprocess

from .common import GLOBAL_CONFIG, RuleError

# 数据库目录不在必填项内（已知问题：缺少时打印和导出会出错）
REQUIRED_KEYS = ("work_dir", "bt_exe", "btw_path", "printer")


def load_config():
    """读取设置（已知问题：文件内容损坏时会抛出异常）"""
    if os.path.exists(GLOBAL_CONFIG):
        try:
            with open(GLOBAL_CONFIG, "r", encoding="utf-8") as f:
                return json.load(f)[0]
        except FileNotFoundError:
            pass
    return {}


def is_config_valid(config):
    return all(config.get(k) for k in REQUIRED_KEYS)


def save_config(config):
    if not is_config_valid(config):
        raise RuleError("warning", "提示", "基本设置不能为空！")
    with open(GLOBAL_CONFIG, "w", encoding="utf-8") as f:
        json.dump([config], f, indent=4, ensure_ascii=False)


def get_system_printers():
    try:
        cmd = ['powershell', '-Command', 'Get-Printer | ForEach-Object { $_.Name }']
        output = subprocess.check_output(cmd, creationflags=0x08000000)
        return [p.strip() for p in output.decode('gbk').splitlines() if p.strip()]
    except OSError:
        return ["Microsoft Print to PDF"]
