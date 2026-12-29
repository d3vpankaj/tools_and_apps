import { useId, useState } from 'react'
import { parseDish } from './plan.js'

const BLANK = { name: '', prep: '', cook: '', rest: '', place: 'oven', temp: '' }

function Field({ label, unit, error, className = '', ...input }) {
  const id = useId()
  return (
    <div className={`field ${className}`}>
      <label htmlFor={id}>{label}{unit && <span className="unit"> {unit}</span>}</label>
      <input id={id} aria-invalid={!!error} aria-describedby={error ? `${id}-e` : undefined} {...input} />
      {error && <p className="error" id={`${id}-e`}>{error}</p>}
    </div>
  )
}

/** Adds a dish, or edits one when `dish` is given. */
export default function DishForm({ dish, onSave, onCancel }) {
  const [values, setValues] = useState(dish ? { ...dish, temp: dish.temp ?? '' } : BLANK)
  const [errors, setErrors] = useState({})
  const placeId = useId()

  const bind = (key) => ({
    value: values[key],
    error: errors[key],
    onChange: (e) => setValues({ ...values, [key]: e.target.value }),
  })

  function submit(e) {
    e.preventDefault()
    const result = parseDish(values)
    setErrors(result.errors ?? {})
    if (!result.dish) return
    onSave(result.dish)
    if (!dish) setValues({ ...BLANK, place: values.place })
  }

  return (
    <form className="dish-form" onSubmit={submit} noValidate>
      <h2>{dish ? `Edit ${dish.name}` : 'Add a dish'}</h2>
      <Field label="Dish" className="wide" placeholder="Roast potatoes" autoComplete="off" {...bind('name')} />
      <div className="trio">
        <Field label="Prep" unit="min" inputMode="numeric" placeholder="0" {...bind('prep')} />
        <Field label="Cook" unit="min" inputMode="numeric" placeholder="0" {...bind('cook')} />
        <Field label="Rest" unit="min" inputMode="numeric" placeholder="0" {...bind('rest')} />
      </div>
      <div className="duo">
        <div className="field">
          <label htmlFor={placeId}>Cooked</label>
          <select id={placeId} value={values.place} onChange={(e) => setValues({ ...values, place: e.target.value })}>
            <option value="oven">In the oven</option>
            <option value="hob">On the hob</option>
            <option value="other">Another way</option>
          </select>
        </div>
        {values.place === 'oven' && (
          <Field label="Oven" unit="°C" inputMode="numeric" placeholder="optional" {...bind('temp')} />
        )}
      </div>
      <div className="actions">
        <button className="primary">{dish ? 'Save changes' : 'Add dish'}</button>
        {dish && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  )
}
