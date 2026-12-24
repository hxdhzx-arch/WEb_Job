# 本地验收报告 · 2026-12-24

**最终结果为 57 项通过、0 项失败、0 项跳过。** 另行执行的 Chrome 测试通过。验收对象为本地 `maintenance/local-first` 分支的应用提交 `04579a469f2de9934059043712b7e14f3b224efd`，其后仅补充文档。基准为 `0bf2af3280d31b1bb867040c3ef0562c04dbae74`。

| 检查 | 观察到的结果 |
| --- | --- |
| 干净安装 | macOS、Python 3.12.15、新目录和新 venv，未复制数据库或 .env。初次常规安装及独立克隆后的约束安装均启动成功。复用过 pip 下载缓存 |
| 依赖 | `pip check` 通过，复测环境 `pip freeze` 与 `constraints-py312.txt` 一致 |
| 运行 | 仅监听 `127.0.0.1:51874`，debug 关闭。`/healthz` 返回 200，数据库为 `ok`，AI、邮件和支付均为 `not_configured` |
| Python | pytest 9.2.0，干净目录首次完整验收 57 项通过，2.11 秒。文档审核时复测 57 项通过，2.17 秒 |
| Chrome | Node.js 24.14.0、Playwright 1.66.1、本机 Google Chrome，独立浏览器上下文，1440 × 960。六个页面返回 200，脚本未观察到页面脚本异常或对外请求 |
| 文件 | 浏览器载入林星舟虚构样例，修改职位后切换 14 个模板，逐个核对姓名和单位。刷新后保留职位与“清新”模板。下载 DOCX 后用 python-docx 核对姓名、新职位、纸月图书馆和 Python |
| 错误与工具 | 诊断页面分别显示空输入与 AI 未配置提示。薪资输入 12000 后显示非零结果。未验证计算公式的适用性 |
| 身份边界 | 旧版两套会话用测试生成的验证码完成绑定，新版两个账号通过注册、密码登录获得 JWT。分别验证越权读取、修改、删除失败，原内容仍可读，所有者可删除 |
| 外部服务 | Gemini 在 HTTP 发送边界模拟，邮件用模拟发送函数。Stripe 只验证缺少配置和测试入口限制。没有真实模型调用、投递或交易 |

## 复现

从已取得审核提交的本地仓库根目录执行。`../web-job-acceptance` 应为不存在的新目录。也可以按[中文指南](zh-CN.md)把审核补丁应用到干净的基准仓库，再从启动命令开始。使用没有服务凭证或数据库连接变量的终端。

```bash
git clone --no-local --single-branch --branch maintenance/local-first . ../web-job-acceptance
cd ../web-job-acceptance
PYTHON=python3.12 PORT=51874 PIP_CONSTRAINT="$PWD/constraints-py312.txt" ./run.sh
```

保持该进程运行。在第二个终端进入同一个验收目录后执行以下命令。若端口已占用，两处同时更改。

```bash
curl -fsS http://127.0.0.1:51874/healthz
.venv/bin/python -m pip install -r requirements-dev.txt -c constraints-py312.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -v
```

`tests/conftest.py` 使用测试配置、内存数据库、按例清理和连接拦截。冷启动子进程单独禁止启动 APScheduler 及套接字连接。运行过程中限流库可使用短时内部清理计时器。浏览器测试需要本机 Chrome 和 Node.js，可单独将 Playwright 安装到临时目录。只对无密钥的本地验收实例运行，脚本自动接受弹窗。

```bash
tools_dir="$(mktemp -d)"
npm install --prefix "$tools_dir" --no-save playwright@1.66.1
mkdir -p "$tools_dir/output"
NODE_PATH="$tools_dir/node_modules" PORT=51874 node tests/browser.cjs "$tools_dir/output"
ls -l "$tools_dir/output"
```

输出包括 `builder.png`、`career.png` 和 `demo.docx`。运行完后在服务终端按 Ctrl+C。Python 测试已写入 [GitHub Actions 工作流](../.github/workflows/test.yml)，Chrome 检查独立执行。

## 已解决的问题

- 最初安装 PyMuPDF 时下载多次中断。活动代码的两个 PDF 入口已切换至 pypdf。已测试程序生成的文本、空白、加密、损坏、超页数与超大小样本，未证实所有旧文档的兼容性。
- 第一轮为 42 项通过、2 项失败。条款模板的 `now` 标签不被 Jinja 支持，已去除。冷启动断言误拦截限流库的内部计时器，已改为专门禁止应用计划任务和网络连接。修复后 44 项通过，随后扩充到 57 项。

## 尚未验证

- GitHub Actions 远端执行、Linux 和 Windows 环境、真实邮件、支付沙箱或真实收款、Gemini 模型可用性与结果质量。
- 模板跨设备显示、长文分页、真实 Word 客户端渲染、扫描件 OCR、广泛 PDF 样本兼容性。模板测试检查指定文字存在，DOCX 测试检查可读性和字段。
- 高并发、多进程费用控制、文件解析资源隔离、所有发布与管理路径、存量账号迁移、数据清除、第三方资产授权及生产安全。当前证据只覆盖下列用例。

## 逐项结果

以下为复测输出。可用 `.venv/bin/python -m pytest -v -k test_jwt_isolation` 单独复测某组，也可将完整节点名用单引号括起传给 pytest。

```text
tests/test_app.py::test_no_key_cold_start PASSED                         [  1%]
tests/test_app.py::test_health PASSED                                    [  3%]
tests/test_app.py::test_pages[/] PASSED                                  [  5%]
tests/test_app.py::test_pages[/resume] PASSED                            [  7%]
tests/test_app.py::test_pages[/jd] PASSED                                [  8%]
tests/test_app.py::test_pages[/builder] PASSED                           [ 10%]
tests/test_app.py::test_pages[/career-tools] PASSED                      [ 12%]
tests/test_app.py::test_pages[/dashboard] PASSED                         [ 14%]
tests/test_app.py::test_pages[/privacy] PASSED                           [ 15%]
tests/test_app.py::test_pages[/terms] PASSED                             [ 17%]
tests/test_app.py::test_pages[/personal-site] PASSED                     [ 19%]
tests/test_app.py::test_word_roundtrip PASSED                            [ 21%]
tests/test_app.py::test_bad_input[analyze-resume-data0] PASSED           [ 22%]
tests/test_app.py::test_bad_input[analyze-resume-data1] PASSED           [ 24%]
tests/test_app.py::test_bad_input[match-jd-data2] PASSED                 [ 26%]
tests/test_app.py::test_bad_input[match-jd-data3] PASSED                 [ 28%]
tests/test_app.py::test_bad_input[export-word-data4] PASSED              [ 29%]
tests/test_app.py::test_bad_input[export-word-data5] PASSED              [ 31%]
tests/test_app.py::test_bad_input[parse-resume-pdf-data6] PASSED         [ 33%]
tests/test_app.py::test_ai_unconfigured[analyze-resume-data0] PASSED     [ 35%]
tests/test_app.py::test_ai_unconfigured[match-jd-data1] PASSED           [ 36%]
tests/test_app.py::test_ai_unconfigured[auto-fill-data2] PASSED          [ 38%]
tests/test_app.py::test_ai_unconfigured[polish-resume-data3] PASSED      [ 40%]
tests/test_app.py::test_ai_unconfigured[inject-keywords-data4] PASSED    [ 42%]
tests/test_app.py::test_ai_unconfigured[career-advisor-data5] PASSED     [ 43%]
tests/test_app.py::test_ai_unconfigured[v1/personal-site/generate-data6] PASSED [ 45%]
tests/test_app.py::test_pdf[wrong-type] PASSED                           [ 47%]
tests/test_app.py::test_pdf[broken] PASSED                               [ 49%]
tests/test_app.py::test_pdf[blank] PASSED                                [ 50%]
tests/test_app.py::test_pdf[too-many-pages] PASSED                       [ 52%]
tests/test_app.py::test_pdf[encrypted] PASSED                            [ 54%]
tests/test_app.py::test_pdf[oversize] PASSED                             [ 56%]
tests/test_app.py::test_pdf[text-no-key] PASSED                          [ 57%]
tests/test_app.py::test_mock_model_and_privacy[analyze-resume-overall_score] PASSED [ 59%]
tests/test_app.py::test_mock_model_and_privacy[match-jd-match_score] PASSED [ 61%]
tests/test_app.py::test_mock_pdf PASSED                                  [ 63%]
tests/test_app.py::test_reject_bad_model_output[analyze-resume-invalid] PASSED [ 64%]
tests/test_app.py::test_reject_bad_model_output[match-jd-{}] PASSED      [ 66%]
tests/test_app.py::test_reject_bad_model_output[auto-fill-\u63d0\u534780% PMP] PASSED [ 68%]
tests/test_app.py::test_reject_bad_model_output[v1/personal-site/generate-invalid] PASSED [ 70%]
tests/test_app.py::test_shared_ai_limit PASSED                           [ 71%]
tests/test_app.py::test_legacy_isolation PASSED                          [ 73%]
tests/test_app.py::test_jwt_isolation PASSED                             [ 75%]
tests/test_app.py::test_no_mail_or_payment PASSED                        [ 77%]
tests/test_app.py::test_daily_limit_across_addresses PASSED              [ 78%]
tests/test_app.py::test_credit_debit_on_server PASSED                    [ 80%]
tests/test_app.py::test_code_storage_attempt_limit_and_scope PASSED      [ 82%]
tests/test_app.py::test_mock_mail_verification PASSED                    [ 84%]
tests/test_app.py::test_reject_invented_pdf_qualification PASSED         [ 85%]
tests/test_app.py::test_local_site_conversion PASSED                     [ 87%]
tests/test_app.py::test_password_protected_resume PASSED                 [ 89%]
tests/test_app.py::test_mock_optional_tools[career-advisor-body0-{"analysis":"demo"}-analysis] PASSED [ 91%]
tests/test_app.py::test_mock_optional_tools[career-advisor-body1-{"salary_evaluation":"demo"}-salary_evaluation] PASSED [ 92%]
tests/test_app.py::test_mock_optional_tools[inject-keywords-body2-QA-enhanced_resume] PASSED [ 94%]
tests/test_app.py::test_mock_optional_tools[polish-resume-body3-QA-polished_text] PASSED [ 96%]
tests/test_app.py::test_mock_optional_tools[v1/personal-site/generate-body4-{"blocks":[{"type":"about"}]}-data] PASSED [ 98%]
tests/test_app.py::test_provider_failure_is_generic PASSED               [100%]
```

## 浏览器输出

```text
HTTP 200 /
HTTP 200 /resume
HTTP 200 /jd
HTTP 200 /dashboard
HTTP 200 /career-tools
HTTP 200 /builder
PASS 14 template switches with fictional name and employer
PASS Chrome download + python-docx roundtrip
PASS empty and unconfigured messages
PASS salary UI
PASS no page errors or external requests
```
