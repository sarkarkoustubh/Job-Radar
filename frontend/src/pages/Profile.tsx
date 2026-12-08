import React, { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Plus, Save } from 'lucide-react'
import { api } from '../api/client'
import { CvUploadCard } from '../components/profile/CvUploadCard'
import { MatchModeSelector } from '../components/profile/MatchModeSelector'
import { ProfileSwitcher } from '../components/profile/ProfileSwitcher'
import { WhatIWantCard } from '../components/profile/WhatIWantCard'
import { WhoIAmCard } from '../components/profile/WhoIAmCard'
import { useApp } from '../context/AppContext'
import type { MatchMode, ProfileWhatIWant, ProfileWhoIAm } from '../types/api'

const DEFAULT_WHO: ProfileWhoIAm = {
  highest_degree: 'M.Sc.',
  degrees: ['B.Sc.', 'M.Sc.'],
  subjects: ['Mathematics'],
  marks_percent: 65,
  exams: ['NET', 'GATE'],
  has_phd: false,
  experience_years: 0,
  dob: null,
  age_years: 25,
  category: 'UR',
  is_pwbd: false,
  skills: [],
}

const DEFAULT_WANT: ProfileWhatIWant = {
  job_types: [],
  preferred_states: [],
  min_pay_level: null,
  keywords: [],
}

export function Profile() {
  const {
    profiles,
    activeProfile,
    activeProfileId,
    setActiveProfileId,
    setMatchMode,
    refreshProfiles,
  } = useApp()

  const [name, setName] = useState('')
  const [mode, setMode] = useState<MatchMode>('hybrid')
  const [who, setWho] = useState<ProfileWhoIAm>(DEFAULT_WHO)
  const [want, setWant] = useState<ProfileWhatIWant>(DEFAULT_WANT)
  const [cvFilename, setCvFilename] = useState<string | null>(null)
  const [creatingNew, setCreatingNew] = useState(false)

  const [saving, setSaving] = useState(false)
  const [uploadingCv, setUploadingCv] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  useEffect(() => {
    if (activeProfile && !creatingNew) {
      setName(activeProfile.name)
      setMode(activeProfile.mode || 'hybrid')
      setWho({ ...DEFAULT_WHO, ...(activeProfile.who_i_am || {}) })
      setWant({ ...DEFAULT_WANT, ...(activeProfile.what_i_want || {}) })
      setCvFilename(activeProfile.cv_filename ?? null)
    }
  }, [activeProfile, creatingNew])

  const handleStartNewProfile = () => {
    setCreatingNew(true)
    setName('New Eligibility Profile')
    setMode('manual_only')
    setWho(DEFAULT_WHO)
    setWant(DEFAULT_WANT)
    setCvFilename(null)
    setSuccess(null)
    setError(null)
  }

  const handleCvUpload = async (file: File) => {
    setError(null)
    setSuccess(null)
    setUploadingCv(true)
    try {
      const res = await api.uploadCv(file, {
        profile_id: !creatingNew && activeProfileId ? activeProfileId : undefined,
        name: name.trim() || undefined,
      })
      const parsedWho = res.who_i_am ?? res.profile?.who_i_am
      if (parsedWho) {
        setWho((prev) => ({ ...prev, ...parsedWho }))
      }
      setCvFilename(res.filename || res.cv_filename || file.name)
      if (mode === 'manual_only') setMode('hybrid')
      await refreshProfiles()
      setSuccess(`CV "${file.name}" parsed. Review extracted fields below and save when ready.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CV upload failed')
    } finally {
      setUploadingCv(false)
    }
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) {
      setError('Profile name is required.')
      return
    }
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      if (creatingNew || !activeProfileId) {
        const created = await api.createProfile({
          name: name.trim(),
          mode,
          who_i_am: who,
          what_i_want: want,
        })
        await refreshProfiles()
        setActiveProfileId(created.id)
        setCreatingNew(false)
        setSuccess(`Created profile "${created.name}".`)
      } else {
        const updated = await api.updateProfile(activeProfileId, {
          name: name.trim(),
          mode,
          who_i_am: who,
          what_i_want: want,
        })
        await refreshProfiles()
        setSuccess(`Saved changes to "${updated.name}".`)
      }
      setMatchMode(mode)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save profile')
    } finally {
      setSaving(false)
    }
  }

  const handleSelectProfile = (profileId: number) => {
    setCreatingNew(false)
    setActiveProfileId(profileId)
    setSuccess(null)
    setError(null)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Eligibility Profiles
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Use a CV, pure manual filters (no CV needed), or Hybrid mode. Switch between multiple
            saved profiles anytime.
          </p>
        </div>

        <button type="button" onClick={handleStartNewProfile} className="btn-secondary w-fit">
          <Plus className="h-4 w-4" />
          New Profile
        </button>
      </div>

      <ProfileSwitcher
        profiles={profiles}
        activeProfileId={activeProfileId}
        creatingNew={creatingNew}
        onSelect={handleSelectProfile}
      />

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
          <span>{success}</span>
        </div>
      )}

      <MatchModeSelector mode={mode} onChange={setMode} />

      {/* CV upload is only relevant when the CV is used (cv_only and hybrid) */}
      {mode !== 'manual_only' && (
        <CvUploadCard cvFilename={cvFilename} uploading={uploadingCv} onFile={handleCvUpload} />
      )}

      <form onSubmit={handleSave} className="space-y-6">
        <WhoIAmCard name={name} onNameChange={setName} who={who} setWho={setWho} />
        <WhatIWantCard want={want} setWant={setWant} />

        <div className="flex items-center justify-end gap-3">
          {creatingNew && (
            <button
              type="button"
              onClick={() => setCreatingNew(false)}
              className="btn-ghost"
            >
              Cancel
            </button>
          )}
          <button type="submit" disabled={saving} className="btn-accent px-6 py-2.5">
            <Save className="h-4 w-4" />
            {saving ? 'Saving Profile...' : creatingNew ? 'Create Profile' : 'Save Profile'}
          </button>
        </div>
      </form>
    </div>
  )
}
