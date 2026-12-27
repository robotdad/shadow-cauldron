"""Offline unit tests for Shadow Cauldron worker_admission.py (no GPU or live units touched)."""
from io import BytesIO
from unittest.mock import Mock, patch
import worker_admission as a


def check():
    def allowed(
        free=112.74,
        psi_some=0.0,
        psi_full=0.0,
        peer_verified=True,
        processes=(("peer", 1995),),
        starting=False,
        job_memory_gib=0.0,
        peer_busy=None,
    ):
        return a.permitted(
            available=int(free * a.GIB),
            psi_some_avg10=psi_some,
            psi_full_avg10=psi_full,
            peer_cgroup="peer",
            peer_verified=peer_verified,
            own_cgroup="own",
            processes=processes,
            starting=starting,
            limits=a.DEFAULT_LIMITS,
            job_memory_gib=job_memory_gib,
            peer_active_busy_reason=peer_busy,
        )

    # A verified idle peer can have 20 GiB of file cache and only 1995 MiB
    # on the GPU. MemAvailable already accounts for reclaimable pages.
    peer = "/user.slice/user-1000.slice/user@1000.service/app.slice/peer.service"
    def read(path):
        if path.name == "meminfo":
            return "MemAvailable: 118216458 kB\nCached: 20971520 kB\n"
        raise AssertionError(f"unexpected accounting read: {path}")

    with patch.object(a.os, "getuid", create=True, return_value=1000), \
         patch.object(a, "group", side_effect=lambda pid: peer if pid == 42 else "/own"), \
         patch.object(a.Path, "read_text", read), \
         patch.object(a, "memory_psi", return_value=(0.0, 0.0)), \
         patch.object(a, "gpu_processes", return_value=[(42, peer, 1995)]), \
         patch.object(a, "output", return_value=f"ActiveState=active\nControlGroup={peer}\nMainPID=42\n"), \
         patch.object(a, "urlopen", side_effect=[
             BytesIO(b'{"model_load_verified":true,"status":"idle"}'),
             BytesIO(b'{"model_load_verified":true,"status":"busy"}')]):
        cfg = {"peer": {"unit": "peer.service", "port": 8123}}
        ok, msg = a.observe(cfg, starting=True, job_memory_gib=96)
        assert ok, msg
        assert not a.observe(cfg, starting=True)[0]

    # 2. Stopped peer / no peer -> ADMIT
    with patch.object(a.os, "uname", create=True, return_value=Mock(nodename="testhost")), \
         patch.object(a.os, "getuid", create=True, return_value=1000), \
         patch.object(a, "group", return_value="/user.slice/user-1000.slice/user@1000.service/app.slice/shadow-comfy.service"), \
         patch.object(a, "available_memory", return_value=int(115 * a.GIB)), \
         patch.object(a, "memory_psi", return_value=(0.0, 0.0)), \
         patch.object(a, "gpu_processes", return_value=[]), \
         patch.object(a, "output", return_value="ActiveState=inactive\nControlGroup=\nMainPID=0\n"):
        ok, msg = a.observe({"host": "testhost", "peer": {"unit": "peer.service", "port": 8123}}, starting=True)
        assert ok and "solo" in msg, f"Expected solo admit with stopped peer: {msg}"

    # 3. Low actual available memory -> REFUSE
    assert not allowed(free=15.0, processes=[], peer_verified=False, starting=True)[0]
    assert not allowed(free=45.0, processes=[], peer_verified=False, starting=True, job_memory_gib=35.0)[0]
    assert not allowed(free=9.0, processes=[("own", 60000)], peer_verified=False, starting=False)[0]

    # 4. Safe workloads beyond old caps (old 96/48 GiB floor, old 24 GiB own, old 8 GiB peer) -> ADMIT
    assert allowed(free=60.0, processes=[], peer_verified=False, starting=True, job_memory_gib=32.0)[0]
    assert allowed(free=20.0, processes=[("own", 82000)], peer_verified=False, starting=False)[0]
    assert allowed(free=35.0, processes=[("peer", 10240), ("own", 50000)], peer_verified=True, starting=False)[0]

    # 5. Busy peer or unknown GPU process -> REFUSE
    assert not allowed(free=110.0, processes=[("peer", 1995)], starting=True, peer_busy="Peer busy")[0]
    assert not allowed(free=110.0, processes=[("peer", 1995), ("other", 100)], starting=True)[0]
    assert not allowed(free=110.0, processes=[("peer", 1995)], peer_verified=False, starting=True)[0]
    assert not allowed(free=110.0, processes=[("own", 100)], starting=True)[0]

    # 6. High memory PSI pressure -> REFUSE
    assert not allowed(free=80.0, psi_some=15.0, processes=[], peer_verified=False, starting=True)[0]
    assert not allowed(free=25.0, psi_full=30.0, processes=[("own", 30000)], peer_verified=False, starting=False)[0]

    # 7. Missing / unreadable telemetry -> FAIL CLOSED and admit() returns bool
    with patch.object(a, "observe", side_effect=OSError("nvidia-smi failed")), \
         patch.object(a, "load_config", return_value={}):
        res = a.admit()
        assert res is False
    with patch.dict(a.os.environ, {"SHADOW_PEER_PROFILE": "/nonexistent/peer.json"}):
        assert a.admit() is False

    # 8. Supervise terminates ONLY its own child on mid-run guard refusal
    child = Mock()
    child.poll.return_value = None
    with patch.object(a, "evaluate", side_effect=[(True, "ok"), (False, "Low memory")]), \
         patch.object(a.subprocess, "Popen", return_value=child), \
         patch.object(a.signal, "signal"):
        assert a.supervise(["synthetic"]) == 2
        child.terminate.assert_called_once()

    print("ALL SHADOW CAULDRON ADMISSION TESTS PASSED")


if __name__ == "__main__":
    check()
