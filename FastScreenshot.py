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

latest_png_bytes = None
latest_id = 0
close_flag = False
is_taking_screenshot = False
tab_is_open = False  # Жесткий флаг состояния вкладки

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Minecraft Screenshot</title>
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
    <img id="screen" style="display:none;" />
    <script>
        let currentId = 0;
        let isClosing = false;

        // Сообщаем серверу, если пользователь закрыл вкладку сам (крестиком или Ctrl+W)
        window.addEventListener('beforeunload', () => {
            if (!isClosing) {
                navigator.sendBeacon('/closed');
            }
        });

        async function poll() {
            if (isClosing) return;
            try {
                let res = await fetch('/status');
                let data = await res.json();
                
                if (data.close) {
                    isClosing = true;
                    window.close();
                    return;
                }

                if (data.id > 0 && data.id !== currentId) {
                    currentId = data.id;
                    let img = document.getElementById('screen');
                    img.src = '/image?id=' + data.id;
                    img.style.display = 'block';
                }
            } catch (e) {}
            if (!isClosing) {
                setTimeout(poll, 150);
            }
        }
        poll();
    </script>
</body>
</html>
"""

def screenshot_worker():
    global latest_png_bytes, latest_id, is_taking_screenshot, close_flag, tab_is_open
    if is_taking_screenshot:
        return
    is_taking_screenshot = True
    
    try:
        t0 = time.perf_counter()
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            sct_img = sct.grab(monitor)
            
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            buf = io.BytesIO()
            img.save(buf, format="PNG", compress_level=1)
            png_data = buf.getvalue()
            
        latest_png_bytes = png_data
        latest_id += 1
        close_flag = False
        
        # Если вкладка не открыта — открываем её заново
        if not tab_is_open:
            tab_is_open = True  # Сразу помечаем, чтобы при двойном нажатии F4 не открылось две вкладки
            webbrowser.open(f"http://localhost:{PORT}")
        
        # Сохраняем файл на диск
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
    threading.Thread(target=screenshot_worker, daemon=True).start()

def on_close_press(event):
    global close_flag, tab_is_open
    if tab_is_open:
        close_flag = True
        tab_is_open = False  # Жестко фиксируем, что вкладка закрыта
        print("[!] Закрываю вкладку...")

class FastHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        global tab_is_open
        if self.path == '/closed':
            tab_is_open = False
            self.send_response(200)
            self.end_headers()

    def do_GET(self):
        global close_flag, tab_is_open
        if self.path == '/':
            tab_is_open = True
            close_flag = False
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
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
    server = ThreadingHTTPServer(('localhost', PORT), FastHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    
    keyboard.on_press_key('f4', on_f4_press)
    keyboard.on_press_key('f8', on_close_press)
    
    print(f"Скрипт запущен в фоне (порт {PORT}).")
    print("F4 — Сделать скриншот (если вкладка закрыта — откроет её)")
    print("F8 — Закрыть вкладку в браузере")
    
    keyboard.wait()
