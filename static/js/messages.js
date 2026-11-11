document.addEventListener('DOMContentLoaded', () => {
  const { $, esc, postForm } = window.Homi;
  const wrap = $('.msgs');
  if (!wrap) return;

  const pollUrl = wrap.dataset.pollUrl || '/api/messages/';
  const pl = $('#pl');
  const th = $('#th');
  const cm = $('#cm');
  const mi = $('#mi');
  const toLabel = $('#to');
  const toIdInput = $('#to-id');

  let curPeerId = toIdInput ? toIdInput.value : '';
  let lastRenderedSignature = Array.from(th.querySelectorAll('[data-msg-id]'))
    .map((el) => el.dataset.msgId)
    .join(',');

  function scrollToBottom() {
    th.scrollTop = th.scrollHeight;
  }

  scrollToBottom();

  function renderPeers(peers) {
    if (!pl || !Array.isArray(peers)) return;
    pl.innerHTML = peers
      .map(
        (p) =>
          `<li><button type="button" data-p="${p.user_id}"${String(p.user_id) === String(curPeerId) ? ' aria-current="true"' : ''}><span class="av" aria-hidden="true">${esc(p.initials)}</span><span><b>${esc(p.name)}</b><small>${esc(p.preview)}</small></span></button></li>`
      )
      .join('');
  }

  function renderThread(messages, forceScroll) {
    const sig = messages.map((m) => m.id).join(',');
    if (sig === lastRenderedSignature && !forceScroll) return;
    const wasNearBottom = th.scrollHeight - th.scrollTop - th.clientHeight < 60;
    lastRenderedSignature = sig;
    th.innerHTML = messages.length
      ? messages
          .map(
            (m) =>
              `<div class="m${m.me ? ' me' : ''}" data-msg-id="${m.id}">${esc(m.body)}</div>`
          )
          .join('')
      : '<p class="mu">Start the conversation. Say who you are and what you’d like to ask.</p>';
    if (forceScroll || wasNearBottom) {
      scrollToBottom();
    }
  }

  async function refresh(forceScroll = false) {
    if (!curPeerId) return;
    try {
      const res = await fetch(`${pollUrl}?to=${encodeURIComponent(curPeerId)}`, {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      });
      if (!res.ok) return;
      const data = await res.json();
      if (data.active_peer_id) {
        curPeerId = String(data.active_peer_id);
        if (toIdInput) toIdInput.value = curPeerId;
        if (toLabel && data.active_peer_name) {
          toLabel.textContent = `Message to ${data.active_peer_name}`;
        }
      }
      renderPeers(data.peers || []);
      renderThread(data.messages || [], forceScroll);
    } catch (e) {}
  }

  if (pl) {
    pl.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-p]');
      if (!btn) return;
      curPeerId = btn.dataset.p;
      if (toIdInput) toIdInput.value = curPeerId;
      lastRenderedSignature = '';
      try {
        history.replaceState(null, '', `?to=${encodeURIComponent(curPeerId)}`);
      } catch (err) {}
      refresh(true);
    });
  }

  if (cm) {
    cm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = mi.value.trim();
      if (!text || !curPeerId) return;
      const res = await postForm('/api/messages/send/', {
        to: curPeerId,
        body: text,
      });
      if (res.ok) {
        mi.value = '';
        await refresh(true);
      }
    });
  }

  setInterval(() => {
    if (document.visibilityState === 'visible') {
      refresh(false);
    }
  }, 3000);
});
