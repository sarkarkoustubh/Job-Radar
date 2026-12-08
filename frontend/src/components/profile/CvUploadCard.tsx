import { useRef, useState } from 'react'
import { FileText, UploadCloud } from 'lucide-react'

interface CvUploadCardProps {
  cvFilename: string | null
  uploading: boolean
  onFile: (file: File) => void
}

/** Drag-and-drop / click-to-upload card for a CV (PDF, DOCX, TXT). */
export function CvUploadCard({ cvFilename, uploading, onFile }: CvUploadCardProps) {
  const [dragOver, setDragOver] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  return (
    <div className="card p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Upload Your CV</h2>
          <p className="text-xs text-slate-500">
            Supports PDF, DOCX, or TXT — extracted values populate the form below for your
            confirmation
          </p>
        </div>
        {cvFilename && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
            <FileText className="h-3.5 w-3.5" />
            Loaded: {cvFilename}
          </span>
        )}
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          const file = e.dataTransfer.files?.[0]
          if (file) onFile(file)
        }}
        onClick={() => fileInputRef.current?.click()}
        className={`cursor-pointer rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
          dragOver
            ? 'border-indigo-500 bg-indigo-50/70'
            : 'border-slate-300 bg-slate-50/70 hover:border-indigo-400'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) onFile(file)
            e.target.value = ''
          }}
        />
        <UploadCloud className="mx-auto h-7 w-7 text-indigo-500 mb-2" />
        <div className="text-sm font-medium text-slate-900">
          {uploading ? 'Parsing CV...' : 'Drop your CV (PDF / DOCX / TXT) or click to upload'}
        </div>
      </div>
    </div>
  )
}
