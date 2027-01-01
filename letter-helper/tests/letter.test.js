import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { createServer } from 'node:http';
import Anthropic from '@anthropic-ai/sdk';
import { explainWithAI } from '../lib/ai.js';
import { makeCalendar } from '../lib/calendar.js';
import { daysBetween, findDates, isRealDate } from '../lib/dates.js';
import { explainWithRules, splitSentences } from '../lib/demo.js';
import { checkQuotes, findQuote } from '../lib/quotes.js';
import { SAMPLES } from '../public/samples.js';
import { createApp } from '../server.js';

const listen = (server) => new Promise((done) => server.listen(0, '127.0.0.1', () => done(server.address().port)));
const iso = (text) => findDates(text).map((d) => d.iso);

test('reads common date styles and refuses to guess', () => {
  assert.deepEqual(iso('5th of March 2027, March 5, 2027, 2027-03-05, 25/03/2027 and 03/25/2027'),
    ['2027-03-05', '2027-03-05', '2027-03-05', '2027-03-25', '2027-03-25']);
  assert.deepEqual(iso('by 03/04/2027'), [null]);
  assert.deepEqual(iso('31 February 2027'), [null]);
  assert.deepEqual(iso('1 Sept 2027, 2 Jun 2027, 3 Jul 2027'), ['2027-09-01', '2027-06-02', '2027-07-03']);
  assert.equal(isRealDate('2027-02-29'), false);
  assert.equal(daysBetween('2027-03-27', '2027-03-29'), 2);
});

test('finds quotes across line breaks and curly quotes', () => {
  const letter = 'Hello.\nYou don\u2019t  need\n to reply. Bye.';
  const at = findQuote(letter, "You don't need to reply.");
  assert.equal(letter.slice(at.start, at.end), 'You don\u2019t  need\n to reply.');
  assert.equal(findQuote(letter, 'You must pay now.'), null);
  assert.equal(findQuote(letter, ''), null);
});

test('demo mode: water bill', () => {
  const r = checkQuotes(SAMPLES.water, explainWithRules(SAMPLES.water));
  assert.deepEqual(r.todos.map((t) => t.dueDate), ['2027-01-22', '2027-01-14', null]);
  assert.deepEqual(r.amounts.map((a) => a.amount), ['£186.40', '£15.00']);
  assert.deepEqual(r.contacts.map((c) => c.value), ['www.northfieldwater.example', '01632 960 145', 'accounts@northfieldwater.example']);
  assert.equal(r.consequences.length, 1);
  assert.ok([...r.todos, ...r.amounts, ...r.contacts, ...r.consequences].every((x) => x.verified));
});

test('demo mode: school trip', () => {
  const r = explainWithRules(SAMPLES.school);
  assert.deepEqual(r.todos.map((t) => t.dueDate), ['2027-01-22', '2027-01-29', '2027-02-04']);
});

test('demo mode does not guess unclear deadlines', () => {
  const r = explainWithRules('Please pay by 03/04/2027.\n\nYou must reply within 7 days of receiving this.');
  assert.deepEqual(r.todos.map((t) => t.dueDate), [null, null]);
  assert.match(r.todos[0].dueNote, /two ways/);
  assert.match(r.todos[1].dueNote, /Within 7 days/);
});

test('joins wrapped lines but keeps short heading lines apart', () => {
  assert.deepEqual(splitSentences('Date: 4 May 2027\nRef: 12\n\nPlease send the completed form back to our main office by\n9 May 2027. Thank you.\n- Bring a form of photo ID'),
    ['Date: 4 May 2027', 'Ref: 12', 'Please send the completed form back to our main office by 9 May 2027.', 'Thank you.', '- Bring a form of photo ID']);
});

test('calendar file is well formed', () => {
  const ics = makeCalendar([
    { action: `Pay, then call; ${'é'.repeat(80)}`, dueDate: '2027-01-31', quote: 'a\nb' },
    { action: 'No date', dueDate: null, quote: 'x' },
  ]);
  assert.equal(ics.match(/BEGIN:VEVENT/g).length, 1);
  assert.match(ics, /DTSTART;VALUE=DATE:20270131\r\nDTEND;VALUE=DATE:20270201/);
  assert.match(ics, /Pay\\, then call\\;/);
  assert.ok(ics.split('\r\n').every((l) => Buffer.byteLength(l) <= 75));
});

describe('server', () => {
  const server = createApp({ apiKey: '' });
  let base;
  before(async () => { base = `http://127.0.0.1:${await listen(server)}`; });
  after(() => server.close());
  const post = (body, type = 'application/json') => fetch(`${base}/api/explain`, { method: 'POST', headers: { 'content-type': type }, body });

  test('explains a letter in demo mode', async () => {
    const r = await post(JSON.stringify({ letter: SAMPLES.water }));
    assert.equal(r.status, 200);
    const body = await r.json();
    assert.equal(body.mode, 'demo');
    assert.equal(body.todos.length, 3);
  });

  test('rejects bad input', async () => {
    assert.equal((await post('{oops')).status, 400);
    assert.equal((await post('null')).status, 400);
    assert.equal((await post('{"letter":"hi"}')).status, 400);
    assert.equal((await post('{"letter":5}')).status, 400);
    assert.equal((await post(JSON.stringify({ letter: 'a'.repeat(30_001) }))).status, 413);
    assert.equal((await post('{}', 'text/plain')).status, 415);
    assert.equal((await fetch(`${base}/.env`)).status, 404);
    assert.equal((await fetch(`${base}/lib/..%2fserver.js`)).status, 404);
  });
});

// These use a stand-in for the Claude API, so they need no key and cost nothing.
describe('AI mode against a stand-in API', () => {
  let request;
  let reply;
  const api = createServer(async (req, res) => {
    let body = '';
    for await (const chunk of req) body += chunk;
    request = { url: req.url, headers: req.headers, body: JSON.parse(body) };
    res.writeHead(reply.status ?? 200, { 'content-type': 'application/json' });
    res.end(JSON.stringify(reply.body));
  });
  let client;
  before(async () => { client = new Anthropic({ apiKey: 'test', baseURL: `http://127.0.0.1:${await listen(api)}`, maxRetries: 0 }); });
  after(() => api.close());

  const message = (content, stop_reason = 'end_turn') => ({ body: {
    id: 'msg_1', type: 'message', role: 'assistant', model: 'claude-opus-5-6', stop_reason, stop_sequence: null,
    usage: { input_tokens: 1, output_tokens: 1 }, content: content === null ? [] : [{ type: 'text', text: content }],
  } });
  const answer = (todos) => JSON.stringify({ summary: 'A bill.', todos, amounts: [], contacts: [], consequences: [], unclear: [] });
  const run = () => explainWithAI(SAMPLES.water, { language: 'Hindi', today: '2027-01-05' }, client);

  test('sends the letter, and flags made-up quotes and dates', async () => {
    reply = message(answer([
      { action: 'Pay', dueDate: '2027-01-22', dueNote: '', quote: 'You must pay the outstanding balance of £186.40 by 22 January 2027.' },
      { action: 'Move out', dueDate: '2027-02-31', dueNote: '', quote: 'You must leave your home.' },
    ]));
    const r = checkQuotes(SAMPLES.water, await run());
    assert.deepEqual(r.todos.map((t) => t.verified), [true, false]);
    assert.deepEqual(r.todos.map((t) => t.dueDate), ['2027-01-22', null]);
    assert.equal(request.body.model, 'claude-opus-5-6');
    assert.equal(request.body.output_config.format.type, 'json_schema');
    assert.match(request.body.messages[0].content, /Northfield Water[\s\S]*2027-01-05[\s\S]*Hindi/);
  });

  test('turns failures into readable messages', async () => {
    const error = (status, type) => ({ status, body: { type: 'error', error: { type, message: 'x' } } });
    reply = error(401, 'authentication_error');
    await assert.rejects(run, /API key was not accepted/);
    reply = error(429, 'rate_limit_error');
    await assert.rejects(run, /Too many requests/);
    reply = message(null, 'refusal');
    await assert.rejects(run, /declined/);
    reply = message('{"summary": "cut', 'max_tokens');
    await assert.rejects(run, /incomplete/);
    reply = message(null, 'schema_enforcement_failed');
    await assert.rejects(run, /incomplete/);
  });
});
