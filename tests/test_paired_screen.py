from xml.etree import ElementTree

from extension.paired_screen import ROOT, classification, interval, pairs, NEW, ORIGINAL
from extension.plot_sign_dimensions import RESULTS, render


def test_cutoffs():
    assert classification(50, 201)["matches"] and classification(150, 201)["matches"]
    assert not classification(49, 201)["matches"]
    assert not classification(151, 201)["matches"]
    assert not classification(100, 200)["matches"]
    assert classification(100, 800)["bounds_inside"]
    assert not classification(50, 201)["bounds_inside"]
    assert interval(0)[0] == 0 and interval(2000)[1] == 1


def test_screen_and_figure():
    folder = ROOT/"results/sign-defaults"
    rows = pairs(ORIGINAL) + pairs(NEW)
    assert len(rows) == 45
    assert len({(r["method"], r["dz"]) for r in rows}) == 45
    svg = render(RESULTS/"rates.csv", folder/"rates.csv")
    assert (folder/"rates.svg").read_text() == svg
    rects = ElementTree.fromstring(svg).iter("{http://www.w3.org/2000/svg}rect")
    assert sum(r.get("width") == "80" for r in rects) == 90
