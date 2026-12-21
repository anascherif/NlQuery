"""
Tests for saved-connection security: SSRF checks, URL building and
credential encryption.
"""

import socket
from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet

from config import settings
from database import encryption
from database.connection_manager import (
    build_connection_url,
    resolve_and_validate_host,
    validate_connection_fields,
)


def _addrinfo(*ips):
    return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in ips]


class TestHostValidation:
    @pytest.mark.parametrize("host", [
        "localhost", "127.0.0.1", "127.1.2.3", "::1", "0.0.0.0", "169.254.169.254",
        "::ffff:127.0.0.1", "224.0.0.1", "240.0.0.1", "100.64.0.1", "",
    ])
    def test_blocked_literals(self, host):
        ok, error, ip = resolve_and_validate_host(host)
        assert not ok and ip is None and error

    def test_public_ip_allowed_and_pinned(self):
        ok, error, ip = resolve_and_validate_host("8.8.8.8")
        assert ok and ip == "8.8.8.8"

    def test_private_ip_follows_setting(self):
        with patch.object(settings, "allow_private_db_hosts", True):
            assert resolve_and_validate_host("10.1.2.3")[0]
        with patch.object(settings, "allow_private_db_hosts", False):
            assert not resolve_and_validate_host("10.1.2.3")[0]

    def test_hostname_resolving_to_metadata_blocked(self):
        with patch("socket.getaddrinfo", return_value=_addrinfo("169.254.169.254")):
            ok, error, _ = resolve_and_validate_host("evil.example.com")
        assert not ok and "blocked" in error

    def test_mixed_dns_answer_blocked(self):
        with patch("socket.getaddrinfo", return_value=_addrinfo("93.184.216.34", "127.0.0.1")):
            assert not resolve_and_validate_host("rebind.example.com")[0]

    def test_hostname_pins_resolved_ip(self):
        def fake(host, *args, **kwargs):
            if host == "db.example.com":
                return _addrinfo("93.184.216.34")
            raise socket.gaierror()
        with patch("socket.getaddrinfo", side_effect=fake):
            ok, _, ip = resolve_and_validate_host("db.example.com")
        assert ok and ip == "93.184.216.34"

    def test_internal_database_blocked(self):
        def fake(host, *args, **kwargs):
            return _addrinfo("10.0.0.5")
        with patch("socket.getaddrinfo", side_effect=fake), \
                patch.object(settings, "allow_private_db_hosts", True):
            ok, error, _ = resolve_and_validate_host("mysql-internal.example")
        assert not ok and "own database" in error

    @pytest.mark.parametrize("host", ["bad host", "a/b", "x?local_infile=1", "-bad.com", "user@host"])
    def test_invalid_hostnames(self, host):
        assert not resolve_and_validate_host(host)[0]


class TestConnectionFields:
    @pytest.mark.parametrize("database,username", [
        ("x?local_infile=1", "user"),
        ("shop", "u'ser"),
        ("shop/other", "user"),
        ("shop", "user@evil"),
        ("", "user"),
    ])
    def test_rejected(self, database, username):
        assert validate_connection_fields(3306, database, username)

    def test_bad_port(self):
        assert validate_connection_fields(0, "shop", "user")
        assert validate_connection_fields(70000, "shop", "user")

    def test_ok(self):
        assert validate_connection_fields(3306, "shop_db", "reader") is None

    def test_password_cannot_rewrite_url(self):
        url = build_connection_url("8.8.8.8", 3306, "shop", "reader", "pw@127.0.0.1:3306/mysql?a=")
        assert url.host == "8.8.8.8"
        assert url.database == "shop"
        assert dict(url.query) == {}
        assert url.password == "pw@127.0.0.1:3306/mysql?a="


class TestEncryption:
    def teardown_method(self):
        encryption.reset_cipher()

    def test_roundtrip(self):
        token = encryption.encrypt_password("s3cr3t!")
        assert token != "s3cr3t!"
        assert encryption.decrypt_password(token) == "s3cr3t!"

    def test_temporary_key_is_stable_within_process(self):
        with patch.object(settings, "encryption_key", ""):
            encryption.reset_cipher()
            token = encryption.encrypt_password("pw")
            assert encryption.decrypt_password(token) == "pw"

    def test_rotation(self):
        old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
        with patch.object(settings, "encryption_key", old):
            encryption.reset_cipher()
            token = encryption.encrypt_password("pw")
        with patch.object(settings, "encryption_key", f"{new},{old}"):
            encryption.reset_cipher()
            assert encryption.decrypt_password(token) == "pw"

    def test_wrong_key_raises_value_error(self):
        token = encryption.encrypt_password("pw")
        with patch.object(settings, "encryption_key", Fernet.generate_key().decode()):
            encryption.reset_cipher()
            with pytest.raises(ValueError):
                encryption.decrypt_password(token)

    def test_invalid_key_fails_fast(self):
        with patch.object(settings, "encryption_key", "not-a-key"):
            encryption.reset_cipher()
            with pytest.raises(RuntimeError):
                encryption.validate_encryption_key()
