"""业务首页 / 报名流程：点击报名入口 → 保存并下一步。"""

from __future__ import annotations

import time
from typing import Any, Optional

# 实测 DOM（hnksweb/index）:
#   <div class="btn mt30">点击报名 <span style="font-size: 14px;">(进入报名流程)</span></div>
ENTRY_TEXT = "点击报名"
ENTRY_CSS = "div.btn.mt30"
ENTRY_CSS_FALLBACK = ".btn.mt30"

# 报名表单页（hnksweb/index）:
#   <div class="flex-row-center">
#     <div class="right-btn" style="width: 140px; padding-left: 5px;">保存并下一步</div>
#   </div>
SAVE_NEXT_TEXT = "保存并下一步"
SAVE_NEXT_CSS = "div.right-btn"
SAVE_NEXT_CSS_FALLBACK = ".right-btn"

# 协议确认页（同站 hnksweb/index）:
#   <label class="el-checkbox checkbox-info">…<span class="el-checkbox__label">同意以上协议</span></label>
#   <div class="flex-row-center mt30">
#     <div class="left-btn">上一步</div>
#     <div class="right-btn">下一步</div>
#   </div>
AGREE_TEXT = "同意以上协议"
AGREE_CSS = "label.el-checkbox.checkbox-info"
AGREE_CSS_FALLBACK = "label.el-checkbox"
NEXT_TEXT = "下一步"
NEXT_CSS = "div.right-btn"
NEXT_CSS_FALLBACK = ".right-btn"
PREV_TEXT = "上一步"

# 记录选择页：el-table 首行单选
#   <tr class="el-table__row">
#     <td class="el-table_1_column_1 …">
#       <label class="el-radio">…<input class="el-radio__original" value="4904…"></label>
ROW_RADIO_ROW_CSS = "tr.el-table__row"
ROW_RADIO_INPUT_CSS = "input.el-radio__original"
ROW_RADIO_LABEL_CSS = "label.el-radio"
ROW_RADIO_INNER_CSS = "span.el-radio__inner"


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


class ApplyPage:
    """报名流程页面动作：入口按钮 + 保存并下一步。"""

    ENTRY_TEXT = ENTRY_TEXT
    ENTRY_CSS = ENTRY_CSS
    SAVE_NEXT_TEXT = SAVE_NEXT_TEXT
    SAVE_NEXT_CSS = SAVE_NEXT_CSS
    AGREE_TEXT = AGREE_TEXT
    AGREE_CSS = AGREE_CSS
    NEXT_TEXT = NEXT_TEXT
    NEXT_CSS = NEXT_CSS
    ROW_RADIO_ROW_CSS = ROW_RADIO_ROW_CSS

    def __init__(self, gateway_or_page: Any) -> None:
        self._source = gateway_or_page

    @property
    def _page(self) -> Any:
        return _resolve_page(self._source)

    def _find_by_text_and_css(
        self,
        text: str,
        css_list: tuple[str, ...],
        *,
        what: str,
        timeout: float,
    ) -> Any:
        page = self._page
        if not _is_scope(page):
            raise RuntimeError(
                f"browser page not ready for {what} (got {type(page).__name__!r})"
            )

        deadline = time.monotonic() + max(0.0, float(timeout))
        last_err: Optional[BaseException] = None
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                break
            slice_s = min(remain, 0.5)
            try:
                ele = page.ele(f"text:{text}", timeout=slice_s)
                if ele:
                    return ele
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            for css in css_list:
                try:
                    eles = page.eles(f"css:{css}", timeout=slice_s)
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    continue
                for e in eles or []:
                    if e and text in (getattr(e, "text", "") or ""):
                        return e
            time.sleep(0.05)

        detail = f"{type(last_err).__name__}: {last_err}" if last_err else "not in DOM"
        raise TimeoutError(
            f"{what} not found within {timeout}s: text:{text} / css:{css_list[0]} ({detail})"
        )

    def find_enter_apply(self, timeout: float = 10.0) -> Any:
        """定位「点击报名」按钮。"""
        return self._find_by_text_and_css(
            ENTRY_TEXT,
            (ENTRY_CSS, ENTRY_CSS_FALLBACK),
            what="apply entry button",
            timeout=timeout,
        )

    def click_enter_apply(self, timeout: float = 10.0) -> Any:
        """点击「点击报名 (进入报名流程)」进入下一页面。"""
        ele = self.find_enter_apply(timeout=timeout)
        ele.click()
        return ele

    def find_save_next(self, timeout: float = 10.0) -> Any:
        """定位「保存并下一步」按钮。"""
        return self._find_by_text_and_css(
            SAVE_NEXT_TEXT,
            (SAVE_NEXT_CSS, SAVE_NEXT_CSS_FALLBACK),
            what="save-and-next button",
            timeout=timeout,
        )

    def click_save_next(self, timeout: float = 10.0) -> Any:
        """点击「保存并下一步」进入下一个页面。"""
        ele = self.find_save_next(timeout=timeout)
        ele.click()
        return ele

    def find_agree_checkbox(self, timeout: float = 10.0) -> Any:
        """定位「同意以上协议」的 ``label.el-checkbox``（不要返回内层文案 span）。

        ``text:同意以上协议`` 会命中 ``span.el-checkbox__label``，其内部没有
        ``.el-checkbox__input``，读不到 ``is-checked``。因此 **CSS 优先**，
        并用文案过滤；文本命中时上溯到 label。
        """
        page = self._page
        if not _is_scope(page):
            raise RuntimeError(
                f"browser page not ready for agree checkbox (got {type(page).__name__!r})"
            )

        deadline = time.monotonic() + max(0.0, float(timeout))
        last_err: Optional[BaseException] = None
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                break
            slice_s = min(remain, 0.5)
            for css in (AGREE_CSS, AGREE_CSS_FALLBACK):
                try:
                    eles = page.eles(f"css:{css}", timeout=slice_s)
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    continue
                for e in eles or []:
                    if e and AGREE_TEXT in (getattr(e, "text", "") or ""):
                        return e
            try:
                ele = page.ele(f"text:{AGREE_TEXT}", timeout=slice_s)
                if ele:
                    root = self._ancestor_checkbox_label(ele)
                    if root is not None:
                        return root
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            time.sleep(0.05)

        detail = f"{type(last_err).__name__}: {last_err}" if last_err else "not in DOM"
        raise TimeoutError(
            f"agree checkbox not found within {timeout}s: "
            f"css:{AGREE_CSS} + text:{AGREE_TEXT} ({detail})"
        )

    @staticmethod
    def _ancestor_checkbox_label(ele: Any) -> Any:
        """从内层节点上溯到 ``label.el-checkbox``。"""
        cur = ele
        for _ in range(6):
            if cur is None:
                return None
            try:
                cls = str(getattr(cur, "attr", lambda _n: "")("class") or "")
                tag = str(getattr(cur, "tag", "") or "")
            except Exception:  # noqa: BLE001
                return ele
            if "el-checkbox" in cls and (tag == "" or "label" in tag.lower()):
                return cur
            if "el-checkbox" in cls and "el-checkbox__" not in cls:
                return cur
            parent = getattr(cur, "parent", None)
            if callable(parent):
                try:
                    cur = parent()
                except Exception:  # noqa: BLE001
                    return ele
            elif parent is not None:
                cur = parent
            else:
                return ele
        return ele

    def _agree_checked_js(self) -> Optional[bool]:
        """用页面 JS 读 input.checked / is-checked；找不到返回 None。"""
        page = self._page
        if not _is_scope(page):
            return None
        try:
            result = page.run_js(
                """
                const text = arguments[0];
                const labels = document.querySelectorAll('label.el-checkbox, .el-checkbox');
                for (const label of labels) {
                  if ((label.innerText || '').includes(text)) {
                    const input = label.querySelector('input[type=checkbox]');
                    const wrap = label.querySelector('.el-checkbox__input');
                    if (input) return !!input.checked;
                    if (wrap) return wrap.classList.contains('is-checked');
                  }
                }
                return null;
                """,
                AGREE_TEXT,
            )
        except Exception:  # noqa: BLE001
            return None
        if result is None:
            return None
        return bool(result)

    @staticmethod
    def _is_checked(ele: Any) -> bool:
        """el-checkbox 是否已勾选。

        Element Plus 把 ``is-checked`` 加在 ``.el-checkbox__input`` 上，
        不在 label 本体；input 的 ``checked`` attribute 不可靠，优先读
        wrap class 与 ``input.checked`` property。
        """
        if not ele:
            return False
        # 1) .el-checkbox__input.is-checked
        try:
            wrap = ele.ele("css:.el-checkbox__input", timeout=0.2)
            if wrap:
                cls = str(getattr(wrap, "attr", lambda _n: "")("class") or "")
                if "is-checked" in cls:
                    return True
                aria = str(getattr(wrap, "attr", lambda _n: "")("aria-checked") or "")
                if aria.lower() == "true":
                    return True
        except Exception:  # noqa: BLE001
            pass
        # 2) input.checked property
        try:
            inp = ele.ele("css:input.el-checkbox__original", timeout=0.2)
            if inp:
                prop = getattr(inp, "property", None)
                if callable(prop) and prop("checked"):
                    return True
        except Exception:  # noqa: BLE001
            pass
        # 3) label 自身 class（少数实现挂在 label 上）
        try:
            cls = str(getattr(ele, "attr", lambda _n: "")("class") or "")
            if "is-checked" in cls:
                return True
        except Exception:  # noqa: BLE001
            pass
        return False

    def _agree_checked(self, ele: Any = None) -> bool:
        js_state = self._agree_checked_js()
        if js_state is True:
            return True
        if js_state is False and ele is None:
            return False
        if ele is not None and self._is_checked(ele):
            return True
        return bool(js_state)

    def check_agree(self, timeout: float = 10.0) -> Any:
        """勾选「同意以上协议」；失败则抛错，避免未勾选就点下一步。"""
        ele = self.find_agree_checkbox(timeout=timeout)
        if self._agree_checked(ele):
            return ele

        # 多策略点击：方块 → label → 原生 input → JS click（Vue 受控组件）
        click_targets: list[Any] = []
        for css in ("css:span.el-checkbox__inner", "css:.el-checkbox__inner"):
            try:
                inner = ele.ele(css, timeout=0.3)
                if inner:
                    click_targets.append(inner)
                    break
            except Exception:  # noqa: BLE001
                continue
        click_targets.append(ele)
        try:
            inp = ele.ele("css:input.el-checkbox__original", timeout=0.3)
            if inp:
                click_targets.append(inp)
        except Exception:  # noqa: BLE001
            pass

        for target in click_targets:
            if self._agree_checked(ele):
                return ele
            try:
                target.click()
            except Exception:  # noqa: BLE001
                continue
            for _ in range(8):
                time.sleep(0.05)
                if self._agree_checked(ele):
                    return ele

        # JS 兜底：直接 click 原生 checkbox（触发 change）
        try:
            page = self._page
            page.run_js(
                """
                const labels = document.querySelectorAll('label.el-checkbox, .el-checkbox');
                for (const label of labels) {
                  if ((label.innerText || '').includes(arguments[0])) {
                    const input = label.querySelector('input[type=checkbox]');
                    const wrap = label.querySelector('.el-checkbox__input');
                    const checked = wrap && wrap.classList.contains('is-checked');
                    if (input && !input.checked && !checked) { input.click(); return true; }
                    if (input && input.checked) { return true; }
                    if (checked) { return true; }
                  }
                }
                return false;
                """,
                AGREE_TEXT,
            )
            for _ in range(10):
                time.sleep(0.05)
                if self._agree_checked(ele):
                    return ele
        except Exception:  # noqa: BLE001
            pass

        if self._agree_checked(ele):
            return ele
        raise RuntimeError(
            "勾选「同意以上协议」失败：多种点击方式后仍未选中（is-checked 未出现）"
        )

    def find_next_btn(self, timeout: float = 10.0) -> Any:
        """定位「下一步」按钮（right-btn，排除「上一步」「保存并下一步」）。"""
        page = self._page
        if not _is_scope(page):
            raise RuntimeError(
                f"browser page not ready for next button (got {type(page).__name__!r})"
            )

        deadline = time.monotonic() + max(0.0, float(timeout))
        last_err: Optional[BaseException] = None
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                break
            slice_s = min(remain, 0.5)
            # 精确文案「下一步」，避免命中「保存并下一步」/「上一步」
            for css in (NEXT_CSS, NEXT_CSS_FALLBACK):
                try:
                    eles = page.eles(f"css:{css}", timeout=slice_s)
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    continue
                for e in eles or []:
                    if not e:
                        continue
                    label = (getattr(e, "text", "") or "").strip()
                    if label == NEXT_TEXT:
                        return e
            try:
                ele = page.ele(f"@text()={NEXT_TEXT}", timeout=slice_s)
                if ele:
                    return ele
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            time.sleep(0.05)

        detail = f"{type(last_err).__name__}: {last_err}" if last_err else "not in DOM"
        raise TimeoutError(
            f"next button not found within {timeout}s: "
            f"text=={NEXT_TEXT!r} / css:{NEXT_CSS} ({detail})"
        )

    def click_next(self, timeout: float = 10.0) -> Any:
        """点击「下一步」进入下一个页面（JS 兜底）。"""
        ele = self.find_next_btn(timeout=timeout)
        try:
            ele.click()
        except Exception:  # noqa: BLE001
            try:
                ele.run_js("this.click()")
            except Exception:  # noqa: BLE001
                self._page.run_js(
                    """
                    const btns = document.querySelectorAll('div.right-btn, .right-btn');
                    for (const b of btns) {
                      if ((b.innerText || '').trim() === arguments[0]) {
                        b.click();
                        return true;
                      }
                    }
                    return false;
                    """,
                    NEXT_TEXT,
                )
        return ele

    def check_agree_and_next(self, timeout: float = 10.0) -> None:
        """先勾选「同意以上协议」，确认选中后再点「下一步」。"""
        self.check_agree(timeout=timeout)
        if not self._agree_checked():
            raise RuntimeError("勾选「同意以上协议」未确认，取消点击「下一步」")
        self.click_next(timeout=timeout)

    # ---------- 记录选择（el-table 单选）----------

    def find_first_row_radio_input(self, timeout: float = 10.0) -> Any:
        """定位表格首行的 ``input.el-radio__original``。"""
        page = self._page
        if not _is_scope(page):
            raise RuntimeError(
                f"browser page not ready for row radio (got {type(page).__name__!r})"
            )
        deadline = time.monotonic() + max(0.0, float(timeout))
        last_err: Optional[BaseException] = None
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                break
            slice_s = min(remain, 0.5)
            try:
                row = page.ele(f"css:{ROW_RADIO_ROW_CSS}", timeout=slice_s)
                if row:
                    inp = row.ele(f"css:{ROW_RADIO_INPUT_CSS}", timeout=slice_s)
                    if inp:
                        return inp
                    label = row.ele(f"css:{ROW_RADIO_LABEL_CSS}", timeout=slice_s)
                    if label:
                        inner = label.ele(f"css:{ROW_RADIO_INPUT_CSS}", timeout=slice_s)
                        if inner:
                            return inner
                        return label
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            time.sleep(0.05)
        detail = f"{type(last_err).__name__}: {last_err}" if last_err else "not in DOM"
        raise TimeoutError(
            f"first-row radio not found within {timeout}s: "
            f"{ROW_RADIO_ROW_CSS} / {ROW_RADIO_INPUT_CSS} ({detail})"
        )

    @staticmethod
    def _is_radio_checked(ele: Any) -> bool:
        if not ele:
            return False
        # input.checked
        try:
            prop = getattr(ele, "property", None)
            if callable(prop) and prop("checked"):
                return True
        except Exception:  # noqa: BLE001
            pass
        # 上溯 label → .el-radio__input.is-checked
        try:
            label = ele
            for _ in range(4):
                if label is None:
                    break
                cls = str(getattr(label, "attr", lambda _n: "")("class") or "")
                if "el-radio" in cls:
                    wrap = label.ele("css:.el-radio__input", timeout=0.2)
                    if wrap:
                        wcls = str(getattr(wrap, "attr", lambda _n: "")("class") or "")
                        if "is-checked" in wcls:
                            return True
                    break
                parent = getattr(label, "parent", None)
                label = parent() if callable(parent) else parent
        except Exception:  # noqa: BLE001
            pass
        return False

    def select_first_row_radio(self, timeout: float = 10.0) -> Any:
        """点击表格首行单选（优先 ``input.el-radio__original``）。"""
        inp = self.find_first_row_radio_input(timeout=timeout)
        if self._is_radio_checked(inp):
            return inp

        targets: list[Any] = [inp]
        # 方块 / label 兜底
        try:
            row_label = inp
            parent = getattr(inp, "parent", None)
            for _ in range(4):
                cur = parent() if callable(parent) else parent
                if cur is None:
                    break
                cls = str(getattr(cur, "attr", lambda _n: "")("class") or "")
                if "el-radio" in cls and "el-radio__" not in cls:
                    inner = cur.ele(f"css:{ROW_RADIO_INNER_CSS}", timeout=0.2)
                    if inner:
                        targets.insert(0, inner)
                    targets.append(cur)
                    break
                parent = getattr(cur, "parent", None)
        except Exception:  # noqa: BLE001
            pass

        for target in targets:
            if self._is_radio_checked(inp):
                return inp
            try:
                target.click()
            except Exception:  # noqa: BLE001
                try:
                    target.run_js("this.click()")
                except Exception:  # noqa: BLE001
                    continue
            for _ in range(8):
                time.sleep(0.05)
                if self._is_radio_checked(inp):
                    return inp

        # JS 兜底：点首行 radio
        try:
            self._page.run_js(
                """
                const row = document.querySelector('tr.el-table__row');
                if (!row) return false;
                const input = row.querySelector('input.el-radio__original');
                const label = row.querySelector('label.el-radio');
                const inner = row.querySelector('span.el-radio__inner');
                if (input && !input.checked) { input.click(); return true; }
                if (input && input.checked) { return true; }
                if (inner) { inner.click(); return true; }
                if (label) { label.click(); return true; }
                return false;
                """
            )
            for _ in range(10):
                time.sleep(0.05)
                if self._is_radio_checked(inp):
                    return inp
        except Exception:  # noqa: BLE001
            pass

        if self._is_radio_checked(inp):
            return inp
        raise RuntimeError("选中表格首行失败：radio 未变为选中态")

    def select_first_row_and_next(self, timeout: float = 10.0) -> None:
        """选中表格首行单选后点击「下一步」。"""
        self.select_first_row_radio(timeout=timeout)
        self.click_next(timeout=timeout)

    def is_enter_apply_visible(self, timeout: float = 0.5) -> bool:
        try:
            return self.find_enter_apply(timeout=timeout) is not None
        except Exception:  # noqa: BLE001
            return False

    def is_save_next_visible(self, timeout: float = 0.5) -> bool:
        try:
            return self.find_save_next(timeout=timeout) is not None
        except Exception:  # noqa: BLE001
            return False

    def is_agree_and_next_visible(self, timeout: float = 0.5) -> bool:
        try:
            return (
                self.find_agree_checkbox(timeout=timeout) is not None
                and self.find_next_btn(timeout=timeout) is not None
            )
        except Exception:  # noqa: BLE001
            return False
