import http.server
import json
import sqlite3
import urllib.parse
import os
from datetime import date, datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manga_rental.db")
HTML_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
PORT = 4000

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS manga (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL DEFAULT '',
        publisher TEXT NOT NULL DEFAULT '',
        volumes INTEGER NOT NULL DEFAULT 1,
        type TEXT NOT NULL CHECK(type IN ('少年','少女','青年','成人')) DEFAULT '少年',
        status TEXT NOT NULL CHECK(status IN ('在库','已借出','丢失')) DEFAULT '在库'
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS member (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nickname TEXT NOT NULL,
        phone TEXT NOT NULL DEFAULT '',
        deposit INTEGER NOT NULL DEFAULT 0,
        level TEXT NOT NULL CHECK(level IN ('普通','VIP')) DEFAULT '普通'
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS borrow (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id INTEGER NOT NULL,
        manga_id INTEGER NOT NULL,
        borrow_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        FOREIGN KEY (member_id) REFERENCES member(id),
        FOREIGN KEY (manga_id) REFERENCES manga(id)
    )""")
    c.execute("CREATE INDEX IF NOT EXISTS idx_borrow_member ON borrow(member_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_borrow_manga ON borrow(manga_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_borrow_return ON borrow(return_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_manga_status ON manga(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_manga_type ON manga(type)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_member_level ON member(level)")
    conn.commit()
    c.execute("SELECT COUNT(*) FROM manga")
    if c.fetchone()[0] == 0:
        seed_db(conn)
    conn.close()

def seed_db(conn):
    c = conn.cursor()
    mangas = [
        ("海贼王", "尾田荣一郎", "集英社", 102, "少年", "在库"),
        ("火影忍者", "岸本齐史", "集英社", 72, "少年", "在库"),
        ("进击的巨人", "谏山创", "讲谈社", 34, "青年", "已借出"),
        ("美少女战士", "武内直子", "讲谈社", 18, "少女", "在库"),
        ("浪客行", "井上雄彦", "讲谈社", 37, "青年", "在库"),
        ("名侦探柯南", "青山刚昌", "小学馆", 103, "少年", "在库"),
        ("钢之炼金术师", "荒川弘", "史克威尔艾尼克斯", 27, "少年", "丢失"),
        ("NANA", "矢泽爱", "集英社", 21, "少女", "已借出"),
        ("攻壳机动队", "士郎正宗", "讲谈社", 11, "青年", "在库"),
        ("灌篮高手", "井上雄彦", "集英社", 31, "少年", "在库"),
    ]
    c.executemany("INSERT INTO manga (title, author, publisher, volumes, type, status) VALUES (?,?,?,?,?,?)", mangas)
    members = [
        ("小林", "13800001111", 50000, "VIP"),
        ("佐藤", "13900002222", 30000, "普通"),
        ("田中", "13700003333", 50000, "VIP"),
        ("铃木", "13600004444", 20000, "普通"),
        ("高桥", "13500005555", 30000, "普通"),
    ]
    c.executemany("INSERT INTO member (nickname, phone, deposit, level) VALUES (?,?,?,?)", members)
    today = date.today()
    borrows = [
        (3, 3, today.replace(month=today.month - 1 if today.month > 1 else 12).isoformat(), today.replace(day=today.day - 5 if today.day > 5 else 28).isoformat(), None),
        (4, 8, today.isoformat(), today.replace(day=today.day + 14 if today.day + 14 <= 28 else 28).isoformat(), None),
    ]
    c.executemany("INSERT INTO borrow (member_id, manga_id, borrow_date, due_date, return_date) VALUES (?,?,?,?,?)", borrows)
    c.execute("INSERT INTO borrow (member_id, manga_id, borrow_date, due_date, return_date) VALUES (?,?,?,?,?)",
              (1, 1, today.replace(month=today.month - 1 if today.month > 1 else 12).isoformat(),
               today.replace(day=today.day - 10 if today.day > 10 else 28).isoformat(), None))
    returned = today.isoformat()
    c.execute("INSERT INTO borrow (member_id, manga_id, borrow_date, due_date, return_date) VALUES (?,?,?,?,?)",
              (2, 5, today.replace(month=today.month - 2 if today.month > 2 else 12).isoformat(),
               today.replace(month=today.month - 1 if today.month > 1 else 12).isoformat(), returned))
    conn.commit()

def calc_overdue(due_date_str, return_date_str=None):
    due = datetime.strptime(due_date_str, "%Y-%m-%d").date()
    compare = datetime.strptime(return_date_str, "%Y-%m-%d").date() if return_date_str else date.today()
    diff = (compare - due).days
    return diff if diff > 0 else 0

def rows_to_dicts(rows):
    return [dict(r) for r in rows]

VALID_MANGA_TYPES = ('少年', '少女', '青年', '成人')
VALID_MANGA_STATUSES = ('在库', '已借出', '丢失')
VALID_MEMBER_LEVELS = ('普通', 'VIP')

def validate_manga_type(mtype):
    if mtype not in VALID_MANGA_TYPES:
        raise ValueError(f"漫画类型必须是: {', '.join(VALID_MANGA_TYPES)}")

def validate_manga_status(status):
    if status not in VALID_MANGA_STATUSES:
        raise ValueError(f"漫画状态必须是: {', '.join(VALID_MANGA_STATUSES)}")

def validate_member_level(level):
    if level not in VALID_MEMBER_LEVELS:
        raise ValueError(f"会员等级必须是: {', '.join(VALID_MEMBER_LEVELS)}")

class RequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html_bytes):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", len(html_bytes))
        self.end_headers()
        self.wfile.write(html_bytes)

    def send_error_json(self, msg, status=400):
        self.send_json({"error": msg}, status)

    def read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def route(self, method):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        params = urllib.parse.parse_qs(parsed.query)

        if method == "GET" and path == "/":
            with open(HTML_PATH, "rb") as f:
                self.send_html(f.read())
            return True

        if path.startswith("/api/"):
            return self.handle_api(method, path, params)

        self.send_error_json("Not Found", 404)
        return True

    def handle_api(self, method, path, params):
        conn = get_db()
        try:
            if path == "/api/stats" and method == "GET":
                return self.api_stats(conn)
            elif path == "/api/mangas" and method == "GET":
                return self.api_mangas_list(conn, params)
            elif path == "/api/mangas" and method == "POST":
                return self.api_mangas_create(conn)
            elif path.startswith("/api/mangas/") and method == "PUT":
                mid = path.split("/")[-1]
                return self.api_mangas_update(conn, mid)
            elif path.startswith("/api/mangas/") and method == "DELETE":
                mid = path.split("/")[-1]
                return self.api_mangas_delete(conn, mid)
            elif path == "/api/members" and method == "GET":
                return self.api_members_list(conn, params)
            elif path == "/api/members" and method == "POST":
                return self.api_members_create(conn)
            elif path.startswith("/api/members/") and method == "PUT":
                mid = path.split("/")[-1]
                return self.api_members_update(conn, mid)
            elif path.startswith("/api/members/") and method == "DELETE":
                mid = path.split("/")[-1]
                return self.api_members_delete(conn, mid)
            elif path == "/api/borrows/active" and method == "GET":
                return self.api_borrows_active(conn)
            elif path == "/api/borrows" and method == "GET":
                return self.api_borrows_list(conn)
            elif path == "/api/borrows" and method == "POST":
                return self.api_borrows_create(conn)
            elif path.startswith("/api/borrows/") and "/return" in path and method == "PUT":
                parts = path.split("/")
                bid = parts[3]
                return self.api_borrows_return(conn, bid)
            else:
                self.send_error_json("Not Found", 404)
                return True
        finally:
            conn.close()

    def api_stats(self, conn):
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM manga")
        total_mangas = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM manga WHERE status='在库'")
        in_stock = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM manga WHERE status='已借出'")
        borrowed = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM member")
        total_members = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM borrow WHERE return_date IS NULL AND due_date < date('now')")
        overdue_count = c.fetchone()[0]
        c.execute("""SELECT b.id, m.title as manga_title, mb.nickname as member_name,
                     b.borrow_date, b.due_date
                     FROM borrow b JOIN manga m ON b.manga_id=m.id JOIN member mb ON b.member_id=mb.id
                     WHERE b.return_date IS NULL AND b.due_date < date('now')
                     ORDER BY b.due_date ASC LIMIT 5""")
        top_overdue = []
        for r in c.fetchall():
            item = dict(r)
            item["overdue_days"] = calc_overdue(item["due_date"])
            top_overdue.append(item)
        self.send_json({
            "total_mangas": total_mangas,
            "in_stock": in_stock,
            "borrowed": borrowed,
            "total_members": total_members,
            "overdue_count": overdue_count,
            "top_overdue": top_overdue
        })
        return True

    def api_mangas_list(self, conn, params):
        q = params.get("q", [""])[0]
        mtype = params.get("type", [""])[0]
        status = params.get("status", [""])[0]
        sql = "SELECT * FROM manga WHERE 1=1"
        vals = []
        if q:
            sql += " AND (title LIKE ? OR author LIKE ?)"
            vals.extend([f"%{q}%", f"%{q}%"])
        if mtype:
            sql += " AND type=?"
            vals.append(mtype)
        if status:
            sql += " AND status=?"
            vals.append(status)
        sql += " ORDER BY id DESC"
        c = conn.cursor()
        c.execute(sql, vals)
        self.send_json(rows_to_dicts(c.fetchall()))
        return True

    def api_mangas_create(self, conn):
        data = self.read_body()
        try:
            mtype = data.get("type", "少年")
            status = data.get("status", "在库")
            validate_manga_type(mtype)
            validate_manga_status(status)
        except ValueError as e:
            self.send_error_json(str(e))
            return True
        c = conn.cursor()
        c.execute("INSERT INTO manga (title, author, publisher, volumes, type, status) VALUES (?,?,?,?,?,?)",
                  (data.get("title",""), data.get("author",""), data.get("publisher",""),
                   data.get("volumes",1), mtype, status))
        conn.commit()
        c.execute("SELECT * FROM manga WHERE id=?", (c.lastrowid,))
        self.send_json(dict(c.fetchone()), 201)
        return True

    def api_mangas_update(self, conn, mid):
        data = self.read_body()
        try:
            mtype = data.get("type", "少年")
            status = data.get("status", "在库")
            validate_manga_type(mtype)
            validate_manga_status(status)
        except ValueError as e:
            self.send_error_json(str(e))
            return True
        c = conn.cursor()
        c.execute("UPDATE manga SET title=?, author=?, publisher=?, volumes=?, type=?, status=? WHERE id=?",
                  (data.get("title",""), data.get("author",""), data.get("publisher",""),
                   data.get("volumes",1), mtype, status, mid))
        conn.commit()
        c.execute("SELECT * FROM manga WHERE id=?", (mid,))
        row = c.fetchone()
        if row:
            self.send_json(dict(row))
        else:
            self.send_error_json("Not found", 404)
        return True

    def api_mangas_delete(self, conn, mid):
        c = conn.cursor()
        c.execute("DELETE FROM manga WHERE id=?", (mid,))
        conn.commit()
        self.send_json({"ok": True})
        return True

    def api_members_list(self, conn, params):
        q = params.get("q", [""])[0]
        level = params.get("level", [""])[0]
        sql = "SELECT * FROM member WHERE 1=1"
        vals = []
        if q:
            sql += " AND (nickname LIKE ? OR phone LIKE ?)"
            vals.extend([f"%{q}%", f"%{q}%"])
        if level:
            sql += " AND level=?"
            vals.append(level)
        sql += " ORDER BY id DESC"
        c = conn.cursor()
        c.execute(sql, vals)
        self.send_json(rows_to_dicts(c.fetchall()))
        return True

    def api_members_create(self, conn):
        data = self.read_body()
        try:
            level = data.get("level", "普通")
            validate_member_level(level)
        except ValueError as e:
            self.send_error_json(str(e))
            return True
        c = conn.cursor()
        c.execute("INSERT INTO member (nickname, phone, deposit, level) VALUES (?,?,?,?)",
                  (data.get("nickname",""), data.get("phone",""), data.get("deposit",0), level))
        conn.commit()
        c.execute("SELECT * FROM member WHERE id=?", (c.lastrowid,))
        self.send_json(dict(c.fetchone()), 201)
        return True

    def api_members_update(self, conn, mid):
        data = self.read_body()
        try:
            level = data.get("level", "普通")
            validate_member_level(level)
        except ValueError as e:
            self.send_error_json(str(e))
            return True
        c = conn.cursor()
        c.execute("UPDATE member SET nickname=?, phone=?, deposit=?, level=? WHERE id=?",
                  (data.get("nickname",""), data.get("phone",""), data.get("deposit",0), level, mid))
        conn.commit()
        c.execute("SELECT * FROM member WHERE id=?", (mid,))
        row = c.fetchone()
        if row:
            self.send_json(dict(row))
        else:
            self.send_error_json("Not found", 404)
        return True

    def api_members_delete(self, conn, mid):
        c = conn.cursor()
        c.execute("DELETE FROM member WHERE id=?", (mid,))
        conn.commit()
        self.send_json({"ok": True})
        return True

    def _enrich_borrows(self, rows):
        result = []
        for r in rows:
            item = dict(r)
            item["overdue_days"] = calc_overdue(item["due_date"], item.get("return_date"))
            result.append(item)
        return result

    def api_borrows_list(self, conn):
        c = conn.cursor()
        c.execute("""SELECT b.*, m.title as manga_title, mb.nickname as member_name
                     FROM borrow b JOIN manga m ON b.manga_id=m.id JOIN member mb ON b.member_id=mb.id
                     ORDER BY b.id DESC""")
        rows = c.fetchall()
        self.send_json(self._enrich_borrows(rows))
        return True

    def api_borrows_active(self, conn):
        c = conn.cursor()
        c.execute("""SELECT b.*, m.title as manga_title, mb.nickname as member_name
                     FROM borrow b JOIN manga m ON b.manga_id=m.id JOIN member mb ON b.member_id=mb.id
                     WHERE b.return_date IS NULL
                     ORDER BY b.due_date ASC""")
        rows = c.fetchall()
        self.send_json(self._enrich_borrows(rows))
        return True

    def api_borrows_create(self, conn):
        data = self.read_body()
        manga_id = data.get("manga_id")
        c = conn.cursor()
        c.execute("SELECT status, title FROM manga WHERE id=?", (manga_id,))
        manga = c.fetchone()
        if not manga:
            self.send_error_json("漫画不存在", 404)
            return True
        if manga["status"] != "在库":
            self.send_error_json(f"《{manga['title']}》当前状态为「{manga['status']}」，无法借出", 400)
            return True
        c.execute("INSERT INTO borrow (member_id, manga_id, borrow_date, due_date) VALUES (?,?,?,?)",
                  (data.get("member_id"), manga_id,
                   data.get("borrow_date"), data.get("due_date")))
        c.execute("UPDATE manga SET status='已借出' WHERE id=?", (manga_id,))
        conn.commit()
        c.execute("""SELECT b.*, m.title as manga_title, mb.nickname as member_name
                     FROM borrow b JOIN manga m ON b.manga_id=m.id JOIN member mb ON b.member_id=mb.id
                     WHERE b.id=?""", (c.lastrowid,))
        self.send_json(self._enrich_borrows(c.fetchall())[0], 201)
        return True

    def api_borrows_return(self, conn, bid):
        data = self.read_body()
        return_date = data.get("return_date", date.today().isoformat())
        c = conn.cursor()
        c.execute("UPDATE borrow SET return_date=? WHERE id=?", (return_date, bid))
        c.execute("SELECT manga_id FROM borrow WHERE id=?", (bid,))
        row = c.fetchone()
        if row:
            c.execute("UPDATE manga SET status='在库' WHERE id=?", (row["manga_id"],))
        conn.commit()
        c.execute("""SELECT b.*, m.title as manga_title, mb.nickname as member_name
                     FROM borrow b JOIN manga m ON b.manga_id=m.id JOIN member mb ON b.member_id=mb.id
                     WHERE b.id=?""", (bid,))
        result = self._enrich_borrows(c.fetchall())
        self.send_json(result[0] if result else {"error": "Not found"})
        return True

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

def main():
    init_db()
    server = http.server.HTTPServer(("127.0.0.1", PORT), RequestHandler)
    print(f"漫画租借管理系统已启动: http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        server.server_close()

if __name__ == "__main__":
    main()
