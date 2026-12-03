import os
import io
import time
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mss
from PIL import Image
import keyboard

FOLDER = r"C:\Users\Lord_Alex\AppData\Roaming\.vimeworld\minigames_new_anticheat\screenshots"
PORT = 8000

# Глобальные переменные для мгновенной передачи из памяти (без чтения с диска)
latest_png_bytes = None
latest_id = 0
close_flag = False
is_taking_screenshot = False

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Fast Minecraft Viewer</title>
    <style>
        body { 
            margin: 0; background: #121212; display: flex; 
            justify-content: center; align-items: center; height: 100vh; 
            overflow: hidden; font-family: sans-serif; color: #777;
        }
        img { max-width: 100%; max-height: 100vh; object-fit: contain; }
    </style>
</head>
<body>
    <div id="status">Готов к работе. Жми F4 в игре...</div>
    <img id="screen" style="display:none;" />
    <script>
        let currentId = 0;
        async function poll() {
            try {
                let res = await fetch('/status');
                let data = await res.json();
                
                if (data.close) {
                    window.close();
                    return;
                }

                if (data.id > 0 && data.id !== currentId) {
                    currentId = data.id;
                    let img = document.getElementById('screen');
                    img.src = '/image?id=' + data.id;
                    img.style.display = 'block';
                    document.getElementById('status').style.display = 'none';
                }
            } catch (e) {}
            // Опрос каждые 150 мс — срабатывает почти мгновенно
            setTimeout(poll, 150);
        }
        poll();
    </script>
</body>
</html>
"""

def screenshot_worker():
    global latest_png_bytes, latest_id, is_taking_screenshot
    if is_taking_screenshot:
        return
    is_taking_screenshot = True
    
    try:
        t0 = time.perf_counter()
        # Инициализируем mss внутри потока и сразу хватаем кадр
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            sct_img = sct.grab(monitor)
            
            # Конвертируем в картинку и сжимаем с минимальной нагрузкой на CPU (compress_level=1)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            buf = io.BytesIO()
            img.save(buf, format="PNG", compress_level=1)
            png_data = buf.getvalue()
            
        # Сразу отдаем в память для браузера (время реакции ~15-30 мс)
        latest_png_bytes = png_data
        latest_id += 1
        
        # А на диск сохраняем уже после того, как картинка ушла в браузер
        if not os.path.exists(FOLDER):
            os.makedirs(FOLDER)
        base_name = datetime.now().strftime("%Y-%m-%d_%H.%M.%S")
        filepath = os.path.join(FOLDER, f"{base_name}.png")
        counter = 1
        while os.path.exists(filepath):
            filepath = os.path.join(FOLDER, f"{base_name}_{counter}.png")
            counter += 1
            
        with open(filepath, "wb") as f:
            f.write(png_data)
            
        ms = (time.perf_counter() - t0) * 1000
        print(f"[+] Скриншот готов за {ms:.1f} мс -> {os.path.basename(filepath)}")
    finally:
        is_taking_screenshot = False

def on_f4_press(event):
    # Запускаем в отдельном потоке, чтобы перехватчик клавиатуры не тормозил систему
    threading.Thread(target=screenshot_worker, daemon=True).start()

def on_close_press(event):
    global close_flag
    close_flag = True
    print("[!] Закрываю вкладку...")

class FastHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        global close_flag
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode('utf-8'))
            
        elif self.path == '/status':
            should_close = "true" if close_flag else "false"
            if close_flag:
                close_flag = False
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(f'{{"id": {latest_id}, "close": {should_close}}}'.encode('utf-8'))
            
        elif self.path.startswith('/image'):
            if latest_png_bytes:
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(latest_png_bytes)))
                self.end_headers()
                self.wfile.write(latest_png_bytes)
            else:
                self.send_response(404)
                self.end_headers()

if __name__ == '__main__':
    # Многопоточный сервер (ThreadingHTTPServer) исключает зависания при запросах
    server = ThreadingHTTPServer(('localhost', PORT), FastHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    
    # on_press_key срабатывает даже если зажаты Ctrl, Shift, W, Пробел и т.д.
    keyboard.on_press_key('f4', on_f4_press)
    keyboard.on_press_key('f8', on_close_press) # Закрытие вкладки по F8
    
    print(f"Быстрый сервер запущен: http://localhost:{PORT}")
    print("F4 — Мгновенный скриншот (работает на бегу с зажатыми клавишами)")
    print("F8 — Закрыть вкладку в браузере")
    
    webbrowser.open(f"http://localhost:{PORT}")
    keyboard.wait()
