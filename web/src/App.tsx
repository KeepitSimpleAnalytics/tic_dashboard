import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Header } from '@/components/layout/Header'
import { Sidebar, type PanelId } from '@/components/layout/Sidebar'
import { FilterBar } from '@/components/layout/FilterBar'
import { DataCoveragePanel } from '@/features/data-coverage/DataCoveragePanel'
import { PriceBenchmarkingPanel } from '@/features/price-benchmarking/PriceBenchmarkingPanel'
import { NetworkIntegrityPanel } from '@/features/network-integrity/NetworkIntegrityPanel'
import { ProcedureExplorerPanel } from '@/features/procedure-explorer/ProcedureExplorerPanel'
import { MedicareSensitivityPanel } from '@/features/medicare-sensitivity/MedicareSensitivityPanel'
import { ScorecardsPanel } from '@/features/scorecards/ScorecardsPanel'

// Panel content components
const panels: Record<PanelId, React.ComponentType> = {
  'data-coverage': DataCoveragePanel,
  'price-benchmarking': PriceBenchmarkingPanel,
  'network-integrity': NetworkIntegrityPanel,
  'procedure-explorer': ProcedureExplorerPanel,
  'medicare-sensitivity': MedicareSensitivityPanel,
  'scorecards': ScorecardsPanel,
}

export default function App() {
  const [activePanel, setActivePanel] = useState<PanelId>('data-coverage')
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const PanelComponent = panels[activePanel]

  // Sample insights for demo
  const insights = [
    { id: '1', type: 'danger' as const, message: 'Provider at 542% Medicare' },
    { id: '2', type: 'warning' as const, message: '28% ghost rate in Durham' },
    { id: '3', type: 'info' as const, message: 'New payer data available' },
  ]

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Background mesh gradient */}
      <div className="fixed inset-0 mesh-background opacity-30 pointer-events-none" />

      {/* Header */}
      <Header onMenuClick={() => setSidebarOpen(true)} />

      {/* Main layout */}
      <div className="flex">
        {/* Sidebar */}
        <Sidebar
          activePanel={activePanel}
          onPanelChange={setActivePanel}
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
          insights={insights}
        />

        {/* Main content */}
        <main className="flex-1 min-w-0">
          {/* Filter bar */}
          <div className="pt-4">
            <FilterBar />
          </div>

          {/* Panel content */}
          <div className="px-4 lg:px-6 pb-8">
            <AnimatePresence mode="wait">
              <motion.div
                key={activePanel}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ duration: 0.2 }}
              >
                <PanelComponent />
              </motion.div>
            </AnimatePresence>
          </div>
        </main>
      </div>
    </div>
  )
}
