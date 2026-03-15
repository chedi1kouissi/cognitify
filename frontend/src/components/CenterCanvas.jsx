import React, { useEffect, useState, useRef } from 'react'
import { FileText, Sparkles, Loader2, RefreshCw } from 'lucide-react'
import { ragApi } from '../services/api'
import toast from 'react-hot-toast'

/**
 * CenterCanvas — Main Document Reading Panel
 *
 * Renders the document content paragraph by paragraph, with:
 *   - data-para-id attributes for the behavior tracker's dwell detection
 *   - Auto-summary on new document load
 *   - Blur effect when pendingQuiz is set (intervention state)
 *
 * Props:
 *   activeDoc    — name of the active PDF
 *   isBlurred    — boolean — blur content when quiz modal is active
 *   cognitiveState — for state-aware UI hints
 *   onSummaryLoaded — callback(summaryText)
 */
export default function CenterCanvas({ activeDoc, isBlurred, cognitiveState, onSummaryLoaded }) {
  const [summary, setSummary] = useState('')
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [question, setQuestion] = useState('')
  const viewerRef = useRef(null)

  // Auto-fetch summary when a new document is selected
  useEffect(() => {
    if (!activeDoc) {
      setSummary('')
      return
    }

    const fetchSummary = async () => {
      setSummaryLoading(true)
      setSummary('')
      try {
        const data = await ragApi.summarize(
          `Summarize the key topics in ${activeDoc}`,
          'detailed'
        )
        const text = data.summary || data.response || data.result || JSON.stringify(data)
        setSummary(text)
        onSummaryLoaded?.(text)
      } catch (err) {
        const msg = err.response?.data?.error || 'Could not fetch summary from RAG pipeline.'
        toast.error(msg)
        setSummary('⚠️ Could not load summary. Make sure the RAG pipeline is running on port 5001.')
      } finally {
        setSummaryLoading(false)
      }
    }

    fetchSummary()
  }, [activeDoc])

  // Split summary into paragraphs for paragraph-level dwell tracking
  const paragraphs = summary
    ? summary
        .split(/\n\n+/)
        .map((p) => p.trim())
        .filter((p) => p.length > 0)
    : []

  // State-aware hint in header
  const stateHints = {
    CONFUSION: '💡 You seem stuck. Try asking the AI Tutor on the right for clarification.',
    FATIGUE:   '😴 You seem tired. Consider taking a short break.',
    SKIMMING:  '⚡ You\'re moving fast! A quick check is coming to reinforce the key ideas.',
    DEEP_WORK: '🎯 Deep Work detected — you\'re in the zone!',
  }

  return (
    <main className="center-canvas">
      {/* Canvas Header */}
      <div className="canvas-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flex: 1, minWidth: 0 }}>
          <FileText size={16} color="var(--accent)" style={{ flexShrink: 0 }} />
          <span className="canvas-title">
            {activeDoc || 'No document selected'}
          </span>
        </div>

        {/* State hint pill */}
        {cognitiveState && stateHints[cognitiveState] && (
          <div style={{
            fontSize: '0.75rem',
            color: 'var(--text-secondary)',
            background: 'var(--bg-input)',
            border: '1px solid var(--border)',
            borderRadius: 99,
            padding: '4px 12px',
            whiteSpace: 'nowrap',
            maxWidth: 300,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}>
            {stateHints[cognitiveState]}
          </div>
        )}

        {/* Refresh summary button */}
        {activeDoc && (
          <button
            className="btn-ghost"
            onClick={() => {
              setSummary('')
              setSummaryLoading(true)
              ragApi.summarize(`Summarize the key topics in ${activeDoc}`, 'detailed')
                .then((d) => setSummary(d.summary || d.response || d.result || JSON.stringify(d)))
                .catch(() => setSummary('⚠️ Summary failed.'))
                .finally(() => setSummaryLoading(false))
            }}
            title="Refresh summary"
            style={{ flexShrink: 0 }}
          >
            <RefreshCw size={14} />
          </button>
        )}
      </div>

      {/* Document Viewer */}
      <div
        id="doc-viewer"
        ref={viewerRef}
        className={`doc-viewer ${isBlurred ? 'blurred' : ''}`}
      >
        {!activeDoc && (
          <div className="canvas-empty">
            <div className="canvas-empty-icon">
              <Sparkles size={32} />
            </div>
            <h2>Your document will appear here</h2>
            <p>Upload a PDF from the left sidebar to get started.<br />
              The AI will summarize it instantly and you can read or ask questions.</p>
          </div>
        )}

        {activeDoc && summaryLoading && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, padding: '8px 0' }}>
            {/* Summary card skeleton */}
            <div style={{
              background: 'var(--accent-light)',
              border: '1px solid #c7d2fe',
              borderRadius: 'var(--radius-lg)',
              padding: 20,
              marginBottom: 12,
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
                <Loader2 size={14} color="var(--accent)" style={{ animation: 'spin 1s linear infinite' }} />
                <span style={{ fontSize: '0.85rem', color: 'var(--accent)', fontWeight: 600 }}>
                  Generating summary…
                </span>
              </div>
              {[100, 90, 95, 75, 85].map((w, i) => (
                <div key={i} className="skeleton" style={{ width: `${w}%`, marginBottom: 10, height: i === 0 ? 18 : 14 }} />
              ))}
            </div>
            {/* Paragraph skeletons */}
            {[1,2,3,4].map((i) => (
              <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div className="skeleton" style={{ width: '100%' }} />
                <div className="skeleton" style={{ width: '92%' }} />
                <div className="skeleton" style={{ width: '78%' }} />
              </div>
            ))}
          </div>
        )}

        {activeDoc && !summaryLoading && summary && (
          <>
            {/* Summary Card */}
            <div className="summary-card">
              <div className="summary-card-header">
                <Sparkles size={14} />
                AI Summary
              </div>
              <p>{paragraphs[0] || summary}</p>
            </div>

            {/* Paragraphs — each tagged with data-para-id for behavior tracking */}
            {paragraphs.slice(1).map((para, i) => (
              <p
                key={i}
                data-para-id={`para-${i}`}
                className="doc-paragraph"
              >
                {para}
              </p>
            ))}

            {/* If no split paragraphs, show full content */}
            {paragraphs.length <= 1 && (
              <p data-para-id="para-0" className="doc-paragraph" style={{ lineHeight: 1.9 }}>
                {summary}
              </p>
            )}
          </>
        )}
      </div>
    </main>
  )
}
