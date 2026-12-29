# Recall Queue

A local confidence-first practice log. A correct guess is not the same as secure recall: log **wrong**, **guessed-right**, or **confident-right**, then revisit the cues that are due. No bundled question bank, accounts, tracking, or network calls.

## Quick start

Python 3.10+, standard library only. Commands run from this folder.

```sh
python3 recall_queue.py add --topic "Astronomy" --cue "Why do lunar phases change?" --rating guessed-right
python3 recall_queue.py due
python3 recall_queue.py list
python3 recall_queue.py rate CARD_ID confident-right
python3 -m unittest -v
```

Use a card ID or unique prefix from `due` or `list`. Write a short prompt in your own words; keep answers wherever you already study. Read the cue, answer it from memory, then report the result honestly.

## Schedule

- Every new item is due tomorrow, regardless of the initial rating.
- A **confident-right** review on or after its due date advances the item: **+3 days**, then **+7 days**, then complete. These are intervals from each successful due review, not dates measured from initial entry.
- **Wrong** and **guessed-right** reset the item to **+1 day**. You can reopen a completed card this way.
- Confident early reviews are logged without advancing the schedule. Missed reviews remain due.

## Local data

By default the log is `~/.recall-queue.json`. Override it with `--store FILE` before the subcommand, for instance to separate study topics or try a scratch queue. `--date YYYY-MM-DD` before the subcommand simulates a local date.

```sh
python3 recall_queue.py export study-backup.json
python3 recall_queue.py import study-backup.json
```

Import skips known event IDs and rejects conflicts or out-of-order card histories. Export will not overwrite an existing file. This is a local single-writer tool, not a multi-device sync system; do not run concurrent writers on the same file. JSON backups are readable plaintext, so keep personal cues private.

MIT licensed. Use synthetic cues and scrubbed logs in bug reports.
