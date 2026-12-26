import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { McqQuestion } from './McqQuestion'

afterEach(cleanup)

it('renders a plain question without modification', () => {
    render(
        <McqQuestion question="Which data structure follows FIFO?" />,
    )

    expect(
        screen.getByText('Which data structure follows FIFO?'),
    ).toBeTruthy()
})

it('renders a fenced code block without raw backticks', () => {
    const question = [
        'What is the output?',
        '```python',
        'print(2 + 3)',
        '```',
        'Choose the correct answer.',
    ].join('\n')

    const { container } = render(
        <McqQuestion question={question} />,
    )

    expect(screen.getByText('What is the output?')).toBeTruthy()
    expect(screen.getByText('python')).toBeTruthy()

    expect(container.querySelector('code')?.textContent)
        .toBe('print(2 + 3)')

    expect(
        screen.getByText('Choose the correct answer.'),
    ).toBeTruthy()

    expect(container.textContent).not.toContain('```')
})

it('preserves code indentation and line breaks', () => {
    const code = 'if True:\n    print("Hello")'

    const { container } = render(
        <McqQuestion question={'```python\n' + code + '\n```'} />,
    )

    expect(container.querySelector('code')?.textContent)
        .toBe(code)
})

it('supports code fences without a language', () => {
    const { container } = render(
        <McqQuestion question={'```\nhello world\n```'} />,
    )

    expect(container.querySelector('code')?.textContent)
        .toBe('hello world')
})

it('supports multiple fenced code blocks', () => {
    const question = [
        'Compare these examples.',
        '```python',
        'print(1)',
        '```',
        'And:',
        '```cpp',
        'cout << 2;',
        '```',
    ].join('\n')

    const { container } = render(
        <McqQuestion question={question} />,
    )

    const blocks = container.querySelectorAll('code')

    expect(blocks).toHaveLength(2)
    expect(blocks[0].textContent).toBe('print(1)')
    expect(blocks[1].textContent).toBe('cout << 2;')
})

it('renders HTML as text rather than executable markup', () => {
    const question = [
        '```html',
        '<script>alert("test")</script>',
        '<img src=x onerror=alert(1)>',
        '```',
    ].join('\n')

    const { container } = render(
        <McqQuestion question={question} />,
    )

    expect(container.querySelector('script')).toBeNull()
    expect(container.querySelector('img')).toBeNull()

    expect(container.querySelector('code')?.textContent)
        .toContain('<script>alert("test")</script>')
})

it('preserves an incomplete code fence as plain text', () => {
    const question = '```python\nprint(1)'

    const { container } = render(
        <McqQuestion question={question} />,
    )

    expect(container.querySelector('code')).toBeNull()
    expect(container.textContent).toBe(question)
})