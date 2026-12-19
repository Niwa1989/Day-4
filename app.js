const byId = id => document.getElementById(id);
const priorities = {low: 'Низкий', medium: 'Средний', high: 'Высокий'};
let tasks = [], editing = null, loadNumber = 0;
async function api(url, method='GET', data) {
  const response = await fetch(url, {method, headers: data ? {'Content-Type':'application/json'} : {}, body: data ? JSON.stringify(data) : undefined});
  if (!response.ok) {
    let detail = await response.json().catch(() => ({}));
    throw new Error(Array.isArray(detail.detail) ? 'Проверьте поля формы: название не должно быть пустым, длина до 120 символов.' : detail.detail || 'Ошибка сервера');
  }
  return response.status === 204 ? null : response.json();
}
function showError(error) { byId('message').textContent = error.message || 'Не удалось подключиться к серверу'; }
function resetForm() { editing = null; byId('task-form').reset(); byId('form-title').textContent = 'Новая задача'; byId('submit').textContent = 'Добавить задачу'; byId('cancel').hidden = true; }
function payload(task) { return {title:task.title, description:task.description, priority:task.priority, completed:task.completed}; }
function render() {
  byId('tasks').replaceChildren();
  if (!tasks.length) { const p = document.createElement('p'); p.textContent='Задач не найдено.'; byId('tasks').append(p); }
  for (const task of tasks) {
    const card = document.createElement('article'); card.className='task' + (task.completed ? ' completed' : '');
    const head = document.createElement('div'); head.className='task-head';
    const check = document.createElement('input'); check.type='checkbox'; check.checked=task.completed; check.setAttribute('aria-label','Изменить статус: '+task.title);
    check.addEventListener('change', async () => { check.disabled=true; try { await api('/api/tasks/'+task.id, 'PUT', {...payload(task), completed:check.checked}); await load(); } catch(error) { check.checked=task.completed; showError(error); } finally {check.disabled=false;} });
    const title = document.createElement('h3'); title.textContent=task.title;
    const badge = document.createElement('span'); badge.className='badge '+task.priority; badge.textContent=priorities[task.priority]; head.append(check,title,badge);
    const description = document.createElement('p'); description.textContent=task.description || 'Без описания';
    const actions = document.createElement('div'); actions.className='actions';
    const edit = document.createElement('button'); edit.textContent='Редактировать'; edit.className='secondary';
    edit.onclick=()=>{editing=task;byId('title').value=task.title;byId('description').value=task.description;byId('priority').value=task.priority;byId('form-title').textContent='Редактирование задачи';byId('submit').textContent='Сохранить';byId('cancel').hidden=false;byId('title').focus();window.scrollTo({top:0,behavior:'smooth'});};
    const remove = document.createElement('button'); remove.textContent='Удалить'; remove.className='danger';
    remove.onclick=async()=>{if(!confirm('Удалить задачу «'+task.title+'»?'))return;remove.disabled=true;try{await api('/api/tasks/'+task.id,'DELETE');if(editing?.id===task.id)resetForm();await load();}catch(error){showError(error);remove.disabled=false;}};
    actions.append(edit,remove);card.append(head,description,actions);byId('tasks').append(card);
  }
}
async function load() {
  const version=++loadNumber;
  const params=new URLSearchParams();
  if(byId('search').value.trim())params.set('q',byId('search').value.trim());
  if(byId('status-filter').value)params.set('completed',byId('status-filter').value);
  if(byId('priority-filter').value)params.set('priority',byId('priority-filter').value);
  try {const [items,stats]=await Promise.all([api('/api/tasks?'+params),api('/api/stats')]);if(version!==loadNumber)return;tasks=items;byId('stats').textContent=`Всего: ${stats.total}   Выполнено: ${stats.completed}   Осталось: ${stats.pending}`;byId('message').textContent='';render();}catch(error){if(version===loadNumber)showError(error);}
}
byId('task-form').onsubmit=async event=>{event.preventDefault();const title=byId('title').value.trim();if(!title){showError(new Error('Название не может состоять из пробелов.'));return;}byId('submit').disabled=true;try{const data={title,description:byId('description').value,priority:byId('priority').value};await api(editing?'/api/tasks/'+editing.id:'/api/tasks',editing?'PUT':'POST',editing?{...data,completed:editing.completed}:data);resetForm();await load();}catch(error){showError(error);}finally{byId('submit').disabled=false;}};
byId('cancel').onclick=resetForm;
let debounce;byId('search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(load,180);};
byId('status-filter').onchange=load;byId('priority-filter').onchange=load;load();
