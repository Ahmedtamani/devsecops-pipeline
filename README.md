# DevSecOps Pipeline — built in public

A learning project: I build a small web API step by step, attack it myself, then secure it with the pipeline that automatically checks every change. Each step is a commit, and each lesson is documented here.

> ⚠️ **Learning project.** Version [`v0.2.0`](https://github.com/Ahmedtamani/devsecops-pipeline/releases/tag/v0.2.0) contains intentionally vulnerable code, kept in the history for study. Since `v0.3.0`, the three vulnerabilities are fixed and covered by security regression tests. Run the app only on your own machine.

## Current state

A Flask + SQLite API:

| Method | Endpoint | Description | Protection |
|---|---|---|---|
| GET | `/health` | Health check, returns `{"status": "ok"}` | — |
| GET | `/users` | Lists all users, or filters with `?name=` | Parameterized query |
| GET | `/users/<id>` | Returns one user, or `404` if not found | Typed route (`<int:...>`) |
| GET | `/search?q=` | Searches users by partial name | Parameterized query + escaped `LIKE` wildcards |
| GET | `/ping?host=` | Pings an IPv4 address from the server | No shell + strict IPv4 validation (`400` otherwise) |
| DELETE | `/admin/users/<id>` | Deletes a user (requires `X-Admin-Token`) | Token from an environment variable, constant-time comparison, disabled (`503`) if not configured |

## From vulnerable to fixed

In `v0.2.0`, three classic vulnerabilities were added on purpose and exploited locally (payloads, results and explanations in [`docs/EXPLOITS.md`](docs/EXPLOITS.md)). In `v0.3.0`, each one was fixed **test first**: a commit adds security tests that fail on the vulnerable code, then a second commit fixes the code and turns them green.

| ID | Vulnerability | CWE | Fix in v0.3.0 | Regression tests |
|---|---|---|---|---|
| VULN-01 | SQL injection in `/search` | [CWE-89](https://cwe.mitre.org/data/definitions/89.html) | Parameterized query; `LIKE` wildcards (`%`, `_`) escaped | Single quote, `' OR 1=1 --`, `UNION SELECT`, wildcards |
| VULN-02 | OS command injection in `/ping` | [CWE-78](https://cwe.mitre.org/data/definitions/78.html) | Command passed as a list without a shell; host must be a valid IPv4 address | `; whoami`, `&& id`, `$(whoami)`, argument injection (`-c 3 ...`), command built without a shell (mocked `subprocess.run`) |
| VULN-03 | Hardcoded admin token | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | Token read from `ADMIN_TOKEN`, compared with `hmac.compare_digest`, route disabled when not configured | Missing / wrong token, **leaked token rejected**, valid token works, disabled without configuration |

The leaked token still exists in the Git history and in every clone: it is considered compromised and was replaced (rotation). A test makes sure it is rejected.

## Tests

22 tests with pytest, each one on an isolated temporary database:

- **Nominal cases**: health check, list, filter, get by ID, partial search, ping, admin delete
- **Error cases**: unknown user (`404`), invalid host (`400`), admin API not configured (`503`)
- **Malicious cases**: SQL injection payloads, command injection and argument injection payloads, missing / wrong / leaked admin token

Why security tests matter: when I temporarily replaced a parameterized query with an f-string, every functional test still passed. Only the test that attacks the endpoint failed. A vulnerability rarely breaks normal behavior; it only shows up when something actively tries to exploit it.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v

# The admin API needs a token, generated randomly and never committed:
export ADMIN_TOKEN=$(python3 -c "import secrets; print(secrets.token_hex(32))")
flask --app app.main run        # then: curl http://127.0.0.1:5000/health
```

## Roadmap

- [x] v0.1.0 — API + tests (nominal, error, malicious cases)
- [x] v0.2.0 — Intentional vulnerabilities, exploited locally
- [x] v0.3.0 — Each vulnerability fixed, test first, with security regression tests
- [ ] Docker image: non-root user, production server instead of the Flask dev server
- [ ] CI pipeline: tests, secret scanning, static analysis, dependency scanning
- [ ] Supply chain: dependency lockfile, SBOM, image signing
- [ ] Deployment and security policies

## Notes for later

- The Flask dev server exposes `Server: Werkzeug/x.y Python/x.y` in every response (information disclosure). It will be replaced in the Docker step.
- `/ping` still lets anyone make the server ping internal IP addresses (network discovery). A real deployment would restrict the allowed addresses.
- The app runs with my own user account (`whoami` through VULN-02 returned my username): in production, it must run with a dedicated low-privilege user.
- `requirements.txt` pins Flask, but not its transitive dependencies. A lockfile is planned.
- Secret scanning (Gitleaks) will flag the revoked token in the history and in the tests: this will need a documented exception.

---

**Ahmed Tamani**, M2 Cybersecurity student at Polytech Nice Sophia, looking for a 6-month cybersecurity internship from March 2027.
[LinkedIn](https://www.linkedin.com/in/ahmedtamani)