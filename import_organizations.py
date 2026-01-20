import json
from pathlib import Path

# === 📁 JSON 文件路径 ===
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "all_org.json"

def preview_organizations():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        orgs = json.load(f)

    print(f"📦 共读取 {len(orgs)} 条机构数据")

    # 按 org_full_id 层级排序（父级在前）
    orgs.sort(key=lambda x: x["org_full_id"].count("/"))

    # 取第一条（最顶层或最低层，看数据）
    sample = orgs[0]

    print("\n=== 🧭 示例记录 ===")
    for k, v in sample.items():
        print(f"{k:<25}: {v}")

    print("\n=== 📊 层级信息 ===")
    print(f"org_name      → {sample.get('org_name')}")
    print(f"org_full_path → {sample.get('org_full_path')}")
    print(f"org_full_id   → {sample.get('org_full_id')}")
    print(f"层级深度      → {sample.get('org_full_id').count('/') + 1}")

if __name__ == "__main__":
    preview_organizations()
