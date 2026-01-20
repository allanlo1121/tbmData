import json
import uuid
from pathlib import Path
from utils.db import db_cursor  # 数据库连接


SYSTEM_USER_ID = '6b7b6472-da9a-411d-94a0-27bd8fcd822e'



def get_master_data_id(cur, code):
    print(f"🔍 查找主数据分类 ID: code={code}")
    if not code:
        return None
    cur.execute("SELECT id FROM master_definitions WHERE code = %s;", (code,))
    row = cur.fetchone()
    return row["id"] if row else None


def import_projects(update_existing=False, json_path=None):
    """
    导入 projects：
    - update_existing=False：只插入，不更新
    - update_existing=True：插入 + 更新已存在的数据
    """
    inserted, updated, skipped = 0, 0, 0
    updates = []

    with db_cursor() as cur:
        # md_id = get_master_data_id(cur, md_name)

        if not md_id:
            print(f"❌ 错误：未找到主数据分类 '{code}'")
            print("💡 提示：请先在 master_data 创建该数据，或检查名称是否一致")
            import sys
            sys.exit(1)

        # 读取 JSON 文件
        with open(json_path, "r", encoding="utf-8") as f:
            projects = json.load(f)

        print(f"📦 共读取 {len(projects)} 条，准备导入 projects ...")

        for item in projects:
        
        # 基本信息  
            name = item.get("projectName")
            fullname = item.get("projectFullname")
            code = item.get("projectCode") or str(uuid.uuid4())  # ⚠️ 避免 冲突 以及 NOT NULL 错误
            project_overview= item.get("projectOverview"),
            project_key_points= item.get("projectKeyPoints"),
            project_scope= item.get("projectScale"), 

        # 位置信息
            country_code= item.get("projectCountry"),
            region_code= item.get("projectRegion"),    
            province_code= item.get("projectProvince"),
            city_code= item.get("projectCity"),
            district_code= item.get("projectCounty"),
            address= item.get("projectAddress"),
            longitude= item.get("projectLong"),
            latitude= item.get("projectLat"),

        # 进度信息时间
            plan_start_date   = item.get("planStartDate"),
            actual_start_date = item.get("actualStartDate"),
            plan_end_date     = item.get("planEndDate"),
            actual_end_date   = item.get("actualEndDate"),
            commsissioning_date= item.get("ownerOpenDate"),

        # 工程管理信息
            project_management_mode_code = item.get("projectManageModel")            
            project_risk_level_code=item.get("riskLevel") or item.get("remark"),
            project_type_code = item.get("projectType"),
            project_status_code= item.get("projectState"),
            project_attention_level_code= item.get("projectFollowType"),
            project_control_level_code  = item.get("projectManageLevel"),
            progress_status_code= item.get("projectSupState"),

            organization_id= item.get("orgId"),
            


        # 合同信息
            contract_name= item.get("contractName"),
            contract_number = item.get("contractNo"),
            contract_amount=item.get("contractAmount"),
            bid_award_date= item.get("bidDate"),
            contract_sign_date =item.get("signDate"), 
            contract_start_date= item.get("contractStartDate"),
            contract_end_date= item.get("contractEndDate"),
            contract_period_months= item.get("contractPeriod"),
            
            
            external_global_id = item.get("ctcemti_bltjzz_serial_id")
            external_source_id = item.get("projectId")

        # 单位信息
            owner_unit_name= item.get("propMctName"),
            design_unit_name= item.get("designName"),            
            supervisor_unit_name= item.get("superviseName"),

        # 子工程信息
            sub_project_type_code = item.get("sonProjectType"),
            subproject_attention_level_code = item.get("sonProjectFollowType"),

            if not name:
                skipped += 1
                continue

            
            new_id = str(uuid.uuid4())

            # ----------------------
            #   INSERT 逻辑
            # ----------------------
            cur.execute("""
                INSERT INTO projects (
                    id,definition_id,code, name, external_global_id,
                    created_at, updated_at, created_by, updated_by
                )
                VALUES (%s,%s,%s, %s, %s,
                        NOW(), NOW(), %s, %s)
                ON CONFLICT (external_global_id) DO NOTHING
                RETURNING id;
            """, (
                new_id,
                md_id,                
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
                        UPDATE projects SET                        
                            name = %s,
                            code = %s,
                            updated_at = NOW(),
                            updated_by = %s
                        WHERE external_global_id = %s;
                    """, (
                        u["name"],
                        u["code"],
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

    parser.add_argument(
        "--name",
        "-n",
        required=True,
        help="master_definitions.name，例如：物资分类、合同信息"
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

    import_projects(
        update_existing=args.update,
        md_name=args.name,         # ←★ 必须传入！
        json_path=args.file        # ←★ 必须传入！
    )
