import { useEffect, useMemo, useState } from 'react'
import { CreditCard, Plus, RefreshCw, Search, Sparkles } from 'lucide-react'
import { format } from 'date-fns'
import toast from 'react-hot-toast'

import { paymentAPI } from '../../api'
import { useMeterStore } from '../../store/meterStore'
import Card from '../../components/Card'
import Loader from '../../components/Loader'
import Modal from '../../components/Modal'

const emptyInitiationForm = {
  meter_id: '',
  amount: '',
  phone_number: '',
}

const formatCurrency = (value) => `KSh ${parseFloat(value || 0).toFixed(2)}`

const parseAmount = (value) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null
}

const normalizeStatus = (status) => String(status || '').toUpperCase()

const buildPurchasePreview = (meter, amount, installmentPlan) => {
  const parsedAmount = parseAmount(amount)
  if (!meter || !parsedAmount) {
    return null
  }

  const billingMode = normalizeStatus(meter.billing_mode || 'ENERGY')

  if (billingMode === 'INSTALLMENT') {
    const remainingBalance = parseAmount(installmentPlan?.remaining_balance)
    return {
      title: 'Installment payment',
      value: formatCurrency(parsedAmount),
      unit: 'applied to balance',
      description: remainingBalance !== null
        ? `Remaining balance after payment: ${formatCurrency(Math.max(remainingBalance - parsedAmount, 0))}`
        : 'This amount will be applied to the active installment plan.',
    }
  }

  if (billingMode === 'TIME') {
    const timeRate = parseAmount(meter.time_rate)
    if (!timeRate) {
      return {
        title: 'Estimated time',
        value: 'Unavailable',
        unit: '',
        description: 'Set a valid time rate for this meter to preview the purchase.',
      }
    }

    const hours = parsedAmount / timeRate
    return {
      title: 'Estimated time',
      value: `${hours.toFixed(2)} hours`,
      unit: `at KSh ${timeRate.toFixed(2)} per hour`,
      description: 'This is the estimated runtime that the selected amount will buy.',
    }
  }

  const energyRate = parseAmount(meter.energy_rate)
  if (!energyRate) {
    return {
      title: 'Estimated tokens',
      value: 'Unavailable',
      unit: '',
      description: 'Set a valid energy rate for this meter to preview the purchase.',
    }
  }

  const units = parsedAmount / energyRate
  return {
    title: 'Estimated tokens',
    value: `${units.toFixed(2)} kWh`,
    unit: `at KSh ${energyRate.toFixed(2)} per kWh`,
    description: 'This is the estimated energy token value that the selected amount will buy.',
  }
}

const getStatusColor = (status) => {
  const colors = {
    COMPLETED: 'bg-green-100 text-green-800',
    PENDING: 'bg-yellow-100 text-yellow-800',
    FAILED: 'bg-red-100 text-red-800',
    CANCELLED: 'bg-gray-100 text-gray-800',
    PROCESSING: 'bg-blue-100 text-blue-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

const getResultColor = (resultCode) => {
  if (resultCode === null || resultCode === undefined || resultCode === '') {
    return 'bg-gray-100 text-gray-700'
  }
  return Number(resultCode) === 0 ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
}

const fieldValue = (value) => value || 'N/A'

const Payments = () => {
  const { meters, fetchMeters } = useMeterStore()
  const [payments, setPayments] = useState([])
  const [transactions, setTransactions] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [checkingId, setCheckingId] = useState('')
  const [showInitiateModal, setShowInitiateModal] = useState(false)
  const [showDetailModal, setShowDetailModal] = useState(false)
  const [selectedPayment, setSelectedPayment] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [initiationForm, setInitiationForm] = useState(emptyInitiationForm)
  const [submitting, setSubmitting] = useState(false)
  const [installmentPlan, setInstallmentPlan] = useState(null)
  const [loadingInstallmentPlan, setLoadingInstallmentPlan] = useState(false)

  useEffect(() => {
    loadPageData()
    fetchMeters()
  }, [])

  const loadPageData = async () => {
    setLoading(true)
    try {
      const [paymentRes, statsRes, txRes] = await Promise.all([
        paymentAPI.list(),
        paymentAPI.getStats(),
        paymentAPI.getTransactions({ limit: 10 }),
      ])
      setPayments(paymentRes.data.results || paymentRes.data || [])
      setStats(statsRes.data)
      setTransactions(txRes.data.results || txRes.data || [])
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to load payments')
    } finally {
      setLoading(false)
    }
  }

  const handleInitiationChange = (e) => {
    setInitiationForm((prev) => ({ ...prev, [e.target.name]: e.target.value }))
  }

  const openInitiationModal = () => {
    setInitiationForm(emptyInitiationForm)
    setInstallmentPlan(null)
    setShowInitiateModal(true)
  }

  useEffect(() => {
    const loadPlan = async () => {
      const meter = meters.find((m) => String(m.id) === String(initiationForm.meter_id))
      if (!meter || meter.billing_mode !== 'INSTALLMENT') {
        setInstallmentPlan(null)
        return
      }

      try {
        setLoadingInstallmentPlan(true)
        const response = await paymentAPI.getInstallmentPlan(meter.id)
        setInstallmentPlan(response.data)
      } catch (error) {
        setInstallmentPlan(null)
      } finally {
        setLoadingInstallmentPlan(false)
      }
    }

    loadPlan()
  }, [initiationForm.meter_id, meters])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const payload = {
        meter_id: initiationForm.meter_id,
        amount: initiationForm.amount,
        phone_number: initiationForm.phone_number,
      }

      const selectedMode = selectedMeter?.billing_mode
      if (selectedMode === 'INSTALLMENT') {
        await paymentAPI.initiateInstallment(payload)
      } else {
        await paymentAPI.initiate(payload)
      }

      toast.success('STK push sent. Check your phone to approve the payment.')
      setShowInitiateModal(false)
      setInitiationForm(emptyInitiationForm)
      setInstallmentPlan(null)
      await loadPageData()
    } catch (error) {
      const errorData = error.response?.data
      const errorMessage =
        errorData?.detail ||
        errorData?.error ||
        errorData?.phone_number?.[0] ||
        errorData?.amount?.[0] ||
        errorData?.meter_id?.[0] ||
        'Failed to initiate payment'
      toast.error(errorMessage)
    } finally {
      setSubmitting(false)
    }
  }

  const handleCheckStatus = async (payment) => {
    const checkoutRequestId = payment.mpesa_transaction_id || payment.checkout_request_id
    if (!checkoutRequestId) {
      toast.error('Missing Checkout Request ID for this payment')
      return
    }

    setCheckingId(payment.id)
    try {
      await paymentAPI.checkStatus(checkoutRequestId)

      toast.success('Payment status refreshed')
      await loadPageData()
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to check payment status')
    } finally {
      setCheckingId('')
    }
  }

  const openPaymentDetail = async (payment) => {
    try {
      const response = await paymentAPI.get(payment.id)
      setSelectedPayment(response.data)
      setShowDetailModal(true)
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to load payment details')
    }
  }

  const filteredPayments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return payments
    return payments.filter((payment) => {
      const haystack = [
        payment.reference_number,
        payment.status,
        payment.payment_method,
        payment.amount,
        payment.mpesa_transaction_id,
        payment.mpesa_receipt_number,
        payment.checkout_request_id,
        payment.meter?.serial_number,
        payment.meter?.meter_number,
        payment.meter_serial,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      return haystack.includes(query)
    })
  }, [payments, searchQuery])

  const selectedMeter = meters.find((meter) => String(meter.id) === String(initiationForm.meter_id))
  const isInstallmentMeter = selectedMeter?.billing_mode === 'INSTALLMENT'
  const purchasePreview = useMemo(
    () => buildPurchasePreview(selectedMeter, initiationForm.amount, installmentPlan),
    [initiationForm.amount, installmentPlan, selectedMeter]
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 text-blue-700 text-xs font-semibold">
            <Sparkles className="w-3.5 h-3.5" />
            STK Push + Payment Tracking
          </div>
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Payments</h1>
            <p className="text-gray-600 mt-1">
              Initiate payments, track checkout requests, and inspect full M-Pesa metadata.
            </p>
          </div>
        </div>

        <button
          onClick={openInitiationModal}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
        >
          <Plus className="w-5 h-5" />
          <span>New Payment</span>
        </button>
      </div>

      {stats && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <Card>
            <p className="text-sm text-gray-600">Total Payments</p>
            <p className="text-2xl font-bold text-gray-900">{formatCurrency(stats.total_payments)}</p>
          </Card>
          <Card>
            <p className="text-sm text-gray-600">Payment Count</p>
            <p className="text-2xl font-bold text-gray-900">{stats.payment_count || 0}</p>
          </Card>
          <Card>
            <p className="text-sm text-gray-600">Average Payment</p>
            <p className="text-2xl font-bold text-gray-900">{formatCurrency(stats.average_payment)}</p>
          </Card>
          <Card>
            <p className="text-sm text-gray-600">Last Payment</p>
            <p className="text-sm font-semibold text-gray-900 mt-2">
              {stats.last_payment_date ? format(new Date(stats.last_payment_date), 'MMM dd, yyyy HH:mm') : 'N/A'}
            </p>
          </Card>
        </div>
      )}

      <Card>
          <div className="flex flex-col lg:flex-row lg:items-center gap-3 lg:justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">Payment History</h2>
            <p className="text-sm text-gray-500">Search by receipt, checkout ID, reference, or meter number.</p>
          </div>
          <div className="relative w-full lg:w-96">
            <Search className="w-4 h-4 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search payments..."
              className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64">
            <Loader size="lg" />
          </div>
        ) : filteredPayments.length === 0 ? (
          <div className="text-center py-12">
            <CreditCard className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No payments found</h3>
            <p className="text-gray-500 mb-6">Start an STK push to generate your first payment.</p>
            <button
              onClick={openInitiationModal}
              className="inline-flex items-center space-x-2 px-6 py-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
            >
              <Plus className="w-5 h-5" />
              <span>New Payment</span>
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Date</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Meter</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Receipt Number</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {filteredPayments.map((payment) => (
                  <tr
                    key={payment.id}
                    className="hover:bg-gray-50 cursor-pointer"
                    onClick={() => openPaymentDetail(payment)}
                  >
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {payment.created_at ? format(new Date(payment.created_at), 'MMM dd, yyyy HH:mm') : 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {payment.meter?.serial_number || payment.meter_serial || 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-semibold text-gray-900">
                      {formatCurrency(payment.amount)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex flex-col gap-1">
                        <span className={`inline-flex w-fit px-2 py-1 text-xs font-semibold rounded-full ${getStatusColor(payment.status)}`}>
                          {payment.status || 'UNKNOWN'}
                        </span>
                        {payment.mpesa_result_code !== null && payment.mpesa_result_code !== undefined && (
                          <span className={`inline-flex w-fit px-2 py-1 text-xs font-semibold rounded-full ${getResultColor(payment.mpesa_result_code)}`}>
                            Result {payment.mpesa_result_code}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {payment.mpesa_receipt_number || payment.reference_number || payment.mpesa_transaction_id || 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Recent Credit Transactions">
        {transactions.length === 0 ? (
          <p className="text-sm text-gray-500">No credit transactions found.</p>
        ) : (
          <div className="space-y-3">
            {transactions.slice(0, 10).map((tx) => (
              <div key={tx.id} className="p-3 border border-gray-200 rounded-lg flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-gray-900">{tx.transaction_type}</p>
                  <p className="text-xs text-gray-500 mt-1">
                    {tx.meter_serial || 'N/A'} • {tx.reference_number || 'No reference'} •{' '}
                    {tx.timestamp ? format(new Date(tx.timestamp), 'MMM dd, yyyy HH:mm') : 'N/A'}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-semibold text-gray-900">{formatCurrency(tx.amount)}</p>
                  <p className="text-xs text-gray-500 mt-1">Bal: {formatCurrency(tx.balance_after)}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal
        isOpen={showInitiateModal}
        onClose={() => setShowInitiateModal(false)}
        title="Initiate STK Push"
        size="lg"
      >
        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
            <div className="lg:col-span-3 space-y-4">
              <div className="rounded-xl border border-blue-100 bg-blue-50/70 p-4">
                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                    <Sparkles className="w-5 h-5 text-blue-700" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-blue-900">Prompt mode</p>
                    <p className="text-sm text-blue-800 mt-1">
                      {isInstallmentMeter
                        ? 'Installment meter selected. Payment will be applied to the installment plan (not token/credit).'
                        : 'Choose the meter, amount, and phone number. We’ll send the STK prompt to the phone number you enter.'}
                    </p>
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Select Meter</label>
                <select
                  name="meter_id"
                  value={initiationForm.meter_id}
                  onChange={handleInitiationChange}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  required
                >
                  <option value="">Choose a meter...</option>
                  {meters.map((meter) => (
                    <option key={meter.id} value={meter.id}>
                      {meter.serial_number} - {meter.billing_mode || 'ENERGY'}
                    </option>
                  ))}
                </select>
                {selectedMeter && (
                  <p className="mt-2 text-xs text-gray-500">
                    Selected meter: <span className="font-medium text-gray-700">{selectedMeter.serial_number}</span>
                  </p>
                )}
              </div>

              {isInstallmentMeter && (
                <div className="rounded-xl border border-emerald-100 bg-emerald-50/70 p-4 space-y-2">
                  <p className="text-sm font-semibold text-emerald-900">Installment Plan</p>
                  {loadingInstallmentPlan ? (
                    <p className="text-sm text-emerald-800">Loading plan details...</p>
                  ) : installmentPlan ? (
                    <div className="text-sm text-emerald-900 space-y-1">
                      <p>Total Cost: <span className="font-semibold">{formatCurrency(installmentPlan.total_cost)}</span></p>
                      <p>Initial Deposit: <span className="font-semibold">{formatCurrency(installmentPlan.initial_deposit)}</span></p>
                      <p>Total Paid: <span className="font-semibold">{formatCurrency(installmentPlan.total_paid)}</span></p>
                      <p>Remaining: <span className="font-semibold">{formatCurrency(installmentPlan.remaining_balance)}</span></p>
                      <p>Status: <span className="font-semibold">{installmentPlan.status}</span></p>
                    </div>
                  ) : (
                    <p className="text-sm text-emerald-800">No active installment plan found for this meter.</p>
                  )}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Amount (KSh)</label>
                <input
                  type="number"
                  name="amount"
                  value={initiationForm.amount}
                  onChange={handleInitiationChange}
                  min="1"
                  step="0.01"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="100.00"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">M-Pesa Phone Number</label>
                <input
                  type="tel"
                  name="phone_number"
                  value={initiationForm.phone_number}
                  onChange={handleInitiationChange}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="254712345678"
                  required
                />
                <p className="mt-2 text-xs text-gray-500">Use the format 2547XXXXXXXX or +2547XXXXXXXX.</p>
              </div>
            </div>

            <div className="lg:col-span-2">
              <div className="rounded-xl border border-gray-200 bg-gray-50 p-4 sticky top-0 space-y-3">
                <p className="text-sm font-semibold text-gray-900">Payment summary</p>
                <div className="space-y-2 text-sm text-gray-700">
                  <div className="flex items-center justify-between gap-3">
                    <span>Meter</span>
                    <span className="font-medium text-gray-900">{selectedMeter?.serial_number || 'Select a meter'}</span>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <span>Billing Mode</span>
                    <span className="font-medium text-gray-900">{selectedMeter?.billing_mode || 'N/A'}</span>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <span>Amount</span>
                    <span className="font-medium text-gray-900">{initiationForm.amount ? formatCurrency(initiationForm.amount) : 'KSh 0.00'}</span>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <span>Phone</span>
                    <span className="font-medium text-gray-900">{initiationForm.phone_number || 'N/A'}</span>
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-gray-200 p-3 text-xs text-gray-600">
                  <p className="font-semibold text-gray-900 mb-1">What happens next?</p>
                  <p>
                    {isInstallmentMeter
                      ? 'We’ll send an STK push. Once approved, the payment reduces your installment remaining balance.'
                      : 'We’ll send an STK push. Once approved, the backend converts the amount into time or energy tokens and publishes to MQTT.'}
                  </p>
                </div>

                <div className="rounded-lg border border-dashed border-primary-200 bg-primary-50/60 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-primary-700">Estimated purchase</p>
                  {purchasePreview ? (
                    <div className="mt-2 space-y-1">
                      <p className="text-lg font-bold text-gray-900">{purchasePreview.value}</p>
                      <p className="text-xs text-gray-600">{purchasePreview.unit}</p>
                      <p className="text-xs text-gray-500">{purchasePreview.description}</p>
                    </div>
                  ) : (
                    <p className="mt-2 text-sm text-gray-500">
                      Select a meter and enter an amount to preview the time or tokens being purchased.
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={() => setShowInitiateModal(false)}
              className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50"
            >
              <CreditCard className="w-4 h-4" />
              <span>
                {submitting
                  ? 'Sending STK Push...'
                  : isInstallmentMeter
                    ? 'Pay Installment'
                    : 'Initiate Payment'}
              </span>
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={showDetailModal}
        onClose={() => setShowDetailModal(false)}
        title="Payment Details"
        size="lg"
      >
        {!selectedPayment ? (
          <div className="py-10 flex justify-center">
            <Loader size="md" />
          </div>
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card>
                <p className="text-xs text-gray-500 uppercase tracking-wide">Reference</p>
                <p className="mt-2 text-lg font-semibold text-gray-900">{fieldValue(selectedPayment.reference_number)}</p>
              </Card>
              <Card>
                <p className="text-xs text-gray-500 uppercase tracking-wide">Status</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${getStatusColor(selectedPayment.status)}`}>
                    {fieldValue(selectedPayment.status)}
                  </span>
                  {selectedPayment.mpesa_result_code !== null && selectedPayment.mpesa_result_code !== undefined && (
                    <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${getResultColor(selectedPayment.mpesa_result_code)}`}>
                      Result {selectedPayment.mpesa_result_code}
                    </span>
                  )}
                </div>
              </Card>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card>
                <p className="text-xs text-gray-500 uppercase tracking-wide">Meter</p>
                <p className="mt-2 text-sm font-semibold text-gray-900">{selectedPayment.meter?.serial_number || selectedPayment.meter_serial || 'N/A'}</p>
              </Card>
              <Card>
                <p className="text-xs text-gray-500 uppercase tracking-wide">Amount</p>
                <p className="mt-2 text-sm font-semibold text-gray-900">{formatCurrency(selectedPayment.amount)}</p>
              </Card>
            </div>

            <Card title="M-Pesa Metadata">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-gray-500">Checkout Request ID</p>
                  <p className="font-medium text-gray-900 break-all">{fieldValue(selectedPayment.mpesa_transaction_id)}</p>
                </div>
                <div>
                  <p className="text-gray-500">Merchant Request ID</p>
                  <p className="font-medium text-gray-900 break-all">{fieldValue(selectedPayment.mpesa_merchant_request_id)}</p>
                </div>
                <div>
                  <p className="text-gray-500">Receipt Number</p>
                  <p className="font-medium text-gray-900">{fieldValue(selectedPayment.mpesa_receipt_number)}</p>
                </div>
                <div>
                  <p className="text-gray-500">Result Description</p>
                  <p className="font-medium text-gray-900">{fieldValue(selectedPayment.mpesa_result_desc)}</p>
                </div>
                <div>
                  <p className="text-gray-500">Transaction Date</p>
                  <p className="font-medium text-gray-900">
                    {selectedPayment.mpesa_transaction_date
                      ? format(new Date(selectedPayment.mpesa_transaction_date), 'MMM dd, yyyy HH:mm')
                      : 'N/A'}
                  </p>
                </div>
                <div>
                  <p className="text-gray-500">Completed At</p>
                  <p className="font-medium text-gray-900">
                    {selectedPayment.completed_at ? format(new Date(selectedPayment.completed_at), 'MMM dd, yyyy HH:mm') : 'N/A'}
                  </p>
                </div>
              </div>
            </Card>

            <div className="flex items-center justify-end gap-3">
              {selectedPayment.status === 'PENDING' && (
                <button
                  onClick={() => handleCheckStatus(selectedPayment)}
                  disabled={checkingId === selectedPayment.id}
                  className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors disabled:opacity-50"
                >
                  <RefreshCw className={`w-4 h-4 ${checkingId === selectedPayment.id ? 'animate-spin' : ''}`} />
                  {checkingId === selectedPayment.id ? 'Checking...' : 'Check Status'}
                </button>
              )}
              <button
                type="button"
                onClick={() => setShowDetailModal(false)}
                className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}

export default Payments
