from pathlib import Path
from app.database import get_db

db_path = Path("data/empire.db")
print(f"DB File Size: {round(db_path.stat().st_size / 1024, 2)} KB")

with get_db() as conn:
    row = conn.execute(
        "SELECT task_id, topic, format_blueprint, narrative_framework, visual_theme, duration_sec, visual_prompts FROM pipeline_tasks WHERE task_id = ?",
        ("task_1795286338_06",)
    ).fetchone()
    if row:
        d = dict(row)
        vp = d.pop("visual_prompts", "")
        print("DB Record:", d)
        print("Has Base64 in visual_prompts:", "data:image" in vp)
        print("Visual prompts length:", len(vp), "chars")
    else:
        print("Row not found!")
