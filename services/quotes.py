"""Curated motivational quotes for Data Science & coding consistency."""

from __future__ import annotations

from datetime import date

MOTIVATIONAL_QUOTES: list[tuple[str, str]] = [
    (
        "With great data comes great responsibility — master the fundamentals one day at a time.",
        "Spider-OS Mindset",
    ),
    (
        "Anyone can wear the mask. Consistency in small daily commits is what turns a beginner into an engineer.",
        "Spider-Verse Principle",
    ),
    (
        "When you don't know if you're ready, remember: every leap of faith starts with trusting the hours you put in.",
        "Into the Spider-Verse Inspired",
    ),
    (
        "You do not rise to the level of your goals. You fall to the level of your systems.",
        "James Clear",
    ),
    (
        "Success is the product of daily habits—not once-in-a-lifetime transformations.",
        "James Clear",
    ),
    (
        "I fear not the person who has practiced 10,000 algorithms once, but the one who has practiced one pattern 10,000 times.",
        "Bruce Lee (Adapted for Coding)",
    ),
    (
        "First, solve the problem. Then, write the code.",
        "John Johnson",
    ),
    (
        "Amateurs sit and wait for inspiration; the rest of us just get up and open our IDE.",
        "Stephen King (Adapted)",
    ),
    (
        "Struggling with a bug or a hard concept isn't failing—it's your brain building new neural connections.",
        "Carol Dweck (Growth Mindset)",
    ),
    (
        "An investment in knowledge pays the best interest.",
        "Benjamin Franklin",
    ),
    (
        "Simplicity is prerequisite for reliability.",
        "Edsger W. Dijkstra",
    ),
    (
        "The expert in anything was once a beginner who refused to quit.",
        "Helen Hayes",
    ),
    (
        "Small progress every single day compounds into results that look impossible from the outside.",
        "DS Learning OS",
    ),
    (
        "Don't compare your Chapter 1 to someone else's Chapter 20. Focus on solving today's next problem.",
        "takeUforward Grind Mindset",
    ),
    (
        "Data tells stories only to those who ask sharp questions and clean the noise patiently.",
        "Data Science Craft",
    ),
]


def get_daily_quote(today: date | None = None, offset: int = 0) -> dict[str, str]:
    """Return a deterministic daily motivational quote, shifted by any user refresh offset."""
    current_day = today or date.today()
    idx = (current_day.toordinal() + int(offset)) % len(MOTIVATIONAL_QUOTES)
    quote_text, author = MOTIVATIONAL_QUOTES[idx]
    return {"quote": quote_text, "author": author}
