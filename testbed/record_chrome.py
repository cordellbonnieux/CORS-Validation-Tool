import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from serve import start_servers

TESTBED = Path(__file__).parent
OUTPUT = TESTBED / "expected.json"
PAGES = {
    "http://localhost:8000": "http://localhost:8000",
    "null": (TESTBED / "app" / "index.html").resolve().as_uri(),
}


def read_results(page, url):
    page.goto(url)
    page.wait_for_function("window.results !== undefined")
    return page.evaluate("window.results")


def main():
    servers = start_servers()
    rows = []
    surprises = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        for origin, url in PAGES.items():
            for result in read_results(page, url):
                rows.append({
                    "name": result["name"],
                    "origin": origin,
                    "outcome": result["outcome"],
                    "got": result["got"],
                })
                if result["got"] != result["expect"]:
                    surprises.append(f"{result['name']} from {origin}: expected {result['expect']}, Chrome gave {result['got']}")
        version = browser.version
        browser.close()

    for server in servers:
        server.shutdown()

    OUTPUT.write_text(json.dumps({"browser": f"Chrome {version}", "results": rows}, indent=2) + "\n")
    print(f"\nWrote {len(rows)} results to {OUTPUT}")
    for surprise in surprises:
        print("Not what app.js expected:", surprise)


if __name__ == "__main__":
    main()
