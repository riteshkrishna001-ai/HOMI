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

  const tickText = itemsData.map((i) => `${esc(i.title)} · ${esc(i.tariff)}`).join('   /   ') + '   /   ';
  const tickEl = $('#tick');
  if (tickEl) {
    tickEl.innerHTML = `<span>${tickText}</span><span aria-hidden="true">${tickText}</span>`;
  }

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

  const mapsUrl = (i) =>
    i.maps_url ||
    `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${i.lat},${i.lng}`)}`;

  const row = (i) => {
    const o = i.id === sel;
    return `<li class="item${o ? ' on' : ''}"><button class="row" type="button" data-id="${i.id}" aria-expanded="${o}" aria-controls="d${i.id}"><span class="ix" aria-hidden="true">${CATS[i.category][0]}</span><span class="rt"><b>${esc(i.title)}</b><small>${esc(i.neighborhood)}</small></span><span class="rp">${esc(i.tariff)}</span></button><div class="rd" id="d${i.id}"${o ? '' : ' hidden'}><p>${esc(i.desc)}</p><p class="tx"><b>Senior insider tip</b>${esc(i.tip)}</p><p class="ct"><span>${esc(CATS[i.category][1])} · ${esc(i.contact)} · ${esc(i.tariff)}</span><span class="acts"><button class="btn sm" type="button" data-map="${i.id}">Show on map</button><a class="btn sm" href="${mapsUrl(i)}" target="_blank" rel="noopener noreferrer">Directions</a></span></p></div></li>`;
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

  function render(opts = {}) {
    const v = visible();
    $('#count').textContent =
      v.length +
      (v.length === 1 ? ' card' : ' cards') +
      (cat !== 'all' || $('#q').value ? ' match your filters' : ' pinned');
    if (sel && !v.some((i) => i.id === sel)) sel = null;
    $('#list').innerHTML = v.length
      ? v.map(row).join('')
      : '<li class="empty"><h3 class="d">Nothing pinned here</h3><p>Try a broader search or reset the filters.</p><button class="btn" type="button" id="clr">Clear all filters</button></li>';
    document.querySelectorAll('.chip').forEach((c) => {
      c.setAttribute('aria-pressed', String(c.dataset.c === cat));
    });
    if (map) {
      map.invalidateSize();
      layer.clearLayers();
      v.forEach((i) => layer.addLayer(markers[i.id]));
      if (v.length && !opts.skipFit) {
        map.fitBounds(
          L.latLngBounds(v.map((i) => [i.lat, i.lng])).pad(0.12),
          { maxZoom: 17, animate: !prm }
        );
      }
      if (sel) mark();
    }
    syncUrl();
  }

  function pick(id, o = {}) {
    sel = id;
    const i = itemsData.find((x) => x.id === id);
    if (!i) return;
    document.querySelectorAll('.row').forEach((b) => {
      const on = +b.dataset.id === id;
      b.setAttribute('aria-expanded', String(on));
      b.closest('.item').classList.toggle('on', on);
      document.getElementById(`d${b.dataset.id}`).hidden = !on;
    });
    syncUrl();
    if (!map) return;
    mark();
    if (o.fly !== false) {
      const targetZoom = 17;
      const alreadyThere =
        map.getZoom() === targetZoom && map.getCenter().distanceTo([i.lat, i.lng]) < 5;
      if (alreadyThere) {
        markers[id].openPopup();
      } else {
        map.once('moveend', () => markers[id].openPopup());
        map.flyTo([i.lat, i.lng], targetZoom, { animate: !prm, duration: 1 });
      }
    }
    if (o.view) {
      const r = $('#map').getBoundingClientRect();
      if (r.top < 72 || r.bottom > window.innerHeight) {
        $('#map').scrollIntoView({ behavior: prm ? 'auto' : 'smooth', block: 'center' });
      }
    }
  }

  window.locateOnMap = (lat, lng, title) => {
    const i = itemsData.find((x) => x.title === title);
    if (i) pick(i.id, { view: true });
  };

  const p = new URLSearchParams(location.search);
  if (CATS[p.get('c')]) cat = p.get('c');
  $('#q').value = p.get('q') || '';
  const targetPlace = +p.get('place') || null;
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
    const isLocalFile = location.protocol === 'file:' || !location.origin || location.origin === 'null';
    const primaryTileUrl = isLocalFile
      ? 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png'
      : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
    const tileLayer = L.tileLayer(primaryTileUrl, {
      maxZoom: 19,
      attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors',
    }).addTo(map);
    tileLayer.on('tileerror', (error) => {
      if (error && error.tile && !error.tile.dataset.fallback) {
        error.tile.dataset.fallback = '1';
        const coords = error.coords;
        if (coords) {
          error.tile.src = `https://a.basemaps.cartocdn.com/rastertiles/voyager/${coords.z}/${coords.x}/${coords.y}.png`;
        }
      }
    });
    L.marker([13.0072, 76.0963], {
      icon: L.divIcon({
        className: '',
        html: '<span class="pin campus">MCE Hassan</span>',
        iconSize: [120, 36],
        iconAnchor: [60, 18],
      }),
      zIndexOffset: -100,
    })
      .addTo(map)
      .bindPopup('<div class="pop"><b>Malnad College of Engineering</b><span>Central anchor for student orientation.</span><a href="https://www.google.com/maps/search/?api=1&query=13.0072%2C76.0963" target="_blank" rel="noopener noreferrer">Open in Google Maps</a></div>');

    itemsData.forEach((i) => {
      markers[i.id] = L.marker([i.lat, i.lng], {
        title: i.title,
        icon: L.divIcon({
          className: '',
          html: `<span class="pin">${CATS[i.category][0]}</span>`,
          iconSize: [36, 36],
          iconAnchor: [18, 18],
        }),
      })
        .bindPopup(
          `<div class="pop"><b>${esc(i.title)}</b><span>${esc(i.neighborhood)}</span><span>Tariff: ${esc(i.tariff)}</span><em>Senior tip: ${esc(i.tip)}</em><a href="${mapsUrl(i)}" target="_blank" rel="noopener noreferrer">Directions on Google Maps</a></div>`
        )
        .on('click', () => {
          pick(i.id, { fly: false });
          const onEl = document.querySelector('.item.on');
          if (onEl) onEl.scrollIntoView({ block: 'nearest', behavior: prm ? 'auto' : 'smooth' });
        });
    });
  } else {
    $('#map').innerHTML = '<p class="nomap">The map needs an internet connection. The cards still work.</p>';
  }

  const hasInitialTarget = Boolean(targetPlace && visible().some((i) => i.id === targetPlace));
  render({ skipFit: hasInitialTarget });
  if (hasInitialTarget) {
    const wallEl = document.getElementById('wall');
    if (wallEl) wallEl.classList.add('in');
    document.querySelectorAll('#wall .rv').forEach((el) => el.classList.add('in'));
    pick(targetPlace, { view: true });
    const onEl = document.querySelector('.item.on');
    if (onEl) onEl.scrollIntoView({ block: 'nearest', behavior: prm ? 'auto' : 'smooth' });
  }
  $('#q').addEventListener('input', () => render());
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
