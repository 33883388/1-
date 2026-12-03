const API = '/api';
const state = { token: localStorage.getItem('obyavo_token') || '', user: null, categories: [], filters: { q:'', category_id:'', location:'', min_price:'', max_price:'', sort:'newest', page:1 }, profileTab:'ads', adminTab:'ads' };
const view = document.getElementById('view');
const money = n => new Intl.NumberFormat('ru-RU').format(n) + ' ₽';
const dateLabel = value => new Intl.DateTimeFormat('ru-RU',{day:'numeric',month:'short'}).format(new Date(value));
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const iconFor = slug => ({electronics:'📱','home-garden':'🪴',transport:'🚲',clothing:'🧥','hobby-sport':'🏋️',services:'🛠️'}[slug] || '✨');
const coverClass = slug => ({electronics:'cover-electronics','home-garden':'cover-home',transport:'cover-transport',clothing:'cover-clothing','hobby-sport':'cover-hobby',services:'cover-services'}[slug] || '');
const statusLabel = status => ({active:'Активно',sold:'Продано',archived:'В архиве',blocked:'Скрыто'}[status] || status);
function toast(message){const el=document.getElementById('toast');el.textContent=message;el.classList.add('show');clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.classList.remove('show'),2600)}
async function api(path, options={}){
  const headers={...(options.body?{'Content-Type':'application/json'}:{}),...(state.token?{Authorization:`Bearer ${state.token}`}:{ }),...(options.headers||{})};
  const response=await fetch(API+path,{...options,headers});
  if(response.status===204)return null;
  const data=await response.json().catch(()=>({detail:'Не удалось прочитать ответ сервера'}));
  if(!response.ok){const message=Array.isArray(data.detail)?data.detail.map(x=>x.msg).join('; '):data.detail||'Ошибка запроса';throw new Error(message)}
  return data;
}
async function loadUser(){if(!state.token){state.user=null;return}try{state.user=await api('/auth/me')}catch{state.token='';state.user=null;localStorage.removeItem('obyavo_token')}}
function currentRoute(){const raw=location.hash.slice(1)||'home';const [path,query]=raw.split('?');return {path:path||'home',query:new URLSearchParams(query||'')}}
function navigate(path){location.hash=path}
function header(){const actions=document.getElementById('header-actions');actions.innerHTML=state.user?`
  <a class="nav-link" href="#profile">Мои объявления</a>
  ${state.user.role==='admin'?'<a class="nav-link" href="#admin">Админ-панель</a>':''}
  <button class="btn" data-action="logout">Выйти</button>
  <a class="user-chip" href="#profile"><span class="avatar">${esc((state.user.display_name||'П').slice(0,1).toUpperCase())}</span><span>${esc(state.user.display_name)}</span></a>
  <a class="btn-primary" href="#create">＋ Разместить</a>`:`
  <a class="nav-link" href="#login">Войти</a><a class="btn" href="#register">Регистрация</a><a class="btn-primary" href="#login">＋ Разместить</a>`;
  const q=document.getElementById('global-query');q.value=state.filters.q||'';
}
function adCard(ad){const slug=ad.category?.slug||'';return `<article class="ad-card" data-action="open-ad" data-id="${ad.id}">
  <div class="ad-cover ${coverClass(slug)}"><span class="emoji">${iconFor(slug)}</span><button class="favorite-btn ${ad.is_favorite?'active':''}" data-action="favorite" data-id="${ad.id}" aria-label="Добавить в избранное">${ad.is_favorite?'♥':'♡'}</button></div>
  <div class="ad-card-body"><div class="ad-price">${money(ad.price)}</div><div class="ad-title">${esc(ad.title)}</div><div class="ad-meta"><span>${esc(ad.location)}</span><span class="ad-category">${esc(ad.category?.name||'Объявление')}</span></div></div>
</article>`}
function emptyState(title='Ничего не найдено',text='Попробуйте изменить параметры поиска.'){return `<div class="empty-state"><div class="empty-icon">⌕</div><h3>${esc(title)}</h3><div>${esc(text)}</div></div>`}
async function renderHome(){
  view.innerHTML='<div class="loading-state">Загружаем объявления…</div>';
  const params=new URLSearchParams();Object.entries(state.filters).forEach(([k,v])=>{if(v!==''&&v!==null)params.set(k,v)});
  try{
    const [cats,result]=await Promise.all([api('/categories'),api('/ads?'+params.toString())]);state.categories=cats;
    const categoryTiles=cats.map(c=>`<button class="category-tile ${String(state.filters.category_id)===String(c.id)?'active':''}" data-action="category" data-id="${c.id}"><span class="category-icon">${iconFor(c.slug)}</span><span><span class="category-name">${esc(c.name)}</span><span class="category-count">${esc(c.description||'Смотреть')}</span></span></button>`).join('');
    view.innerHTML=`<section class="hero"><div class="hero-copy"><div class="eyebrow">Покупать. Продавать. Находить.</div><h1>Хорошие вещи<br>находят новых людей</h1><p>Тысячи частных объявлений в одном месте. Просто найдите то, что давно искали.</p><div class="hero-actions"><a class="btn-primary" href="#create">＋ Подать объявление</a><a class="btn" href="#home">Смотреть предложения ↓</a></div></div><div class="hero-art"><div class="art-card small">🪴</div><div class="art-card main">📷</div><div class="art-bubble">✦ У хороших вещей — новая жизнь</div></div></section>
    <div class="section-head"><div><h2>Выберите категорию</h2><p>Начните с того, что вам интересно</p></div></div><div class="category-list">${categoryTiles}</div>
    <div class="section-head"><div><h2>Свежие объявления</h2><p>Возможно, здесь уже есть то, что вы ищете</p></div><a class="nav-link" href="#home">Все предложения →</a></div>
    <div class="listing-layout"><aside class="filter-panel"><h3>Фильтры</h3><form id="filters-form">
      <div class="field"><label for="filter-query">Ключевые слова</label><input id="filter-query" name="q" value="${esc(state.filters.q)}" placeholder="Например, велосипед"></div>
      <div class="field"><label for="filter-category">Категория</label><select id="filter-category" name="category_id"><option value="">Все категории</option>${cats.map(c=>`<option value="${c.id}" ${String(state.filters.category_id)===String(c.id)?'selected':''}>${esc(c.name)}</option>`).join('')}</select></div>
      <div class="field"><label for="filter-location">Город</label><input id="filter-location" name="location" value="${esc(state.filters.location)}" placeholder="Любой город"></div>
      <div class="field"><label>Цена, ₽</label><div class="price-fields"><input type="number" min="0" name="min_price" value="${esc(state.filters.min_price)}" placeholder="От"><input type="number" min="0" name="max_price" value="${esc(state.filters.max_price)}" placeholder="До"></div></div>
      <button class="btn-primary" type="submit">Показать результаты</button><button class="btn btn-quiet" type="button" data-action="clear-filters">Сбросить фильтры</button>
    </form></aside><section><div class="results-top"><div><h2>Все объявления</h2><p>Найдено: ${result.total}</p></div><select class="sort-select" id="sort-select" aria-label="Сортировка"><option value="newest" ${state.filters.sort==='newest'?'selected':''}>Сначала новые</option><option value="price_asc" ${state.filters.sort==='price_asc'?'selected':''}>Сначала дешевле</option><option value="price_desc" ${state.filters.sort==='price_desc'?'selected':''}>Сначала дороже</option></select></div>
    ${result.items.length?`<div class="ad-grid">${result.items.map(adCard).join('')}</div>`:emptyState()}
    ${result.pages>1?`<div class="pagination">${Array.from({length:result.pages},(_,i)=>`<button class="page-btn ${state.filters.page===i+1?'active':''}" data-action="page" data-page="${i+1}">${i+1}</button>`).join('')}</div>`:''}</section></div>`;
  }catch(error){view.innerHTML=emptyState('Не удалось загрузить объявления',error.message)}
}
async function renderDetail(id){view.innerHTML='<div class="loading-state">Открываем объявление…</div>';try{const ad=await api(`/ads/${id}`);const slug=ad.category?.slug||'';const editable=state.user&&(state.user.id===ad.user.id||state.user.role==='admin');view.innerHTML=`<div class="section-head"><div><a href="#home" class="nav-link">← Все объявления</a></div></div><div class="detail-grid"><div><div class="detail-cover ${coverClass(slug)}"><span class="emoji">${iconFor(slug)}</span></div><div class="surface" style="margin-top:17px"><div class="eyebrow">Описание</div><p class="detail-description">${esc(ad.description)}</p></div></div><section class="surface detail-info"><div class="eyebrow">${esc(ad.category.name)} · ${esc(ad.location)}</div><h1>${esc(ad.title)}</h1><div class="detail-price">${money(ad.price)}</div><p class="muted">Размещено ${dateLabel(ad.created_at)}</p><div class="seller-box"><div class="seller-row"><span class="avatar">${esc(ad.user.display_name.slice(0,1).toUpperCase())}</span><div><div class="seller-name">${esc(ad.user.display_name)}</div><div class="seller-caption">Частный продавец</div></div></div><div class="notice">Свяжитесь с продавцом, чтобы договориться о встрече и осмотре.</div><a class="btn-primary" style="width:100%" href="tel:${esc(ad.contact_phone.replace(/[^+\d]/g,''))}">Позвонить: ${esc(ad.contact_phone)}</a><button class="btn" style="width:100%;margin-top:9px" data-action="favorite" data-id="${ad.id}">${ad.is_favorite?'♥ Убрать из избранного':'♡ В избранное'}</button>${editable?`<div class="inline-actions" style="margin-top:14px"><a class="btn" href="#edit/${ad.id}">Редактировать</a><button class="btn btn-danger" data-action="delete-ad" data-id="${ad.id}">Удалить</button></div>`:''}</div></section></div>`}catch(error){view.innerHTML=emptyState('Объявление недоступно',error.message)}}
async function renderAdForm(id=null){if(!state.user){navigate('login');return}view.innerHTML='<div class="loading-state">Подготавливаем форму…</div>';try{const cats=await api('/categories');let ad=null;if(id)ad=await api(`/ads/${id}`);if(id&&ad.user.id!==state.user.id&&state.user.role!=='admin')throw new Error('Недостаточно прав для редактирования');view.innerHTML=`<section class="form-shell"><div class="eyebrow">${id?'Управление публикацией':'Новая публикация'}</div><h1>${id?'Редактировать объявление':'Расскажите о том, что продаёте'}</h1><p class="form-intro">Чем подробнее описание, тем быстрее найдётся покупатель.</p><form class="surface" id="ad-form" data-id="${id||''}">
  <div class="form-grid"><div class="field span-2"><label for="ad-title">Заголовок объявления *</label><input id="ad-title" name="title" required minlength="5" maxlength="120" value="${esc(ad?.title||'')}" placeholder="Например, iPhone 13 в отличном состоянии"></div>
  <div class="field"><label for="ad-category">Категория *</label><select id="ad-category" name="category_id" required><option value="">Выберите категорию</option>${cats.map(c=>`<option value="${c.id}" ${ad?.category.id===c.id?'selected':''}>${esc(c.name)}</option>`).join('')}</select></div>
  <div class="field"><label for="ad-price">Цена, ₽ *</label><input id="ad-price" type="number" name="price" required min="0" step="1" value="${esc(ad?.price??'')}" placeholder="0"></div>
  <div class="field"><label for="ad-location">Город *</label><input id="ad-location" name="location" required minlength="2" maxlength="100" value="${esc(ad?.location||'')}" placeholder="Ваш город"></div>
  <div class="field"><label for="ad-phone">Телефон для связи *</label><input id="ad-phone" name="contact_phone" required minlength="5" maxlength="30" value="${esc(ad?.contact_phone||'')}" placeholder="+7 900 000-00-00"></div>
  <div class="field span-2"><label for="ad-description">Описание *</label><textarea id="ad-description" name="description" required minlength="20" maxlength="5000" placeholder="Опишите состояние, характеристики и условия сделки…">${esc(ad?.description||'')}</textarea></div>
  <div class="field span-2"><label for="ad-image">Ссылка на изображение (необязательно)</label><input id="ad-image" name="image_url" type="url" maxlength="500" value="${esc(ad?.image_url||'')}" placeholder="https://example.com/photo.jpg"><span class="muted" style="font-size:10px">В демонстрационной версии карточки используют иллюстрации категории.</span></div></div>
  <div class="form-actions"><a class="btn" href="#profile">Отмена</a><button class="btn-primary" type="submit">${id?'Сохранить изменения':'Опубликовать объявление'}</button></div></form></section>`}catch(error){view.innerHTML=emptyState('Не удалось открыть форму',error.message)}}
async function renderAuth(register=false){view.innerHTML=`<section class="auth-shell"><div class="surface"><div class="eyebrow">Добро пожаловать в Объяво</div><h1>${register?'Создать аккаунт':'С возвращением!'}</h1><p class="auth-caption">${register?'Зарегистрируйтесь, чтобы размещать объявления и сохранять понравившееся.':'Войдите, чтобы управлять публикациями и избранным.'}</p><form id="auth-form" data-register="${register}">${register?`<div class="field"><label for="auth-name">Ваше имя</label><input id="auth-name" name="display_name" required minlength="2" maxlength="80" placeholder="Как к вам обращаться"></div>`:''}<div class="field"><label for="auth-email">Электронная почта</label><input id="auth-email" name="email" type="email" required placeholder="name@example.com" autocomplete="email"></div><div class="field"><label for="auth-password">Пароль</label><input id="auth-password" name="password" type="password" required minlength="${register?8:1}" maxlength="128" placeholder="${register?'Не менее 8 символов':'Ваш пароль'}" autocomplete="${register?'new-password':'current-password'}"></div><button class="btn-primary" style="width:100%;margin-top:6px" type="submit">${register?'Зарегистрироваться':'Войти'}</button></form><p class="auth-switch">${register?'Уже есть аккаунт? <a href="#login">Войти</a>':'Впервые здесь? <a href="#register">Создать аккаунт</a>'}</p></div></section>`}
async function renderProfile(){if(!state.user){navigate('login');return}view.innerHTML='<div class="loading-state">Загружаем личный кабинет…</div>';try{const [ads,favorites]=await Promise.all([api('/me/ads'),api('/me/favorites')]);const items=state.profileTab==='ads'?ads:favorites;view.innerHTML=`<div class="dashboard-head"><div><div class="eyebrow">Личный кабинет</div><h1>Привет, ${esc(state.user.display_name)} 👋</h1><p class="muted">Здесь собраны ваши публикации и сохранённые предложения.</p></div><a class="btn-primary" href="#create">＋ Новое объявление</a></div><div class="surface"><div class="inline-actions"><span class="avatar">${esc(state.user.display_name.slice(0,1).toUpperCase())}</span><div><strong>${esc(state.user.display_name)}</strong><div class="muted" style="font-size:11px">${esc(state.user.email)} · ${state.user.role==='admin'?'Администратор':'Пользователь'}</div></div></div></div><div class="tabs"><button class="tab ${state.profileTab==='ads'?'active':''}" data-action="profile-tab" data-tab="ads">Мои объявления (${ads.length})</button><button class="tab ${state.profileTab==='favorites'?'active':''}" data-action="profile-tab" data-tab="favorites">Избранное (${favorites.length})</button></div>${items.length?`<div class="profile-list">${items.map(ad=>`<div class="profile-ad"><div class="profile-ad-art">${iconFor(ad.category.slug)}</div><div class="profile-ad-main"><strong><a href="#ad/${ad.id}">${esc(ad.title)}</a></strong><span>${money(ad.price)} · ${esc(ad.location)} · ${dateLabel(ad.created_at)}</span><div style="margin-top:5px"><span class="status ${ad.status}">${statusLabel(ad.status)}</span></div></div><div class="profile-ad-actions">${state.profileTab==='ads'?`<a class="btn" href="#edit/${ad.id}">Изменить</a><button class="btn btn-danger" data-action="delete-ad" data-id="${ad.id}">Удалить</button>`:`<button class="btn" data-action="favorite" data-id="${ad.id}">Убрать</button>`}</div></div>`).join('')}</div>`:emptyState(state.profileTab==='ads'?'У вас пока нет объявлений':'В избранном пока пусто',state.profileTab==='ads'?'Создайте первую публикацию — это займёт всего пару минут.':'Сохраняйте понравившиеся предложения, чтобы вернуться к ним позже.')}</div>`}catch(error){view.innerHTML=emptyState('Не удалось загрузить профиль',error.message)}}
async function renderAdmin(){if(!state.user||state.user.role!=='admin'){navigate('home');return}view.innerHTML='<div class="loading-state">Открываем панель управления…</div>';try{const [stats,ads,users]=await Promise.all([api('/admin/stats'),api('/admin/ads'),api('/admin/users')]);const content=state.adminTab==='ads'?`<div class="admin-table-wrap"><table class="data-table"><thead><tr><th>Объявление</th><th>Автор</th><th>Цена</th><th>Статус</th><th>Действия</th></tr></thead><tbody>${ads.map(a=>`<tr><td><div class="table-title">${esc(a.title)}</div><div class="table-muted">${esc(a.location)}</div></td><td>${esc(a.user.display_name)}</td><td>${money(a.price)}</td><td><span class="status ${a.status}">${statusLabel(a.status)}</span></td><td><div class="inline-actions"><button class="btn" data-action="admin-status" data-id="${a.id}" data-status="${a.status==='blocked'?'active':'blocked'}">${a.status==='blocked'?'Разблок.':'Скрыть'}</button><button class="btn btn-danger" data-action="delete-ad" data-id="${a.id}">Удалить</button></div></td></tr>`).join('')}</tbody></table></div>`:`<div class="admin-table-wrap"><table class="data-table"><thead><tr><th>Пользователь</th><th>Роль</th><th>Объявлений</th><th>Доступ</th><th>Действие</th></tr></thead><tbody>${users.map(u=>`<tr><td><div class="table-title">${esc(u.display_name)}</div><div class="table-muted">${esc(u.email)}</div></td><td>${u.role==='admin'?'Администратор':'Пользователь'}</td><td>${u.ads_count}</td><td>${u.is_active?'Активен':'Заблокирован'}</td><td>${u.id===state.user.id?'—':`<button class="btn" data-action="admin-user" data-id="${u.id}" data-active="${!u.is_active}">${u.is_active?'Заблокировать':'Разблокировать'}</button>`}</td></tr>`).join('')}</tbody></table></div>`;
view.innerHTML=`<div class="dashboard-head"><div><div class="eyebrow">Центр управления</div><h1>Администрирование</h1><p class="muted">Контроль контента и учётных записей сервиса.</p></div><span class="status">Система активна</span></div><div class="stats-grid"><div class="stat-card"><span>Пользователи</span><strong>${stats.users}</strong></div><div class="stat-card"><span>Все объявления</span><strong>${stats.ads}</strong></div><div class="stat-card"><span>Активные</span><strong>${stats.active_ads}</strong></div><div class="stat-card"><span>Категории</span><strong>${stats.categories}</strong></div></div><div class="tabs"><button class="tab ${state.adminTab==='ads'?'active':''}" data-action="admin-tab" data-tab="ads">Объявления (${ads.length})</button><button class="tab ${state.adminTab==='users'?'active':''}" data-action="admin-tab" data-tab="users">Пользователи (${users.length})</button></div>${content}`;
}catch(error){view.innerHTML=emptyState('Ошибка панели администратора',error.message)}}
async function renderRoute(){await loadUser();header();const {path}=currentRoute();if(path==='home')return renderHome();if(path==='login')return renderAuth(false);if(path==='register')return renderAuth(true);if(path==='create')return renderAdForm();if(path.startsWith('edit/'))return renderAdForm(path.split('/')[1]);if(path.startsWith('ad/'))return renderDetail(path.split('/')[1]);if(path==='profile')return renderProfile();if(path==='admin')return renderAdmin();navigate('home')}

document.addEventListener('click',async event=>{
  const el=event.target.closest('[data-action]');if(!el)return;const action=el.dataset.action;const id=el.dataset.id;
  try{
    if(action==='open-ad'){navigate(`ad/${id}`);return}
    if(action==='favorite'){
      event.preventDefault();event.stopPropagation();if(!state.user){toast('Войдите, чтобы сохранять объявления');navigate('login');return}
      const shouldRemove=el.classList.contains('active')||el.textContent.includes('Убрать');
      if(shouldRemove)await api(`/ads/${id}/favorite`,{method:'DELETE'});else await api(`/ads/${id}/favorite`,{method:'POST'});
      toast(shouldRemove?'Удалено из избранного':'Добавлено в избранное');return renderRoute();
    }
    if(action==='logout'){state.token='';state.user=null;localStorage.removeItem('obyavo_token');toast('Вы вышли из аккаунта');navigate('home');header();return}
    if(action==='category'){state.filters.category_id=state.filters.category_id===id?'':id;state.filters.page=1;return renderHome()}
    if(action==='clear-filters'){state.filters={q:'',category_id:'',location:'',min_price:'',max_price:'',sort:'newest',page:1};return renderHome()}
    if(action==='page'){state.filters.page=Number(el.dataset.page);return renderHome()}
    if(action==='profile-tab'){state.profileTab=el.dataset.tab;return renderProfile()}
    if(action==='admin-tab'){state.adminTab=el.dataset.tab;return renderAdmin()}
    if(action==='delete-ad'){if(!confirm('Удалить это объявление без возможности восстановления?'))return;await api(`/ads/${id}`,{method:'DELETE'});toast('Объявление удалено');return renderRoute()}
    if(action==='admin-status'){await api(`/admin/ads/${id}/status`,{method:'PATCH',body:JSON.stringify({status:el.dataset.status})});toast('Статус объявления изменён');return renderAdmin()}
    if(action==='admin-user'){await api(`/admin/users/${id}/active?active=${el.dataset.active}`,{method:'PATCH'});toast('Статус пользователя изменён');return renderAdmin()}
  }catch(error){toast(error.message)}
});

document.addEventListener('submit',async event=>{
  const form=event.target;
  if(form.id==='header-search'){
    event.preventDefault();state.filters.q=document.getElementById('global-query').value.trim();state.filters.page=1;navigate('home');return renderHome();
  }
  if(form.id==='filters-form'){
    event.preventDefault();const data=new FormData(form);for(const key of ['q','category_id','location','min_price','max_price'])state.filters[key]=(data.get(key)||'').toString().trim();state.filters.page=1;return renderHome();
  }
  if(form.id==='auth-form'){
    event.preventDefault();const data=Object.fromEntries(new FormData(form).entries());const register=form.dataset.register==='true';try{
      const result=await api(register?'/auth/register':'/auth/login',{method:'POST',body:JSON.stringify(data)});state.token=result.access_token;localStorage.setItem('obyavo_token',state.token);state.user=result.user;header();toast(register?'Аккаунт создан':'Вы успешно вошли');navigate('profile');return renderProfile();
    }catch(error){toast(error.message)}
  }
  if(form.id==='ad-form'){
    event.preventDefault();const fd=new FormData(form);const data=Object.fromEntries(fd.entries());data.price=Number(data.price);data.category_id=Number(data.category_id);if(!data.image_url)data.image_url=null;const id=form.dataset.id;
    try{const result=await api(id?`/ads/${id}`:'/ads',{method:id?'PUT':'POST',body:JSON.stringify(data)});toast(id?'Изменения сохранены':'Объявление опубликовано');navigate(`ad/${result.id}`);return renderDetail(result.id)}catch(error){toast(error.message)}
  }
});

document.addEventListener('change',event=>{if(event.target.id==='sort-select'){state.filters.sort=event.target.value;state.filters.page=1;renderHome()}});
window.addEventListener('hashchange',renderRoute);
renderRoute();
