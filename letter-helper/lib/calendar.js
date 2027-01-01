// Turns dated to-dos into an .ics file that calendar apps can open.
import { addDays } from './dates.js';

const escape = (s) => s.replace(/\\/g, '\\\\').replace(/\r?\n/g, '\\n').replace(/([,;])/g, '\\$1');

// The calendar format limits a line to 75 bytes; longer ones continue after a space.
function fold(line) {
  const bytes = (s) => new TextEncoder().encode(s).length;
  const out = [];
  let current = '';
  for (const ch of line) {
    if (bytes(current + ch) > 74) {
      out.push(current);
      current = ' ';
    }
    current += ch;
  }
  out.push(current);
  return out.join('\r\n');
}

export function makeCalendar(todos, now = new Date()) {
  const stamp = now.toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
  const events = todos.filter((t) => t.dueDate).flatMap((t, i) => [
    'BEGIN:VEVENT',
    `UID:${stamp}-${i}@letter-helper`,
    `DTSTAMP:${stamp}`,
    `DTSTART;VALUE=DATE:${t.dueDate.replaceAll('-', '')}`,
    `DTEND;VALUE=DATE:${addDays(t.dueDate, 1).replaceAll('-', '')}`,
    `SUMMARY:${escape(`Due: ${t.action}`)}`,
    `DESCRIPTION:${escape(`The letter says: "${t.quote}"`)}`,
    'BEGIN:VALARM',
    'ACTION:DISPLAY',
    `DESCRIPTION:${escape(t.action)}`,
    'TRIGGER:-P2D',
    'END:VALARM',
    'END:VEVENT',
  ]);
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//letter-helper//EN', ...events, 'END:VCALENDAR', '']
    .map(fold).join('\r\n');
}
