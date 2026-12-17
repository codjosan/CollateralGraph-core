"""Run from the project root with python3 -m collateralgraph."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .benchmark import run
from .codec import book_data, digest, encode, read_book, state_data, write_book
from .generator import PROFILES, generate, planted, shocks
from .terms import external_resources
from .replay import read_stream


def main():
    parser = argparse.ArgumentParser(prog="collateralgraph")
    cmds = parser.add_subparsers(dest="command", required=True)
    for name, desc in (
        ("plan", "generate the input book and fingerprint the scenario stream"),
        ("generate", "write one synthetic book"),
        ("verify", "independently check a saved certificate stream"),
        ("benchmark", "run clearing, checking, shocks and withdrawals"),
    ):
        cmd = cmds.add_parser(name, help=desc)
        cmd.add_argument("--profile", choices=PROFILES, default="tiny")
        cmd.add_argument("--seed", type=int, default=17)
        if name == "verify":
            cmd.add_argument("source", type=Path)
        if name == "generate":
            cmd.add_argument("output", type=Path)
        if name == "benchmark":
            cmd.add_argument("--certificates", type=Path)
    cmd = cmds.add_parser("inspect", help="show contract counts and primitive marks")
    cmd.add_argument("book", type=Path)
    args = parser.parse_args()
    if args.command == "inspect":
        book = read_book(args.book)
        output = {"assets": len(book.assets), "vaults": len(book.vaults),
                  "stakes": len(book.stakes), "primitives": len(book.primitives),
                  "base_resources": external_resources(book, book.base())}
    else:
        profile = PROFILES[args.profile]
        if args.command == "verify":
            output = read_stream(args.seed, profile, args.source)
        elif args.command == "benchmark":
            try:
                output = run(args.seed, profile, args.certificates)
            except NotImplementedError as exc:
                parser.exit(2, f"Unimplemented engine milestone: {exc}\n")
        else:
            book = generate(args.seed, profile)
            if args.command == "generate":
                write_book(args.output, book)
                output = {"file": str(args.output), "sha256": digest(book_data(book))}
            else:
                # Fingerprint individual scenarios so the full input plan stays small.
                stream = [digest(state_data(s)) for _, s in shocks(book, args.seed, profile.shocks)]
                output = {**asdict(profile), "seed": args.seed, "book_sha256": digest(book_data(book)),
                          "scenario_sha256": digest(stream), "planted_cycles": planted(profile)}
    print(json.dumps(output, default=encode, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
