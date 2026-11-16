document.addEventListener('DOMContentLoaded', () => {
  const { $, $$, prm, esc, postForm, readJsonScript } = window.Homi;
  const itemsData = readJsonScript('places-data', []);
  const savedSet = new Set(readJsonScript('saved-ids-data', []));
  const saveTemplate = $('#list').dataset.saveUrlTemplate || '/api/places/999999/save/';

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
  const mk = {};

  const vis = () => {
    const q = $('#q').value.trim().toLowerCase();
    return itemsData.filter(
      (i) =>
        (cat === 'all' || (cat === 'saved' ? savedSet.has(i.id) : i.category === cat)) &&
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
    const sv = savedSet.has(i.id);
    return `<li class="item${o ? ' on' : ''}"><button class="row" type="button" data-id="${i.id}" aria-expanded="${o}" aria-controls="d${i.id}"><span class="ix" aria-hidden="true">${CATS[i.category][0]}</span><span class="rt"><b>${esc(i.title)}</b><small>${esc(i.neighborhood)} · ${esc(i.tariff)}</small></span></button><div class="rd" id="d${i.id}"${o ? '' : ' hidden'}><p>${esc(i.desc)}</p><p class="tx"><b>Senior insider tip</b>${esc(i.tip)}</p><p class="ct"><span>${esc(CATS[i.category][1])} · ${esc(i.contact)}</span><span class="acts"><button class="btn sm" type="button" data-save="${i.id}" aria-pressed="${sv}">${sv ? 'Saved' : 'Save place'}</button><button class="btn sm" type="button" data-map="${i.id}">Show on map</button><a class="btn sm" href="${mapsUrl(i)}" target="_blank" rel="noopener noreferrer">Directions</a></span></p></div></li>`;
  };

  function syncUrl() {
    try {
      const p = new URLSearchParams();
      if (cat !== 'all') p.set('c', cat);
      if ($('#q').value.trim()) p.set('q', $('#q').value.trim());
      if (sel) p.set('place', String(sel));
      history.replaceState(null, '', p.toString() ? `?${p}` : location.pathname);
    } catch (e) {}
  }

  function mark() {
    Object.entries(mk).forEach(([k, m]) => {
      const el = m.getElement();
      if (el) el.classList.toggle('sel', +k === sel);
    });
  }

  function render(opts = {}) {
    const v = vis();
    $('#count').textContent = v.length + (v.length === 1 ? ' place' : ' places');
    if (sel && !v.some((i) => i.id === sel)) sel = null;
    $('#list').innerHTML = v.length
      ? v.map(row).join('')
      : '<li class="empty"><h2>No places match</h2><p>Try a broader search or reset the filters.</p><button class="btn" type="button" id="clr">Clear all filters</button></li>';
    $$('.chip').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.c === cat)));
    if (map) {
      map.invalidateSize();
      layer.clearLayers();
      v.forEach((i) => layer.addLayer(mk[i.id]));
      if (v.length && !opts.skipFit) {
        map.fitBounds(
          L.latLngBounds(v.map((i) => [i.lat, i.lng])).pad(0.12),
          { maxZoom: 17, animate: !prm }
        );
      }
      mark();
    }
    syncUrl();
  }

  function pick(id, view) {
    sel = id;
    const i = itemsData.find((x) => x.id === id);
    if (!i) return;
    $$('.row').forEach((b) => {
      const on = +b.dataset.id === id;
      b.setAttribute('aria-expanded', String(on));
      b.closest('.item').classList.toggle('on', on);
      $(`#d${b.dataset.id}`).hidden = !on;
    });
    syncUrl();
    if (!map) return;
    mark();
    const targetZoom = 17;
    const alreadyThere =
      map.getZoom() === targetZoom && map.getCenter().distanceTo([i.lat, i.lng]) < 5;
    if (alreadyThere) {
      if (mk[id]) mk[id].openPopup();
    } else {
      map.once('moveend', () => mk[id] && mk[id].openPopup());
      map.flyTo([i.lat, i.lng], targetZoom, { animate: !prm, duration: 1 });
    }
    if (view) {
      const r = $('#map').getBoundingClientRect();
      if (r.top < 0 || r.bottom > window.innerHeight) {
        $('#map').scrollIntoView({ behavior: prm ? 'auto' : 'smooth', block: 'center' });
      }
    }
  }

  const p = new URLSearchParams(location.search);
  if (CATS[p.get('c')] || p.get('c') === 'saved') cat = p.get('c');
  $('#q').value = p.get('q') || '';
  const targetPlace = +p.get('place') || null;
  $('#chips').innerHTML = [['all', 'All'], ['saved', 'Saved']]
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
        iconSize: [110, 34],
        iconAnchor: [55, 17],
      }),
      zIndexOffset: -100,
    })
      .addTo(map)
      .bindPopup('<div class="pop"><b>Malnad College of Engineering</b><span>Central anchor for student orientation.</span><a href="https://www.google.com/maps/search/?api=1&query=13.0072%2C76.0963" target="_blank" rel="noopener noreferrer">Open in Google Maps</a></div>');

    itemsData.forEach((i) => {
      mk[i.id] = L.marker([i.lat, i.lng], {
        title: i.title,
        icon: L.divIcon({
          className: '',
          html: `<span class="pin">${CATS[i.category][0]}</span>`,
          iconSize: [34, 34],
          iconAnchor: [17, 17],
        }),
      })
        .bindPopup(
          `<div class="pop"><b>${esc(i.title)}</b><span>${esc(i.neighborhood)}</span><span>Tariff: ${esc(i.tariff)}</span><em>Senior tip: ${esc(i.tip)}</em><a href="${mapsUrl(i)}" target="_blank" rel="noopener noreferrer">Directions on Google Maps</a></div>`
        )
        .on('click', () => {
          sel = i.id;
          $$('.row').forEach((b) => {
            const on = +b.dataset.id === i.id;
            b.setAttribute('aria-expanded', String(on));
            b.closest('.item').classList.toggle('on', on);
            $(`#d${b.dataset.id}`).hidden = !on;
          });
          syncUrl();
          mark();
          const onEl = $('.item.on');
          if (onEl) onEl.scrollIntoView({ block: 'nearest', behavior: prm ? 'auto' : 'smooth' });
        });
    });
  } else {
    $('#map').innerHTML = '<p class="nomap">The map needs an internet connection. The list still works.</p>';
  }

  const hasInitialTarget = Boolean(targetPlace && vis().some((i) => i.id === targetPlace));
  render({ skipFit: hasInitialTarget });
  if (hasInitialTarget) {
    pick(targetPlace, false);
    const onEl = $('.item.on');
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

  $('#list').addEventListener('click', async (e) => {
    if (e.target.closest('#clr')) {
      cat = 'all';
      $('#q').value = '';
      return render();
    }
    const sv = e.target.closest('[data-save]');
    if (sv) {
      const placeId = +sv.dataset.save;
      sv.disabled = true;
      const url = saveTemplate.replace('999999', String(placeId));
      const res = await postForm(url, {});
      sv.disabled = false;
      if (res.ok) {
        if (res.data.saved) savedSet.add(placeId);
        else savedSet.delete(placeId);
        sv.setAttribute('aria-pressed', String(res.data.saved));
        sv.textContent = res.data.saved ? 'Saved' : 'Save place';
        if (cat === 'saved') render();
      }
      return;
    }
    const m = e.target.closest('[data-map]');
    if (m) return pick(+m.dataset.map, true);
    const r = e.target.closest('.row');
    if (r) pick(+r.dataset.id, true);
  });
});
