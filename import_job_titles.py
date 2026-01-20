import json
from db import db_cursor

DEFINITION_CODE = "JOB_TITLE"
JSON_PATH = "master_data/job_titles.json"


def import_job_titles():
    with db_cursor() as cur:
        # 获取或创建定义
        cur.execute("SELECT id FROM master_definitions WHERE code = %s", (DEFINITION_CODE,))
        result = cur.fetchone()
        if not result:
            print(f"⚙️ 未找到定义 '{DEFINITION_CODE}'，正在创建...")
            cur.execute("""
                INSERT INTO master_definitions (code, name, description, created_at, updated_at)
                VALUES (%s, %s, %s, NOW(), NOW())
                RETURNING id;
            """, (DEFINITION_CODE, "职务名称", "定义员工职务名称（Job Title），例如项目经理、业务经理、安全员等"))
            definition_id = cur.fetchone()["id"]
            print(f"🎉 已创建 master_definitions: id = {definition_id}")
        else:
            definition_id = result["id"]

        # 读取 JSON 文件
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        print(f"✅ 读取到 {len(data)} 条职务名称数据，准备导入 master_data...")

        inserted = 0
        for seq, item in enumerate(data, start=1):
            code = item.get("code")
            name = item.get("name")
            external_code = item.get("ctcemti_bltjzz_serial_id")
            if not code or not name:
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

        print(f"🎯 成功导入 {inserted} 条职务名称数据。")


if __name__ == "__main__":
    import_job_titles()
