document.addEventListener('DOMContentLoaded', () => {
  const { $ } = window.Homi;
  const logoutForm = $('#logout-form');

  if (logoutForm && 'caches' in window) {
    logoutForm.addEventListener('submit', () => {
      caches.open('homi-shell-v1').then((cache) => {
        cache.delete('/emergency/');
      }).catch(() => {});
    });
  }
});
