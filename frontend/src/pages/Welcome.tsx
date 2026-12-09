import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, FileText, Loader2, PencilLine, UploadCloud } from 'lucide-react'
import { api, ApiError } from '../api/client'
import type { ProfileSummary } from '../types/api'
import { tiltProps } from '../components/jobs/tilt'

const ACCEPT = '.pdf,.docx,.txt,.md,.rtf,.png,.jpg,.jpeg,.webp'
const MAX_BYTES = 10 * 1024 * 1024

export function Welcome() {
  const navigate = useNavigate()
  const fileInput = useRef<HTMLInputElement>(null)
  const [parsing, setParsing] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [dragOver, setDragOver] = useState(false)
  const [profile, setProfile] = useState<ProfileSummary | null>(null)

  useEffect(() => {
    api
      .listProfiles()
      .then((list) => setProfile(list[0] ?? null))
      .catch(() => setProfile(null))
  }, [])

  async function handleFile(file: File | undefined) {
    if (!file) return
    setError(null)
    if (file.size > MAX_BYTES) {
      setError('The file is larger than 10 MB. Please upload a smaller resume.')
      return
    }
    if (/\.doc$/i.test(file.name)) {
      setError('Old Word (.doc) files cannot be read. Save it as .docx or PDF and upload again.')
      return
    }
    setParsing(file.name)
    try {
      const result = await api.parseResume(file)
      navigate('/profile', { state: { fill: result.fill, fileName: file.name } })
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : 'Could not read the resume. Please try again.')
    } finally {
      setParsing(null)
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="text-center">
        <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900">Welcome to Job Radar</h1>
        <p className="mt-3 text-base text-slate-600">
          Set up your profile once and we match you with jobs you are eligible for. How would you like to start?
        </p>
      </div>

      <div className="mt-10 grid gap-5 sm:grid-cols-2">
        {/* Option 1: upload resume */}
        <div
          role="button"
          tabIndex={0}
          onClick={() => !parsing && fileInput.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !parsing) fileInput.current?.click()
          }}
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            if (!parsing) handleFile(e.dataTransfer.files?.[0])
          }}
          {...tiltProps}
          className={`card-3d group rounded-xl p-6 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 ${
            dragOver ? '!border-indigo-400 !bg-indigo-50/40' : ''
          }`}
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            {parsing ? <Loader2 className="h-5 w-5 animate-spin" /> : <UploadCloud className="h-5 w-5" />}
          </div>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">Fill with your resume</h2>
          <p className="mt-1.5 text-sm text-slate-600">
            Upload your resume and we fill the form for you. You can check and edit every field before saving.
          </p>
          <p className="mt-3 text-xs text-slate-500">PDF, DOCX or TXT · up to 10 MB</p>
          <div className="mt-5">
            {parsing ? (
              <span className="inline-flex items-center gap-2 text-sm font-medium text-indigo-700">
                <FileText className="h-4 w-4" />
                Reading {parsing}…
              </span>
            ) : (
              <span className="btn-accent">
                <UploadCloud className="h-4 w-4" />
                Upload resume
              </span>
            )}
          </div>
          <input
            ref={fileInput}
            type="file"
            accept={ACCEPT}
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
        </div>

        {/* Option 2: manual */}
        <button
          type="button"
          onClick={() => navigate('/profile', { state: { manual: true } })}
          disabled={Boolean(parsing)}
          {...tiltProps}
          className="card-3d group rounded-xl p-6 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-300 disabled:opacity-60"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-700">
            <PencilLine className="h-5 w-5" />
          </div>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">Fill manually</h2>
          <p className="mt-1.5 text-sm text-slate-600">
            No resume at hand? Enter your details step by step. It takes about five minutes.
          </p>
          <p className="mt-3 text-xs text-slate-500">You can upload a resume later to fill the rest.</p>
          <div className="mt-5">
            <span className="btn-secondary">
              Start filling
              <ArrowRight className="h-4 w-4" />
            </span>
          </div>
        </button>
      </div>

      {error && (
        <div className="mt-5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800" role="alert">
          {error}
        </div>
      )}

      {profile?.has_form && (
        <div className="mt-8 text-center text-sm text-slate-600">
          You already have a saved profile.{' '}
          <button type="button" className="font-medium text-indigo-700 hover:underline" onClick={() => navigate('/profile')}>
            Continue editing it
          </button>
        </div>
      )}
    </div>
  )
}
