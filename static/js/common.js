const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const prm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[c]));
}

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return decodeURIComponent(parts.pop().split(';').shift());
  return '';
}

function csrfToken() {
  const meta = $('meta[name="csrf-token"]');
  return getCookie('csrftoken') || (meta ? meta.getAttribute('content') : '');
}

async function postForm(url, data) {
  const body = data instanceof FormData ? data : new URLSearchParams(data);
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'X-CSRFToken': csrfToken(),
      'X-Requested-With': 'XMLHttpRequest',
      Accept: 'application/json',
    },
    body,
    credentials: 'same-origin',
  });
  let json = {};
  try {
    json = await res.json();
  } catch (e) {
    json = {};
  }
  return { ok: res.ok, status: res.status, data: json };
}

function readJsonScript(id, fallback) {
  const el = document.getElementById(id);
  if (!el) return fallback;
  try {
    return JSON.parse(el.textContent);
  } catch (e) {
    return fallback;
  }
}

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  });
}

window.Homi = { $, $$, prm, esc, csrfToken, postForm, readJsonScript };
