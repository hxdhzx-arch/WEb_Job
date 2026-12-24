"""Shared boundaries for requests that can spend the operator's model quota."""
import io
import re

from flask import current_app, jsonify, request
from pypdf import PdfReader

from backend.extensions import limiter


def ai_limits(view):
    per_ip = limiter.shared_limit(
        lambda: f"{current_app.config['RATE_LIMIT_PER_MINUTE']} per minute", scope="ai-ip")
    daily = limiter.shared_limit(
        lambda: f"{current_app.config['AI_DAILY_LIMIT']} per day", scope="ai-total",
        key_func=lambda: "all")
    return daily(per_ip(view))


def ai_guard():
    if not current_app.config["AI_ENABLED"]:
        message = "AI 未配置，请在服务端设置 GEMINI_API_KEYS。仍可手动编辑和导出 Word。"
        return jsonify(success=False, error=message, message=message), 503
    if request.headers.get("X-AI-Consent") != "gemini":
        message = "请确认同意将输入内容发送给 Google Gemini"
        return jsonify(success=False, error=message, message=message), 403


def pdf_text(upload):
    raw = upload.read()
    if not raw.startswith(b"%PDF-"):
        raise ValueError("请上传有效的 PDF 文件")
    try:
        doc = PdfReader(io.BytesIO(raw), strict=True)
        if doc.is_encrypted or not 1 <= len(doc.pages) <= 10:
            raise ValueError
        text = ""
        for page in doc.pages:
            text += page.extract_text() + "\n"
            if len(text) > 30000:
                raise ValueError
    except Exception:
        raise ValueError("PDF 无效、加密或超出限制（10 页、3 万字符）") from None
    if len(text.strip()) < 10:
        raise ValueError("PDF 缺少可提取的文字，不支持扫描件")
    return text.strip()


def check_claims(draft, source):
    """Reject new figures and common credentials. Human review is still required."""
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("empty draft")
    pattern = r"\d+(?:[.,]\d+)*[%％]?|博士|硕士|本科|学士|认证|持证|资格证|获奖|专利|主导|PMP|CPA|CFA|MBA"
    if set(re.findall(pattern, draft.upper())) - set(re.findall(pattern, source.upper())):
        raise ValueError("unsupported claim")
    return draft


def validate_pdf_fields(result, source):
    """Accept only source excerpts in the editor's text fields."""
    def excerpt(value):
        if not isinstance(value, str) or value.strip() not in source:
            raise ValueError("unsupported PDF field")

    for section, keys in (("basic", ("name", "age", "phone", "email", "city", "years")),
                          ("intent", ("job", "salary"))):
        for key, value in result.get(section, {}).items():
            if key not in keys:
                raise ValueError("unexpected field")
            excerpt(value)
    for section, keys in (("education", ("school", "major", "degree", "time")),
                          ("work", ("company", "title", "time", "duties"))):
        for row in result.get(section, []):
            for key, value in row.items():
                if key not in keys:
                    raise ValueError("unexpected field")
                if key == "duties":
                    if not isinstance(value, list):
                        raise ValueError("expected duties list")
                    for duty in value:
                        excerpt(duty)
                else:
                    excerpt(value)
    for field in ("skills", "intro", "certs"):
        excerpt(result.get(field, ""))
