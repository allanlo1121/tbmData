import json
import uuid
from pathlib import Path
from utils.db import db_cursor  # 数据库连接


SYSTEM_USER_ID = '6b7b6472-da9a-411d-94a0-27bd8fcd822e'



def get_master_data_id(cur, unit_type_code):
    print(f"🔍 查找主数据分类 ID: unit_type_code={unit_type_code}")
    if not unit_type_code:
        return None
    cur.execute("SELECT id FROM master_data WHERE code = %s;", (unit_type_code,))
    row = cur.fetchone()
    return row["id"] if row else None


def import_external_units(update_existing=False, unit_type_code=None, json_path=None):
    """
    导入 external_units：
    - update_existing=False：只插入，不更新
    - update_existing=True：插入 + 更新已存在的数据
    """
    inserted, updated, skipped = 0, 0, 0
    updates = []

    with db_cursor() as cur:
        unit_type_id = get_master_data_id(cur, unit_type_code)

        if not unit_type_id:
            print(f"❌ 错误：未找到主数据分类 '{unit_type_code}'")
            print("💡 提示：请先在 master_data 创建该分类，或检查名称是否一致")
            import sys
            sys.exit(1)

        # 读取 JSON 文件
        with open(json_path, "r", encoding="utf-8") as f:
            units = json.load(f)

        print(f"📦 共读取 {len(units)} 条，准备导入 external_units ...")

        for item in units:
            name = item.get("name")
            code = item.get("code") or "UNSPECIFIED"  # ⚠️ 避免 NOT NULL 错误
            
            external_global_id = item.get("ctcemti_bltjzz_serial_id")
            

            if not name:
                skipped += 1
                continue

            
            new_id = str(uuid.uuid4())

            if not external_global_id:
                external_global_id = new_id  # 使用新 ID 作为 external_global_id

            # ----------------------
            #   INSERT 逻辑
            # ----------------------
            cur.execute("""
                INSERT INTO external_units (
                    id,code, name,unit_type_id, external_global_id,
                    created_at, updated_at, created_by, updated_by
                )
                VALUES (%s,%s,%s, %s, %s,
                        NOW(), NOW(), %s, %s)
                ON CONFLICT (external_global_id) DO NOTHING
                RETURNING id;
            """, (
                new_id,                
                code,
                name,
                unit_type_id,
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
                    "unit_type_id": unit_type_id,
                    "code": code,                   
                    "name": name,                    
                })

        # ----------------------
        #   UPDATE 逻辑（可开关）
        # ----------------------
        if update_existing:
            print(f"🔧 开启更新模式：准备更新 {len(updates)} 条数据...")

            for u in updates:
                with db_cursor() as ucur:
                    ucur.execute("""
                        UPDATE external_units SET                        
                            name = %s,
                            code = %s,
                            unit_type_id = %s,                            
                            updated_at = NOW(),
                            updated_by = %s
                        WHERE external_global_id = %s;
                    """, (
                        u["name"],
                        u["code"],
                        u["unit_type_id"],
                        SYSTEM_USER_ID,
                        u["external_global_id"]
                    ))
                updated += 1

        else:
            print(f"⏭️ 未开启更新模式，跳过 {len(updates)} 条已存在的数据")

    print(f"✅ 导入完成：新增 {inserted} 条，更新 {updated} 条，跳过 {skipped} 条")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Import external_units items")

    parser.add_argument(
        "--name",
        "-n",
        required=True,
        help="master_data.code，例如：外部单位分类"
    )

    parser.add_argument(
        "--file",
        "-f",
        required=True,
        help="要导入的 JSON 文件路径"
    )

    parser.add_argument(
        "--update",
        "-u",
        action="store_true",
        help="是否更新已有数据（默认 False）"
    )

    args = parser.parse_args()

    MD_NAME = args.name
    JSON_PATH = Path(args.file)

    import_external_units(
        update_existing=args.update,
        unit_type_code=args.name,         # ←★ 必须传入！
        json_path=args.file        # ←★ 必须传入！
    )
