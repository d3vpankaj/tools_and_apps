import { nextTime, parseDish } from './plan.js'

const KEY = 'dinner-sync'

export function freshState(now) {
  return { dishes: [], serveAt: nextTime('19:00', now), done: [] }
}

/** Read the saved meal. Anything damaged is dropped rather than crashing the page. */
export function load(now) {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY))
    const dishes = saved.dishes.flatMap((raw) => {
      const { dish } = parseDish(raw)
      return dish && typeof raw.id === 'string' ? [{ ...dish, id: raw.id }] : []
    })
    if (!Number.isFinite(new Date(saved.serveAt).getTime()) || typeof saved.serveAt !== 'number') {
      return { ...freshState(now), dishes }
    }
    const done = Array.isArray(saved.done) ? saved.done.filter((d) => typeof d === 'string') : []
    return { dishes, serveAt: saved.serveAt, done }
  } catch {
    return freshState(now)
  }
}

export function save(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state))
  } catch {
    // Private windows can block storage. The planner still works, it just won't remember.
  }
}
