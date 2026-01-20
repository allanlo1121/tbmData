import json
import uuid
from pathlib import Path
from db import db_cursor  # ✅ 你现有的数据库连接模块

# === 路径 ===
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "employees.json"

# === 辅助函数 ===
def get_org_id_by_external(cur, external_id):
    """通过 external_id 查 organizations.id"""
    if not external_id:
        return None
    cur.execute("SELECT id FROM organizations WHERE external_id = %s;", (external_id,))
    row = cur.fetchone()
    return row["id"] if row else None

def get_master_id(cur, definition_code: str, code_val: str | None = None, name_hint: str | None = None):
    """
    按 master_definitions.code + master_data.code 或 value 查找 ID。
    """
    if not (definition_code and (code_val or name_hint)):
        print(f"⚠️ 跳过空查找: {definition_code}, code_val={code_val}, name_hint={name_hint}")
        return None

    # 1️⃣ 先按 code 匹配
    if code_val:
        cur.execute("""
            SELECT md.id
            FROM master_data md
            JOIN master_definitions def ON md.definition_id = def.id
            WHERE def.code = %s AND md.code = %s
            LIMIT 1;
        """, (definition_code, code_val))
        row = cur.fetchone()
        if row:
            print(f"✅ 命中 {definition_code} by code={code_val} → {row['id']}")
            return row["id"]
        else:
            print(f"❌ 未找到 {definition_code} by code={code_val}")

    # 2️⃣ 再按 external_code 匹配
    if code_val:
        cur.execute("""
            SELECT md.id
            FROM master_data md
            JOIN master_definitions def ON md.definition_id = def.id
            WHERE def.code = %s AND md.external_code = %s
            LIMIT 1;
        """, (definition_code, code_val))
        row = cur.fetchone()
        if row:
            print(f"✅ 命中 {definition_code} by external_code={code_val} → {row['id']}")
            return row["id"]
        else:
            print(f"❌ 未找到 {definition_code} by external_code={code_val}")

    # 3️⃣ 最后按 value（名称）兜底
    if name_hint:
        cur.execute("""
            SELECT md.id
            FROM master_data md
            JOIN master_definitions def ON md.definition_id = def.id
            WHERE def.code = %s AND md.value = %s
            LIMIT 1;
        """, (definition_code, name_hint))
        row = cur.fetchone()
        if row:
            print(f"✅ 命中 {definition_code} by value={name_hint} → {row['id']}")
            return row["id"]
        else:
            print(f"❌ 未找到 {definition_code} by value={name_hint}")

    print(f"⚠️ 全部未命中: {definition_code}, code_val={code_val}, name_hint={name_hint}")
    return None



def insert_or_update_employee(cur, emp):
    """插入或更新员工，并打印新增/更新日志"""
    external_id = emp.get("emp_id")
    emp_code = emp.get("emp_code")
    emp_name = emp.get("emp_name")

    if not emp_code or not emp_name:
        print(f"⚠️ 跳过无效员工: {emp}")
        return

    # === 映射外键 ===
    sex_id = get_master_id(cur, "SEX", emp.get("emp_sex"), emp.get("emp_sex_transName"))
    type_id = get_master_id(cur, "EMPLOYEE_TYPE", emp.get("emp_type"), emp.get("emp_type_transName"))
    edu_id = get_master_id(cur, "EDU_LEVEL", emp.get("emp_education_level"), emp.get("emp_education_level_transName"))
    job_title_id = get_master_id(cur, "JOB_TITLE", emp.get("emp_bel_name"), emp.get("emp_bel_name_transName"))
    prof_title_id = get_master_id(cur, "PROF_TITLE", name_hint=emp.get("emp_positional_titles"))

    org_id = get_org_id_by_external(cur, emp.get("emp_bel_com"))
    dept_id = get_org_id_by_external(cur, emp.get("emp_bel_dept"))

    # === 判断是新增还是更新 ===
    cur.execute("SELECT 1 FROM employees WHERE emp_code = %s;", (emp_code,))
    exists = cur.fetchone() is not None

    # === 插入或更新 ===
    cur.execute("""
        INSERT INTO employees (
            external_id, emp_code, emp_name,
            emp_sex_id, emp_type_id,
            current_org_id, current_department_id,
            current_job_title_id, current_edu_level_id, current_prof_title_id,
            emp_idcard, emp_birthday, emp_tel, emp_mail, emp_major,
            full_org_path, is_active, business_state,
            created_by, updated_by
        )
        VALUES (
            %s, %s, %s,
            %s, %s,
            %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, TRUE, %s,
            '系统导入', '系统导入'
        )
        ON CONFLICT (emp_code) DO UPDATE
        SET emp_name = EXCLUDED.emp_name,
            emp_sex_id = EXCLUDED.emp_sex_id,
            emp_type_id = EXCLUDED.emp_type_id,
            current_org_id = EXCLUDED.current_org_id,
            current_department_id = EXCLUDED.current_department_id,
            current_job_title_id = EXCLUDED.current_job_title_id,
            current_edu_level_id = EXCLUDED.current_edu_level_id,
            current_prof_title_id = EXCLUDED.current_prof_title_id,
            emp_idcard = EXCLUDED.emp_idcard,
            emp_birthday = EXCLUDED.emp_birthday,
            emp_tel = EXCLUDED.emp_tel,
            emp_mail = EXCLUDED.emp_mail,
            emp_major = EXCLUDED.emp_major,
            full_org_path = EXCLUDED.full_org_path,
            business_state = EXCLUDED.business_state,
            updated_at = NOW();
    """, (
        external_id,
        emp_code,
        emp_name,
        sex_id,
        type_id,
        org_id,
        dept_id,
        job_title_id,
        edu_id,
        prof_title_id,
        emp.get("emp_idcard"),
        emp.get("emp_birthday"),
        emp.get("emp_tel"),
        emp.get("emp_mail"),
        emp.get("emp_major"),
        emp.get("emp_bel_dept_transName"),
        emp.get("business_state", "ACTIVE"),
    ))

    # === 日志输出 ===
    if exists:
        print(f"🔁 更新员工: {emp_name} ({emp_code})  [org={org_id}, dept={dept_id}]")
    else:
        print(f"🆕 新增员工: {emp_name} ({emp_code})  [org={org_id}, dept={dept_id}]")


def import_employees():
    """主流程"""
    with db_cursor() as cur:
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            employees = json.load(f)

        print(f"📦 共读取 {len(employees)} 条员工记录，准备导入 ...")

        count = 0
        for emp in employees:
            insert_or_update_employee(cur, emp)
            count += 1

        print(f"✅ 导入完成，共处理 {count} 条员工。")

if __name__ == "__main__":
    try:
        import_employees()
        print("🎉 员工导入成功。")
    except Exception as e:
        print(f"❌ 导入出错: {e}")
