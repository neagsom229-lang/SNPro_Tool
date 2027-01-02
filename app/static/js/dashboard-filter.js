document.addEventListener('DOMContentLoaded', () => {
  const searchInput = document.getElementById('toolSearch');
  const categoryBtns = document.querySelectorAll('.category-btn');
  const toolItems = document.querySelectorAll('.tool-item');
  const noToolsFound = document.getElementById('noToolsFound');
  const countLabel = document.getElementById('toolCountLabel');
  const toggleToolsView = document.getElementById('toggleToolsView');
  const viewAllToolsLink = document.getElementById('viewAllToolsLink');

  if (!toolItems.length) return;

  let currentCategory = 'all tools';
  let expanded = false;

  function normalizeCat(v) {
    return (v || '').toLowerCase().trim();
  }

  function matchesCategory(item, selected) {
    const sel = normalizeCat(selected);
    if (!sel || sel === 'all' || sel === 'all tools') return true;
    const raw = normalizeCat(item.dataset.catRaw || item.dataset.category || '');
    const cat = normalizeCat(item.dataset.category || '');
    // support "images" chip matching Image tool category
    if (sel === 'images') return raw === 'image' || cat === 'images' || cat === 'image';
    if (sel === 'video' || sel === 'videos') return raw === 'video' || cat === 'video' || cat === 'videos';
    if (sel === 'audio' || sel === 'audios') return raw === 'audio' || cat === 'audio' || cat === 'audios';
    if (sel === 'documents' || sel === 'document') return raw === 'document' || cat === 'document' || cat === 'documents';
    if (sel === 'ai') return item.dataset.ai === 'true';
    return raw === sel || cat === sel;
  }

  function filterTools() {
    const query = (searchInput ? searchInput.value : '').toLowerCase().trim();
    const defaultView = !query && (currentCategory === 'all tools' || currentCategory === 'all');
    let matchedCount = 0;
    let visibleCount = 0;
    const total = toolItems.length;

    toolItems.forEach(item => {
      const name = (item.dataset.name || '').toLowerCase();
      const desc = (item.dataset.desc || '').toLowerCase();
      const matchesQuery = !query || name.includes(query) || desc.includes(query);
      const matchesCat = matchesCategory(item, currentCategory);
      const matches = matchesQuery && matchesCat;
      if (matches) matchedCount++;

      const limitHidden = defaultView && !expanded && matchedCount > 8;
      if (matches && !limitHidden) {
        item.classList.remove('d-none');
        visibleCount++;
      } else {
        item.classList.add('d-none');
      }
    });

    if (noToolsFound) noToolsFound.classList.toggle('d-none', matchedCount !== 0);

    if (countLabel) {
      if (defaultView && !expanded && matchedCount > 8) {
        countLabel.textContent = 'Showing 8 of ' + total + ' tools';
      } else if (query || !defaultView) {
        countLabel.textContent = 'Showing ' + visibleCount + ' of ' + total + ' tools';
      } else {
        countLabel.textContent = 'Showing ' + visibleCount + ' of ' + total + ' tools';
      }
    }

    if (toggleToolsView) {
      const canExpand = defaultView && matchedCount > 8;
      toggleToolsView.classList.toggle('d-none', !canExpand);
      toggleToolsView.textContent = expanded ? 'Show top 8' : 'Show all tools';
      toggleToolsView.setAttribute('aria-expanded', expanded ? 'true' : 'false');
    }
    if (viewAllToolsLink) {
      // keep link visible; it's a real navigation to full catalog
      viewAllToolsLink.classList.remove('d-none');
    }
  }

  if (searchInput) {
    searchInput.addEventListener('input', () => {
      if (!searchInput.value.trim()) expanded = false;
      filterTools();
    });
  }

  categoryBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      categoryBtns.forEach(b => { b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); });
      btn.classList.add('active');
      btn.setAttribute('aria-pressed', 'true');
      currentCategory = normalizeCat(btn.dataset.category || 'all tools');
      expanded = false;
      filterTools();
    });
  });

  const clearBtn = document.getElementById('clearToolSearch');
  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      if (searchInput) searchInput.value = '';
      categoryBtns.forEach(b => {
        const isAll = normalizeCat(b.dataset.category) === 'all tools' || normalizeCat(b.dataset.category) === 'all';
        b.classList.toggle('active', isAll);
        b.setAttribute('aria-pressed', isAll ? 'true' : 'false');
      });
      currentCategory = 'all tools';
      expanded = false;
      filterTools();
      if (searchInput) searchInput.focus();
    });
  }

  if (toggleToolsView) {
    toggleToolsView.addEventListener('click', () => { expanded = !expanded; filterTools(); });
  }

  filterTools();
});
