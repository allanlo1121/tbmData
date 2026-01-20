from supabase import create_client
import os

# === Supabase 配置 ===
SUPABASE_URL = "http://10.5.78.23:8000"
SUPABASE_SERVICE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIiwiaXNzIjoic3VwYWJhc2UiLCJpYXQiOjE3NDUwNzg0MDAsImV4cCI6MTkwMjg0NDgwMH0.7gb1UrcBXzEidOKPhBviZVErQ6KW4rb2CGO-INiHHRA"

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

print("✅ Supabase 管理端连接已建立。")

# === 尝试创建用户 ===
try:
    response = supabase.auth.admin.create_user(
        {
            "email": "user@email.com",
            "password": "password123",
            "email_confirm": True,
            "user_metadata": {"name": "Yoda"},
        }
    )

    # 打印结果
    print("🧾 create_user() 返回：")
    print(response)
    print("Status:", response.response.status_code)

except Exception as e:
    print(f"❌ 创建用户出错: {e}")
