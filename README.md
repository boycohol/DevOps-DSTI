# DevOps-DSTI

A User API with PostgreSQL storage.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/) and PostgreSQL 16. For example, with Docker:

```sh
docker run -d --name userapi-postgres -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=userapi -e POSTGRES_PASSWORD=userapi -e POSTGRES_DB=userapi postgres:16
```

The commands below run from `userapi/`. The password is a development default.

```sh
uv sync --locked
export DATABASE_URL=postgresql+psycopg://userapi:userapi@localhost:5432/userapi
uv run alembic upgrade head    # create or update the tables
uv run python -m userapi
```

| Setting | Meaning |
|---|---|
| `DATABASE_URL` | Required. `postgresql+psycopg://user:password@host:5432/database` |
| `PORT` | Port to listen on. Default `3000` |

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

The application has no access control and listens on all interfaces. Do not expose it publicly.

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

## Check it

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
