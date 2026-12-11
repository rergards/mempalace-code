"""Installed console-script entry point for the MemPalace MCP stdio server."""

from __future__ import annotations


def main(argv: list[str] | None = None) -> None:
    """Run the existing MCP server using the installed package import path."""
    import sys

    arguments = sys.argv[1:] if argv is None else argv
    if any(arg.split("=", 1)[0] in {"--search-server", "--search-owner"} for arg in arguments):
        from .search_owner import main as owner_main

        owner_main(arguments)
        return

    from .mcp_server import main as mcp_main

    mcp_main(argv)


if __name__ == "__main__":
    main()
