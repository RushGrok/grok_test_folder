import { useState, useEffect } from 'react'
import { Toaster } from 'sonner'
import MapView from './components/MapView'

type Tab = 'map' | 'assets' | 'alerts'

function LoginPage({ onLogin }: { onLogin: () => void }) {
  return (
    <div className="min-h-screen bg-slate-950 text-white flex items-center justify-center">
      <div className="max-w-md w-full p-8">
        <div className="text-center mb-8">
          <div className="text-4xl font-semibold tracking-tight mb-2">UAIMP</div>
          <div className="text-cyan-400">Unmanned Aircraft Integrated Management Platform</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6">
          <h2 className="text-xl font-medium mb-6">Operator Sign In (Prototype)</h2>
          
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); onLogin() }}>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Email</label>
              <input 
                type="email" 
                defaultValue="operator@demo.local" 
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-cyan-500" 
              />
            </div>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Password</label>
              <input 
                type="password" 
                defaultValue="demo123" 
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-cyan-500" 
              />
            </div>
            
            <button 
              type="submit"
              className="w-full bg-cyan-500 hover:bg-cyan-600 active:bg-cyan-700 transition-colors text-slate-950 font-medium py-2.5 rounded-lg mt-2"
            >
              Sign in as Fleet Operator
            </button>
            
            <div className="text-[10px] text-center text-slate-500 pt-2">
              Demo accounts: operator@demo.local / admin@demo.local / viewer@demo.local<br />
              Any password works in this prototype
            </div>
          </form>
        </div>
        
        <div className="mt-6 text-center text-xs text-slate-500">
          Prototype • Live simulation mode • 4 aircraft with real-time telemetry
        </div>
      </div>
    </div>
  )
}

function TopNav({ currentTab, onTab, onLogout }: { 
  currentTab: Tab, 
  onTab: (t: Tab) => void, 
  onLogout: () => void 
}) {
  return (
    <div className="border-b border-slate-800 bg-slate-950">
      <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
        <div className="flex items-center gap-8">
          <div className="font-semibold tracking-tight text-lg">UAIMP</div>
          <div className="flex gap-1 text-sm">
            <button 
              onClick={() => onTab('map')}
              className={`px-4 py-1.5 rounded-lg transition ${currentTab === 'map' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-white'}`}
            >
              Live Map
            </button>
            <button 
              onClick={() => onTab('assets')}
              className={`px-4 py-1.5 rounded-lg transition ${currentTab === 'assets' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-white'}`}
            >
              Assets
            </button>
            <button 
              onClick={() => onTab('alerts')}
              className={`px-4 py-1.5 rounded-lg transition ${currentTab === 'alerts' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-white'}`}
            >
              Alerts
            </button>
          </div>
        </div>

        <div className="flex items-center gap-4 text-sm">
          <div className="text-emerald-400 text-xs px-2 py-0.5 rounded bg-emerald-950">SIMULATION • 4 aircraft live</div>
          <button onClick={onLogout} className="text-slate-400 hover:text-white text-xs">Sign out</button>
        </div>
      </div>
    </div>
  )
}

function LiveMapPage() {
  const [selectedId, setSelectedId] = useState<number | null>(null)

  return (
    <div className="h-[calc(100vh-56px)] flex">
      <div className="flex-1 p-4">
        <div className="h-full">
          <MapView 
            selectedAircraftId={selectedId} 
            onAircraftSelect={setSelectedId} 
          />
        </div>
      </div>

      {/* Side telemetry panel */}
      <div className="w-80 border-l border-slate-800 bg-slate-950 p-4 overflow-auto">
        <div className="font-medium mb-3 text-sm text-slate-400">SELECTED AIRCRAFT TELEMETRY</div>
        
        {selectedId ? (
          <div className="text-sm">
            <div className="text-cyan-400 font-mono text-lg mb-2">Aircraft #{selectedId}</div>
            <div className="text-xs text-slate-400">Live data from simulator via WebSocket</div>
            <div className="mt-4 text-[11px] leading-relaxed text-slate-400">
              Click markers on the map or use the list in the bottom-left corner.<br /><br />
              Hardware profile (Stellarxxx):<br />
              • Flight Controller: <span className="font-mono text-white">SXFC_F722</span><br />
              • ESC: <span className="font-mono text-white">SXESC-80A</span>
            </div>
          </div>
        ) : (
          <div className="text-sm text-slate-500">Click any drone marker on the map to see live telemetry and hardware details.</div>
        )}

        <div className="mt-8 text-[10px] text-slate-500 border-t border-slate-800 pt-4">
          The map is receiving real-time position, altitude, battery, heading and status updates from the Python simulator running in the backend.
        </div>
      </div>
    </div>
  )
}

function AssetsPage() {
  const [aircraft, setAircraft] = useState<any[]>([])

  useEffect(() => {
    fetch('/api/v1/aircraft')
      .then(r => r.json())
      .then(setAircraft)
      .catch(() => {})
  }, [])

  return (
    <div className="max-w-5xl mx-auto p-6">
      <h2 className="text-xl font-medium mb-4">Fleet Registry</h2>
      <div className="text-xs text-slate-400 mb-3">All aircraft include Stellarxxx hardware profile (SXFC_F722 / SXESC-80A)</div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-800 text-left text-slate-400">
              <th className="p-3">ID</th>
              <th className="p-3">Callsign</th>
              <th className="p-3">Model</th>
              <th className="p-3">Flight Controller</th>
              <th className="p-3">ESC</th>
              <th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {aircraft.length === 0 && (
              <tr><td colSpan={6} className="p-6 text-center text-slate-500">Loading from backend...</td></tr>
            )}
            {aircraft.map((a: any) => (
              <tr key={a.id} className="border-b border-slate-800 hover:bg-slate-950">
                <td className="p-3 font-mono">{a.id}</td>
                <td className="p-3">{a.callsign}</td>
                <td className="p-3 text-slate-400">{a.model}</td>
                <td className="p-3 font-mono text-cyan-400">{a.fc_model}</td>
                <td className="p-3 font-mono text-cyan-400">{a.esc_model}</td>
                <td className="p-3">
                  <span className="px-2 py-0.5 rounded text-xs bg-slate-800">{a.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function AlertsPage() {
  return (
    <div className="max-w-4xl mx-auto p-6">
      <h2 className="text-xl font-medium mb-4">Alerts &amp; Events</h2>
      <div className="text-sm text-slate-400">
        Alerts generated by the backend conformance engine (geofence breaches, low battery, etc.) appear here and as toasts on the Live Map in real time.
      </div>
      <div className="mt-6 text-xs text-slate-500">
        Open the <span className="font-mono">Live Map</span> tab and wait for the simulator to generate alerts (low battery or geofence breach).
      </div>
    </div>
  )
}

export default function App() {
  const [isAuthed, setIsAuthed] = useState(false)
  const [tab, setTab] = useState<Tab>('map')

  if (!isAuthed) {
    return <LoginPage onLogin={() => setIsAuthed(true)} />
  }

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <TopNav currentTab={tab} onTab={setTab} onLogout={() => setIsAuthed(false)} />

      {tab === 'map' && <LiveMapPage />}
      {tab === 'assets' && <AssetsPage />}
      {tab === 'alerts' && <AlertsPage />}

      <Toaster position="top-right" richColors closeButton />
    </div>
  )
}
