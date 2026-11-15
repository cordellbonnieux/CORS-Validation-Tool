import argparse
import json
from dataclasses import asdict

from scripts import FetchExtractor


def main() -> None:
    # WIP Extract Fetch Calls
    parser = argparse.ArgumentParser(description="Extract fetch() calls from a JS/TS project.")
    parser.add_argument("directory", help="directory of the JS/TS project to parse")
    args = parser.parse_args()

    logs = FetchExtractor(args.directory).extract()
    print(json.dumps([asdict(log) for log in logs], indent=2))

    # TODO prompt user for parameters

    # TODO Make fetch calls

    # TODO Determine CORS outcome

    # TODO Produce Output File


if __name__ == "__main__":
    main()
