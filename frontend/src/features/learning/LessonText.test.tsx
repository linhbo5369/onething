import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LessonText } from './LessonText'

afterEach(cleanup)

describe('LessonText', () => {
  it('preserves plain text', () => {
    const { container } = render(
      <LessonText text="Learn Python dictionaries." />,
    )

    expect(container.textContent).toBe('Learn Python dictionaries.')
  })

  it('renders inline code without backticks', () => {
    const { container } = render(
      <LessonText text="Use `dict()` to create a dictionary." />,
    )

    expect(container.querySelector('code')?.textContent).toBe('dict()')
    expect(container.textContent).not.toContain('`')
  })

  it('renders bold text without markdown markers', () => {
    const { container } = render(
      <LessonText text="Learn **key-value pairs**." />,
    )

    expect(container.querySelector('strong')?.textContent).toBe('key-value pairs')
    expect(container.textContent).not.toContain('**')
  })

  it('supports mixed formatting', () => {
    const { container } = render(
      <LessonText text="Use `dict()` for **key-value pairs**." />,
    )

    expect(container.querySelector('code')?.textContent).toBe('dict()')
    expect(container.querySelector('strong')?.textContent).toBe('key-value pairs')
    expect(container.textContent).toBe('Use dict() for key-value pairs.')
  })

  it('renders HTML as plain text', () => {
    const { container } = render(
      <LessonText text={'<script>alert("test")</script>'} />,
    )

    expect(container.querySelector('script')).toBeNull()
    expect(container.textContent).toBe('<script>alert("test")</script>')
  })

  it('preserves incomplete markdown markers', () => {
    const { container } = render(
      <LessonText text="Use `dict() or **important text." />,
    )

    expect(container.querySelector('code')).toBeNull()
    expect(container.querySelector('strong')).toBeNull()
    expect(container.textContent).toBe('Use `dict() or **important text.')
  })
})