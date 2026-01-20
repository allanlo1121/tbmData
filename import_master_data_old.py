import json
import sys
from pathlib import Path
from db import db_cursor

def import_master_data(def_code: str, json_path: str):
    """通用主数据导入函数"""
    with db_cursor() as cur:
        # 检查 master_definitions 是否存在
        cur.execute("SELECT id FROM master_definitions WHERE code = %s", (def_code,))
        result = cur.fetchone()

        if not result:
            print(f"⚙️ 未找到定义 '{def_code}'，正在创建...")
            name = input(f"请输入定义名称（例如 '职务名称' 或 '员工类型'）：").strip() or def_code
            desc = input(f"请输入描述（可留空）：").strip() or f"主数据定义 {def_code}"
            cur.execute("""
                INSERT INTO master_definitions (code, name, description, created_at, updated_at)
                VALUES (%s, %s, %s, NOW(), NOW())
                RETURNING id;
            """, (def_code, name, desc))
            definition_id = cur.fetchone()["id"]
            print(f"🎉 已创建 master_definitions: id = {definition_id}")
        else:
            definition_id = result["id"]
            print(f"✅ 找到定义 '{def_code}'（id={definition_id}）")

        # 加载 JSON 文件
        json_file = Path(json_path)
        if not json_file.exists():
            print(f"❌ 未找到文件：{json_path}")
            sys.exit(1)

        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        print(f"📦 共读取 {len(data)} 条记录，准备导入 master_data ...")

        inserted, skipped = 0, 0
        for seq, item in enumerate(data, start=1):
            code = item.get("code")
            name = item.get("name") or item.get("value")
            external_code = (
                item.get("ctcemti_bltjzz_serial_id")
                or item.get("external_code")
                or item.get("id")
            )

            if not code or not name:
                print(f"⚠️ 跳过无效记录: {item}")
                skipped += 1
                continue

            cur.execute("""
                INSERT INTO master_data (
                    definition_id, code, value, description, sequence,
                    is_system, is_disabled, external_code, created_at, updated_at
                )
                VALUES (%s, %s, %s, NULL, %s, TRUE, FALSE, %s, NOW(), NOW())
                ON CONFLICT DO NOTHING;
            """, (definition_id, code, name, seq, external_code))
            inserted += 1

        print(f"🎯 导入完成：新增 {inserted} 条，跳过 {skipped} 条。")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("❌ 用法示例：")
        print("   python import_master_data.py JOB_TITLE master_data/job_titles.json")
        sys.exit(1)

    def_code = sys.argv[1].strip().upper()
    json_path = sys.argv[2].strip()
    import_master_data(def_code, json_path)
