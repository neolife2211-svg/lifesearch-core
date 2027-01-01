"""No cloud, keys or optional dependencies."""

from lifesearch import Memory

with Memory() as memory:
    memory.add("Keys in garage", event_at="2026-01-10", source="diary")
    memory.add("Keys in safe", event_at="2026-01-15", source="note")
    memory.add("I gave keys to my father", event_at="2026-01-20", source="handover")
    memory.add(
        "Keys in garage",
        event_at="2026-01-10",
        uploaded_at="2026-01-25",
        source="photo",
    )
    for day in ("2026-01-15", "2026-01-25"):
        answer = memory.ask("Where are my keys?", at=day)
        print(
            day,
            answer["status"],
            answer["value"],
            [s["source"] for s in answer["evidence"]],
        )
    assert memory.ask("Где мои ключи?")["value"] == "with my father"
