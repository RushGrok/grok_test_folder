import { useEffect, useRef, useState } from 'react'
import { MapContainer, TileLayer, Marker, Popup, Polygon, useMap } from 'react-leaflet'
import L from 'leaflet'
import { createTelemetryClient, TelemetryData, AlertData } from '../lib/ws'
import { toast } from 'sonner'

// Fix default Leaflet marker icons (common gotcha)
import iconUrl from 'leaflet/dist/images/marker-icon.png'
import iconShadow from 'leaflet/dist/images/marker-shadow.png'

const DefaultIcon = L.icon({
  iconUrl,
  shadowUrl: iconShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
})
L.Marker.prototype.options.icon = DefaultIcon

// Custom drone icon with rotation support
function createDroneIcon(heading: number, status: string, battery: number) {
  const color = status === 'in_mission' ? '#22d3ee' : status === 'ready' ? '#4ade80' : '#f87171'
  const size = battery < 20 ? 22 : 18

  return L.divIcon({
    className: 'drone-marker',
    html: `
      <div style="
        width: ${size}px; 
        height: ${size}px; 
        background: ${color};
        border: 2px solid white;
        border-radius: 50%;
        box-shadow: 0 2px 6px rgba(0,0,0,0.4);
        transform: rotate(${heading}deg);
        transition: transform 0.25s linear;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 9px;
        color: #0a0f1a;
        font-weight: 700;
      ">
        ▲
      </div>
    `,
    iconSize: [size + 4, size + 4],
    iconAnchor: [(size + 4) / 2, (size + 4) / 2],
    popupAnchor: [0, -12],
  })
}

interface AircraftState {
  id: number
  callsign?: string
  telemetry: TelemetryData
  lastUpdate: number
}

interface MapViewProps {
  onAircraftSelect?: (id: number) => void
  selectedAircraftId?: number | null
}

function MapUpdater({ aircrafts }: { aircrafts: Record<number, AircraftState> }) {
  const map = useMap()
  const hasFit = useRef(false)

  useEffect(() => {
    const values = Object.values(aircrafts)
    if (values.length === 0 || hasFit.current) return

    // Fit map to show all aircraft on first data
    const bounds = L.latLngBounds(values.map(a => [a.telemetry.lat, a.telemetry.lon]))
    map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 })
    hasFit.current = true
  }, [aircrafts, map])

  return null
}

export default function MapView({ onAircraftSelect, selectedAircraftId }: MapViewProps) {
  const [aircrafts, setAircrafts] = useState<Record<number, AircraftState>>({})
  const [geofences, setGeofences] = useState<any[]>([])
  const wsRef = useRef<ReturnType<typeof createTelemetryClient> | null>(null)

  // Load static geofences once
  useEffect(() => {
    fetch('/api/v1/geofences')
      .then(r => r.json())
      .then(setGeofences)
      .catch(() => {})
  }, [])

  // WebSocket connection
  useEffect(() => {
    const client = createTelemetryClient({
      onTelemetry: (t: TelemetryData) => {
        setAircrafts(prev => ({
          ...prev,
          [t.aircraft_id]: {
            id: t.aircraft_id,
            telemetry: t,
            lastUpdate: Date.now(),
          },
        }))
      },
      onAlert: (a: AlertData) => {
        const sev = a.severity === 'critical' ? 'error' : a.severity === 'warning' ? 'warning' : 'info'
        toast[sev](a.message, {
          description: `Aircraft #${a.aircraft_id} • ${new Date(a.ts).toLocaleTimeString()}`,
          duration: 6000,
        })
      },
      onConnect: () => {
        toast.success('Live telemetry connected', { id: 'ws-status' })
      },
      onDisconnect: () => {
        toast.error('Telemetry connection lost — reconnecting...', { id: 'ws-status' })
      },
    })

    wsRef.current = client
    client.connect()

    return () => {
      client.close()
    }
  }, [])

  // Auto-select first aircraft if none selected
  useEffect(() => {
    const ids = Object.keys(aircrafts).map(Number)
    if (ids.length > 0 && selectedAircraftId == null) {
      onAircraftSelect?.(ids[0])
    }
  }, [aircrafts, selectedAircraftId, onAircraftSelect])

  const aircraftList = Object.values(aircrafts).sort((a, b) => a.id - b.id)

  return (
    <div className="relative h-full w-full">
      <MapContainer
        center={[37.78, -122.42]}
        zoom={13}
        className="h-full w-full rounded-xl overflow-hidden border border-slate-800"
        style={{ background: '#0a0f1a' }}
      >
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {/* Geofences */}
        {geofences.map((g, idx) => {
          if (g.geojson?.type === 'Polygon') {
            const coords = g.geojson.coordinates[0].map(([lon, lat]: number[]) => [lat, lon])
            return (
              <Polygon
                key={idx}
                positions={coords}
                pathOptions={{
                  color: '#f87171',
                  weight: 2,
                  fillOpacity: 0.12,
                  fillColor: '#f87171',
                }}
              />
            )
          }
          return null
        })}

        {/* Aircraft markers */}
        {aircraftList.map((a) => {
          const t = a.telemetry
          const icon = createDroneIcon(t.heading_deg, t.status, t.battery_pct)
          const isSelected = selectedAircraftId === a.id

          return (
            <Marker
              key={a.id}
              position={[t.lat, t.lon]}
              icon={icon}
              eventHandlers={{
                click: () => onAircraftSelect?.(a.id),
              }}
            >
              <Popup className="drone-popup">
                <div className="text-sm min-w-[180px]">
                  <div className="font-semibold text-base mb-1">
                    {t.aircraft_id} — {t.status.replace('_', ' ')}
                  </div>
                  <div className="grid grid-cols-2 gap-x-3 text-xs">
                    <div>Altitude</div><div className="font-mono text-right">{t.alt_m.toFixed(0)} m</div>
                    <div>Speed</div><div className="font-mono text-right">{t.speed_kmh.toFixed(0)} km/h</div>
                    <div>Battery</div><div className="font-mono text-right">{t.battery_pct.toFixed(0)}%</div>
                    <div>Heading</div><div className="font-mono text-right">{t.heading_deg.toFixed(0)}°</div>
                  </div>
                  <div className="mt-2 pt-2 border-t border-slate-700 text-[10px] text-slate-400">
                    FC: SXFC_F722 • ESC: SXESC-80A
                  </div>
                  {isSelected && (
                    <div className="mt-1 text-[10px] text-cyan-400">Selected for detail panel</div>
                  )}
                </div>
              </Popup>
            </Marker>
          )
        })}

        <MapUpdater aircrafts={aircrafts} />
      </MapContainer>

      {/* Live status overlay */}
      <div className="absolute top-3 right-3 bg-slate-900/90 border border-slate-700 rounded-lg px-3 py-1.5 text-xs backdrop-blur">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>{aircraftList.length} aircraft • Live WS</span>
        </div>
      </div>

      {/* Quick aircraft list */}
      {aircraftList.length > 0 && (
        <div className="absolute bottom-3 left-3 bg-slate-900/95 border border-slate-700 rounded-xl p-2 text-xs max-w-[240px]">
          <div className="font-medium px-2 pb-1 text-slate-400">Airborne / Active</div>
          {aircraftList.slice(0, 5).map(a => (
            <button
              key={a.id}
              onClick={() => onAircraftSelect?.(a.id)}
              className={`block w-full text-left px-2 py-1 rounded hover:bg-slate-800 transition ${selectedAircraftId === a.id ? 'bg-slate-800' : ''}`}
            >
              #{a.id} — {a.telemetry.status} • {a.telemetry.battery_pct.toFixed(0)}%
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
