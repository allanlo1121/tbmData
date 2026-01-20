import json
import sys
from pathlib import Path

# ✅ 自动将项目根目录加入 Python 模块搜索路径
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from utils.db import db_cursor
from utils.supabase.client import get_supabase  # ✅ 使用安全封装的 Supabase 客户端

# === 初始化 ===
supabase = get_supabase()
DEFAULT_PASSWORD = "123456"
AUTH="6b7b6472-da9a-411d-94a0-27bd8fcd822e"

# === 辅助函数 ===
def get_org_id_by_external(cur, external_id):
    """通过 external_id 查 organizations.id"""
    if not external_id:
        return None
    cur.execute("SELECT id FROM organizations WHERE external_id = %s;", (external_id,))
    row = cur.fetchone()
    return row["id"] if row else None


def get_master_id(cur, definition_code: str, code_val: str | None = None, name_hint: str | None = None):
    """按 master_definitions.code + master_data.code 或 value 查找 ID"""
    if not (definition_code and (code_val or name_hint)):
        return None

    # 按 code 匹配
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
            return row["id"]

    # 按名称匹配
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
            return row["id"]

    return None

def find_user_by_email(email: str):
    """分页查找用户（兼容 supabase-py >= 2.0 的返回结构）"""
    page = 1
    max_pages = 20  # 最多翻 20 页，防止死循环

    while page <= max_pages:
        try:
            response = supabase.auth.admin.list_users(page=page, per_page=50)

            # 统一提取 users 列表
            users = []
            if isinstance(response, list):
                users = response
            elif hasattr(response, "data"):
                data = response.data
                if isinstance(data, dict):
                    users = data.get("users", [])
                elif isinstance(data, list):
                    users = data
            elif hasattr(response, "users"):
                users = response.users

            # ✅ 分页日志
            print(f"🔍 正在检查第 {page} 页用户，共 {len(users)} 条")

            if not users:
                break

            for user in users:
                u_email = getattr(user, "email", None)
                if u_email and u_email.lower() == email.lower():
                    user_id = getattr(user, "id", None)
                    print(f"✅ 找到用户 {email}: {user_id}")
                    return user

            page += 1

        except Exception as e:
            print(f"⚠️ 分页查询用户失败 (page={page}): {e}")
            break

    print(f"❌ 未找到用户 {email}")
    return None


# === Step 1️⃣: 确保 Auth 用户存在 ===
def ensure_supabase_user(email: str):
    """确保 Supabase Auth 用户存在，不存在则创建"""
    try:
        user = find_user_by_email(email)
        if user:
            user_id = getattr(user, "id", None)
            print(f"✅ 用户已存在: {email} ({user_id})")
            return user_id

        # 创建新用户
        res = supabase.auth.admin.create_user({
            "email": email,
            "password": DEFAULT_PASSWORD,
            "email_confirm": True,
        })
        user_id = getattr(res.user, "id", None)
        print(f"🆕 创建新用户: {email} ({user_id})")
        return user_id

    except Exception as e:
        print(f"❌ 创建或查询用户失败 {email}: {e}")
        return None



# === Step 2️⃣: 插入/更新员工档案 ===
def insert_employee(cur, emp, user_id):
    """插入或更新 employees 表"""
    sex_id = get_master_id(cur, "SEX", emp.get("emp_sex"), emp.get("emp_sex_transName"))
    type_id = get_master_id(cur, "EMPLOYEE_TYPE", emp.get("emp_type"), emp.get("emp_type_transName"))
    edu_id = get_master_id(cur, "EDU_LEVEL", emp.get("emp_education_level"), emp.get("emp_education_level_transName"))
    prof_title_id = get_master_id(cur, "PROF_TITLE", name_hint=emp.get("emp_positional_titles"))

    org_id = get_org_id_by_external(cur, emp.get("emp_bel_com"))
    dept_id = get_org_id_by_external(cur, emp.get("emp_bel_dept"))

    cur.execute("""
        INSERT INTO employees (
            id, external_id, emp_code, emp_name,
            emp_sex_id, emp_type_id,
            current_org_id, current_department_id,
            current_edu_level_id, current_prof_title_id,
            emp_idcard, emp_birthday, emp_tel, emp_mail,
            full_org_path, business_state, is_active,
            created_by, updated_by
        )
        VALUES (
            %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
            %s,%s,%s,%s,%s,%s,TRUE,%s,%s
        )
        ON CONFLICT (emp_code) DO UPDATE
        SET emp_name = EXCLUDED.emp_name,
            emp_sex_id = EXCLUDED.emp_sex_id,
            emp_type_id = EXCLUDED.emp_type_id,
            current_org_id = EXCLUDED.current_org_id,
            current_department_id = EXCLUDED.current_department_id,
            current_edu_level_id = EXCLUDED.current_edu_level_id,
            current_prof_title_id = EXCLUDED.current_prof_title_id,
            emp_mail = EXCLUDED.emp_mail,
            updated_by = EXCLUDED.updated_by,
            updated_at = NOW();
    """, (
        user_id,                           # id
        emp.get("emp_id"),                 # external_id
        emp.get("emp_code"),               # emp_code
        emp.get("emp_name"),               # emp_name
        sex_id,                            # emp_sex_id
        type_id,                           # emp_type_id
        org_id,                            # current_org_id
        dept_id,                           # current_department_id
        edu_id,                            # current_edu_level_id
        prof_title_id,                     # current_prof_title_id
        emp.get("emp_idcard"),             # emp_idcard
        emp.get("emp_birthday"),           # emp_birthday
        emp.get("emp_tel"),                # emp_tel
        emp.get("emp_mail"),               # emp_mail
        emp.get("emp_bel_dept_transName"), # full_org_path
        emp.get("business_state", "ACTIVE"), # business_state
        AUTH,                              # created_by
        AUTH                               # updated_by
    ))


    print(f"👤 员工档案同步: {emp['emp_name']} ({emp['emp_code']})")


# === Step 3️⃣: 插入岗位 ===
def insert_employee_position(cur, user_id, emp):
    """插入主岗位记录"""
    job_title_id = get_master_id(cur, "JOB_TITLE", emp.get("emp_bel_name"), emp.get("emp_bel_name_transName"))
    dept_id = get_org_id_by_external(cur, emp.get("emp_bel_dept"))
    if not job_title_id or not dept_id:
        print(f"⚠️ 跳过岗位导入（缺岗位或部门）: {emp['emp_name']}")
        return

    cur.execute("""
        INSERT INTO employee_positions (
            employee_id, job_title_id, department_id,
            is_primary, valid_from, created_by
        )
        VALUES (%s,%s,%s,TRUE,NOW(),%s)
        ON CONFLICT DO NOTHING;
    """, (user_id, job_title_id, dept_id, AUTH))

    print(f"🏷️ 岗位绑定: {emp['emp_name']} → {emp.get('emp_bel_name_transName') or '未命名岗位'}")


# === 主流程 ===
def import_from_file(file_path: Path):
    """从指定 JSON 文件导入员工数据"""
    if not file_path.exists():
        print(f"❌ 文件不存在: {file_path}")
        return

    with open(file_path, "r", encoding="utf-8") as f:
        employees = json.load(f)

    print(f"\n📦 从 {file_path.name} 读取 {len(employees)} 条员工记录，开始导入 ...\n")

    with db_cursor() as cur:
        for emp in employees:
            email = emp.get("emp_mail")
            if not email:
                # 🔧 自动生成邮箱（用 emp_code 补充）
                email = f"{emp.get('emp_code')}@crecg.com"
                print(f"📧 自动生成邮箱: {email}")

            if not email:
                print(f"⚠️ 跳过（无邮箱且无法生成）: {emp.get('emp_name')}")
                continue

            # Step 1️⃣ Supabase Auth
            user_id = ensure_supabase_user(email)
            if not user_id:
                continue

            # Step 2️⃣ 员工档案
            insert_employee(cur, emp, user_id)

            # Step 3️⃣ 岗位
            insert_employee_position(cur, user_id, emp)

    print(f"\n🎉 导入任务完成（{file_path.name}）！\n")


if __name__ == "__main__":
    # === 解析命令行参数 ===
    if len(sys.argv) > 1:
        file_path = Path(sys.argv[1])
    else:
        # 默认使用 master_data/employees.json
        file_path = Path(__file__).resolve().parent.parent / "master_data" / "employees.json"

    import_from_file(file_path)
