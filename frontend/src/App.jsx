import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Toaster } from 'react-hot-toast'
import toast from 'react-hot-toast'

import LeftSidebar from './components/LeftSidebar'
import CenterCanvas from './components/CenterCanvas'
import RightSidebar from './components/RightSidebar'
import QuizModal from './components/QuizModal'

import { useBehaviorTracker } from './hooks/useBehaviorTracker'
import { ragApi, psyApi } from './services/api'

/**
 * App — Root Orchestrator
 *
 * Manages global state:
 *  - documents list
 *  - active document
 *  - cognitive state (from psychology engine polling)
 *  - relax mode (dark theme intervention)
 *  - pending quiz (quiz intervention from RAG listener)
 *
 * Intervention polling every 15s hits:
 *  - GET /psy/api/status → cognitive state badge
 *  - GET /rag/mcp/latest_intervention → quiz modal trigger
 */
export default function App() {
  const canvasRef = useRef(null)

  // ── Documents ──────────────────────────────────────────────────────────────
  const [documents, setDocuments] = useState([])
  const [activeDoc, setActiveDoc] = useState(null)

  // ── Cognitive / Intervention State ─────────────────────────────────────────
  const [cognitiveState, setCognitiveState] = useState('CONNECTING')
  const [pendingQuiz, setPendingQuiz] = useState(null)
  const [isRelaxMode, setIsRelaxMode] = useState(false)
  const [isPreservationMode, setIsPreservationMode] = useState(false)
  const lastInterventionId = useRef(null) // prevent duplicate modals

  // ── Behavior Tracker — mounts all 8 event listeners ───────────────────────
  useBehaviorTracker(canvasRef)

  // ── Apply / remove relax mode body class ──────────────────────────────────
  useEffect(() => {
    if (isRelaxMode) document.body.classList.add('relax-mode')
    else document.body.classList.remove('relax-mode')
  }, [isRelaxMode])

  // ── Preservation Mode — hides sidebars during DEEP_WORK; resets on input ──
  useEffect(() => {
    if (isPreservationMode) {
      document.body.classList.add('preservation-mode')
      const reset = () => setIsPreservationMode(false)
      window.addEventListener('scroll', reset, { once: true })
      window.addEventListener('click', reset, { once: true })
    } else {
      document.body.classList.remove('preservation-mode')
    }
  }, [isPreservationMode])


  // ── Handle new document ingested ──────────────────────────────────────────
  const handleDocAdded = useCallback((doc) => {
    setDocuments((prev) => {
      // Replace if already exists, otherwise prepend
      const filtered = prev.filter((d) => d.name !== doc.name)
      return [doc, ...filtered]
    })
    setActiveDoc(doc.name)
  }, [])

  // ── Handle document selection ─────────────────────────────────────────────
  const handleDocSelect = useCallback((docName) => {
    setActiveDoc(docName)
  }, [])

  // ── Dismiss quiz modal ─────────────────────────────────────────────────────
  const handleQuizClose = useCallback(() => {
    setPendingQuiz(null)
    toast.success('Good work! Back to reading.', { icon: '📖' })
  }, [])

  // ── Intervention Polling Loop (every 15 seconds) ───────────────────────────
  useEffect(() => {
    let mounted = true

    const pollStatus = async () => {
      // 1) Psychology Engine → cognitive state
      try {
        const psyData = await psyApi.getStatus()
        if (mounted && psyData?.cognitive_state) {
          const newState = psyData.cognitive_state.toUpperCase()
          setCognitiveState(newState)

          // Apply relax mode automatically on FATIGUE
          if (newState === 'FATIGUE' && !isRelaxMode) {
            setIsRelaxMode(true)
            toast('😴 Focus mode activated — reducing visual noise.', {
              icon: '🌙',
              duration: 4000,
            })
          }
        }
      } catch {
        // Psychology engine may not be running yet
        if (mounted) setCognitiveState('CONNECTING')
      }

      // 2) RAG Listener → pending intervention (quiz from SKIMMING detection)
      try {
        const ragData = await ragApi.getLatestIntervention()

        if (mounted && ragData?.intervention) {
          const { intervention, quiz, intervention_id } = ragData

          // Only process new interventions
          if (intervention_id && intervention_id === lastInterventionId.current) return
          lastInterventionId.current = intervention_id

          if (intervention === 'knowledge_check' && quiz) {
            // Parse quiz if it came as a string (LLM returns JSON string)
            let parsedQuiz = quiz
            if (typeof quiz === 'string') {
              try {
                let cleanStr = quiz.trim()
                if (cleanStr.startsWith('```')) {
                  cleanStr = cleanStr.replace(/^```[a-z]*\n/, '').replace(/\n```$/, '')
                }
                const arr = JSON.parse(cleanStr)
                parsedQuiz = Array.isArray(arr) ? arr[0] : arr
              } catch (e) {
                console.error("Quiz Parse Error", e)
                parsedQuiz = { question: quiz, options: [], answer: '' }
              }
            }
            if (Array.isArray(parsedQuiz)) parsedQuiz = parsedQuiz[0]
            setPendingQuiz(parsedQuiz)
            toast('⚡ Knowledge check triggered by your activity!', {
              duration: 3000, icon: '🧠',
            })
          }

          if (intervention === 'relax_mode' || intervention === 'pomodoro_break') {
            setIsRelaxMode(true)
            const payload = quiz // quiz field holds the pomodoro payload
            const mins = payload?.session_minutes ?? ''
            toast(
              `😴 Time for a 5-min break${mins ? ` — you've been studying for ${mins} minutes` : ''}!`,
              { duration: 8000, icon: '☕' }
            )
          }

          if (intervention === 'summarize_on_dwell' && quiz) {
            // 'In a Nutshell' — 1-sentence simplification as a toast
            toast(`💡 In a nutshell: ${quiz}`, { duration: 10000, icon: '💡' })
          }

          if (intervention === 'reengage' && quiz) {
            // Welcome Back re-engagement
            const { welcome_back, focus_goal, away_minutes } = quiz
            toast(
              `👋 Welcome back${away_minutes > 0 ? ` (away ${away_minutes} min)` : ''}! ${welcome_back || ''} — Goal: ${focus_goal}`,
              { duration: 10000, icon: '🔄' }
            )
          }

          if (intervention === 'preservation_mode') {
            setIsPreservationMode(true)
          }
        }
      } catch {
        // RAG listener may not be running yet
      }
    }

    // Run immediately, then every 15 seconds
    pollStatus()
    const interval = setInterval(pollStatus, 15000)

    return () => {
      mounted = false
      clearInterval(interval)
    }
  }, [isRelaxMode])

  return (
    <>
      <Toaster
        position="top-center"
        toastOptions={{
          className: 'react-hot-toast',
          style: {
            background: 'var(--bg-card)',
            color: 'var(--text-primary)',
            border: '1px solid var(--border)',
            boxShadow: 'var(--shadow)',
          },
        }}
      />

      {/* Quiz Intervention Modal */}
      {pendingQuiz && (
        <QuizModal quiz={pendingQuiz} onClose={handleQuizClose} />
      )}

      {/* 3-Panel Layout */}
      <div className="app-layout">
        {/* Left: Sources */}
        <LeftSidebar
          documents={documents}
          onDocAdded={handleDocAdded}
          onDocSelect={handleDocSelect}
          activeDoc={activeDoc}
        />

        {/* Center: Document Reader */}
        <CenterCanvas
          activeDoc={activeDoc}
          isBlurred={!!pendingQuiz}
          cognitiveState={cognitiveState}
        />

        {/* Right: AI Chat */}
        <RightSidebar
          activeDoc={activeDoc}
          cognitiveState={cognitiveState}
        />
      </div>
    </>
  )
}
