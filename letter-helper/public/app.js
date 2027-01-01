import { makeCalendar } from '/lib/calendar.js';
import { daysBetween } from '/lib/dates.js';
import { findQuote } from '/lib/quotes.js';
import { SAMPLES } from '/samples.js';

const $ = (id) => document.getElementById(id);
const results = $('results');

// Builds an element. Text is always set as text, never as HTML.
function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter((c) => c !== null && c !== ''));
  return node;
}

function button(text, className, onClick) {
  const b = el('button', className, text);
  b.type = 'button';
  b.addEventListener('click', onClick);
  return b;
}

const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

const niceDate = (iso) => new Date(`${iso}T00:00:00Z`)
  .toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

function daysLeft(iso) {
  const days = daysBetween(today(), iso);
  if (days < 0) return `${-days} day${days === -1 ? '' : 's'} ago`;
  if (days === 0) return 'today';
  return days === 1 ? 'tomorrow' : `in ${days} days`;
}

function showLetter(letter, quote) {
  const paper = $('paper');
  const spot = quote ? findQuote(letter, quote) : null;
  if (!spot) {
    paper.replaceChildren(letter);
    return;
  }
  const mark = el('mark', '', letter.slice(spot.start, spot.end));
  paper.replaceChildren(letter.slice(0, spot.start), mark, letter.slice(spot.end));
  paper.scrollTop = mark.offsetTop - paper.offsetTop - paper.clientHeight / 3;
  if (window.matchMedia('(max-width: 800px)').matches) mark.scrollIntoView({ block: 'center' });
}

function source(data, item) {
  if (!item.verified) return el('p', 'warn', 'These words were not found in the letter. Check this one yourself.');
  return button('Show in letter', 'link', (event) => {
    for (const b of results.querySelectorAll('.active')) b.classList.remove('active');
    event.target.closest('li').classList.add('active');
    showLetter(data.letter, item.quote);
  });
}

function section(title, items, render) {
  if (!items.length) return null;
  return el('section', 'block', el('h2', '', title), el('ul', '', ...items.map(render)));
}

function download(todos) {
  const url = URL.createObjectURL(new Blob([makeCalendar(todos)], { type: 'text/calendar' }));
  const a = el('a');
  a.href = url;
  a.download = 'letter-deadlines.ics';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function showResult(data) {
  const todos = [...data.todos].sort((a, b) => (a.dueDate ?? '9999').localeCompare(b.dueDate ?? '9999'));
  const dated = todos.filter((t) => t.dueDate);
  const blocks = [
    data.summary ? el('section', 'block', el('h2', '', 'In short'), el('p', '', data.summary)) : null,
    section('What to do', todos, (t) => {
      const due = t.dueDate
        ? el('p', `due${daysBetween(today(), t.dueDate) < 0 ? ' late' : ''}`, el('strong', '', niceDate(t.dueDate)), ` ${daysLeft(t.dueDate)}`)
        : null;
      return el('li', 'todo', due, el('p', '', t.action), t.dueNote ? el('p', 'note', t.dueNote) : null, source(data, t));
    }),
    dated.length ? button('Add the dates to my calendar', 'secondary', () => download(dated)) : null,
    section('If you do nothing', data.consequences, (c) => el('li', '', el('p', '', c.text), source(data, c))),
    section('Money', data.amounts, (a) => el('li', '', el('p', '', el('strong', '', a.amount)),
      el('p', 'note', a.whatFor), source(data, a))),
    section('Who to contact', data.contacts, (c) => el('li', '', el('p', '', el('strong', '', c.value)),
      el('p', 'note', c.label), source(data, c))),
    section('Worth checking', data.unclear, (text) => el('li', '', text)),
  ].filter(Boolean);
  if (!data.todos.length) {
    blocks.unshift(el('p', 'empty', data.mode === 'demo'
      ? 'Demo mode did not spot anything to do. It only knows common wording, so read the letter to be sure.'
      : 'Nothing to do was found in this letter.'));
  }
  results.replaceChildren(...blocks);
  showLetter(data.letter);
  setReading(true);
}

function setReading(reading) {
  $('form').hidden = reading;
  $('reader').hidden = !reading;
}

function showError(message) {
  const p = el('p', 'warn', message);
  p.setAttribute('role', 'alert');
  results.replaceChildren(p);
}

$('form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const go = $('go');
  go.disabled = true;
  go.textContent = 'Reading the letter…';
  try {
    const response = await fetch('/api/explain', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ letter: $('letter').value, language: $('language').value, today: today() }),
    });
    const data = await response.json();
    if (response.ok) showResult(data);
    else showError(data.error);
  } catch {
    showError('The app is not responding. Check that it is still running, then try again.');
  } finally {
    go.disabled = false;
    go.textContent = 'Explain this letter';
  }
});

$('edit').addEventListener('click', () => {
  setReading(false);
  $('letter').focus();
});

for (const b of document.querySelectorAll('[data-sample]')) {
  b.addEventListener('click', () => { $('letter').value = SAMPLES[b.dataset.sample]; });
}

const config = await (await fetch('/api/config')).json();
$('mode').hidden = false;
if (config.mode === 'demo') {
  $('mode').textContent = 'Demo mode, no AI. It picks out sentences by looking for common words, and can miss things. Add an API key to get a plain explanation.';
} else {
  $('mode').textContent = 'AI mode. Your letter is sent to Anthropic to be explained. Remove anything you would rather not share. The AI can make mistakes.';
  $('language').append(...config.languages.map((l) => new Option(l, l)));
  $('language-row').hidden = false;
}
