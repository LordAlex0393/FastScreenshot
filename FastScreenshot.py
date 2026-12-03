import os
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

# Путь к твоей папке со скриншотами
FOLDER = r"C:\Users\Lord_Alex\AppData\Roaming\.vimeworld\minigames_new_anticheat\screenshots"
PORT = 8000

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Minecraft Screenshots</title>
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
    <div id="status">Ожидание скриншотов...</div>
    <img id="screen" style="display:none;" />
    <script>
        let currentFile = "";
        setInterval(async () => {
            try {
                let res = await fetch('/latest');
                let filename = await res.text();
                if (filename && filename !== currentFile) {
                    currentFile = filename;
                    let img = document.getElementById('screen');
                    img.src = '/image?name=' + encodeURIComponent(filename) + '&t=' + Date.now();
                    img.style.display = 'block';
                    document.getElementById('status').style.display = 'none';
                }
            } catch (e) {}
        }, 1000); // Проверка каждую секунду
    </script>
</body>
</html>
"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass # Отключаем лишний спам в консоли

    def get_latest_image(self):
        if not os.path.exists(FOLDER):
            return None
        files = [f for f in os.listdir(FOLDER) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        if not files:
            return None
        # Находим самый свежий файл по времени изменения
        return max(files, key=lambda f: os.path.getmtime(os.path.join(FOLDER, f)))

    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode('utf-8'))
            
        elif self.path == '/latest':
            latest = self.get_latest_image() or ""
            self.send_response(200)
            self.send_header('Content-type', 'text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write(latest.encode('utf-8'))
            
        elif self.path.startswith('/image'):
            latest = self.get_latest_image()
            if latest:
                filepath = os.path.join(FOLDER, latest)
                # Небольшая пауза, если игра еще дописывает файл на диск
                time.sleep(0.1) 
                try:
                    with open(filepath, 'rb') as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header('Content-type', 'image/png')
                    self.end_headers()
                    self.wfile.write(data)
                except Exception:
                    self.send_response(500)
                    self.end_headers()

if __name__ == '__main__':
    print(f"Слежу за папкой: {FOLDER}")
    print(f"Открываю браузер: http://localhost:{PORT}")
    webbrowser.open(f"http://localhost:{PORT}")
    HTTPServer(('localhost', PORT), Handler).serve_forever()
