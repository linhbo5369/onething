import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import App from './App'

describe('application shell', () => {
  it('renders the OneThing discovery shell and navigation', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    )

    expect(
      screen.getByRole('heading', { name: 'What would you like to learn?' }),
    ).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeTruthy()
    expect(screen.getByRole('textbox', { name: 'Topic' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Discover' })).toBeTruthy()
  })
})
