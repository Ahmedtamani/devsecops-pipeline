# DevSecOps Pipeline — built in public

A learning project: I build a small web API step by step, attack it myself, then secure it with the pipeline that automatically checks every change. Each step is a commit, and each lesson is documented here.

> ⚠️ **This repository contains intentionally vulnerable code** (see [Intentional vulnerabilities](#intentional-vulnerabilities-v020)). Run it only on your own machine with `flask --app app.main run` (listens on `127.0.0.1`). Never expose it on a network or deploy it.

## Current state

A Flask + SQLite API:

| Method | Endpoint | Description | Status |
|---|---|---|---|
| GET | `/health` | Health check, returns `{"status": "ok"}` | ✅ |
| GET | `/users` | Lists all users, or filters with `?name=` | ✅ parameterized query |
| GET | `/users/<id>` | Returns one user, or `404` if not found | ✅ typed route |
| GET | `/search?q=` | Searches users by partial name | ⚠️ VULN-01 |
| GET | `/ping?host=` | Pings a host from the server | ⚠️ VULN-02 |
| DELETE | `/admin/users/<id>` | Deletes a user (requires `X-Admin-Token`) | ⚠️ VULN-03 |

Security choices in the safe endpoints:
- **Parameterized SQL queries**: user input is never concatenated into SQL.
- **Typed routes** (`<int:user_id>`): non-integer IDs never reach the code or the database.

## Intentional vulnerabilities (v0.2.0)

Three classic vulnerabilities were added on purpose, then exploited locally. Every payload, result and explanation is in [`docs/EXPLOITS.md`](docs/EXPLOITS.md).

| ID | Vulnerability | Where | CWE | What an attacker gets |
|---|---|---|---|---|
| VULN-01 | SQL injection | `GET /search` | [CWE-89](https://cwe.mitre.org/data/definitions/89.html) | Every row of the table, then the full database schema (`UNION SELECT ... FROM sqlite_master`) |
| VULN-02 | OS command injection | `GET /ping` | [CWE-78](https://cwe.mitre.org/data/definitions/78.html) | Arbitrary commands on the server: files, database, source code, `.git` history |
| VULN-03 | Hardcoded secret | `ADMIN_TOKEN` in `app/main.py` | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | Admin access (deleting users) for anyone who reads the code or the Git history |

The three vulnerabilities chain together: VULN-02 lets an attacker read the source code, where VULN-03's token sits in plain text.

## Tests

6 tests with pytest, each one on an isolated temporary database:

- **Nominal cases**: health check, list, filter, get by ID
- **Error case**: unknown user returns `404`
- **Malicious case**: a SQL injection payload (`' OR '1'='1`) must return an empty list

That last one is a **security regression test**. To check it works, I temporarily replaced the parameterized query with an f-string: the 5 functional tests still passed, and only the security test failed, because the payload returned every user, including the admin. A vulnerability rarely breaks normal behavior; it only shows up when something actively tries to attack.

Note: the 6 tests still pass on v0.2.0, because none of them covers the new vulnerable endpoints. Tests only find what they are written to look for. The next steps add tools that scan the whole codebase automatically.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
flask --app app.main run        # then: curl http://127.0.0.1:5000/health
```

## Roadmap

- [x] v0.1.0 — API + tests (nominal, error, malicious cases)
- [x] v0.2.0 — Intentional vulnerabilities, exploited locally
- [ ] Fix each vulnerability, with a security regression test for each one
- [ ] Docker image: non-root user, production server instead of the Flask dev server
- [ ] CI pipeline: tests, secret scanning, static analysis, dependency scanning
- [ ] Supply chain: dependency lockfile, SBOM, image signing
- [ ] Deployment and security policies

## Notes for later

- The Flask dev server exposes `Server: Werkzeug/x.y Python/x.y` in every response (information disclosure). It will be replaced in the Docker step.
- `requirements.txt` pins Flask, but not its transitive dependencies. A lockfile is planned.
- The app runs with my own user account (`whoami` through VULN-02 returned my username): in production, it must run with a dedicated low-privilege user.

---

**Ahmed Tamani**, M2 Cybersecurity student at Polytech Nice Sophia, looking for a 6-month cybersecurity internship from March 2027.
[LinkedIn](https://www.linkedin.com/in/ahmedtamani)