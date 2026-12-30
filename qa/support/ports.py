"""Free loopback port for a managed service."""

from __future__ import annotations

import socket


def free_loopback_port() -> int:
    """Ask the OS for a free port on 127.0.0.1. The port is released before the service binds it.

    Another process can take the port in between. That race is accepted (ADR-0006 and the companion page, section 4).
    A bind failure then shows as an early exit with the service log.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port
