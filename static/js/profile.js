document.addEventListener('DOMContentLoaded', () => {
  const { $ } = window.Homi;
  const logoutForm = $('#logout-form');

  if (logoutForm && 'caches' in window) {
    logoutForm.addEventListener('submit', () => {
      caches.keys().then((keys) =>
        Promise.all(
          keys
            .filter((k) => k.startsWith('homi-shell-'))
            .map((k) => caches.open(k).then((c) => c.delete('/emergency/')))
        )
      ).catch(() => {});
    });
  }
});
