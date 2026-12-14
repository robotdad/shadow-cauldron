"""Exercise a fresh CPU library using only the studio dependencies, without HTTP or GPU."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def verify():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as temp:
        studio = Path(temp) / "Shadow Cauldron"
        (studio / "field-guide").mkdir(parents=True)
        (studio / "scripts").mkdir()
        for src in (root / "scripts").glob("*.py"):
            shutil.copyfile(src, studio / "scripts" / src.name)
        for name in ("field.html", "field.js", "print.html", "print.js"):
            shutil.copyfile(root / "field-guide" / name, studio / "field-guide" / name)
        env = dict(os.environ, SHADOW_COMFY=str(studio / "absent runtime"),
                   SHADOW_CHECKPOINTS=str(studio / "absent models"))

        def run(*args, check=True):
            return subprocess.run([sys.executable, *args], cwd=studio, env=env, check=check)

        run("scripts/init_studio.py")
        assert run("scripts/init_studio.py", check=False).returncode != 0
        run("-c", """
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import field_server as app
app.load()
assert len(app.FILES)==6 and not app.JOBS
assert app.RUNTIME.name=='absent runtime' and app.FORGE.name=='absent models'
handler=object.__new__(app.Handler)
handler.directory=str(app.ROOT.parent)
for suffix in ['field-guide/field.html','field-guide/catalog.js','runs/fields/starter/images/000.png']:
    path=Path(handler.translate_path('/diffusion-experiments/'+suffix+'?a=b')).resolve()
    assert path.is_file() and app.allowed(path)
x=next(iter(app.FILES.values()))
request=dict(action='save', file=x['file'], hash=x['hash'], settings=dict(plate=x['plate'],palette='Orchid'))
out=app.print_request(request)
y=app.resolve(out['url'])['image']
assert y['printSettings']['palette']=='Orchid'
assert app.spec(dict(file=y['file'],hash=y['hash'],mode='evolve',axis='denoise',values=[.5]))[0]==y
try:
    app.start(dict(file=y['file'],hash=y['hash'],mode='evolve',axis='denoise',values=[.5]))
except ValueError as exc:
    assert 'ComfyUI' in str(exc)
else:
    raise AssertionError('Missing model should stop submission')
print('Starter assets, print, URL resolution and SDXL planning passed')
""")
        run("scripts/check_fields.py")


if __name__ == "__main__":
    verify()
