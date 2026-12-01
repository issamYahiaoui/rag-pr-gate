import pytest

from rag_pr_gate.domain.addresses import NonPublicAddressError, ensure_public


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.1.2.3", "192.168.0.1", "169.254.169.254", "::1", "fc00::1", "224.0.0.1"],
)
def test_private_addresses_are_rejected(address: str) -> None:
    with pytest.raises(NonPublicAddressError):
        ensure_public(address)


def test_public_address_is_allowed() -> None:
    ensure_public("1.1.1.1")
