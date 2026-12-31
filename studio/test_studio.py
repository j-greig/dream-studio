#!/usr/bin/env python3
"""Every verb once, on a studio of its own (port 8599, its own save folder). About a minute: python3 test_studio.py"""
import base64, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
HERE, PORT, TMP = Path(__file__).resolve().parent, "8599", Path(tempfile.mkdtemp())
ENV = os.environ | dict(DREAM_PORT=PORT, DREAMS=str(TMP / "dreams"))
URL = f"http://127.0.0.1:{PORT}"
bad = 0


def call(verb, headers=None, **a):
    q = urllib.request.Request(f"{URL}/api/{verb}", json.dumps(a).encode(), {"Content-Type": "application/json"} | (headers or {}))
    try:
        return json.load(urllib.request.urlopen(q, timeout=120))["ok"]
    except urllib.error.HTTPError as e:
        return f"{e.code} {json.load(e)['error']}"


def check(what, ok, got=""):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", what, "" if ok else got, flush=True)


def cells(what):
    call("save", what=what, name="t")
    import numpy as np
    f = max((TMP / "dreams").glob("data/t*.npz"), key=lambda p: p.stat().st_mtime_ns)
    z = np.load(f)
    return {k: z[k] for k in ("ch", "ink", "paper")}


door = subprocess.Popen([sys.executable, str(HERE / "serve.py"), PORT], env=ENV, stdout=subprocess.DEVNULL)
try:
    for _ in range(200):
        try:
            if call("state")["nets_ready"]:
                break
        except OSError:
            pass
        time.sleep(.2)
    check("a page from elsewhere is refused", str(call("state", {"Origin": "http://evil.example"})).startswith("403"))
    check("another host name is refused", str(call("state", {"Host": "evil.example"})).startswith("403"))
    check("plain text is refused", str(call("state", {"Content-Type": "text/plain"})).startswith("403"))
    for v, a in (("paint", dict(colour="mauve", at=[1, 1, 5, 5])), ("paint", dict(colour="blue")), ("take", dict(what="1")), ("take", dict(what="#99")), ("wipe", dict(at=[1, 1, 4, 4])), ("face", dict(name="nobody")),
                 ("dial", dict(name="volume", value=1)), ("way", dict(slot=8, way="odd")), ("undo", {}), ("nonsense", {}), ("stamp", dict(kind="ear", x=1, y=1)), ("words", dict(text="x", x=90, y=1)), ("picture", dict(source="/no/such.png"))):
        r = call(v, **a)
        check(f"{v} {a} says what is wrong", str(r).startswith("400") and len(r) > 12, r)
    import numpy as np
    call("paint", colour="black", at=[0, 0, 80, 50]); call("paint", colour="salmon", at=[20, 8, 60, 44], shape="oval")
    call("colours", swap="black=pink")
    check("black became pink", (cells("sketch")["paper"] == 13).mean() > .4 and not (cells("sketch")["paper"] == 0).any())
    call("undo")
    check("undo brings black back", (cells("sketch")["paper"] == 0).mean() > .4)
    call("colours", look="asleep"); call("colours", hue=1); call("colours", hue=2); n = cells("sketch")
    call("dream", ways=["close", "close", "odd"], seed=3, wait=True); d = cells("1")
    check("it is dreamt in the new colours", (d["paper"] == n["paper"]).mean() > .7, (d["paper"] == n["paper"]).mean())
    call("colours", look="limes"); e = cells("1")
    check("a finished dream follows, its letters as they were", (e["ch"] == d["ch"]).all() and (e["paper"] == cells("sketch")["paper"]).mean() > .7)
    check("saved after that, it can still be dreamt again", "every cell" in call("again", file=call("save", what="1", name="moved").split("/")[-1][:-4]))
    call("undo"); call("undo")
    call("colours", look="limes"); call("paint", colour="red", at=[0, 0, 10, 10]); g = cells("sketch")["paper"]
    check("what is painted after is the colour it says", (g[:10, :10] == 4).all())
    call("undo"); call("redo")
    check("undo and redo over painted colours", (cells("sketch")["paper"] == g).all())
    call("clear", what="sketch"); call("cross", a="1", b="2"); r = call("wait")
    check("two dreams crossed, three ways", [d["way"] for d in r["dreams"]] == ["halves", "patches", "bands"] and all(d["state"] == "done" for d in r["dreams"]), r["dreams"])
    f = call("film", what="2", name="f")
    check("a film of it", Path(f).suffix == ".gif" and Path(f).stat().st_size > 20000, f)
    call("colours", of="2"); call("colours", surprise=True)
    check("a wrong look is explained", "melt" in call("colours", look="nice"))
    call("clear")
    call("dial", name="care", value=5)
    call("paint", colour="salmon", at=[20, 8, 60, 44], shape="oval")
    call("paint", colour="blue", at=[0, 0, 80, 6])
    call("paint", colour=14, at=[10, 45, 70, 48], shape="line", size=1)
    call("window", colour="yellow", at=[4, 30, 24, 40], title="a name")
    for k in ("eye", "glasses", "nose", "mouth", "grin"):
        check(f"stamp {k}", str(call("stamp", kind=k, x=40, y=20)).startswith("asked"))
    call("words", text="hello", x=5, y=10)
    n = call("state")["sketch"]
    call("undo"); call("redo")
    check("undo then redo is the same", call("state")["sketch"] == n)
    s = call("dream", seed=5, wait=True)
    check("three dreams", all(d and d["state"] == "done" for d in s["dreams"]), s)
    a = cells("1")
    check("the words are kept", "".join(map(chr, a["ch"][10, 5:10])) == "hello")
    call("dream", seed=5, wait=True)
    check("same seed, same dream", all((a[k] == v).all() for k, v in cells("1").items()))
    check("the three differ", (a["paper"] != cells("2")["paper"]).mean() > .02 and (a["paper"] != cells("3")["paper"]).mean() > .1)
    check("again gives every cell", call("again", file=call("save", what="1", name="same").split("/")[-1][:-4]) == "every cell the same")
    call("take", what="1")
    call("wipe", at=[30, 20, 50, 30])
    call("dream", seed=9, wait=True)
    b = cells("1")
    out = [[not (30 <= x < 50 and 20 <= y < 30) for x in range(80)] for y in range(50)]
    check("outside the wipe nothing moves", all((a[k][out] == b[k][out]).all() for k in a))
    check("inside it something does", (a["ch"][20:30, 30:50] != b["ch"][20:30, 30:50]).mean() > .1)
    check("a wiped dream can be made again", call("again", file=max((TMP / "dreams").glob("data/t*.json"), key=lambda p: p.stat().st_mtime_ns).with_suffix("").as_posix()) == "every cell the same")
    check("doubt", "doubts" in str(call("doubt", share=.1)), call("state"))
    call("keep", at=[0, 0, 80, 50])
    check("keep takes the marks back", call("state")["sketch"]["to_dream_again"] == 0)
    call("net", net="beings", slot=1); call("net", net="bigger", slot=2); call("way", slot=3, way="mirror")
    s = call("dream", wait=True)
    check("drift, beings, bigger, mirror", all(d["state"] == "done" for d in s["dreams"]), s)
    call("clear"); call("paint", colour="pink", at=[20, 10, 60, 40]); call("words", text="hello", x=5, y=5); call("way", slot=3, way="close")
    for i, n in enumerate(("small", "beings", "bigger")):
        call("net", net=n, slot=i + 1)
    s = call("dream", wait=True)
    check("small, beings, bigger", all(d["state"] == "done" for d in s["dreams"]), s)
    a = cells("3")
    check("another net keeps words", "".join(map(chr, a["ch"][5, 5:10])) == "hello")
    check("and can dream again", call("again", file=str(max((TMP / "dreams").glob("data/t*.json"), key=lambda p: p.stat().st_mtime_ns).with_suffix(""))) == "every cell the same")
    call("net", net="desks")
    call("take", what="2")
    was = call("state")["dreams"][2]["number"]
    call("more", slot=3); time.sleep(.3); call("stop")
    check("more leaves the one you like", call("state")["dreams"][2]["number"] == was)
    check("stop", not any(d["state"] == "dreaming" for d in call("state")["dreams"]))
    check("saved and open", str(call("open", file=call("saved")[0])).startswith("opened"))
    call("panels", count=6); call("dial", name="care", value=4)
    s = call("dream", wait=True)
    check("six windows, three dreamers", len(s["dreams"]) == 6 and all(d["state"] == "done" for d in s["dreams"]), s)
    p = [cells(str(i + 1))["paper"] for i in range(6)]
    check("six drifts, all different", min((p[i] != p[j]).mean() for i in range(6) for j in range(i)) > .08, [[round(float((a != b).mean()), 2) for a in p] for b in p])
    was = [d["number"] for d in s["dreams"]]; call("dream", slot=5, wait=True); now = [d["number"] for d in call("state")["dreams"]]
    check("one window alone", [a == b for a, b in zip(was, now)] == [True] * 4 + [False, True])
    f = call("save", what="all", name="sheet"); check("every dream as one PNG", Path(f).stat().st_size > 20000, f)
    check("view and place say that no page is open", all("no page" in str(call(v, **a)) for v, a in (("view", dict(what="tidy")), ("place", dict(window="2", x=9, y=9)))))
    import re
    used = set(re.findall(r"ask\('(\w+)'", (HERE.parent / "page/studio.js").read_text()))
    known = set(json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(URL + "/api").read())["verbs"])
    check("everything the page asks for is a verb", used and used <= known, used - known)
    call("panels", close=2); check("a window closed", [d["number"] for d in call("state")["dreams"]] == [now[0], *now[2:]])
    call("dream"); time.sleep(.3); call("panels", count=1); call("dream", wait=True); call("panels", count=3)
    check("down to one while it dreams, and back to three", [bool(d) for d in call("state")["dreams"]] == [True, False, False])
    call("dream", wait=True)
    f = call("monodraw", what="canvas")
    d = json.loads(Path(f).read_text())["object_list"]
    top = next(o for o in d if o["type_id"] == 1)["subshape_refs"]
    check("a Monodraw drawing of named groups", len(top) > 3 and all(o["name"] for o in d if o["object_id"] in top))
    solid = sum(c == "█" for o in d for c in o.get("tixels", {}).get("text_content", []))
    check("its colour layers fill the screen", solid >= 4000, solid)
    was = [d["number"] for d in call("state")["dreams"]]
    call("clear"); now = call("state")
    check("clear leaves nothing on the desk", now["canvas"] == "empty" and now["dreams"] == [None] * 3 and not now["sketch"]["cells"], now)
    call("undo"); check("undo brings the three dreams back", [d["number"] for d in call("state")["dreams"]] == was)
    call("redo"); check("redo clears them again", call("state")["dreams"] == [None] * 3)
    call("live", on=True); call("face", name="archivist")
    s = call("wait")
    check("live dreams by itself", all(d["draft"] and d["state"] == "done" for d in s["dreams"]), s)
    call("live", on=False)
    png = base64.b64decode(call("look", what="all")["png"])
    (TMP / "p.png").write_bytes(png)
    check("a picture becomes a sketch", str(call("picture", source=str(TMP / "p.png"))).startswith("sketched"))
    check("a pasted picture too", str(call("picture", source="data:image/png;base64," + base64.b64encode(png).decode(), detail=1, zoom=2)).startswith("sketched"))
    call("picture", source=str(TMP / "p.png")); now = call("state")["sketch"]["cells"]
    call("paint", colour="lime", at=[0, 0, 40, 50])
    check("paint goes over a picture", now == 4000 == call("state")["sketch"]["cells"] and call("state")["sketch"]["asked"].get("lime", "0%") >= "50%", call("state")["sketch"])
    call("dial", name="care", value=4); call("dream", wait=True); call("save", what="1", name="t-picture")
    check("a dream of a picture can be made again", call("again", file="t-picture") == "every cell the same")
    ask = [dict(jsonrpc="2.0", id=1, method="initialize", params=dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="t", version="1"))), dict(jsonrpc="2.0", method="notifications/initialized"),
           dict(jsonrpc="2.0", id=2, method="tools/list"), dict(jsonrpc="2.0", id=3, method="tools/call", params=dict(name="look", arguments=dict(what="sketch"))), dict(jsonrpc="2.0", id=4, method="tools/call", params=dict(name="take", arguments=dict(what="#999")))]
    r = subprocess.run([sys.executable, str(HERE.parent / "dream"), "mcp"], input="".join(json.dumps(q) + "\n" for q in ask), capture_output=True, text=True, env=ENV, timeout=60)
    m = {q.get("id"): q for q in map(json.loads, r.stdout.splitlines())}
    check("MCP lists the verbs", len(m[2]["result"]["tools"]) > 25, r.stderr)
    check("MCP look is a picture", m[3]["result"]["content"][0]["type"] == "image", m[3])
    check("MCP says what is wrong", m[4]["result"].get("isError"), m[4])
finally:
    door.terminate()
    door.wait(10)
print("all well" if not bad else f"{bad} failed")
sys.exit(bool(bad))
