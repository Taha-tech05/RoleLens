"""Shared pieces for the deterministic checks (H2): page instrumentation and the finding record."""
import hashlib
from urllib.parse import urlparse

# Installed before any page script runs (context.add_init_script).
# Counts DOM mutations and clipboard writes, and lists probe candidates in a stable document order.
INIT_JS = r"""
(() => {
  if (window.__rl) return;  // the same context may register this script more than once
  window.__rl = { mutations: 0, clipboard: 0 };
  new MutationObserver(list => { window.__rl.mutations += list.length; })
    .observe(document, { subtree: true, childList: true, attributes: true, characterData: true });

  if (navigator.clipboard && navigator.clipboard.writeText) {
    const write = navigator.clipboard.writeText.bind(navigator.clipboard);
    navigator.clipboard.writeText = (...a) => { window.__rl.clipboard++; return write(...a).catch(() => {}); };
  }
  const exec = document.execCommand.bind(document);
  document.execCommand = (cmd, ...rest) => { if (cmd === 'copy') window.__rl.clipboard++; return exec(cmd, ...rest); };

  const SEL = 'a[href], button, summary, input[type=button], input[type=submit], input[type=reset], ' +
              'input[type=checkbox], input[type=radio], [role=button], [role=link], [role=tab], ' +
              '[role=menuitem], [onclick]';
  const visible = el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
  };
  const enabled = el => !el.disabled && el.getAttribute('aria-disabled') !== 'true';

  window.__rlCandidates = () => {
    const set = new Set(document.querySelectorAll(SEL));
    // "Looks clickable": pointer cursor that is not just inherited from a clickable ancestor.
    for (const el of document.body.querySelectorAll('*'))
      if (getComputedStyle(el).cursor === 'pointer' &&
          !(el.parentElement && getComputedStyle(el.parentElement).cursor === 'pointer')) set.add(el);
    return [...set]
      .filter(el => visible(el) && enabled(el))
      .filter(el => { for (let p = el.parentElement; p; p = p.parentElement) if (set.has(p)) return false; return true; })
      .sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) ? -1 : 1);
  };

  window.__rlDescribe = el => {
    const path = [];
    for (let e = el; e && e.nodeType === 1 && e !== document.body; e = e.parentElement) {
      if (e.id) { path.unshift('#' + CSS.escape(e.id)); break; }
      const same = [...e.parentElement.children].filter(c => c.tagName === e.tagName);
      path.unshift(e.tagName.toLowerCase() + (same.length > 1 ? `:nth-of-type(${same.indexOf(e) + 1})` : ''));
    }
    const text = (el.innerText || el.value || el.getAttribute('aria-label') || el.title || '').trim().replace(/\s+/g, ' ');
    return { selector: path.join(' > '), text: text.slice(0, 80), tag: el.tagName.toLowerCase(),
             href: el.getAttribute('href'), action: el.form ? el.form.getAttribute('action') : null };
  };
})();
"""


def fingerprint(role: str, task_id: str, url: str, element: str, issue_type: str) -> str:
    """role + task + page + element + issue type (guide T7); page is the URL path so hosts can differ."""
    raw = "|".join([role, task_id, urlparse(url).path, element, issue_type])
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


SEVERITY = {1: "low", 2: "medium", 3: "high", 4: "critical"}  # same labels as synthesis/severity.py


def finding(*, source: str, category: str, severity: int, issue_type: str, url: str, element: str,
            evidence: dict, role: str = "", task_id: str = "", run_id: str = "") -> dict:
    """Finding dict that validates as app.schemas.finding.FindingSchema (severity 1-4 -> low..critical)."""
    fp = fingerprint(role, task_id, url, element, issue_type)
    return {
        "finding_id": f"{source}-{fp}", "run_id": run_id or None, "source": source, "category": category,
        "severity": SEVERITY[severity], "issue_type": issue_type, "role": role, "task_id": task_id, "page": url, "element": element,
        "evidence": {"issue_type": issue_type, **evidence}, "fingerprint": fp,
    }
