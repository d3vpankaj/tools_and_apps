// Small date helpers. All dates are plain YYYY-MM-DD strings, so time zones
// can't shift a deadline by a day.

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july',
  'august', 'september', 'october', 'november', 'december'];
const MONTH = '(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)';

const DATE_PATTERN = new RegExp([
  `\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?${MONTH}\\.?,?\\s+(\\d{4})\\b`, // 15 January 2027
  `\\b${MONTH}\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?,?\\s+(\\d{4})\\b`,             // January 15, 2027
  '\\b(\\d{4})-(\\d{2})-(\\d{2})\\b',                                          // 2027-01-15
  '\\b(\\d{1,2})[/.](\\d{1,2})[/.](\\d{4})\\b',                                // 15/01/2027
].join('|'), 'gi');

const monthNumber = (name) => MONTHS.findIndex((m) => m.startsWith(name.toLowerCase().slice(0, 3))) + 1;

export function isRealDate(iso) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso ?? '')) return false;
  const d = new Date(`${iso}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === iso;
}

function toIso(y, m, d) {
  const iso = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  return isRealDate(iso) ? iso : null;
}

/** Every date in the text: { text, index, iso }. iso is null if it could be read two ways. */
export function findDates(text) {
  return [...text.matchAll(DATE_PATTERN)].map((m) => {
    let iso;
    if (m[1]) iso = toIso(m[3], monthNumber(m[2]), m[1]);
    else if (m[4]) iso = toIso(m[6], monthNumber(m[4]), m[5]);
    else if (m[7]) iso = toIso(m[7], m[8], m[9]);
    else {
      const [a, b] = [Number(m[10]), Number(m[11])];
      // 03/04/2027 is 3 April or March 4 depending on the country, so don't guess.
      if (a === b || a > 12) iso = toIso(m[12], b, a);
      else if (b > 12) iso = toIso(m[12], a, b);
      else iso = null;
    }
    return { text: m[0], index: m.index, iso };
  });
}

export function addDays(iso, days) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function daysBetween(fromIso, toIsoDate) {
  return Math.round((Date.parse(`${toIsoDate}T00:00:00Z`) - Date.parse(`${fromIso}T00:00:00Z`)) / 86400000);
}
