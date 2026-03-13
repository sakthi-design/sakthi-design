#!/usr/bin/env python3
"""Anna University result portal automation helper.

This script is designed for result-day traffic spikes. It repeatedly checks
portal availability with exponential backoff, and once the portal is stable,
it can optionally submit result form data automatically.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Optional, Tuple

OVERLOAD_MARKERS = (
    "too many users",
    "heavy traffic",
    "service unavailable",
    "temporarily unavailable",
    "gateway timeout",
    "error 503",
)


def build_request(url: str, method: str, payload: Optional[Dict[str, str]]) -> urllib.request.Request:
    """Create a request object with browser-like headers."""
    data = None
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }

    if payload:
        encoded = urllib.parse.urlencode(payload).encode("utf-8")
        data = encoded
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    return urllib.request.Request(url=url, data=data, method=method.upper(), headers=headers)


def is_overloaded(content: str) -> bool:
    lowered = content.lower()
    return any(marker in lowered for marker in OVERLOAD_MARKERS)


def fetch_once(
    url: str,
    timeout: float,
    method: str,
    payload: Optional[Dict[str, str]],
) -> Tuple[int, str]:
    request = build_request(url, method, payload)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8", errors="replace")
        return response.status, body


def wait_for_portal(
    url: str,
    timeout: float,
    max_attempts: int,
    base_delay: float,
    max_delay: float,
    method: str,
    payload: Optional[Dict[str, str]],
) -> Tuple[int, str]:
    """Retry with exponential backoff until portal appears available."""
    attempt = 1
    while True:
        try:
            status, body = fetch_once(url=url, timeout=timeout, method=method, payload=payload)
            if 200 <= status < 300 and not is_overloaded(body):
                print(f"✅ Portal is reachable (HTTP {status}) on attempt {attempt}")
                return status, body
            print(f"⚠️ Attempt {attempt}: HTTP {status} but page looks overloaded. Retrying...")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            print(f"⚠️ Attempt {attempt}: HTTPError {exc.code}. Retrying...")
            if 200 <= exc.code < 300 and not is_overloaded(body):
                return exc.code, body
        except urllib.error.URLError as exc:
            print(f"⚠️ Attempt {attempt}: URLError {exc.reason}. Retrying...")
        except TimeoutError:
            print(f"⚠️ Attempt {attempt}: timeout. Retrying...")

        if max_attempts > 0 and attempt >= max_attempts:
            raise RuntimeError(f"Portal was not stable after {max_attempts} attempts")

        sleep_for = min(max_delay, base_delay * (2 ** (attempt - 1)))
        sleep_for = sleep_for * (0.7 + random.random() * 0.6)  # jitter: 70%-130%
        print(f"   Sleeping for {sleep_for:.1f}s before retry")
        time.sleep(sleep_for)
        attempt += 1


def parse_payload(payload_json: Optional[str]) -> Optional[Dict[str, str]]:
    if not payload_json:
        return None
    parsed = json.loads(payload_json)
    if not isinstance(parsed, dict):
        raise ValueError("--payload-json must be a JSON object")
    return {str(k): str(v) for k, v in parsed.items()}


def write_output(path: Optional[str], content: str) -> None:
    if not path:
        return
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    print(f"Saved response to: {output}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Traffic-safe automation helper for Anna University result portal. "
            "It keeps retrying until the portal responds without overload markers."
        )
    )
    parser.add_argument(
        "--url",
        default="https://aucoe.annauniv.edu/result/",
        help="Result portal URL (default: %(default)s)",
    )
    parser.add_argument("--timeout", type=float, default=20.0, help="Request timeout in seconds")
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=0,
        help="Number of attempts before giving up (0 = infinite)",
    )
    parser.add_argument("--base-delay", type=float, default=2.0, help="Initial backoff delay")
    parser.add_argument("--max-delay", type=float, default=60.0, help="Maximum backoff delay")
    parser.add_argument(
        "--method",
        default="GET",
        choices=["GET", "POST"],
        help="Request method (use POST if your portal expects form submit)",
    )
    parser.add_argument(
        "--payload-json",
        help=(
            "Optional JSON object for POST form fields. Example: "
            "'{\"register_no\":\"123\",\"dob\":\"2002-01-01\"}'"
        ),
    )
    parser.add_argument(
        "--save-html",
        default="result_portal_response.html",
        help="Write last successful HTML response to this path",
    )

    args = parser.parse_args()

    try:
        payload = parse_payload(args.payload_json)
        status, body = wait_for_portal(
            url=args.url,
            timeout=args.timeout,
            max_attempts=args.max_attempts,
            base_delay=args.base_delay,
            max_delay=args.max_delay,
            method=args.method,
            payload=payload,
        )
        write_output(args.save_html, body)
        print("\nPortal ready for use.")
        print(f"Final status: HTTP {status}")
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        return 130
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
