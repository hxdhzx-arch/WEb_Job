// Only call this helper from explicit AI actions. Never attach consent to ordinary fetches.
async function aiFetch(path, options) {
  if (document.querySelector('[data-ai-enabled="yes"]')) {
    const ok = confirm("将输入的简历、PDF 提取文字、职位或咨询内容发送给 Google Gemini？常见联系方式会尝试遮盖，姓名、单位等可能保留。请先移除敏感信息，并核对生成结果。");
    if (!ok) throw new Error("已取消，未发送内容");
    options.headers = {...options.headers, "X-AI-Consent": "gemini"};
  }
  const response = await fetch(path, options);
  if (response.headers.has("X-Credits") && window.PowerSystem) {
    PowerSystem.updateCredits(response.headers.get("X-Credits"));
    if (response.status === 403 && PowerSystem.getCredits() === 0) PowerSystem.showReview();
  }
  return response;
}
