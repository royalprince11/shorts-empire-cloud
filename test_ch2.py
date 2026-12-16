from app.core.research_engine import ResearchEngine
from app.database import get_db

with get_db() as conn:
    row = conn.execute("SELECT * FROM channels WHERE channel_id = ?", ("channel_02",)).fetchone()
    ch = dict(row)

res = ResearchEngine.research_topic(
    ch,
    topic_suggestion="Autonomous Edge AI Chips Running Locally",
    narrative_framework="MYTH_DEMOLITION"
)
print("Topic:", res["topic"])
print("Framework:", res["narrative_framework"])
print("LLM Source:", res["llm_source"])
print("Beats:")
for k, v in res["hinglish_script"].items():
    print(f"  {k} ({len(v.split())} words): {v}")
total_words = sum(len(v.split()) for v in res["hinglish_script"].values())
print("Total Words:", total_words)
