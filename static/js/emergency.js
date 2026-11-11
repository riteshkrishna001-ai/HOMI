document.addEventListener('DOMContentLoaded', () => {
  const { $ } = window.Homi;
  const note = $('#offline-note');

  function updateStatus() {
    if (!note) return;
    if (!navigator.onLine) {
      note.textContent = 'Offline mode active: cached emergency numbers and 24/7 medical contacts remain available.';
    } else if (!note.textContent.includes('Available offline')) {
      note.textContent = 'Emergency numbers and 24/7 medical places are cached for offline access.';
    }
  }

  window.addEventListener('online', updateStatus);
  window.addEventListener('offline', updateStatus);
  updateStatus();
});
