"""Slider captcha unit tests using the real capture samples under 参考文件夹."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from app.browser.slider_captcha import (
    build_drag_steps,
    build_human_track,
    decode_image_data,
    extract_captcha_images,
    match_slide_x,
    page_scale_from_sizes,
)

REF = Path(__file__).resolve().parents[1] / "参考文件夹"


def _load_ref(name: str) -> str:
    return (REF / name).read_text(encoding="utf-8").strip()


@pytest.fixture(scope="module")
def sample_payload() -> dict:
    raw = _load_ref("登录-滑动验证码-响应.txt")
    return json.loads(raw)


@pytest.fixture(scope="module")
def sample_images(sample_payload: dict) -> tuple[bytes, bytes, int]:
    return extract_captcha_images(sample_payload)


def test_decode_data_url_and_raw_base64() -> None:
    png = base64.b64encode(b"\x89PNG-fake").decode()
    assert decode_image_data(f"data:image/png;base64,{png}") == b"\x89PNG-fake"
    assert decode_image_data(png) == b"\x89PNG-fake"


def test_extract_from_full_gen_response(sample_images: tuple[bytes, bytes, int]) -> None:
    bg, tg, width = sample_images
    assert width == 600
    assert len(bg) > 1000
    assert len(tg) > 1000
    # jpeg magic / png magic
    assert bg[:2] == b"\xff\xd8"
    assert tg[:4] == b"\x89PNG"


def test_extract_accepts_captcha_object_only(sample_payload: dict) -> None:
    bg, tg, width = extract_captcha_images(sample_payload["captcha"])
    assert width == 600
    assert bg and tg


def test_extract_rejects_missing_images() -> None:
    with pytest.raises(KeyError):
        extract_captcha_images({"captcha": {"type": "SLIDER"}})


def test_match_slide_x_on_capture(sample_images: tuple[bytes, bytes, int]) -> None:
    """样张真实缺口 content_x≈137（alpha 左偏移 11），拖拽距离 126。

    旧版 ddddocr.slide_match 会误报 263，因此这里校验的是
    边缘+能量共识匹配的结果，而不是 OCR 库原样输出。
    """
    bg, tg, _ = sample_images
    x = match_slide_x(tg, bg)
    assert 110 <= x <= 150, f"unexpected drag distance {x}"
    # 与 ddddocr 误报 263 明确区分
    assert x != 263


def test_build_drag_steps_sum_and_sign() -> None:
    steps = build_drag_steps(263)
    assert steps
    assert all(s > 0 for s in steps)
    assert sum(steps) == 263
    assert build_drag_steps(0) == []
    assert build_drag_steps(3) == [3]


def test_build_human_track_is_loose_not_formulaic() -> None:
    """只约束硬指标；形状允许分叉（参考包不是测试基准）。"""
    tracks = [build_human_track(129, seed=s) for s in (1, 2, 3, 42, 99)]
    for track in tracks:
        assert 30 <= len(track) <= 130
        xs = [p[0] for p in track]
        assert min(xs) >= 0
        assert max(xs) == 129
        total_t = sum(p[2] for p in track)
        assert 0.7 <= total_t <= 4.0
        ys = [p[1] for p in track]
        # y 幅度允许小（近直线）也允许中等弧，但不要离谱
        assert max(ys) - min(ys) <= 40

    # 风格应分叉：不能所有 seed 都长一个样
    shapes = [tuple(int(p[0]) for p in t[:: max(1, len(t) // 8)]) for t in tracks]
    assert len(set(shapes)) >= 3
    durs = [round(sum(p[2] for p in t), 2) for t in tracks]
    assert max(durs) - min(durs) > 0.15
    y_spans = [max(p[1] for p in t) - min(p[1] for p in t) for t in tracks]
    assert max(y_spans) - min(y_spans) >= 1


def test_check_passed_parses_common_shapes() -> None:
    from app.browser.slider_captcha import SliderCaptchaSolver as S

    assert S.check_passed({"success": True}) is True
    assert S.check_passed({"success": False}) is False
    assert S.check_passed({"result": True}) is True
    assert S.check_passed({"code": 200, "msg": "ok"}) is True
    assert S.check_passed({"code": 1, "msg": "fail"}) is False


def test_page_scale_half_for_600_to_300() -> None:
    # 背景 600→300、滑块 110→55，统一 0.5
    assert page_scale_from_sizes(600, 300) == 0.5
    assert page_scale_from_sizes(600) == 0.5
    assert page_scale_from_sizes(600, None) == 0.5
    # 相对位移 126 原图 → 63 CSS
    assert int(round(match_slide_x(*_tg_bg()) * page_scale_from_sizes(600))) == 63


def _tg_bg() -> tuple[bytes, bytes]:
    payload = json.loads(_load_ref("登录-滑动验证码-响应.txt"))
    bg, tg, _ = extract_captcha_images(payload)
    return tg, bg


class FakeActions:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def hold(self, on_ele=None):
        self.calls.append(("hold", on_ele))
        return self

    def release(self, on_ele=None):
        self.calls.append(("release", on_ele))
        return self

    def move(self, offset_x=0, offset_y=0, duration=0):
        self.calls.append(("move", offset_x, offset_y))
        return self

    def right(self, pixel: int):
        self.calls.append(("right", pixel))
        return self

    def up(self, pixel: int):
        self.calls.append(("up", pixel))
        return self

    def down(self, pixel: int):
        self.calls.append(("down", pixel))
        return self

    def wait(self, *a, **k):
        self.calls.append(("wait", a, k))
        return self


class FakeEle:
    def __init__(self, name: str) -> None:
        self.name = name

    def __bool__(self) -> bool:
        return True


class FakeTab:
    def __init__(self) -> None:
        self.actions = FakeActions()
        self._btn = FakeEle("btn")

    @property
    def listen(self):
        return None  # drag path does not need listen

    def ele(self, locator, timeout=None):
        if "slider-move-btn" in str(locator):
            return self._btn
        return None


class FakeGateway:
    def __init__(self, tab) -> None:
        self.tab = tab


def test_drag_slider_uses_hold_right_release(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.browser import slider_captcha as sc

    monkeypatch.setattr(sc.random, "random", lambda: 0.99)  # no pause jitter
    monkeypatch.setattr(sc.time, "sleep", lambda _s: None)

    tab = FakeTab()
    solver = sc.SliderCaptchaSolver(FakeGateway(tab))
    solver.drag_slider(30)

    kinds = [c[0] for c in tab.actions.calls]
    assert kinds[0] == "hold"
    assert kinds[-1] == "release"
    assert "move" in kinds
    moved = sum(c[1] for c in tab.actions.calls if c[0] == "move")
    assert moved == 30
