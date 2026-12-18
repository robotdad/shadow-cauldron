"""Read-only integrity and lineage checks. No jobs submitted."""
import json
import numpy as np
from PIL import Image
import field_server as app
import field_worker as worker

def verify():
    catalog = json.loads((app.HOME / 'catalog.js').read_text(encoding='utf-8').split('=',1)[1])
    items = [x for rows in catalog.values() if isinstance(rows,list) for x in rows]
    index=app.STORE.folder("seedplates")/"catalog.json"
    if index.is_file():
        items.extend(json.loads(index.read_text(encoding="utf8")))
    jobs = [json.loads(p.read_text()) for p in app.STORE.manifests()]
    all_images = items + [x for j in jobs for x in j['images']]
    by_file = {x['file']:x for x in all_images}
    graphs = {}
    for x in all_images:
        path = app.STORE.media(x['file'])
        assert app.sha256(path) == x['hash'], path
        if x.get("starter"):
            record=json.loads((app.STORE.media(x["meta"])).read_text(encoding="utf8"))
            assert record.pop("asset")==x
            assert record["kind"]=="geometry" and record["settings"]["plate"]==x["plate"]
            with Image.open(path) as img:
                assert json.loads(img.info["printroom"])==record
                assert app.printroom.render(Image.new("RGB",img.size),record["settings"]).tobytes()==img.tobytes()
            graphs[x["file"]]=None
            continue
        if x.get("construction"):
            record=json.loads(app.STORE.media(x["meta"]).read_text(encoding="utf8"))
            assert record.pop("asset")==x and record["layers"]==x["construction"]
            with Image.open(path) as img, Image.open(app.STORE.media(record["parent"])) as source:
                assert json.loads(img.info["construction"])==record
                assert app.constructions.render(source,record["layers"]).tobytes()==img.tobytes()
            graphs[x["file"]]=None
            continue
        if x.get("printLayers"):
            record=json.loads(app.STORE.media(x["meta"]).read_text(encoding="utf8"))
            assert record.pop("asset")==x and record["layers"]==x["printLayers"]
            assert by_file[record["parent"]]["hash"]==record["parentHash"]
            with Image.open(path) as img, Image.open(app.STORE.media(record["parent"])) as source:
                assert json.loads(img.info["printroom"])==record
                assert app.printroom.render_layers(source,record["layers"],record["size"]).tobytes()==img.tobytes()
            graphs[x["file"]]=None
            continue
        if x.get("printSettings"):
            record=json.loads((app.STORE.media(x["meta"])).read_text(encoding="utf8"))
            assert record.pop("asset")==x
            assert record["settings"]==x["printSettings"]
            assert record["parentHash"]==by_file[record["parent"]]["hash"]
            with Image.open(path) as img:
                assert json.loads(img.info["printroom"])==record
                with Image.open(app.STORE.media(record["parent"])) as source:
                    assert app.printroom.render(source,record["settings"]).tobytes()==img.tobytes()
            graphs[x["file"]]=None
            continue
        if x.get("snapshot"):
            record=json.loads(app.STORE.media(x["meta"]).read_text(encoding="utf8"))
            assert record["asset"]==x
            with Image.open(path) as image:
                assert not image.info
            graphs[x["file"]]=None
            continue
        if x.get("imported"):
            record=json.loads((app.STORE.media(x["meta"])).read_text(encoding="utf8"))
            original=app.STORE.media(record["originalRef"]) if "originalRef" in record else app.ROOT/record["original"]
            assert record["asset"]==x and app.sha256(original)==x["hash"]
            graphs[x["file"]]=None
            continue
        with Image.open(path) as image:
            image.load()
            data = json.loads(image.info['experiment'])
        graphs[x['file']] = data['generation_graph']
        assert graphs[x['file']] == json.loads((app.STORE.media(x['meta'])).read_text())['generation_graph']
        if x.get('aux'):
            assert (app.STORE.media(x['aux'])).is_file()
        if x.get("thumb"):
            with Image.open(app.STORE.media(x["thumb"])) as thumb:
                thumb.load()
                assert max(thumb.size) == 320
        worker.prepare(x)
    for j in jobs:
        if j.get('mode')=='prompt':
            assert j['parent'] is j['parentRun'] is j['parentHash'] is None
        else:
            assert j['parentHash'] == by_file[j['parent']]['hash']
        if j.get("mode")=="construction":
            expected=app.constructions.series(j["images"][0]["construction"],j["index"],j["axis"],j["values"])
            assert [(x["params"][j["axis"]],x["construction"]) for x in j["images"]]==expected
            continue
        if j.get("mode")=="layers":
            assert j["values"]==[x["params"]["printLayer"] for x in j["images"]]
            if "variation" in j:
                expected=app.printroom.layer_series(j["images"][0]["printLayers"],j["index"],j["variation"],j["figure"])
                assert expected==[(x["params"]["printLayer"],x["printLayers"]) for x in j["images"]]
            continue
        if j.get("mode")=="color":
            variants=app.printroom.color_series(j["images"][0]["printSettings"],j["axis"])
            assert j["values"]==[v["value"] for v in variants]
            assert [x["printSettings"] for x in j["images"]]==[v["settings"] for v in variants]
            assert [x["params"][j["axis"]] for x in j["images"]]==j["values"]
            continue
        if j.get("mode")=="print":
            assert len(j["images"])==len(list(app.cells(j)))
            for changes,x in zip(app.cells(j),j["images"]):
                assert all(x["printSettings"][k]==v for k,v in changes.items())
            continue
        if j.get("mode")=="import":
            sources={j["parent"]:j["parentHash"]}
            for item in j["images"]:
                record=json.loads(app.STORE.media(item["meta"]).read_text(encoding="utf8"))
                step=item.get("editStep",{})
                source=step.get("source",j["parent"])
                digest=step.get("sourceHash",j["parentHash"])
                assert sources[source]==digest==record["receipt"]["source_sha256"]
                assert record["story"]==j["story"]
                sources[item["file"]]=item["hash"]
            continue
        grid = list(app.cells(j))
        if j['status'] == 'complete':
            assert len(j['images']) == len(grid)
        for i,x in enumerate(j['images']):
            if j.get("creativeHistory"):
                entry=json.loads((app.STORE.media(x["meta"])).read_text(encoding="utf8"))
                assert entry["context"]["creativeHistory"]==j["creativeHistory"]
            src = graphs.get(j['parent'])
            dst = graphs[x['file']]
            if j.get("mode")=="prompt":
                assert dst["4"]["class_type"]=="EmptyLatentImage"
                assert dst["2"]["inputs"]["text"]==j["prompt"]
                assert dst["3"]["inputs"]["text"]==j["negative"]
                assert all(dst["5"]["inputs"][k]==v for k,v in {**j["base"],**grid[i]}.items())
            elif j.get("mode")=="seed":
                assert dst["4"]["class_type"]=="EmptyLatentImage"
                assert dst["5"]["inputs"]["plate"]==["13",0]
                path=app.STORE.folder(j["id"])/f"inputs/geometry-{i:03d}.png"
                if not path.exists():
                    path=app.STORE.folder(j["id"])/"inputs/geometry.png"
                assert path.read_bytes()==app.geometry.plate(x["plate"],768)
                for k,v in grid[i].items():
                    if k in app.PLATE_AXES:
                        assert x["plate"][app.PLATE_AXES[k]]==v
                    else:
                        assert dst["5"]["inputs"][k]==v
            elif j.get("mode","replay") != "replay":
                source = app.STORE.folder(j["id"]) / "inputs/source.png"
                parent = np.asarray(Image.open(app.STORE.media(j["parent"])).convert("RGB").resize((768,768),Image.Resampling.LANCZOS))
                assert np.array_equal(parent,np.asarray(Image.open(source)))
                assert dst["2"]["inputs"]["text"] == j["prompt"]
                assert dst["4"]["class_type"] == "VAEEncode"
                for k,v in grid[i].items():
                    assert x["params"][k] == v
                    if k in app.comp.BASE:
                        assert dst["5"]["inputs"][k] == v
                if j["mode"]=="compose":
                    assert dst["7"]["inputs"]["images"] == ["12",0]
                    mask = np.asarray(Image.open(app.STORE.media(x["aux"])))
                    paint=json.loads((app.STORE.folder(j["id"])/"inputs/paint.json").read_text())
                    if "plate" in paint:
                        paint["plate"]=x["plate"]
                    assert np.array_equal(mask,np.asarray(app.comp.paint(paint,x["params"])))
                    pixels = np.asarray(Image.open(app.STORE.media(x["file"])).convert("RGB"))
                    assert np.array_equal(pixels[mask==0],parent[mask==0])
                else:
                    assert "9" not in dst and dst["5"]["inputs"]["latent_image"] == ["4",0]
            for node in src if j.get("mode","replay") == "replay" else ():
                if node in ('7','25'):
                    continue
                if node == '5':
                    expected = dict(src[node]['inputs'])
                    expected.update(grid[i])
                    assert expected == dst[node]['inputs']
                else:
                    assert src[node] == dst[node]
            graph_dir = app.STORE.folder(j['id']) / 'graphs'
            for suffix in ('intent','submitted','history'):
                assert (graph_dir / f'{i:03d}-{suffix}.json').is_file()
    print(f'Checked {len(items)} catalog images, {len(jobs)} fields and {len(all_images)-len(items)} descendants')

if __name__ == '__main__':
    verify()
