// All the scheduling logic lives here, with no React, so it can be tested on its own.

export const MIN = 60_000
const MAX_MINUTES = 24 * 60
const TEMP_TOLERANCE = 10 // °C. Dishes this close can share an oven.

const PLACES = ['oven', 'hob', 'other']

/** Turn raw form values into a dish, or explain what is wrong with them. */
export function parseDish(raw) {
  const errors = {}
  const name = String(raw.name ?? '').trim()
  if (!name) errors.name = 'Give the dish a name.'
  else if (name.length > 40) errors.name = 'Keep the name under 40 characters.'

  const minutes = {}
  for (const key of ['prep', 'cook', 'rest']) {
    const text = String(raw[key] ?? '').trim()
    const value = text === '' ? 0 : Number(text)
    if (!Number.isInteger(value) || value < 0 || value > MAX_MINUTES) {
      errors[key] = `Use whole minutes, 0 to ${MAX_MINUTES}.`
    }
    minutes[key] = value
  }
  const total = minutes.prep + minutes.cook + minutes.rest
  if (!errors.prep && !errors.cook && !errors.rest && total === 0) {
    errors.prep = 'Add some prep, cooking or resting time.'
  }

  const place = PLACES.includes(raw.place) ? raw.place : 'other'
  let temp = null
  const tempText = String(raw.temp ?? '').trim()
  if (place === 'oven' && tempText !== '') {
    temp = Number(tempText)
    if (!Number.isInteger(temp) || temp < 50 || temp > 300) {
      errors.temp = 'Use a temperature from 50 to 300 °C.'
    }
  }

  if (Object.keys(errors).length) return { errors }
  return { dish: { name, ...minutes, place, temp } }
}

/** The next time the clock shows "HH:MM", as a timestamp. Null if the text is not a time. */
export function nextTime(text, now) {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(text ?? '')
  if (!match) return null
  const date = new Date(now)
  date.setHours(Number(match[1]), Number(match[2]), 0, 0)
  if (date.getTime() <= now) date.setDate(date.getDate() + 1)
  return date.getTime()
}

/**
 * Work backwards from the serving time.
 * Cooking and resting are fixed by the serving time. Prep needs your hands, so
 * only one dish is prepped at a time: take the dish that starts cooking last,
 * put its prep as late as possible, then fit the next one in before it.
 */
export function buildPlan(dishes, serveAt) {
  const rows = dishes.map((dish) => {
    const cookEnd = serveAt - dish.rest * MIN
    return { dish, cookEnd, cookStart: cookEnd - dish.cook * MIN }
  })

  let handsFreeUntil = Infinity
  for (const row of [...rows].sort((a, b) => b.cookStart - a.cookStart)) {
    row.prepEnd = Math.min(row.cookStart, handsFreeUntil)
    row.prepStart = row.prepEnd - row.dish.prep * MIN
    if (row.dish.prep > 0) handsFreeUntil = row.prepStart
    else row.prepStart = row.prepEnd = row.cookStart
  }

  rows.sort((a, b) => a.prepStart - b.prepStart)
  const steps = rows.flatMap(stepsFor).sort((a, b) => a.at - b.at)
  const start = rows.length ? Math.min(...rows.map((r) => r.prepStart)) : serveAt
  return { rows, steps, start, serveAt, clashes: ovenClashes(rows) }
}

function stepsFor({ dish, prepStart, cookStart, cookEnd }) {
  const steps = []
  const add = (kind, at, minutes, text) =>
    steps.push({ id: `${dish.id}:${kind}`, kind, at, minutes, text })

  if (dish.prep > 0) add('prep', prepStart, dish.prep, `Prep ${dish.name}`)
  if (dish.cook > 0) {
    const text = {
      oven: `${dish.name} in the oven${dish.temp ? ` at ${dish.temp} °C` : ''}`,
      hob: `${dish.name} on the hob`,
      other: `Start cooking ${dish.name}`,
    }[dish.place]
    add('cook', cookStart, dish.cook, text)
  }
  if (dish.rest > 0) {
    const from = dish.place === 'oven' ? 'out of the oven' : 'off the heat'
    const text = dish.cook > 0 ? `Take ${dish.name} ${from} to rest` : `Leave ${dish.name} to rest`
    add('rest', cookEnd, dish.rest, text)
  }
  return steps
}

/** Pairs of dishes that need the oven at the same time but at different temperatures. */
function ovenClashes(rows) {
  const inOven = rows.filter((r) => r.dish.place === 'oven' && r.dish.temp && r.dish.cook > 0)
  const clashes = []
  inOven.forEach((a, i) => {
    for (const b of inOven.slice(i + 1)) {
      const from = Math.max(a.cookStart, b.cookStart)
      const to = Math.min(a.cookEnd, b.cookEnd)
      if (from < to && Math.abs(a.dish.temp - b.dish.temp) > TEMP_TOLERANCE) {
        clashes.push({ a: a.dish, b: b.dish, from, to })
      }
    }
  })
  return clashes
}

/** If nothing is started and it is already too late, the next realistic serving time. */
export function realisticServeTime(plan, now) {
  const earliest = plan.serveAt + (now - plan.start)
  return Math.ceil(earliest / (5 * MIN)) * 5 * MIN
}

export function formatDuration(minutes) {
  const total = Math.max(0, Math.round(minutes))
  const h = Math.floor(total / 60)
  const m = total % 60
  if (!h) return `${m} min`
  return m ? `${h} h ${m} min` : `${h} h`
}
