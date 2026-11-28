# Standalone v2: generated with the same transport as pytest 0.1.4 / Vitest 0.1.1.
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Private check counts for an explicitly connected checkout.")
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("connect", help="allow automatic private count delivery from this Git checkout")
    setup.add_argument("project", help="private app ID shown in Connect app")
    queue = setup.add_mutually_exclusive_group()
    queue.add_argument("--queue-offline", dest="queue_offline", action="store_true",
                       help="queue only IDs, timestamps and counts; expire after seven days on next use")
    queue.add_argument("--no-queue-offline", dest="queue_offline", action="store_false",
                       help="erase pending counts and disable the local queue")
    setup.set_defaults(queue_offline=None)
    commands.add_parser("sync", help="retry up to eight pending results")
    commands.add_parser("disconnect", help="stop this checkout and erase pending results")
    args = parser.parse_args()
    try:
        message = connect(args.project, args.queue_offline) if args.command == "connect" else _work(args.command)
    except CertificateTrustError:
        sys.exit(TLS_ERROR)
    except (OSError, HTTPException, sqlite3.Error, ValueError, KeyError):
        sys.exit("Check the private app ID, enabled repository checks, endpoint and ingestion key.")
    print(message)
    sys.exit(0 if message in ("connected", "disconnected", "nothing pending", "delivered") else 1)
