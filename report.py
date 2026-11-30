"""Отчёт по журналу (F7): команда /report в чате."""

from collections import Counter

from journal import read_journal


def build_report():
    """Считает статистику по журналу и возвращает её текстом."""
    events = read_journal()

    # Для каждого обращения берём шаг «решение агента» — в нём есть категория и действие
    decisions = [e for e in events if e.get("action")]

    if not decisions:
        return "Отчёт: в журнале пока нет обращений."

    total = len(decisions)
    by_category = Counter(e["category"] for e in decisions)
    by_action = Counter(e["action"] for e in decisions)
    by_handoff = Counter(e["handoff_to"] for e in decisions if e["handoff_to"])

    lines = [f"Отчёт по журналу. Всего обращений: {total}", "", "По категориям:"]
    for category, count in by_category.most_common():  # от самых частых к редким
        lines.append(f"• {category}: {count}")

    lines += ["", "По действиям:"]
    for action, count in by_action.most_common():
        lines.append(f"• {action}: {count}")

    handed = sum(by_handoff.values())
    lines += ["", f"Передано человеку: {handed} из {total} ({handed * 100 // total}%)"]
    for to_whom, count in by_handoff.most_common():
        lines.append(f"• {to_whom}: {count}")

    return "\n".join(lines)
