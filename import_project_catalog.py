import json
import uuid
from pathlib import Path
from utils.db import db_cursor  # 数据库连接


SYSTEM_USER_ID = '6b7b6472-da9a-411d-94a0-27bd8fcd822e'

def get_master_data_id(cur, code):
    """通过 master_data.code 查 master_data.id"""
    if not code:
        return None
    cur.execute("SELECT id FROM master_data WHERE code = %s;", (code,))
    row = cur.fetchone()
    return row["id"] if row else None


def get_organization_id(cur, org_external_id):
    """通过 organizations.external_id 查 organizations.id"""
    if not org_external_id:
        return None
    cur.execute("SELECT id FROM organizations WHERE external_id = %s;", (org_external_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def get_employee_id(cur, external_id):
    if not external_id:
        return None
    cur.execute("SELECT id FROM employees WHERE external_source_id = %s;", (external_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def get_project_id(cur, project_external_source_id):
    """通过 external_source_id 查 project.id"""
    if not project_external_source_id:    
        return None
    cur.execute("SELECT id FROM projects WHERE external_source_id = %s;", (project_external_source_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def get_pc_std_id(cur, external_source_id):
    """通过 external_source_id 查 project_catalog_std.id"""
    if not external_source_id:    
        return None
    cur.execute("SELECT id FROM project_catalog_std WHERE external_source_id = %s;", (external_source_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def get_project_catalog_id(cur, external_source_id):
    """通过 external_source_id 查 project_catalog.id"""
    if not external_source_id:    
        return None
    cur.execute("SELECT id FROM project_catalogs WHERE external_source_id = %s;", (external_source_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def insert_leader_history(cur, project_id, employee_id, role_id):
    """
    插入领导任职记录（若 employee_id 为 None 则跳过）
    """
    if not project_id or not employee_id:
        return

    cur.execute("""
        INSERT INTO project_leader_history (
            project_id,
            employee_id,
            leader_role_id,
            valid_from
        )
        VALUES (%s, %s, %s, CURRENT_DATE);
    """, (project_id, employee_id, role_id))

def get_work_point_id(cur, external_source_id):
    """通过 project_work_points.external_source_id 查 id"""
    if not external_source_id:
        return None
    cur.execute(
        "SELECT id FROM project_work_points WHERE external_source_id = %s;",
        (external_source_id,)
    )
    row = cur.fetchone()
    return row["id"] if row else None


def import_project_catalog(update_existing=False, json_path=None):
    inserted, updated, skipped = 0, 0, 0
    updates = []

    # ----------- 修复路径问题 ----------
    json_file = Path(json_path)
    if not json_file.is_absolute():
        json_file = Path(__file__).resolve().parent / json_file

    with db_cursor() as cur:

        # ----------- 读取 JSON -------------
        with open(json_file, "r", encoding="utf-8") as f:
            project_catalogs = json.load(f)

        def get_std_id(item):
            try:
                return int(item.get("projectCatalogStdId") or 0)
            except:
                return 0

        project_catalogs = sorted(project_catalogs, key=get_std_id)

        print(f"📦 共读取 {len(project_catalogs)} 条，准备导入 project_catalogs ...")

        # ----------- 插入数据 -------------
        for item in project_catalogs:

            name = item.get("pcName")            
            engineering_qty = item.get("engineeringQty")

            project_catalog_std_id = get_pc_std_id(cur, item.get("projectCatalogStdId"))
            parent_id= get_project_catalog_id(cur, item.get("parentProjectCatalog"))

            work_points_external_id = item.get("workPointsId")
            project_work_point_id = get_work_point_id(cur, work_points_external_id)            

            project_id = get_project_id(cur, item.get("projectId"))

            external_source_id = item.get("projectCatalogId")

            if not name:
                skipped += 1
                continue

            new_id = str(uuid.uuid4())

            cur.execute("""
                INSERT INTO project_catalogs (
                    id, name, engineering_qty,project_work_point_id,
                    project_catalog_std_id,parent_id,project_id, external_source_id,
                    created_at, updated_at, created_by, updated_by
                )
                VALUES (%s,%s,%s,%s,
                        %s,%s,%s,%s,                       
                        NOW(), NOW(), %s, %s)
                ON CONFLICT (external_source_id) DO NOTHING
                RETURNING id;
            """, (
                new_id,
                name,
                engineering_qty,
                project_work_point_id,
                project_catalog_std_id,
                parent_id,
                project_id,
                external_source_id,
                SYSTEM_USER_ID,
                SYSTEM_USER_ID
            ))

            row = cur.fetchone()
            if row:
                inserted += 1

            if project_work_point_id:
                cur.execute("""
                    UPDATE project_catalogs
                    SET project_work_point_id = %s,
                        updated_at = NOW(),
                        updated_by = %s
                    WHERE external_source_id = %s;
                """, (
                    project_work_point_id,
                    SYSTEM_USER_ID,
                    external_source_id
                ))

        # ----------- 更新 parent_id -------------
        # print("🔧 准备更新 parent_id 字段 ...")

        # for item in project_catalogs:
        #     parent_code = item.get("parentProjectCatalogStd")
        #     external_source_id = item.get("projectCatalogStdId")

        #     if not parent_code:
        #         continue

        #     cur.execute("SELECT id FROM project_catalog_std WHERE code = %s;", (parent_code,))
        #     row = cur.fetchone()
        #     if not row:
        #         print(f"⚠️ 未找到 parent_code={parent_code}，跳过")
        #         continue

        #     parent_id = row["id"]

        #     cur.execute("""
        #         UPDATE project_catalog_std
        #         SET parent_id = %s, updated_at = NOW(), updated_by = %s
        #         WHERE external_source_id = %s;
        #     """, (parent_id, SYSTEM_USER_ID, external_source_id))

    print(f"✅ 导入完成：新增 {inserted} 条，跳过 {skipped} 条")



if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Import project catalog items")

    # parser.add_argument(
    #     "--name",
    #     "-n",
    #     required=True,
    #     help="master_definitions.name，例如：物资分类、合同信息"
    # )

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
   
    JSON_PATH = Path(args.file)

    import_project_catalog(
        update_existing=args.update,        
        json_path=args.file        # ←★ 必须传入！
    )
