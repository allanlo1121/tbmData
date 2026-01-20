"""
db.py - 通用 PostgreSQL 连接管理模块
---------------------------------
适用于 Supabase / Docker / 本地 PostgreSQL。
可在所有数据导入脚本中直接引用。
"""

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError as e:
    raise ImportError(
        "psycopg2 未安装。请运行: pip install psycopg2-binary 或在你的虚拟环境中安装 psycopg2 后重试。"
    ) from e
from contextlib import contextmanager

# ============================================
# 🔧 数据库连接配置
# ============================================
DB_CONFIG = {
    "host": "localhost",      # ✅ 改成你的实际数据库主机或 Docker 容器名
    "port": 5433,             # ✅ Supabase Docker 默认映射端口通常是 5433
    "dbname": "postgres",    # ✅ 数据库名
    "user": "postgres",
    "password": "Luo112781",  # ✅ 请替换为实际密码
}


# ============================================
# 🧱 基础连接函数
# ============================================
def get_connection():
    """返回一个新的 psycopg2 连接对象"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print("❌ 数据库连接失败：", e)
        raise


def get_cursor(conn):
    """
    返回一个游标对象（带字段名的 RealDictCursor）
    示例:
        cur = get_cursor(conn)
        cur.execute("SELECT * FROM organizations LIMIT 1;")
        row = cur.fetchone()
        print(row["name"])
    """
    return conn.cursor(cursor_factory=RealDictCursor)


# ============================================
# ⚙️ 上下文管理器（推荐）
# ============================================
@contextmanager
def db_cursor(auto_commit=True):
    """
    用法示例:
        from db import db_cursor

        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM master_data;")
            print(cur.fetchone())

    自动：
    ✅ 打开连接
    ✅ 自动提交（或出错回滚）
    ✅ 自动关闭连接和游标
    """
    conn = None
    cur = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield cur
        if auto_commit:
            conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print("⚠️ 数据库操作失败：", e)
        raise
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()
