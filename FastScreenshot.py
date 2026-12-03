import os
import io
import time
import ctypes
import threading
import tkinter as tk
from datetime import datetime
import mss
from PIL import Image, ImageTk

FOLDER = r"C:\Users\Lord_Alex\AppData\Roaming\.vimeworld\minigames_new_anticheat\screenshots"

# WinAPI константы для показа окна БЕЗ перехвата фокуса
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
SW_SHOWNOACTIVATE = 4
SW_HIDE = 0

user32 = ctypes.windll.user32

class FastOverlayViewer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Minecraft Screenshot Overlay")
        self.root.configure(bg="black")
        
        # Убираем рамки окна и ставим поверх всех окон
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        
        # Определяем геометрию второго монитора (если он есть)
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
            
        # Применяем стиль NOACTIVATE (окно никогда не заберет фокус у игры)
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW)
        
        # Сразу прячем окно при запуске
        user32.ShowWindow(self.hwnd, SW_HIDE)
        self.is_taking = False
        self.tk_img = None

    def get_target_monitor(self):
        with mss.mss() as sct:
            # sct.monitors[1] — главный монитор, sct.monitors[2] — второй монитор
            if len(sct.monitors) > 2:
                mon = sct.monitors[2]
                return mon["left"], mon["top"], mon["width"], mon["height"]
            else:
                # Если монитор один — выводим мини-окно в правом верхнем углу (35% от экрана)
                mon = sct.monitors[1]
                w = int(mon["width"] * 0.35)
                h = int(mon["height"] * 0.35)
                return mon["width"] - w - 20, 20, w, h

    def show_image_on_ui(self, pil_img):
        # Подгоняем картинку под размер второго монитора с сохранением пропорций
        img_resized = pil_img.copy()
        img_resized.thumbnail((self.mon_w, self.mon_h), Image.Resampling.BILINEAR)
        
        self.tk_img = ImageTk.PhotoImage(img_resized)
        self.label.config(image=self.tk_img)
        
        # Показываем окно БЕЗ активации (фокус остается в Minecraft!)
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)

    def hide_window(self):
        user32.ShowWindow(self.hwnd, SW_HIDE)
        print("[!] Окно скрыто (F8)")

    def capture_worker(self):
        if self.is_taking:
            return
        self.is_taking = True
        try:
            t0 = time.perf_counter()
            with mss.mss() as sct:
                # Захватываем главный монитор (где запущен Minecraft)
                sct_img = sct.grab(sct.monitors[1])
                pil_img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                
            # Отправляем картинку в главный поток окна мгновенно
            self.root.after(0, self.show_image_on_ui, pil_img)
            
            # Параллельно сохраняем PNG на диск в папку VimeWorld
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
            print(f"[+] Скриншот готов за {ms:.1f} мс -> {os.path.basename(filepath)}")
        finally:
            self.is_taking = False

    def on_f4(self, event):
        threading.Thread(target=self.capture_worker, daemon=True).start()

    def on_f8(self, event):
        self.root.after(0, self.hide_window)

    def key_watcher_loop(self):
        # Виртуальные коды клавиш Windows: F4 = 0x73, F8 = 0x77
        VK_F4 = 0x73
        VK_F8 = 0x77
        f4_was_pressed = False
        f8_was_pressed = False

        while True:
            # Проверяем старший бит (0x8000) — нажата ли клавиша прямо сейчас
            f4_now = bool(user32.GetAsyncKeyState(VK_F4) & 0x8000)
            f8_now = bool(user32.GetAsyncKeyState(VK_F8) & 0x8000)

            if f4_now and not f4_was_pressed:
                threading.Thread(target=self.capture_worker, daemon=True).start()
            if f8_now and not f8_was_pressed:
                self.root.after(0, self.hide_window)

            f4_was_pressed = f4_now
            f8_was_pressed = f8_now
            time.sleep(0.015)  # Проверка ~65 раз в секунду без нагрузки на CPU

    def run(self):
        threading.Thread(target=self.key_watcher_loop, daemon=True).start()
        print("Оверлей готов (режим без перехвата клавиатуры).")
        print("F4 — Скриншот | F8 или клик — Скрыть")
        self.root.mainloop()

if __name__ == '__main__':
    app = FastOverlayViewer()
    app.run()
