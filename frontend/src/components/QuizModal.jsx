import React, { useState } from 'react'
import { Zap, CheckCircle, XCircle, X } from 'lucide-react'

/**
 * QuizModal — Intervention overlay triggered when Psychology Engine detects SKIMMING.
 * Blurs the center canvas behind it and forces the user to answer before continuing.
 *
 * Props:
 *   quiz    — { question, options: string[], answer: string, explanation: string }
 *   onClose — callback when user completes the quiz (or dismisses after answering)
 */
export default function QuizModal({ quiz, onClose }) {
  const [selected, setSelected] = useState(null)
  const [submitted, setSubmitted] = useState(false)

  if (!quiz) return null

  // The answer field from the LLM is typically just the letter: "A", "B", etc.
  // options are like ["A) ...", "B) ...", ...]
  const correctLetter = quiz.answer?.trim().toUpperCase() || 'A'

  const handleSelect = (option) => {
    if (submitted) return
    setSelected(option)
  }

  const handleSubmit = () => {
    if (!selected) return
    setSubmitted(true)
  }

  const getOptionClass = (option) => {
    const letter = option.trim()[0].toUpperCase()
    if (!submitted) return selected === option ? 'quiz-option selected' : 'quiz-option'
    if (letter === correctLetter) return 'quiz-option correct'
    if (selected === option) return 'quiz-option incorrect'
    return 'quiz-option'
  }

  const isCorrect = submitted && selected?.trim()[0].toUpperCase() === correctLetter

  return (
    <div className="modal-backdrop">
      <div className="modal-card">
        {/* Header */}
        <div className="modal-header">
          <div className="modal-icon">
            <Zap size={22} />
          </div>
          <div>
            <div className="modal-title">Quick Knowledge Check</div>
            <div className="modal-subtitle">
              You seem to be skimming — let's make sure the key ideas are landing!
            </div>
          </div>
        </div>

        {/* Question */}
        <div className="quiz-question">{quiz.question}</div>

        {/* Options */}
        <div className="quiz-options">
          {(quiz.options || []).map((option, i) => (
            <button
              key={i}
              className={getOptionClass(option)}
              onClick={() => handleSelect(option)}
            >
              {option}
            </button>
          ))}
        </div>

        {/* Feedback */}
        {submitted && (
          <div className="quiz-explanation">
            {isCorrect ? (
              <span style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--success)', fontWeight: 600, marginBottom: 6 }}>
                <CheckCircle size={16} /> Correct! Well done.
              </span>
            ) : (
              <span style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--danger)', fontWeight: 600, marginBottom: 6 }}>
                <XCircle size={16} /> Not quite — the answer was {correctLetter}.
              </span>
            )}
            {quiz.explanation && <p style={{ marginTop: 4 }}>{quiz.explanation}</p>}
          </div>
        )}

        {/* Actions */}
        <div style={{ display: 'flex', gap: 8 }}>
          {!submitted ? (
            <button
              className="btn-primary"
              onClick={handleSubmit}
              disabled={!selected}
              style={{ flex: 1 }}
            >
              Submit Answer
            </button>
          ) : (
            <button className="btn-primary" onClick={onClose} style={{ flex: 1 }}>
              Continue Reading
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
