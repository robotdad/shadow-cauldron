import unittest
from unittest.mock import Mock, patch
import tempfile
import os
import stat
from pathlib import Path
import json
from companion import latest, Manager, version


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "host.json").write_text(json.dumps(dict(local=tmp.name, project="pilot", idleThreads=10)))
        (base / "config.json").write_text('{"origin":"https://studio.test"}')
        (base / "status.json").write_text(json.dumps(dict(history=[], current=dict(version="v1.0.0",image="1"),
                                                         channel="manual", nextCheck=0)))
        self.app = Manager(base)
        self.app.active = Mock(return_value=False)
        self.app.apply = Mock()
        self.new = dict(version="v1.1.0-preview.1")
        self.feed = [dict(tag_name=tag, draft=False, prerelease="preview" in tag,
                          assets=[dict(name="studio.json"), dict(name="studio.json.sig")])
                     for tag in ("v1.0.0","v1.0.2","v1.0.10","v1.1.0-preview.1","invalid")]

    def test_channels(self):
        self.assertEqual(latest(self.feed,"stable")["version"],"v1.0.10")
        self.assertEqual(latest(self.feed,"preview")["version"],self.new["version"])
        self.assertGreater(version("v1.1.0"),version(self.new["version"]))
        self.feed[3]["draft"] = True
        self.assertEqual(latest(self.feed,"manual")["version"],"v1.0.10")

    def test_manual(self):
        with patch("companion.download", return_value=json.dumps(self.feed)), patch.object(self.app,"build") as build:
            self.app.tick()
            build.assert_not_called()
            self.assertEqual(self.app.state["available"]["version"], self.new["version"])

    def test_service_umask_and_preflight(self):
        base = self.app.base
        (base / "Dockerfile").write_text("FROM scratch")
        (base / "Dockerfile.dockerignore").write_text("!scripts/hosted_server.py")
        raw = json.dumps(dict(version="v1.0.0", schema=1, commit="example",
                              files={"scripts/hosted_server.py":"pass"})).encode()
        def inspect(*args, **kwargs):
            if args[:2] == ("docker", "build"):
                script = args[-1] / "scripts/hosted_server.py"
                self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o644)
                self.assertEqual(stat.S_IMODE(script.parent.stat().st_mode), 0o755)
            if args[:2] == ("docker", "run"):
                self.assertIn("--user=20191:20191", args)
                self.assertIn("--network=none", args)
                raise RuntimeError("preflight failure")
            return "sha256:" + "a"*64
        mask = os.umask(0o027)
        try:
            with patch("companion.download", side_effect=[raw,b"signature"]), patch("companion.run", inspect):
                with self.assertRaisesRegex(RuntimeError, "preflight failure"):
                    self.app.build("v1.0.0")
            self.app.apply.assert_not_called()
        finally:
            os.umask(mask)

    def test_busy(self):
        self.app.active.return_value=True
        self.app.switch(self.new)
        self.app.apply.assert_not_called()
        self.assertFalse(self.app.gate.exists())

    @patch("companion.run",return_value="1")
    @patch("companion.time.sleep")
    def test_recovery(self, *_):
        self.app.apply.side_effect=[RuntimeError(), None]
        self.app.switch(self.new)
        self.assertEqual(self.app.apply.call_count,2)
        self.assertEqual(self.app.state["current"]["version"], "v1.0.0")
        self.assertIsNone(self.app.state["pending"])
        self.assertFalse(self.app.gate.exists())

    def test_interrupted_switch(self):
        self.app.save(pending=self.new,channel="preview")
        self.app.tick()
        self.app.apply.assert_called_once_with(self.app.state["current"])
        self.assertEqual(self.app.state["channel"],"manual")


if __name__ == "__main__":
    unittest.main()
