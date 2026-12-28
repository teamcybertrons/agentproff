"""Ed25519 cryptographic identity, canonical serialization, and message signing."""

import base64
import hashlib
import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def canonical_json(data: Any) -> str:
    """Serialize data deterministically for hashing and signing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_hex(data: Any) -> str:
    """Compute SHA-256 hex digest of canonicalized data."""
    raw = data if isinstance(data, bytes) else canonical_json(data).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def generate_ed25519_keypair() -> tuple[str, str]:
    """Generate a new Ed25519 keypair and return (public_b64, private_b64)."""
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    pub_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    priv_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return base64.b64encode(pub_bytes).decode("ascii"), base64.b64encode(priv_bytes).decode("ascii")


def build_message_envelope(
    *,
    message_id: str,
    sender_id: str,
    recipient_id: str,
    task_id: str,
    message_type: str,
    payload_hash: str,
    timestamp_iso: str,
    nonce: str,
    expiration_iso: str,
) -> dict[str, str]:
    """Build the canonical signed envelope binding all required message metadata."""
    return {
        "message_id": message_id,
        "sender_id": sender_id,
        "recipient_id": recipient_id,
        "task_id": task_id,
        "message_type": message_type,
        "payload_hash": payload_hash,
        "timestamp": timestamp_iso,
        "nonce": nonce,
        "expiration": expiration_iso,
    }


def sign_envelope(private_key_b64: str, envelope: dict[str, Any]) -> str:
    """Sign a canonical envelope using an agent's Ed25519 private key."""
    priv_bytes = base64.b64decode(private_key_b64.encode("ascii"))
    private_key = Ed25519PrivateKey.from_private_bytes(priv_bytes)
    sig = private_key.sign(canonical_json(envelope).encode("utf-8"))
    return base64.b64encode(sig).decode("ascii")


def verify_envelope_signature(
    public_key_b64: str, envelope: dict[str, Any], signature_b64: str
) -> bool:
    """Verify an Ed25519 signature against a public key and canonical envelope."""
    try:
        pub_bytes = base64.b64decode(public_key_b64.encode("ascii"))
        sig_bytes = base64.b64decode(signature_b64.encode("ascii"))
        public_key = Ed25519PublicKey.from_public_bytes(pub_bytes)
        public_key.verify(sig_bytes, canonical_json(envelope).encode("utf-8"))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False
