const $ = sel => document.querySelector(sel);
const api = (url, opts = {}) => fetch(url, opts).then(r => r.json());

// ⏱️ Debounce: вызывает функцию только после остановки печати
function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

async function loadRooms() {
    const rooms = await api('/api/rooms');
    const sel = $('#room-select');
    sel.innerHTML = '<option value="">Выберите помещение</option>';
    rooms.forEach(r => sel.add(new Option(r.name, r.id)));
}

async function loadLocations(roomId) {
    const locSel = $('#location-select');
    locSel.innerHTML = '<option value="">📦 Без конкретного места</option>';
    if (!roomId) return;
    const locs = await api(`/api/locations?room_id=${roomId}`);
    locs.forEach(l => locSel.add(new Option(`${l.name} (${l.location_type || 'тип не указан'})`, l.id)));
    $('#new-loc-room-id').value = roomId;
}

// Слушатели вешаем ОДИН раз при загрузке
$('#room-select').addEventListener('change', e => loadLocations(e.target.value));

$('#add-room-form').addEventListener('submit', async e => {
    e.preventDefault();
    const res = await api('/api/rooms', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: $('#new-room-name').value.trim() })
    });
    if (res.error) return alert(res.error);
    $('#new-room-name').value = '';
    await loadRooms();
    // Автовыбор нового помещения
    $('#room-select').value = res.id;
    loadLocations(res.id);
});

$('#add-location-form').addEventListener('submit', async e => {
    e.preventDefault();
    const room_id = $('#new-loc-room-id').value;
    if (!room_id) return alert('Сначала выберите помещение');
    const res = await api('/api/locations', {
        method: 'POST', 
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ room_id, name: $('#new-loc-name').value, type: $('#new-loc-type').value })
    });
    if (res.error) return alert(res.error);
    $('#new-loc-name').value = ''; 
    $('#new-loc-type').value = '';
    loadLocations(room_id); // обновить список мест
});

$('#add-form').addEventListener('submit', async e => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('location_id', $('#location-select').value || ''); // пустая  строка → сервер превратит в NULL
    fd.append('room_id', $('#room-select').value || '');  // ← добавь эту строку
    fd.append('name', $('#item-name').value);
    fd.append('quantity', $('#item-qty').value || 1);
    fd.append('status', $('#item-status').value);
    fd.append('comment', $('#item-comment').value);
    const file = $('#item-photo').files[0];
    if (file) fd.append('photo', file);

    const res = await api('/api/items', { method: 'POST', body: fd });
    if (res.error) return alert(res.error);
    e.target.reset(); 
    loadItems();
});

async function loadItems(search = '') {
    const items = await api(`/api/items?search=${encodeURIComponent(search)}`);
    const list = $('#items-list');
    list.innerHTML = items.length ? '' : '<p style="color:#6b7280">Ничего не найдено</p>';
    
    items.forEach(i => {
        // 👇 ВОТ ЭТА ПЕРЕМЕННАЯ 👇
        const thumb = i.photo_path 
            ? `<img src="/${i.photo_path}" alt="фото" class="item-thumb" onclick="openLightbox('/${i.photo_path}', '${i.name.replace(/'/g, "\\'")}')">`
            : '<div style="width:60px;height:60px;background:#f3f4f6;border-radius:6px;display:flex;align-items:center;justify-content:center;color:#9ca3af;font-size:1.5rem">📦</div>';
            
        list.innerHTML += `
        <div class="item-card">
            ${thumb}
            <div class="item-info">
                <h3>${i.name} <span style="font-weight:normal;color:#6b7280">×${i.quantity}</span></h3>
                <div class="meta">📍 ${i.room_name} → ${i.location_name}</div>
                <span class="status ${i.status.replace(' ', '_')}">${i.status}</span>
                ${i.comment ? `<div class="meta" style="margin-top:0.3rem">💬 ${i.comment}</div>` : ''}
            </div>
            <button class="del-btn" onclick="deleteItem(${i.id})">🗑️</button>
        </div>`;
    });
}
async function deleteItem(id) {
    if (!confirm('Удалить вещь?')) return;
    await api(`/api/items/${id}`, { method: 'DELETE' });
    loadItems($('#search').value);
}

$('#search').addEventListener('input', debounce(e => loadItems(e.target.value), 
300));

// Запуск при старте
loadRooms(); 
loadItems();

// 🖼️ Lightbox функции
function openLightbox(src, caption = '') {
    const lb = $('#lightbox');
    const img = $('#lightbox-img');
    const cap = $('#lightbox-caption');
    img.src = src;
    cap.textContent = caption;
    lb.classList.add('active');
    document.body.style.overflow = 'hidden'; // блокируем прокрутку фона
}

function closeLightbox(e) {
    // Закрываем при клике на фон или крестик, но не при клике на само изображение
    if (e.target.id === 'lightbox' || e.target.className === 'lightbox-close') {
        const lb = $('#lightbox');
        lb.classList.remove('active');
        $('#lightbox-img').src = ''; // очищаем источник
        document.body.style.overflow = '';
    }
}

// Закрытие по клавише ESC
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('#lightbox').classList.contains('active')) {
        closeLightbox({ target: { id: 'lightbox' } });
    }
});

