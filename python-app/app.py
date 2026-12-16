import logging
import os
import signal
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from flask import Flask, jsonify, request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

APP_VERSION = "2.0"
MAX_COMPUTE_SECONDS = 15.0
DEFAULT_COMPUTE_SECONDS = 5.0

_running = True


def _handle_signal(signum, _frame):
    global _running
    logger.info("Received signal %s, shutting down...", signum)
    _running = False


def calculate_primes_for(duration_seconds):
    start = time.perf_counter()
    count = 0
    candidate = 2
    while (time.perf_counter() - start) < duration_seconds:
        is_prime = True
        limit = int(candidate**0.5) + 1
        for divisor in range(2, limit):
            if candidate % divisor == 0:
                is_prime = False
                break
        if is_prime:
            count += 1
        candidate += 1
    return count, candidate - 1


@app.route("/api/message", methods=["GET"])
def api_message():
    return jsonify(
        {
            "message": "Hello from Python! This is now version 2.0",
            "application": "Kubernetes homework",
        }
    )


@app.route("/api/info", methods=["GET"])
def api_info():
    return jsonify(
        {
            "hostname": socket.gethostname(),
            "version": APP_VERSION,
        }
    )


@app.route("/api/compute", methods=["GET"])
def api_compute():
    raw_seconds = request.args.get("seconds", default=str(DEFAULT_COMPUTE_SECONDS))
    try:
        seconds = float(raw_seconds)
    except ValueError:
        return jsonify({"error": "Invalid 'seconds' query parameter"}), 400

    if seconds <= 0:
        seconds = 0.1
    seconds = min(seconds, MAX_COMPUTE_SECONDS)

    start = time.perf_counter()
    prime_count, _ = calculate_primes_for(seconds)
    elapsed = round(time.perf_counter() - start, 2)

    return jsonify(
        {
            "hostname": socket.gethostname(),
            "execution_time": elapsed,
            "calculation": "prime numbers",
            "result": prime_count,
        }
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


def _send_compute_request(backend_url, compute_duration):
    url = f"{backend_url.rstrip('/')}/api/compute"
    try:
        response = requests.get(
            url,
            params={"seconds": compute_duration},
            timeout=MAX_COMPUTE_SECONDS + 10,
        )
        response.raise_for_status()
        data = response.json()
        return (
            f"status={response.status_code} "
            f"host={data.get('hostname')} "
            f"time={data.get('execution_time')}s "
            f"result={data.get('result')}"
        )
    except requests.RequestException as exc:
        return f"error={exc}"


def run_load_generator():
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    backend_url = os.environ["BACKEND_URL"]
    request_interval = float(os.environ["REQUEST_INTERVAL"])
    compute_duration = float(os.environ["COMPUTE_DURATION"])
    concurrent_requests = int(os.environ["CONCURRENT_REQUESTS"])

    logger.info(
        "Starting load-generator: BACKEND_URL=%s, REQUEST_INTERVAL=%ss, "
        "COMPUTE_DURATION=%ss, CONCURRENT_REQUESTS=%d",
        backend_url,
        request_interval,
        compute_duration,
        concurrent_requests,
    )

    batch = 0
    while _running:
        batch += 1
        logger.info("Starting batch #%d (%d concurrent requests)", batch, concurrent_requests)
        with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
            futures = [
                executor.submit(_send_compute_request, backend_url, compute_duration)
                for _ in range(concurrent_requests)
            ]
            for idx, future in enumerate(as_completed(futures), start=1):
                logger.info("Batch #%d request %d/%d: %s", batch, idx, concurrent_requests, future.result())

        if _running and request_interval > 0:
            time.sleep(request_interval)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "server").strip().lower()
    if mode == "server":
        logger.info("Starting Flask server on port 5000 (version=%s)", APP_VERSION)
        app.run(host="0.0.0.0", port=5000)
    elif mode == "load-generator":
        run_load_generator()
    else:
        logger.error("Unknown APP_MODE: '%s'. Expected 'server' or 'load-generator'.", mode)
        sys.exit(1)
