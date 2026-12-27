import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { api } from '../../shared/api/client'
import { DiscoveryFlowProvider } from './DiscoveryFlowContext'
import { useDiscoveryFlow } from './discoveryFlowState'
import { HomePage } from './HomePage'

function ContractProbe() {
  const { contractResponse } = useDiscoveryFlow()

  return (
    <main>
      <h1>Contract ready</h1>
      <p>{contractResponse?.contract.contract_id}</p>
      <p>{contractResponse?.challenge.type}</p>
    </main>
  )
}

function renderDiscoveryFlow() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <DiscoveryFlowProvider>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/contract" element={<ContractProbe />} />
        </Routes>
      </DiscoveryFlowProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('HomePage challenge handoff', () => {
  it.each(['git', 'mcq'] as const)(
    'stores the %s contract and navigates to Contract',
    async (challengeType) => {
      const post = vi.spyOn(api, 'post')

      post.mockResolvedValueOnce({
        needs_clarification: false,
        message: 'Choose a practical goal.',
        options: [
          {
            option_id: 'option-1',
            title: 'Selective commit',
            description: 'Commit only the intended file.',
            suggested_minutes: 30,
            learning_outcome: 'Commit only README.md.',
          },
        ],
        blind_spots: [],
        source: 'fixture',
      })

      // Only fields used by the handoff and probe are needed here.
      post.mockResolvedValueOnce({
        contract: {
          contract_id: 'contract-1',
        },
        challenge: {
          type: challengeType,
        },
      })

      renderDiscoveryFlow()

      fireEvent.change(
        screen.getByRole('textbox', { name: 'Topic' }),
        { target: { value: 'Git' } },
      )

      fireEvent.click(
        screen.getByRole('button', { name: 'Discover' }),
      )

      fireEvent.click(
        await screen.findByRole('button', {
          name: 'Choose this goal',
        }),
      )

      expect(
        await screen.findByRole('heading', {
          name: 'Contract ready',
        }),
      ).toBeTruthy()

      expect(screen.getByText('contract-1')).toBeTruthy()
      expect(screen.getByText(challengeType)).toBeTruthy()

      expect(post).toHaveBeenNthCalledWith(
        2,
        '/contract',
        expect.objectContaining({
          topic: 'Git',
          learning_outcome: 'Commit only README.md.',
        }),
      )
    },
  )
})