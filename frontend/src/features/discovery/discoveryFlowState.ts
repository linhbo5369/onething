import { createContext, useContext } from 'react'
import type { Dispatch, SetStateAction } from 'react'
import type {
  ContractResponse,
  DiagnoseResponse,
  DiscoveryOption,
  KnowledgeLevel,
  DiscoverResponse,
} from '../../shared/api/types'

export interface DiscoveryFlowContextValue {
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
  discoveryResult: DiscoverResponse | null
  setDiscoveryResult: Dispatch<SetStateAction<DiscoverResponse | null>>
  resetFlow: () => void
}

export const DiscoveryFlowContext =
  createContext<DiscoveryFlowContextValue | null>(null)

export function useDiscoveryFlow(): DiscoveryFlowContextValue {
  const context = useContext(DiscoveryFlowContext)

  if (context === null) {
    throw new Error(
      'useDiscoveryFlow must be used within a DiscoveryFlowProvider',
    )
  }

  return context
}