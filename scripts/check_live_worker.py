"""Opt-in end-to-end check. Creates two personal fields and four real SDXL images."""
import argparse
import json
import time
from urllib.parse import urlencode

from PIL import Image
from field_client import call, PAGE
from storage import STORE
from sweep import sha256


def render(options):
    assert call("plan",options)["count"]==2
    key=call("start",options)["id"]
    url=PAGE+"?run="+key
    print(url,flush=True)
    previous=None
    deadline=time.monotonic()+1500
    while time.monotonic()<deadline:
        data=call("resolve",dict(url=url))
        j=data["lineage"][-1]
        state=(j["status"],len(data["images"]))
        if state!=previous:
            print(key,*state,flush=True)
            previous=state
        if j["status"]=="complete":
            break
        if j["status"] not in ("queued","running"):
            raise RuntimeError(j.get("error",state))
        time.sleep(1)
    else:
        raise TimeoutError("Inspect field and receipts before retrying "+key)
    assert len(data["images"])==2
    for i,x in enumerate(data["images"]):
        path=STORE.media(x["file"])
        assert sha256(path)==x["hash"]
        with Image.open(path) as image:
            image.load()
            assert image.size==(768,768)
            rec=json.loads(image.info["experiment"])
        assert rec["runtime"]["worker"]==j["worker"]
        assert rec["context"]["parent_sha256"]==j["parentHash"]
        graph=STORE.folder(key)/"graphs"
        receipt=json.loads((graph/f"{i:03d}-submitted.json").read_text())
        assert receipt["prompt_id"] and (graph/f"{i:03d}-history.json").is_file()
    return data


def verify():
    worker=call("worker")
    if not worker["online"] or worker["activeAcrossStudios"]:
        raise RuntimeError("Wait for an idle online worker.")
    parent=render(dict(mode="prompt",axis="seed",values=[61213,61214],base=dict(steps=22,cfg=6),
        prompt="A single monumental circular carved stone doorway in a lush fern forest, another distant pine woodland visible through the opening, weathered basalt, moss, green light, fine mist, atmospheric landscape photograph"))
    x=parent["images"][0]
    url=PAGE+"?"+urlencode(dict(run=x["k"],image=x["file"]))
    child=render(dict(url=url,mode="evolve",axis="denoise",values=[.35,.62],
        prompt="Ancient mossy basalt portal in a deep green woodland, intricate radial carvings on the stone, golden autumn woods beyond the arch, ethereal morning light, cinematic photograph"))
    assert [j["id"] for j in child["lineage"]]==[x["k"],child["run"]]
    assert child["lineage"][-1]["parentHash"]==x["hash"]
    assert [y["params"]["denoise"] for y in child["images"]]==[.35,.62]
    print("Verified parent, Evolve lineage, original hashes, worker and receipts")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render",action="store_true",required=True)
    parser.parse_args()
    verify()
