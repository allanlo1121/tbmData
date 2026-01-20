import json
import uuid
from pathlib import Path
from utils.db import db_cursor  # 数据库连接

BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "master_definitions.json"

TOP_MD_NAME = "主数据分类"
SYSTEM_USER_ID = '6b7b6472-da9a-411d-94a0-27bd8fcd822e'

def get_top_md_id(cur):
    """获取顶层 master_definitions，如果不存在则创建"""
    cur.execute("SELECT id FROM master_definitions WHERE name = %s;", (TOP_MD_NAME,))
    row = cur.fetchone()
    if row:
        return row["id"]

    new_id = str(uuid.uuid4())

    cur.execute("""
        INSERT INTO master_definitions (
            id, code, name, external_global_id, description, parent_id,
            created_at, updated_at, created_by, updated_by
        )
        VALUES (
            %s, %s, %s, %s, %s, NULL,
            NOW(), NOW(), %s, %s
        );
    """, (
        new_id,
        "MASTER-DATA",
        TOP_MD_NAME,
        "MASTER-DATA",
        None,
        SYSTEM_USER_ID,
        SYSTEM_USER_ID,
    ))

    return new_id


def get_parent_id(cur, md_parent):
    if not md_parent:
        return None
    cur.execute("SELECT id FROM master_definitions WHERE external_global_id = %s;", (md_parent,))
    row = cur.fetchone()
    return row["id"] if row else None


def import_master_definitions(update_existing=False):
    """
    导入 master_definitions：
    - update_existing=False：只插入，不更新
    - update_existing=True：插入 + 更新已存在的数据
    """
    inserted, updated, skipped = 0, 0, 0
    updates = []

    with db_cursor() as cur:
        top_md_id = get_top_md_id(cur)

        # 读取 JSON 文件
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            mds = json.load(f)

        print(f"📦 共读取 {len(mds)} 条，准备导入 master_definitions ...")

        for item in mds:
            name = item.get("modelName")
            code = item.get("modelCode") or "UNSPECIFIED"  # ⚠️ 避免 NOT NULL 错误
            
            external_global_id = item.get("dataTypeId") or item.get("ctcemti_bltjzz_serial_id")
            parent_type_id = item.get("parentTypeId")

            if not name:
                skipped += 1
                continue

            parent_id = get_parent_id(cur, parent_type_id)
            new_id = str(uuid.uuid4())

            # ----------------------
            #   INSERT 逻辑
            # ----------------------
            cur.execute("""
                INSERT INTO master_definitions (
                    id, parent_id, code, name, external_global_id,
                    created_at, updated_at, created_by, updated_by
                )
                VALUES (%s, %s, %s, %s, %s,
                        NOW(), NOW(), %s, %s)
                ON CONFLICT (external_global_id) DO NOTHING
                RETURNING id;
            """, (
                new_id,
                parent_id,
                code,
                name,
                external_global_id,
                SYSTEM_USER_ID,
                SYSTEM_USER_ID
            ))

            row = cur.fetchone()

            if row:
                inserted += 1
            else:
                # 已存在 → 放入更新队列
                updates.append({
                    "external_global_id": external_global_id,
                    "parent_id": parent_id,
                    "name": name,
                    # 不更新 code！
                })

        # ----------------------
        #   UPDATE 逻辑（可开关）
        # ----------------------
        if update_existing:
            print(f"🔧 开启更新模式：准备更新 {len(updates)} 条数据...")

            for u in updates:
                with db_cursor() as ucur:
                    ucur.execute("""
                        UPDATE master_definitions SET
                            parent_id = %s,
                            name = %s,
                            updated_at = NOW(),
                            updated_by = %s
                        WHERE external_global_id = %s;
                    """, (
                        u["parent_id"],
                        u["name"],
                        SYSTEM_USER_ID,
                        u["external_global_id"]
                    ))
                updated += 1

        else:
            print(f"⏭️ 未开启更新模式，跳过 {len(updates)} 条已存在的数据")

    print(f"✅ 导入完成：新增 {inserted} 条，更新 {updated} 条，跳过 {skipped} 条")


if __name__ == "__main__":
    import sys

    # 默认不更新
    update_flag = False

    # 命令行参数支持:
    # python3 import_master_definitions.py update
    if len(sys.argv) > 1 and sys.argv[1].lower() == "update":
        update_flag = True

    import_master_definitions(update_existing=update_flag)
