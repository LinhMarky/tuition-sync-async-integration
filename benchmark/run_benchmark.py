"""Run the tuition benchmark against the Docker Compose demo."""

import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmark" / "results"
REQUEST_TIMEOUT = 10
WORKERS = 20
LOAD_COUNT = 50
LOAD_DELAY_MS = 300
OUTAGE_COUNT = 5

DETAIL_COLUMNS = (
    "experiment", "mode", "request_id", "student_code", "course_code", "amount",
    "academic_attempt_id", "http_status", "academic_status", "dispatch_success",
    "finance_processed", "sent_at", "response_at", "received_at", "processed_at",
    "academic_response_ms", "client_response_ms", "queue_wait_ms", "end_to_end_ms",
    "error_message",
)

SUMMARY_COLUMNS = (
    "Experiment", "Mode", "Total Requests", "Success Rate %", "Data Loss %",
    "Avg Academic Response ms", "P95 Academic Response ms", "Max Academic Response ms",
    "Avg Queue Wait ms", "Avg End-to-End ms",
)


def http(method, url, payload=None, timeout=REQUEST_TIMEOUT):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)

    status = None
    try:
        try:
            response = urlopen(request, timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            status = response.code
            body = response.read()
        return status, json.loads(body) if body else None, ""
    except (OSError, HTTPException, ValueError) as error:
        return status, None, str(error)


def require_json(method, url, expected_status, payload=None):
    status, body, error = http(method, url, payload)
    if status != expected_status or not isinstance(body, dict):
        raise RuntimeError(f"{method} {url} returned {status or 'no HTTP response'}: {error or body}")
    return body


def reset(academic):
    body = require_json("DELETE", f"{academic}/reset", 200)
    if body.get("financeReset") is not True:
        raise RuntimeError("Academic reset succeeded but Finance did not reset")


def set_delay(finance, delay):
    body = require_json("POST", f"{finance}/config", 200, {"processingDelayMs": delay})
    if body.get("processingDelayMs") != delay:
        raise RuntimeError(f"Finance did not apply the requested {delay} ms delay")


def load_samples():
    path = ROOT / "mock-data" / "sample_enrollments.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    samples = {}
    for record in records:
        if record["amount"] > 0:
            samples.setdefault(record["requestId"], record)
    if not samples:
        raise RuntimeError("The dataset has no valid tuition records")
    return list(samples.values())


def send_one(academic, experiment, mode, payload):
    started = time.perf_counter()
    status, body, error = http("POST", f"{academic}/tuitions/{mode.lower()}", payload)
    client_ms = round((time.perf_counter() - started) * 1000, 2)
    attempt = body if isinstance(body, dict) else {}
    academic_status = attempt.get("academicStatus")
    if mode == "SYNC":
        success = status in (200, 201) and academic_status == "COMPLETED"
    else:
        success = status == 202 and academic_status == "QUEUED"
    detail = attempt.get("errorMessage") or attempt.get("detail") or error
    if not success and not detail:
        detail = f"Unexpected submission response (HTTP {status})"

    return {
        "experiment": experiment,
        "mode": mode,
        "request_id": payload["requestId"],
        "student_code": payload["studentCode"],
        "course_code": payload["courseCode"],
        "amount": payload["amount"],
        "academic_attempt_id": attempt.get("id"),
        "http_status": status,
        "academic_status": academic_status,
        "dispatch_success": success,
        "finance_processed": None,
        "sent_at": attempt.get("sentAt"),
        "response_at": attempt.get("responseAt"),
        "academic_response_ms": attempt.get("academicResponseMs"),
        "client_response_ms": client_ms,
        "error_message": detail,
    }


def send_batch(academic, samples, experiment, mode, count):
    print(f"{experiment} {mode}: submitting {count} requests, up to {WORKERS} at a time", flush=True)
    prefix = f"bench-{experiment.lower()}-{mode.lower()}-{uuid4().hex}"
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        jobs = []
        for index in range(count):
            payload = dict(samples[index % len(samples)], requestId=f"{prefix}-{index + 1:02d}")
            jobs.append(pool.submit(send_one, academic, experiment, mode, payload))
        return [job.result() for job in jobs]


def collect_invoices(finance, rows, timeout, wait_mode=None):
    expected = {row["request_id"]: row["mode"] for row in rows}
    waiting_for = {key for key, mode in expected.items() if wait_mode is None or mode == wait_mode}
    found = {}
    finance_seen = False
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        budget = deadline - time.monotonic()
        status, invoices, _ = http("GET", f"{finance}/tuitions", timeout=min(5, max(0.01, budget)))
        if status == 200 and isinstance(invoices, list):
            finance_seen = True
            for invoice in invoices:
                request_id = invoice.get("requestId")
                if (
                    request_id in expected
                    and invoice.get("sourceMode") == expected[request_id]
                    and invoice.get("status") == "PROCESSED"
                ):
                    found[request_id] = invoice
            if waiting_for.issubset(found):
                break
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(0.5, remaining))

    for row in rows:
        invoice = found.get(row["request_id"])
        row["finance_processed"] = invoice is not None if finance_seen else None
        if invoice is not None:
            row.update(
                received_at=invoice.get("receivedAt"),
                processed_at=invoice.get("processedAt"),
                queue_wait_ms=invoice.get("queueWaitMs"),
                end_to_end_ms=invoice.get("endToEndMs"),
            )

    print(f"Finance invoices observed: {len(found)}/{len(rows)}", flush=True)


def compose(*arguments):
    command = ["docker", "compose", *arguments]
    print(" ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True, timeout=60)


def run_outage(academic, finance, samples, rows, poll_timeout):
    outage_rows = []
    try:
        compose("stop", "finance-service")
        overview = require_json("GET", f"{academic}/overview", 200)
        if overview.get("financeOnline") is not False:
            raise RuntimeError("Finance is still reachable after Compose stopped it. Check the Compose project and URLs.")
        for mode in ("SYNC", "ASYNC"):
            batch = send_batch(academic, samples, "Outage", mode, OUTAGE_COUNT)
            outage_rows.extend(batch)
            rows.extend(batch)
        compose("restart", "rabbitmq")
    finally:
        compose("start", "finance-service")
    collect_invoices(finance, outage_rows, poll_timeout, wait_mode="ASYNC")


def metric(rows, field, calculate):
    values = [row[field] for row in rows if row.get(field) is not None]
    return calculate(values) if values else None


def percentile95(values):
    rank = (95 * len(values) + 99) // 100
    return sorted(values)[rank - 1]


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["experiment"], row["mode"]), []).append(row)
    summary = []
    for (experiment, mode), group in groups.items():
        total = len(group)
        success = 100 * sum(row["dispatch_success"] for row in group) / total
        observed = [row["finance_processed"] for row in group]
        loss = None if None in observed else 100 * observed.count(False) / total
        values = (
            success, loss,
            metric(group, "academic_response_ms", statistics.mean),
            metric(group, "academic_response_ms", percentile95),
            metric(group, "academic_response_ms", max),
            metric(group, "queue_wait_ms", statistics.mean),
            metric(group, "end_to_end_ms", statistics.mean),
        )
        summary.append((experiment, mode, total, *(None if value is None else f"{value:.2f}" for value in values)))
    return summary


def write_results(rows, notes, poll_timeout):
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "benchmark_details.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=DETAIL_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    summary = summarize(rows)
    with (RESULTS / "benchmark_summary.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(SUMMARY_COLUMNS)
        writer.writerows(summary)

    alignment = [":---", ":---"] + ["---:"] * (len(SUMMARY_COLUMNS) - 2)
    lines = [
        "# Tuition integration benchmark", "",
        f"Load uses {LOAD_COUNT} requests per mode, up to {WORKERS} workers, and a {LOAD_DELAY_MS} ms Finance delay.",
        f"Outage, when enabled, uses {OUTAGE_COUNT} requests per mode. Invoice polling is bounded to {poll_timeout:g} s.", "",
        "| " + " | ".join(SUMMARY_COLUMNS) + " |",
        "| " + " | ".join(alignment) + " |",
    ]
    for entry in summary:
        lines.append("| " + " | ".join("—" if value is None else str(value) for value in entry) + " |")
        loss = "unknown" if entry[4] is None else f"{entry[4]}%"
        print(f"{entry[0]} {entry[1]}: dispatch success {entry[3]}%, data loss {loss}")
    lines.extend([
        "", "- Success rate counts Academic responses of SYNC completed or ASYNC queued.",
        "- Data loss counts request IDs without a processed Finance invoice at the end of polling.",
        "- Academic timings use the service's recorded response duration. P95 uses the nearest rank.",
        "- Finance averages use processed invoices. Blank CSV cells and dashes indicate unavailable values.",
    ])
    if notes:
        lines.extend(["", "## Run notes", "", *(f"- {note}" for note in notes)])
    (RESULTS / "benchmark_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Results saved to {RESULTS.relative_to(ROOT).as_posix()}/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--academic-url", default="http://localhost:8081")
    parser.add_argument("--finance-url", default="http://localhost:8082")
    parser.add_argument("--poll-timeout", type=float, default=90, metavar="SECONDS")
    parser.add_argument("--with-outage", action="store_true", help="Stop Finance and restart RabbitMQ in Compose")
    args = parser.parse_args()
    if not 0 < args.poll_timeout < float("inf"):
        parser.error("--poll-timeout must be finite and positive")

    academic = args.academic_url.rstrip("/") + "/api/academic"
    finance = args.finance_url.rstrip("/") + "/api/finance"
    rows = []
    notes = []
    needs_delay_reset = False
    try:
        samples = load_samples()
        reset(academic)
        needs_delay_reset = True
        set_delay(finance, LOAD_DELAY_MS)
        for mode in ("SYNC", "ASYNC"):
            if mode == "ASYNC":
                reset(academic)
            batch = send_batch(academic, samples, "Load", mode, LOAD_COUNT)
            rows.extend(batch)
            collect_invoices(finance, batch, args.poll_timeout)
        set_delay(finance, 0)
        needs_delay_reset = False
        if args.with_outage:
            run_outage(academic, finance, samples, rows, args.poll_timeout)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        notes.append(str(error))
    except KeyboardInterrupt:
        notes.append("Benchmark interrupted")
    finally:
        if needs_delay_reset:
            try:
                set_delay(finance, 0)
            except RuntimeError as error:
                notes.append(f"Could not restore the Finance delay: {error}")

    for row in rows:
        expected_outage_failure = row["experiment"] == "Outage" and row["mode"] == "SYNC"
        expected_success = not expected_outage_failure
        if (
            row["dispatch_success"] != expected_success
            or row["finance_processed"] is not expected_success
            or (expected_outage_failure and row["http_status"] != 503)
        ):
            notes.append("Some responses or invoice counts differed from the expected demo outcome.")
            break
    if rows:
        write_results(rows, notes, args.poll_timeout)
    for note in notes:
        print(f"Benchmark: {note}")
    return 1 if notes else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
