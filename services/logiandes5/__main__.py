import argparse
import logging
import os

from .telemetry import JsonLogFormatter, configure_tracing


def main():
    parser = argparse.ArgumentParser(prog="logiandes5")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("api")
    sub.add_parser("relay")
    consumer = sub.add_parser("consumer")
    consumer.add_argument("role", choices=["saga", "credito", "despacho", "rastreo", "facturacion", "notificaciones"])
    create = sub.add_parser("create")
    create.add_argument("--count", type=int, default=10)
    create.add_argument("--rate", type=float, default=0)
    create.add_argument("--fail-every", type=int, default=10)
    create.add_argument("--fail-credit-every", type=int, default=0)
    create.add_argument("--batch-size", type=int, default=1)
    args = parser.parse_args()
    service_name = os.getenv("OTEL_SERVICE_NAME") or (
        f"logiandes-{args.action}-{os.getenv('SERVICE_ROLE') or getattr(args, 'role', 'default')}"
    )
    configure_tracing(service_name)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    if args.action == "api":
        from .api import serve

        serve()
    elif args.action == "relay":
        from .relay import run_relay

        run_relay()
    elif args.action == "consumer":
        from .consumer import consume

        consume(args.role)
    elif args.action == "create":
        if args.count <= 0 or args.rate < 0 or not 1 <= args.batch_size <= 100:
            parser.error("count positivo y rate no negativo")
        from .producer import make_orders

        make_orders(args.count, args.rate, args.fail_every, args.fail_credit_every, args.batch_size)


if __name__ == "__main__":
    main()
