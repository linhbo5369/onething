import { NavLink, Route, Routes } from 'react-router-dom'
import { BookOpen, Compass, FileCheck2, Lightbulb } from 'lucide-react'
import { HomePage } from './features/discovery/HomePage'
import { DiscoveryFlowProvider } from './features/discovery/DiscoveryFlowContext'
import { ContractPage } from './features/discovery/ContractPage'
import { LearningWorkspace } from './features/learning/LearningWorkspace'
import { RecordPage } from './features/discovery/RecordPage'

type WorkspacePage = {
  title: string
  description: string
  owner: string
  icon: typeof Compass
}

const pages: Record<string, WorkspacePage> = {
  discovery: {
    title: 'Discovery',
    description: 'Choose one thing you want to learn, and make the time you have count.',
    owner: 'Vy',
    icon: Compass,
  },
  contract: {
    title: 'Learning Contract',
    description: 'Turn your learning goal into a clear, achievable commitment.',
    owner: 'Vy',
    icon: FileCheck2,
  },
  learn: {
    title: 'Learning Workspace',
    description: 'Build understanding through focused practice and reflection.',
    owner: 'Linh',
    icon: BookOpen,
  },
  record: {
    title: 'Evidence Record',
    description: 'Capture what you can now do and keep a record of your progress.',
    owner: 'Oanh',
    icon: Lightbulb,
  },
}

function Workspace({ page }: { page: WorkspacePage }) {
  const Icon = page.icon

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:px-8 sm:py-16">
      <div className="mb-6 flex h-14 w-14 items-center justify-center rounded-[18px] bg-pastel-butter text-on-pastel-butter">
        <Icon aria-hidden="true" size={26} strokeWidth={1.8} />
      </div>
      <p className="mb-3 text-sm font-semibold tracking-wide text-secondary">ONE THING AT A TIME</p>
      <h1 className="font-display text-4xl font-bold tracking-tight text-on-surface sm:text-5xl">{page.title}</h1>
      <p className="mt-4 max-w-xl text-lg text-on-surface-variant">{page.description}</p>
      <div className="mt-10 flex items-center gap-3 rounded-gadget bg-surface-container-lowest p-6 shadow-sm sm:p-8">
        <span className="h-2.5 w-2.5 rounded-full bg-secondary" aria-hidden="true" />
        <p className="text-sm text-on-surface-variant">Frontend scaffold owned by {page.owner}</p>
      </div>
    </main>
  )
}

function App() {
  return (
    <DiscoveryFlowProvider>
      <div className="flex min-h-screen flex-col bg-background">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between gap-6 px-6 py-5 sm:px-8">
          <NavLink className="font-display text-lg font-bold tracking-tight text-on-surface" to="/">
            OneThing
          </NavLink>
          <nav aria-label="Main navigation" className="flex flex-wrap justify-end gap-1">
            {[
              { to: '/', label: 'Discover' },
              { to: '/contract', label: 'Contract' },
              { to: '/learn', label: 'Learn' },
              { to: '/record', label: 'Evidence' },
            ].map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `cursor-pointer rounded-full px-3 py-2 text-sm font-semibold transition-colors duration-150 hover:bg-secondary-container hover:text-on-secondary-container ${isActive ? 'bg-primary text-on-primary' : 'text-on-surface-variant'}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </header>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/contract" element={<ContractPage />} />
          <Route path="/learn" element={<LearningWorkspace />} />
          <Route path="/record" element={<RecordPage />} />
          <Route path="*" element={<Workspace page={pages.discovery} />} />
        </Routes>
        <footer className="mx-auto w-full max-w-5xl px-6 pb-6 text-xs text-on-surface-variant sm:px-8">
          Make one useful thing possible, one focused session at a time.
        </footer>
      </div>
    </DiscoveryFlowProvider>
  )
}

export default App
