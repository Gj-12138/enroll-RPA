"""天爱滑块验证码：监听 gen → 匹配缺口 → 拟人轨迹拖拽 → check 轨迹校验。

- gen: ``/tacs-uc/captcha/gen`` → ``{id, captcha:{backgroundImage, templateImage, ...}}``
- check: ``/tacs-uc/captcha/check`` 会校验 trackList（网页验鼠标轨迹）
  data: ``bgImageWidth:300, bgImageHeight:180, startSlidingTime, endSlidingTime, trackList``
  trackList: ``[{x,y,type:down|move|up,t}]``，相对按下点，CSS 像素
- 按钮: ``#tianai-captcha-slider-move-btn``；拖拽 hold → move 轨迹 → release

缺口：OpenCV 边缘+能量（样张 content_x≈137）；ddddocr 仅回退。
轨迹：~83 点/1.5s，慢-快-慢，y 先正弧后回勾（对齐真实 check 包）。
"""

from __future__ import annotations

import base64
import math
import random
import time
from pathlib import Path
from typing import Any, Callable, Optional

# DrissionPage listen.targets 子串
CAPTCHA_GEN_HINT = "captcha/gen"
CAPTCHA_CHECK_HINT = "captcha/check"

# 页面按钮（参考文件夹/登录-滑动验证码-页面按钮元素.txt）
SLIDER_BTN_CSS = "#tianai-captcha-slider-move-btn"
SLIDER_BTN_FALLBACK_CSS = ".slider-move-btn"

# 常见滑块面板/底图选择器（用于换算显示宽度，找不到则按 1:1）
BG_WIDTH_CSS_CANDIDATES = (
    "css:#tianai-captcha-image-panel",
    "css:.captcha-image",
    "css:.slider-image",
    "css:#tianai-captcha .captcha_bg",
    "css:#tianai-captcha img",
)

# 河南政务服务网天爱滑块：页面 CSS 尺寸 / 原图 = 1/2
# 背景 600×360 → 300×180；滑块模板 110×360 → 55×180（叠在背景左侧）
# 拖拽量是相对当前叠放位置的位移，不是拖到绝对坐标。
PAGE_BG_WIDTH = 300.0
PAGE_BG_HEIGHT = 180.0
IMAGE_BG_WIDTH_DEFAULT = 600.0
IMAGE_BG_HEIGHT_DEFAULT = 360.0


def decode_image_data(data: str | bytes) -> bytes:
    """把 data URL / 纯 base64 / 原始字节统一成图片 bytes。"""
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    s = (data or "").strip()
    if not s:
        raise ValueError("empty image data")
    if s.startswith("data:"):
        head, _, b64 = s.partition(",")
        if not b64:
            raise ValueError(f"bad data url: {head[:40]}")
        s = b64
    # 去掉空白/换行
    s = "".join(s.split())
    return base64.b64decode(s)


def _first_str(d: dict, *keys: str) -> str:
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v:
            return v
    return ""


def extract_captcha_images(payload: Any) -> tuple[bytes, bytes, int]:
    """从 gen 响应解析 (background_bytes, template_bytes, image_width)。

    兼容：
    - 完整 JSON：``{id, captcha: {...}}``
    - 仅 captcha 对象：``{backgroundImage, templateImage, ...}``
    """
    if isinstance(payload, (str, bytes, bytearray)):
        import json

        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8", errors="replace")
        payload = json.loads(payload)

    if not isinstance(payload, dict):
        raise TypeError(f"captcha payload must be dict, got {type(payload).__name__}")

    cap = payload.get("captcha") if isinstance(payload.get("captcha"), dict) else payload

    bg_raw = _first_str(cap, "backgroundImage", "bgImage", "background", "bigImage")
    tg_raw = _first_str(cap, "templateImage", "slideImage", "template", "jigsaw", "blockImage")
    if not bg_raw or not tg_raw:
        raise KeyError(
            "captcha payload missing backgroundImage/templateImage; "
            f"keys={list(cap.keys())}"
        )

    width = cap.get("backgroundImageWidth") or cap.get("bgWidth") or cap.get("width") or 600
    try:
        width_i = int(width)
    except (TypeError, ValueError):
        width_i = 600
    if width_i <= 0:
        width_i = 600

    return decode_image_data(bg_raw), decode_image_data(tg_raw), width_i


def _decode_cv(data: bytes, flags: int) -> Any:
    import cv2
    import numpy as np

    arr = cv2.imdecode(np.frombuffer(data, np.uint8), flags)
    if arr is None:
        raise ValueError("failed to decode captcha image bytes")
    return arr


def _piece_alpha_bbox(tg: Any) -> tuple[int, int, int, int]:
    """返回滑块不透明区域 (x0, y0, x1, y1)；无 alpha 时返回整图。"""
    if tg.ndim == 3 and tg.shape[2] == 4:
        import numpy as np

        alpha = tg[:, :, 3]
        ys, xs = np.where(alpha > 20)
        if xs.size == 0:
            raise ValueError("slider template has empty alpha channel")
        return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    h, w = tg.shape[:2]
    return 0, 0, w - 1, h - 1


def match_slide_x(target: bytes, background: bytes) -> int:
    """定位缺口，返回**相对当前滑块位置**的水平拖拽距离（原图像素）。

    滑块模板叠在背景左侧，content 并非从 x=0 起步，因此：
    拖拽量 = 缺口 content_x − 滑块 alpha 左偏移（模板整图 left:0 时的起点），
    再乘显示缩放（页面 300 / 原图 600 = 0.5）后得到 CSS 像素。

    优先用「边缘 + 梯度能量」共识（对挖洞变色稳健）；仅当 OpenCV
    不可用时回退 ddddocr。样张实测：真实缺口 content_x≈137，
    ddddocr.slide_match 会误报 263，不能作为唯一依据。
    """
    import cv2
    import numpy as np

    bg = _decode_cv(background, cv2.IMREAD_COLOR)
    tg = _decode_cv(target, cv2.IMREAD_UNCHANGED)
    x0, y0, x1, y1 = _piece_alpha_bbox(tg)
    piece_bgr = tg[y0 : y1 + 1, x0 : x1 + 1, :3].copy()
    if tg.ndim == 3 and tg.shape[2] == 4:
        piece_a = tg[y0 : y1 + 1, x0 : x1 + 1, 3].copy()
    else:
        piece_a = np.full(piece_bgr.shape[:2], 255, dtype=np.uint8)

    ph, pw = piece_a.shape[:2]
    if ph < 8 or pw < 8:
        raise ValueError(f"piece too small: {pw}x{ph}")

    gray_bg = cv2.cvtColor(bg, cv2.COLOR_BGR2GRAY)
    gray_pc = cv2.cvtColor(piece_bgr, cv2.COLOR_BGR2GRAY)

    # B: Canny 轮廓匹配（抗洞内变色）
    bg_edge = cv2.Canny(gray_bg, 50, 150)
    pc_raw = cv2.Canny(gray_pc, 50, 150)
    pc_edge = cv2.bitwise_and(pc_raw, pc_raw, mask=piece_a)
    res_b = cv2.matchTemplate(bg_edge, pc_edge, cv2.TM_CCOEFF_NORMED)
    _, score_b, _, loc_b = cv2.minMaxLoc(res_b)

    # E: 梯度能量（洞口轮廓）
    g = gray_bg.astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    piece_edge = cv2.dilate(cv2.Canny(piece_a, 50, 150), np.ones((3, 3), np.uint8))
    res_e = cv2.matchTemplate(mag, piece_edge.astype(np.float32) / 255.0, cv2.TM_CCOEFF_NORMED)
    _, score_e, _, loc_e = cv2.minMaxLoc(res_e)

    x_b, y_b = loc_b
    x_e, y_e = loc_e
    if abs(x_b - x_e) <= 8 and abs(y_b - y_e) <= 12:
        hole_x = (x_b + x_e) // 2
    elif score_e >= score_b:
        hole_x = x_e
    else:
        hole_x = x_b

    # 相对位移：content 当前在 x0（模板整图从左侧 0 叠放），目标 hole_x
    drag = hole_x - x0
    if drag <= 0:
        drag = hole_x
    return int(drag)


def page_scale_from_sizes(
    image_width: float,
    display_width: float | None = None,
) -> float:
    """显示宽度 / 原图宽度。测不到显示宽度时按站内默认 300/600=0.5。"""
    if image_width <= 0:
        image_width = IMAGE_BG_WIDTH_DEFAULT
    if display_width is not None and display_width > 0:
        return float(display_width) / float(image_width)
    # 页面背景恒为 300 CSS 宽（用户确认），原图 600
    if abs(float(image_width) - IMAGE_BG_WIDTH_DEFAULT) < 1.0:
        return PAGE_BG_WIDTH / IMAGE_BG_WIDTH_DEFAULT
    return PAGE_BG_WIDTH / float(image_width)


def match_slide_x_ddddocr(target: bytes, background: bytes) -> int:
    """备用：ddddocr 边缘匹配（样张上不稳，仅作回退）。"""
    import ddddocr

    slide = ddddocr.DdddOcr(det=False, ocr=False)
    res = slide.slide_match(target, background, simple_target=True)
    if not isinstance(res, dict):
        raise RuntimeError(f"unexpected slide_match result: {res!r}")
    if "target_x" in res:
        x = int(res["target_x"])
    else:
        tgt = res.get("target")
        if isinstance(tgt, (list, tuple)) and tgt:
            x = int(tgt[0])
        else:
            raise RuntimeError(f"slide_match missing target_x: {res!r}")
    if x < 0:
        raise RuntimeError(f"slide_match returned negative x: {res!r}")
    return x


def build_drag_steps(distance: int) -> list[int]:
    """把总距离拆成若干正向步长（兼容旧接口）。"""
    d = int(round(distance))
    if d <= 0:
        return []
    if d < 6:
        return [d]
    n = max(10, min(36, d // 6))
    weights = []
    for i in range(n):
        t = (i + 0.5) / n
        w = 0.35 + t * t * (3 - 2 * t)
        w *= random.uniform(0.75, 1.25)
        weights.append(w)
    total_w = sum(weights)
    steps = [max(1, int(round(d * w / total_w))) for w in weights]
    diff = d - sum(steps)
    steps[-1] = max(1, steps[-1] + diff)
    if steps[-1] <= 0:
        steps[-1] = 1
        steps[0] += d - sum(steps)
    return steps


def build_human_track(distance: int, *, seed: Optional[int] = None) -> list[tuple[float, float, float]]:
    """生成拟人轨迹 ``[(x, y, sleep_s), ...]``，坐标相对按下点（CSS px）。

    真实 ``/captcha/check`` 轨迹**因人因次而异**，不能套死一种形状。
    本函数每次调用随机选风格，只约束硬指标：
    - 终点 x == distance（相对位移）
    - 点数 / 总时长 / y 幅度落在真人常见范围，但内部形状自由
    - 含起步迟疑、中段加速、临点微调、up 前停顿、偶发卡顿
    参考包（非测试基准）：有的 y 弧到 +28 再回勾，有的几乎直线 0→7 且 2.8s。
    """
    d = int(round(distance))
    if d <= 0:
        return []
    rng = random.Random(seed)

    n = int(rng.uniform(40, 115))
    total_t = rng.uniform(0.85, 3.2)

    # —— y 风格（多选一，幅度都远小于“必须大弧”）——
    y_style = rng.choice(("flat", "drift", "soft_arc", "wiggle"))
    if y_style == "flat":
        y_base = 0.0
        y_slope = rng.uniform(-0.02, 0.06)  # 近水平，例：0→7/145
        y_amp = 0.0
    elif y_style == "drift":
        y_base = 0.0
        y_slope = rng.uniform(0.02, 0.12) * rng.choice((1, 1, -1))
        y_amp = rng.uniform(0.5, 3.0)
    elif y_style == "soft_arc":
        y_base = 0.0
        y_slope = rng.uniform(-0.03, 0.03)
        y_amp = rng.uniform(4.0, 16.0)  # 温和弧，不是必 20+
    else:  # wiggle
        y_base = rng.uniform(-2.0, 4.0)
        y_slope = rng.uniform(-0.05, 0.08)
        y_amp = rng.uniform(1.0, 6.0)

    y_end_bias = rng.uniform(-3.0, 4.0)

    # —— x 速度风格 ——
    # speed_shape: 0 慢起快中慢收 / 1 近匀速+抖动 / 2 突进式 / 3 全程迟疑
    speed_shape = rng.choice((0, 1, 2, 3))

    # 先生成时间轴 t_i（含随机微停顿），再映射 x(t)
    ts = [0.0]
    for i in range(n):
        base = total_t / n
        dt = base * rng.uniform(0.35, 2.2)
        if rng.random() < 0.12:
            dt += rng.uniform(0.05, 0.35)  # 卡顿
        # 临终点前更容易停
        if i > n * 0.75 and rng.random() < 0.2:
            dt += rng.uniform(0.04, 0.25)
        ts.append(ts[-1] + dt)
    # 拉伸/压缩到目标时长（保留不均匀）
    span = ts[-1] or 1.0
    ts = [t * (total_t / span) for t in ts]

    # 累积“进度”再归一化到 distance：比 smoothstep 更活
    prog = [0.0]
    for i in range(1, n + 1):
        p = i / n
        if speed_shape == 0:  # 慢-快-慢
            w = 0.25 + math.sin(math.pi * p) ** 1.2
        elif speed_shape == 1:  # 近匀速
            w = 1.0 + rng.uniform(-0.35, 0.35)
        elif speed_shape == 2:  # 先蹭后冲再点刹
            if p < 0.35:
                w = rng.uniform(0.2, 0.7)
            elif p < 0.8:
                w = rng.uniform(1.4, 2.8)
            else:
                w = rng.uniform(0.15, 0.6)
        else:  # 全程迟疑
            w = rng.uniform(0.3, 1.6)
        w = max(0.05, w)
        prog.append(prog[-1] + w)
    # 归一化
    total_p = prog[-1] or 1.0
    xs_f = [d * (p / total_p) for p in prog]

    # 终点前微调：最后 15% 允许 1px 踩点（可重复 x）
    pts: list[tuple[float, float, float]] = []
    last_ix = -1
    for i in range(1, n + 1):
        x = xs_f[i]
        ix = int(round(x))
        # 偶发重复点（真实包里有连续同 x）
        if ix == last_ix and rng.random() < 0.55:
            iy = int(round(y_base + y_slope * ix + y_amp * math.sin(math.pi * (i / n) ** 0.7) + rng.uniform(-0.6, 0.6)))
            dt = max(0.008, ts[i] - ts[i - 1])
            if pts:
                px, py, pdt = pts[-1]
                pts[-1] = (px, py, pdt + dt)
            else:
                pts.append((float(ix), float(iy), dt))
            continue
        y = (
            y_base
            + y_slope * x
            + y_amp * math.sin(math.pi * (i / n) ** rng.uniform(0.4, 0.9))
            + y_end_bias * (i / n) ** 2
            + rng.uniform(-0.45, 0.45)
        )
        dt = max(0.008, ts[i] - ts[i - 1])
        pts.append((float(ix), float(int(round(y))), dt))
        last_ix = ix

    # 强制终点 x == d（允许最后一段补 1px 微调）
    if not pts:
        pts.append((float(d), 0.0, 0.05))
    elif pts[-1][0] != float(d):
        # 追加 1～3 个临点微调
        remain = d - int(pts[-1][0])
        steps = max(1, min(3, abs(remain)))
        for k in range(steps):
            frac = (k + 1) / steps
            ix = int(round(pts[-1][0] + remain * frac))
            pts.append((float(ix), pts[-1][1], rng.uniform(0.03, 0.12)))
        pts[-1] = (float(d), pts[-1][1], pts[-1][2])
    else:
        px, py, pdt = pts[-1]
        pts[-1] = (float(d), py, pdt + rng.uniform(0.02, 0.08))

    # up 前停顿（真实包常见 150～800ms）
    px, py, pdt = pts[-1]
    pts[-1] = (px, py, pdt + rng.uniform(0.12, 0.7))
    return pts


def _resolve_tab(obj: Any) -> Any:
    """接受 tab 或 gateway（暴露 ``.tab``），返回真正可 listen/拖拽 的 tab。"""
    if obj is None:
        raise RuntimeError("slider solver: browser tab is None (call gateway.open() first)")
    if hasattr(obj, "listen") and hasattr(obj, "actions"):
        return obj
    tab = getattr(obj, "tab", None)
    if tab is not None and hasattr(tab, "listen"):
        return tab
    # gateway.tab 可能是 property / 方法
    if callable(tab):
        tab = tab()
        if tab is not None and hasattr(tab, "listen"):
            return tab
    raise RuntimeError(
        "slider solver: cannot resolve DrissionPage tab from "
        f"{type(obj).__name__!r} (need .listen + .actions)"
    )


class SliderCaptchaSolver:
    """在 DrissionPage tab 上完成一次滑块过验。"""

    def __init__(
        self,
        tab_or_gateway: Any,
        *,
        debug_dir: Optional[Path | str] = None,
        log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._source = tab_or_gateway
        self.debug_dir = Path(debug_dir) if debug_dir else None
        self._log = log or (lambda _msg: None)
        self._listening = False

    @property
    def tab(self) -> Any:
        return _resolve_tab(self._source)

    # ---------- 网络监听 ----------

    def arm(self) -> None:
        """触发验证码前调用：同时监听 gen 与 check（网页会校验轨迹）。"""
        listen = getattr(self.tab, "listen", None)
        if listen is None:
            raise RuntimeError("tab has no .listen (need ChromiumPage/ChromiumTab)")
        listen.start(targets=[CAPTCHA_GEN_HINT, CAPTCHA_CHECK_HINT])
        self._listening = True
        self._log(f"已开始监听: {CAPTCHA_GEN_HINT} / {CAPTCHA_CHECK_HINT}")

    def _packet_body(self, packet: Any) -> Any:
        resp = getattr(packet, "response", None)
        body = getattr(resp, "body", None) if resp is not None else None
        if body is None and resp is not None:
            body = getattr(resp, "raw_body", None)
        return body

    def _packet_url(self, packet: Any) -> str:
        req = getattr(packet, "request", None)
        url = getattr(req, "url", None) if req is not None else None
        return str(url or "")

    def _wait_packet(self, hint: str, timeout: float) -> Any:
        listen = getattr(self.tab, "listen", None)
        if listen is None:
            raise RuntimeError("tab has no .listen")
        if not self._listening:
            self.arm()
        deadline = time.monotonic() + timeout
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise TimeoutError(f"no packet matching {hint!r} within {timeout}s")
            packet = listen.wait(count=1, timeout=remain, fit_count=True, raise_err=False)
            if isinstance(packet, (list, tuple)):
                if not packet:
                    continue
                packet = packet[0]
            if packet is None or packet is False:
                continue
            if hint in self._packet_url(packet):
                return packet

    def wait_payload(self, timeout: float = 15.0) -> Any:
        """等待并返回 gen 响应 body（dict 或 str）。"""
        packet = self._wait_packet(CAPTCHA_GEN_HINT, timeout=timeout)
        body = self._packet_body(packet)
        if body is None:
            raise RuntimeError("captcha/gen packet has empty body")
        return body

    def wait_check_result(self, timeout: float = 5.0) -> Any:
        """等待 captcha/check 响应 body，用于判定轨迹是否过验。"""
        packet = self._wait_packet(CAPTCHA_CHECK_HINT, timeout=timeout)
        return self._packet_body(packet)

    @staticmethod
    def check_passed(body: Any) -> Optional[bool]:
        """从 check 响应推断是否通过；无法判断时返回 None。"""
        if body is None:
            return None
        if isinstance(body, (bytes, bytearray)):
            body = body.decode("utf-8", errors="replace")
        if isinstance(body, str):
            import json

            try:
                body = json.loads(body)
            except Exception:  # noqa: BLE001
                low = body.lower()
                if "true" in low and "false" not in low:
                    return True
                if "false" in low or "fail" in low:
                    return False
                return None
        if not isinstance(body, dict):
            return None
        for key in ("success", "result", "passed", "pass", "code", "status"):
            if key not in body:
                continue
            val = body[key]
            if isinstance(val, bool):
                return val
            if val in (0, 200, "0", "200", "ok", "OK", "success"):
                return True
            if val in (1, 400, 403, 500, "1", "fail", "failed", "error"):
                # code==1 常见于业务失败；success 字段优先已处理
                if key == "code":
                    return val == 0 or val == 200
                return False
        nested = body.get("data")
        if isinstance(nested, dict):
            return SliderCaptchaSolver.check_passed(nested)
        return None

    def stop_listen(self) -> None:
        listen = getattr(self.tab, "listen", None)
        if listen is None:
            return
        try:
            listen.stop()
        except Exception:  # noqa: BLE001
            pass
        self._listening = False

    # ---------- DOM ----------

    def find_slider_btn(self, timeout: float = 5.0) -> Any:
        for css in (SLIDER_BTN_CSS, SLIDER_BTN_FALLBACK_CSS):
            locator = css if css.startswith("css:") else f"css:{css}"
            try:
                ele = self.tab.ele(locator, timeout=timeout)
            except Exception:  # noqa: BLE001
                ele = None
            if ele:
                return ele
        return None

    def is_captcha_visible(self) -> bool:
        return self.find_slider_btn(timeout=0.5) is not None

    def display_scale(self, image_width: int) -> float:
        """显示宽度 / 图片原始宽度。

        优先实测面板宽度；测不到时按站内约定背景 300 CSS / 原图 600 = 0.5，
        避免默认 1:1 把相对拖拽量放大一倍。
        """
        measured: float | None = None
        for css in BG_WIDTH_CSS_CANDIDATES:
            try:
                ele = self.tab.ele(css, timeout=0.3)
            except Exception:  # noqa: BLE001
                ele = None
            if not ele:
                continue
            try:
                rect = ele.rect
                w = float(getattr(rect, "width", 0) or 0)
                if w > 0:
                    measured = w
                    break
            except Exception:  # noqa: BLE001
                continue
        return page_scale_from_sizes(image_width, measured)

    def drag_slider(self, distance: int) -> None:
        """按住滑块，走拟人轨迹相对右移 distance（CSS px）后松手。

        distance 是相对位移（缺口 − 叠放起点），不是绝对坐标。
        使用真实 mouse down/move/up，让页面自己录制 trackList 交给
        ``/captcha/check``；轨迹形状对齐真实包（慢-快-慢 + y 弧）。
        """
        btn = self.find_slider_btn(timeout=5.0)
        if not btn:
            raise RuntimeError(f"slider button not found: {SLIDER_BTN_CSS}")

        distance = int(round(distance))
        if distance <= 0:
            raise ValueError(f"drag distance must be > 0, got {distance}")

        track = build_human_track(distance)
        actions = self.tab.actions
        actions.hold(btn)  # type: down
        try:
            actions.wait(0.06, 0.16)
            px, py = 0.0, 0.0
            for x, y, dt in track:
                dx = int(round(x - px))
                dy = int(round(y - py))
                if dx or dy:
                    actions.move(dx, dy, duration=0)
                if dt > 0:
                    actions.wait(dt)
                px, py = x, y
            # 轨迹末尾停顿再 up（真实包约 150～280ms）
            actions.wait(0.15, 0.32)
        finally:
            actions.release()  # type: up
        self._log(f"拟人拖拽完成：{len(track)} 点，相对 x+{distance}px")

    # ---------- 主流程 ----------

    def solve(
        self,
        *,
        timeout: float = 15.0,
        max_attempts: int = 3,
        success_wait: float = 4.0,
    ) -> bool:
        """监听 → 匹配 → 拖拽；失败则等待下一张图重试。

        成功判定：拖拽后滑块按钮消失（面板关闭），或已不在可见状态。
        """
        last_err: Optional[BaseException] = None
        for attempt in range(1, max_attempts + 1):
            try:
                self._log(f"滑块过验 第 {attempt}/{max_attempts} 次")
                if not self._listening:
                    self.arm()
                payload = self.wait_payload(timeout=timeout)
                bg, tg, img_w = extract_captcha_images(payload)
                drag_img = match_slide_x(tg, bg)  # 原图像素相对位移
                scale = self.display_scale(img_w)  # 页面 300 / 原图 600 = 0.5
                distance = max(1, int(round(drag_img * scale)))
                self._log(
                    f"相对位移(原图)={drag_img} scale={scale:.3f} "
                    f"拖拽(CSS)={distance}px (bg={len(bg)}B tg={len(tg)}B)"
                )
                self._save_debug(bg, tg, distance, attempt)
                self.drag_slider(distance)

                # 优先看 captcha/check（服务端验轨迹），再退回按钮消失
                check_ok: Optional[bool] = None
                try:
                    check_body = self.wait_check_result(timeout=success_wait)
                    check_ok = self.check_passed(check_body)
                    self._log(f"captcha/check 响应: ok={check_ok} body={str(check_body)[:120]}")
                except Exception as exc:  # noqa: BLE001
                    self._log(f"未捕获 check 响应: {exc}")

                deadline = time.monotonic() + success_wait
                while time.monotonic() < deadline:
                    if not self.is_captcha_visible():
                        self._log("滑块验证通过（按钮已消失）")
                        self.stop_listen()
                        return True
                    time.sleep(0.1)

                if check_ok is True:
                    self._log("captcha/check 显示通过")
                    self.stop_listen()
                    return True

                last_err = RuntimeError(
                    f"slider rejected (check_ok={check_ok}, button still visible)"
                )
                self._log(f"第 {attempt} 次未通过，准备重试: {last_err}")
            except Exception as exc:  # noqa: BLE001 — 收集后重试
                last_err = exc
                self._log(f"第 {attempt} 次失败: {exc}")
                time.sleep(0.4)

        self.stop_listen()
        raise RuntimeError(f"slider captcha not solved: {last_err}")

    def _save_debug(self, bg: bytes, tg: bytes, drag_x: int, attempt: int) -> None:
        if not self.debug_dir:
            return
        try:
            from PIL import Image, ImageDraw
            import io

            self.debug_dir.mkdir(parents=True, exist_ok=True)
            bg_im = Image.open(io.BytesIO(bg)).convert("RGB")
            draw = ImageDraw.Draw(bg_im)
            # 标出拖拽量（模板整图从 0 平移时的落点）
            draw.line([(drag_x, 0), (drag_x, bg_im.height)], fill=(0, 255, 0), width=2)
            bg_im.save(self.debug_dir / f"slider_bg_{attempt}.png")
            tg_im = Image.open(io.BytesIO(tg))
            tg_im.save(self.debug_dir / f"slider_tg_{attempt}.png")
        except Exception as exc:  # noqa: BLE001
            self._log(f"保存调试图失败: {exc}")


def solve_slider_captcha(
    tab: Any,
    *,
    arm_before: Optional[Callable[[], None]] = None,
    timeout: float = 15.0,
    max_attempts: int = 3,
    debug_dir: Optional[Path | str] = None,
    log: Optional[Callable[[str], None]] = None,
) -> bool:
    """便捷入口：可选先 ``arm_before()``（例如 click 登录）再过验。"""
    solver = SliderCaptchaSolver(tab, debug_dir=debug_dir, log=log)
    solver.arm()
    if arm_before is not None:
        arm_before()
    return solver.solve(timeout=timeout, max_attempts=max_attempts)
