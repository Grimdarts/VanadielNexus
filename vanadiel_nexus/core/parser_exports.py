"""Pure clipboard formats for version 1 combat snapshots."""
import csv
import io
import json
import math
import re


_DAMAGE_FIELDS = ("melee", "ranged", "weapon_skills", "spells", "abilities", "skillchains", "magic_bursts")


def _rows(snapshot):
    return sorted(snapshot["players"], key=lambda row: (-row["total_damage"], row["id"]))


def _summary(snapshot):
    damage = sum(row["total_damage"] for row in snapshot["players"])
    # Both the board clock and the app's Alliance DPS use this snapshot value.
    seconds = snapshot["active_seconds"]
    return damage, seconds, damage / seconds if seconds else 0


def _headline(snapshot):
    damage, seconds, dps = _summary(snapshot)
    if damage >= 1_000_000:
        total = f"{damage / 1_000_000:.2f}M"
    elif damage >= 1_000:
        total = f"{damage / 1_000:.1f}k"
    else:
        total = f"{damage:,.0f}"
    hours, rem = divmod(math.floor(seconds + 0.5), 3600)
    mins, secs = divmod(rem, 60)
    clock = f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"
    # The clock and whole-DPS readout use half-up rounding on the addon board.
    rate = f"{math.floor(dps + 0.5):,}" if math.isfinite(dps) else "0"
    return f"Nexus parse | {total} damage | {rate}/s | {clock}"


def discord_text(snapshot):
    lines = [_headline(snapshot)]
    for row in _rows(snapshot):
        name = re.sub(r"[^A-Za-z]", "", row["name"]) or "Player"
        lines.append(f"{name}: {row['total_damage']:,.0f} damage | {row['dps']:,.1f} DPS")
    return "\n".join(lines)


def ffxi_chat_line(snapshot):
    line = _headline(snapshot)[:120]
    separator = " | Top: "
    for row in _rows(snapshot):
        name = row["name"]
        if row["total_damage"] <= 0 or not re.fullmatch(r"[A-Za-z]+", name):
            continue
        if len(line) + len(separator) + len(name) > 120:
            break
        line += separator + name
        separator = ", "
    return line


def csv_text(snapshot):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("name", "active_seconds", "total_damage", "dps", "hits", "misses", "crits", *_DAMAGE_FIELDS))
    for row in _rows(snapshot):
        name = row["name"]
        if name.lstrip().startswith(("=", "+", "-", "@")) or name.startswith(("\t", "\r", "\n")):
            name = "'" + name
        writer.writerow((name, snapshot["active_seconds"], row["total_damage"], row["dps"], row["hits"],
                         row["misses"], row["crits"], *(row["damage"][key] for key in _DAMAGE_FIELDS)))
    return output.getvalue()


def json_v1(snapshot):
    return json.dumps(dict(snapshot, version=1), ensure_ascii=False, allow_nan=False)
