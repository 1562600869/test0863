## 1. 架构设计

```mermaid
flowchart TB
    subgraph "前端"
        A["原生 HTML/CSS/JS"]
    end
    subgraph "后端 (Python标准库)"
        B["http.server HTTP服务"]
        C["REST API 路由"]
    end
    subgraph "数据层"
        D["SQLite 数据库"]
    end
    A -->|"fetch API"| C
    C -->|"sqlite3"| D
    B -->|"静态文件服务"| A
```

## 2. 技术说明

- 前端：原生 HTML + CSS + JavaScript（无框架，无构建工具）
- 后端：Python 3 标准库（http.server + sqlite3），不安装任何第三方包
- 数据库：SQLite 3（单文件 manga_rental.db）
- 启动方式：`python server.py`，监听 localhost:4000

## 3. 路由定义

| 路由 | 用途 |
|------|------|
| / | 主页面（SPA单页应用） |
| /api/mangas | 漫画档案 CRUD |
| /api/members | 会员管理 CRUD |
| /api/borrows | 借阅记录 CRUD + 归还 |
| /api/borrows/active | 当前借阅中的列表 |
| /api/stats | 仪表盘统计数据 |

## 4. API 定义

### 4.1 漫画档案 API

| 方法 | 路径 | 说明 | 请求体 | 响应 |
|------|------|------|--------|------|
| GET | /api/mangas | 获取漫画列表（支持 ?q=&type=&status= 筛选） | - | [{id, title, author, publisher, volumes, type, status}] |
| POST | /api/mangas | 新增漫画 | {title, author, publisher, volumes, type, status} | {id, ...} |
| PUT | /api/mangas/:id | 更新漫画 | {title, author, publisher, volumes, type, status} | {id, ...} |
| DELETE | /api/mangas/:id | 删除漫画 | - | {ok: true} |

### 4.2 会员管理 API

| 方法 | 路径 | 说明 | 请求体 | 响应 |
|------|------|------|--------|------|
| GET | /api/members | 获取会员列表（支持 ?q=&level= 筛选） | - | [{id, nickname, phone, deposit, level}] |
| POST | /api/members | 新增会员 | {nickname, phone, deposit, level} | {id, ...} |
| PUT | /api/members/:id | 更新会员 | {nickname, phone, deposit, level} | {id, ...} |
| DELETE | /api/members/:id | 删除会员 | - | {ok: true} |

### 4.3 借阅记录 API

| 方法 | 路径 | 说明 | 请求体 | 响应 |
|------|------|------|--------|------|
| GET | /api/borrows | 获取全部借阅记录 | - | [{id, member_id, manga_id, borrow_date, due_date, return_date, member_name, manga_title, overdue_days}] |
| POST | /api/borrows | 新建借阅 | {member_id, manga_id, borrow_date, due_date} | {id, ...} |
| PUT | /api/borrows/:id/return | 归还登记 | {return_date} | {id, ..., overdue_days} |
| GET | /api/borrows/active | 获取当前借阅中列表 | - | [{id, member_id, manga_id, borrow_date, due_date, member_name, manga_title, overdue_days}] |

### 4.4 统计 API

| 方法 | 路径 | 说明 | 请求体 | 响应 |
|------|------|------|--------|------|
| GET | /api/stats | 仪表盘统计 | - | {total_mangas, in_stock, borrowed, total_members, overdue_count, top_overdue: [...]} |

## 5. 服务架构图

```mermaid
flowchart LR
    A["HTTP请求"] --> B["路由分发"]
    B --> C["漫画处理器"]
    B --> D["会员处理器"]
    B --> E["借阅处理器"]
    B --> F["统计处理器"]
    C --> G["SQLite"]
    D --> G
    E --> G
    F --> G
```

## 6. 数据模型

### 6.1 数据模型定义

```mermaid
erDiagram
    "manga" {
        int id PK
        text title
        text author
        text publisher
        int volumes
        text type
        text status
    }
    "member" {
        int id PK
        text nickname
        text phone
        int deposit
        text level
    }
    "borrow" {
        int id PK
        int member_id FK
        int manga_id FK
        text borrow_date
        text due_date
        text return_date
    }
    "member" ||--o{ "borrow" : "借阅"
    "manga" ||--o{ "borrow" : "被借"
```

### 6.2 数据定义语言

```sql
CREATE TABLE IF NOT EXISTS manga (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    publisher TEXT NOT NULL DEFAULT '',
    volumes INTEGER NOT NULL DEFAULT 1,
    type TEXT NOT NULL CHECK(type IN ('少年','少女','青年','成人')) DEFAULT '少年',
    status TEXT NOT NULL CHECK(status IN ('在库','已借出','丢失')) DEFAULT '在库'
);

CREATE TABLE IF NOT EXISTS member (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    deposit INTEGER NOT NULL DEFAULT 0,
    level TEXT NOT NULL CHECK(level IN ('普通','VIP')) DEFAULT '普通'
);

CREATE TABLE IF NOT EXISTS borrow (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    manga_id INTEGER NOT NULL,
    borrow_date TEXT NOT NULL,
    due_date TEXT NOT NULL,
    return_date TEXT,
    FOREIGN KEY (member_id) REFERENCES member(id),
    FOREIGN KEY (manga_id) REFERENCES manga(id)
);

CREATE INDEX IF NOT EXISTS idx_borrow_member ON borrow(member_id);
CREATE INDEX IF NOT EXISTS idx_borrow_manga ON borrow(manga_id);
CREATE INDEX IF NOT EXISTS idx_borrow_return ON borrow(return_date);
CREATE INDEX IF NOT EXISTS idx_manga_status ON manga(status);
CREATE INDEX IF NOT EXISTS idx_manga_type ON manga(type);
CREATE INDEX IF NOT EXISTS idx_member_level ON member(level);
```
