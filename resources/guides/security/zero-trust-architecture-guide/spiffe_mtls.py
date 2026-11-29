"""Minimal simulation of SPIFFE/SPIRE-style mutual TLS identity.

Each workload gets an SVID (SPIFFE Verifiable Identity Document) issued
by a SPIRE agent. Services authenticate each other against a shared
trust bundle -- there are no trusted IPs, only trusted identities.
"""

from dataclasses import dataclass, field


@dataclass
class TrustBundle:
    domain: str
    trusted_issuers: set = field(default_factory=set)

    def verify(self, svid: "SVID") -> bool:
        return svid.issuer in self.trusted_issuers and svid.spiffe_id.startswith(
            f"spiffe://{self.domain}/"
        )


@dataclass
class SVID:
    spiffe_id: str
    issuer: str


class Service:
    def __init__(self, name: str, svid: SVID, bundle: TrustBundle):
        self.name = name
        self.svid = svid
        self.bundle = bundle

    def handshake(self, other: "Service") -> bool:
        """Mutual authentication: both sides present and verify SVIDs."""
        i_verify_peer = self.bundle.verify(other.svid)
        peer_verifies_me = other.bundle.verify(self.svid)
        return i_verify_peer and peer_verifies_me


if __name__ == "__main__":
    bundle = TrustBundle(domain="example.org", trusted_issuers={"spire-node-1"})
    svc_a = Service("api", SVID("spiffe://example.org/api", "spire-node-1"), bundle)
    svc_b = Service("db", SVID("spiffe://example.org/db", "spire-node-1"), bundle)
    rogue = Service("rogue", SVID("spiffe://evil.org/api", "fake-issuer"), bundle)

    print("api <-> db:", svc_a.handshake(svc_b))      # True
    print("api <-> rogue:", svc_a.handshake(rogue))   # False
