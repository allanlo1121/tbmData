import json
import uuid
from pathlib import Path
from utils.db import db_cursor  # ✅ 使用统一数据库连接模块（修正导入路径）

# === 📁 JSON 文件路径 ===
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "all_org.json"

# === ⚙️ 顶层机构名称 ===
TOP_ORG_NAME = "中铁二局城通公司"


def get_top_org_id(cur):
    """获取顶层机构ID，如果不存在则创建"""
    cur.execute("SELECT id FROM organizations WHERE name = %s;", (TOP_ORG_NAME,))
    row = cur.fetchone()
    if row:
        print(f"✅ 找到顶层机构: {TOP_ORG_NAME} ({row['id']})")
        return row["id"]

    # 创建顶层机构
    new_id = str(uuid.uuid4())
    cur.execute("""
        INSERT INTO organizations (
            id, name, level, parent_ids, code, process_status
        ) VALUES (%s, %s, 1, '{}', %s, 'ACTIVE');
    """, (new_id, TOP_ORG_NAME, "0-001-003-006-036"))
    print(f"🎉 已创建顶层机构: {TOP_ORG_NAME} ({new_id})")
    return new_id

def get_parent_id(cur, org_parent):
    """根据父机构名称查找其ID"""
    cur.execute("SELECT id FROM organizations WHERE external_id = %s;", (org_parent,))
    row = cur.fetchone()
    print(f"🔍查找父机构ID: org_parent={org_parent} -> id={row['id'] if row else None}")
    if row:
        return row["id"]
    return None


def get_type_id(cur, org_type_code):
    """根据 org_type_code 查找 master_data 中的类型ID"""
    cur.execute("""
        SELECT id FROM master_data
        WHERE code = %s
        AND definition_id IN (
            SELECT id FROM master_definitions WHERE code = 'DIC_ORG_CATEGORY'
        );
    """, (org_type_code,))
    row = cur.fetchone()
    print(f"🔍 查找类型ID: org_type_code={org_type_code} -> id={row['id'] if row else None}")
    return row["id"] if row else None


def import_organizations():
    """导入下属机构数据"""
    inserted, updated, skipped = 0, 0, 0
    updates = []  # 暂存需要后续 UPDATE 的记录（插入时发现已存在 external_id）

    with db_cursor() as cur:
        # 获取顶层机构ID
        top_org_id = get_top_org_id(cur)

        # 读取 JSON 数据
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            orgs = json.load(f)

        print(f"📦 共读取 {len(orgs)} 条机构数据，准备导入 organizations ...")

        for item in orgs:
            name = item.get("org_short")
            fullname = item.get("org_name")
            code = item.get("org_code")
            org_type = item.get("org_type")
            external_id = item.get("org_id") or item.get("ctcemti_bltjzz_serial_id")
            org_parent = item.get("org_parent")
            sort_order = item.get("org_number")
            # 原始数据中可能有创建人姓名，但数据库的 created_by/updated_by 字段通常是 UUID
            # 使用 SYSTEM_USER_ID 写入 created_by/updated_by（UUID 或 None 写入 NULL）
            # 如果你有系统用户的 UUID（例如系统导入用户），在这里设置；否则使用 None 写入 NULL
            # 示例: SYSTEM_USER_ID = '00000000-0000-0000-0000-000000000000'
            SYSTEM_USER_ID = '6b7b6472-da9a-411d-94a0-27bd8fcd822e'

            if not name or not code:
                print(f"⚠️ 跳过无效记录: {item}")
                skipped += 1
                continue

            # 如果没有 external_id，仍用 name+parent 做预查以避免重复（因为 ON CONFLICT 只处理 external_id）
            if not external_id:
                cur.execute("SELECT id FROM organizations WHERE name = %s AND parent_id = %s;", (name, top_org_id))
                if cur.fetchone():
                    skipped += 1
                    continue

            # 获取类型ID
            org_type_id = get_type_id(cur, org_type)
            new_id = str(uuid.uuid4())
            parent_id = get_parent_id(cur, org_parent)

            if external_id:
                # 尝试插入：如果已存在则 ON CONFLICT DO NOTHING，不在此处 UPDATE，收集到 updates 列表后统一更新
                cur.execute("""
                    INSERT INTO organizations (
                        id, parent_id, org_type_id, code, name, fullname,
                        level,sort_order,
                        created_at, updated_at, created_by, updated_by, external_id, process_status
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        2, %s,
                        NOW(), NOW(), %s, %s, %s, 'ACTIVE'
                    )
                    ON CONFLICT (external_id) DO NOTHING
                    RETURNING id;
                """, (
                    new_id,
                    parent_id,
                    org_type_id,
                    code,
                    name,
                    fullname,
                    sort_order,
                    SYSTEM_USER_ID,
                    SYSTEM_USER_ID,
                    external_id
                ))

                row = cur.fetchone()
                if row:
                    inserted += 1
                else:
                    # 没有插入，说明 external_id 已存在，后续单独 UPDATE
                    updates.append({
                        'external_id': external_id,
                        'parent_id': parent_id,
                        'org_type_id': org_type_id,
                        'code': code,
                        'name': name,
                        'fullname': fullname,                        
                        'sort_order': sort_order,
                        'updated_by': SYSTEM_USER_ID,
                    })
            else:
                # 没有 external_id，直接插入（已在上面预查重复）
                cur.execute("""
                    INSERT INTO organizations (
                        id, parent_id, org_type_id, code, name, fullname,
                        level,sort_order,
                        created_at, updated_at, created_by, updated_by, external_id, process_status
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        2, %s
                        NOW(), NOW(), %s, %s, %s, 'ACTIVE'
                    );
                """, (
                    new_id,
                    parent_id,
                    org_type_id,
                    code,
                    name,
                    fullname,                    
                    sort_order,
                    SYSTEM_USER_ID,
                    SYSTEM_USER_ID,
                    external_id
                ))
                inserted += 1

    # 第二阶段：对所有已存在 external_id 的记录执行 UPDATE（逐条新事务，避免触发器/冲突）
    if updates:
        print(f"🔄 需要更新现有记录 {len(updates)} 条，逐条开启新事务处理...")

    failures = []
    for u in updates:
        try:
            with db_cursor() as update_cur:
                update_cur.execute("""
                    UPDATE organizations SET
                        parent_id = %s,
                        org_type_id = COALESCE(%s, org_type_id),
                        code = %s,
                        name = %s,
                        fullname = %s,
                        level = 2,
                        sort_order = %s,
                        updated_at = NOW(),
                        updated_by = %s,
                        process_status = 'ACTIVE'
                    WHERE external_id = %s;
                """, (
                    u['parent_id'],
                    u['org_type_id'],
                    u['code'],
                    u['name'],
                    u['fullname'],
                    u['sort_order'],
                    u['updated_by'],
                    u['external_id'],
                ))
            updated += 1
        except Exception as exc:  # 捕获失败，记录以便后续重试
            failures.append((u['external_id'], str(exc)))
            print(f"⚠️ 更新失败 external_id={u['external_id']}: {exc}")

    if failures:
        print("⚠️ 以下 external_id 更新失败，请手动处理或稍后重试：")
        for external_id, error in failures:
            print(f"   • {external_id}: {error}")

    print(f"✅ 导入完成：新增 {inserted} 条，更新 {updated} 条，跳过 {skipped} 条")


if __name__ == "__main__":
    import_organizations()
