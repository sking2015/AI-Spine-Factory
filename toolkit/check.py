"""Check JSON and its atlas and textures without Creator or Chrome."""

import argparse
import json

from core.validation import check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json")
    parser.add_argument("--atlas")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.json, args.atlas), indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        parser.exit(1, f"Invalid asset: {e}\n")


if __name__ == "__main__":
    main()
