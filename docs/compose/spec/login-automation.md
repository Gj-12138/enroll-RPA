---
feature: login-automation
status: in-progress
updated: 2026-09-22
branch: feat/login-automation
commits: 34f0519..34f0519
---

# 登录自动化工具（首期）

## Report

## [S1] Problem

用户需在河南政务服务网完成登录并进入业务系统收票回调。手工操作重复且易错。需要本地桌面工具：PySide6 UI + DrissionPage 驱动独立用户数据目录的本地 Chrome，按既定流程自动登录。

## [S2] Design

### 技术与约束

- Python 3.10+；DrissionPage 连接本地 Chrome/Edge；PySide6 + QFluentWidgets UI。
- 浏览器 **独立 user-data-dir**：`%LOCALAPPDATA%\河南政务服务网-报名\browser-profile\`，**窗口默认可见**。
- 账号/配置/日志均在 `%LOCALAPPDATA%\河南政务服务网-报名\`，不写源码目录。
- UI 四页：任务执行 / 账号管理 / 日志 / 设置（含浏览器卡片）。任务页**无日志区**。
- 账号增删改仅在账号管理页；任务页只读 `account.current_id`。

### 登录主流程（固定顺序，见 docs/登录操作流程.md）

1. 打开独立 user-data 浏览器  
2. `sleep(2)`  
3. 导航 `https://login.hnzwfw.gov.cn/login/index?backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket`  
4. `sleep(3)`  
5. 等待 form + 三控件出现  
6. 锁定 `form.el-form.el-form--large.el-form--label-right`  
7. click 账号框 → **逐字**输入账号  
8. click 密码框 → **逐字**输入密码（不点明文切换）  
9. click 登录按钮（真实 click，type=button）

### 元素定位（当前版本精确，docs/登录元素定位.md）

在 form 内：

| 控件 | CSS |
|------|-----|
| 账号 | `input.el-input__inner[type="text"][placeholder="请输入账号/证件号/手机号"]` |
| 密码 | `input.el-input__inner[type="password"]` |
| 登录 | `button.el-button.el-button--primary.el-button--large.w-full` |

### 模块接口

- `app.core.paths` → `app_data_root() -> Path`（QStandardPaths 或 LOCALAPPDATA 兜底）
- `app.core.config` → load/save `config.local.json`；`app.core.accounts` → load/save `accounts.json`
- `app.browser.gateway.BrowserGateway` → `open()`, `goto(url)`, `sleep_s(n)`, `close()`；user_data_dir 可配，默认见上
- `app.pages.login_page.LoginPage` → `wait_form()`, `fill_account(text)`, `fill_password(text)`, `click_login()`；内部逐字输入
- `app.flows.login_flow.LoginFlow` → `run(username, password) -> LoginResult`；含 2s/3s 固定等待
- `app.core.task_runner.TaskRunner(QThread)` → Signal：`step_changed(int,str)`, `log_line(str)`, `finished(bool,str)`

### 错误行为

- 元素等待超时：失败返回 + 日志，可截图到 `screenshots/`  
- 不实现绕过滑块/短信；若需人工，后续 `need_manual`（首期可仅报错退出）  
- 本 feature 终点：点击登录按钮并上报步骤完成（收票校验不在首期 acceptance）

### 测试边界

- 单测：paths/config/accounts、登录页选择器（HTML fixture 解析）、逐字输入调用、LoginFlow 步骤顺序（mock gateway）  
- 不连真实网站做 E2E；E2E 需人工 Chrome，不在 CI 强制

## [S3] Out of Scope

- ApplyFlow 报名、收票成功判定、滑块/短信人工接力、密码 keyring 加密、打包发布、深色主题精调、多浏览器自动探测的完整矩阵

## Tasks

- [ ] T1: 工程骨架与依赖 — acceptance: `requirements.txt` + `app/` 包可 import，`python -c "import app"` 通过 (covers: S2)
- [ ] T2: paths/config/accounts — acceptance: 单测覆盖读写与默认值，数据根指向 LOCALAPPDATA 或可注入 (covers: S2)
- [ ] T3: BrowserGateway — acceptance: 可配置 user_data_dir/show_window；单测参数拼装与 sleep 调用（mock） (covers: S2)
- [ ] T4: LoginPage 定位与逐字输入 — acceptance: fixture HTML 命中三选择器；fill 为逐字符事件序列 (covers: S2)
- [ ] T5: LoginFlow 步骤 — acceptance: mock 下顺序为 打开→2s→导航→3s→等元素→锁定→账号→密码→登录 (covers: S2; depends: T3, T4)
- [ ] T6: PySide6 四页 UI 骨架 — acceptance: 可启动 FluentWindow，账号管理可 CRUD 到 accounts.json，任务页可触发 TaskRunner 桩 (covers: S2; depends: T2)
- [ ] T7: 测试与验证 — acceptance: `pytest` 全绿；记录命令与结果 (covers: S2; depends: T1, T2, T3, T4, T5)
