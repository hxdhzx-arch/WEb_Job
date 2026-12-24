// Optional smoke test in a new browser context with no account or external requests.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const {execFileSync} = require("node:child_process");
const base = "http://127.0.0.1:" + (process.env.PORT || "5000");
const out = process.argv[2];
assert(out, "Pass an existing output directory");
(async () => {
  const browser = await chromium.launch({channel:"chrome"});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:960},colorScheme:"light"});
    page.setDefaultTimeout(7000);
    const errors = [], external = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("dialog", dialog => dialog.accept());
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin === base || ["data:","blob:"].includes(url.protocol)) return route.continue();
      external.push(url.origin);
      return route.abort();
    });
    for (const route of ["/","/resume","/jd","/dashboard","/career-tools","/builder"]) {
      assert.equal((await page.goto(base + route)).status(),200);
      console.log("HTTP 200", route);
    }
    await page.getByText("载入虚构示例").click();
    await page.locator("#preview-area").getByText("林星舟（虚构）").first().waitFor();
    await page.locator('input[data-field="job"]').fill("自动化测试工程师");
    assert.equal(await page.locator(".tpl-thumb").count(),14);
    for (let index=0;index<14;index++) {
      await page.locator(".tpl-thumb").nth(index).click();
      assert.match(await page.locator("#preview-area").innerText(),/林星舟/);
      assert.match(await page.locator("#preview-area").innerText(),/纸月图书馆/);
    }
    console.log("PASS 14 template switches with fictional name and employer");
    await page.locator(".tpl-thumb").nth(1).click();
    await page.locator("#preview-area").getByText(/自动化测试工程师/).first().waitFor();
    await page.reload();
    assert.equal(await page.locator('input[data-field="job"]').inputValue(),"自动化测试工程师");
    assert.equal(await page.locator(".tpl-thumb.selected").innerText(),"清新");
    await page.screenshot({path:path.join(out,"builder.png")});
    const pending = page.waitForEvent("download");
    await page.getByText("导出 Word",{exact:true}).click();
    const file = path.resolve(out,"demo.docx");
    await (await pending).saveAs(file);
    execFileSync(".venv/bin/python",["-c",`
from docx import Document
import sys
text = "\\n".join(p.text for p in Document(sys.argv[1]).paragraphs)
for item in ["林星舟（虚构）","自动化测试工程师","纸月图书馆","Python"]:
    assert item in text, item
print("PASS Chrome download + python-docx roundtrip")
`,file],{stdio:"inherit"});
    await page.goto(base+"/resume");
    await page.locator("#privacy-consent").check();
    await page.locator("#submit-btn").click();
    await page.locator("#error-toast").filter({hasText:/请输入/}).waitFor();
    await page.locator("#resume-input").fill("林星舟（虚构） · 使用 Python 核对图书借阅记录。");
    await page.locator("#submit-btn").click();
    await page.locator("#error-toast").filter({hasText:/AI 未配置/}).waitFor();
    console.log("PASS empty and unconfigured messages");
    await page.goto(base+"/career-tools");
    await page.locator("#pre-tax-salary").fill("12000");
    await page.getByText("计算税后收入",{exact:true}).click();
    await page.locator("#salary-result").waitFor();
    assert.ok((await page.locator("#res-net").innerText()) !== "0");
    await page.screenshot({path:path.join(out,"career.png")});
    console.log("PASS salary UI");
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[]);
    console.log("PASS no page errors or external requests");
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
