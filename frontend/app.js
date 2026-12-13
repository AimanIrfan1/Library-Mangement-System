const $ = selector => document.querySelector(selector);
let token = sessionStorage.getItem('token');
let page = 'dashboard';

function toast(message) {
  const box = $('#toast');
  box.textContent = message;
  box.hidden = false;
  clearTimeout(box.timer);
  box.timer = setTimeout(() => { box.hidden = true; }, 3000);
}

async function api(path, method = 'GET', data) {
  const res = await fetch('/api/' + path, {
    method,
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
    body: data ? JSON.stringify(data) : undefined
  });
  const result = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && path !== 'login') signOut();
    toast(result.error || 'Something went wrong');
    throw new Error(result.error);
  }
  return result;
}

// Text is always added with textContent, so user input cannot inject HTML
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function row(values) {
  const tr = element('tr');
  values.forEach(value => {
    const td = element('td');
    td.append(value instanceof Node ? value : String(value));
    tr.append(td);
  });
  return tr;
}

function actionButton(label, action) {
  const button = element('button', label);
  button.onclick = action;
  return button;
}

const loaders = {
  async dashboard() {
    const s = await api('stats');
    const cards = [['Book titles', s.titles], ['Total copies', s.copies], ['Members', s.members],
      ['Books issued', s.issued], ['Overdue', s.overdue], ['Fine collected (Rs)', s.fines]];
    $('#cards').replaceChildren(...cards.map(([label, value]) => {
      const card = element('div', label, label === 'Overdue' ? 'card warn' : 'card');
      card.append(element('b', value));
      return card;
    }));
    const max = Math.max(1, ...s.categories.map(c => c.copies));
    $('#chart').replaceChildren(...s.categories.map(c => {
      const bar = element('div', undefined, 'bar');
      const fill = element('i');
      fill.style.width = (c.copies / max * 100) + '%';
      bar.append(element('span', c.category), fill, element('span', c.copies));
      return bar;
    }));
  },
  async books() {
    const books = await api('books?q=' + encodeURIComponent($('#search').value));
    $('#bookRows').replaceChildren(...books.map(b => row([
      b.title, b.author, b.category, `${b.available} / ${b.copies}`,
      actionButton('Delete', async () => {
        if (!confirm(`Delete "${b.title}"?`)) return;
        await api('books/' + b.id, 'DELETE');
        loaders.books();
      })
    ])));
  },
  async members() {
    const members = await api('members');
    $('#memberRows').replaceChildren(...members.map(m => row([m.name, m.roll_no, m.department])));
  },
  async loans() {
    const [books, members, loans] = await Promise.all([api('books'), api('members'), api('loans')]);
    const form = $('#loanForm');
    form.book_id.replaceChildren(new Option('Select book', ''),
      ...books.filter(b => b.available > 0).map(b => new Option(b.title, b.id)));
    form.member_id.replaceChildren(new Option('Select member', ''),
      ...members.map(m => new Option(`${m.name} (${m.roll_no})`, m.id)));
    $('#loanRows').replaceChildren(...loans.map(l => row([
      l.title, `${l.name} (${l.roll_no})`, l.issued_on, l.due_on,
      element('span', l.status, 'badge ' + l.status), l.fine,
      l.status === 'Returned' ? '' : actionButton('Return', async () => {
        toast((await api(`loans/${l.id}/return`, 'POST')).message);
        loaders.loans();
      })
    ])));
  }
};

function show(name) {
  page = name;
  document.querySelectorAll('.page').forEach(s => { s.hidden = s.id !== name; });
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.page === name));
  loaders[name]();
}

function signOut() {
  token = null;
  sessionStorage.removeItem('token');
  $('#app').hidden = true;
  $('#login').hidden = false;
}

function start() {
  $('#login').hidden = true;
  $('#app').hidden = false;
  show(page);
}

function handleForm(selector, path, done) {
  $(selector).addEventListener('submit', async event => {
    event.preventDefault();
    const form = event.target;
    const result = await api(path, 'POST', Object.fromEntries(new FormData(form)));
    form.reset();
    done(result);
  });
}

handleForm('#loginForm', 'login', result => {
  token = result.token;
  sessionStorage.setItem('token', token);
  page = 'dashboard';
  start();
});
['book', 'member', 'loan'].forEach(kind => handleForm(`#${kind}Form`, kind + 's', result => {
  toast(result.message);
  loaders[page]();
}));
document.querySelectorAll('nav button').forEach(b => { b.onclick = () => show(b.dataset.page); });
$('#search').addEventListener('input', () => loaders.books());
$('#logout').onclick = async () => { await api('logout', 'POST'); signOut(); };

token ? start() : signOut();
