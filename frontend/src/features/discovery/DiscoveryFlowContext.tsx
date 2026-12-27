import { useState } from 'react'
import type { ReactNode } from 'react'
import type {
  ContractResponse,
  DiagnoseResponse,
  DiscoveryOption,
  KnowledgeLevel,
  DiscoverResponse,
} from '../../shared/api/types'
import { DiscoveryFlowContext } from './discoveryFlowState'

interface DiscoveryFlowProviderProps {
  children: ReactNode
}

export function DiscoveryFlowProvider({
  children,
}: DiscoveryFlowProviderProps) {
  const [topic, setTopic] = useState('')
  const [knowledgeLevel, setKnowledgeLevel] =
    useState<KnowledgeLevel>('unknown')
  const [durationMinutes, setDurationMinutes] = useState(30)
  const [selectedOption, setSelectedOption] =
    useState<DiscoveryOption | null>(null)
  const [diagnosis, setDiagnosis] =
    useState<DiagnoseResponse | null>(null)
  const [contractResponse, setContractResponse] =
    useState<ContractResponse | null>(null)

  const [discoveryResult, setDiscoveryResult] =
    useState<DiscoverResponse | null>(null)

  function resetFlow() {
    setTopic('')
    setKnowledgeLevel('unknown')
    setDurationMinutes(30)
    setSelectedOption(null)
    setDiagnosis(null)
    setContractResponse(null)
    setDiscoveryResult(null)
  }

  return (
    <DiscoveryFlowContext.Provider
      value={{
        topic,
        setTopic,
        knowledgeLevel,
        setKnowledgeLevel,
        durationMinutes,
        setDurationMinutes,
        selectedOption,
        setSelectedOption,
        diagnosis,
        setDiagnosis,
        contractResponse,
        setContractResponse,
        resetFlow,
        discoveryResult,
        setDiscoveryResult,
      }}
    >
      {children}
    </DiscoveryFlowContext.Provider>
  )
}