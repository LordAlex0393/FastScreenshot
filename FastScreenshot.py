import os
import time
import queue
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

class UltraOverlayViewer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Minecraft Ultra Overlay")
        self.root.configure(bg="black")
        
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        
        self.mon_x, self.mon_y, self.mon_w, self.mon_h = self.get_target_monitor()
        self.root.geometry(f"{self.mon_w}x{self.mon_h}+{self.mon_x}+{self.mon_y}")
        
        self.label = tk.Label(self.root, bg="black", bd=0)
        self.label.pack(fill="both", expand=True)
        
        # Закрытие по клику мыши
        self.label.bind("<Button-1>", lambda e: self.hide_window())
        self.label.bind("<Button-3>", lambda e: self.hide_window())
        
        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id())
        if not self.hwnd:
            self.hwnd = self.root.winfo_id()
            
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW)
        
        user32.ShowWindow(self.hwnd, SW_HIDE)
        
        self.running = True
        self.tk_img = None
        
        # Событие нажатия F4 и очередь для фонового сохранения на диск
        self.capture_event = threading.Event()
        self.save_queue = queue.Queue()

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

    def show_image_on_ui(self, pil_img, t0):
        # Ресайз 1440p -> 1080p без лишнего копирования в памяти
        if pil_img.size != (self.mon_w, self.mon_h):
            display_img = pil_img.resize((self.mon_w, self.mon_h), Image.Resampling.BILINEAR)
        else:
            display_img = pil_img
            
        self.tk_img = ImageTk.PhotoImage(display_img)
        self.label.config(image=self.tk_img)
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
        
        ms = (time.perf_counter() - t0) * 1000
        print(f"[⚡] Показано на экране за {ms:.1f} мс")

    def hide_window(self):
        user32.ShowWindow(self.hwnd, SW_HIDE)

    def capture_thread_loop(self):
        # Инициализируем mss ОДИН РАЗ при запуске потока — экономит ~15 мс на каждом кадре
        with mss.mss() as sct:
            primary_mon = sct.monitors[1]
            while self.running:
                if self.capture_event.wait(timeout=0.1):
                    self.capture_event.clear()
                    t0 = time.perf_counter()
                    
                    # Захват из видеопамяти
                    sct_img = sct.grab(primary_mon)
                    pil_img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                    
                    # Мгновенно отправляем на показ
                    self.root.after(0, self.show_image_on_ui, pil_img, t0)
                    
                    # Отдаем сохранение файла другому потоку
                    self.save_queue.put(pil_img)

    def disk_saver_loop(self):
        if not os.path.exists(FOLDER):
            os.makedirs(FOLDER)
            
        while self.running:
            try:
                pil_img = self.save_queue.get(timeout=0.2)
                base_name = datetime.now().strftime("%Y-%m-%d_%H.%M.%S")
                filepath = os.path.join(FOLDER, f"{base_name}.png")
                counter = 1
                while os.path.exists(filepath):
                    filepath = os.path.join(FOLDER, f"{base_name}_{counter}.png")
                    counter += 1
                    
                pil_img.save(filepath, format="PNG", compress_level=1)
                print(f"[💾] Сохранено: {os.path.basename(filepath)}")
                self.save_queue.task_done()
            except queue.Empty:
                continue

    def key_watcher_loop(self):
        f4_was = False
        f8_was = False
        while self.running:
            f4_now = bool(user32.GetAsyncKeyState(VK_F4) & 0x8000)
            f8_now = bool(user32.GetAsyncKeyState(VK_F8) & 0x8000)

            if f4_now and not f4_was:
                self.capture_event.set()
            if f8_now and not f8_was:
                self.root.after(0, self.hide_window)

            f4_was = f4_now
            f8_was = f8_now
            time.sleep(0.01)  # Опрос 100 раз в секунду (нагрузка на CPU 0.0%)

    def stop(self):
        self.running = False
        self.root.quit()
        print("\n[!] Скрипт остановлен.")

    def run(self):
        signal.signal(signal.SIGINT, lambda s, f: self.stop())
        def check_signals():
            if self.running:
                self.root.after(200, check_signals)
        self.root.after(200, check_signals)

        threading.Thread(target=self.capture_thread_loop, daemon=True).start()
        threading.Thread(target=self.disk_saver_loop, daemon=True).start()
        threading.Thread(target=self.key_watcher_loop, daemon=True).start()
        
        print(f"Ультра-оверлей запущен. Правый монитор: {self.mon_w}x{self.mon_h}")
        print("F4 — Мгновенный скриншот | F8 или клик — Скрыть | Ctrl+C — Выход")
        self.root.mainloop()

if __name__ == '__main__':
    app = UltraOverlayViewer()
    app.run()
