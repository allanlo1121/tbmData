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


def import_projects(update_existing=False, json_path=None):
    inserted, updated, skipped = 0, 0, 0
    updates = []

    with db_cursor() as cur:
        # 读取 JSON 文件
        with open(json_path, "r", encoding="utf-8") as f:
            projects = json.load(f)

        print(f"📦 共读取 {len(projects)} 条，准备导入 projects ...")

        for item in projects:

            # -----------------------
            # 读取字段（修正 tuple BUG）
            # -----------------------
            name = item.get("project_name")
            fullname = item.get("project_fullname")
            code = item.get("project_code") or str(uuid.uuid4())

            project_overview = item.get("project_overview")
            project_key_points = item.get("project_key_points")
            project_scope = item.get("project_scale")

            # 项目位置
            country_id = get_master_data_id(cur, item.get("project_country"))
            region_id = get_master_data_id(cur, item.get("project_region"))
            province_id = get_master_data_id(cur, item.get("project_province"))
            city_id = get_master_data_id(cur, item.get("project_city"))
            district_id = get_master_data_id(cur, item.get("project_county"))

            address = item.get("project_address")
            longitude = item.get("project_long")
            latitude = item.get("project_lat")

            # 项目进度
            actual_start_date = item.get("actual_start_date")
            actual_end_date = item.get("actual_end_date")
            commsissioning_date = item.get("owner_open_date")

            # 管理类 master_data
            project_management_mode_id = get_master_data_id(cur, item.get("project_manage_model"))
            project_risk_level_id = get_master_data_id(cur, item.get("risk_level") or item.get("remark"))
            project_type_id = get_master_data_id(cur, item.get("project_type"))
            project_status_id = get_master_data_id(cur, item.get("project_state"))
            project_attention_level_id = get_master_data_id(cur, item.get("project_follow_type"))
            project_control_level_id = get_master_data_id(cur, item.get("project_manage_level"))
            progress_status_id = get_master_data_id(cur, item.get("project_sup_state"))

            # 内部项目部
            org_external_id = item.get("org_id")
            organization_id = get_organization_id(cur, org_external_id)

            # 子工程
            sub_project_type_id = get_master_data_id(cur, item.get("son_project_type"))
            subproject_attention_level_id = get_master_data_id(cur, item.get("son_project_follow_type"))

            # 人员信息
            admin_user_external_id = item.get("manager_user_id")
            party_user_external_id = item.get("secretary_user_id")
            tech_user_external_id = item.get("technology_responsible_user_id")
            safety_user_external_id = item.get("safety_responsible_user_id")

            # 外部标识
            external_global_id = item.get("ctcemti_bltjzz_serial_id")
            external_source_id = item.get("project_id")

            if not name:
                skipped += 1
                continue

            new_id = str(uuid.uuid4())

            # ----------------------
            # INSERT projects
            # ----------------------
            cur.execute("""
                INSERT INTO projects (
                    id,name,fullname,code,project_overview,project_key_points,project_scope,
                    country_id,region_id,province_id,city_id,district_id,address,longitude,latitude,
                    actual_start_date,actual_end_date,commsissioning_date,organization_id,
                    project_management_mode_id,project_risk_level_id,project_type_id,project_status_id,
                    project_attention_level_id,project_control_level_id,progress_status_id,
                    sub_project_type_id,subproject_attention_level_id,                    
                    external_global_id,external_source_id,
                    created_at, updated_at, created_by, updated_by
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,
                        %s,%s,%s,%s,
                        %s,%s,%s,
                        %s,%s,
                        %s,%s,
                        NOW(), NOW(), %s, %s)
                ON CONFLICT (external_global_id) DO NOTHING
                RETURNING id;
            """, (

                new_id,
                name,
                fullname,
                code,
                project_overview,
                project_key_points,
                project_scope,

                country_id,
                region_id,
                province_id,
                city_id,
                district_id,
                address,
                longitude,
                latitude,

                actual_start_date,
                actual_end_date,
                commsissioning_date,
                organization_id,

                project_management_mode_id,
                project_risk_level_id,
                project_type_id,
                project_status_id,
                project_attention_level_id,
                project_control_level_id,
                progress_status_id,

                sub_project_type_id,
                subproject_attention_level_id,

                external_global_id,
                external_source_id,

                SYSTEM_USER_ID,
                SYSTEM_USER_ID
            ))

            row = cur.fetchone()

            if row:                
                inserted += 1
                project_id = row["id"]

                leaders = [
                    (admin_user_external_id, '11190001'),  # 项目经理
                    (party_user_external_id, '11190002'),  # 党支部书记
                    (tech_user_external_id, '11190003'),  # 技术负责人
                    (safety_user_external_id, '11190004'),  # 安全负责人
                ]
                for user_external_id, role_code in leaders:
                    employee_id = get_employee_id(cur, user_external_id)
                    role_id = get_master_data_id(cur, role_code)
                    if employee_id and role_id:
                        insert_leader_history(cur, project_id, employee_id, role_id)
            else:
                updates.append({
                    "external_global_id": external_global_id,
                    "name": name
                })


        # ----------------------
        # UPDATE
        # ----------------------
        if update_existing:
            print(f"🔧 开启更新模式：准备更新 {len(updates)} 条数据...")

            for u in updates:
                with db_cursor() as ucur:
                    ucur.execute("""
                        UPDATE projects SET                        
                            name = %s,
                            updated_at = NOW(),
                            updated_by = %s
                        WHERE external_global_id = %s;
                    """, (
                        u["name"],
                        SYSTEM_USER_ID,
                        u["external_global_id"]
                    ))
                updated += 1

        else:
            print(f"⏭️ 未开启更新模式，跳过 {len(updates)} 条已存在的数据")


    print(f"✅ 导入完成：新增 {inserted} 条，更新 {updated} 条，跳过 {skipped} 条")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Import projects items")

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

    import_projects(
        update_existing=args.update,        
        json_path=args.file        # ←★ 必须传入！
    )
