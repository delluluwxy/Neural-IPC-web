"""列出页面里放不下的陈列公式、MathJax 渲染报错（SVG/CHTML merror）与正文残留裸 `$`：
在给定窗口宽度下打开生成好的页面，等 MathJax 排完后自动展开全部 `<details>`，逐个检查：
  1. 陈列公式实际宽度 > 容器宽度 + 0.5 px；
  2. MathJax 报错节点（`mjx-merror` 与 SVG `[data-mml-node="merror"]`）；
  3. 正文/折叠块可见文本节点残留裸 `$`（排除 `code/pre/script/style/noscript/textarea/svg/mjx-container`）。

用法：
    /bin/python tools/check_math_width.py week3_4.html week2.html [--width 1440]
    /bin/python tools/check_math_width.py week3_4.html --shot "第一步：平底的解" <输出 png>
页面按仓库根目录的相对路径给。不给 --shot 时只读、不写文件；--shot 展开全部折叠，把含这段文字的最小折叠块
（不在折叠里就从所在段落截到后面第一个折叠的标题，该折叠保持收起）整块截成一张长图，写到给的路径，供自查实际版式。依赖 playwright（用户目录安装的 chromium）。
"""
import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]

# 一次评测返回 3 类缺陷：{overflow, merrors, raw_dollars}
JS = """() => {
  const overflow = [];
  const merrors = [];
  const seenErr = new Set();

  for (const m of MathJax.startup.document.math) {
    const c = m.typesetRoot;
    if (!c) continue;
    const errNodes = c.querySelectorAll('mjx-merror, [data-mml-node="merror"]');
    for (const en of errNodes) {
      if (!seenErr.has(en)) {
        seenErr.add(en);
        merrors.push({tex: (m.math || '').trim(), text: (en.textContent || '').trim().slice(0, 120)});
      }
    }
    if (!m.display) continue;
    const svg = c.querySelector('svg');
    const need = svg ? svg.getBoundingClientRect().width : c.scrollWidth;
    const have = c.parentElement.getBoundingClientRect().width;
    if (need > have + 0.5) overflow.push({over: Math.round(need - have), tex: m.math});
  }

  for (const en of document.querySelectorAll('mjx-merror, [data-mml-node="merror"]')) {
    if (!seenErr.has(en)) {
      seenErr.add(en);
      merrors.push({tex: '', text: (en.textContent || '').trim().slice(0, 120)});
    }
  }

  const raw_dollars = [];
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'CODE', 'PRE', 'TEXTAREA', 'SVG', 'MJX-CONTAINER']);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const val = node.nodeValue || '';
    if (!val.includes('$')) continue;
    let cur = node.parentElement;
    let skip = false;
    while (cur) {
      if (SKIP.has(cur.tagName.toUpperCase())) { skip = true; break; }
      cur = cur.parentElement;
    }
    if (skip) continue;
    const parentTag = node.parentElement ? node.parentElement.tagName.toLowerCase() : 'text';
    raw_dollars.push({tag: parentTag, text: val.trim().replace(/\\s+/g, ' ').slice(0, 80)});
  }

  return {overflow, merrors, raw_dollars};
}"""


def check(page, rel):
    """打开一页、等公式排完、展开全部 <details> 并等布局稳定，返回 {overflow, merrors, raw_dollars}。"""
    page.goto((ROOT / rel).as_uri(), wait_until="domcontentloaded", timeout=120000)   # 只等公式，不等图片视频（共享机负载高时 load 会超时）
    page.wait_for_function("window.MathJax && MathJax.startup && MathJax.startup.promise", timeout=120000)
    page.evaluate("MathJax.startup.promise")
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    return page.evaluate(JS)


def shot(page, text, out):
    """展开全部 <details>，等图片加载完，把含 text 的最小折叠块（没有就取所在段落）截成一张长图。"""
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    page.evaluate("Promise.all([...document.images].map(i => (i.loading = 'eager', i.complete ? 0 : "
                  "new Promise(r => { i.onload = i.onerror = r; }))))")
    target = page.locator("details", has_text=text).last
    tail = None
    if target.count() == 0:            # 折叠外的文字：从该段截到后面第一个折叠的标题（那个折叠收起，即读者不展开时看到的样子）
        target = page.locator("p", has_text=text).first
        tail = target.element_handle().evaluate_handle(
            "p => { let e = p; while (e.nextElementSibling && e.tagName !== 'DETAILS') e = e.nextElementSibling;"
            " if (e.tagName === 'DETAILS') e.open = false; return e; }")
    target.scroll_into_view_if_needed()
    box = page.evaluate("([e, t]) => { const r = e.getBoundingClientRect(), b = (t || e).getBoundingClientRect();"
                        " return {x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: b.bottom - r.top}; }",
                        [target.element_handle(), tail])
    stem, seg = out[:-4] if out.endswith(".png") else out, 1800      # 长块按 1800 px 一段切开，便于逐段看清
    for k, y0 in enumerate(range(0, int(box["h"]) + 1, seg), 1):
        path = f"{stem}_{k:02d}.png"
        page.screenshot(path=path, full_page=True,
                        clip=dict(x=box["x"], y=box["y"] + y0, width=box["w"], height=min(seg, box["h"] - y0)))
        print(f"wrote {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--shot", nargs=2, metavar=("TEXT", "OUT_PNG"), help="把含 TEXT 的折叠块截图到 OUT_PNG（只用第一个页面）")
    args = ap.parse_args()
    total = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": args.width, "height": 900})
        if args.shot:
            check(page, args.pages[0])
            shot(page, *args.shot)
            browser.close()
            return
        for rel in args.pages:
            res = check(page, rel)
            bad = res["overflow"]
            merrors = res["merrors"]
            raw_dollars = res["raw_dollars"]
            total += len(bad) + len(merrors) + len(raw_dollars)
            print(
                f"== {rel}（窗口 {args.width}px）：超宽陈列公式 {len(bad)} 个，"
                f"MathJax 报错 {len(merrors)} 个，裸 $ {len(raw_dollars)} 处"
            )
            for b in bad:
                print(f"   [超宽] 超出 {b['over']} px：{b['tex'].strip()}")
            for e in merrors:
                print(f"   [merror] tex={e['tex']!r} text={e['text']!r}")
            for d in raw_dollars:
                print(f"   [裸 $] <{d['tag']}>：{d['text']}")
        browser.close()
    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
