document.addEventListener('DOMContentLoaded', () => {
  const { $, postForm } = window.Homi;
  const evRoot = $('#ev');

  if (evRoot) {
    evRoot.addEventListener('submit', async (e) => {
      const form = e.target.closest('.ev-form');
      if (!form) return;
      e.preventDefault();
      const btn = form.querySelector('button');
      const card = form.closest('article');
      const countEl = card.querySelector('.ec');
      const url = btn.dataset.rsvpUrl || form.action;
      const res = await postForm(url, {});
      if (res.ok) {
        btn.setAttribute('aria-pressed', String(res.data.going));
        btn.textContent = res.data.going ? 'Going' : 'RSVP';
        if (countEl) countEl.textContent = String(res.data.count);
      }
    });
  }
});
