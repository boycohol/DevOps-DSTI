# Plan: steps 1-3 (app, CI, VM)

Status: **built** (20 December 2026). Steps 1-3 are done and nothing was dropped, including the
optional metrics and GitLab CI. Not tested: the VM on an Intel computer. The
[README](../README.md) says how to run it.

- Target: steps 1-3 handed to teammates **before 24 December 2026**
- Moodle deadline: **10 January 2027** (read from "10/1")
- Terms such as User, Live and Ready are defined in [GLOSSARY.md](../GLOSSARY.md)

## Scope

| In this plan | Later (steps 4-6) |
|---|---|
| User API, tests, Swagger UI, `/metrics` | Docker image, Docker Compose |
| GitHub Actions, plus a small GitLab CI pipeline | Kubernetes, Istio |
| Vagrant VM provisioned by Ansible | Prometheus/Grafana, final README report |

Bonuses targeted: different language, different database, extra API methods and
tests, Swagger UI, second CI platform.

## Repository layout

```text
.github/workflows/ci.yml
.gitlab-ci.yml
.gitignore
GLOSSARY.md
README.md                  short for now; teammates extend it in step 6
docs/plan-steps-1-3.md
userapi/
  pyproject.toml, uv.lock
  alembic.ini, migrations/
  src/userapi/             main, config, db, models, schemas, service, routes, metrics
  test/                    unit, config, connection, api
iac/
  Vagrantfile
  playbooks/run.yml
  playbooks/roles/{python,postgresql,app,healthcheck}/
```

## Contract for teammates

These will not change without telling the team. The [README](../README.md#for-teammates-the-contract)
holds the full version, with the install command and what to watch for in a container.

| Item | Value |
|---|---|
| Port | `3000` (`PORT`) |
| Database | `DATABASE_URL`, e.g. `postgresql+psycopg://user:pass@host:5432/userapi` |
| PostgreSQL version | 16 everywhere |
| Migrate | `uv run alembic upgrade head` |
| Start | `uv run python -m userapi` |
| Live check | `GET /health/live`: 200 while the process runs; never contacts the database |
| Ready check | `GET /health/ready`: 200, or 503 if the database is unreachable |
| Metrics | `GET /metrics` in Prometheus text format |
| API docs | `GET /docs` |

The app starts even when the database is down. It is then Live but not Ready,
which is what Kubernetes probes expect.

## Step 1: application

Python 3.12, FastAPI, SQLAlchemy (synchronous), psycopg, Alembic, `uv`.

### User fields

| Field | Rule |
|---|---|
| `username` | 3-30 characters; starts with a letter, then letters, digits or `_`; stored in lowercase; cannot change |
| `email` | valid address; unique regardless of case; can change |
| `firstname`, `lastname` | required, 1-100 characters |
| `created_at`, `updated_at` | set by the system |

### Endpoints

| Method and path | Success | Errors |
|---|---|---|
| `POST /users` | 201 | 409 duplicate, 422 invalid |
| `GET /users?limit=&offset=&search=` | 200 with items and total | 422 |
| `GET /users/{username}` | 200 | 404 |
| `PUT /users/{username}` | 200, replaces all editable fields | 404, 409, 422 |
| `PATCH /users/{username}` | 200, changes only the fields sent | 404, 409, 422 |
| `DELETE /users/{username}` | 204, permanent | 404 |

- Lookups by username ignore case.
- PostgreSQL enforces uniqueness, so two simultaneous creates cannot both succeed.
- Sending `username` in a `PUT` or `PATCH` body returns 422.

### Tests

| Level | What it proves | Database |
|---|---|---|
| Unit | Validation and normalisation rules | none |
| Configuration | Defaults, environment overrides, bad values rejected | none |
| Connection | Connects, migrations apply, Ready returns 503 when the database is down | real PostgreSQL |
| API | Every endpoint, including every error in the table above | real PostgreSQL |

Tests use a separate `userapi_test` database, so they cannot wipe development
data. The build fails below 85% coverage.

**Done when:** all tests pass locally, and create/read/update/delete works from
Swagger UI.

## Step 2: CI

**GitHub Actions**, on every pull request and push to `main`:

| Job | Checks |
|---|---|
| `lint` | `ruff` (lint and format), `mypy` |
| `test` | all tests and coverage against a PostgreSQL 16 service |
| `security` | `pip-audit` on the locked dependencies |
| `iac` | `ansible-lint`, playbook syntax check, `vagrant validate --ignore-provider` |

**GitLab CI:** lint and tests only. GitLab is a second Git remote that you push
to, which avoids storing a token.

CI does not boot the VM and does not deploy anything.

**Done when:** both pipelines are green, and a deliberately broken test on a
throwaway branch turns GitHub Actions red.

## Step 3: VM

**Vagrantfile:** one `bento/ubuntu-24.04` VM with 2 CPUs and 2 GB RAM. The repo
root is synced to `/vagrant`. VM port 3000 appears on the Mac at
`localhost:8080`, so it does not clash with the app running locally.

**Ansible** runs inside the VM (`ansible_local`):

| Role | Work |
|---|---|
| `python` | Python 3.12 and a pinned `uv` |
| `postgresql` | PostgreSQL 16, with the app's user and database |
| `app` | Packages in `/opt/userapi/venv`, migrations, `systemd` service running from `/vagrant/userapi` |
| `healthcheck` | Retries Live and Ready, prints the result, fails provisioning if either fails |

- The database password is a labelled development default that can be overridden.
- The synced folder may mount after boot, so the service keeps retrying until
  the code is there.
- After a code change: `vagrant ssh -c "sudo systemctl restart userapi"`.

**Done when:**

1. `vagrant destroy -f && vagrant up` works with no manual steps.
2. A second `vagrant provision` reports `changed=0`.
3. After `vagrant reload`, the app comes back and its Users are still there.
4. Stopping PostgreSQL gives Ready 503 while Live stays 200.

## Order of work

| Target | Work | Needed from you |
|---|---|---|
| 19 Dec | Try VirtualBox and the synced folder; create the repo | Install VirtualBox and Vagrant; create the GitHub repo |
| 20 Dec | Step 1 | Review the API in Swagger UI |
| 21 Dec | Step 2 | Create the GitLab project |
| 22 Dec | Step 3 | Run `vagrant up` and take screenshots |
| 23 Dec | Clean rebuild, short README, handoff | Send to teammates |

The VM trial comes first because it is the biggest unknown.

## Risks

| Risk | Response |
|---|---|
| Synced folders fail with VirtualBox on Apple Silicon | VMware Fusion with the same box, then the Linux server if it can run VMs |
| GitLab asks for identity verification before running pipelines | Verify, or drop GitLab; GitHub Actions alone meets step 2 |
| Teammates need to start before 24 Dec | Share the contract table above now |

## For the final README

- Disclose AI usage, as DSTI policy requires.
- Keep screenshots in `image/`: Swagger UI, test run, both pipelines,
  `vagrant up`, and the health check output.
- Step 4-6 practice stays on a separate branch that is not merged.
