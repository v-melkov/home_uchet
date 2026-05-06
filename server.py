import http.server
import json
import os
import re
import uuid
import mysql.connector
from urllib.parse import urlparse, parse_qs

# 🔧 Настройки БД
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "08661111",  # ← замени на свой пароль
    "database": "inventory_db"
}
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_db():
    return mysql.connector.connect(**DB_CONFIG, autocommit=True)

class InventoryHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args): pass  # отключаем спам в консоль

    # ================= GET =================
    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/":
            self.serve_file("index.html")
        elif path.startswith("/static/"):
            self.serve_file(path[len("/static/"):])
        elif path.startswith("/uploads/"):
            filename = path[len("/uploads/"):]
            self.serve_uploads(filename)
        elif path == "/api/rooms":
            self.json_response(self.fetch_json("SELECT id, name FROM rooms ORDER BY name"))
        elif path.startswith("/api/locations"):
            params = parse_qs(urlparse(self.path).query)
            room_id = params.get("room_id", [None])[0]
            if not room_id:
                return self.json_error(400, "room_id required")
            self.json_response(self.fetch_json(
                "SELECT id, name, location_type FROM storage_locations WHERE room_id=%s ORDER BY name",
                (room_id,)
            ))
        elif path.startswith("/api/items"):
            params = parse_qs(urlparse(self.path).query)
            search = params.get("search", [""])[0].strip()

            # LEFT JOIN + IFNULL для корректной работы, когда место не выбрано

            base_query = """SELECT i.id, i.name, i.photo_path, i.status, i.comment, i.quantity,
                                  IFNULL(s.name, 'Без места') as location_name,
                                  COALESCE(r.name, r2.name, '—') as room_name,
                                  DATE_FORMAT(i.updated_at, '%d.%m.%Y %H:%i') as updated_at
                           FROM items i
                           LEFT JOIN storage_locations s ON i.storage_location_id = s.id
                           LEFT JOIN rooms r ON s.room_id = r.id
                           LEFT JOIN rooms r2 ON i.room_id = r2.id"""

            if search:
                self.json_response(self.fetch_json(
                    f"{base_query} WHERE i.name LIKE %s ORDER BY i.updated_at DESC",
                    (f"%{search}%",)
                ))
            else:
                self.json_response(self.fetch_json(
                    f"{base_query} ORDER BY i.updated_at DESC LIMIT 100"
                ))
        else:
            self.json_error(404, "Not found")

    # ================= POST =================
    def do_POST(self):
        path = urlparse(self.path).path
        content_type = self.headers.get("Content-Type", "")
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        if path == "/api/rooms":
            try:
                data = json.loads(body.decode())
                if not data.get("name"): return self.json_error(400, "name required")
                with get_db() as db:
                    cur = db.cursor()
                    cur.execute("INSERT INTO rooms (name) VALUES (%s)", (data["name"],))
                self.json_response({"id": cur.lastrowid, "message": "Room created"})
            except Exception as e:
                self.json_error(500, str(e))

        elif path == "/api/locations":
            try:
                data = json.loads(body.decode())
                if not data.get("room_id") or not data.get("name"):
                    return self.json_error(400, "room_id and name required")
                with get_db() as db:
                    cur = db.cursor()
                    cur.execute("INSERT INTO storage_locations (room_id, name, location_type) VALUES (%s, %s, %s)",
                                (data["room_id"], data["name"], data.get("type", "")))
                self.json_response({"id": cur.lastrowid, "message": "Location created"})
            except Exception as e:
                self.json_error(500, str(e))

        elif path == "/api/items":
            if "multipart/form-data" in content_type:
                self.handle_item_create_multipart(body, content_type)
            else:
                self.json_error(400, "multipart/form-data required")
        else:
            self.json_error(404, "Not found")

    # ================= DELETE =================
    def do_DELETE(self):
        path = urlparse(self.path).path
        m = re.match(r"/api/items/(\d+)", path)
        if m:
            item_id = int(m.group(1))
            with get_db() as db:
                cur = db.cursor()
                cur.execute("SELECT photo_path FROM items WHERE id=%s", (item_id,))
                res = cur.fetchone()
                if res and res[0]:
                    try: os.remove(res[0])
                    except Exception: pass
                cur.execute("DELETE FROM items WHERE id=%s", (item_id,))
            self.json_response({"message": "Deleted"})
        else:
            self.json_error(404, "Not found")

    # 🛠 Вспомогательные методы
    def serve_file(self, relative_path):
        safe = os.path.normpath(relative_path).lstrip(os.sep)
        if safe.startswith("..") or not safe: return self.json_error(403, "Forbidden")
        file_path = os.path.join("static", safe)
        if not os.path.isfile(file_path): return self.json_error(404, "File not found")
        ext = os.path.splitext(safe)[1]
        mime = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "application/javascript",
                ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml"}
        with open(file_path, "rb") as f:
            self.send_response(200)
            self.send_header("Content-Type", mime.get(ext, "application/octet-stream"))
            self.end_headers()
            self.wfile.write(f.read())

    def serve_uploads(self, filename):
        safe = os.path.normpath(filename).lstrip(os.sep)
        if safe.startswith("..") or not safe or "/" in safe or "\\" in safe: return self.json_error(403, "Forbidden")
        file_path = os.path.join(UPLOAD_DIR, safe)
        if not os.path.isfile(file_path): return self.json_error(404, "File not found")
        ext = os.path.splitext(safe)[1].lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}
        with open(file_path, "rb") as f:
            self.send_response(200)
            self.send_header("Content-Type", mime.get(ext, "application/octet-stream"))
            self.send_header("Cache-Control", "public, max-age=31536000")
            self.end_headers()
            self.wfile.write(f.read())

    def fetch_json(self, query, params=None):
        with get_db() as db:
            cur = db.cursor(dictionary=True)
            cur.execute(query, params or ())
            return cur.fetchall()

    def handle_item_create_multipart(self, body, content_type):
        # boundary может быть с кавычками или без: boundary=xxx или boundary="xxx"
        boundary_m = re.search(r'boundary="?([^";\r\n]+)"?', content_type)
        if not boundary_m: return self.json_error(400, "Invalid multipart boundary")
        boundary = boundary_m.group(1).encode()

        parts = body.split(b"--" + boundary)
        fields, files = {}, {}

        for part in parts[1:-1]:
            if not part.strip(): continue
            header, _, content = part.partition(b"\r\n\r\n")
            name_m = re.search(b'name="([^"]+)"', header)
            if not name_m: continue
            name = name_m.group(1).decode()
            if b"filename=" in header:
                files[name] = content.strip(b"\r\n")
                files[f"{name}_header"] = header  # сохраняем заголовок для определения типа
            else:
                fields[name] = content.strip(b"\r\n").decode("utf-8", errors="ignore")

        if "name" not in fields: return self.json_error(400, "Missing name")

        photo_path = None
        if "photo" in files and files["photo"]:
            hdr = files.get("photo_header", b"")
            ext = "jpg"
            if b"image/png" in hdr: ext = "png"
            elif b"image/webp" in hdr: ext = "webp"
            elif b"image/gif" in hdr: ext = "gif"

            filename = f"{uuid.uuid4().hex}.{ext}"
            filepath = os.path.join(UPLOAD_DIR, filename)
            with open(filepath, "wb") as f: f.write(files["photo"])
            photo_path = filepath.replace("\\", "/")

        # Опциональное место хранения: пустая строка -> NULL
        loc_id = int(fields["location_id"]) if fields.get("location_id", "").strip() else None
        room_id = int(fields["room_id"]) if fields.get("room_id", "").strip() else None

        with get_db() as db:
            cur = db.cursor()
            cur.execute("""INSERT INTO items (storage_location_id, room_id, name, photo_path, status, comment, quantity)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (loc_id, room_id, fields["name"], photo_path,
                         fields.get("status", "в наличии"), fields.get("comment", ""), int(fields.get("quantity", 1))))

 
        self.json_response({"id": cur.lastrowid, "photo_path": photo_path})

    def json_response(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())

    def json_error(self, status, msg):
        self.json_response({"error": msg}, status)

if __name__ == "__main__":
    server = http.server.HTTPServer(("127.0.0.1", 8000), InventoryHandler)
    print("🚀 Сервер запущен: http://127.0.0.1:8000")
    server.serve_forever()
