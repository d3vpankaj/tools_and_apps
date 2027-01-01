import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { pathToFileURL } from 'node:url';
import { ExplainError, explainWithAI } from './lib/ai.js';
import { explainWithRules } from './lib/demo.js';
import { checkQuotes } from './lib/quotes.js';
import { isRealDate } from './lib/dates.js';

const MAX_LETTER = 30_000;
const LANGUAGES = ['English', 'Arabic', 'Bengali', 'Chinese (Simplified)', 'French', 'German', 'Hindi',
  'Polish', 'Portuguese', 'Punjabi', 'Spanish', 'Tamil', 'Ukrainian', 'Urdu'];

const FILES = {
  '/': ['public/index.html', 'text/html'],
  '/app.js': ['public/app.js', 'text/javascript'],
  '/style.css': ['public/style.css', 'text/css'],
  '/samples.js': ['public/samples.js', 'text/javascript'],
  '/lib/quotes.js': ['lib/quotes.js', 'text/javascript'],
  '/lib/dates.js': ['lib/dates.js', 'text/javascript'],
  '/lib/calendar.js': ['lib/calendar.js', 'text/javascript'],
};

class BadRequest extends Error {
  constructor(message, status = 400) {
    super(message);
    this.status = status;
  }
}

async function readJson(req) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_LETTER * 4 + 1000) throw new BadRequest('That letter is too long.', 413);
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new BadRequest('The request was not valid JSON.');
  }
}

function sendJson(res, status, body) {
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
  res.end(JSON.stringify(body));
}

export function createApp({ apiKey = process.env.ANTHROPIC_API_KEY, explain = explainWithAI } = {}) {
  const mode = apiKey?.trim() ? 'ai' : 'demo';

  return createServer(async (req, res) => {
    try {
      // Only answer to this computer's own address, so other websites can't use the app or the key.
      if (!/^(localhost|127\.0\.0\.1)(:\d+)?$/.test(req.headers.host ?? '')) throw new BadRequest('Not allowed.', 403);
      const { pathname } = new URL(req.url, 'http://localhost');

      if (req.method === 'GET' && pathname === '/api/config') {
        return sendJson(res, 200, { mode, languages: LANGUAGES, maxLetter: MAX_LETTER });
      }
      if (req.method === 'POST' && pathname === '/api/explain') {
        if (!req.headers['content-type']?.startsWith('application/json')) throw new BadRequest('Send JSON.', 415);
        const body = await readJson(req);
        const letter = typeof body?.letter === 'string' ? body.letter.trim() : '';
        if (letter.length < 40) throw new BadRequest('Paste the whole letter first. That is too short to explain.');
        if (letter.length > MAX_LETTER) throw new BadRequest(`That letter is too long. The limit is ${MAX_LETTER.toLocaleString('en')} characters.`, 413);
        const language = LANGUAGES.includes(body.language) ? body.language : 'English';
        const today = isRealDate(body.today) ? body.today : new Date().toISOString().slice(0, 10);
        const result = mode === 'ai' ? await explain(letter, { language, today }) : explainWithRules(letter);
        return sendJson(res, 200, { mode, letter, ...checkQuotes(letter, result) });
      }
      const file = Object.hasOwn(FILES, pathname) ? FILES[pathname] : null;
      if (req.method !== 'GET' || !file) throw new BadRequest('Not found.', 404);
      const content = await readFile(new URL(file[0], import.meta.url));
      res.writeHead(200, {
        'content-type': `${file[1]}; charset=utf-8`,
        'content-security-policy': "default-src 'self'; frame-ancestors 'none'",
        'x-content-type-options': 'nosniff',
      });
      res.end(content);
    } catch (error) {
      if (error instanceof BadRequest) return sendJson(res, error.status, { error: error.message });
      if (error instanceof ExplainError) return sendJson(res, 502, { error: error.message });
      console.error(error);
      sendJson(res, 500, { error: 'Something went wrong. Please try again.' });
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = Number(process.env.PORT) || 4321;
  const server = createApp();
  server.on('error', (error) => {
    console.error(error.code === 'EADDRINUSE' ? `Port ${port} is already in use. Set PORT to another number.` : error.message);
    process.exit(1);
  });
  server.listen(port, '127.0.0.1', () => {
    console.log(`Letter Helper is running at http://localhost:${port}`);
    console.log(process.env.ANTHROPIC_API_KEY?.trim() ? 'AI mode.' : 'Demo mode: no ANTHROPIC_API_KEY found, so simple word matching is used instead of AI.');
  });
}
