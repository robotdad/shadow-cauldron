"""No GPU, real units or user processes are touched by these fixtures."""
from unittest.mock import patch,Mock
import worker_admission as a


def check():
    def allowed(free=110, peer=2, own=10, processes=(("peer",1977),), starting=False):
        return a.permitted(free*a.GIB,peer*a.GIB,own*a.GIB,"peer","own",processes,starting)
    assert allowed(starting=True)
    assert allowed(processes=[("peer",1977),("own",8000)])
    assert not allowed(free=95,starting=True)
    assert not allowed(free=47)
    assert not allowed(peer=8)
    assert not allowed(own=24)
    assert not allowed(processes=[("peer",8200)])
    assert not allowed(processes=[("own",24576)])
    assert not allowed(processes=[("peer",100),("other",10)])
    with patch.object(a,"observe",side_effect=OSError()) as observe, patch.object(a.Path,"read_text",return_value="{}"), patch.dict(a.os.environ,SHADOW_PEER_PROFILE="test"):
        assert not a.admit()
        observe.assert_called_once()
    child=Mock()
    child.poll.return_value=None
    with patch.object(a,"admit",side_effect=[True,False]),patch.object(a.subprocess,"Popen",return_value=child),patch.object(a.signal,"signal"):
        assert a.supervise(["synthetic"])==2
        child.terminate.assert_called_once()
    print("Headroom, model growth, competing jobs, missing telemetry and self-only shutdown passed")


if __name__=="__main__":
    check()
