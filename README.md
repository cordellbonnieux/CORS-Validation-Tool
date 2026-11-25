# Static Fetch Validation Tool
## Cordell Bonnieux, Paul Atwal, Aidan de Vaal

### Motivation and problem statement:
For JavaScript (JS) and Typescript (TS) applications, fetch() requests can fail because an application’s request data may not match the server’s data policies. These data mismatches can lead to errors that may not be found until runtime; this leaves developers to determine whether a correction requires changes to the client, server, or deployment configuration. Therefore, we propose a tool that will search an application’s JS/TS files for functions containing fetch() calls. The tool will attempt fetch() calls and log the responses for each. If the fetch() call’s promise returns successfully the tool will then analyze the function and the returned data. If any properties go unused, or if the function expects properties which aren’t present, then this will also be logged.

## Setup

From the project directory, create a virtual environment and install the Python dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install networkx httpx python-dotenv tree-sitter \
  tree-sitter-javascript tree-sitter-typescript
```

Activate the environment with:

```bash
source .venv/bin/activate
```

After activation, use `python` instead of `.venv/bin/python` in the commands below.

## Interactive usage

Run `checkCORS.py` with the directory containing the JavaScript or TypeScript project:

```bash
.venv/bin/python checkCORS.py PATH_TO_PROJECT
```

The tool first asks for the application's page URL. It then scans the project and, for each `fetch()` call:

1. Prints the source file, line number, and enclosing function.
2. Asks for values for unresolved variables or endpoint parameters.
3. Asks for request options when the call contains an options argument.
4. Sends the request and prints a JSON validation report.

To skip a call, enter an empty response when prompted.

The page URL can also be supplied on the command line:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --page-url http://localhost:8000
```

For unresolved endpoint parameters, enter a value at the prompt. For example, `${id}` can be resolved by entering `42`.

For fetch options, enter a JSON object. For example:

```json
{"method": "POST", "headers": {"X-Token": "abc"}, "credentials": "include"}
```

### CORS outcome report

Every checked fetch prints a `CORS outcome` and includes the same classification in the JSON report under `cors_outcome`. The possible classifications are:

- **Pass**: the CORS policy allowed the cross-origin request.
- **1 - Improper Client Configuration**: a `no-cors` request received an opaque response.
- **2 - Origin Not Allowed by Server**: the server omitted or mismatched `Access-Control-Allow-Origin`.
- **3 - Preflight Failure**: an OPTIONS preflight did not permit the method or headers.
- **4 - Restricted Response Headers**: the response worked, but a non-exposed custom header was not readable.
- **5 - Credential Mismatch**: credentials were requested, but the origin or credentials policy was incompatible.
- **6 - Multi-Origin Redirection Failure**: the redirect chain could not be checked or was not permitted across origins.
- **7 - Local file:// (null) Origin**: the application page used a `file://`/null origin.

## Targeted usage

To inspect and execute one fetch call, provide both its source file and line number:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --file app.js \
  --line 4 \
  --page-url http://localhost:8000
```

Use `--url` if the static analyzer cannot resolve the endpoint:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --file app.js \
  --line 4 \
  --page-url http://localhost:8000 \
  --url http://localhost:9000/ok
```

For a call with fetch options, save the options in a JSON file and pass it with `--options-file`:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --file app.js \
  --line 10 \
  --page-url http://localhost:8000 \
  --options-file options.json
```

The options file must contain a JSON object, for example `options.json`:

```json
{"headers": {"X-Token": "abc"}}
```

## Save the report

Add `--out` to either mode to also save the JSON report to a file:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --page-url http://localhost:8000 \
  --out report.json
```

## Try the test application

Start the bundled test servers in one terminal:

```bash
.venv/bin/python testbed/serve.py
```

Then run the tool in another terminal:

```bash
.venv/bin/python checkCORS.py testbed/app \
  --page-url http://localhost:8000
```

The test application is available at `http://localhost:8000`, with APIs on ports `9000` and `9001`. Keep the server running while making requests.

## Run tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```
