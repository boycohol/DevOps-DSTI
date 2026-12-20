# DevOps-DSTI

A User API with PostgreSQL storage: a small directory of people that can be created, listed,
searched, changed and deleted. It is the subject of a DSTI DevOps project.

- Python 3.12, FastAPI, SQLAlchemy and Alembic, with Swagger UI and Prometheus metrics
- Tests against a real PostgreSQL 16
- CI on GitHub Actions and GitLab CI
- One Ubuntu VM, built by Vagrant and provisioned by Ansible

## Install and run locally

Get the code:

```sh
git clone https://github.com/boycohol/DevOps-DSTI.git
cd DevOps-DSTI/userapi
```

Needs [uv](https://docs.astral.sh/uv/) and PostgreSQL 16. For example, with Docker:

```sh
docker run -d --name userapi-postgres -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=userapi -e POSTGRES_PASSWORD=userapi -e POSTGRES_DB=userapi postgres:16
```

Wait a few seconds for it to start. The commands below run from `userapi/`. The password is a
development default.

```sh
uv sync --locked
export DATABASE_URL=postgresql+psycopg://userapi:userapi@localhost:5432/userapi
uv run alembic upgrade head    # create or update the tables
uv run python -m userapi
```

## Use it

Open <http://localhost:3000/docs> to try every operation in Swagger UI, or use `curl`:

```sh
curl -i -X POST http://localhost:3000/users -H 'Content-Type: application/json' \
  -d '{"username":"ada","email":"ada@example.com","firstname":"Ada","lastname":"Lovelace"}'
curl -i http://localhost:3000/users/ada
```

A `username` is 3 to 30 characters: a letter, then letters, digits or `_`. It is stored in lowercase
and cannot change. `email` must be a valid address, unique regardless of letter case. `firstname`
and `lastname` are 1 to 100 characters.

| Address | Answer |
|---|---|
| `POST /users` | Creates a User: 201, 409 for a taken Username or Email, 422 for invalid input |
| `GET /users` | 200 with `items` and `total`, ordered by Username; 422 for invalid parameters. See below |
| `GET /users/{username}` | 200, or 404. Letter case is ignored |
| `PUT /users/{username}` | Replaces `email`, `firstname` and `lastname`, all required: 200, 404, 409 or 422 |
| `PATCH /users/{username}` | Changes only the fields sent: 200, 404, 409 or 422 |
| `DELETE /users/{username}` | Deletes permanently: 204, or 404 |
| `GET /health/live` | 200 while the process runs; never contacts the database |
| `GET /health/ready` | 200, or 503 while the database is unreachable |
| `GET /metrics` | Request counts and durations in the Prometheus text format. See below |
| `GET /docs` | Swagger UI |

`GET /users` takes these optional parameters:

| Parameter | Meaning |
|---|---|
| `limit` | Page size, 1 to 100. Default `20` |
| `offset` | Number of Users to skip. Default `0` |
| `search` | Keeps Users whose Username, Email, first name or last name contains this text, ignoring letter case |

`GET /metrics` publishes `http_requests_total` by `method`, `route` and `status`, and the
`http_request_duration_seconds` histogram by `method` and `route`. `route` is the template, such
as `/users/{username}`, or `unmatched`; a non-standard `method` is `other`. The numbers start from
zero when the application starts.

## Run it in a VM

Needs only [Vagrant](https://developer.hashicorp.com/vagrant) and
[VirtualBox](https://www.virtualbox.org/) on the host. From `iac/`:

```sh
vagrant up
```

This creates an Ubuntu 24.04 VM and runs Ansible inside it, which installs Python, `uv` and
PostgreSQL 16, applies the migrations and starts the application as the `userapi` service. It ends
by printing the Live and Ready results, and fails if either check fails. Then open
<http://localhost:8080/docs> on the host.

The VM runs the code from this folder. After changing it on the host:

```sh
vagrant ssh -c 'sudo systemctl restart userapi'
vagrant provision    # instead, if dependencies or migrations changed too
```

The database password, `userapi-dev-only`, is a development default, not a secret. To use another,
set `DB_PASSWORD` for `vagrant up` and for every later `vagrant provision`; without it,
provisioning puts the default back.

Tested on an ARM Mac with VirtualBox 7.2 and Vagrant 2.4.9; not tested on an Intel computer. Once in four tries,
`sudo reboot` inside the VM shut it down but never started it again (cause unknown); `vagrant halt -f`
then `vagrant up` recovers it.

## Test it

From `userapi/`, with PostgreSQL running as above:

```sh
uv run pytest          # all tests; fails below 85% coverage
uv run ruff check      # lint
uv run ruff format --check
uv run mypy            # types
```

Tests use the `userapi_test` database, which they create if missing, never the development one.
To use another server, set `TEST_DATABASE_URL`; the database name must end in `_test`.
Add `--no-cov` when running a single test file.

GitHub Actions runs these checks on every pull request and every push to `main`
([workflow](.github/workflows/ci.yml)). It also checks the locked dependencies for known
vulnerabilities:

```sh
uv export --locked --no-emit-project --output-file /tmp/requirements.txt
uvx pip-audit@2.10.1 --require-hashes --disable-pip -r /tmp/requirements.txt
```

It also checks the VM and provisioning files, without starting a VM. With Vagrant and uv on the host:

```sh
cd iac
alias ansible-tools='uv run --no-project --python 3.13 --with ansible==15.1.0 --with ansible-lint==26.11.1'
ansible-tools ansible-lint --offline --profile production playbooks
ansible-tools ansible-playbook --inventory localhost, --syntax-check playbooks/run.yml
vagrant validate --ignore-provider
```

GitLab CI is a second platform that runs lint, type checks and tests only, on merge requests and on the
default branch ([pipeline](.gitlab-ci.yml)). GitLab receives the code through a second
Git remote, over SSH, so the project stores no access token:

```sh
git remote add gitlab git@gitlab.com:<namespace>/<project>.git
git push gitlab main
```

## For teammates: the contract

What a Docker image or Kubernetes deployment can rely on. **It will not change without telling the
team.**

| Item | Value |
|---|---|
| Runtime | Python 3.12, dependencies locked with `uv` 0.10.9 |
| Working directory | `userapi/` |
| Install (runtime only) | `uv sync --locked --no-dev` |
| Migrate | `uv run alembic upgrade head` |
| Start | `uv run python -m userapi` |
| Port | `3000` by default, on all interfaces |
| Setting `DATABASE_URL` | Required. `postgresql+psycopg://user:password@host:5432/database` |
| Setting `PORT` | Optional, `1` to `65535`. Default `3000` |
| PostgreSQL version | 16 everywhere |
| Live check | `GET /health/live`: 200 while the process runs; never contacts the database |
| Ready check | `GET /health/ready`: 200, or 503 while the database is unreachable |
| Metrics | `GET /metrics`, Prometheus text format |
| API documentation | `GET /docs` |

- Settings are read from environment variables only. An invalid one stops both migrate and start.
- The application starts without a database: it is then Live but not Ready.
- **Ready does not check the migrations.** On a database that has not been migrated it answers 200
  while `/users` answers 500, so run the migration before starting the application.
- A plain `uv run` installs the development tools again. In an image built with `--no-dev`, use
  `uv run --no-dev` for the migrate and start commands.

**The application has no access control. Do not expose it publicly.**

## AI usage

As DSTI policy requires: Claude Code (Anthropic's AI coding assistant) was used to plan the work and
to write the application, its tests, the CI pipelines, the VM provisioning and this documentation.
