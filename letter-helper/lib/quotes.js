// Finds a quote inside the letter, ignoring differences in spacing, line breaks
// and curly/straight quote marks. Runs in both Node and the browser.

const SAME = { '\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"', '\u2013': '-', '\u2014': '-' };

function flatten(text) {
  let flat = '';
  const positions = [];
  for (let i = 0; i < text.length; i++) {
    let ch = SAME[text[i]] ?? text[i];
    if (/\s/.test(ch)) {
      if (flat === '' || flat.endsWith(' ')) continue;
      ch = ' ';
    }
    flat += ch;
    positions.push(i);
  }
  return { flat, positions };
}

/** Returns { start, end } in the original letter, or null if the quote isn't there. */
export function findQuote(letter, quote) {
  const needle = flatten(String(quote ?? '')).flat.trim();
  if (needle.length < 4) return null;
  const { flat, positions } = flatten(letter);
  const at = flat.indexOf(needle);
  if (at === -1) return null;
  return { start: positions[at], end: positions[at + needle.length - 1] + 1 };
}

/** Marks every item with whether its quote really appears in the letter. */
export function checkQuotes(letter, result) {
  const check = (item) => ({ ...item, verified: findQuote(letter, item.quote) !== null });
  return {
    ...result,
    todos: result.todos.map(check),
    amounts: result.amounts.map(check),
    contacts: result.contacts.map(check),
    consequences: result.consequences.map(check),
  };
}
