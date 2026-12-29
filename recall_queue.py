"""Local confidence-first review queue. Python 3.10+, no dependencies."""
import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

RATINGS = ("wrong", "guessed-right", "confident-right")
INTERVALS = (1, 3, 7)


def read_events(path, *, missing_ok=False):
    try:
        with path.open(encoding="utf-8") as stream:
            document = json.load(stream)
    except FileNotFoundError:
        if missing_ok:
            return []
        raise
    if not isinstance(document, dict) or document.get("version") != 1 or not isinstance(document.get("events"), list):
        raise ValueError("Expected Recall Queue version 1 JSON.")
    return document["events"]


def replay(events):
    cards, seen = {}, {}
    for event in events:
        if not isinstance(event, dict) or set(event) != {"id", "card", "day", "rating", "topic", "cue"}:
            raise ValueError("Invalid review event.")
        event_id, card_id = str(UUID(event["id"])), str(UUID(event["card"]))
        if event_id in seen:
            if seen[event_id] != event:
                raise ValueError("Conflicting data for duplicate event ID.")
            continue
        seen[event_id] = event
        day, rating = date.fromisoformat(event["day"]), event["rating"]
        topic, cue = event["topic"], event["cue"]
        if rating not in RATINGS or not all(isinstance(t, str) and t.strip() for t in (topic, cue)):
            raise ValueError("Invalid rating, topic, or cue.")
        old = cards.get(card_id)
        if old and (day < old["day"] or (topic, cue) != (old["topic"], old["cue"])):
            raise ValueError("A card cannot change its cue, topic, or review chronology.")
        if not old or rating != "confident-right":
            step = 0
            due = day + timedelta(days=INTERVALS[step])
        elif old["due"] is not None and day >= old["due"]:
            step = old["step"] + 1
            due = day + timedelta(days=INTERVALS[step]) if step < len(INTERVALS) else None
        else:
            step, due = old["step"], old["due"]
        cards[card_id] = dict(day=day, rating=rating, topic=topic, cue=cue, step=step, due=due)
    return cards


def merge(existing, incoming):
    replay(existing)
    replay(incoming)
    events = {event["id"]: event for event in existing}
    additions = []
    for event in incoming:
        if event["id"] in events:
            if events[event["id"]] != event:
                raise ValueError("Conflicting data for duplicate event ID.")
            continue
        additions.append(event)
        events[event["id"]] = event
    merged = list(existing) + additions
    replay(merged)
    return merged, len(additions)


def save(path, events):
    """Write atomically; this CLI is intended for a single writer."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = stream.name
            json.dump({"version": 1, "events": events}, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def new_event(card, day, rating, topic, cue):
    return dict(id=str(uuid4()), card=card, day=day.isoformat(), rating=rating, topic=topic, cue=cue)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=Path.home() / ".recall-queue.json")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="local date YYYY-MM-DD; useful for testing")
    subs = parser.add_subparsers(dest="command", required=True)
    add = subs.add_parser("add", help="log a practice result and schedule its first review")
    add.add_argument("--topic", required=True)
    add.add_argument("--cue", required=True)
    add.add_argument("--rating", choices=RATINGS, required=True)
    rate = subs.add_parser("rate", help="record a review attempt")
    rate.add_argument("card", help="full ID or unique ID prefix from due/list")
    rate.add_argument("rating", choices=RATINGS)
    subs.add_parser("due", help="show items that need review now")
    subs.add_parser("list", help="show all items including completed ones")
    out = subs.add_parser("export", help="write a portable JSON copy; refuses to overwrite")
    out.add_argument("output", type=Path)
    inp = subs.add_parser("import", help="import a compatible JSON copy")
    inp.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        events = read_events(args.store, missing_ok=True)
        cards = replay(events)
        if args.command == "add":
            card_id = str(uuid4())
            events.append(new_event(card_id, args.date, args.rating, args.topic.strip(), args.cue.strip()))
        elif args.command == "rate":
            matches = [key for key in cards if key.startswith(args.card.lower())]
            if len(matches) != 1:
                raise ValueError("Use an unambiguous card ID from due/list.")
            card_id = matches[0]
            card = cards[card_id]
            events.append(new_event(card_id, args.date, args.rating, card["topic"], card["cue"]))
        elif args.command == "import":
            merged, count = merge(events, read_events(args.input))
            if count:
                save(args.store, merged)
            print(f"Imported {count} new review event(s).")
            return
        elif args.command == "export":
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump({"version": 1, "events": events}, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
            print(f"Exported {len(events)} event(s).")
            return
        else:
            selected = [
                (key, card) for key, card in cards.items()
                if args.command == "list" or card["due"] is not None and card["due"] <= args.date
            ]
            for key, card in sorted(selected, key=lambda pair: (pair[1]["due"] or date.max, pair[0])):
                print(f'{key}  {card["due"] or "completed"}  [{card["rating"]}] {card["topic"]}: {card["cue"]}')
            if not selected:
                print("No cards due." if args.command == "due" else "No cards yet.")
            return
        cards = replay(events)
        save(args.store, events)
        print(f'{card_id}  next: {cards[card_id]["due"] or "completed"}')
    except (OSError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        parser.exit(1, f"Recall Queue: {exc}\n")


if __name__ == "__main__":
    main()
