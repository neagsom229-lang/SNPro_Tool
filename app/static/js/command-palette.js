(function () {
  var trigger = document.getElementById('commandPaletteTrigger');
  var root = document.getElementById('commandPalette');
  var input = document.getElementById('commandPaletteInput');
  var results = document.getElementById('commandPaletteResults');
  if (!root || !input || !results) return;

  var items = [];
  var activeIndex = -1;
  var lastFocus = null;
  var timer = null;

  function open() {
    if (!root.hidden) return;
    lastFocus = document.activeElement;
    root.hidden = false;
    root.setAttribute('aria-hidden', 'false');
    document.body.classList.add('cmdk-open');
    input.value = '';
    activeIndex = -1;
    fetchResults('');
    setTimeout(function () { input.focus(); }, 10);
  }

  function close() {
    if (root.hidden) return;
    root.hidden = true;
    root.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('cmdk-open');
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function escHtml(s) {
    return String(s || '').replace(/[&<>"']/g, function (c) {
      return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c];
    });
  }

  function render(list) {
    items = list || [];
    activeIndex = items.length ? 0 : -1;
    if (!items.length) {
      var _msg = (window.SNPRO_I18N && window.SNPRO_I18N.noResults) || 'No results found. Try a tool name, job, or page.';
      results.innerHTML = '<div class="cmdk-empty">' + escHtml(_msg) + '</div>';
      return;
    }
    var html = '';
    var lastKind = '';
    items.forEach(function (item, i) {
      if (item.kind !== lastKind) {
        lastKind = item.kind;
        html += '<div class="cmdk-group">' + escHtml(item.kind) + '</div>';
      }
      html += '<a class="cmdk-item' + (i === 0 ? ' is-active' : '') + '" role="option" aria-selected="' + (i === 0 ? 'true' : 'false') + '" data-index="' + i + '" href="' + escHtml(item.url) + '">'
        + '<span class="cmdk-icon"><i class="bi ' + escHtml(item.icon || 'bi-arrow-right') + '" aria-hidden="true"></i></span>'
        + '<span class="cmdk-copy"><strong>' + escHtml(item.label) + '</strong><span>' + escHtml(item.desc || '') + '</span></span>'
        + (item.meta ? '<span class="cmdk-meta">' + escHtml(item.meta) + '</span>' : '')
        + '</a>';
    });
    results.innerHTML = html;
  }

  function setActive(next) {
    if (!items.length) return;
    activeIndex = (next + items.length) % items.length;
    results.querySelectorAll('.cmdk-item').forEach(function (el, i) {
      var on = i === activeIndex;
      el.classList.toggle('is-active', on);
      el.setAttribute('aria-selected', on ? 'true' : 'false');
      if (on) el.scrollIntoView({ block: 'nearest' });
    });
  }

  function fetchResults(q) {
    fetch('/api/command-search?q=' + encodeURIComponent(q), { headers: { 'Accept': 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : { items: [] }; })
      .then(function (data) { render(data.items || []); })
      .catch(function () { render([]); });
  }

  input.addEventListener('input', function () {
    clearTimeout(timer);
    var q = input.value.trim();
    timer = setTimeout(function () { fetchResults(q); }, 120);
  });

  input.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(activeIndex + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(activeIndex - 1); }
    else if (e.key === 'Enter') {
      var el = results.querySelector('.cmdk-item.is-active');
      if (el) { e.preventDefault(); window.location.href = el.getAttribute('href'); }
    } else if (e.key === 'Escape') { e.preventDefault(); close(); }
  });

  results.addEventListener('mousemove', function (e) {
    var item = e.target.closest('.cmdk-item');
    if (!item) return;
    var idx = parseInt(item.getAttribute('data-index'), 10);
    if (!isNaN(idx) && idx !== activeIndex) setActive(idx);
  });

  root.addEventListener('click', function (e) {
    if (e.target && e.target.closest('[data-cmdk-close]')) close();
  });

  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
      e.preventDefault();
      if (root.hidden) open(); else close();
    }
    if (e.key === 'Escape' && !root.hidden) close();
  });

  if (trigger) trigger.addEventListener('click', open);
})();
