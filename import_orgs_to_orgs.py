# import_cy_orgs_to_organizations_v3.py
import json
import re
import uuid
from pathlib import Path
from utils.db import db_cursor  # 你已有的统一连接模块

# === 路径 & 顶层机构 ===
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "master_data" / "all_org.json"
TOP_ORG_NAME = "中铁二局城通公司"
AUTH = "6b7b6472-da9a-411d-94a0-27bd8fcd822e"

# 允许的 external_id（org_id）格式：形如 20240408112319787-C3DB-CEFDC2DC5
EXTERNAL_ID_RE = re.compile(r'^[0-9A-Za-z-]+$')

def norm_external_id(val: str | None) -> str | None:
    if not val:
        return None
    s = str(val).strip()
    return s if EXTERNAL_ID_RE.match(s) else None

def get_top_org_id(cur):
    cur.execute("SELECT id FROM organizations WHERE name = %s;", (TOP_ORG_NAME,))
    row = cur.fetchone()
    if not row:
        raise RuntimeError(f"未找到顶层机构 {TOP_ORG_NAME}，请先插入。")
    return row["id"]

def select_by_external_id(cur, external_id: str):
    cur.execute("SELECT id, parent_ids FROM organizations WHERE external_id = %s;", (external_id,))
    return cur.fetchone()

def select_by_name_parent(cur, name: str, parent_id: str | None):
    cur.execute("""
        SELECT id, parent_ids FROM organizations
        WHERE name = %s AND parent_id IS NOT DISTINCT FROM %s;
    """, (name, parent_id))
    return cur.fetchone()

def insert_node(cur, *, name, parent_id, parent_ids, level, display_path,
                external_id=None, code=None) -> str:
    new_id = str(uuid.uuid4())
    # 有 external_id：用冲突更新保持幂等；无 external_id：先查过 name+parent 再插（外面已做）
    if external_id:
        cur.execute("""
            INSERT INTO organizations (
                id, parent_id, name, level, is_leaf, parent_ids, display_path,
                external_id, code, created_at, updated_at, created_by, updated_by
            )
            VALUES (%s, %s, %s, %s, TRUE, %s::uuid[], %s, %s, %s, NOW(), NOW(), %s, %s)
            ON CONFLICT (external_id) DO UPDATE
            SET parent_id = EXCLUDED.parent_id,
                name      = EXCLUDED.name,
                code      = COALESCE(EXCLUDED.code, organizations.code),
                updated_at= NOW();
        """, (new_id, parent_id, name, level, parent_ids, display_path, external_id, code, AUTH, AUTH))
        # 取最终ID（可能是既有的）
        row = select_by_external_id(cur, external_id)
        return row["id"]
    else:
        cur.execute("""
            INSERT INTO organizations (
                id, parent_id, name, level, is_leaf, parent_ids, display_path,
                external_id, code, created_at, updated_at, created_by, updated_by
            )
            VALUES (%s, %s, %s, %s, TRUE, %s::uuid[], %s, NULL, %s, NOW(), NOW(), %s, %s);
        """, (new_id, parent_id, name, level, parent_ids, display_path, code, AUTH, AUTH))
        return new_id

def ensure_parent_not_leaf(cur, parent_id: str):
    if not parent_id:
        return
    cur.execute("UPDATE organizations SET is_leaf = FALSE WHERE id = %s AND is_leaf = TRUE;", (parent_id,))

def import_hierarchy():
    with db_cursor() as cur:
        top_id = get_top_org_id(cur)

        # 读取 & 预处理
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)

        items = [d for d in raw if d.get("org_full_path")]
        # 统一去除首尾斜杠，计算深度
        for d in items:
            d["__path"] = d["org_full_path"].strip("/")
            d["__parts"] = [p.strip() for p in d["__path"].split("/") if p.strip()]
            d["__depth"] = len(d["__parts"])
            d["__ext"]   = norm_external_id(d.get("org_id"))
            d["__code"]  = (d.get("org_code") or None)

        # ===== 关键：按 org_full_path 深度升序排序 =====
        items.sort(key=lambda x: x["__depth"])

        print(f"📦 共读取 {len(items)} 条机构，已按层级排序。")

        # 便捷索引：完整路径 -> 该条目的 org_id / org_code（若存在）
        path_meta = {d["__path"]: {"ext": d["__ext"], "code": d["__code"]} for d in items}

        # 缓存：路径 -> {id, parent_ids}
        cache: dict[str, dict] = {"": {"id": top_id, "parent_ids": []}}

        inserted = 0

        def ensure_path(path: str):
            """
            确保某个完整路径的节点存在。返回 {id, parent_ids}。
            会逐级确保父级存在；存在则复用，不存在则插入。
            """
            if path in cache:
                return cache[path]

            parts = [p for p in path.split("/") if p]
            parent_path = "/".join(parts[:-1])
            name = parts[-1]

            # 先确保父级
            parent_obj = ensure_path(parent_path) if parent_path else cache[""]
            parent_id = parent_obj["id"]
            parent_ids = parent_obj["parent_ids"] + [parent_id]

            # 该路径的外部ID/编码（若 JSON 提供）
            ext = path_meta.get(path, {}).get("ext")
            code = path_meta.get(path, {}).get("code")

            # 已存在则复用（先 external_id，再 name+parent）
            row = None
            if ext:
                row = select_by_external_id(cur, ext)
            if not row:
                row = select_by_name_parent(cur, name, parent_id)

            if row:
                org_id = row["id"]
                # 同步 parent_ids（若需要可在此处校正）
                cache[path] = {"id": org_id, "parent_ids": parent_ids}
            else:
                # 插入
                org_id = insert_node(
                    cur,
                    name=name,
                    parent_id=parent_id,
                    parent_ids=parent_ids,
                    level=len(parts) + 1,  # 顶层公司是 level=1，所以 +1
                    display_path=f"{TOP_ORG_NAME}/{path}",
                    external_id=ext,
                    code=code,
                )
                # 父级不再是叶子
                ensure_parent_not_leaf(cur, parent_id)
                cache[path] = {"id": org_id, "parent_ids": parent_ids}
            return cache[path]

        # 主循环：按排序后的记录，从上到下逐条 ensure（父级会被先保证）
        for d in items:
            ensure_path(d["__path"])
            inserted += 1

        print(f"✅ 导入完成，共处理 {inserted} 条机构记录。")

if __name__ == "__main__":
    try:
        import_hierarchy()
        print("🎉 层级导入成功。")
    except Exception as e:
        print(f"❌ 导入出错: {e}")
