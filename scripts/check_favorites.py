"""Run with python scripts/check_favorites.py. All data is disposable."""
from pathlib import Path
from tempfile import TemporaryDirectory

from storage import FieldStorage
from studios import Studio
from workbench import studio_work


def check(root):
    a = Studio("a", True, provider="host")
    b = Studio("b", True, provider="host")
    private = Studio("a", provider="host")
    other = Studio("b", provider="host")
    shared = dict(file="a.png", hash="a")
    secret = dict(file="b.png", hash="b")
    files = {"a.png": dict(shared, k="one"), "b.png": dict(secret, k="two")}
    jobs = {"one": a.stamp(), "two": private.stamp()}

    def pick(actor, image=None, on=True, **params):
        data = dict(action="favorites") if not image else dict(
            action="favorite", items=[image], on=on, **params)
        return studio_work(FieldStorage(root, {}), actor, data, jobs, files)["items"]

    assert pick(private, secret)[0]["user"] == "a"
    assert not pick(other) and not pick(a)
    assert pick(a, shared, user="b", note="private")[0]["user"] == "a"
    assert len(pick(a, shared)) == 1
    assert "note" not in pick(b)[0]
    assert len(pick(b, shared)) == 2
    assert len(pick(b, shared, collection="Website candidates")) == 3
    assert len(pick(a, shared, False, collection="Website candidates")) == 3
    assert len(pick(a, shared, False)) == 2
    for actor, item in [(a, secret), (other, secret), (private, shared),
                        (a, dict(shared, hash="stale")), (Studio("a", True, provider="host", readonly=True), shared)]:
        try:
            pick(actor, item)
        except ValueError:
            continue
        raise AssertionError("Invalid pick accepted")
    jobs["one"]["binned"] = True
    assert not pick(a)
    del jobs["one"]["binned"]
    assert len(pick(a)) == 2
    del files["a.png"]
    assert not pick(b)
    print("Favorite persistence, attribution, isolation, collections, bin and deletion passed")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        check(Path(temp))
