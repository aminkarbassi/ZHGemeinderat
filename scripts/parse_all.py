#!/usr/bin/env python3
"""Script to parse all downloaded XML data into structured JSON."""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.parser import parse_all_abstimmungen, parse_all_geschaefte, save_parsed_data


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    print("Parsing Geschaefte...")
    geschaefte = parse_all_geschaefte()

    print("Parsing Abstimmungen...")
    abstimmungen = parse_all_abstimmungen()

    print("Saving parsed data...")
    save_parsed_data(geschaefte, abstimmungen)

    # Print summary
    print(f"\n{'='*60}")
    print(f"Geschaefte:    {len(geschaefte)}")
    print(f"Abstimmungen:  {len(abstimmungen)}")

    with_votes = sum(1 for a in abstimmungen if a.stimmabgaben)
    print(f"  - with individual votes: {with_votes}")
    print(f"  - without (hand votes):  {len(abstimmungen) - with_votes}")

    # Party breakdown from votes
    parties: dict[str, int] = {}
    for a in abstimmungen:
        for s in a.stimmabgaben:
            if s.partei:
                parties[s.partei] = parties.get(s.partei, 0) + 1
    print(f"\nParties in vote records:")
    for p, count in sorted(parties.items(), key=lambda x: -x[1]):
        print(f"  {p}: {count} votes")

    # Geschaeft types
    types: dict[str, int] = {}
    for g in geschaefte:
        types[g.geschaeftsart] = types.get(g.geschaeftsart, 0) + 1
    print(f"\nGeschaeft types:")
    for t, count in sorted(types.items(), key=lambda x: -x[1]):
        print(f"  {t}: {count}")


if __name__ == "__main__":
    main()
