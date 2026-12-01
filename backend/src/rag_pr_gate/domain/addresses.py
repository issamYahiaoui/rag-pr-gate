"""Ingestion fetches public addresses only."""

import ipaddress


class NonPublicAddressError(ValueError):
    pass


def ensure_public(address: str) -> None:
    ip = ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast:
        raise NonPublicAddressError(f"{address} is not a public address")
