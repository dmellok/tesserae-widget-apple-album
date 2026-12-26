"""picture_apple_album, Auto and Match the frame orientation. Runs on a seeded
CloudKit manifest whose download links are still good; no network."""

from __future__ import annotations

import importlib.util
import json
import threading
import time
from pathlib import Path
from unittest.mock import patch

TOKEN = "0AbCdEfGhIjKlMnOpQrStUvWx"
LINK = f"https://photos.icloud.com/shared/album/{TOKEN}/"
BOTH = ["landscape", "portrait"]
WIDE = {"cell_w": 800, "cell_h": 480}
TALL = {"cell_w": 480, "cell_h": 800}


def _load_server():
    spec = importlib.util.spec_from_file_location(
        "aa_server_orientation", Path(__file__).resolve().parents[1] / "server.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _no_network(*_a, **_k):
    raise AssertionError("must not use the network")


def _photo(guid, w, h):
    return {
        "guid": guid,
        "master": f"M-{guid}",
        "dateCreated": None,
        "on": "asset",
        "field": "resJPEGFullRes",
        "url": f"https://cvws.icloud-content.com/{guid}.jpg",
        "url_expires": time.time() + 3600,
        "width": w,
        "height": h,
    }


MIXED = [_photo("L1", 4000, 2250), _photo("P1", 2250, 4000), _photo("S1", 3000, 3000)]


def _seed(server, tmp_path, photos=MIXED):
    manifest = {
        "system": server.CLOUDKIT,
        "stream": "Trip",
        "owner": "",
        "photos": photos,
    }
    path = tmp_path / f"manifest_{server._safe_cache_key(TOKEN)}.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")


def _fetch(server, tmp_path, options, **ctx):
    with patch("urllib.request.urlopen", side_effect=_no_network):
        return server.fetch(
            {"album": LINK, **options}, {}, ctx={"data_dir": str(tmp_path), **ctx}
        )


def _drawn(server, tmp_path, options, **ctx):
    """The photos fetch draws over many renders."""
    return {_fetch(server, tmp_path, options, **ctx)["guid"] for _ in range(60)}


def test_auto_on_mixed_frames_matches_the_cell(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path)
    opts = {"orientation": "auto"}
    assert _drawn(server, tmp_path, opts, frame_shapes=BOTH, **WIDE) == {"L1", "S1"}
    assert _drawn(server, tmp_path, opts, frame_shapes=BOTH, **TALL) == {"P1", "S1"}
    # Unknown cell size: the panel's decides.
    panel = {"cell_w": 0, "cell_h": 0, "panel_w": 480, "panel_h": 800}
    assert _drawn(server, tmp_path, opts, frame_shapes=BOTH, **panel) == {"P1", "S1"}
    # Square cell: no shape to match.
    square = {"cell_w": 600, "cell_h": 600}
    assert _drawn(server, tmp_path, opts, frame_shapes=BOTH, **square) == {
        "L1",
        "P1",
        "S1",
    }


def test_auto_is_any_on_one_frame_shape_or_none(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path)
    everything = {"L1", "P1", "S1"}
    for opts in ({"orientation": "auto"},):
        assert (
            _drawn(server, tmp_path, opts, frame_shapes=["landscape"], **WIDE)
            == everything
        )
        assert _drawn(server, tmp_path, opts, **WIDE) == everything


def test_any_is_the_default_and_auto_is_offered() -> None:
    manifest = json.loads(
        (Path(__file__).resolve().parents[1] / "plugin.json").read_text(
            encoding="utf-8"
        )
    )
    o = next(o for o in manifest["cell_options"] if o["name"] == "orientation")
    assert o["default"] == "any"
    assert [c["value"] for c in o["choices"]] == [
        "auto",
        "frame",
        "any",
        "portrait",
        "landscape",
        "square",
        "splitview",
    ]


def test_match_the_frame_filters_on_any_frame(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path)
    opts = {"orientation": "frame"}
    assert _drawn(server, tmp_path, opts, **WIDE) == {"L1", "S1"}
    assert _drawn(server, tmp_path, opts, frame_shapes=["portrait"], **TALL) == {
        "P1",
        "S1",
    }
    assert _fetch(server, tmp_path, opts, **WIDE)["count"] == 2


def test_match_the_frame_falls_back_to_the_whole_album(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path, [_photo("P1", 2250, 4000), _photo("P2", 2250, 4000)])
    for orientation in ("frame", "auto"):
        out = _fetch(
            server, tmp_path, {"orientation": orientation}, frame_shapes=BOTH, **WIDE
        )
        assert "error" not in out and out["count"] == 2


def test_match_the_frame_keeps_a_sequence_per_frame_shape(tmp_path) -> None:
    server = _load_server()
    _seed(
        server,
        tmp_path,
        [_photo("L1", 4000, 2250), _photo("P1", 2250, 4000), _photo("L2", 4000, 2250)],
    )
    opts = {"orientation": "frame", "mode": "sequential"}
    ids = [
        _fetch(server, tmp_path, opts, **c)["guid"] for c in (WIDE, TALL, WIDE, TALL)
    ]
    assert ids == ["L1", "P1", "L2", "P1"]


def test_lineups_list_only_what_each_frame_is_shown(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path)
    wide = {"data_dir": str(tmp_path), "frame_shapes": BOTH, **WIDE}
    tall = {"data_dir": str(tmp_path), "frame_shapes": BOTH, **TALL}
    with patch("urllib.request.urlopen", side_effect=_no_network):
        for orientation in ("auto", "frame"):
            opts = {"album": LINK, "orientation": orientation}
            assert [i["key"] for i in server.lineup_items(opts, ctx=wide)] == [
                "L1",
                "S1",
            ]
            assert [i["key"] for i in server.lineup_items(opts, ctx=tall)] == [
                "P1",
                "S1",
            ]
            assert server.lineup_item_count(opts, ctx=wide) == 2
        # Any, and nothing saved (which reads as the default, Any): everything.
        for orientation in ("any", None):
            any_opts = {"album": LINK, "orientation": orientation}
            assert server.lineup_item_count(any_opts, ctx=wide) == 3
            assert server.lineup_item_count(any_opts, ctx=tall) == 3
        one_shape = {**wide, "frame_shapes": ["landscape"]}
        auto = {"album": LINK, "orientation": "auto"}
        assert server.lineup_item_count(auto, ctx=one_shape) == 3


def test_pinned_photo_ignores_match_the_frame(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path)
    out = _fetch(
        server, tmp_path, {"orientation": "frame", "pinned_asset": "P1"}, **WIDE
    )
    assert out["guid"] == "P1"


def test_an_unset_orientation_is_any_in_a_render_and_in_lineups(tmp_path) -> None:
    """A cell saved before the option had Auto keeps showing every photo on a
    dashboard that is on both frame shapes, and Lineups lists the same set."""
    server = _load_server()
    _seed(server, tmp_path)
    everything = {"L1", "P1", "S1"}
    for ctx in (WIDE, TALL):
        assert _drawn(server, tmp_path, {}, frame_shapes=BOTH, **ctx) == everything
        listing = {"data_dir": str(tmp_path), "frame_shapes": BOTH, **ctx}
        with patch("urllib.request.urlopen", side_effect=_no_network):
            keys = {i["key"] for i in server.lineup_items({"album": LINK}, ctx=listing)}
        assert keys == everything


def test_split_view_controls_follow_orientation() -> None:
    manifest = json.loads((Path(__file__).resolve().parents[1] / "plugin.json").read_text())
    opts = {o["name"]: o for o in manifest["cell_options"]}
    assert opts["scale"]["default"] == "fill"
    assert opts["mode"]["default"] == "random"
    for key in ("pair_gap", "pair_divider"):
        assert opts[key]["advanced"] and opts[key]["show_if"] == {"orientation": "splitview"}
    assert [opts["pair_gap"][key] for key in ("min", "default", "max")] == [0, 2, 100]
    assert opts["pair_divider"]["default"] == "background"
    assert [c["value"] for c in opts["pair_divider"]["choices"]] == ["background", "white", "black"]


def test_split_pairs_in_both_directions_and_lists_the_whole_album(tmp_path) -> None:
    server = _load_server()
    photos = [*MIXED, _photo("P2", 600, 800), _photo("L2", 800, 600)]
    _seed(server, tmp_path, photos)
    opts = {"orientation": "splitview"}
    for ctx, first, layout, second in [
        (WIDE, 1, "row", 3),
        (TALL, 0, "column", 4),
        ({"panel_w": 800, "panel_h": 480}, 1, "row", 3),
    ]:
        with patch.object(server.random, "choice", side_effect=[photos[first], photos[second]]):
            out = _fetch(server, tmp_path, opts, **ctx)
        assert out["pair_layout"] == layout and out["pair_gap"] == 2
        assert out["url"] == photos[first]["url"] and out["pair_mate_url"] == photos[second]["url"]
        assert out["count"] == len(photos)
    assert server.lineup_item_count(
        {"album": LINK, **opts}, ctx={"data_dir": str(tmp_path), **WIDE}
    ) == len(photos)


def test_split_requires_two_distinct_opposite_photos(tmp_path) -> None:
    server = _load_server()
    first = MIXED[1]
    mate = _photo("P2", 600, 800)
    for ctx, photos in [
        (WIDE, [first]),
        (WIDE, [first, first, *MIXED]),
        (WIDE, [first, {**mate, "master": first["master"]}]),
        (WIDE, [first, {**mate, "width": None}]),
        (WIDE, [first, {**mate, "guid": ""}]),
        (TALL, [first, mate]),
        (WIDE, [MIXED[2], first, mate]),
        ({"cell_w": 500, "cell_h": 500}, [first, mate]),
        ({"cell_w": "?", "cell_h": 800}, [first, mate]),
    ]:
        _seed(server, tmp_path, photos)
        with patch.object(server.random, "choice", side_effect=lambda pool: pool[0]):
            out = _fetch(server, tmp_path, {"orientation": "splitview"}, **ctx)
        assert out["url"] == photos[0]["url"] and "pair_mate_url" not in out


def test_split_preserves_pins_and_sequential_rotation(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path, [MIXED[1], _photo("P2", 1200, 1600)])
    opts = {"orientation": "splitview"}
    for pinned in ({"pinned_asset": "P2"}, {"pinned_asset": "P2", "mode": "sequential"}):
        out = _fetch(server, tmp_path, {**opts, **pinned}, **WIDE)
        assert out["guid"] == "P2" and "pair_mate_url" not in out
    assert not list(tmp_path.glob(".seq_idx_*"))
    for shape, expected in (("splitview", "P1"), ("any", "P2"), ("splitview", "P1")):
        out = _fetch(server, tmp_path, {"orientation": shape, "mode": "sequential"}, **WIDE)
        assert out["guid"] == expected and "pair_mate_url" not in out


def test_split_legacy_album_requests_one_signed_url_per_pane(tmp_path) -> None:
    server = _load_server()
    photos = [MIXED[1], _photo("P2", 600, 800)]
    manifest = {"base": "https://example.invalid/", "photos": photos}
    with (
        patch.object(server, "_load_manifest", return_value=manifest),
        patch.object(server, "_asset_url_for", side_effect=lambda *a, **kw: a[2]["url"]) as resolve,
    ):
        for ctx, gap, target in [
            (WIDE, 0, (400, 480)),
            (WIDE, 17, (392, 480)),
            ({"cell_w": 120, "cell_h": 100}, 100, (30, 100)),
        ]:
            resolve.reset_mock()
            out = _fetch(server, tmp_path, {"orientation": "splitview", "pair_gap": gap}, **ctx)
            assert out["url"] != out["pair_mate_url"]
            assert [call.args[-1] for call in resolve.call_args_list] == [target, target]


def test_split_falls_back_if_the_second_lookup_times_out(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path, [MIXED[1], {**_photo("P2", 600, 800), "url_expires": 0}])
    with (
        patch.object(server.random, "choice", side_effect=lambda pool: pool[0]),
        patch("urllib.request.urlopen", side_effect=TimeoutError) as lookup,
    ):
        out = server.fetch(
            {"album": LINK, "orientation": "splitview"}, {}, ctx={"data_dir": str(tmp_path), **WIDE}
        )
    assert out["url"] == MIXED[1]["url"] and "pair_mate_url" not in out
    assert lookup.call_count == 1 and 0 < lookup.call_args.kwargs["timeout"] <= 2
    assert server._MATE_DEADLINE.get() is None


def test_split_discards_duplicates_and_expired_links(tmp_path) -> None:
    server = _load_server()
    _seed(server, tmp_path, [MIXED[1], _photo("P2", 1200, 1600)])
    with patch.object(server.random, "choice", side_effect=lambda pool: pool[0]):
        for result in (None, MIXED[1]["url"], server.AlbumError("gone"), TimeoutError()):
            for retry in ("full", TimeoutError()):
                with patch.object(
                    server, "_ck_asset_url_for", side_effect=[MIXED[1]["url"], None, result, None, retry]
                ) as resolve:
                    out = _fetch(server, tmp_path, {"orientation": "splitview"}, **WIDE)
                assert resolve.call_args.args[-1] == (800, 480)
                assert out["url"] == ("full" if retry == "full" else MIXED[1]["url"])
                assert "pair_mate_url" not in out


def test_split_uses_surviving_photo_and_its_caption(tmp_path) -> None:
    server = _load_server()
    mate = {**_photo("P2", 1200, 1600), "dateCreated": "2025-01-01"}
    _seed(server, tmp_path, [MIXED[1], mate])
    with patch.object(server.random, "choice", side_effect=lambda pool: pool[0]):
        for result in (None, server.AlbumError("removed"), TimeoutError()):
            with patch.object(server, "_ck_asset_url_for", side_effect=[result, mate["url"]]) as resolve:
                out = _fetch(server, tmp_path, {"orientation": "splitview"}, **WIDE)
            assert resolve.call_args.args[-1] == (800, 480)
            assert out["url"] == mate["url"] and "pair_mate_url" not in out
            assert out["guid"] == mate["guid"] and out["date"] == mate["dateCreated"]


def test_split_bounds_wait_and_workers_during_a_stalled_read(tmp_path) -> None:
    server = _load_server()
    server.MATE_WAIT_S = 0.1
    server.MATE_WORKERS = 1
    release = threading.Event()
    started = threading.Event()

    def stalled_read():
        started.set()
        release.wait(3)
        raise TimeoutError

    with (
        patch.object(server.random, "choice", side_effect=lambda pool: pool[0]),
        patch("urllib.request.urlopen") as lookup,
    ):
        lookup.return_value.__enter__.return_value.read.side_effect = stalled_read
        try:
            for guid in ("P2", "P3"):
                _seed(server, tmp_path, [MIXED[1], {**_photo(guid, 600, 800), "url_expires": 0}])
                start = time.monotonic()
                out = server.fetch(
                    {"album": LINK, "orientation": "splitview"},
                    {},
                    ctx={"data_dir": str(tmp_path), **WIDE},
                )
                assert time.monotonic() - start < 1
                assert started.is_set()
                assert out["url"] == MIXED[1]["url"] and "pair_mate_url" not in out
            assert lookup.call_count == 1
        finally:
            release.set()


def test_split_keeps_cached_mate_even_if_upgrade_stalls_or_workers_are_busy(tmp_path) -> None:
    server = _load_server()
    first = {**MIXED[1], "url_expires": 0}
    for width, height, workers in [(450, 600, 4), (450, 600, 0), (1200, 1600, 0)]:
        mate = _photo("P2", width, height)
        server.MATE_WORKERS = workers
        _seed(server, tmp_path, [first, mate])
        with (
            patch.object(server.random, "choice", side_effect=lambda pool: pool[0]),
            patch.object(server, "_ck_call", side_effect=TimeoutError) as lookup,
        ):
            out = _fetch(server, tmp_path, {"orientation": "splitview"}, **WIDE)
        assert out["url"] == mate["url"] and out["guid"] == mate["guid"]
        assert lookup.call_count == (2 if workers else 1)


def test_split_only_discards_cached_survivor_on_confirmed_removal(tmp_path) -> None:
    server = _load_server()
    small = _photo("P2", 450, 600)
    expired = {**MIXED[1], "url_expires": 0}
    for code in ("NOT_FOUND", "SERVICE_UNAVAILABLE", None):
        records = [{"recordName": small["master"], "serverErrorCode": code}] if code else []
        for photos in ([expired, small], [small, expired]):
            _seed(server, tmp_path, photos)
            with (
                patch.object(server.random, "choice", side_effect=lambda pool: pool[0]),
                patch.object(server, "_ck_call", return_value=(200, {"records": records})),
            ):
                out = _fetch(server, tmp_path, {"orientation": "splitview"}, **WIDE)
            if code == "NOT_FOUND":
                assert out["url"] is None and "signed URL" in out["error"]
            else:
                assert out["url"] == small["url"] and out["guid"] == small["guid"]
