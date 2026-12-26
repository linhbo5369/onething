import { createContext, useContext, useState } from 'react'
import type { Dispatch, ReactNode, SetStateAction } from 'react'
import type {
  ContractResponse,
  DiagnoseResponse,
  DiscoveryOption,
  KnowledgeLevel,
} from '../../shared/api/types'

interface DiscoveryFlowContextValue {
  topic: string
  setTopic: Dispatch<SetStateAction<string>>
  knowledgeLevel: KnowledgeLevel
  setKnowledgeLevel: Dispatch<SetStateAction<KnowledgeLevel>>
  durationMinutes: number
  setDurationMinutes: Dispatch<SetStateAction<number>>
  selectedOption: DiscoveryOption | null
  setSelectedOption: Dispatch<SetStateAction<DiscoveryOption | null>>
  diagnosis: DiagnoseResponse | null
  setDiagnosis: Dispatch<SetStateAction<DiagnoseResponse | null>>
  contractResponse: ContractResponse | null
  setContractResponse: Dispatch<SetStateAction<ContractResponse | null>>
  resetFlow: () => void
}

const DiscoveryFlowContext = createContext<DiscoveryFlowContextValue | null>(null)

const defaultTopic = ''
const defaultKnowledgeLevel: KnowledgeLevel = 'unknown'
const defaultDurationMinutes = 30

interface DiscoveryFlowProviderProps {
  children: ReactNode
}

export function DiscoveryFlowProvider({ children }: DiscoveryFlowProviderProps) {
  const [topic, setTopic] = useState(defaultTopic)
  const [knowledgeLevel, setKnowledgeLevel] = useState(defaultKnowledgeLevel)
  const [durationMinutes, setDurationMinutes] = useState(defaultDurationMinutes)
  const [selectedOption, setSelectedOption] = useState<DiscoveryOption | null>(null)
  const [diagnosis, setDiagnosis] = useState<DiagnoseResponse | null>(null)
  const [contractResponse, setContractResponse] = useState<ContractResponse | null>(null)

  function resetFlow() {
    setTopic(defaultTopic)
    setKnowledgeLevel(defaultKnowledgeLevel)
    setDurationMinutes(defaultDurationMinutes)
    setSelectedOption(null)
    setDiagnosis(null)
    setContractResponse(null)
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
      }}
    >
      {children}
    </DiscoveryFlowContext.Provider>
  )
}

export function useDiscoveryFlow(): DiscoveryFlowContextValue {
  const context = useContext(DiscoveryFlowContext)

  if (context === null) {
    throw new Error('useDiscoveryFlow must be used within a DiscoveryFlowProvider')
  }

  return context
}
