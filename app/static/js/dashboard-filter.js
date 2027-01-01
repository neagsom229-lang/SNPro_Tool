document.addEventListener('DOMContentLoaded', () => {
  // Animated counters (used by legacy/stat elements if present)
  const counters = document.querySelectorAll('.stat-number');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const target = parseFloat(entry.target.dataset.target);
          const suffix = entry.target.dataset.suffix || '';
          animateCounter(entry.target, target, suffix);
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.3 });
    counters.forEach(c => observer.observe(c));
  }

  function animateCounter(el, target, suffix) {
    if (!target) { el.textContent = '0' + suffix; return; }
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      el.textContent = target + suffix;
      return;
    }
    let current = 0;
    const step = target / 30;
    const timer = setInterval(() => {
      current += step;
      if (current >= target) {
        el.textContent = target + suffix;
        clearInterval(timer);
      } else {
        el.textContent = Math.floor(current) + suffix;
      }
    }, 30);
  }

  // Client-side search & category filter
  const searchInput = document.getElementById('toolSearch');
  const categoryBtns = document.querySelectorAll('.category-btn');
  const toolItems = document.querySelectorAll('.tool-item');
  const noToolsFound = document.getElementById('noToolsFound');
  const toggleToolsView = document.getElementById('toggleToolsView');

  let currentCategory = 'all';
  let expanded = false; // authoritative catalog expansion state (default collapsed)

  function syncToggle(visible, isExpanded) {
    if (!toggleToolsView) return;
    toggleToolsView.classList.toggle('d-none', !visible);
    toggleToolsView.textContent = isExpanded ? 'Show top 8' : 'Show all tools';
    toggleToolsView.setAttribute('aria-expanded', isExpanded ? 'true' : 'false');
    toggleToolsView.removeAttribute('aria-pressed');
  }

  function filterTools() {
    const query = (searchInput ? searchInput.value : '').toLowerCase().trim();
    const defaultView = !query && currentCategory === 'all';
    let matchedCount = 0;
    let visibleCount = 0;

    toolItems.forEach(item => {
      const name = item.dataset.name || '';
      const desc = item.dataset.desc || '';
      const cat = item.dataset.category || '';
      const isAi = item.dataset.ai === 'true';

      const matchesQuery = !query || name.includes(query) || desc.includes(query);
      let matchesCat = true;
      if (currentCategory === 'ai') {
        matchesCat = isAi;
      } else if (currentCategory !== 'all') {
        matchesCat = (cat === currentCategory);
      }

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

    if (noToolsFound) {
      noToolsFound.classList.toggle('d-none', matchedCount !== 0);
    }
    const countLabel = document.getElementById('toolCountLabel');
    if (countLabel) {
      if (defaultView && !expanded && matchedCount > 8) {
        countLabel.textContent = 'Showing 8 of ' + matchedCount + ' tools';
      } else {
        countLabel.textContent = visibleCount + (visibleCount === 1 ? ' tool' : ' tools');
      }
    }
    const canExpand = defaultView && matchedCount > 8;
    syncToggle(canExpand, expanded);
  }

  if (searchInput) {
    searchInput.addEventListener('input', () => {
      // Manual clear/search: preserve active category; default collapsed state applies when query is empty.
      if (!searchInput.value.trim()) {
        expanded = false;
      }
      filterTools();
    });
  }

  if (toggleToolsView) {
    toggleToolsView.addEventListener('click', () => {
      expanded = !expanded;
      filterTools();
    });
  }

  const clearBtn = document.getElementById('clearToolSearch');
  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      // Reset-filters action: restore default catalog state.
      if (searchInput) searchInput.value = '';
      categoryBtns.forEach(b => {
        const isAll = b.dataset.category === 'all';
        b.classList.toggle('active', isAll);
        b.setAttribute('aria-pressed', isAll ? 'true' : 'false');
      });
      currentCategory = 'all';
      expanded = false;
      filterTools();
      if (searchInput) searchInput.focus();
    });
  }

  categoryBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      categoryBtns.forEach(b => { b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); });
      btn.classList.add('active');
      btn.setAttribute('aria-pressed', 'true');
      currentCategory = btn.dataset.category || 'all';
      filterTools();
    });
  });

  // Initial state: show all tools unless toggled.
  filterTools();
});
