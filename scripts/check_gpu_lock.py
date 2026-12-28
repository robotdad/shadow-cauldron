"""Offline Linux checks. Only a private temporary directory is used for locks."""
import base64
from contextlib import redirect_stderr
import hashlib
import fcntl
import io
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from unittest.mock import Mock, patch
from PIL import Image

import gpu_lock as gate
from remote_worker import Client
from h3_worker import H3Client

ROOT = Path(__file__).resolve().parents[1]


def check_probe(tmp):
    # Slow preflight with dummy services, no accelerator or real systemd calls.
    for name in ("release/comfy_extras", "custom_nodes/h3_experiments", "bin"):
        (tmp/name).mkdir(parents=True)
    (tmp/"release/comfy_extras/nodes_minimax_h3.py").touch()
    (tmp/"config.sh").write_text('D="$PWD"\nroot="$D"\nrelease="$D/release"\npy=/usr/bin/true\n')
    for name,cmd in [("systemctl","echo inactive"),("ss","exit 0"),
                     ("python3","exit 1")]:
        f = tmp/"bin"/name
        f.write_text("#!/bin/sh\n"+cmd+"\n")
        f.chmod(0o700)
    # H3 also checks the local filesystem's free space via /usr/bin/python3.
    (tmp/"sitecustomize.py").write_text(
        'import shutil,types\nshutil.disk_usage=lambda p:types.SimpleNamespace(free=300*1024**3)\n')
    (tmp/"comfy-worker-admission.py").write_text(
        'import time,pathlib\npathlib.Path("checking").touch()\ntime.sleep(1)\n')
    env=dict(os.environ, HOME=str(tmp), SHADOW_H3_HOME=str(tmp),
             PYTHONPATH=str(tmp), PATH=str(tmp/"bin")+":"+os.environ["PATH"])
    with subprocess.Popen(["bash",ROOT/"deploy/h3/launch.sh","probe"],env=env) as probe:
        for _ in range(100):
            if (tmp/"checking").exists() or probe.poll() is not None:break
            time.sleep(.03)
        assert (tmp/"checking").exists() and probe.poll() is None
        with gate.LOCK.open() as other:
            fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
            assert probe.poll() is None
        assert probe.wait(timeout=4)==0
    print("H3 preflight does not block a real launch")
    (tmp/"checking").unlink()
    (tmp/"motion.json").write_text("{}")
    with subprocess.Popen(["bash",ROOT/"deploy/h3/launch.sh","once"],env=env) as render:
        for _ in range(150):
            if (tmp/"checking").exists() or render.poll() is not None:break
            time.sleep(.03)
        assert (tmp/"checking").exists() and gate.holder(gate.LOCK.stat())==render.pid
        assert render.wait(timeout=10)==0
    assert gate.available()
    print("H3 launch owns lock across preflight and releases before encoding")


def check_contention(tmp):
    env=dict(os.environ,HOME=str(tmp))
    script=Path(gate.__file__).resolve()
    with gate.LOCK.open() as owner:
        fcntl.flock(owner,fcntl.LOCK_EX)
        assert not gate.available()
        assert f"pid={os.getpid()}" in gate.describe(os.fstat(owner.fileno()))
        with gate.LOCK.open() as other, redirect_stderr(io.StringIO()) as log:
            assert not gate.acquire(other.fileno(),timeout=.05)
            assert "comm=" in log.getvalue() and not Path(gate.BUSY).exists()
        cmd=["bash","-c",'exec 9<"$1"; shift; exec /usr/bin/python3 "$@"',
             "test",gate.LOCK,script,"attempt","/bin/bash","-c",
             '/usr/bin/python3 "$1" verify || exit $?; echo ready; read -r _',"test",script]
        with subprocess.Popen(cmd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,text=True) as child:
            assert "GPU lock busy" in child.stderr.readline()
            fcntl.flock(owner,fcntl.LOCK_UN)
            assert child.stdout.readline().strip()=="ready"
            try:
                assert not gate.available()
                try:fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:pass
                else:raise AssertionError("parent lost GPU ownership after child exit")
            finally:child.communicate("\n",timeout=4)
        fcntl.flock(owner,fcntl.LOCK_EX)
        before=time.monotonic()
        result=subprocess.run(cmd,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
        elapsed=time.monotonic()-before
        assert result.returncode==75 and 5<=elapsed<9, (elapsed,result)
        assert Path(gate.BUSY).exists() and b"comm=" in result.stderr
    assert gate.available()
    print("Exclusive launch, owner diagnostic and five-second timeout passed")


def check_retries(tmp):
    worker=Client.__new__(Client)
    claim=dict(id="synthetic",attempt="example")
    worker.poll=Mock(return_value=dict(status="running"))
    halted=Mock()
    halted.wait.return_value=False
    halted.is_set.return_value=False
    assert worker.retry_deferred(tmp,claim,halted)
    assert not worker.retry_deferred(tmp,claim,halted)
    Path(gate.BUSY).touch()
    worker.poll.return_value=dict(status="lost")
    assert not worker.retry_deferred(tmp,claim,halted)
    halted.set.assert_called_once()
    Path(gate.BUSY).touch()
    stopped=threading.Event()
    stopped.set()
    assert not worker.retry_deferred(tmp,claim,stopped)
    h3=H3Client.__new__(H3Client)
    h3.home=tmp
    h3.deliver=Mock()
    h3.poll=worker.poll
    h3.poll.return_value=dict(status="running")
    wd=tmp/"series"/claim["attempt"]
    wd.mkdir(parents=True)
    def launch(*args):
        if h3.launch.call_count==1:
            (wd/gate.BUSY).touch()
            return 75
        return 0
    h3.launch=Mock(side_effect=launch)
    with patch("h3_worker.stage"),patch("h3_worker.result",return_value=dict()):
        h3.render({},claim,halted)
        assert h3.launch.call_count==2 and h3.deliver.call_count==1
        h3.launch=Mock(return_value=75)
        try:h3.render({},claim,halted)
        except RuntimeError:pass
        else:raise AssertionError("unmarked failure was retried")
        assert h3.launch.call_count==1 and h3.deliver.call_count==1
    print("Retry only before launch, cancellation, lease loss and single delivery passed")


def check_operator_jobs(tmp):
    worker=Client.__new__(Client)
    worker.state="standby"
    worker.motion=tmp/"motion"
    worker.edits=tmp/"edits"
    worker.edits.mkdir()
    (worker.edits/"launch.sh").touch()
    worker.poll=Mock(return_value=dict(status="running"))
    worker.deliver=Mock()
    halted=Mock()
    halted.wait.return_value=False
    halted.is_set.return_value=False
    image=io.BytesIO()
    Image.new("RGB",(512,512)).save(image,"PNG")
    raw=image.getvalue()
    digest=hashlib.sha256(raw).hexdigest()
    payload=base64.b64encode(raw).decode()
    job=dict(motion=dict(count=1,kind="keyframes",frames=57,prompt="test",seed=0,
                         hashes={"guide0.png":digest}),inputs={"guide0.png":payload})
    claim=dict(id="synthetic",attempt="first")

    def motion(cmd,cwd,**kw):
        if launch.call_count==1:
            (cwd/gate.BUSY).touch()
            raise subprocess.CalledProcessError(75,cmd)
        (cwd/"poster.png").write_bytes(raw)
        (cwd/"ltx.mp4").write_bytes(b"fixture")
        (cwd/"result.json").write_text("{}")

    with patch("remote_worker.subprocess.run",side_effect=motion) as launch:
        worker.animate(job,claim,halted)
        assert launch.call_count==2 and worker.deliver.call_count==1
    with patch("remote_worker.subprocess.run",side_effect=subprocess.CalledProcessError(75,[])) as launch:
        try:worker.animate(job,dict(claim,attempt="second"),halted)
        except subprocess.CalledProcessError:pass
        else:raise AssertionError("ambiguous render failure was replayed")
        assert launch.call_count==1 and worker.deliver.call_count==1

    def edit(cmd,**kw):
        if cmd[0]=="systemctl":
            return Mock(stdout="")
        cwd=kw["cwd"]
        if launch.call_count==1:
            (cwd/gate.BUSY).touch()
            return
        (cwd/"work/edit0.png").write_bytes(raw)
        (cwd/"work/edit0.json").write_text("{}")
    edit_job=dict(edits=dict(edit0=dict(references=["source.png"],seed=1,caption="test")),
                  inputs=dict(source=dict(png=payload,hash=digest)))
    with patch("remote_worker.subprocess.run",side_effect=edit) as launch:
        worker.transform(edit_job,claim,halted)
        assert launch.call_count==3 and worker.deliver.call_count==2
    print("Motion and edit retries passed with synthetic worker receipts")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        original=Path.cwd()
        try:
            os.chdir(tmp)
            gate.LOCK=tmp/".cache/comfyui-worker/gpu.lock"
            gate.LOCK.parent.mkdir(parents=True)
            gate.LOCK.touch()
            check_probe(tmp)
            check_contention(tmp)
            check_retries(tmp)
            check_operator_jobs(tmp)
        finally:os.chdir(original)
