document.documentElement.classList.add('js');

document.addEventListener('DOMContentLoaded', () => {
  const { $, prm, esc, readJsonScript } = window.Homi;
  const itemsData = readJsonScript('places-data', []);
  const CATS = {
    pg: ['H', 'Hostels & PGs'],
    food: ['M', 'Food & messes'],
    places: ['G', 'Restorative spaces'],
    transit: ['T', 'Transit'],
    medical: ['+', '24/7 medical'],
  };

  let map;
  let layer;
  let cat = 'all';
  let sel = null;
  const markers = {};

  const visible = () => {
    const q = $('#q').value.trim().toLowerCase();
    return itemsData.filter(
      (i) =>
        (cat === 'all' || i.category === cat) &&
        (!q ||
          `${i.title} ${i.desc} ${i.neighborhood} ${i.tip} ${CATS[i.category][1]}`
            .toLowerCase()
            .includes(q))
    );
  };

  const mapsUrl = (lat, lng) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${lat},${lng}`)}`;

  const row = (i) => {
    const o = i.id === sel;
    return `<li class="item${o ? ' on' : ''}"><button class="row" type="button" data-id="${i.id}" aria-expanded="${o}" aria-controls="d${i.id}"><span class="ix" aria-hidden="true">${CATS[i.category][0]}</span><span class="rt"><b>${esc(i.title)}</b><small>${esc(i.neighborhood)}</small></span><span class="rp">${esc(i.tariff)}</span></button><div class="rd" id="d${i.id}"${o ? '' : ' hidden'}><p>${esc(i.desc)}</p><p class="tx"><b>Senior insider tip</b>${esc(i.tip)}</p><p class="ct"><span>${esc(CATS[i.category][1])} · ${esc(i.contact)} · ${esc(i.tariff)}</span><span class="acts"><button class="btn sm" type="button" data-map="${i.id}">Show on map</button><a class="btn sm" href="${mapsUrl(i.lat, i.lng)}" target="_blank" rel="noopener noreferrer">Directions</a></span></p></div></li>`;
  };

  function syncUrl() {
    try {
      const p = new URLSearchParams();
      if (cat !== 'all') p.set('c', cat);
      if ($('#q').value.trim()) p.set('q', $('#q').value.trim());
      if (sel) p.set('place', String(sel));
      history.replaceState(null, '', (p.toString() ? `?${p}` : location.pathname) + location.hash);
    } catch (e) {}
  }

  function mark() {
    Object.entries(markers).forEach(([k, m]) => {
      const el = m.getElement();
      if (el) el.classList.toggle('sel', +k === sel);
    });
  }

  function render() {
    const v = visible();
    $('#count').textContent =
      v.length +
      (v.length === 1 ? ' place' : ' places') +
      (cat !== 'all' || $('#q').value ? ' match your filters' : '');
    if (sel && !v.some((i) => i.id === sel)) sel = null;
    $('#list').innerHTML = v.length
      ? v.map(row).join('')
      : '<li class="empty"><h3>No places match your filters</h3><p>Try a broader search or reset the filters.</p><button class="btn" type="button" id="clr">Clear all filters</button></li>';
    document.querySelectorAll('.chip').forEach((c) => {
      c.setAttribute('aria-pressed', String(c.dataset.c === cat));
    });
    if (map) {
      layer.clearLayers();
      v.forEach((i) => layer.addLayer(markers[i.id]));
      if (v.length && !sel) {
        map.fitBounds(
          L.latLngBounds(v.map((i) => [i.lat, i.lng])).pad(0.35),
          { maxZoom: 16, animate: !prm }
        );
      }
      if (sel) mark();
    }
    syncUrl();
  }

  function pick(id, o = {}) {
    const i = itemsData.find((x) => x.id === id);
    if (!i) return;
    sel = id;
    document.querySelectorAll('.row').forEach((b) => {
      const on = +b.dataset.id === id;
      b.setAttribute('aria-expanded', String(on));
      b.closest('.item').classList.toggle('on', on);
      $(`#d${b.dataset.id}`).hidden = !on;
    });
    syncUrl();
    if (!map) return;
    mark();
    if (o.fly !== false) {
      map.once('moveend', () => markers[id].openPopup());
      map.flyTo([i.lat, i.lng], 17, { animate: !prm, duration: 1 });
    }
    if (o.view) {
      const r = $('#map').getBoundingClientRect();
      if (r.top < 64 || r.bottom > window.innerHeight) {
        $('#map').scrollIntoView({ behavior: prm ? 'auto' : 'smooth', block: 'center' });
      }
    }
  }

  const p = new URLSearchParams(location.search);
  if (CATS[p.get('c')]) cat = p.get('c');
  $('#q').value = p.get('q') || '';
  const initialPlaceId = p.get('place') ? +p.get('place') : null;
  if (initialPlaceId && itemsData.some((x) => x.id === initialPlaceId)) {
    sel = initialPlaceId;
  }
  $('#chips').innerHTML = [['all', 'All']]
    .concat(Object.entries(CATS).map(([k, v]) => [k, v[1]]))
    .map(([k, l]) => `<button class="chip" type="button" data-c="${k}" aria-pressed="false">${l}</button>`)
    .join('');
  $('#key').innerHTML = Object.values(CATS)
    .map((v) => `<span><b>${v[0]}</b>${v[1]}</span>`)
    .join('');

  if (window.L) {
    $('#map').innerHTML = '';
    map = L.map('map', { scrollWheelZoom: false }).setView([13.0072, 76.0963], 15);
    layer = L.layerGroup().addTo(map);
    map.on('focus', () => map.scrollWheelZoom.enable()).on('blur', () => map.scrollWheelZoom.disable());
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '© OpenStreetMap contributors',
    }).addTo(map);
    L.marker([13.0072, 76.0963], {
      icon: L.divIcon({
        className: '',
        html: '<span class="pin campus">MCE Hassan</span>',
        iconSize: [110, 32],
        iconAnchor: [55, 16],
      }),
      zIndexOffset: -100,
    })
      .addTo(map)
      .bindPopup(`<div class="pop"><b>Malnad College of Engineering</b><span>Central anchor for student orientation.</span><a href="${mapsUrl(13.0072, 76.0963)}" target="_blank" rel="noopener noreferrer">Open in Google Maps</a></div>`);

    itemsData.forEach((i) => {
      markers[i.id] = L.marker([i.lat, i.lng], {
        title: i.title,
        icon: L.divIcon({
          className: '',
          html: `<span class="pin">${CATS[i.category][0]}</span>`,
          iconSize: [32, 32],
          iconAnchor: [16, 16],
        }),
      })
        .bindPopup(
          `<div class="pop"><b>${esc(i.title)}</b><span>${esc(i.neighborhood)}</span><span>Tariff: ${esc(i.tariff)}</span><em>Senior tip: ${esc(i.tip)}</em><a href="${mapsUrl(i.lat, i.lng)}" target="_blank" rel="noopener noreferrer">Open in Google Maps</a></div>`
        )
        .on('click', () => {
          pick(i.id, { fly: false });
          const onEl = $('.item.on');
          if (onEl) onEl.scrollIntoView({ block: 'nearest', behavior: prm ? 'auto' : 'smooth' });
        });
    });
  } else {
    $('#map').innerHTML = '<p class="nomap">The map needs an internet connection. The directory still works.</p>';
  }

  render();
  if (sel && map) {
    pick(sel, { fly: true });
  }
  $('#q').addEventListener('input', render);
  $('#chips').addEventListener('click', (e) => {
    const c = e.target.closest('.chip');
    if (c) {
      cat = c.dataset.c;
      render();
    }
  });
  $('#list').addEventListener('click', (e) => {
    if (e.target.closest('#clr')) {
      cat = 'all';
      $('#q').value = '';
      return render();
    }
    const m = e.target.closest('[data-map]');
    if (m) return pick(+m.dataset.map, { view: true });
    const r = e.target.closest('.row');
    if (r) pick(+r.dataset.id, { view: true });
  });

  const mb = $('#mb');
  const ml = $('#ml');
  const tog = (o) => {
    ml.classList.toggle('open', o);
    mb.setAttribute('aria-expanded', String(o));
    mb.textContent = o ? 'Close' : 'Menu';
  };
  mb.onclick = () => tog(!ml.classList.contains('open'));
  ml.onclick = (e) => {
    if (e.target.closest('a')) tog(false);
  };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && ml.classList.contains('open')) {
      tog(false);
      mb.focus();
    }
  });

  const hp = $('#hp');
  if (hp) {
    hp.onclick = () => {
      const on = hp.getAttribute('aria-pressed') !== 'true';
      const n = on ? 19 : 18;
      hp.setAttribute('aria-pressed', String(on));
      $('#hc').textContent = String(n);
      $('#hl').textContent = `${n} freshers found this helpful`;
    };
  }

  const u = $('#usn');
  const ue = $('#ue');
  const jf = $('#jf');
  if (jf && u && ue) {
    const loginUrl = jf.dataset.loginUrl || '/login/';
    u.addEventListener('input', () => {
      u.value = u.value.toUpperCase();
      u.removeAttribute('aria-invalid');
      ue.textContent = '';
      $('#fs').textContent = '';
    });
    jf.addEventListener('submit', (e) => {
      e.preventDefault();
      const v = u.value.trim().toUpperCase();
      if (!/^4MC\d{2}[A-Z]{2}\d{3}$/.test(v)) {
        u.setAttribute('aria-invalid', 'true');
        ue.textContent = v
          ? 'That doesn’t look like an MCE USN. Try the format 4MC24CS089.'
          : 'Enter your USN to continue.';
        u.focus();
        return;
      }
      location.href = `${loginUrl}?usn=${encodeURIComponent(v)}&mode=signup`;
    });
  }

  const io = new IntersectionObserver(
    (es) =>
      es.forEach((e) => {
        if (e.isIntersecting) {
          e.target.classList.add('in');
          io.unobserve(e.target);
        }
      }),
    { threshold: 0.08 }
  );
  document.querySelectorAll('.rv').forEach((el) => io.observe(el));
});
