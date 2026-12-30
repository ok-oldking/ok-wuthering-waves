import re


_OPTIONAL = re.compile(r'可[选選]|\boptional\b', re.IGNORECASE)
_DISTANCE = re.compile(r'(\d+)\s*(?:米|m)\b', re.IGNORECASE)


def parse_quest_hud(boxes):
    """Read the first required objective and its distance, ignoring optional rows."""
    rows = []
    for box in sorted(boxes or [], key=lambda b: b.y):
        if not box.name or not box.name.strip():
            continue
        # The distance column often starts a few pixels above its label.
        if not rows or box.y - rows[-1][0].y > rows[-1][0].height * 0.5:
            rows.append([])
        rows[-1].append(box)

    labels = []
    for row in rows:
        parts = [b.name.strip() for b in sorted(row, key=lambda b: b.x)]
        line = ' '.join(parts)
        if _OPTIONAL.search(line):
            continue
        match = _DISTANCE.search(line)
        if not match:
            labels.extend(parts)
            continue
        label = line[:match.start()].strip(' ▲▼↑↓^')
        if label:
            labels.append(label)
        elevation = None
        if any(symbol in line for symbol in '▲↑^'):
            elevation = 'up'
        elif any(symbol in line for symbol in '▼↓'):
            elevation = 'down'
        return ' | '.join(labels[:2]), int(match.group(1)), elevation
    return ' | '.join(labels[:2]), None, None
