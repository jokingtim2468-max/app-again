/* Small, safe markdown renderer for assistant messages and skill previews.
 * Order matters: the whole input is HTML-escaped FIRST, then only a fixed set
 * of tags is produced. Links are limited to https and carry no href; clicks are
 * routed through the app (openExternal). */
(function () {
  'use strict';

  function esc(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // Applies inline rules to an already-escaped line.
  function inline(text) {
    const codes = [];
    let s = text.replace(/`([^`\n]+)`/g, (_, code) => {
      codes.push(code);
      return '\u0001' + (codes.length - 1) + '\u0001';
    });
    s = s.replace(/\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)/g,
      (_, label, url) => `<a class="md-link" data-href="${url}" role="link" tabindex="0">${label}</a>`);
    s = s.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, '$1<em>$2</em>');
    s = s.replace(/\u0001(\d+)\u0001/g, (_, i) => `<code>${codes[Number(i)]}</code>`);
    return s;
  }

  // Block-level rules for a chunk of text that contains no code fences.
  function blocks(text) {
    const lines = esc(text).split('\n');
    let html = '';
    let list = null;
    let para = [];
    const flush = () => {
      if (para.length) {
        html += '<p>' + para.map(inline).join('<br>') + '</p>';
        para = [];
      }
    };
    const closeList = () => {
      if (list) {
        html += '</' + list + '>';
        list = null;
      }
    };
    for (const raw of lines) {
      const line = raw.replace(/\s+$/, '');
      let m;
      if (!line.trim()) {
        flush();
        closeList();
      } else if ((m = line.match(/^(#{1,3})\s+(.*)$/))) {
        flush();
        closeList();
        const level = m[1].length + 2; // # -> h3, ## -> h4, ### -> h5
        html += `<h${level}>${inline(m[2])}</h${level}>`;
      } else if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
        flush();
        if (list !== 'ul') { closeList(); html += '<ul>'; list = 'ul'; }
        html += '<li>' + inline(m[1]) + '</li>';
      } else if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
        flush();
        if (list !== 'ol') { closeList(); html += '<ol>'; list = 'ol'; }
        html += '<li>' + inline(m[1]) + '</li>';
      } else {
        closeList();
        para.push(line);
      }
    }
    flush();
    closeList();
    return html;
  }

  function render(markdown) {
    // Strip NUL so the internal placeholder marker cannot be forged.
    const src = String(markdown == null ? '' : markdown).replace(/\u0000|\u0001/g, '');
    const fence = /```[\w-]*\n?([\s\S]*?)```/g;
    let out = '';
    let last = 0;
    let m;
    while ((m = fence.exec(src))) {
      out += blocks(src.slice(last, m.index));
      out += '<pre class="md-code"><code>' + esc(m[1].replace(/\n$/, '')) + '</code></pre>';
      last = fence.lastIndex;
    }
    out += blocks(src.slice(last));
    return out;
  }

  window.Markdown = { render, esc };
})();
