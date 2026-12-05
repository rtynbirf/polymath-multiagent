"""Host-session capability issuance for browser senders (USE-020 remainder).

issue_capability stays an in-process API on BrowserResultIngress.
This package is the authenticated HTTP surface the host application exposes
to the browser after verifying the user session.
"""
from .session_endpoint import (
    HostCapabilityApp,
    SessionStore,
    RateLimiter,
    CapabilityMonitor,
    issue_for_session,
)

__all__ = [
    "HostCapabilityApp",
    "SessionStore",
    "RateLimiter",
    "CapabilityMonitor",
    "issue_for_session",
]
