import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { MapPin, Search } from 'lucide-react'
import { JobSitesBrowser } from '../components/jobs/AllSites'

/** Other job websites: the ones Job Radar reads for you, and ones to open with the same search. */
export function JobSitesPage() {
  const [params] = useSearchParams()
  const [keywords, setKeywords] = useState(params.get('q') ?? '')
  const [location, setLocation] = useState(params.get('l') ?? '')

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">More job sites</h1>
        <p className="mt-1 text-sm text-slate-600">
          Some sites do not allow automated reading or have no public job feed. “Search there” opens your search on the site
          itself. The sites searched automatically are already in your Find Jobs results.
        </p>
      </div>
      <div className="card grid gap-2 p-4 sm:grid-cols-2">
        <label className="relative">
          <span className="sr-only">Job title, skill or keyword</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input-field pl-9" placeholder="Job title, skill or keyword" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </label>
        <label className="relative">
          <span className="sr-only">City, state or country</span>
          <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input-field pl-9" placeholder="City, state or country" value={location} onChange={(e) => setLocation(e.target.value)} />
        </label>
      </div>
      <JobSitesBrowser keywords={keywords} location={location} />
    </div>
  )
}
