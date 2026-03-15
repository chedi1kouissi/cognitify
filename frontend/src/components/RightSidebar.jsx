import React, { useState, useRef, useEffect } from 'react'
import { Send, MessageSquare, Brain, RefreshCw, Sparkles } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { ragApi, psyApi } from '../services/api'
import toast from 'react-hot-toast'

const COGNITIVE_LABELS = {
  DEEP_WORK: '🟢 Deep Work',
  SKIMMING:  '🟡 Skimming',
  CONFUSION: '🟠 Confusion',
  FATIGUE:   '🔴 Fatigue',
  UNKNOWN:   '⚪ Monitoring…',
  CONNECTING: '⚪ Connecting…',
}

/**
 * RightSidebar — RAG Chat Panel + Cognitive State Badge
 *
 * Props:
 *   activeDoc      — name of the active PDF document
 *   cognitiveState — current state string from the psychology engine
 */
export default function RightSidebar({ activeDoc, cognitiveState }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [psyStatus, setPsyStatus] = useState({ reasoning: '' })
  const messagesEndRef = useRef(null)

  // Auto-scroll to bottom of messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Fetch psychology engine reasoning for the tooltip
  useEffect(() => {
    const poll = async () => {
      try {
        const data = await psyApi.getStatus()
        setPsyStatus(data)
      } catch {
        // silent — backend may not be up yet
      }
    }
    poll()
    const interval = setInterval(poll, 20000)
    return () => clearInterval(interval)
  }, [])

  const sendMessage = async () => {
    const question = input.trim()
    if (!question || loading) return

    if (!activeDoc) {
      toast.error('Please select a document first.')
      return
    }

    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: question }])
    setLoading(true)

    try {
      const data = await ragApi.ask(question)
      const answer = data.answer || data.response || data.result || JSON.stringify(data)
      setMessages((prev) => [...prev, { role: 'assistant', content: answer }])
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not connect to RAG pipeline (port 5001).'
      setMessages((prev) => [...prev, { role: 'assistant', content: `⚠️ ${msg}`, isError: true }])
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const handleSuggestedQuestion = (q) => {
    setInput(q)
  }

  const suggestedQuestions = [
    'What are the key concepts?',
    'Summarize the main ideas',
    'What should I focus on?',
  ]

  return (
    <aside className="right-sidebar">
      {/* Header */}
      <div className="panel-header" style={{ borderRight: 'none' }}>
        <span className="panel-icon"><MessageSquare size={16} /></span>
        <h2 style={{ flex: 1 }}>AI Tutor</h2>
        {/* Cognitive State Badge */}
        <div
          className={`cognitive-badge ${cognitiveState || 'UNKNOWN'}`}
          title={psyStatus?.reasoning || 'Waiting for psychology engine data…'}
        >
          <Brain size={11} />
          {COGNITIVE_LABELS[cognitiveState] || COGNITIVE_LABELS.CONNECTING}
        </div>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty">
            <Sparkles size={32} color="var(--accent)" />
            <div>
              <strong>Ask me anything</strong>
              <p style={{ marginTop: 6 }}>
                {activeDoc
                  ? `Questions about "${activeDoc}"`
                  : 'Upload a PDF first, then ask questions about it here.'}
              </p>
            </div>
            {activeDoc && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%', marginTop: 4 }}>
                {suggestedQuestions.map((q) => (
                  <button
                    key={q}
                    className="btn-ghost"
                    onClick={() => handleSuggestedQuestion(q)}
                    style={{ textAlign: 'left', border: '1px solid var(--border)' }}
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className={`chat-bubble ${msg.role} ${msg.isError ? 'error' : ''}`}>
              {msg.role === 'assistant' ? (
                <ReactMarkdown>{msg.content}</ReactMarkdown>
              ) : (
                msg.content
              )}
            </div>
          ))
        )}

        {loading && (
          <div className="chat-bubble loading">
            <div className="typing-dots">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="chat-input-area">
        <div className="chat-input-row">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={activeDoc ? 'Ask a question about this document…' : 'Upload a PDF to begin…'}
            disabled={!activeDoc || loading}
            rows={1}
            style={{ resize: 'none' }}
          />
          <button
            className="chat-send-btn"
            onClick={sendMessage}
            disabled={!input.trim() || !activeDoc || loading}
          >
            {loading ? <RefreshCw size={16} style={{ animation: 'spin 1s linear infinite' }} /> : <Send size={16} />}
          </button>
        </div>
      </div>
    </aside>
  )
}
