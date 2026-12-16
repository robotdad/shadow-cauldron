"""Run on Linux with the sign-in service dependencies. No network or persistent state."""
from http.cookies import SimpleCookie
from unittest.mock import Mock, patch
import base64
import hashlib
import json
import unittest

import auth
import nas
from cryptography.hazmat.primitives import serialization


class SignIn(unittest.TestCase):
    def setUp(self):
        self.app = auth.Auth(dict(origin="https://studio.test", accounts={"artist":"Artist"},
                                  certificate_sha256="test"), ":memory:")
        self.addCleanup(self.app.db.close)
        self.app.grant = Mock(return_value="temporary")
        self.app.redeem = Mock(side_effect=[("artist","one",""), ("artist","two","")])
        self.app.identify = lambda session: "artist" if session else None
        self.app.call = Mock()
        self.body = dict(account="Artist", password="sample", remember=True)

    def test_return_and_logout(self):
        headers = []
        with patch.object(nas, "authenticate", return_value=True):
            self.app.process("password", self.body, {}, headers)
        old = SimpleCookie(headers[0])
        headers.clear()
        self.assertEqual(self.app.process("resume", {}, old, headers)["user"], "artist")
        self.assertEqual(self.app.process("resume", {}, old, []), {})
        current = SimpleCookie(headers[0])
        current[auth.SESSION] = "two"
        with self.assertRaises(ValueError):
            self.app.process("register", {}, current, [])
        self.app.process("logout", {}, current, [])
        del current[auth.SESSION]
        self.assertEqual(self.app.process("resume", {}, current, []), {})

    def test_device_management_and_retired_routes(self):
        headers = []
        body = dict(account="Artist", code="sample", remember=True)
        self.assertEqual(self.app.process("code", body, {}, headers), {"user":"artist"})
        session = SimpleCookie(auth.SESSION + "=one")
        self.assertEqual(self.app.process("status", {}, session, []), {"user":"artist"})
        for action in ("register", "save", "remove", "options", "passkey"):
            with self.assertRaisesRegex(ValueError, "Unknown action"):
                self.app.process(action, {}, session, [])
        for action in ("status", "forget"):
            with self.assertRaises(ValueError):
                self.app.process(action, {}, {}, [])
        self.app.process("forget", {}, session, [])
        self.assertEqual(self.app.process("resume", {}, SimpleCookie(headers[0]), []), {})
        self.app.grant.assert_not_called()

    def test_member_cannot_request_updates(self):
        cookies = SimpleCookie(auth.SESSION + "=one")
        self.assertEqual(self.app.process("admin", {}, cookies, []), {"updates":False})
        with self.assertRaises(ValueError):
            self.app.process("updates", {"action":"rollback"}, cookies, [])
        self.app.admins = {"artist"}
        self.assertEqual(self.app.process("admin", {}, cookies, []), {"updates":True})
        with self.assertRaises(ValueError):
            self.app.process("updates", {"action":"arbitrary"}, cookies, [])

    def test_refusal(self):
        with patch.object(nas, "authenticate", return_value=False) as check:
            for _ in range(5):
                with self.assertRaises(ValueError):
                    self.app.process("password", self.body, {}, [])
            self.assertEqual(check.call_count, 4)
            self.app.grant.assert_not_called()

    def test_nas(self):
        key = nas.rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub = key.public_key().public_bytes(serialization.Encoding.PEM,
                                            serialization.PublicFormat.SubjectPublicKeyInfo)
        pin = hashlib.sha256(b"test leaf").hexdigest()
        with patch.object(nas.http.client, "HTTPSConnection") as constructor:
            conn = constructor.return_value
            conn.sock.getpeercert.return_value = b"test leaf"
            with self.assertRaises(ValueError):
                nas.authenticate("Artist", "sample", "wrong")
            conn.request.assert_not_called()
            response = conn.getresponse.return_value
            response.status = 200
            response.getheader.return_value = pub.decode()
            response.read.side_effect = [b'{"code":200}', b'{"code":200,"data":{"token":"ok"}}',
                                         b'{"code":200}', b'{"code":200,"data":{}}']
            self.assertTrue(nas.authenticate("Artist", "sample", pin))
            sent = json.loads(conn.request.call_args.args[2])
            self.assertEqual(key.decrypt(base64.b64decode(sent["password"]), nas.padding.PKCS1v15()), b"sample")
            self.assertFalse(nas.authenticate("Artist", "sample", pin))


if __name__ == "__main__":
    unittest.main()
