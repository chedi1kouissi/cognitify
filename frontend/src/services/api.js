/**
 * API Service Layer
 * Connects to:
 *  - Psychology Engine at /psy (proxied to localhost:5000)
 *  - RAG Pipeline at /rag (proxied to localhost:5001)
 */
import axios from 'axios'

// ── RAG Pipeline (/rag → localhost:5001) ──────────────────────────────────────

export const ragApi = {
  /**
   * Ingest a PDF into the RAG vector store.
   * @param {File} file - The PDF File object
   * @param {Function} onProgress - Optional upload progress callback
   */
  async ingest(file, onProgress) {
    const formData = new FormData()
    formData.append('file', file)
    const res = await axios.post('/rag/ingest', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress
        ? (e) => onProgress(Math.round((e.loaded * 100) / e.total))
        : undefined,
    })
    return res.data
  },

  /**
   * Ask a question using the RAG pipeline.
   * @param {string} question
   * @returns {Promise<{ answer: string }>}
   */
  async ask(question) {
    const res = await axios.post('/rag/ask', { question })
    return res.data
  },

  /**
   * Summarize the ingested document(s).
   * @param {string} query - Optional focus query
   * @param {string} detail - 'concise' | 'detailed'
   * @returns {Promise<{ summary: string }>}
   */
  async summarize(query = 'Summarize the key topics in this document', detail = 'concise') {
    const res = await axios.post('/rag/summarize', { query, detail_level: detail })
    return res.data
  },

  /**
   * Generate a quiz on a given topic.
   * @param {string} topic
   * @param {number} num_questions
   * @returns {Promise<{ quiz: string }>}
   */
  async generateQuiz(topic = 'the main topics', num_questions = 1) {
    const res = await axios.post('/rag/quiz', { topic, num_questions })
    return res.data
  },

  /**
   * Poll for the latest pending intervention from the agent loop.
   * The RAG listener exposes this after the Psychology Engine calls it.
   * @returns {Promise<{ intervention: string|null, quiz: any|null }>}
   */
  async getLatestIntervention() {
    const res = await axios.get('/rag/mcp/latest_intervention')
    return res.data
  },
}

// ── Psychology Engine (/psy → localhost:5000) ─────────────────────────────────

export const psyApi = {
  /**
   * Send a batch of behavioral events to the Psychology Engine.
   * @param {string} sessionId
   * @param {Array} events
   */
  async sendEventBatch(sessionId, events) {
    const res = await axios.post('/psy/api/events/batch', {
      session_id: sessionId,
      events,
    })
    return res.data
  },

  /**
   * Get the latest cognitive state from the Psychology Engine.
   * @returns {Promise<{ cognitive_state: string, reasoning: string, confidence: number }>}
   */
  async getStatus() {
    const res = await axios.get('/psy/api/status')
    return res.data
  },

  /**
   * Health check for the Psychology Engine.
   */
  async health() {
    const res = await axios.get('/psy/api/health')
    return res.data
  },
}
