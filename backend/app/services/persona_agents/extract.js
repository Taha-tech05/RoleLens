() => {
  // Structured, read-only extraction of the CURRENT page. Does not modify the DOM.
  // Output feeds the Persona Engine; the agent never receives this raw structure.
  if (!window.__rl) { window.__rl = { ids: new WeakMap(), rev: new Map(), next: 1 }; }
  const RL = window.__rl;
  RL.rev = new Map();

  const INTERACTIVE = 'a[href], button, input:not([type=hidden]), select, textarea, summary, ' +
    '[role=button], [role=link], [role=menuitem], [role=tab], [role=checkbox], [role=switch], [role=option], ' +
    '[onclick], [tabindex]:not([tabindex="-1"])';
  const INLINE = new Set(['SPAN','B','I','STRONG','EM','SMALL','MARK','CODE','BR','U','SUB','SUP','TIME','ABBR']);
  const SKIP = new Set(['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','HEAD','SVG','META','LINK']);

  const visible = (el) => {
    if (!el.getClientRects || el.getClientRects().length === 0) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const visibleChain = (el) => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { if (!visible(e)) return false; } return true; };

  // Hover-reveal rules: selectors where something FOLLOWS :hover (e.g. ".menu:hover .dropdown")
  const hoverSelectors = [];
  try {
    for (const sheet of Array.from(document.styleSheets)) {
      let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
      for (const rule of Array.from(rules || [])) {
        if (!rule.selectorText || rule.selectorText.indexOf(':hover') < 0) continue;
        for (const sel of rule.selectorText.split(',')) {
          if (/:hover[^,]*?[\s>+~]+\S/.test(sel.trim())) {
            hoverSelectors.push(sel.trim().replace(/:hover/g, ''));
          }
        }
      }
    }
  } catch (e) {}
  const isHoverOnly = (el) => {
    if (el.closest('[data-hover-menu], [data-hover-only]')) return true;
    for (const s of hoverSelectors) { try { if (el.closest(s)) return true; } catch (e) {} }
    return false;
  };

  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const isInteractive = (el) => el.matches && el.matches(INTERACTIVE);

  const textOf = (node) => {
    let out = '';
    const rec = (n) => {
      if (n.nodeType === 3) { out += n.nodeValue + ' '; return; }
      if (n.nodeType !== 1) return;
      if (SKIP.has(n.tagName.toUpperCase()) || !visible(n)) return;
      if (n !== node && isInteractive(n)) return;
      for (const c of n.childNodes) rec(c);
    };
    rec(node);
    return clean(out);
  };

  const roleOf = (el) => {
    const r = el.getAttribute('role'); if (r) return r;
    const t = el.tagName.toLowerCase();
    if (t === 'a') return 'link';
    if (t === 'button' || t === 'summary') return 'button';
    if (t === 'select') return 'combobox';
    if (t === 'textarea') return 'textbox';
    if (t === 'input') {
      const ty = (el.getAttribute('type') || 'text').toLowerCase();
      if (ty === 'checkbox') return 'checkbox'; if (ty === 'radio') return 'radio';
      if (['submit','button','reset'].includes(ty)) return 'button';
      return 'textbox';
    }
    return 'generic';
  };

  const elements = [];
  for (const el of document.querySelectorAll(INTERACTIVE)) {
    if (!visibleChain(el)) continue;
    let id = RL.ids.get(el);
    if (!id) { id = 'e' + (RL.next++); RL.ids.set(el, id); }
    RL.rev.set(id, el);
    const tag = el.tagName.toLowerCase();
    const isField = ['input','select','textarea'].includes(tag);
    let text = '';
    if (isField) {
      const lab = el.labels && el.labels.length ? clean(Array.from(el.labels).map(l => l.innerText).join(' ')) : '';
      const ty = (el.getAttribute('type') || '').toLowerCase();
      text = (['submit','button','reset'].includes(ty)) ? clean(el.value) : lab;
    } else { text = textOf(el); }
    const img = el.querySelector('img[alt]'); const svgTitle = el.querySelector('svg title');
    const aria = el.getAttribute('aria-label') || (img && img.getAttribute('alt')) || (svgTitle && svgTitle.textContent) || null;
    const title = el.getAttribute('title');
    const tooltip = el.getAttribute('data-tooltip') || el.getAttribute('data-title') || title || null;
    const glyphOnly = text.length > 0 && text.length <= 2 && !/[A-Za-z0-9]/.test(text);
    const hasIconMarkup = !!el.querySelector('svg, img, i, [class*=icon], [class*=Icon]') || /icon/i.test(el.className || '') || glyphOnly;
    const iconOnly = !isField && (text === '' || glyphOnly) && (hasIconMarkup || !!aria || !!title);
    let options = null;
    if (tag === 'select') options = Array.from(el.options).map(o => clean(o.text));
    elements.push({
      id, role: roleOf(el), element_type: isField ? (tag === 'input' ? (el.getAttribute('type') || 'text') : tag) : tag,
      text: glyphOnly ? '' : text, aria_label: aria ? clean(aria) : null, title: title ? clean(title) : null,
      tooltip: tooltip ? clean(tooltip) : null, placeholder: el.getAttribute('placeholder'),
      value: isField && !['submit','button','reset','password'].includes((el.getAttribute('type')||'').toLowerCase()) ? (el.value || null) : null,
      enabled: !(el.disabled || el.getAttribute('aria-disabled') === 'true'),
      icon_only: iconOnly, hover_only: isHoverOnly(el), options, href: el.getAttribute('href'),
    });
  }

  const blocks = [];
  const KIND = (el) => {
    const t = el.tagName.toLowerCase(), role = el.getAttribute('role');
    if (/^h[1-6]$/.test(t) || role === 'heading') return 'heading';
    if (role === 'alert' || el.matches('.error, .error-message, .alert-danger, [data-error], [aria-live=assertive]')) return 'error';
    if (role === 'status' || el.matches('.toast, .success, .alert-success, [aria-live=polite]')) return 'status';
    if (role === 'tooltip' || el.matches('.tooltip')) return 'tooltip';
    if (['label','legend','th','dt','caption'].includes(t)) return 'label';
    return null;
  };
  const BLOCK_TAGS = new Set(['P','LI','TD','DD','BLOCKQUOTE','PRE','FIGCAPTION']);
  const walk = (n) => {
    if (n.nodeType !== 1) return;
    if (SKIP.has(n.tagName.toUpperCase()) || !visible(n)) return;
    if (isInteractive(n) && !n.matches('label')) return;
    const kind = KIND(n);
    if (kind) { const t = textOf(n); if (t) blocks.push({ kind, text: t, hover_only: isHoverOnly(n) }); return; }
    if (BLOCK_TAGS.has(n.tagName) || (Array.from(n.children).length > 0 && Array.from(n.children).every(c => INLINE.has(c.tagName)) && textOf(n))) {
      const t = textOf(n); if (t) blocks.push({ kind: 'paragraph', text: t, hover_only: isHoverOnly(n) }); return;
    }
    let own = '';
    for (const c of n.childNodes) if (c.nodeType === 3) own += c.nodeValue + ' ';
    own = clean(own);
    if (own) blocks.push({ kind: 'paragraph', text: own, hover_only: isHoverOnly(n) });
    for (const c of n.children) walk(c);
  };
  if (document.body) walk(document.body);

  return { url: location.href, title: document.title, elements, text_blocks: blocks.slice(0, 300) };
}
