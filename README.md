# DevOps-DSTI

A User API with PostgreSQL storage: a small directory of people that can be created, listed,
searched, changed and deleted. It is the subject of a DSTI DevOps project.

- Python 3.12, FastAPI, SQLAlchemy and Alembic, with Swagger UI and Prometheus metrics
- Tests against a real PostgreSQL 16
- CI on GitHub Actions and GitLab CI
- One Ubuntu VM, built by Vagrant and provisioned by Ansible
- A Docker image on Docker Hub, and a Docker Compose file that starts the application with its database
- Kubernetes manifests for Minikube, with PostgreSQL on a persistent volume

## Work performed

| Step | What was built | Where |
|---|---|---|
| 1. Application | A User API with PostgreSQL storage: create, list, search, fetch, replace, change and delete Users. Live and Ready health checks, Swagger UI, Prometheus metrics. 165 tests at four levels (unit, configuration, connection, API), 98.91% coverage | [`userapi/`](userapi) |
| 2. CI | GitHub Actions: lint and types, tests, dependency audit, VM files, Docker image, Kubernetes manifests. GitLab CI: lint, types and tests | [`ci.yml`](.github/workflows/ci.yml), [`.gitlab-ci.yml`](.gitlab-ci.yml) |
| 3. VM | One Ubuntu 24.04 VM built by Vagrant. Ansible installs Python, `uv` and PostgreSQL 16, runs the application from the synced folder and checks its health | [`iac/`](iac) |
| 4. Docker image | A two-stage image that runs as an unprivileged user and holds no tests, source tree or build tools. A `.dockerignore` lets in only what the image needs. Pushed to Docker Hub | [`Dockerfile`](userapi/Dockerfile), [`.dockerignore`](userapi/.dockerignore) |
| 5. Kubernetes | Minikube: Deployments and Services for the application and PostgreSQL, a PersistentVolume and PersistentVolumeClaim for the data, migrations before each start | [`k8s/`](k8s) |
| 6. Report | This README, with screenshots in `image/` | |

Bonus tasks:

- **Different language:** Python, with PostgreSQL, instead of the Node.js lab application.
- **More API methods:** search and paging, full and partial updates, and `/metrics`.
- **More tests:** 165 tests, including the database going down, freezing and coming back.
- **Swagger UI** at `/docs`.
- **A second CI platform:** GitLab CI, next to GitHub Actions.
- **Docker Compose:** [`docker-compose.yaml`](docker-compose.yaml) starts the database, runs the migrations, then starts the application.
- **More Kubernetes:** a namespace, a Secret, liveness and readiness probes on Live and Ready, resource requests and limits,
  a non-root and read-only container, and init containers that wait for PostgreSQL and migrate it.
- **Metrics:** request counts and durations at `/metrics`, in the format Prometheus reads.

Not done: Istio, and a Prometheus server or Grafana to collect the metrics.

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

## Run it with Docker

Needs only [Docker](https://docs.docker.com/get-docker/). The commands run from the repository root.

The image is on Docker Hub: **<https://hub.docker.com/r/vuvietlinh98/userapi>**

### With Docker Compose

```sh
docker compose up --build --detach --wait
```

This builds the image, starts PostgreSQL 16, runs the migrations once, then starts the application.
It returns when the application is healthy. Open <http://localhost:3000/docs>.

```sh
docker compose ps -a        # db and app healthy, migrate exited with 0
docker compose logs app
docker compose down         # stop; the data stays in the db-data volume
docker compose down --volumes   # stop and erase the data
```

To run the image from Docker Hub instead of building it, set `USERAPI_IMAGE`:

```sh
USERAPI_IMAGE=docker.io/vuvietlinh98/userapi:0.1.0 docker compose up --detach --wait
```

### With Docker alone

```sh
docker build -t userapi:local userapi
docker network create userapi
docker run -d --name userapi-db --network userapi -e POSTGRES_USER=userapi \
  -e POSTGRES_PASSWORD=userapi-dev-only -e POSTGRES_DB=userapi postgres:16
# Wait a few seconds for PostgreSQL to start, then migrate and start the application:
docker run --rm --network userapi \
  -e DATABASE_URL=postgresql+psycopg://userapi:userapi-dev-only@userapi-db:5432/userapi \
  userapi:local alembic upgrade head
docker run -d --name userapi --network userapi -p 127.0.0.1:3000:3000 \
  -e DATABASE_URL=postgresql+psycopg://userapi:userapi-dev-only@userapi-db:5432/userapi \
  userapi:local
```

Remove them with `docker rm -f userapi userapi-db` and `docker network rm userapi`.

### What is in the image

| Item | Value |
|---|---|
| Base | `python:3.12-slim-trixie`, pinned by digest, in both stages |
| Holds | The locked runtime packages and the application in `/app/.venv`, plus `alembic.ini` and `migrations/` |
| Leaves out | Tests, source tree, `uv`, development tools, caches, `.env` files |
| User | `userapi`, uid and gid `10001`; it cannot write to `/app` |
| Start | `python -m userapi` (the default command) |
| Migrate | `alembic upgrade head`, run before the application, with the same `DATABASE_URL` |
| Health check | `GET /health/live` every 10 seconds |

### Push it to Docker Hub

The image is published under the `vuvietlinh98` account. To publish your own copy, use your account name instead:

```sh
docker login
docker build -t vuvietlinh98/userapi:0.1.0 -t vuvietlinh98/userapi:latest userapi
docker push vuvietlinh98/userapi:0.1.0
docker push vuvietlinh98/userapi:latest
```

The Docker Hub repository must be public, because Minikube downloads the image without a login.
The tag `0.1.0` is the version in [`pyproject.toml`](userapi/pyproject.toml).
[`docs/docker-image-guide.docx`](docs/docker-image-guide.docx) explains each step of building the image.

## Run it on Kubernetes

Needs [Minikube](https://minikube.sigs.k8s.io/docs/start/) and `kubectl`. The manifests in
[`k8s/`](k8s) create:

| Resource | Name | Purpose |
|---|---|---|
| Namespace | `userapi` | Holds everything below, except the PersistentVolume |
| Secret | `userapi-db` | Database password and address. Development defaults, as in the VM |
| PersistentVolume | `userapi-postgres` | 1 GiB folder on the Minikube node, `/data/userapi-postgres`. Kept when the claim is deleted |
| PersistentVolumeClaim | `postgres-data` | PostgreSQL's claim on that volume |
| Deployment | `postgres` | PostgreSQL 16, one Pod, data on the claim |
| Service | `postgres` | `postgres:5432`, inside the cluster only |
| Deployment | `userapi` | Two Pods. Each waits for PostgreSQL and migrates it, then starts. Liveness probe on Live, readiness probe on Ready |
| Service | `userapi` | NodePort, port 80 to the application's 3000 |

The manifests run `vuvietlinh98/userapi:0.1.0` from Docker Hub. To run another copy, change `newName` in
[`k8s/kustomization.yaml`](k8s/kustomization.yaml). Then:

```sh
minikube start --driver=docker --memory=4g --cpus=2
kubectl apply -k k8s
kubectl get pods -n userapi --watch    # until postgres and both userapi Pods are 1/1 Running
kubectl get deployments,services,pv,pvc -n userapi
minikube service userapi -n userapi --url
```

Docker Desktop must have more than 4 GB of memory (Settings, Resources); its limit can be 2 GB by default.
The last command prints an address such as `http://127.0.0.1:51234`; add `/docs` to it. With
Minikube's Docker driver on Windows or macOS it keeps a tunnel open, so leave that terminal running.
`kubectl port-forward -n userapi service/userapi 8081:80` is an alternative: then open
<http://localhost:8081/docs>.

To try the manifests before pushing, load a local build into Minikube under the same name:

```sh
docker build -t docker.io/vuvietlinh98/userapi:0.1.0 userapi
minikube image load docker.io/vuvietlinh98/userapi:0.1.0
```

Show that the data survives and that Ready controls the traffic:

```sh
kubectl delete pod -n userapi -l app.kubernetes.io/name=postgres   # a new Pod takes over the same data
kubectl scale deployment/postgres -n userapi --replicas=0          # userapi Pods become 0/1, not restarted
kubectl scale deployment/postgres -n userapi --replicas=1          # and 1/1 again
```

Remove everything with `kubectl delete -k k8s`. The data stays on the node; erase it with
`minikube ssh -- sudo rm -rf /data/userapi-postgres`.

Tested on Minikube 1.39 (Kubernetes 1.37, Docker driver) on Windows 11: the claim binds, both Pods
migrate and start, Users survive a new PostgreSQL Pod, and the application Pods leave the Service
while PostgreSQL is stopped. The screenshots are in [step 5](#step-5-kubernetes).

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
cd ../iac
alias ansible-tools='uv run --no-project --python 3.13 --with ansible==15.1.0 --with ansible-lint==26.11.1'
ansible-tools ansible-lint --offline --profile production playbooks
ansible-tools ansible-playbook --inventory localhost, --syntax-check playbooks/run.yml
vagrant validate --ignore-provider
```

It also builds the Docker image, starts it with Docker Compose and checks Live, Ready and a User round
trip, then checks that the image runs unprivileged without the tests or `uv`. From the repository root:

```sh
docker compose up --build --detach --wait
curl --fail http://localhost:3000/health/ready
docker compose down --volumes
```

Finally, it checks the Kubernetes manifests against the Kubernetes schemas, without a cluster:

```sh
kubectl kustomize k8s | docker run --rm -i ghcr.io/yannh/kubeconform:v0.7.0 -strict -summary
```

GitLab CI is a second platform that runs lint, type checks and tests only, on merge requests and on the
default branch ([pipeline](.gitlab-ci.yml)). GitLab receives the code through a second
Git remote, over SSH, so the project stores no access token:

```sh
git remote add gitlab git@gitlab.com:<namespace>/<project>.git
git push gitlab main
```

## The work, step by step

Screenshots of steps 1 to 5, in the order they can be reproduced.

### Step 1: the application

#### 1.1 The API in Swagger UI

The application runs locally and `/docs` lists every operation.

![Swagger UI listing the health, users and metrics operations](image/swagger_ui.png)

#### 1.2 Invalid input is refused

Creating a User with an invalid email answers 422 and says why.

![Swagger UI request to create a User with an invalid email](image/create_user_1.png)

![422 response: an email address must have an @-sign](image/result_create_user_1.png)

#### 1.3 A valid User is created

The same operation with valid fields answers 201.

![Swagger UI request to create the User testuser](image/create_user_2.png)

![201 response with the new User and its timestamps](image/result_create_user_2.png)

#### 1.4 Tests and coverage

`uv run pytest`: 165 tests pass with 98.91% coverage.

![pytest output: 165 passed, coverage 98.91%](image/test_run.png)

### Step 2: continuous integration

#### 2.1 The pipeline passes

All four GitHub Actions jobs succeed on `main`.

![GitHub Actions run with four successful jobs](image/github_passed_4.png)

#### 2.2 A broken test is caught

A test was broken on purpose in a pull request, and the Tests job failed.

![CI run list with one failed and one passed run](image/github_1_passed_1_failed.png)

![Failed run: the Tests job is red, lint and audit are green](image/github_failed.png)

#### 2.3 The broken change is not merged

The pull request was closed and its branch deleted.

![Pull request closed without merging and branch deleted](image/github_close_and_delete_PR.png)

#### 2.4 Broken VM files are caught

A second pull request broke the `Vagrantfile` and playbooks on purpose; only the Infrastructure files job failed.

![Run where only the Infrastructure files job failed](image/failed_vm_files.png)

#### 2.5 GitLab CI

The same code passes lint, type checks and tests on GitLab.

![GitLab commit page showing a passed pipeline](image/gitlab_passed.png)

### Step 3: the virtual machine

#### 3.1 One command builds it

`vagrant up` provisions the VM and ends with Live and Ready both answering 200.

![vagrant up output: Live 200, Ready 200, changed=13](image/vagrant_up_result.png)

#### 3.2 Provisioning is idempotent

Running `vagrant provision` again changes nothing.

![vagrant provision output: changed=0](image/vagrant_provision_result.png)

#### 3.3 Use the API from the host

A User is created through <http://localhost:8080/docs>.

![Swagger UI on port 8080: User anh created with status 201](image/vagrant_create_user_201.png)

#### 3.4 Data survives a reload

After reloading the VM, the User is still there.

![Browser showing the User anh returned by the VM](image/vagrant_reload_user_200.png)

#### 3.5 Live and Ready without the database

With PostgreSQL stopped, the application stays Live but is not Ready. Once PostgreSQL starts again, it is Ready.

![PostgreSQL stopped: /health/live answers 200](image/vagrant_stop_db_live.png)

![PostgreSQL stopped: /health/ready answers 503](image/vagrant_stop_db_not_ready.png)

![PostgreSQL started: /health/ready answers 200](image/vagrant_start_db_ready.png)

#### 3.6 Code changes reach the VM

A temporary edit on the host shows up after `sudo systemctl restart userapi`: Live answers `live-test`.

![/health/live answering live-test after the restart](image/vagrant_change_live-test.png)

### Step 4: the Docker image

#### 4.1 The image builds

`docker build` runs both stages and names the image.

![docker build output ending with the image named](image/docker_build.png)

#### 4.2 Docker Compose starts everything

`docker compose up --build --detach --wait`, then `docker compose ps -a`: the database and the application are
healthy, and the migrations exited with 0.

![docker compose ps: db and app healthy, migrate exited 0](image/docker_compose_up.png)

#### 4.3 Use the API in the container

A User is created through <http://localhost:3000/docs>.

![Swagger UI on port 3000: a User created with status 201](image/docker_compose_swagger.png)

#### 4.4 The image is on Docker Hub

`docker push` sends both tags, and the repository page shows them.

![docker push output for the tags 0.1.0 and latest](image/docker_push.png)

![Docker Hub repository page for userapi](image/dockerhub_repo.png)

The repository is public, so anyone can download the image without an account.

![Docker Hub repository list: vuvietlinh98/userapi is Public](image/dockerhub_public.png)

#### 4.5 CI builds and checks the image

The Docker image and Kubernetes manifests jobs pass, next to the four earlier ones.

![GitHub Actions run with six successful jobs](image/github_passed_6.png)

### Step 5: Kubernetes

#### 5.1 Minikube runs

![minikube start output](image/minikube_start.png)

#### 5.2 The manifests apply

`kubectl apply -k k8s` creates the namespace, Secret, volume, claim, Deployments and Services.

![kubectl apply -k k8s output](image/k8s_apply.png)

PostgreSQL is ready first. Each application Pod waits for it, runs the migrations, then starts.

![kubectl get pods --watch: postgres ready first, then both userapi Pods](image/k8s_pods_starting.png)

#### 5.3 Every resource is up

`kubectl get deployments,pods,services,pv,pvc -n userapi`: the claim is Bound, and the three Pods are 1/1 Running.

![kubectl get output: Deployments, Pods, Services, PV and PVC](image/k8s_resources.png)

#### 5.4 Use the API in the cluster

A User is created through the address that `minikube service userapi -n userapi --url` prints.

![Swagger UI through Minikube: a User created with status 201](image/k8s_swagger.png)

#### 5.5 Data survives a new PostgreSQL Pod

After `kubectl delete pod -n userapi -l app.kubernetes.io/name=postgres`, the User is still there.

![The User returned after PostgreSQL's Pod was replaced](image/k8s_data_survives.png)

#### 5.6 Not Ready without the database

With PostgreSQL scaled to 0, the application Pods are 0/1 and leave the Service, but are not restarted.

![kubectl get pods: userapi Pods 0/1 Running with 0 restarts](image/k8s_db_down_not_ready.png)

## For teammates: the contract

What a Docker image or Kubernetes deployment can rely on. **It will not change without telling the
team.**

| Item | Value |
|---|---|
| Runtime | Python 3.12, dependencies locked with `uv` 0.10.9 |
| Working directory | `userapi/` |
| Install (runtime only) | `uv sync --locked --no-dev` |
| Migrate | `uv run --no-dev alembic upgrade head` |
| Start | `uv run --no-dev python -m userapi` |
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
- Keep `--no-dev` on `uv run`: without it, `uv` installs the development tools again.

**The application has no access control. Do not expose it publicly.**

## Links

| Platform | Link |
|---|---|
| GitHub repository | <https://github.com/boycohol/DevOps-DSTI> |
| GitHub Actions runs | <https://github.com/boycohol/DevOps-DSTI/actions> |
| GitLab CI (second platform) | <https://gitlab.com/boycohol/devops-project> |
| Docker Hub image | **<https://hub.docker.com/r/vuvietlinh98/userapi>** |
| Swagger UI, when running | <http://localhost:3000/docs> (local, Docker), <http://localhost:8080/docs> (VM) |

## Repository layout

```text
.github/workflows/ci.yml   GitHub Actions
.gitlab-ci.yml             GitLab CI
userapi/                   the application: src/, test/, migrations/, Dockerfile, .dockerignore
iac/                       Vagrantfile and Ansible playbooks
k8s/                       Kubernetes manifests, applied with kubectl apply -k k8s
docker-compose.yaml        the application with its database, on one machine
docs/                      plan for steps 1 to 3, guide to the Docker image
image/                     screenshots
```

## Authors

| Name | Group | Work |
|---|---|---|
| Vu Viet Linh | 1 | Steps 4 to 6: Docker image, Docker Compose, Kubernetes, report |
| Nguyen Tuan Anh | 1 | Steps 1 to 3: application, tests, CI, VM |
| Tran Dinh Duy | 1 | `<work>` |

## AI usage

As DSTI policy requires: Claude Code (Anthropic's AI coding assistant) was used to plan the work and
to write the application, its tests, the CI pipelines, the VM provisioning and this documentation.
For steps 4 to 6 it also wrote the Dockerfile, the Docker Compose file, the Kubernetes manifests,
their CI checks and the Docker image guide, and tested them.
