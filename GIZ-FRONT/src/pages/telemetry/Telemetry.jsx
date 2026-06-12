import { useEffect, useRef, useState } from 'react'
import { Activity, Download, Droplets, Wind, Gauge } from 'lucide-react'
import { useMeterStore } from '../../store/meterStore'
import { telemetryAPI } from '../../api'
import { createTelemetryMqttClient } from '../../api/mqttTelemetry'
import Card from '../../components/Card'
import Loader from '../../components/Loader'
import { format } from 'date-fns'
import toast from 'react-hot-toast'
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'

const toNumberOrZero = (value) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

const calculatePowerWatts = (voltage, current) => {
  return toNumberOrZero(voltage) * toNumberOrZero(current)
}

const calculateEnergyKwh = (powerWatts, hours = 1) => {
  return (toNumberOrZero(powerWatts) * hours) / 1000
}

const calculateEnergyFromVI = (voltage, current, durationHours = 1) => {
  return calculateEnergyKwh(calculatePowerWatts(voltage, current), durationHours)
}

const formatLiveValue = (value, digits = 1) => {
  if (value === null || value === undefined) return 'N/A'
  return toNumberOrZero(value).toFixed(digits)
}

const createEmptyPowerMetrics = () => ({
  voltage: null,
  current: null,
  powerWatts: null,
  averagePowerWatts: null,
  energyKwh: 0,
  receivedAt: null,
})

const Telemetry = () => {
  const { meters, fetchMeters } = useMeterStore()
  const [selectedMeter, setSelectedMeter] = useState('')
  const [telemetryData, setTelemetryData] = useState([])
  const [stats, setStats] = useState(null)
  const [diagnostics, setDiagnostics] = useState([])
  const [loading, setLoading] = useState(false)
  const [period, setPeriod] = useState('daily')
  const [mqttStatus, setMqttStatus] = useState({ state: 'idle', message: '' })
  const [latestEnvData, setLatestEnvData] = useState(null)
  const [livePowerMetrics, setLivePowerMetrics] = useState(createEmptyPowerMetrics())
  const selectedMeterRow = meters.find((meter) => String(meter.id) === String(selectedMeter))
  const powerMetricsRef = useRef({
    sampleCount: 0,
    powerSumWatts: 0,
    lastTimestampMs: null,
    energyKwh: 0,
  })

  useEffect(() => {
    fetchMeters()
  }, [])

  useEffect(() => {
    if (selectedMeter) {
      setLatestEnvData(null)
      setLivePowerMetrics(createEmptyPowerMetrics())
      powerMetricsRef.current = {
        sampleCount: 0,
        powerSumWatts: 0,
        lastTimestampMs: null,
        energyKwh: 0,
      }
      loadTelemetryData()
    } else {
      setMqttStatus({ state: 'idle', message: '' })
      setLatestEnvData(null)
      setLivePowerMetrics(createEmptyPowerMetrics())
      powerMetricsRef.current = {
        sampleCount: 0,
        powerSumWatts: 0,
        lastTimestampMs: null,
        energyKwh: 0,
      }
    }
  }, [selectedMeter, period])

  useEffect(() => {
    if (!selectedMeter) return

    const cleanupMqtt = createTelemetryMqttClient({
      meterId: selectedMeter,
      meterIdentifiers: [selectedMeterRow?.serial_number, selectedMeterRow?.id, selectedMeterRow?.metre],
      onStatus: (status) => setMqttStatus(status),
      onError: (error) => {
        console.error('MQTT telemetry error:', error)
      },
      onTelemetry: (telemetryPoint) => {
        if (telemetryPoint.source === 'env') {
          setLatestEnvData(telemetryPoint)
          return
        }

        const timestampMs = new Date(telemetryPoint.server_timestamp).getTime()
        const powerWatts =
          telemetryPoint.power !== null && telemetryPoint.power !== undefined
            ? toNumberOrZero(telemetryPoint.power)
            : calculatePowerWatts(telemetryPoint.voltage, telemetryPoint.current)

        const nextRef = { ...powerMetricsRef.current }

        if (
          Number.isFinite(timestampMs) &&
          nextRef.lastTimestampMs !== null &&
          timestampMs > nextRef.lastTimestampMs
        ) {
          const deltaHours = (timestampMs - nextRef.lastTimestampMs) / 36e5
          if (deltaHours > 0) {
            nextRef.energyKwh += calculateEnergyKwh(powerWatts, deltaHours)
          }
        }

        nextRef.sampleCount += 1
        nextRef.powerSumWatts += powerWatts
        nextRef.lastTimestampMs = Number.isFinite(timestampMs) ? timestampMs : Date.now()
        powerMetricsRef.current = nextRef

        const averagePowerWatts = nextRef.powerSumWatts / nextRef.sampleCount

        const powerReading = {
          ...telemetryPoint,
          source: 'power',
          power: powerWatts,
          energy: nextRef.energyKwh,
          average_power: averagePowerWatts,
        }

        setLivePowerMetrics({
          voltage: telemetryPoint.voltage,
          current: telemetryPoint.current,
          powerWatts,
          averagePowerWatts,
          energyKwh: nextRef.energyKwh,
          receivedAt: telemetryPoint.server_timestamp,
        })

        setTelemetryData((prev) => [powerReading, ...prev].slice(0, 50))
      },
    })

    return () => {
      cleanupMqtt()
    }
  }, [selectedMeter, selectedMeterRow?.id, selectedMeterRow?.serial_number])

  const loadTelemetryData = async () => {
    setLoading(true)
    try {
      const response = await telemetryAPI.list(selectedMeter, { limit: 50 })
      const rows = response.data.results || []
      setTelemetryData(rows)

      if (rows.length > 0) {
        const latestRow = rows.reduce((latest, current) => {
          const latestTs = new Date(latest.server_timestamp || 0).getTime()
          const currentTs = new Date(current.server_timestamp || 0).getTime()
          return currentTs > latestTs ? current : latest
        }, rows[0])

        const latestTimestamp = latestRow.server_timestamp || new Date().toISOString()
        const powerWatts =
          latestRow.power !== null && latestRow.power !== undefined
            ? toNumberOrZero(latestRow.power)
            : calculatePowerWatts(latestRow.voltage, latestRow.current)
        const energyKwh =
          latestRow.energy !== null && latestRow.energy !== undefined
            ? toNumberOrZero(latestRow.energy)
            : calculateEnergyFromVI(latestRow.voltage, latestRow.current)

        setLatestEnvData((prev) => ({
          ...prev,
          temperature:
            latestRow.temperature !== null && latestRow.temperature !== undefined
              ? latestRow.temperature
              : prev?.temperature,
          humidity:
            latestRow.humidity !== null && latestRow.humidity !== undefined
              ? latestRow.humidity
              : prev?.humidity,
          pressure:
            latestRow.pressure !== null && latestRow.pressure !== undefined
              ? latestRow.pressure
              : prev?.pressure,
          server_timestamp: latestTimestamp,
        }))

        setLivePowerMetrics({
          voltage: latestRow.voltage ?? null,
          current: latestRow.current ?? null,
          powerWatts,
          averagePowerWatts: powerWatts,
          energyKwh,
          receivedAt: latestTimestamp,
        })

        powerMetricsRef.current = {
          sampleCount: 1,
          powerSumWatts: powerWatts,
          lastTimestampMs: new Date(latestTimestamp).getTime(),
          energyKwh,
        }
      }

      const statsResponse = await telemetryAPI.getStats(selectedMeter, { period })
      const rawStats = statsResponse.data
      if (Array.isArray(rawStats)) {
        const first = rawStats[0]
        setStats(
          first
            ? {
                avg_power: first.avg_power,
                total_energy: first.total_energy,
                avg_voltage: first.avg_voltage,
                avg_current: first.avg_current || 0,
                avg_temperature: first.avg_temperature || first.temperature || 0,
                avg_humidity: first.avg_humidity || first.humidity || 0,
                avg_pressure: first.avg_pressure || first.pressure || 0,
              }
            : {
                avg_power: 0,
                total_energy: 0,
                avg_voltage: 0,
                avg_current: 0,
                avg_temperature: 0,
                avg_humidity: 0,
                avg_pressure: 0,
              }
        )
      } else {
        setStats(rawStats)
      }

      const diagnosticsResponse = await telemetryAPI.getDiagnostics(selectedMeter, { limit: 5 })
      setDiagnostics(diagnosticsResponse.data.results || diagnosticsResponse.data || [])
    } catch (error) {
      console.error('Failed to load telemetry data:', error)
      toast.error('Failed to load telemetry data')
    } finally {
      setLoading(false)
    }
  }

  const handleExport = async () => {
    if (!selectedMeter) return
    try {
      const response = await telemetryAPI.export(selectedMeter)
      const blob = new Blob([response.data], { type: 'text/csv;charset=utf-8;' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `telemetry_${selectedMeter}.csv`)
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)
      toast.success('Telemetry exported')
    } catch (error) {
      toast.error('Failed to export telemetry')
    }
  }

  const chartData = telemetryData
    .slice()
    .reverse()
    .map((item) => ({
      time: format(new Date(item.server_timestamp), 'HH:mm'),
      power:
        item.power !== null && item.power !== undefined
          ? toNumberOrZero(item.power)
          : calculatePowerWatts(item.voltage, item.current),
      voltage: toNumberOrZero(item.voltage),
      current: toNumberOrZero(item.current),
      energy:
        item.energy !== null && item.energy !== undefined
          ? toNumberOrZero(item.energy)
          : calculateEnergyFromVI(item.voltage, item.current),
      humidity: toNumberOrZero(item.humidity),
      pressure: toNumberOrZero(item.pressure),
      temperature: toNumberOrZero(item.temperature),
    }))

  return (
    <div className="telemetry-product space-y-6">
      <div className="space-y-2">
        <p className="hero-overline">Power Intelligence</p>
        <h1 className="hero-title text-4xl font-semibold">Telemetry Control Center</h1>
        <div className="hero-rule" />
        <p className="text-gray-600 mt-1">Monitor live power, environment, and meter performance in one view.</p>
      </div>

      <Card className="finance-card">
        <div className="flex flex-col md:flex-row gap-4">
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700 mb-2">Select Meter</label>
            <select
              value={selectedMeter}
              onChange={(e) => setSelectedMeter(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">Choose a meter...</option>
              {meters.map((meter) => (
                <option key={meter.id} value={meter.id}>
                  {meter.serial_number} - {meter.device_model}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Period</label>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="hourly">Hourly</option>
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </select>
          </div>
        </div>
        {selectedMeter && (
          <div className="mt-3 text-xs">
            <span
              className={`inline-flex items-center px-2 py-1 rounded-full font-medium ${
                mqttStatus.state === 'connected'
                  ? 'bg-green-100 text-green-700'
                  : mqttStatus.state === 'connecting' || mqttStatus.state === 'reconnecting'
                    ? 'bg-yellow-100 text-yellow-700'
                    : mqttStatus.state === 'disabled'
                      ? 'bg-gray-100 text-gray-700'
                      : 'bg-red-100 text-red-700'
              }`}
            >
              MQTT: {mqttStatus.state || 'unknown'}
            </span>
            {mqttStatus.message && <p className="mt-1 text-gray-600">{mqttStatus.message}</p>}
          </div>
        )}
      </Card>

      {!selectedMeter ? (
        <Card className="finance-card">
          <div className="text-center py-12">
            <Activity className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">Select a meter to view telemetry</h3>
            <p className="text-gray-500">Choose a meter from the dropdown above to see real-time data</p>
          </div>
        </Card>
      ) : loading ? (
        <div className="flex items-center justify-center h-64">
          <Loader size="lg" />
        </div>
      ) : (
        <>
          {stats && (
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
              <Card className="finance-card positive-card">
                <p className="text-sm text-gray-600 mb-1">Avg Power</p>
                <p className="metric-value text-3xl font-semibold text-gray-900">{parseFloat(stats.avg_power || 0).toFixed(2)} W</p>
              </Card>
              <Card className="finance-card positive-card">
                <p className="text-sm text-gray-600 mb-1">Total Energy</p>
                <p className="metric-value text-3xl font-semibold text-gray-900">{parseFloat(stats.total_energy || 0).toFixed(2)} kWh</p>
              </Card>
              <Card className="finance-card">
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 bg-orange-100 rounded-lg flex items-center justify-center">
                    <Gauge className="w-5 h-5 text-orange-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-600">Avg Current</p>
                    <p className="metric-value text-3xl font-semibold text-gray-900">{parseFloat(stats.avg_current || 0).toFixed(2)} A</p>
                  </div>
                </div>
              </Card>
              <Card className="finance-card">
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
                    <Droplets className="w-5 h-5 text-red-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-600">Temperature</p>
                    <p className="metric-value text-3xl font-semibold text-gray-900">{parseFloat(stats.avg_temperature || 0).toFixed(1)}°C</p>
                  </div>
                </div>
              </Card>
            </div>
          )}

          {latestEnvData && (
            <Card title="Live Environment Reading" className="finance-card">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 rounded-lg bg-red-50 border border-red-100">
                  <p className="text-sm text-gray-600 mb-1">Temperature</p>
                  <p className="metric-value text-3xl font-semibold text-red-700">{formatLiveValue(latestEnvData.temperature)}°C</p>
                </div>
                <div className="p-4 rounded-lg bg-blue-50 border border-blue-100">
                  <p className="text-sm text-gray-600 mb-1">Humidity</p>
                  <p className="metric-value text-3xl font-semibold text-blue-700">{formatLiveValue(latestEnvData.humidity)}%</p>
                </div>
                <div className="p-4 rounded-lg bg-purple-50 border border-purple-100">
                  <p className="text-sm text-gray-600 mb-1">Pressure</p>
                  <p className="metric-value text-3xl font-semibold text-purple-700">{formatLiveValue(latestEnvData.pressure, 0)} hPa</p>
                </div>
              </div>
              <p className="mt-3 text-xs text-gray-500">
                Last MQTT update:{' '}
                {latestEnvData.server_timestamp
                  ? format(new Date(latestEnvData.server_timestamp), 'MMM dd, HH:mm:ss')
                  : 'N/A'}
              </p>
            </Card>
          )}

          <Card title="Live Power Reading" className="finance-card">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <div className="p-4 rounded-lg bg-slate-50 border border-slate-100">
                <p className="text-sm text-gray-600 mb-1">Voltage</p>
                <p className="metric-value mono text-3xl font-semibold text-slate-800">{formatLiveValue(livePowerMetrics.voltage, 2)} V</p>
              </div>
              <div className="p-4 rounded-lg bg-slate-50 border border-slate-100">
                <p className="text-sm text-gray-600 mb-1">Current</p>
                <p className="metric-value mono text-3xl font-semibold text-slate-800">{formatLiveValue(livePowerMetrics.current, 3)} A</p>
              </div>
              <div className="p-4 rounded-lg bg-emerald-50 border border-emerald-100">
                <p className="text-sm text-gray-600 mb-1">Average Power</p>
                <p className="metric-value mono text-3xl font-semibold text-emerald-700">{formatLiveValue(livePowerMetrics.averagePowerWatts, 2)} W</p>
              </div>
              <div className="p-4 rounded-lg bg-indigo-50 border border-indigo-100">
                <p className="text-sm text-gray-600 mb-1">Energy</p>
                <p className="metric-value mono text-3xl font-semibold text-indigo-700">{formatLiveValue(livePowerMetrics.energyKwh, 4)} kWh</p>
              </div>
            </div>
            <p className="mt-3 text-xs text-gray-500">
              Last power update:{' '}
              {livePowerMetrics.receivedAt
                ? format(new Date(livePowerMetrics.receivedAt), 'MMM dd, HH:mm:ss')
                : 'N/A'}
            </p>
          </Card>

          <Card
            className="finance-card"
            title="Power Consumption"
            action={
              <button onClick={handleExport} className="flex items-center space-x-2 text-sm text-primary-600 hover:text-primary-700">
                <Download className="w-4 h-4" />
                <span>Export</span>
              </button>
            }
          >
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="power" stroke="#0ea5e9" strokeWidth={2} name="Power (W)" />
              </LineChart>
            </ResponsiveContainer>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title="Voltage & Current" className="finance-card">
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="voltage" stroke="#10b981" name="Voltage (V)" />
                  <Line type="monotone" dataKey="current" stroke="#f59e0b" name="Current (A)" />
                </LineChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Energy Consumption" className="finance-card">
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="energy" fill="#8b5cf6" name="Energy (kWh)" />
                </BarChart>
              </ResponsiveContainer>
            </Card>
          </div>

          <Card title="Raw Telemetry Data" className="finance-card">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Timestamp</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Voltage (V)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Current (A)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Power (W)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Energy (kWh)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Temperature (°C)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Humidity (%)</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Pressure (hPa)</th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {telemetryData.slice(0, 20).map((item) => (
                    <tr key={item.id} className="hover:bg-gray-50">
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {format(new Date(item.server_timestamp), 'MMM dd, HH:mm:ss')}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 mono">
                        {toNumberOrZero(item.voltage).toFixed(2)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 mono">
                        {toNumberOrZero(item.current).toFixed(3)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 mono">
                        {item.power !== null && item.power !== undefined
                          ? toNumberOrZero(item.power).toFixed(2)
                          : calculatePowerWatts(item.voltage, item.current).toFixed(2)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 mono">
                        {item.energy !== null && item.energy !== undefined
                          ? toNumberOrZero(item.energy).toFixed(4)
                          : calculateEnergyFromVI(item.voltage, item.current).toFixed(4)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {item.temperature !== null && item.temperature !== undefined
                          ? `${toNumberOrZero(item.temperature).toFixed(1)} °C`
                          : 'N/A'}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {item.humidity !== null && item.humidity !== undefined
                          ? `${toNumberOrZero(item.humidity).toFixed(1)} %`
                          : 'N/A'}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {item.pressure !== null && item.pressure !== undefined
                          ? `${toNumberOrZero(item.pressure).toFixed(0)} hPa`
                          : 'N/A'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Latest Diagnostics" className="finance-card">
            {diagnostics.length === 0 ? (
              <p className="text-sm text-gray-500">No diagnostics available.</p>
            ) : (
              <div className="space-y-3">
                {diagnostics.map((diag) => (
                  <div key={diag.id} className="p-3 border border-gray-200 rounded-lg">
                    <p className="text-sm font-semibold text-gray-900">{format(new Date(diag.timestamp), 'MMM dd, yyyy HH:mm')}</p>
                    <p className="text-xs text-gray-600 mt-1">
                      CPU: {diag.cpu_usage ?? 'N/A'}% • Free Mem: {diag.free_memory ?? 'N/A'} • Error: {diag.error_code || 'None'}
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      Sensors: V {diag.voltage_sensor_ok ? 'OK' : 'ERR'} • I {diag.current_sensor_ok ? 'OK' : 'ERR'} • T {diag.temp_sensor_ok ? 'OK' : 'ERR'}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  )
}

export default Telemetry
