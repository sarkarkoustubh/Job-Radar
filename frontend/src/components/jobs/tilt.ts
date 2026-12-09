import type { MouseEvent } from 'react'

/**
 * Mouse handlers for the `.card-3d` style: the card tilts towards the pointer and a soft light follows it.
 * The tilt is set through CSS variables, so the look stays in index.css (and is switched off there for touch
 * screens and for people who asked for reduced motion).
 */
function tilt(e: MouseEvent<HTMLElement>) {
  const el = e.currentTarget
  const r = el.getBoundingClientRect()
  if (!r.width || !r.height) return
  const px = (e.clientX - r.left) / r.width
  const py = (e.clientY - r.top) / r.height
  el.style.setProperty('--ry', `${((px - 0.5) * 10).toFixed(2)}deg`)
  el.style.setProperty('--rx', `${((0.5 - py) * 8).toFixed(2)}deg`)
  el.style.setProperty('--gx', `${(px * 100).toFixed(1)}%`)
  el.style.setProperty('--gy', `${(py * 100).toFixed(1)}%`)
}

function untilt(e: MouseEvent<HTMLElement>) {
  const el = e.currentTarget
  for (const v of ['--rx', '--ry', '--gx', '--gy']) el.style.removeProperty(v)
}

export const tiltProps = { onMouseMove: tilt, onMouseLeave: untilt }
