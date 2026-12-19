from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families
from proxy import DatabaseProxy
from sqlalchemy import URL

from userapi.config import Settings
from userapi.main import create_app

REQUESTS = "http_requests_total"
DURATIONS = "http_request_duration_seconds"
ADA = {"username": "ada", "email": "ada@example.com", "firstname": "Ada", "lastname": "Lovelace"}


def samples(client: TestClient, name: str) -> list[tuple[dict[str, str], float]]:
    """Every series of one metric, as the parser of a Prometheus client reads them."""
    response = client.get("/metrics")
    assert response.status_code == 200
    return [
        (sample.labels, sample.value)
        for family in text_string_to_metric_families(response.text)
        for sample in family.samples
        if sample.name == name
    ]


def requests(client: TestClient) -> dict[tuple[str, str, str], float]:
    """Request counts by method, route and status, leaving out reads of the metrics."""
    return {
        (labels["method"], labels["route"], labels["status"]): value
        for labels, value in samples(client, REQUESTS)
        if labels["route"] != "/metrics"
    }


def durations(client: TestClient, method: str, route: str) -> float:
    """How many durations the histogram holds for one method and route."""
    wanted = {"method": method, "route": route}
    counts = samples(client, f"{DURATIONS}_count")
    return sum(value for labels, value in counts if labels == wanted)


def test_metrics_are_published_in_the_prometheus_text_format(client: TestClient) -> None:
    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain; version=")


def test_successful_and_failed_requests_are_counted_apart(client: TestClient) -> None:
    assert requests(client) == {}

    client.post("/users", json=ADA)
    client.post("/users", json=ADA)
    client.post("/users", json={})

    assert requests(client) == {
        ("POST", "/users", "201"): 1,
        ("POST", "/users", "409"): 1,
        ("POST", "/users", "422"): 1,
    }


def test_durations_are_a_histogram_that_each_request_adds_to(client: TestClient) -> None:
    client.get("/users/ada")
    assert durations(client, "GET", "/users/{username}") == 1

    client.get("/users/grace")

    assert durations(client, "GET", "/users/{username}") == 2
    buckets = {
        labels["le"]: value
        for labels, value in samples(client, f"{DURATIONS}_bucket")
        if labels["route"] == "/users/{username}"
    }
    assert buckets["+Inf"] == 2
    [(_, seconds)] = [
        sample
        for sample in samples(client, f"{DURATIONS}_sum")
        if sample[0]["route"] == "/users/{username}"
    ]
    assert seconds > 0


def test_usernames_and_unknown_paths_never_become_series(client: TestClient) -> None:
    for username in ["ada", "grace"]:
        client.get(f"/users/{username}")
        client.delete(f"/users/{username}")
        client.get(f"/{username}")
        client.request(username.upper(), "/users")

    assert requests(client) == {
        ("GET", "/users/{username}", "404"): 2,
        ("DELETE", "/users/{username}", "404"): 2,
        ("GET", "unmatched", "404"): 2,
        ("other", "/users", "405"): 2,
    }
    text = client.get("/metrics").text
    assert "ada" not in text.lower()
    assert "grace" not in text.lower()


def test_the_documentation_is_counted_under_its_own_address(client: TestClient) -> None:
    client.get("/docs")

    assert requests(client) == {("GET", "/docs", "200"): 1}


def test_metrics_stay_available_and_count_errors_while_the_database_is_down(
    proxy: DatabaseProxy, empty_database: URL
) -> None:
    url = empty_database.set(host="127.0.0.1", port=proxy.port)
    app = create_app(Settings(database_url=url.render_as_string(hide_password=False)))
    proxy.stop()

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/users/ada").status_code == 500

        assert requests(client) == {("GET", "/users/{username}", "500"): 1}
        assert durations(client, "GET", "/users/{username}") == 1
