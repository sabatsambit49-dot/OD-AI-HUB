"""Time-based one-time codes (RFC 6238), as used by authenticator apps."""
import base64
import hashlib
import hmac
import secrets
import struct
import time


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code(secret: str, step: int) -> str:
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7fffffff) % 1_000_000:06d}"


def matching_step(secret: str, value: str, last: int = 0):
    """The time step the code belongs to (one step of clock drift allowed), or None."""
    now = int(time.time() // 30)
    for step in (now, now - 1, now + 1):
        if step > last and hmac.compare_digest(code(secret, step), (value or "").strip()):
            return step
    return None
