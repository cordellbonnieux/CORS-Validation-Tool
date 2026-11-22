import argparse
import json
from dataclasses import asdict
from pathlib import Path

from scripts import FetchExtractor, FetchCaller, FetchValidator, cors_outcome

def main() -> None:
    # WIP Extract Fetch Calls
    parser = argparse.ArgumentParser(description="Extract fetch() calls from a JS/TS project.")
    parser.add_argument("directory", help="Directory of the JS/TS project to parse")
    parser.add_argument("--file", help="Project-relative source file, as shown in extraction output")
    parser.add_argument("--line", type=int, help="Line numver of the fetch() call")
    parser.add_argument("--page-url", help="HTTP(S) page URL - application's origin")
    parser.add_argument("--url", help="Endpoint override for unresolved endpoint expressions")
    parser.add_argument("--options-file", help="JSON file containing the selected request's fetch options")
    parser.add_argument("--out", help="Write the report to this file instead of printing it")
    args = parser.parse_args()

    logs = FetchExtractor(args.directory).extract()
    if args.file is None and args.line is None:
        print(json.dumps([asdict(log) for log in logs], indent=2))
        return

    if args.file is None or args.line is None:
        parser.error("Provide both --file and --line to select a fetch call.")

    if not args.page_url:
        parser.error("--page-url is required when executing a request.")

    selected = [log for log in logs if log.file_path == args.file.replace("\\", "/") and log.line_number == args.line]

    if len(selected) != 1:
        parser.error(f"Expected exactly one matching fetch call; found {len(selected)}.")

    log = selected[0]
    url = args.url if args.url is not None else log.endpoint

    if not url or "${" in url:
        parser.error("Please supply an endpoint using --url.")

    options = {}
    if args.options_file:
        try:
            with open(args.options_file, encoding="utf-8") as source:
                options = json.load(source)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            parser.error(f"Could not read options: {error}")

        if not isinstance(options, dict):
            parser.error("The options file must be a JSON object.")

        for name in ("method", "mode", "credentials"):
            if name in options and not isinstance(options[name], str):
                parser.error(f"Fetch option '{name}' must be a string.")
    elif len(log.call_arguments) > 1:
        parser.error("This fetch has request options. Please supply options with --options-file.")

    validator = FetchValidator()

    try:
        caller = FetchCaller(page_url=args.page_url)
        result = caller.call(url, options)
    except ValueError as error:
        parser.error(str(error))

    findings = validator.validate(result, expected_props=None)
    outcome, fault = cors_outcome(findings)
    report = {
        "outcome": outcome,
        "fault": fault,
        "source": asdict(log),
        "execution": asdict(result),
        "findings": [asdict(finding) for finding in findings],
        "property_validation": "not_checked"
    }

    output = json.dumps(report, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(output)
        print(f"Wrote the report to {args.out}")
    else:
        print(output, end="")

    # TODO prompt user for parameters - I left these because I assume you're expecting a more interactive approach - the above simply lists missing arguments

    # TODO Make fetch calls

    # TODO Determine CORS outcome


if __name__ == "__main__":
    main()
