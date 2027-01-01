// Demo mode: no AI and no internet. It looks for common wording and copies out
// the sentences that match. It doesn't understand the letter.
import { addDays, findDates } from './dates.js';

const ACTION = /\b(please|you (?:must|need to|should|will need to|have to|are required to)|make sure|payment is due)\b/i;
const POLITE = /please (?:find (?:enclosed|attached)|do not hesitate|don't hesitate|accept|ignore|note|disregard)/i;
const CONSEQUENCE = /\bif (?:you (?:do not|don't|fail)|we (?:do not|don't)|payment is not|no reply)|\bfailure to\b|\bmay result in\b/i;
const MONEY = /(?:[£$€₹]|\b(?:Rs\.?|INR|USD|GBP|EUR)\s?)\s?\d[\d,]*(?:\.\d{1,2})?/g;
const CONTACTS = [
  ['Email', /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g],
  ['Website', /\b(?:https?:\/\/|www\.)[^\s,;]*[^\s,;.)]/gi],
  ['Phone', /(?<![\w/-])(?:\+\d{1,3}[ -]?)?(?:\(\d+\)[ -]?)?\d{2,5}(?:[ -]\d{3,5}){1,3}(?![\w/-])/g],
];

/** Splits a letter into sentences, keeping short heading and address lines apart. */
export function splitSentences(letter) {
  const blocks = [];
  let block = '';
  for (const raw of letter.split(/\r?\n/)) {
    const line = raw.trim();
    const startsNew = !line || /^([-*•]|\d+[.)])\s/.test(line);
    if (startsNew && block) { blocks.push(block); block = ''; }
    if (!line) continue;
    block = block ? `${block} ${line}` : line;
    if (line.length < 45) { blocks.push(block); block = ''; }
  }
  if (block) blocks.push(block);
  return blocks.flatMap((b) => b.split(/(?<=[.!?])\s+(?=[A-Z£$€₹"'])/)).map((s) => s.trim()).filter(Boolean);
}

function findDeadline(sentence, letterDate) {
  for (const date of findDates(sentence)) {
    const before = sentence.slice(0, date.index);
    if (/\b(?:by|before|until|on|than|due)\s+(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,?\s+)?$/i.test(before)) {
      // "Before 5 February" means the 4th is the last day.
      if (date.iso && /\bbefore\s+(?:\w+day,?\s+)?$/i.test(before)) {
        return { dueDate: addDays(date.iso, -1), dueNote: `The letter says before ${date.text}` };
      }
      return {
        dueDate: date.iso,
        dueNote: date.iso ? '' : `"${date.text}" could be read two ways, so check which date is meant`,
      };
    }
  }
  const within = sentence.match(/\bwithin (\d{1,3}) days\b(.*)/i);
  if (within) {
    if (letterDate && /^ (?:of|from) the date (?:of|on) this letter/i.test(within[2])) {
      return { dueDate: addDays(letterDate, Number(within[1])), dueNote: 'Worked out from the date on the letter' };
    }
    return { dueDate: null, dueNote: `Within ${within[1]} days. Check when that starts` };
  }
  return { dueDate: null, dueNote: '' };
}

// "Account number: 00417-552" looks like a phone number but isn't one.
const REFERENCE = /\b(?:account|customer|policy|invoice|case|ref(?:erence)?)\b\.?(?: (?:number|no\.?|id))?\s*(?:is\s*)?[:#]?\s*$/i;

export function explainWithRules(letter) {
  const sentences = splitSentences(letter);
  // The letter's own date is normally a short line near the top.
  const dateLine = sentences.slice(0, 15).find((s) => s.length < 45 && findDates(s).length === 1);
  const letterDate = dateLine ? findDates(dateLine)[0].iso : null;

  const todos = [];
  const consequences = [];
  const amounts = [];
  const contacts = [];
  for (const sentence of sentences) {
    if (CONSEQUENCE.test(sentence)) consequences.push({ text: sentence, quote: sentence });
    else if (ACTION.test(sentence) && !POLITE.test(sentence)) {
      todos.push({ action: sentence, ...findDeadline(sentence, letterDate), quote: sentence });
    }
    for (const [amount] of sentence.matchAll(MONEY)) {
      if (!amounts.some((a) => a.amount === amount)) amounts.push({ amount, whatFor: sentence, quote: sentence });
    }
    for (const [kind, pattern] of CONTACTS) {
      for (const match of sentence.matchAll(pattern)) {
        const value = match[0];
        if (kind === 'Phone' && REFERENCE.test(sentence.slice(0, match.index))) continue;
        if (!contacts.some((c) => c.value === value)) contacts.push({ label: kind, value, quote: sentence });
      }
    }
  }
  return { summary: '', todos, amounts, contacts, consequences, unclear: [] };
}
