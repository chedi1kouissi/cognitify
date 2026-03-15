/**
 * useBehaviorTracker — Enhanced Cognitive Psychology Hook
 *
 * Tracks 8 behavioral signals to feed the Psychology Engine:
 *
 * 1. FAST_SCROLL       — scroll velocity > 2000 px/s → skimming signal
 * 2. RAPID_MOUSE       — erratic mouse without click for > 3s → anxiety/distraction
 * 3. TAB_BLUR          — user leaves the tab → off-task
 * 4. HIGH_DWELL        — no movement for > 45s on same paragraph → confusion/stuck
 * 5. TEXT_SELECT       — user selected/highlighted text → deep engagement
 * 6. SCROLL_REVERSAL   — user scrolls back up → re-reading = confusion signal
 * 7. READING_SPEED     — estimates WPM from viewport paragraph exposure
 * 8. IDLE              — no input for > 90s → fatigue signal
 *
 * Batches ALL events and flushes to POST /psy/api/events/batch every 10 seconds.
 */

import { useEffect, useRef, useCallback } from 'react'
import { v4 as uuidv4 } from 'uuid'
import { psyApi } from '../services/api'

// Reuse a single session ID per browser session
const SESSION_ID = uuidv4()

export function useBehaviorTracker(canvasRef) {
  const eventBatch = useRef([])
  const lastScrollY = useRef(window.scrollY)
  const lastScrollTime = useRef(Date.now())
  const lastScrollDir = useRef('down')
  const lastMouseX = useRef(0)
  const lastMouseY = useRef(0)
  const lastMouseTime = useRef(Date.now())
  const lastInputTime = useRef(Date.now()) // for IDLE detection
  const rapidMouseSince = useRef(null) // tracks start of erratic movement window
  const lastClickTime = useRef(Date.now())
  const dwellTimer = useRef(null)
  const dwellParagraphId = useRef(null)
  const dwellStartTime = useRef(Date.now())
  const viewportEnterTimes = useRef({}) // { paraId → timestamp user first saw it }
  const batchTimer = useRef(null)

  const log = useCallback((event_type, element_id = 'doc-viewer', metadata = {}) => {
    eventBatch.current.push({
      timestamp: new Date().toISOString(),
      event_type,
      element_id,
      metadata,
    })
  }, [])

  // ── Flush batch to backend ───────────────────────────────────────────────────
  const flush = useCallback(async () => {
    if (eventBatch.current.length === 0) return
    const toSend = [...eventBatch.current]
    eventBatch.current = []
    try {
      await psyApi.sendEventBatch(SESSION_ID, toSend)
    } catch {
      // Silently fail — don't crash the UI if backend is down
    }
  }, [])

  // ── 1. FAST_SCROLL ───────────────────────────────────────────────────────────
  const handleScroll = useCallback(() => {
    lastInputTime.current = Date.now()

    const now = Date.now()
    const currentY = window.scrollY
    const dy = currentY - lastScrollY.current
    const dt = now - lastScrollTime.current

    if (dt > 50) {
      const velocity = Math.abs(dy) / (dt / 1000) // px/s

      // FIX: threshold lowered to 1000 px/s (aligned with backend) for easier SKIMMING detection
      if (velocity > 1000) {
        log('FAST_SCROLL', 'doc-viewer', { velocity: Math.round(velocity) })
      }

      // ── 6. SCROLL_REVERSAL — user scrolling back up ─────────────────────────
      const newDir = dy < 0 ? 'up' : 'down'
      if (newDir === 'up' && lastScrollDir.current === 'down' && Math.abs(dy) > 250) {
        log('SCROLL_REVERSAL', 'doc-viewer', { distance_px: Math.abs(dy) })
      }
      lastScrollDir.current = newDir

      lastScrollY.current = currentY
      lastScrollTime.current = now
    }

    // ── 4. HIGH_DWELL — reset when user moves ──────────────────────────────────
    clearTimeout(dwellTimer.current)

    // Find which paragraph is most visible in the viewport
    const paragraphs = document.querySelectorAll('[data-para-id]')
    let bestPara = null
    let bestOverlap = 0
    const viewTop = window.scrollY
    const viewBottom = viewTop + window.innerHeight

    paragraphs.forEach((el) => {
      const rect = el.getBoundingClientRect()
      const elTop = rect.top + window.scrollY
      const elBottom = elTop + rect.height
      const overlap = Math.min(elBottom, viewBottom) - Math.max(elTop, viewTop)
      if (overlap > bestOverlap) {
        bestOverlap = overlap
        bestPara = el
      }
    })

    if (bestPara) {
      const paraId = bestPara.getAttribute('data-para-id')

      // ── 7. READING_SPEED — track how long user spent on each para ────────────
      if (paraId !== dwellParagraphId.current) {
        // User moved to a new paragraph — record exit time of previous
        if (dwellParagraphId.current && viewportEnterTimes.current[dwellParagraphId.current]) {
          const enterTime = viewportEnterTimes.current[dwellParagraphId.current]
          const timeOnPara = (now - enterTime) / 1000 // seconds
          const paraEl = document.querySelector(`[data-para-id="${dwellParagraphId.current}"]`)
          const wordCount = paraEl ? paraEl.innerText.split(/\s+/).length : 0
          if (wordCount > 0 && timeOnPara > 1) {
            const wpm = Math.round((wordCount / timeOnPara) * 60)
            log('READING_SPEED', `para-${dwellParagraphId.current}`, {
              wpm,
              word_count: wordCount,
              time_on_para_s: Math.round(timeOnPara),
            })
          }
          delete viewportEnterTimes.current[dwellParagraphId.current]
        }

        // Record enter time for new paragraph
        viewportEnterTimes.current[paraId] = now
        dwellParagraphId.current = paraId
        dwellStartTime.current = now
      }

      // FIX: raised HIGH_DWELL timer to 90 s — 45 s is normal slow reading;
      // 90 s with no movement is a genuine "stuck" signal.
      // Also reports actual duration rather than hardcoded value.
      dwellTimer.current = setTimeout(() => {
        const actualDuration = Math.round((Date.now() - dwellStartTime.current) / 1000)
        log('HIGH_DWELL', `para-${paraId}`, {
          duration_s: actualDuration,
          para_id: paraId,
        })
      }, 90000)
    }
  }, [log])

  // ── 2. RAPID_MOUSE ──────────────────────────────────────────────────────────
  const handleMouseMove = useCallback(
    (e) => {
      lastInputTime.current = Date.now()
      const now = Date.now()
      const dt = now - lastMouseTime.current

      if (dt > 80) {
        const dx = e.clientX - lastMouseX.current
        const dy = e.clientY - lastMouseY.current
        const dist = Math.sqrt(dx * dx + dy * dy)
        const velocity = dist / (dt / 1000)

        if (velocity > 800) {
          // Erratic movement detected — track how long it has been sustained
          if (!rapidMouseSince.current) {
            rapidMouseSince.current = now
          } else if (now - rapidMouseSince.current > 1500) {
            // More than 1.5 seconds of sustained erratic movement
            log('RAPID_MOUSE', 'window', {
              velocity: Math.round(velocity),
              duration_s: Math.round((now - rapidMouseSince.current) / 1000),
            })
            rapidMouseSince.current = null // Reset after logging
          }
        } else {
          rapidMouseSince.current = null // Reset if movement calmed
        }

        lastMouseX.current = e.clientX
        lastMouseY.current = e.clientY
        lastMouseTime.current = now
      }
    },
    [log]
  )

  // ── 3. TAB_BLUR / TAB_FOCUS ──────────────────────────────────────────────────
  // FIX: TAB_BLUR now stores blur timestamp for server-side off_task_duration_s
  // computation. TAB_FOCUS is now explicitly handled (was silently ignored by backend).
  const handleVisibilityChange = useCallback(() => {
    if (document.hidden) {
      const hiddenAt = new Date().toISOString()
      log('TAB_BLUR', 'window', { hidden_at: hiddenAt })
    } else {
      log('TAB_FOCUS', 'window', { returned_at: new Date().toISOString() })
    }
  }, [log])

  // ── 5. TEXT_SELECT ──────────────────────────────────────────────────────────
  const handleSelectionChange = useCallback(() => {
    lastInputTime.current = Date.now()
    const selection = window.getSelection()
    if (selection && selection.toString().trim().length > 20) {
      log('TEXT_SELECT', 'doc-viewer', {
        length: selection.toString().length,
        snippet: selection.toString().slice(0, 60),
      })
    }
  }, [log])

  // ── Track last click time (to differentiate erratic mouse from clicking) ─────
  const handleClick = useCallback(() => {
    lastInputTime.current = Date.now()
    lastClickTime.current = Date.now()
    rapidMouseSince.current = null
  }, [])

  // ── 8. IDLE detection — runs every 30s, triggers after 90s no input ──────────
  useEffect(() => {
    const idleCheck = setInterval(() => {
      const idleDuration = (Date.now() - lastInputTime.current) / 1000
      if (idleDuration > 90) {
        log('IDLE', 'window', { idle_s: Math.round(idleDuration) })
        lastInputTime.current = Date.now() // Reset so we log once per cycle
      }
    }, 30000)
    return () => clearInterval(idleCheck)
  }, [log])

  // ── Mount all listeners ──────────────────────────────────────────────────────
  useEffect(() => {
    window.addEventListener('scroll', handleScroll, { passive: true })
    window.addEventListener('mousemove', handleMouseMove, { passive: true })
    window.addEventListener('click', handleClick)
    document.addEventListener('visibilitychange', handleVisibilityChange)
    document.addEventListener('selectionchange', handleSelectionChange)

    // 10-second batch flush
    batchTimer.current = setInterval(flush, 10000)

    return () => {
      window.removeEventListener('scroll', handleScroll)
      window.removeEventListener('mousemove', handleMouseMove)
      window.removeEventListener('click', handleClick)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      document.removeEventListener('selectionchange', handleSelectionChange)
      clearInterval(batchTimer.current)
      clearTimeout(dwellTimer.current)
      flush() // Final flush on unmount
    }
  }, [handleScroll, handleMouseMove, handleClick, handleVisibilityChange, handleSelectionChange, flush])

  return { sessionId: SESSION_ID, eventCount: eventBatch.current.length }
}
