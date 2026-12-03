import os
import time
import signal
import ctypes
import threading
import tkinter as tk
from datetime import datetime
import mss
from PIL import Image, ImageTk

FOLDER = r"C:\Users\Lord_Alex\AppData\Roaming\.vimeworld\minigames_new_anticheat\screenshots"

# WinAPI константы
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
SW_SHOWNOACTIVATE = 4
SW_HIDE = 0

VK_F4 = 0x73
VK_F8 = 0x77

user32 = ctypes.windll.user32

class FastOverlayViewer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Minecraft Screenshot Overlay")
        self.root.configure(bg="black")
        
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        
        self.mon_x, self.mon_y, self.mon_w, self.mon_h = self.get_target_monitor()
        self.root.geometry(f"{self.mon_w}x{self.mon_h}+{self.mon_x}+{self.mon_y}")
        
        self.label = tk.Label(self.root, bg="black", bd=0)
        self.label.pack(fill="both", expand=True)
        
        # Закрытие по клику левой или правой кнопкой мыши прямо по картинке
        self.label.bind("<Button-1>", lambda e: self.hide_window())
        self.label.bind("<Button-3>", lambda e: self.hide_window())
        
        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id())
        if not self.hwnd:
            self.hwnd = self.root.winfo_id()
            
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW)
        
        user32.ShowWindow(self.hwnd, SW_HIDE)
        self.is_taking = False
        self.running = True
        self.tk_img = None

    def get_target_monitor(self):
        with mss.mss() as sct:
            if len(sct.monitors) > 2:
                mon = sct.monitors[2]
                return mon["left"], mon["top"], mon["width"], mon["height"]
            else:
                mon = sct.monitors[1]
                w = int(mon["width"] * 0.35)
                h = int(mon["height"] * 0.35)
                return mon["width"] - w - 20, 20, w, h

    def show_image_on_ui(self, pil_img):
        img_resized = pil_img.copy()
        img_resized.thumbnail((self.mon_w, self.mon_h), Image.Resampling.BILINEAR)
        
        self.tk_img = ImageTk.PhotoImage(img_resized)
        self.label.config(image=self.tk_img)
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)

    def hide_window(self):
        user32.ShowWindow(self.hwnd, SW_HIDE)

    def capture_worker(self):
        if self.is_taking:
            return
        self.is_taking = True
        try:
            t0 = time.perf_counter()
            with mss.mss() as sct:
                sct_img = sct.grab(sct.monitors[1])
                pil_img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                
            self.root.after(0, self.show_image_on_ui, pil_img)
            
            if not os.path.exists(FOLDER):
                os.makedirs(FOLDER)
            base_name = datetime.now().strftime("%Y-%m-%d_%H.%M.%S")
            filepath = os.path.join(FOLDER, f"{base_name}.png")
            counter = 1
            while os.path.exists(filepath):
                filepath = os.path.join(FOLDER, f"{base_name}_{counter}.png")
                counter += 1
                
            pil_img.save(filepath, format="PNG", compress_level=1)
            
            ms = (time.perf_counter() - t0) * 1000
            print(f"[+] Скриншот: {ms:.1f} мс -> {os.path.basename(filepath)}")
        finally:
            self.is_taking = False

    def key_watcher_loop(self):
        f4_was = False
        f8_was = False
        while self.running:
            f4_now = bool(user32.GetAsyncKeyState(VK_F4) & 0x8000)
            f8_now = bool(user32.GetAsyncKeyState(VK_F8) & 0x8000)

            if f4_now and not f4_was:
                threading.Thread(target=self.capture_worker, daemon=True).start()
            if f8_now and not f8_was:
                self.root.after(0, self.hide_window)

            f4_was = f4_now
            f8_was = f8_now
            time.sleep(0.015)

    def stop(self):
        self.running = False
        self.root.quit()
        print("\n[!] Скрипт остановлен.")

    def run(self):
        # Разрешаем мгновенное закрытие по Ctrl+C в консоли
        signal.signal(signal.SIGINT, lambda s, f: self.stop())
        # Небольшой пинг для tkinter, чтобы он мгновенно ловил сигнал Ctrl+C
        def check_signals():
            if self.running:
                self.root.after(200, check_signals)
        self.root.after(200, check_signals)

        threading.Thread(target=self.key_watcher_loop, daemon=True).start()
        print("Оверлей запущен (минимальная нагрузка).")
        print("F4 — Скриншот | F8 или клик мышкой — Скрыть | Ctrl+C в консоли — Выход")
        self.root.mainloop()

if __name__ == '__main__':
    app = FastOverlayViewer()
    app.run()
