"""考试信息表单：选择考试中心 / 考试点 / 实操日期 / 场次。

Element Plus ``el-select`` 点击后才把选项挂到 body 的 ``.el-select-dropdown``，
且考点、日期会随上级选择级联刷新，因此：点开 → 等选项 → 按文案点选。
"""

from __future__ import annotations

import time
from typing import Any, Optional, Sequence

# 默认选择（实操日期暂未定时取下拉第一项）
EXAM_CENTER = "郑州航空港实验区安全生产考试中心"
EXAM_VENUE = "航空港区安全生产考试点"
PRACTICAL_EXAM_DATE = ""  # 留空 = 取第一项
SESSION_PREFERRED: tuple[str, ...] = ("上午场", "下午场")

# label[for=…]
FIELD_EXAM_CENTER = "examCenter"
FIELD_EXAM_VENUE = "examVenue"
FIELD_PRACTICAL_DATE = "practicalExamDate"
FIELD_SESSION = "sessionType"


def _is_scope(obj: Any) -> bool:
    try:
        return callable(getattr(obj, "ele", None))
    except Exception:  # noqa: BLE001
        return False


def _resolve_page(gateway_or_page: Any) -> Any:
    if gateway_or_page is None or _is_scope(gateway_or_page):
        return gateway_or_page
    try:
        tab = getattr(gateway_or_page, "tab", None)
    except Exception:  # noqa: BLE001
        return gateway_or_page
    if tab is None or tab is gateway_or_page:
        return gateway_or_page
    if _is_scope(tab):
        return tab
    if callable(tab):
        return tab()
    return tab


class ExamFormPage:
    """选择考试科目页下半区：考试地点与时间。"""

    EXAM_CENTER = EXAM_CENTER
    EXAM_VENUE = EXAM_VENUE
    PRACTICAL_EXAM_DATE = PRACTICAL_EXAM_DATE
    SESSION_PREFERRED = SESSION_PREFERRED

    def __init__(self, gateway_or_page: Any) -> None:
        self._source = gateway_or_page

    @property
    def _page(self) -> Any:
        return _resolve_page(self._source)

    def find_select(self, field_id: str, timeout: float = 10.0) -> Any:
        """按 ``label[for=field_id]`` 找到同一 form-item 内的 ``.el-select``。"""
        page = self._page
        if not _is_scope(page):
            raise RuntimeError(
                f"browser page not ready for exam form (got {type(page).__name__!r})"
            )
        deadline = time.monotonic() + max(0.0, float(timeout))
        last_err: Optional[BaseException] = None
        while time.monotonic() < deadline:
            try:
                label = page.ele(f'css:label[for="{field_id}"]', timeout=0.4)
                if label:
                    item = label.parent()
                    for _ in range(4):
                        if item is None:
                            break
                        try:
                            sel = item.ele("css:.el-select", timeout=0.3)
                        except Exception:  # noqa: BLE001
                            sel = None
                        if sel:
                            return sel
                        parent = getattr(item, "parent", None)
                        item = parent() if callable(parent) else parent
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            time.sleep(0.05)
        detail = f"{type(last_err).__name__}: {last_err}" if last_err else "not in DOM"
        raise TimeoutError(f"select for {field_id!r} not found within {timeout}s ({detail})")

    def _visible_dropdown_items(self) -> list[Any]:
        """当前打开的 el-select 下拉项（挂在 body 上）。"""
        page = self._page
        found: list[Any] = []
        try:
            dropdowns = page.eles("css:.el-select-dropdown", timeout=0.2)
        except Exception:  # noqa: BLE001
            return found
        for drop in dropdowns or []:
            if not drop:
                continue
            try:
                style = str(getattr(drop, "attr", lambda _n: "")("style") or "")
                if "display: none" in style or "display:none" in style:
                    continue
                items = drop.eles("css:.el-select-dropdown__item", timeout=0.15) or []
                for it in items:
                    if it:
                        found.append(it)
            except Exception:  # noqa: BLE001
                continue
        return found

    def _item_texts(self) -> list[str]:
        texts: list[str] = []
        for it in self._visible_dropdown_items():
            try:
                texts.append((getattr(it, "text", "") or "").strip())
            except Exception:  # noqa: BLE001
                continue
        return texts

    def open_select(self, field_id: str, timeout: float = 10.0) -> Any:
        """点开下拉（等 body 挂出选项或空数据）。"""
        sel = self.find_select(field_id, timeout=timeout)
        try:
            inp = sel.ele("css:input.el-input__inner", timeout=0.5)
            target = inp if inp else sel
        except Exception:  # noqa: BLE001
            target = sel
        target.click()

        deadline = time.monotonic() + max(0.0, float(timeout))
        while time.monotonic() < deadline:
            items = self._visible_dropdown_items()
            if items:
                return sel
            # 级联未就绪时可能是「无数据」，继续等
            time.sleep(0.1)
        return sel

    def pick_option(
        self,
        field_id: str,
        option_text: str = "",
        *,
        preferred: Sequence[str] = (),
        timeout: float = 10.0,
    ) -> str:
        """打开下拉并点选。

        - ``option_text`` 非空：精确匹配（strip 后）
        - ``preferred``：按顺序找第一个命中的
        - 都空 / 未命中 preferred：取下拉第一项
        """
        self.open_select(field_id, timeout=timeout)
        deadline = time.monotonic() + max(0.0, float(timeout))
        chosen = ""
        while time.monotonic() < deadline:
            items = self._visible_dropdown_items()
            if items:
                # 1) 精确文案
                if option_text:
                    for it in items:
                        text = (getattr(it, "text", "") or "").strip()
                        if text == option_text.strip():
                            it.click()
                            return text
                # 2) 优先文案列表
                if preferred:
                    texts = []
                    for it in items:
                        try:
                            texts.append(((getattr(it, "text", "") or "").strip(), it))
                        except Exception:  # noqa: BLE001
                            continue
                    for pref in preferred:
                        for text, it in texts:
                            if text == pref.strip():
                                it.click()
                                return text
                # 3) 第一项（实操日期未定时）
                if not option_text and not preferred:
                    first = items[0]
                    chosen = (getattr(first, "text", "") or "").strip()
                    if chosen and chosen != "无数据":
                        first.click()
                        return chosen
                # preferred 都没中 → 第一项兜底
                if preferred and not option_text:
                    first = items[0]
                    chosen = (getattr(first, "text", "") or "").strip()
                    if chosen and chosen != "无数据":
                        first.click()
                        return chosen
            time.sleep(0.1)

        if option_text:
            raise RuntimeError(
                f"下拉未找到选项「{option_text}」(field={field_id})，"
                f"可见={self._item_texts()[:8]}"
            )
        raise RuntimeError(f"下拉无可用选项 (field={field_id})")

    def fill_exam_choices(
        self,
        *,
        exam_center: str = EXAM_CENTER,
        exam_venue: str = EXAM_VENUE,
        practical_date: str = PRACTICAL_EXAM_DATE,
        session_preferred: Sequence[str] = SESSION_PREFERRED,
        timeout: float = 12.0,
    ) -> dict[str, str]:
        """按顺序：考试中心 → 考试点 → 实操日期 → 场次。"""
        picked: dict[str, str] = {}
        picked["examCenter"] = self.pick_option(
            FIELD_EXAM_CENTER, exam_center, timeout=timeout
        )
        # 级联：等考点选项刷新
        time.sleep(0.3)
        picked["examVenue"] = self.pick_option(FIELD_EXAM_VENUE, exam_venue, timeout=timeout)
        time.sleep(0.3)
        if practical_date:
            picked["practicalExamDate"] = self.pick_option(
                FIELD_PRACTICAL_DATE, practical_date, timeout=timeout
            )
        else:
            picked["practicalExamDate"] = self.pick_option(
                FIELD_PRACTICAL_DATE, "", timeout=timeout
            )
        time.sleep(0.2)
        picked["sessionType"] = self.pick_option(
            FIELD_SESSION, "", preferred=session_preferred, timeout=timeout
        )
        return picked
