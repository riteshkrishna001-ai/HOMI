document.addEventListener('DOMContentLoaded', () => {
  const { $, esc, csrfToken, postForm } = window.Homi;
  const askForm = $('#ask');
  const root = $('#qs');
  const statusEl = $('#posted');

  function renderAnswer(a) {
    const badge = a.badge ? `<span class="vb">${esc(a.badge)}</span>` : '';
    const token = esc(csrfToken());
    return `<div class="ans"><div class="ah"><b>${esc(a.by)}</b><span class="mu">${esc(a.role)}</span>${badge}</div><p>${esc(a.text)}</p><form method="post" action="/community/answers/${a.id}/helpful/" class="hf-form" style="display:inline"><input type="hidden" name="csrfmiddlewaretoken" value="${token}"><button class="chip" type="submit" data-helpful-url="/community/answers/${a.id}/helpful/" aria-pressed="${a.voted ? 'true' : 'false'}">Helpful · ${a.helpful}</button></form></div>`;
  }

  function renderQuestion(q) {
    const token = esc(csrfToken());
    const ansCount = q.answers.length;
    return `<article class="card q" data-question-id="${q.id}"><p class="lbl">${esc(q.cat_label)} · ${esc(q.ago)}</p><h2>${esc(q.title)}</h2><p class="mu">${esc(q.body)}</p><p class="by">${esc(q.by)} · ${ansCount} ${ansCount === 1 ? 'answer' : 'answers'}</p>${q.answers.map(renderAnswer).join('')}<details class="wa"><summary class="btn">Write an answer</summary><form method="post" action="/community/${q.id}/answer/" data-a="${q.id}"><input type="hidden" name="csrfmiddlewaretoken" value="${token}"><label for="a${q.id}">Your answer</label><textarea id="a${q.id}" name="t" required rows="3" maxlength="2000"></textarea><button class="btn pri" type="submit">Post answer</button></form></details></article>`;
  }

  if (askForm) {
    askForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(askForm);
      const res = await postForm(askForm.action, fd);
      if (res.ok && res.data.question) {
        root.insertAdjacentHTML('afterbegin', renderQuestion(res.data.question));
        askForm.reset();
        statusEl.textContent = 'Question posted.';
      } else {
        statusEl.textContent = res.data.error || 'Could not post question.';
      }
    });
  }

  if (root) {
    root.addEventListener('submit', async (e) => {
      const hfForm = e.target.closest('.hf-form');
      if (hfForm) {
        e.preventDefault();
        const btn = hfForm.querySelector('button');
        const url = btn.dataset.helpfulUrl || hfForm.action;
        const res = await postForm(url, {});
        if (res.ok) {
          btn.setAttribute('aria-pressed', String(res.data.voted));
          btn.textContent = `Helpful · ${res.data.helpful}`;
        }
        return;
      }

      const ansForm = e.target.closest('[data-a]');
      if (ansForm) {
        e.preventDefault();
        const fd = new FormData(ansForm);
        const res = await postForm(ansForm.action, fd);
        if (res.ok && res.data.answer) {
          const card = ansForm.closest('.q');
          const details = ansForm.closest('details');
          details.insertAdjacentHTML('beforebegin', renderAnswer(res.data.answer));
          const count = card.querySelectorAll('.ans').length;
          const byEl = card.querySelector('.by');
          if (byEl) {
            const authorPart = byEl.textContent.split(' · ')[0];
            byEl.textContent = `${authorPart} · ${count} ${count === 1 ? 'answer' : 'answers'}`;
          }
          ansForm.reset();
          details.open = false;
        }
      }
    });
  }
});
