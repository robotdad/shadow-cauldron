"""Test alternate field roots and optional Curiosities using disposable folders only."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin

import field_server as app
from storage import FieldStorage


def verify():
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        project = base/"workspace"
        other = base/"other drive"
        other.mkdir()
        app.HOME = project/"field-guide"
        app.HOME.mkdir(parents=True)
        app.STORE = FieldStorage(project,{})
        # Create the same sort of small local catalog used by a clean install.
        from PIL import Image
        src = app.STORE.local/"starter/images/000.png"
        src.parent.mkdir(parents=True)
        Image.new("RGB",(128,128),"teal").save(src)
        original=dict(file="../runs/fields/starter/images/000.png",hash=app.sha256(src),
                      starter=True,model="Drawing",prompt="Test source",
                      params=dict(steps=24,cfg=6,seed=12,scheduler="normal",sampler_name="euler"))
        (app.HOME/"catalog.js").write_text("const studies="+json.dumps(dict(starter=[original])))
        app.load()
        def print_one(x):
            out=app.print_request(dict(file=x["file"],hash=x["hash"],action="save",
                settings=dict(plate=dict(family="rosette"),palette="Orchid")))
            return app.resolve(out["url"])["image"]
        first=print_one(original)
        def restart(cfg):
            app.FILES.clear()
            app.JOBS.clear()
            app.STORE=FieldStorage(project,cfg)
            app.load()
        restart(dict(fields=str(other)))
        second=print_one(first)
        assert app.STORE.media(second["file"]).is_relative_to(other)
        assert app.STORE.media(first["file"]).is_relative_to(app.STORE.local)
        restart(dict(archives=[str(other)]))
        assert app.STORE.media(second["file"]).is_file()
        third=print_one(second)
        assert app.STORE.media(third["file"]).is_relative_to(app.STORE.local)
        handler=object.__new__(app.Handler)
        handler.directory=str(app.ROOT.parent)
        for x in (first,second,third):
            for ref in ("file","thumb","meta"):
                path=Path(handler.translate_path(urljoin(app.URL,x[ref])))
                assert path.is_file() and app.allowed(path)
        assert not app.allowed(other/"private/images/private.png")
        assert not app.allowed(other/second["k"]/"field.json")
        try:
            FieldStorage(project,dict(fields=str(base/"missing"))).manifests()
        except ValueError:
            pass
        else:
            raise AssertionError("A missing mount must not be silently created")
        print("Alternate root, local history, restart, URL mapping and cross-root printing passed")
        cli=shutil.which("curiosities")
        if not cli:
            print("Curiosities CLI unavailable. Skipped optional integration test.")
            return
        library=base/"test library"
        cfg=dict(curiosities=str(library),curiosities_cli=cli)
        adapter=app.collect_art
        try:
            adapter.destination(cfg)
        except ValueError:
            assert not library.exists()
        else:
            raise AssertionError("Unexpected library initialization")
        subprocess.run([cli,"manage","-","--library",str(library)],input='{"action":"info"}',
                       text=True,check=True,stdout=subprocess.DEVNULL)
        technique=adapter.make_note(third,app.JOBS,app.FILES,"http://"+app.HOST+app.URL)
        assert "Orchid" in technique and first["k"] in technique and second["k"] in technique
        args=(cfg,app.STORE,third,technique,"Test prints","A note · 作品")
        result=adapter.save(*args)
        assert result["status"]=="complete" and adapter.save(*args)==result
        print("Verified real Curiosities original, collection, Unicode note, lineage and duplicate retry")


if __name__=="__main__":
    verify()
