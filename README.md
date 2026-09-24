# enroll-RPA

河南省安全生产资格考试报名系统 — 本地桌面 RPA（PySide6 + DrissionPage）。

自动完成：登录（含滑块）→ 进入业务页 → 点击报名 → 保存并下一步 → 勾选协议 → 选中记录并下一步。支持任务页分步调试，以及最多 20 路多账号并行（每账号独立 user-data）。

## 运行

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app\main.py
```

## 测试

```bash
.venv\Scripts\python -m pytest tests/ -q
```
