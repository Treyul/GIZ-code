import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, RefreshCw, Save } from 'lucide-react'
import { adminOpsAPI, meterAPI } from '../../api'
import { useAuthStore } from '../../store/authStore'
import Card from '../../components/Card'
import toast from 'react-hot-toast'

const generateSerialNumber = () => {
  const digits = new Uint8Array(20)
  window.crypto.getRandomValues(digits)
  return Array.from(digits, (value) => String(value % 10)).join('')
}

const isInstallmentBillingMode = (billingMode) => String(billingMode || '').toUpperCase() === 'INSTALLMENT'

const AddMeter = () => {
  const navigate = useNavigate()
  const { user } = useAuthStore()
  const [saving, setSaving] = useState(false)
  const [users, setUsers] = useState([])
  const [loadingUsers, setLoadingUsers] = useState(false)
  const [billingModeOptions, setBillingModeOptions] = useState(['ENERGY', 'TIME'])
  const [formData, setFormData] = useState({
    serial_number: generateSerialNumber(),
    user: '',
    billing_mode: 'ENERGY',
    energy_rate: '20.00',
    time_rate: '10.00',
    device_model: 'Smart-DC-Logger-v1',
  })
  const [installmentData, setInstallmentData] = useState({
    total_cost: '',
    initial_deposit: '',
    term_days: '',
    start_date: '',
  })

  const parseUserRows = (data) => {
    if (Array.isArray(data)) return data
    if (Array.isArray(data?.results)) return data.results
    return []
  }

  const getUserValue = (userRow) => userRow?.id ?? userRow?.uuid ?? userRow?.user_id ?? ''

  const getUserLabel = (userRow) => {
    const fullName = [userRow?.first_name, userRow?.last_name].filter(Boolean).join(' ')
    const email = userRow?.email ? ` (${userRow.email})` : ''
    const role = userRow?.role ? ` - ${userRow.role}` : ''
    const fallbackId = userRow?.id ?? userRow?.uuid ?? userRow?.user_id ?? 'Unknown User'
    return `${fullName || fallbackId}${email}${role}`
  }

  const normalizeBillingModeChoices = (choices) => {
    if (!choices) return []
    if (Array.isArray(choices)) {
      return choices
        .map((choice) => {
          if (typeof choice === 'string') return choice
          if (typeof choice === 'object') return choice?.value || choice?.key || choice?.id
          return null
        })
        .filter(Boolean)
    }
    if (typeof choices === 'object') {
      return Object.keys(choices)
    }
    return []
  }

  const getBillingModeLabel = (value) => {
    const cleaned = String(value || '').replaceAll('_', ' ').toLowerCase()
    return cleaned.replace(/\b\w/g, (char) => char.toUpperCase())
  }

  useEffect(() => {
    const loadBillingModes = async () => {
      try {
        const response = await meterAPI.getCreateMeta()
        const postFields = response.data?.actions?.POST || response.data?.actions?.post || {}
        const billingField = postFields?.billing_mode || {}
        const rawChoices = billingField?.choices
        const options = normalizeBillingModeChoices(rawChoices)

        if (options.length > 0) {
          setBillingModeOptions(options)
          setFormData((prev) => ({
            ...prev,
            billing_mode: options.includes(prev.billing_mode) ? prev.billing_mode : options[0],
          }))
        }
      } catch (error) {
        setBillingModeOptions(['ENERGY', 'TIME'])
      }
    }

    loadBillingModes()
  }, [])

  useEffect(() => {
    const loadUsers = async () => {
      if (user?.role !== 'ADMIN') return

      try {
        setLoadingUsers(true)
        const response = await adminOpsAPI.list('users')
        const userRows = parseUserRows(response.data)
        setUsers(userRows)
      } catch (error) {
        toast.error('Failed to load users for meter assignment')
        setUsers([])
      } finally {
        setLoadingUsers(false)
      }
    }

    loadUsers()
  }, [user?.role])

  const handleChange = (e) => {
    setFormData((prev) => ({ ...prev, [e.target.name]: e.target.value }))
  }

  const regenerateSerialNumber = () => {
    setFormData((prev) => ({ ...prev, serial_number: generateSerialNumber() }))
  }

  const handleInstallmentChange = (e) => {
    setInstallmentData((prev) => ({ ...prev, [e.target.name]: e.target.value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()

    if (user?.role !== 'ADMIN') {
      toast.error('Only administrators can create meters')
      return
    }

    setSaving(true)
    try {
      const installmentMode = isInstallmentBillingMode(formData.billing_mode)
      const payload = {
        ...formData,
        serial_number: formData.serial_number || generateSerialNumber(),
      }

      if (installmentMode) {
        payload.billing_mode = 'INSTALLMENT'
        delete payload.energy_rate
        delete payload.time_rate
        payload.total_cost = parseFloat(installmentData.total_cost)
        payload.initial_deposit = parseFloat(installmentData.initial_deposit)
        payload.term_days = parseInt(installmentData.term_days, 10)
        if (installmentData.start_date) {
          payload.start_date = installmentData.start_date
        }
      } else {
        payload.energy_rate = parseFloat(formData.energy_rate)
        payload.time_rate = parseFloat(formData.time_rate)
      }

      if (installmentMode) {
        const totalCost = parseFloat(installmentData.total_cost)
        const initialDeposit = parseFloat(installmentData.initial_deposit)
        const termDays = parseInt(installmentData.term_days, 10)

        if (Number.isNaN(totalCost) || totalCost <= 0) {
          toast.error('Enter a valid total cost for the installment plan')
          return
        }

        if (Number.isNaN(initialDeposit) || initialDeposit < 0) {
          toast.error('Enter a valid initial deposit for the installment plan')
          return
        }

        if (Number.isNaN(termDays) || termDays <= 0) {
          toast.error('Enter a valid installment term in days')
          return
        }

        if (initialDeposit > totalCost) {
          toast.error('Initial deposit cannot be greater than total cost')
          return
        }
      }

      const response = await meterAPI.create(payload)
      const createdMeter = response.data?.data || response.data
      const meterId = createdMeter?.id

      if (!meterId) {
        throw new Error('Meter was created but no meter id was returned')
      }

      toast.success(installmentMode ? 'Meter and installment plan created successfully' : 'Meter created successfully')

      navigate(`/meters/${meterId}`)
    } catch (error) {
      const errorData = error.response?.data
      if (errorData?.serial_number) {
        regenerateSerialNumber()
      }
      const errorMessage =
        errorData?.serial_number?.[0] ||
        errorData?.user?.[0] ||
        errorData?.meter?.[0] ||
        errorData?.total_cost?.[0] ||
        errorData?.initial_deposit?.[0] ||
        errorData?.term_days?.[0] ||
        errorData?.non_field_errors?.[0] ||
        errorData?.detail ||
        'Failed to create meter'
      toast.error(errorMessage)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center space-x-3">
        <button
          onClick={() => navigate('/meters')}
          className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Add Meter</h1>
          <p className="text-gray-600 mt-1">Create a new meter linked to a user</p>
        </div>
      </div>

      <Card>
        {user?.role !== 'ADMIN' ? (
          <p className="text-sm text-red-600">Access denied. Only administrators can create meters.</p>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Serial Number</label>
              <div className="flex gap-2">
                <input
                  name="serial_number"
                  value={formData.serial_number}
                  className="w-full px-4 py-2 border border-gray-400 rounded-lg bg-slate-100 text-gray-900 font-mono tracking-wide focus:outline-none"
                  readOnly
                  required
                />
                <button
                  type="button"
                  onClick={regenerateSerialNumber}
                  className="inline-flex items-center gap-1 px-3 py-2 border border-gray-400 text-gray-800 bg-white rounded-lg text-sm hover:bg-gray-100"
                >
                  <RefreshCw className="w-4 h-4" />
                  Regenerate
                </button>
              </div>
              <p className="mt-1 text-xs text-gray-500">Auto-generated 20-digit unique serial number.</p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Create Meter For</label>
              <select
                name="user"
                value={formData.user}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 disabled:text-gray-700"
                disabled={loadingUsers || users.length === 0}
                required
              >
                <option value="">
                  {loadingUsers ? 'Loading users...' : users.length === 0 ? 'No users available' : 'Select a user'}
                </option>
                {users.map((userRow) => {
                  const userValue = getUserValue(userRow)
                  if (!userValue) return null

                  return (
                    <option key={String(userValue)} value={String(userValue)}>
                      {getUserLabel(userRow)}
                    </option>
                  )
                })}
              </select>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Billing Mode</label>
                <select
                  name="billing_mode"
                  value={formData.billing_mode}
                  onChange={handleChange}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  {billingModeOptions.map((mode) => (
                    <option key={mode} value={mode}>
                      {getBillingModeLabel(mode)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {isInstallmentBillingMode(formData.billing_mode) ? (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 space-y-4">
                <div>
                  <h2 className="text-base font-semibold text-emerald-950">Installment Plan Details</h2>
                  <p className="mt-1 text-sm text-emerald-800">
                    Configure the repayment plan for this meter. Prepaid fields are skipped for installment meters.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Total Cost (KSh)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      name="total_cost"
                      value={installmentData.total_cost}
                      onChange={handleInstallmentChange}
                      className="w-full px-4 py-2 border border-emerald-200 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="0.00"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Initial Deposit (KSh)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      name="initial_deposit"
                      value={installmentData.initial_deposit}
                      onChange={handleInstallmentChange}
                      className="w-full px-4 py-2 border border-emerald-200 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="0.00"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Installment Term (days)</label>
                    <input
                      type="number"
                      min="1"
                      name="term_days"
                      value={installmentData.term_days}
                      onChange={handleInstallmentChange}
                      className="w-full px-4 py-2 border border-emerald-200 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="30"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Start Date (optional)</label>
                    <input
                      type="date"
                      name="start_date"
                      value={installmentData.start_date}
                      onChange={handleInstallmentChange}
                      className="w-full px-4 py-2 border border-emerald-200 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                    />
                  </div>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">Energy Rate</label>
                  <input
                    type="number"
                    step="0.01"
                    name="energy_rate"
                    value={formData.energy_rate}
                    onChange={handleChange}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">Time Rate</label>
                  <input
                    type="number"
                    step="0.01"
                    name="time_rate"
                    value={formData.time_rate}
                    onChange={handleChange}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Device Model</label>
              <input
                name="device_model"
                value={formData.device_model}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center space-x-2 px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                <span>{saving ? 'Saving...' : 'Create Meter'}</span>
              </button>
            </div>
          </form>
        )}
      </Card>
    </div>
  )
}

export default AddMeter
