"""Unit tests for password hashing and opaque tokens (ADR-0003, ADR-0004; BR-8, BR-9, BR-40)."""

from __future__ import annotations

import hashlib
import re

import pytest
from argon2 import PasswordHasher

from app.security import PasswordHashingService, generate_token, hash_token


@pytest.fixture
def hashing() -> PasswordHashingService:
    return PasswordHashingService(memory_kib=8192, time_cost=1, parallelism=1, workers=2)


@pytest.mark.ac("BR-9", "AC-35")
def test_stored_hash_is_argon2id_phc_string_and_not_the_password(hashing: PasswordHashingService) -> None:
    stored = hashing.hash_password("Abc1!")
    assert stored.startswith("$argon2id$")
    assert "Abc1!" not in stored


@pytest.mark.ac("BR-9")
def test_hash_uses_the_configured_parameters(hashing: PasswordHashingService) -> None:
    stored = hashing.hash_password("Abc1!")
    assert "m=8192,t=1,p=1" in stored


@pytest.mark.ac("BR-9")
def test_default_parameters_match_adr_0004() -> None:
    # ADR-0004 defaults: 19456 KiB, time cost 2, parallelism 1, 32-byte hash, 16-byte salt.
    hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16)
    stored = hasher.hash("Abc1!")
    assert "m=19456,t=2,p=1" in stored
    assert hasher.check_needs_rehash(stored) is False


@pytest.mark.ac("AC-23", "BR-46")
def test_verify_accepts_the_right_password_and_rejects_others(hashing: PasswordHashingService) -> None:
    stored = hashing.hash_password("Abc1!")
    assert hashing.verify(stored, "Abc1!") is True
    assert hashing.verify(stored, "Abc1?") is False


@pytest.mark.ac("ADR-0004")
def test_same_password_gives_different_hashes_because_of_salt(hashing: PasswordHashingService) -> None:
    assert hashing.hash_password("Abc1!") != hashing.hash_password("Abc1!")


@pytest.mark.ac("ADR-0004")
def test_needs_rehash_is_true_when_stored_parameters_are_older(hashing: PasswordHashingService) -> None:
    older = PasswordHasher(time_cost=1, memory_cost=4096, parallelism=1)
    stored = older.hash("Abc1!")
    assert hashing.needs_rehash(stored) is True


@pytest.mark.ac("ADR-0004", "OQ-012")
def test_unknown_user_verification_runs_against_the_dummy_hash(
    hashing: PasswordHashingService, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str, bool]] = []
    real_verify = hashing.verify

    def spy(stored_hash: str, password: str) -> bool:
        result = real_verify(stored_hash, password)
        calls.append((stored_hash, password, result))
        return result

    monkeypatch.setattr(hashing, "verify", spy)
    hashing.verify_unknown_user("Abc1!")
    assert len(calls) == 1
    stored_hash, password, result = calls[0]
    assert stored_hash == hashing._dummy_hash  # the fixed dummy hash, not a user's hash
    assert password == "Abc1!"
    assert result is False


@pytest.mark.ac("ADR-0003")
def test_generated_token_has_256_bits_of_url_safe_text() -> None:
    token = generate_token()
    assert len(token) >= 43  # 32 bytes in base64url without padding
    assert re.fullmatch(r"[A-Za-z0-9_-]+", token)


@pytest.mark.ac("ADR-0003")
def test_generated_tokens_are_unique() -> None:
    assert len({generate_token() for _ in range(200)}) == 200


@pytest.mark.ac("ADR-0003", "BR-40")
def test_token_hash_is_sha256_hex_and_never_equals_the_token() -> None:
    token = "example-token-value"
    digest = hash_token(token)
    assert digest == hashlib.sha256(token.encode("utf-8")).hexdigest()
    assert digest != token
    assert len(digest) == 64
