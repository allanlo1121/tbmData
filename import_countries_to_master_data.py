import json
import psycopg2
from datetime import datetime
from pathlib import Path

# === 🔧 数据库连接配置 ===
DB_CONFIG = {
    "dbname": "postgres",
    "user": "postgres",
    "password": "Luo112781",
    "host": "localhost",
    "port": 5433,
}

# === ⚙️ 主数据定义 code 和 name ===
DEFINITION_CODE = "COUNTRY"
DEFINITION_NAME = "国家"

# === 📁 JSON 文件路径（自动定位到脚本同级的 master-data/country.json） ===
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "country.json"


def ensure_definition_exists(cur):
    """检查 master_definitions 中是否存在指定 code，没有则自动插入"""
    cur.execute("SELECT id FROM master_definitions WHERE code = %s", (DEFINITION_CODE,))
    result = cur.fetchone()

    if result:
        definition_id = result[0]
        print(f"✅ 已存在定义 '{DEFINITION_CODE}' (id={definition_id})")
        return definition_id

    print(f"⚙️ 未找到定义 '{DEFINITION_CODE}'，正在创建...")
    cur.execute(
        """
        INSERT INTO master_definitions (code, name, description, created_at, updated_at)
        VALUES (%s, %s, %s, now(), now())
        RETURNING id;
        """,
        (DEFINITION_CODE, DEFINITION_NAME, "国家主数据定义"),
    )
    definition_id = cur.fetchone()[0]
    print(f"🎉 已创建 master_definitions: id = {definition_id}")
    return definition_id


def import_countries():
    # === 连接数据库 ===
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # === 确保定义存在 ===
    definition_id = ensure_definition_exists(cur)

    # === 读取 JSON 文件 ===
    if not JSON_PATH.exists():
        raise FileNotFoundError(f"❌ 找不到文件: {JSON_PATH}")

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        countries = json.load(f)

    print(f"✅ 读取到 {len(countries)} 条国家数据，准备导入 master_data ...")

    inserted = 0
    for seq, c in enumerate(countries, start=1):
        code = c.get("code")
        name = c.get("name")
        external_code = c.get("ctcemti_bltjzz_serial_id")

        if not code or not name:
            print(f"⚠️ 跳过无效记录：{c}")
            continue

        cur.execute(
            """
            INSERT INTO master_data (
                definition_id, code, value, description, sequence,
                is_system, is_disabled, external_code, created_at, updated_at
            )
            VALUES (%s, %s, %s, NULL, %s, TRUE, FALSE, %s, now(), now())
            ON CONFLICT (definition_id, code) DO NOTHING;
            """,
            (definition_id, code, name, seq, external_code),
        )
        inserted += 1

    conn.commit()
    cur.close()
    conn.close()

    print(f"🎉 成功导入 {inserted} 条国家数据到 master_data！")


if __name__ == "__main__":
    import_countries()
