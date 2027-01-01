"""Synthetic fixture for an in-memory tour."""

from . import Memory


def seed(db: Memory, locale: str = "en") -> None:
    lang = locale == "ru"
    facts = [
        ("10", "garage", "Keys are in the garage", "Ключи в гараже", "notebook.md"),
        ("15", "safe", "Keys are in the safe", "Ключи в сейфе", "desk.txt"),
        (
            "20",
            "father",
            "I gave the keys to my father",
            "Передал ключи отцу",
            "family.txt",
        ),
        ("10", "photo", "Keys are in the garage", "Ключи в гараже", "photo.jpg · OCR"),
    ]
    for day, kind, en, ru, source in facts:
        db.add(
            ru if lang else en,
            event_at="2026-01-" + day,
            uploaded_at="2026-01-" + ("25" if kind == "photo" else day),
            source=source,
        )
    db.add(
        "Паспорт в синей папке" if lang else "Passport is in the blue folder",
        event_at="2026-01-19",
        source="travel.md",
        uploaded_at="2026-01-19",
    )
