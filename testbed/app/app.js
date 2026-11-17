const API = "http://localhost:9000";

async function getOk() {
  const res = await fetch(`${API}/ok`);
  await res.json();
  return "works";
}

async function getPreflightOk() {
  const res = await fetch(`${API}/preflight-ok`, { headers: { "X-Token": "abc" } });
  await res.json();
  return "works";
}

async function getExposedHeader() {
  const res = await fetch(`${API}/exposed-header`);
  return res.headers.get("X-Version") === null ? "header null" : "works";
}

async function getCredsOk() {
  const res = await fetch(`${API}/creds-ok`, { credentials: "include" });
  await res.json();
  return "works";
}

async function getRedirectOk() {
  const res = await fetch(`${API}/redirect-ok`);
  await res.json();
  return "works";
}

async function getNoCors() {
  const res = await fetch(`${API}/ok`, { mode: "no-cors" });
  return res.type === "opaque" ? "opaque" : "works";
}

async function getNoOrigin() {
  const res = await fetch(`${API}/no-origin`);
  await res.json();
  return "works";
}

async function getWrongOrigin() {
  const res = await fetch(`${API}/wrong-origin`);
  await res.json();
  return "works";
}

async function getBadPreflight() {
  const res = await fetch(`${API}/bad-preflight`, { headers: { "X-Token": "abc" } });
  await res.json();
  return "works";
}

async function getHiddenHeader() {
  const res = await fetch(`${API}/hidden-header`);
  return res.headers.get("X-Version") === null ? "header null" : "works";
}

async function getCredsWildcard() {
  const res = await fetch(`${API}/creds-wildcard`, { credentials: "include" });
  await res.json();
  return "works";
}

async function getCredsNoFlag() {
  const res = await fetch(`${API}/creds-no-flag`, { credentials: "include" });
  await res.json();
  return "works";
}

async function getRedirect() {
  const res = await fetch(`${API}/redirect`);
  await res.json();
  return "works";
}

const CASES = [
  { fn: getOk,            outcome: "pass", expect: "works" },
  { fn: getPreflightOk,   outcome: "pass", expect: "works" },
  { fn: getExposedHeader, outcome: "pass", expect: "works" },
  { fn: getCredsOk,       outcome: "pass", expect: "works" },
  { fn: getRedirectOk,    outcome: "pass", expect: "works" },
  { fn: getNoCors,        outcome: "1",    expect: "opaque" },
  { fn: getNoOrigin,      outcome: "2",    expect: "TypeError" },
  { fn: getWrongOrigin,   outcome: "2",    expect: "TypeError" },
  { fn: getBadPreflight,  outcome: "3",    expect: "TypeError" },
  { fn: getHiddenHeader,  outcome: "4",    expect: "header null" },
  { fn: getCredsWildcard, outcome: "5",    expect: "TypeError" },
  { fn: getCredsNoFlag,   outcome: "5",    expect: "TypeError" },
  { fn: getRedirect,      outcome: "6",    expect: "TypeError" },
];

const openedFromDisk = location.protocol === "file:";

async function runCase(c) {
  const expect = openedFromDisk && c.expect !== "opaque" ? "TypeError" : c.expect;
  let got, detail = "";
  try {
    got = await c.fn();
  } catch (err) {
    got = err.name;
    detail = err.message;
  }
  return { name: c.fn.name, outcome: openedFromDisk ? "7" : c.outcome, expect, got, detail };
}

async function runAll() {
  const results = [];
  for (const c of CASES) {
    results.push(await runCase(c));
  }

  const rows = results.map((r) => `
    <tr class="${r.got === r.expect ? "match" : "mismatch"}">
      <td>${r.name}</td><td>${r.outcome}</td><td>${r.expect}</td><td>${r.got}</td><td>${r.detail}</td>
    </tr>`);
  document.querySelector("tbody").innerHTML = rows.join("");
  document.querySelector("#origin").textContent = openedFromDisk ? "null (opened from disk)" : location.origin;

  window.results = results;
}

runAll();
