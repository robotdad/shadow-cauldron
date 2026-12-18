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
        for name in ("studio.html", "studio.js", "studio.css", "shell.js", "field.html", "field.js", "print.html", "print.js",
                     "construction.html", "construction.css", "construction.js", "palettes.js", "palettes.css"):
            shutil.copyfile(root / "field-guide" / name, studio / "field-guide" / name)
        env = dict(os.environ, SHADOW_COMFY=str(studio / "absent runtime"),
                   SHADOW_CHECKPOINTS=str(studio / "absent models"))

        for key in ("SHADOW_LIBRARY_ROOT","SHADOW_FIELDS","SHADOW_CURIOSITIES","CURIOSITIES_LIBRARY"):
            env.pop(key,None)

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
assert 'field_worker' not in sys.modules and 'round_two' not in sys.modules
handler=object.__new__(app.Handler)
handler.directory=str(app.ROOT.parent)
for suffix in ['field-guide/studio.html','field-guide/studio.js','field-guide/studio.css','field-guide/shell.js','field-guide/field.html','field-guide/catalog.js',
               'field-guide/construction.html','field-guide/construction.css','field-guide/construction.js',
               'field-guide/palettes.js','field-guide/palettes.css','runs/fields/starter/images/000.png']:
    path=Path(handler.translate_path('/diffusion-experiments/'+suffix+'?a=b')).resolve()
    assert path.is_file() and app.allowed(path)
x=next(iter(app.FILES.values()))
# Siblings with the same field ID can have distinct parents inside that field.
def imported(name,source):
    return dict(k='series',file=name,hash=name,params={},model='Test',editStep=dict(
        title=name,instruction='Edit '+name,source=source['file'],sourceHash=source['hash']))
first=imported('first',x)
second=imported('second',first)
third=imported('third',x)
app.remember(dict(id='series',mode='import',parent=x['file'],parentHash=x['hash'],
    story=dict(title='Series',editPrompt='Default'),images=[first,second,third]))
assert [e['hash'] for e in app.creative_history(second)]==['first','second']
assert [e['hash'] for e in app.creative_history(third)]==['third']
assert app.creative_history(second)[1]['parentHash']=='first'
note=app.collect_art.make_note(second,app.JOBS,app.FILES,'studio')
assert note.index('Edit first')<note.index('Edit second') and 'Edit third' not in note
third['editStep']['sourceHash']='changed'
try:
    app.creative_history(third)
except ValueError:
    pass
else:
    raise AssertionError('Accepted an edit with a mismatched source')
del app.JOBS['series']
for item in (first,second,third):
    del app.FILES[item['file']]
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
import json
from urllib.parse import urlencode
layer=dict(kind='star',x=.4,y=.6,radius=.4,turn=15,sides=5,weight=1,opacity=.7,ink='jade')
inks=['#253422','#72858e','#bbc382','#332244','#221100','#bb1166','#176699','#66eebc']
tinted=dict(layer,ink=inks[0],palette=inks[:5])
variants=app.constructions.series([layer,tinted],1,'ink',inks)
assert [v for v,_ in variants]==inks
assert all(pair==[layer,dict(tinted,ink=v)] for v,pair in variants)
for invalid in [inks[:7],inks[:-1]+['#253422'],inks[:-1]+['url(bad)'],inks[::-1]]:
    try:
        app.constructions.series([tinted],0,'ink',invalid)
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid ink field accepted')
path=dict(layer,kind='path',points=[[-1,0],[0,1],[.5,.5]])
for figure,axis in [(path,'turn'),(layer,'sides'),(dict(layer,kind='circle'),'radius')]:
    variants=app.constructions.series([figure],0,axis)
    assert len({v for v,_ in variants})==8 and variants[0][1]==[figure]
url=app.construction_request(dict(file=y['file'],hash=y['hash'],layers=[layer,path],index=1,axis='turn'))['url']
drawings=app.resolve(url)['images']
assert len(drawings)==8
z=drawings[0]
assert app.spec(dict(file=z['file'],hash=z['hash'],mode='evolve',axis='denoise',values=[.5]))[0]==z
for family in ('vesica','rosette','mandala'):
    settings=dict(plate=dict(family=family,ratio='1:1',phase=90,depth=2),palette='Garnet',region='plate')
    recipe=dict(image=x['file'],settings=settings)
    url='http://'+app.HOST+app.URL.replace('field.html','studio.html')+'?'+urlencode(dict(recipe=json.dumps(recipe)))
    assert app.resolve(url)['incantation']['settings']['plate']['family']==family
    for layer in (['lens','crescents'] if family=='vesica' else ['inlay','nodes','seams']):
        mask=app.geometry.panel(app.geometry.recipe(dict(settings['plate'],layer=layer)),256)
        assert mask.getextrema()==(0,255)
    assert app.print_request(dict(request,action='thumb',settings=settings))
from PIL import Image
for axis in app.printroom.COLOR_STEPS:
    variants=app.printroom.color_series(app.printroom.validate(settings),axis)
    assert len({tuple(v['settings']['colors']) for v in variants})==8
    assert variants[0]['settings']['colors']==app.printroom.PALETTES['Garnet']
photo=dict(settings,region='image',tone=.86,finish='flat')
assert app.printroom.render(Image.new('RGB',(400,600)),app.printroom.validate(photo),220).size==(147,220)
for treatment in [settings,photo]:
    packet=dict(request,action='variations',settings=treatment,axis='temperature')
    previews=app.print_request(packet)['variants']
    saved=app.resolve(app.print_request(dict(packet,action='color'))['url'])['images']
    assert len(previews)==len(saved)==8
    assert [v['settings'] for v in previews]==[x['printSettings'] for x in saved]
    assert all(item['plate']==saved[0]['plate'] for item in saved)
from io import BytesIO
lotus=app.geometry.recipe(dict(family='mandala',ratio='3:2',phase=15,depth=4,weight=9))
pigments=app.printroom.PALETTES['Verdigris']
with Image.open(BytesIO(app.geometry.plate(lotus,256,colors=pigments))) as preview:
    assert json.loads(preview.info['palette'])==pigments
    assert json.loads(preview.info['geometry'])==lotus
    flat=app.printroom.validate(dict(plate=lotus,palette='Verdigris',region='plate',finish='flat'))
    assert app.printroom.render(Image.new('RGB',(256,256)),flat,256).tobytes()==preview.tobytes()
with Image.open(BytesIO(app.geometry.plate(lotus,256))) as mask:
    assert mask.mode=='L' and 'palette' not in mask.info
layers=app.printroom.validate_layers([
    dict(kind='pigment',settings=flat,opacity=.25),
    dict(kind='geometry',settings=flat,opacity=.4),
    dict(kind='construction',figures=[tinted,path]),
    dict(kind='finish',finish='paper',opacity=.5)])
base=dict(file=x['file'],hash=x['hash'],layers=layers,action='field',index=2,axis='sides')
proofs=app.print_request(dict(base,action='variations'))['variants']
cells=app.resolve(app.print_request(base)['url'])['images']
assert len(proofs)==len(cells)==len({c['hash'] for c in cells})==8
assert cells[0]['printLayers']==layers
for proof,cell in zip(proofs,cells):
    assert cell['printLayers']==layers[:2]+[proof['layer']]+layers[3:]
    assert proof['layer']['figures'][1]==path
assert app.spec(dict(file=cells[1]['file'],hash=cells[1]['hash'],mode='evolve',axis='denoise',values=[.5]))[0]==cells[1]
source=Image.new('RGB',(240,300),'navy')
render=app.printroom.render_layers
assert render(source,[dict(l,visible=False) for l in layers]).tobytes()==source.tobytes()
assert render(source,layers).tobytes()!=render(source,layers[::-1]).tobytes()
import ideogram_worker as edits
def dry(**options):
    return edits.submit(app.STORE,app.current.get(),lambda ref:x,dict(mode='transform',**options),True,app.remember)
assert dry(instructions=['Moss'],copies=8)['count']==8
assert dry(instructions=['Ice','Snow'],sequence=True)['sequence']
for bad in [dict(instructions=[]),dict(instructions=['Moss'],copies=9),dict(instructions=['Moss'],copies=2,sequence=True),
            dict(instructions=['A'],reference='same image'),dict(instructions=['A'],host='untrusted')]:
    try:
        dry(**bad)
    except ValueError:
        continue
    raise AssertionError('Invalid edit accepted')
matrix=app.print_request(dict(request,action='field',row='finish',settings=settings))
rows=app.resolve(matrix['url'])['images']
assert len(rows)==24
assert len({(item['params']['palette'],item['params']['finish']) for item in rows})==24
plan=app.normalize(dict(file=rows[0]['file'],hash=rows[0]['hash'],mode='evolve',axis='denoise',values=[.3,.48,.62,.76,.88],prompt='Study'))
assert len(list(app.cells(app.spec(plan)[1])))==5
def work(action,actor=app.current.get(),**data):
    return app.workbench.studio_work(app.STORE,actor,dict(action=action,**data),app.JOBS,app.FILES)

def blocked(action,**data):
    try:
        work(action,**data)
    except ValueError:
        return
    raise AssertionError('Unsafe work action accepted')

other=app.studios.Studio('guest')
record=dict(id='a'*32,tool='variations',file=cells[0]['file'],version=0,title='Study',state=dict(mask={'strokes':[[1,2]]}))
assert work('save',**record)['version']==1
blocked('save',**record)
assert not work('list',other)['items']
blocked('open',actor=other,id=record['id'])
blocked('binField',actor=other,id=cells[0]['k'])
blocked('binField',id='../starter')
key=cells[0]['k']
original=app.queue.read(app.STORE,key)
blocked('renameField',actor=other,id=key,name='Another name')
blocked('renameField',id=key,name='x'*101)
work('renameField',id=key,name='  Green   gate ')
assert app.queue.read(app.STORE,key)==dict(original,displayName='Green gate')
blocked('renameField',id=key,name='Stale')
work('renameField',id=key,name='',previous='Green gate')
assert app.queue.read(app.STORE,key)==original
for key in [y['k'],cells[0]['k']]:
    work('binField',id=key)
    blocked('renameField',id=key,name='Hidden')
    stamp=app.queue.read(app.STORE,key)['binned']
    blocked('deleteField',id=key,confirm=stamp)
    work('restoreField',id=key)
    assert 'binned' not in app.queue.read(app.STORE,key)
    blocked('deleteField',id=key,confirm=stamp)
key=record['id']
work('bin',id=key,version=1)
work('restore',id=key,version=2)
assert work('open',id=key)['state']==record['state']
work('bin',id=key,version=3)
work('delete',id=key,version=4,confirm=work('open',id=key)['binned'])
assert not work('list')['items']
temp_id=app.print_request(request)['id']
work('binField',id=temp_id)
work('deleteField',id=temp_id,confirm=app.JOBS[temp_id]['binned'])
assert temp_id not in app.JOBS and not app.STORE.folder(temp_id).exists()
print('Private work, restore, dependencies and field removal passed')
print('Starter assets, print, URL resolution and SDXL planning passed')
""")
        run("scripts/check_fields.py")
        run("scripts/check_queue.py")


if __name__ == "__main__":
    verify()
