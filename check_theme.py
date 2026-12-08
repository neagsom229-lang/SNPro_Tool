from pathlib import Path

base = Path('app/templates/base.html')
text = base.read_text(encoding='utf-8') if base.exists() else ''
checks = {
    'snpro-theme': 'snpro-theme' in text,
    'prefersDark': 'prefersDark' in text,
    'dark': "'dark'" in text or '"dark"' in text,
    'stored': 'stored' in text,
    'data-theme': 'data-theme' in text,
}
for k, v in checks.items():
    print(f'{k}: {v}')
