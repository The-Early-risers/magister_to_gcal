# WHAT:    The duplicate cleanup command: `python -m magister_to_gcal.cleanup [--apply]`.
#          Lists the calendar's events that share a Magister id; with --apply, deletes all but
#          one of each group.
# WHY:     In March the sync ran once from a Mac and then from the container, each with its own
#          state.db, so 35 lessons were created twice (found 2026-12-09; brief item 4). A dry
#          run is the default because deleting from the family calendar is Aaron's call.
#          Rejected: cleaning up automatically inside the daily sync (a bug there would delete
#          real lessons unseen).
# ASSUMES: Same configuration as main.py (DATA_DIR, the calendar settings). The event kept is
#          the one state.db maps, else the earliest created (Luca D-03).
# BREAKS:  Nothing runs this on a schedule; it is run by hand.

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

from magister_to_gcal.calendar_targets import google_calendar
from magister_to_gcal.config import load_settings
from magister_to_gcal.sync.state import StateStore


def plan(calendar_id: str, state: StateStore) -> list[tuple[str, object, list]]:
    """(uid, event kept, events to delete) per duplicate group, sorted by uid."""
    groups = google_calendar.find_duplicate_groups(calendar_id, state)
    out = []
    for uid in sorted(groups):
        group = groups[uid]
        keep = google_calendar.keep_candidate(uid, group, state)
        drop = sorted(
            (e for e in group if e.gcal_id != keep.gcal_id), key=lambda e: e.gcal_id
        )
        out.append((uid, keep, drop))
    return out


def run(calendar_id: str, state: StateStore, apply: bool) -> int:
    """Print the plan and, with apply, carry it out. Returns the number of events deleted.

    Output, one line per group: `uid <uid>: keep <gcal_id> (created <ts>), delete <id> ...`,
    then a summary line. Dry run deletes nothing.
    """
    groups = plan(calendar_id, state)
    for uid, keep, drop in groups:
        ids = " ".join(e.gcal_id for e in drop)
        print(f"uid {uid}: keep {keep.gcal_id} (created {keep.created}), delete {ids}")
    total = sum(len(drop) for _, _, drop in groups)
    if not apply:
        print(
            f"Dry run: {len(groups)} duplicate group(s), {total} event(s) would be deleted."
        )
        print("Run again with --apply to delete them.")
        return 0
    deleted = 0
    for _, _, drop in groups:
        for event in drop:
            # FAILS: a delete that raises stops here; what was deleted stays deleted and a
            # rerun lists only what is left.
            google_calendar.delete_event(calendar_id, event.gcal_id)
            deleted += 1
    print(f"Deleted {deleted} event(s) in {len(groups)} duplicate group(s).")
    return deleted


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m magister_to_gcal.cleanup",
        description="List (default) or delete duplicate Magister events in the target calendar.",
    )
    parser.add_argument(
        "--apply", action="store_true", help="delete the listed duplicates"
    )
    args = parser.parse_args(argv)

    settings = load_settings()
    data_dir = Path(settings.DATA_DIR).resolve()
    os.chdir(data_dir)
    calendar_id = google_calendar.target_calendar_id(settings)
    run(calendar_id, StateStore("state.db"), args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
