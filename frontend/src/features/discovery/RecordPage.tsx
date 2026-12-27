import { useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { readLatestRecordId, rememberRecordId } from '../../shared/api/learningHistory'
import { ProofRecordView } from '../evidence/ProofRecordView'

export function RecordPage() {
  const [searchParams] = useSearchParams()
  const requestedRecordId = searchParams.get('record_id')?.trim() || null
  const recordId = requestedRecordId || readLatestRecordId()

  useEffect(() => {
    if (requestedRecordId) rememberRecordId(requestedRecordId)
  }, [requestedRecordId])

  if (!recordId) {
    return (
      <main className="mx-auto grid w-full max-w-[1200px] gap-4 px-5 py-10 sm:px-8">
        <h1 className="font-display text-3xl font-bold">
          Proof of Learning
        </h1>
        <p>No proof record yet. Complete an assessment to create one.</p>
        <Link className="font-semibold underline" to="/">
          Back to Home
        </Link>
      </main>
    )
  }

  return (
    <main>
      <ProofRecordView recordId={recordId} />
    </main>
  )
}