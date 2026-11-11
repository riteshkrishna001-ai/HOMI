document.addEventListener('DOMContentLoaded', () => {
  const { $, esc, csrfToken, postForm } = window.Homi;
  const listEl = $('#gr');
  const createForm = $('#ng');
  const msgEl = $('#sg-msg');

  if (listEl) {
    listEl.addEventListener('submit', async (e) => {
      const form = e.target.closest('.sg-form');
      if (!form) return;
      e.preventDefault();
      const btn = form.querySelector('button');
      const card = form.closest('article');
      const countEl = card.querySelector('.gc');
      const url = btn.dataset.toggleUrl || form.action;
      const res = await postForm(url, {});
      if (res.ok) {
        btn.setAttribute('aria-pressed', String(res.data.joined));
        btn.textContent = res.data.joined ? 'Joined' : 'Join group';
        if (countEl) {
          const n = res.data.count;
          countEl.textContent = `${n} ${n === 1 ? 'member' : 'members'}`;
        }
      }
    });
  }

  if (createForm) {
    createForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(createForm);
      const res = await postForm(createForm.action, fd);
      if (res.ok && res.data.group) {
        const g = res.data.group;
        const token = esc(csrfToken());
        const html = `<article class="card"><div class="ev"><div><p class="lbl">${esc(g.subject)}</p><h2>${esc(g.title)}</h2><p>${esc(g.when)} · ${esc(g.where)} · <span class="gc">${g.count} ${g.count === 1 ? 'member' : 'members'}</span></p></div><form method="post" action="/study/${g.id}/toggle/" class="sg-form"><input type="hidden" name="csrfmiddlewaretoken" value="${token}"><button class="btn" type="submit" data-toggle-url="/study/${g.id}/toggle/" aria-pressed="${g.joined ? 'true' : 'false'}">${g.joined ? 'Joined' : 'Join group'}</button></form></div></article>`;
        listEl.insertAdjacentHTML('afterbegin', html);
        createForm.reset();
        const details = createForm.closest('details');
        if (details) details.open = false;
        if (msgEl) msgEl.textContent = '';
      } else if (msgEl) {
        msgEl.textContent = res.data.error || 'Could not create study group.';
      }
    });
  }
});
