"""等待Bartender就绪的规则测试：使用模拟的时钟和窗口，不启动任何程序，不发送真实按键。"""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import bartender

CONFIG = {"bt_exe": "b.exe", "btw_path": "D:/x/QR_json.btw"}
LOADED, PLAIN = "BarTender Designer - [QR_json.btw]", "BarTender Designer"


class BartenderTest(unittest.TestCase):
    def setUp(self):
        self.now, self.keys, self.hung, self.timeline = 0, [], lambda: False, []
        self.focused = lambda: True
        for target, name, value in (
                (bartender.time, "monotonic", lambda: self.now), (bartender.time, "sleep", self.sleep),
                (bartender, "is_responding", lambda w: not self.hung()), (bartender, "has_focus", lambda w: self.focused()),
                (bartender, "open_windows", self.windows), (bartender.subprocess, "Popen", mock.Mock()),
                (bartender.pyautogui, "press", self.keys.append), (bartender.pyautogui, "hotkey", lambda *k: self.keys.append(k))):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def sleep(self, seconds):
        self.now += seconds

    def windows(self):
        """timeline: [(出现时间, 句柄, 标题)]，同一句柄以最后一条为准"""
        return {h: types.SimpleNamespace(_hWnd=h, title=t, isMinimized=False, activate=lambda: None)
                for start, h, t in self.timeline if start <= self.now}

    def wait(self, **kw):
        window = bartender.wait_ready(CONFIG, **kw)
        return window._hWnd, self.now

    def test_slow_start(self):
        for start in (1, 20, 80):
            self.now, self.timeline = 0, [(start, 1, LOADED)]
            seconds = []
            self.assertEqual(self.wait(progress=seconds.append), (1, start + 1.5))
            self.assertEqual(seconds[-1], int(start + 1.5))

    def test_template_loading(self):
        self.timeline = [(3, 1, PLAIN), (7, 1, LOADED)]
        self.assertEqual(self.wait(), (1, 8.5))
        self.now, self.timeline = 0, [(3, 1, PLAIN)]
        self.assertEqual(self.wait(), (1, 8))

    def test_not_responding(self):
        self.timeline, self.hung = [(1, 1, LOADED)], lambda: self.now < 30
        self.assertEqual(self.wait(), (1, 31.5))

    def test_window_already_open(self):
        self.timeline = [(0, 1, LOADED), (8, 2, LOADED)]
        self.assertEqual(self.wait(existing={1}), (2, 9.5))  # 优先使用新窗口
        self.now, self.timeline = 0, [(0, 1, LOADED)]
        self.assertEqual(self.wait(existing={1}), (1, 10))

    def test_timeout_and_stop(self):
        with self.assertRaises(bartender.LaunchError) as caught:
            self.wait()
        self.assertEqual((caught.exception.reason, self.now), ("timeout", 90))
        self.now = 0
        with self.assertRaises(bartender.LaunchError) as caught:
            self.wait(stopped=lambda: self.now >= 4)
        self.assertEqual((caught.exception.reason, self.now), ("stopped", 4))

    def test_keys_only_with_focus(self):
        window = types.SimpleNamespace(_hWnd=1, isMinimized=True, restore=mock.Mock(), activate=mock.Mock(
            side_effect=bartender.gw.PyGetWindowException("busy")))
        self.focused = lambda: self.now > 2
        bartender.send_print(window)
        self.assertEqual(self.keys, ["enter", ("ctrl", "p")])
        self.assertTrue(window.restore.called)
        self.keys.clear()
        self.focused = lambda: False
        with self.assertRaises(bartender.LaunchError) as caught:
            bartender.send_print(window)
        self.assertEqual((caught.exception.reason, self.keys), ("focus", []))
        self.focused = lambda: not self.keys  # 按下回车后焦点丢失：不再发送Ctrl+P
        with self.assertRaises(bartender.LaunchError):
            bartender.send_print(window)
        self.assertEqual(self.keys, ["enter"])

    def test_missing_files(self):
        with self.assertRaises(bartender.LaunchError) as caught:
            bartender.launch(CONFIG)
        self.assertEqual(caught.exception.reason, "missing")
        self.assertFalse(bartender.subprocess.Popen.called)


class WindowsTest(unittest.TestCase):
    def test_real_calls(self):
        """真实的Windows接口可正常调用"""
        self.assertIsInstance(bartender.open_windows(), dict)
        front = bartender.user32.GetForegroundWindow()
        if front:
            window = types.SimpleNamespace(_hWnd=front)
            self.assertGreater(bartender.process_id(front), 0)
            self.assertIsInstance(bartender.is_responding(window), bool)


if __name__ == "__main__":
    unittest.main()
