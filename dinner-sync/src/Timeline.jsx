import { MIN, formatDuration } from './plan.js'

const TICK_STEPS = [15, 30, 60, 120, 240]

/** One bar per dish, all ending at the same line: the moment you eat. */
export default function Timeline({ plan, now, clock }) {
  const span = plan.serveAt - plan.start
  const pct = (at) => ((at - plan.start) / span) * 100
  const tick = (TICK_STEPS.find((m) => span / (m * MIN) <= 6) ?? 360) * MIN

  const ticks = []
  for (let at = plan.serveAt - tick; at >= plan.start; at -= tick) ticks.push(at)

  const bar = (kind, from, to) =>
    to > from && (
      <span
        className={`bar ${kind}`}
        style={{ left: `${pct(from)}%`, width: `${pct(to) - pct(from)}%` }}
        title={`${kind}: ${clock(from)} to ${clock(to)} (${formatDuration((to - from) / MIN)})`}
      />
    )

  return (
    <figure className="timeline" aria-label="Timeline of every dish. The step list has the same times as text.">
      <div className="lanes" aria-hidden="true">
        <div className="grid">
          {ticks.map((at) => <i key={at} className="tick" style={{ left: `${pct(at)}%` }} />)}
          {now > plan.start && now < plan.serveAt && <i className="now" style={{ left: `${pct(now)}%` }} />}
        </div>
        {plan.rows.map(({ dish, prepStart, prepEnd, cookStart, cookEnd }) => (
          <div className="lane" key={dish.id}>
            <span className="lane-name">{dish.name}</span>
            <div className="track">
              {bar('prep', prepStart, prepEnd)}
              {bar('wait', prepEnd, cookStart)}
              {bar('cook', cookStart, cookEnd)}
              {bar('rest', cookEnd, plan.serveAt)}
            </div>
          </div>
        ))}
      </div>
      <div className="axis" aria-hidden="true">
        {ticks.filter((at) => pct(at) < 88).map((at) => (
          <span key={at} style={{ left: `${pct(at)}%` }} className={pct(at) < 6 ? 'first' : ''}>{clock(at)}</span>
        ))}
        <strong>Eat {clock(plan.serveAt)}</strong>
      </div>
      <figcaption>
        <span className="key prep">Prep, hands on</span>
        <span className="key wait">Prepped, waiting</span>
        <span className="key cook">Cooking</span>
        <span className="key rest">Resting</span>
      </figcaption>
    </figure>
  )
}
