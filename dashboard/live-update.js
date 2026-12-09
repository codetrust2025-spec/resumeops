/* Live refreshes that leave the reader alone (My Resumes and Candidates refresh every few seconds).

   - patch(old, fresh): when a refreshed card or row has the same structure as the one on screen (only its progress,
     stage, GPU reading or status text changed), its text and attributes are updated in place: the element, its
     open sections, ticked boxes, typed text, focus and inner scroll positions stay as they are.
   - carry(old, fresh): when it has to be rebuilt (its status or actions changed), the new one takes over what the
     reader had: open sections, typed text and ticks, inner scroll positions and focus (without scrolling).
   - keepPlace(selector, change): the element the reader is looking at (a card or row matched by selector, found
     again by its id after the change) stays at the same height on screen. Safari has no scroll anchoring of its
     own, so a card above the view that grows or shrinks moved everything below it; the lists that refresh opt
     out of the browser's anchoring (overflow-anchor: none) so every browser behaves the same.
   Nothing here focuses or scrolls anything the reader was not already on. */
'use strict';
const LiveUpdate = (() => {
  const FIELDS = 'input, textarea, select';

  function sameShape(a, b) {
    if (a.nodeType !== b.nodeType || a.nodeName !== b.nodeName) return false;
    if (a.nodeType !== Node.ELEMENT_NODE) return true;
    const left = a.childNodes, right = b.childNodes;
    if (left.length !== right.length) return false;
    for (let index = 0; index < left.length; index++) if (!sameShape(left[index], right[index])) return false;
    return true;
  }

  // What the reader owns: whether a section is open (and what the page's own owns() names, such as an open menu's
  // place). Everything else is the server's to update.
  function sync(a, b, owns) {
    const owned = (node, name) => (name === 'open' && node.nodeName === 'DETAILS') || owns(node, name);
    if (a.nodeType !== Node.ELEMENT_NODE) {
      if (a.nodeValue !== b.nodeValue) a.nodeValue = b.nodeValue;
      return;
    }
    for (const {name, value} of [...b.attributes]) {
      if (!owned(a, name) && a.getAttribute(name) !== value) a.setAttribute(name, value);
    }
    for (const {name} of [...a.attributes]) if (!owned(a, name) && !b.hasAttribute(name)) a.removeAttribute(name);
    // Attributes and a text box's text are its default value: a field the reader changed keeps what they typed.
    for (let index = 0; index < a.childNodes.length; index++) sync(a.childNodes[index], b.childNodes[index], owns);
  }

  // Updates old in place to read as fresh; false (and nothing changed) when their structure differs.
  function patch(old, fresh, owns = () => false) {
    if (!sameShape(old, fresh)) return false;
    sync(old, fresh, owns);
    return true;
  }

  // patch() for a container's children: the children are updated in place when they match, replaced otherwise.
  function patchChildren(parent, nodes) {
    const fresh = parent.cloneNode(false);
    fresh.append(...nodes);
    if (!patch(parent, fresh)) parent.replaceChildren(...fresh.childNodes);
  }

  // Puts nodes in list, in order. Nodes that leave are removed first, so the others stay where they are: moving a
  // node out and back in (the old way) dropped the focus of anything inside it.
  function place(list, nodes) {
    const wanted = new Set(nodes);
    for (const child of [...list.children]) if (!wanted.has(child)) child.remove();
    nodes.forEach((node, index) => {
      if (list.children[index] !== node) list.insertBefore(node, list.children[index] || null);
    });
  }

  // A field's identity within its card: tag, type, name, the value of a tick box, and which of those it is.
  function fieldKeys(root) {
    const counts = new Map();
    return [...root.querySelectorAll(FIELDS)].map(field => {
      const checkable = field.type === 'checkbox' || field.type === 'radio';
      const base = [field.nodeName, field.type, field.name, checkable ? field.value : ''].join('|');
      const nth = counts.get(base) || 0;
      counts.set(base, nth + 1);
      return [base + '|' + nth, field];
    });
  }

  // An element's place in its card, for elements without a name (a section, a button, a scrolled panel).
  function path(root, node) {
    const steps = [];
    for (let at = node; at && at !== root; at = at.parentElement) {
      steps.push(at.nodeName + ':' + [...at.parentElement.children].filter(child => child.nodeName === at.nodeName).indexOf(at));
    }
    return steps.reverse().join('/');
  }

  function byPath(root, key) {
    let at = root;
    for (const step of key ? key.split('/') : []) {
      const [name, index] = step.split(':');
      at = [...at.children].filter(child => child.nodeName === name)[Number(index)];
      if (!at) return null;
    }
    return at;
  }

  function carry(old, fresh) {
    // Open sections, matched by their class and order.
    const sections = root => {
      const seen = new Map();
      return [...root.querySelectorAll('details')].map(details => {
        const nth = seen.get(details.className) || 0;
        seen.set(details.className, nth + 1);
        return [details.className + '|' + nth, details];
      });
    };
    const opened = new Map(sections(old).map(([key, details]) => [key, details.open]));
    for (const [key, details] of sections(fresh)) if (opened.has(key)) details.open = opened.get(key);
    // Typed text and ticks the reader changed.
    const fields = new Map(fieldKeys(old));
    for (const [key, field] of fieldKeys(fresh)) {
      const before = fields.get(key);
      if (!before) continue;
      if (before.type === 'checkbox' || before.type === 'radio') {
        if (before.checked !== before.defaultChecked) field.checked = before.checked;
      } else if (before.nodeName === 'SELECT' || before.value !== before.defaultValue) {
        field.value = before.value;
      }
    }
    // Inner panels the reader scrolled.
    for (const node of [old, ...old.querySelectorAll('*')]) {
      if (!node.scrollTop && !node.scrollLeft) continue;
      const twin = node === old ? fresh : byPath(fresh, path(old, node));
      if (twin) { twin.scrollTop = node.scrollTop; twin.scrollLeft = node.scrollLeft; }
    }
    // Focus, without scrolling: the same field, else the element in the same place.
    const active = document.activeElement;
    if (active && active !== old && old.contains(active)) {
      const named = fieldKeys(old).find(([, field]) => field === active)?.[0];
      const twin = named ? new Map(fieldKeys(fresh)).get(named) : byPath(fresh, path(old, active));
      if (twin && twin.nodeName === active.nodeName) {
        return () => {
          twin.focus({preventScroll: true});
          if (typeof active.selectionStart === 'number' && typeof twin.setSelectionRange === 'function') {
            try { twin.setSelectionRange(active.selectionStart, active.selectionEnd, active.selectionDirection); } catch (_) {}
          }
        };
      }
    }
    return () => {};
  }

  // The element that scrolls node: a panel with its own scrolling (My Resumes on a computer), else the page.
  function scroller(node) {
    for (let at = node.parentElement; at && at !== document.body; at = at.parentElement) {
      if (/(auto|scroll)/.test(getComputedStyle(at).overflowY) && at.scrollHeight > at.clientHeight) return at;
    }
    return null;
  }

  // Run change() keeping the card the reader is looking at where it is on screen.
  function keepPlace(selector, change) {
    const key = node => node.id || node.dataset.id || '';
    const visible = [...document.querySelectorAll(selector)].filter(node => key(node))
      .map(node => [node, node.getBoundingClientRect()])
      .filter(([, box]) => box.height && box.bottom > 0 && box.top < innerHeight);
    const active = document.activeElement;
    // The card holding the focused control when it is on screen, else the first card on screen.
    const [anchor, box] = visible.find(([node]) => active && node.contains(active)) || visible[0] || [];
    const id = anchor && key(anchor);
    const top = box && box.top;
    const result = change();
    if (id) {
      const now = [...document.querySelectorAll(selector)].find(node => key(node) === id);
      const shift = now ? now.getBoundingClientRect().top - top : 0;
      if (Math.abs(shift) >= 1) {
        const panel = scroller(now);
        if (panel) panel.scrollTop += shift;
        else scrollTo(scrollX, scrollY + shift);
      }
    }
    return result;
  }

  return {patch, patchChildren, place, carry, keepPlace};
})();
