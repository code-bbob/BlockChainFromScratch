from __future__ import annotations

import argparse
import sys

import requests


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add a transaction to a blockchain node.",
    )
    parser.add_argument("sender", help="Transaction sender")
    parser.add_argument("receiver", help="Transaction receiver")
    parser.add_argument("amount", type=float, help="Transaction amount (must be > 0)")
    parser.add_argument(
        "--node",
        default="http://127.0.0.1:8001",
        help="Base URL of the node (default: http://127.0.0.1:8001)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10,
        help="Request timeout in seconds (default: 10)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.amount <= 0:
        print("Error: amount must be greater than zero", file=sys.stderr)
        return 1

    node = args.node.rstrip("/")
    payload = {
        "sender": args.sender,
        "receiver": args.receiver,
        "amount": args.amount,
    }

    try:
        response = requests.post(
            f"{node}/transactions",
            json=payload,
            timeout=args.timeout,
        )
    except requests.RequestException as error:
        print(f"Request failed: {error}", file=sys.stderr)
        return 1

    if response.ok:
        data = response.json()
        print(data.get("message", "Transaction submitted"))
        print(f"pending_transactions={data.get('pending_transactions', 'unknown')}")
        return 0

    print(f"Node returned {response.status_code}: {response.text}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
