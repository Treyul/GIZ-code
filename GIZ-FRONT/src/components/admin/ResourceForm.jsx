import { useState, useEffect } from 'react'
import { Eye, EyeOff, AlertCircle } from 'lucide-react'

// Field type detection and configuration
const fieldConfigs = {
  // User/Auth fields
  email: { type: 'email', label: 'Email', placeholder: 'user@example.com' },
  first_name: { type: 'text', label: 'First Name' },
  last_name: { type: 'text', label: 'Last Name' },
  password: { type: 'password', label: 'Password', placeholder: 'Enter password' },
  role: {
    type: 'select',
    label: 'Role',
    options: ['CUSTOMER', 'ADMIN', 'STAFF', 'METER_OPERATOR']
  },
  is_active: { type: 'checkbox', label: 'Active' },
  is_verified: { type: 'checkbox', label: 'Verified' },
  name: { type: 'text', label: 'Name' },
  token: { type: 'text', label: 'Token', readOnly: true },
  jti: { type: 'text', label: 'JTI', readOnly: true },

  // Meter fields
  serial_number: { type: 'text', label: 'Serial Number' },
  owner: { type: 'number', label: 'Owner ID' },
  owner_name: { type: 'text', label: 'Owner Full Name' },
  user: { type: 'number', label: 'User ID' },
  meter: { type: 'number', label: 'Meter ID' },

  // Alert fields
  alert_type: {
    type: 'select',
    label: 'Alert Type',
    options: ['LOW_CREDIT', 'DISCONNECTED', 'HIGH_USAGE', 'FRAUD_DETECTED']
  },
  severity: {
    type: 'select',
    label: 'Severity',
    options: ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
  },
  message: { type: 'textarea', label: 'Message' },
  status: {
    type: 'select',
    label: 'Status',
    options: ['ACTIVE', 'RESOLVED', 'ACKNOWLEDGED']
  },

  // Event fields
  event_type: {
    type: 'select',
    label: 'Event Type',
    options: ['LOAD_CONTROL', 'RECONNECT', 'DISCONNECT', 'FIRMWARE_UPDATE']
  },

  // Payment fields
  amount: { type: 'number', label: 'Amount', step: '0.01', min: '0' },
  payment_method: {
    type: 'select',
    label: 'Payment Method',
    options: ['MPESA', 'BANK_TRANSFER', 'CARD', 'CASH']
  },
  receipt_number: { type: 'text', label: 'Receipt Number' },

  // Transaction fields
  transaction_type: {
    type: 'select',
    label: 'Transaction Type',
    options: ['CREDIT', 'DEBIT', 'ADJUSTMENT', 'REFUND']
  },
  balance_after: { type: 'number', label: 'Balance After', step: '0.01' },
  description: { type: 'textarea', label: 'Description' },

  // Telemetry fields
  voltage: { type: 'number', label: 'Voltage (V)', step: '0.01', min: '0' },
  current: { type: 'number', label: 'Current (A)', step: '0.01', min: '0' },
  power: { type: 'number', label: 'Power (W)', step: '0.01', min: '0' },
  energy: { type: 'number', label: 'Energy (kWh)', step: '0.01', min: '0' },
  period_type: {
    type: 'select',
    label: 'Period Type',
    options: ['daily', 'weekly', 'monthly', 'yearly']
  },
  average_voltage: { type: 'number', label: 'Average Voltage (V)', step: '0.01' },
  total_energy: { type: 'number', label: 'Total Energy (kWh)', step: '0.01' }
}

const getFieldConfig = (key, value) => {
  // Return predefined config if exists
  if (fieldConfigs[key]) return fieldConfigs[key]

  // Auto-detect type from value
  if (typeof value === 'boolean') {
    return { type: 'checkbox', label: formatLabel(key) }
  }
  if (typeof value === 'number') {
    return { type: 'number', label: formatLabel(key) }
  }
  if (typeof value === 'object') {
    return { type: 'json', label: formatLabel(key) }
  }

  // Default to text
  return { type: 'text', label: formatLabel(key) }
}

const formatLabel = (key) => {
  return key
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
}

const ResourceForm = ({ payload, onPayloadChange, excludeFields = ['id'] }) => {
  const [formData, setFormData] = useState(payload)
  const [showPassword, setShowPassword] = useState({})
  const [jsonErrors, setJsonErrors] = useState({})

  useEffect(() => {
    setFormData(payload)
  }, [payload])

  useEffect(() => {
    onPayloadChange(formData)
  }, [formData])

  const handleChange = (key, value, fieldType) => {
    let finalValue = value

    if (fieldType === 'number') {
      finalValue = value === '' ? '' : parseFloat(value)
    } else if (fieldType === 'checkbox') {
      finalValue = value
    } else if (fieldType === 'json') {
      try {
        finalValue = JSON.parse(value)
        setJsonErrors((prev) => {
          const newErrors = { ...prev }
          delete newErrors[key]
          return newErrors
        })
      } catch {
        setJsonErrors((prev) => ({ ...prev, [key]: 'Invalid JSON' }))
        finalValue = value
      }
    }

    setFormData((prev) => ({
      ...prev,
      [key]: finalValue
    }))
  }

  const renderField = (key, value) => {
    const config = getFieldConfig(key, value)
    const isReadOnly = config.readOnly || false

    const commonProps = {
      className: 'w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100'
    }

    switch (config.type) {
      case 'text':
      case 'email':
        return (
          <input
            type={config.type}
            value={value || ''}
            onChange={(e) => handleChange(key, e.target.value, config.type)}
            placeholder={config.placeholder || `Enter ${config.label.toLowerCase()}`}
            disabled={isReadOnly}
            {...commonProps}
          />
        )

      case 'password':
        const isShown = showPassword[key]
        return (
          <div className="relative">
            <input
              type={isShown ? 'text' : 'password'}
              value={value || ''}
              onChange={(e) => handleChange(key, e.target.value, 'text')}
              placeholder={config.placeholder}
              {...commonProps}
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => ({ ...prev, [key]: !prev[key] }))}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-700"
            >
              {isShown ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
        )

      case 'number':
        return (
          <input
            type="number"
            value={value || ''}
            onChange={(e) => handleChange(key, e.target.value, 'number')}
            step={config.step || '1'}
            min={config.min}
            disabled={isReadOnly}
            {...commonProps}
          />
        )

      case 'checkbox':
        return (
          <div className="flex items-center h-10">
            <input
              type="checkbox"
              checked={value || false}
              onChange={(e) => handleChange(key, e.target.checked, 'checkbox')}
              className="w-4 h-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500 cursor-pointer"
              disabled={isReadOnly}
            />
          </div>
        )

      case 'select':
        return (
          <select
            value={value || ''}
            onChange={(e) => handleChange(key, e.target.value, 'select')}
            disabled={isReadOnly}
            {...commonProps}
          >
            <option value="">-- Select {config.label} --</option>
            {config.options?.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        )

      case 'textarea':
        return (
          <textarea
            value={value || ''}
            onChange={(e) => handleChange(key, e.target.value, 'textarea')}
            placeholder={`Enter ${config.label.toLowerCase()}`}
            rows="3"
            disabled={isReadOnly}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100 resize-none"
          />
        )

      case 'json':
        return (
          <div>
            <textarea
              value={typeof value === 'string' ? value : JSON.stringify(value, null, 2)}
              onChange={(e) => handleChange(key, e.target.value, 'json')}
              rows="4"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-xs font-mono focus:outline-none focus:ring-2 focus:ring-primary-500 resize-none"
            />
            {jsonErrors[key] && (
              <p className="text-red-600 text-xs mt-1 flex items-center gap-1">
                <AlertCircle className="w-3 h-3" />
                {jsonErrors[key]}
              </p>
            )}
          </div>
        )

      default:
        return (
          <input
            type="text"
            value={value || ''}
            onChange={(e) => handleChange(key, e.target.value, 'text')}
            {...commonProps}
          />
        )
    }
  }

  const displayKeys = Object.keys(formData).filter((key) => !excludeFields.includes(key))

  return (
    <div className="space-y-4">
      {displayKeys.length === 0 ? (
        <p className="text-sm text-gray-500">No fields to display</p>
      ) : (
        displayKeys.map((key) => {
          const config = getFieldConfig(key, formData[key])
          return (
            <div key={key}>
              <label className="block text-sm font-medium text-gray-700 mb-1.5">
                {config.label}
              </label>
              {renderField(key, formData[key])}
            </div>
          )
        })
      )}
    </div>
  )
}

export default ResourceForm
