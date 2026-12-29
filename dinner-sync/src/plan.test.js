import { describe, expect, it } from 'vitest'
import { MIN, buildPlan, formatDuration, nextTime, parseDish, realisticServeTime } from './plan.js'

const serve = new Date(2026, 5, 14, 19, 0).getTime()
const before = (minutes) => serve - minutes * MIN
let id = 0
const dish = (d) => ({ id: `d${id++}`, name: 'Dish', prep: 0, cook: 0, rest: 0, place: 'other', temp: null, ...d })

describe('buildPlan', () => {
  it('works backwards from the serving time', () => {
    const [row] = buildPlan([dish({ prep: 10, cook: 60, rest: 15 })], serve).rows
    expect([row.cookEnd, row.cookStart, row.prepStart]).toEqual([before(15), before(75), before(85)])
  })

  it('never asks for two preps at once', () => {
    const dishes = [
      dish({ prep: 20, cook: 30 }), dish({ prep: 15, cook: 30 }),
      dish({ prep: 25, cook: 45 }), dish({ prep: 5, cook: 0 }),
    ]
    const { rows } = buildPlan(dishes, serve)
    rows.slice(1).forEach((row, i) => expect(row.prepStart).toBeGreaterThanOrEqual(rows[i].prepEnd))
    rows.forEach((row) => expect(row.prepEnd).toBeLessThanOrEqual(row.cookStart))
  })

  it('handles no dishes and crossing midnight', () => {
    expect(buildPlan([], serve)).toMatchObject({ steps: [], start: serve })
    expect(buildPlan([dish({ cook: 1440 })], serve).start).toBe(before(1440))
  })

  it('flags oven clashes only when temperature and time both conflict', () => {
    const oven = (temp, cook, rest = 0) => dish({ place: 'oven', temp, cook, rest })
    const clashes = (...d) => buildPlan(d, serve).clashes.length
    expect(clashes(oven(200, 60), oven(160, 30))).toBe(1)
    expect(clashes(oven(200, 60), oven(190, 30))).toBe(0)
    expect(clashes(oven(200, 60, 30), oven(160, 30))).toBe(0)
    expect(clashes(oven(200, 60), oven(null, 30))).toBe(0)
  })
})

describe('parseDish', () => {
  it('accepts a normal dish and treats blanks as zero', () => {
    expect(parseDish({ name: ' Rice ', prep: '', cook: '12', rest: '5', place: 'hob', temp: '999' }).dish)
      .toEqual({ name: 'Rice', prep: 0, cook: 12, rest: 5, place: 'hob', temp: null })
  })
  it.each([
    [{ name: '  ', cook: '5' }, 'name'],
    [{ name: 'x'.repeat(41), cook: '5' }, 'name'],
    [{ name: 'A', cook: '-5' }, 'cook'],
    [{ name: 'A', cook: '2.5' }, 'cook'],
    [{ name: 'A', prep: 'abc' }, 'prep'],
    [{ name: 'A', rest: '1441' }, 'rest'],
    [{ name: 'A' }, 'prep'],
    [{ name: 'A', cook: '5', place: 'oven', temp: '900' }, 'temp'],
  ])('rejects %j', (raw, field) => expect(parseDish(raw).errors).toHaveProperty(field))
})

describe('times', () => {
  it('picks today if the time is ahead, otherwise tomorrow', () => {
    const now = new Date(2026, 5, 14, 12, 0).getTime()
    expect(nextTime('19:00', now)).toBe(serve)
    expect(nextTime('11:00', now)).toBe(new Date(2026, 5, 15, 11, 0).getTime())
    expect(nextTime('25:00', now)).toBeNull()
    expect(nextTime('', now)).toBeNull()
  })
  it('suggests a serving time you can still make', () => {
    const plan = buildPlan([dish({ cook: 60 })], serve)
    expect(realisticServeTime(plan, before(48))).toBe(serve + 15 * MIN)
  })
  it('formats durations', () => {
    expect([5, 60, 95].map(formatDuration)).toEqual(['5 min', '1 h', '1 h 35 min'])
  })
})
