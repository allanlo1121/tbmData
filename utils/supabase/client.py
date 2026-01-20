# utils/supabase/client.py
import os
from supabase import create_client, Client
from dotenv import load_dotenv

# 自动加载 .env
load_dotenv()

def get_supabase() -> Client:
    """
    返回 Supabase 管理端 Client。
    ⚠️ 安全检测：
    - 必须使用 service_role key。
    - 如果检测到是 anon key，将直接抛出异常。
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_SERVICE_KEY")

    if not url or not key:
        raise ValueError("❌ 缺少环境变量 SUPABASE_URL / SUPABASE_KEY 或 SUPABASE_SERVICE_KEY")

    # --- 安全检测 ---
    # Supabase 的 anon key 通常以 "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" 开头，
    # 而 service_role key 以相同前缀但结尾含有 "service_role"
    # 所以我们通过关键字段识别
    if "anon" in key or "public" in key:
        raise PermissionError("🚫 检测到使用的是 anon key（匿名密钥），请改用 service_role key 运行此脚本。")

    # --- 创建 client ---
    client = create_client(url, key)
    print("✅ Supabase 管理端连接已建立。")
    return client
