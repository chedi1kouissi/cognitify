import React, { useRef, useState } from 'react'
import { FileText, Upload, Loader2, BookOpen } from 'lucide-react'
import { ragApi } from '../services/api'
import toast from 'react-hot-toast'

/**
 * LeftSidebar — PDF Upload + Document List
 *
 * Props:
 *   documents    — array of { name, size, uploadedAt, active }
 *   onDocAdded   — callback(doc) when a new doc is successfully ingested
 *   onDocSelect  — callback(docName) when user clicks a doc
 *   activeDoc    — currently selected doc name
 */
export default function LeftSidebar({ documents, onDocAdded, onDocSelect, activeDoc }) {
  const fileInputRef = useRef(null)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [dragover, setDragover] = useState(false)

  const handleFile = async (file) => {
    if (!file || file.type !== 'application/pdf') {
      toast.error('Please upload a PDF file.')
      return
    }
    setUploading(true)
    setProgress(0)
    const toastId = toast.loading(`Ingesting "${file.name}"…`)
    try {
      await ragApi.ingest(file, setProgress)
      const doc = {
        name: file.name,
        size: file.size,
        uploadedAt: new Date().toISOString(),
      }
      onDocAdded(doc)
      toast.success(`"${file.name}" ingested and ready!`, { id: toastId })
    } catch (err) {
      const msg = err.response?.data?.error || err.message || 'Ingest failed'
      toast.error(`Ingest failed: ${msg}`, { id: toastId })
    } finally {
      setUploading(false)
      setProgress(0)
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragover(false)
    const file = e.dataTransfer.files[0]
    handleFile(file)
  }

  const formatSize = (bytes) => {
    if (!bytes) return ''
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / 1048576).toFixed(1)} MB`
  }

  return (
    <aside className="panel left-sidebar">
      {/* Header */}
      <div className="panel-header">
        <span className="panel-icon"><BookOpen size={16} /></span>
        <h2>Sources</h2>
      </div>

      <div className="panel-body">
        {/* Drop Zone */}
        <div
          className={`drop-zone ${dragover ? 'dragover' : ''}`}
          onClick={() => !uploading && fileInputRef.current?.click()}
          onDrop={handleDrop}
          onDragOver={(e) => { e.preventDefault(); setDragover(true) }}
          onDragLeave={() => setDragover(false)}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="application/pdf"
            style={{ display: 'none' }}
            onChange={(e) => handleFile(e.target.files[0])}
          />
          <div className="drop-icon" style={{ margin: '0 auto 10px', display: 'flex', justifyContent: 'center' }}>
            {uploading
              ? <Loader2 size={28} style={{ animation: 'spin 1s linear infinite' }} />
              : <Upload size={28} />
            }
          </div>
          {uploading ? (
            <>
              <p>Uploading & ingesting…</p>
              <div className="progress-bar" style={{ marginTop: 10 }}>
                <div className="progress-fill" style={{ width: `${progress}%` }} />
              </div>
            </>
          ) : (
            <p><strong>Click or drag a PDF</strong><br />to add it as a source</p>
          )}
        </div>

        {/* Document List */}
        {documents.length > 0 && (
          <ul className="doc-list" style={{ marginTop: 16 }}>
            {documents.map((doc) => (
              <li
                key={doc.name}
                className={`doc-item ${activeDoc === doc.name ? 'active' : ''}`}
                onClick={() => onDocSelect(doc.name)}
              >
                <span className="doc-item-icon"><FileText size={16} /></span>
                <div className="doc-item-info">
                  <div className="doc-item-name" title={doc.name}>{doc.name}</div>
                  <div className="doc-item-meta">
                    {formatSize(doc.size)} · {new Date(doc.uploadedAt).toLocaleDateString()}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}

        {documents.length === 0 && !uploading && (
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', textAlign: 'center', marginTop: 20 }}>
            No documents yet. Upload a PDF to get started.
          </p>
        )}
      </div>

      {/* Footer branding */}
      <div style={{ padding: '12px 16px', borderTop: '1px solid var(--border)', flexShrink: 0 }}>
        <p style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textAlign: 'center' }}>
          Adaptive Cognitive TutorVision
        </p>
      </div>
    </aside>
  )
}
