import { useEffect, useMemo, useState } from 'react'
import DishForm from './DishForm.jsx'
import Timeline from './Timeline.jsx'
import { MIN, buildPlan, formatDuration, nextTime, realisticServeTime } from './plan.js'
import { load, save } from './storage.js'

const SAMPLE = [
  { name: 'Roast chicken', prep: 15, cook: 80, rest: 15, place: 'oven', temp: 200 },
  { name: 'Roast potatoes', prep: 15, cook: 50, rest: 0, place: 'oven', temp: 200 },
  { name: 'Apple crumble', prep: 20, cook: 40, rest: 10, place: 'oven', temp: 180 },
  { name: 'Green beans', prep: 5, cook: 8, rest: 0, place: 'hob', temp: null },
]

const newId = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`
const pad = (n) => String(n).padStart(2, '0')
const toInput = (at) => `${pad(new Date(at).getHours())}:${pad(new Date(at).getMinutes())}`
const clock = (at) => new Date(at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
const day = (at) => new Date(at).toLocaleDateString([], { weekday: 'long' })

export default function App() {
  const [state, setState] = useState(() => load(Date.now()))
  const [now, setNow] = useState(() => Date.now())
  const [editing, setEditing] = useState(null)
  const [timeText, setTimeText] = useState(() => toInput(state.serveAt))
  const { dishes, serveAt, done } = state

  useEffect(() => save(state), [state])
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(timer)
  }, [])

  const plan = useMemo(() => buildPlan(dishes, serveAt), [dishes, serveAt])
  const isDone = (step) => done.includes(step.id)
  const next = plan.steps.find((step) => !isDone(step))
  const dayLabel = (at) => (new Date(at).toDateString() === new Date(serveAt).toDateString() ? '' : ` ${day(at)}`)

  const update = (change) => setState((old) => ({ ...old, ...change }))
  const moveDinner = (at, change = {}) => {
    update({ serveAt: at, ...change })
    setTimeText(toInput(at))
  }

  function changeTime(text) {
    setTimeText(text)
    const at = nextTime(text, Date.now())
    if (at) update({ serveAt: at })
  }

  function saveDish(dish) {
    if (editing) {
      update({ dishes: dishes.map((d) => (d.id === editing ? { ...dish, id: editing } : d)) })
      setEditing(null)
    } else {
      update({ dishes: [...dishes, { ...dish, id: newId() }] })
    }
  }

  function removeDish(id) {
    update({ dishes: dishes.filter((d) => d.id !== id), done: done.filter((s) => !s.startsWith(`${id}:`)) })
    if (editing === id) setEditing(null)
  }

  const toggle = (id) => update({ done: done.includes(id) ? done.filter((d) => d !== id) : [...done, id] })

  return (
    <main>
      <header>
        <h1>Dinner Sync</h1>
        <p>Add your dishes and pick a time to eat. Everything finishes together.</p>
      </header>

      <div className="layout">
        <aside>
          <div className="serve">
            <label htmlFor="serve">Eat at</label>
            <input
              id="serve" type="time" value={timeText}
              onChange={(e) => changeTime(e.target.value)}
              onBlur={() => setTimeText(toInput(serveAt))}
            />
            <span>{day(serveAt)}</span>
          </div>

          <DishForm
            key={editing ?? 'new'}
            dish={dishes.find((d) => d.id === editing)}
            onSave={saveDish}
            onCancel={() => setEditing(null)}
          />

          {dishes.length > 0 && (
            <section>
              <h2>Your dishes</h2>
              <ul className="dishes">
                {dishes.map((d) => (
                  <li key={d.id}>
                    <span>{d.name}</span>
                    <button type="button" aria-label={`Edit ${d.name}`} onClick={() => setEditing(d.id)}>Edit</button>
                    <button type="button" aria-label={`Remove ${d.name}`} onClick={() => removeDish(d.id)}>Remove</button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>

        <div className="plan">
          {dishes.length === 0 ? (
            <div className="empty">
              <h2>No dishes yet</h2>
              <p>Add the first one with the form, or see how it works with a roast dinner.</p>
              <button className="primary" onClick={() => update({ dishes: SAMPLE.map((d) => ({ ...d, id: newId() })), done: [] })}>
                Load a sample meal
              </button>
            </div>
          ) : (
            <>
              <Status {...{ plan, next, now, dayLabel, moveDinner }} started={plan.steps.some(isDone)} />
              <Timeline plan={plan} now={now} clock={clock} />

              {plan.clashes.map(({ a, b, from, to }) => (
                <p className="clash" key={a.id + b.id}>
                  <strong>Oven clash, {clock(from)} to {clock(to)}.</strong>{' '}
                  {a.name} ({a.temp} °C) and {b.name} ({b.temp} °C) share the oven. Pick one
                  temperature and keep an eye on both, or make one of them earlier.
                </p>
              ))}

              <section>
                <h2>What to do, in order</h2>
                <ol className="steps">
                  {plan.steps.map((step) => (
                    <li key={step.id} className={`${step.kind} ${isDone(step) ? 'done' : ''} ${step === next ? 'next' : ''}`}>
                      <label>
                        <input type="checkbox" checked={isDone(step)} onChange={() => toggle(step.id)} />
                        <time>{clock(step.at)}{dayLabel(step.at)}</time>
                        <span className="what">{step.text}</span>
                        <span className="how-long">{formatDuration(step.minutes)}</span>
                      </label>
                    </li>
                  ))}
                  <li className="eat"><time>{clock(serveAt)}</time><span className="what">Everything is ready. Eat!</span></li>
                </ol>
              </section>
            </>
          )}
        </div>
      </div>
    </main>
  )
}

function Status({ plan, next, now, started, dayLabel, moveDinner }) {
  if (!next) {
    return <p className="status"><strong>All steps done.</strong> Dinner is at {clock(plan.serveAt)}.</p>
  }
  if (now >= plan.serveAt) {
    return (
      <p className="status late">
        <strong>That dinner time has passed.</strong>
        <button onClick={() => moveDinner(nextTime(toInput(plan.serveAt), now), { done: [] })}>
          Plan it for the next {clock(plan.serveAt)}
        </button>
      </p>
    )
  }
  const minutes = (next.at - now) / MIN
  if (minutes <= -1) {
    const later = realisticServeTime(plan, now)
    return (
      <p className="status late">
        <strong>{next.text}: {formatDuration(-minutes)} late.</strong>
        {started
          ? 'Start it now, or tick it off if it is done.'
          : <button onClick={() => moveDinner(later)}>Move dinner to {clock(later)}</button>}
      </p>
    )
  }
  return (
    <p className="status">
      <strong>{minutes < 1 ? 'Now' : `In ${formatDuration(minutes)}`}: {next.text}</strong>
      {started ? 'Due at ' : 'First step at '}{clock(next.at)}{dayLabel(next.at)}
    </p>
  )
}
