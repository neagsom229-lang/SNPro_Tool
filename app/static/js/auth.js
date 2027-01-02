document.addEventListener('DOMContentLoaded', () => {
  const I18N = window.SNPRO_I18N || {};
  // Password show/hide toggle
  const toggleButtons = document.querySelectorAll('[data-password-toggle]');
  toggleButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetSelector = btn.getAttribute('data-target');
      const input = document.querySelector(targetSelector);
      if (!input) return;
      const icon = btn.querySelector('i');
      if (input.type === 'password') {
        input.type = 'text';
        btn.setAttribute('aria-label', I18N.hidePassword || 'Hide password');
        if (icon) {
          icon.classList.remove('bi-eye');
          icon.classList.add('bi-eye-slash');
        }
      } else {
        input.type = 'password';
        btn.setAttribute('aria-label', I18N.showPassword || 'Show password');
        if (icon) {
          icon.classList.remove('bi-eye-slash');
          icon.classList.add('bi-eye');
        }
      }
    });
  });
});
