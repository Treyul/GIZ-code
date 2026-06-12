import jsPDF from 'jspdf'
import html2canvas from 'html2canvas'
import * as XLSX from 'xlsx'

/**
 * Format statistics data for export
 */
export const formatExportData = (stats) => {
  return {
    exportDate: new Date().toISOString(),
    ...stats,
  }
}

/**
 * Export statistics to PDF
 */
export const exportToPDF = async (stats, filename = 'smart-energy-statistics.pdf') => {
  const doc = new jsPDF('p', 'mm', 'a4')
  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  let yPosition = 15

  // Header
  doc.setFontSize(20)
  doc.setTextColor(51, 108, 196)
  doc.text('Smart Energy Logger', pageWidth / 2, yPosition, { align: 'center' })
  
  yPosition += 10
  doc.setFontSize(12)
  doc.setTextColor(100, 100, 100)
  doc.text(`Statistics Report - ${new Date().toLocaleDateString()}`, pageWidth / 2, yPosition, { align: 'center' })
  
  yPosition += 15
  doc.setDrawColor(51, 108, 196)
  doc.line(10, yPosition - 2, pageWidth - 10, yPosition - 2)
  
  // Users Section
  yPosition += 5
  doc.setFontSize(14)
  doc.setTextColor(51, 108, 196)
  doc.text('👥 Users Overview', 15, yPosition)
  yPosition += 8
  doc.setFontSize(11)
  doc.setTextColor(50, 50, 50)
  
  const userStats = [
    [`Total Users`, stats.users?.total_count || 0],
    [`Active Users`, stats.users?.active_count || 0],
    [`Inactive Users`, stats.users?.inactive_count || 0],
    [`Verified Users`, stats.users?.verified_count || 0],
    [`By Role - Admin`, stats.users?.by_role?.ADMIN || 0],
    [`By Role - Customer`, stats.users?.by_role?.CUSTOMER || 0],
    [`By Role - Staff`, stats.users?.by_role?.STAFF || 0],
  ]
  
  userStats.forEach(([label, value]) => {
    doc.text(`${label}:`, 20, yPosition)
    doc.text(String(value), 100, yPosition)
    yPosition += 6
  })
  
  // Meters Section
  yPosition += 5
  doc.setFontSize(14)
  doc.setTextColor(51, 108, 196)
  doc.text('📊 Meters Overview', 15, yPosition)
  yPosition += 8
  doc.setFontSize(11)
  doc.setTextColor(50, 50, 50)
  
  const meterStats = [
    [`Total Meters`, stats.meters?.total_count || 0],
    [`Active Meters`, stats.meters?.active_count || 0],
    [`Inactive Meters`, stats.meters?.inactive_count || 0],
    [`By Status - Active`, stats.meters?.by_status?.ACTIVE || 0],
    [`By Status - Inactive`, stats.meters?.by_status?.INACTIVE || 0],
  ]
  
  meterStats.forEach(([label, value]) => {
    doc.text(`${label}:`, 20, yPosition)
    doc.text(String(value), 100, yPosition)
    yPosition += 6
  })
  
  // Payments Section
  yPosition += 5
  doc.setFontSize(14)
  doc.setTextColor(51, 108, 196)
  doc.text('💳 Payment Statistics', 15, yPosition)
  yPosition += 8
  doc.setFontSize(11)
  doc.setTextColor(50, 50, 50)
  
  const paymentStats = [
    [`Total Payments`, stats.payments?.total_count || 0],
    [`Total Amount (KSh)`, `${(stats.payments?.total_amount || 0).toFixed(2)}`],
    [`Average Payment (KSh)`, `${(stats.payments?.average_amount || 0).toFixed(2)}`],
    [`Completed Payments`, stats.payments?.by_status?.COMPLETED || 0],
    [`Pending Payments`, stats.payments?.by_status?.PENDING || 0],
    [`Failed Payments`, stats.payments?.by_status?.FAILED || 0],
    [`M-PESA Payments`, stats.payments?.by_method?.MPESA || 0],
    [`Bank Payments`, stats.payments?.by_method?.BANK_TRANSFER || 0],
  ]
  
  paymentStats.forEach(([label, value]) => {
    if (yPosition > pageHeight - 20) {
      doc.addPage()
      yPosition = 15
    }
    doc.text(`${label}:`, 20, yPosition)
    doc.text(String(value), 100, yPosition)
    yPosition += 6
  })
  
  // Alerts Section
  yPosition += 5
  if (yPosition > pageHeight - 40) {
    doc.addPage()
    yPosition = 15
  }
  doc.setFontSize(14)
  doc.setTextColor(51, 108, 196)
  doc.text('⚠️ Meter Alerts', 15, yPosition)
  yPosition += 8
  doc.setFontSize(11)
  doc.setTextColor(50, 50, 50)
  
  const alertStats = [
    [`Total Alerts`, stats.alerts?.total_count || 0],
    [`Active Alerts`, stats.alerts?.active_count || 0],
    [`Resolved Alerts`, stats.alerts?.resolved_count || 0],
    [`Critical Severity`, stats.alerts?.by_severity?.CRITICAL || 0],
    [`High Severity`, stats.alerts?.by_severity?.HIGH || 0],
    [`Medium Severity`, stats.alerts?.by_severity?.MEDIUM || 0],
    [`Low Severity`, stats.alerts?.by_severity?.LOW || 0],
  ]
  
  alertStats.forEach(([label, value]) => {
    if (yPosition > pageHeight - 20) {
      doc.addPage()
      yPosition = 15
    }
    doc.text(`${label}:`, 20, yPosition)
    doc.text(String(value), 100, yPosition)
    yPosition += 6
  })
  
  // Telemetry Section
  yPosition += 5
  if (yPosition > pageHeight - 40) {
    doc.addPage()
    yPosition = 15
  }
  doc.setFontSize(14)
  doc.setTextColor(51, 108, 196)
  doc.text('📈 Telemetry Data', 15, yPosition)
  yPosition += 8
  doc.setFontSize(11)
  doc.setTextColor(50, 50, 50)
  
  const telemetryStats = [
    [`Total Records`, stats.telemetry?.total_count || 0],
    [`Avg Voltage (V)`, `${(stats.telemetry?.avg_voltage || 0).toFixed(2)}`],
    [`Avg Current (A)`, `${(stats.telemetry?.avg_current || 0).toFixed(2)}`],
    [`Avg Power (W)`, `${(stats.telemetry?.avg_power || 0).toFixed(2)}`],
    [`Total Energy (kWh)`, `${(stats.telemetry?.total_energy || 0).toFixed(2)}`],
  ]
  
  telemetryStats.forEach(([label, value]) => {
    if (yPosition > pageHeight - 20) {
      doc.addPage()
      yPosition = 15
    }
    doc.text(`${label}:`, 20, yPosition)
    doc.text(String(value), 100, yPosition)
    yPosition += 6
  })
  
  // Footer
  doc.setFontSize(9)
  doc.setTextColor(150, 150, 150)
  doc.text(
    `Generated on ${new Date().toLocaleString()} | Smart Energy Logger v1.0`,
    pageWidth / 2,
    pageHeight - 10,
    { align: 'center' }
  )
  
  doc.save(filename)
}

/**
 * Export statistics to XLSX
 */
export const exportToXLSX = (stats, filename = 'smart-energy-statistics.xlsx') => {
  const workbook = XLSX.utils.book_new()
  
  // Users Sheet
  const usersData = [
    ['USERS OVERVIEW'],
    [],
    ['Metric', 'Count'],
    ['Total Users', stats.users?.total_count || 0],
    ['Active Users', stats.users?.active_count || 0],
    ['Inactive Users', stats.users?.inactive_count || 0],
    ['Verified Users', stats.users?.verified_count || 0],
    [],
    ['Role', 'Count'],
    ['Admin', stats.users?.by_role?.ADMIN || 0],
    ['Customer', stats.users?.by_role?.CUSTOMER || 0],
    ['Staff', stats.users?.by_role?.STAFF || 0],
  ]
  const usersSheet = XLSX.utils.aoa_to_sheet(usersData)
  usersSheet['!cols'] = [{ wch: 25 }, { wch: 15 }]
  XLSX.utils.book_append_sheet(workbook, usersSheet, 'Users')
  
  // Meters Sheet
  const metersData = [
    ['METERS OVERVIEW'],
    [],
    ['Metric', 'Count'],
    ['Total Meters', stats.meters?.total_count || 0],
    ['Active Meters', stats.meters?.active_count || 0],
    ['Inactive Meters', stats.meters?.inactive_count || 0],
    [],
    ['Status', 'Count'],
    ['Active', stats.meters?.by_status?.ACTIVE || 0],
    ['Inactive', stats.meters?.by_status?.INACTIVE || 0],
  ]
  const metersSheet = XLSX.utils.aoa_to_sheet(metersData)
  metersSheet['!cols'] = [{ wch: 25 }, { wch: 15 }]
  XLSX.utils.book_append_sheet(workbook, metersSheet, 'Meters')
  
  // Payments Sheet
  const paymentsData = [
    ['PAYMENT STATISTICS'],
    [],
    ['Metric', 'Value'],
    ['Total Payments', stats.payments?.total_count || 0],
    ['Total Amount (KSh)', (stats.payments?.total_amount || 0).toFixed(2)],
    ['Average Payment (KSh)', (stats.payments?.average_amount || 0).toFixed(2)],
    [],
    ['Status', 'Count'],
    ['Completed', stats.payments?.by_status?.COMPLETED || 0],
    ['Pending', stats.payments?.by_status?.PENDING || 0],
    ['Failed', stats.payments?.by_status?.FAILED || 0],
    [],
    ['Payment Method', 'Count'],
    ['M-PESA', stats.payments?.by_method?.MPESA || 0],
    ['Bank Transfer', stats.payments?.by_method?.BANK_TRANSFER || 0],
    ['Card', stats.payments?.by_method?.CARD || 0],
    ['Cash', stats.payments?.by_method?.CASH || 0],
  ]
  const paymentsSheet = XLSX.utils.aoa_to_sheet(paymentsData)
  paymentsSheet['!cols'] = [{ wch: 25 }, { wch: 15 }]
  XLSX.utils.book_append_sheet(workbook, paymentsSheet, 'Payments')
  
  // Alerts Sheet
  const alertsData = [
    ['METER ALERTS OVERVIEW'],
    [],
    ['Metric', 'Count'],
    ['Total Alerts', stats.alerts?.total_count || 0],
    ['Active Alerts', stats.alerts?.active_count || 0],
    ['Resolved Alerts', stats.alerts?.resolved_count || 0],
    [],
    ['Severity', 'Count'],
    ['Critical', stats.alerts?.by_severity?.CRITICAL || 0],
    ['High', stats.alerts?.by_severity?.HIGH || 0],
    ['Medium', stats.alerts?.by_severity?.MEDIUM || 0],
    ['Low', stats.alerts?.by_severity?.LOW || 0],
  ]
  const alertsSheet = XLSX.utils.aoa_to_sheet(alertsData)
  alertsSheet['!cols'] = [{ wch: 25 }, { wch: 15 }]
  XLSX.utils.book_append_sheet(workbook, alertsSheet, 'Alerts')
  
  // Telemetry Sheet
  const telemetryData = [
    ['TELEMETRY DATA SUMMARY'],
    [],
    ['Metric', 'Value'],
    ['Total Records', stats.telemetry?.total_count || 0],
    ['Avg Voltage (V)', (stats.telemetry?.avg_voltage || 0).toFixed(2)],
    ['Avg Current (A)', (stats.telemetry?.avg_current || 0).toFixed(2)],
    ['Avg Power (W)', (stats.telemetry?.avg_power || 0).toFixed(2)],
    ['Total Energy (kWh)', (stats.telemetry?.total_energy || 0).toFixed(2)],
  ]
  const telemetrySheet = XLSX.utils.aoa_to_sheet(telemetryData)
  telemetrySheet['!cols'] = [{ wch: 25 }, { wch: 15 }]
  XLSX.utils.book_append_sheet(workbook, telemetrySheet, 'Telemetry')
  
  // Summary Sheet
  const summaryData = [
    ['SMART ENERGY LOGGER - COMPREHENSIVE STATISTICS'],
    [`Report Generated: ${new Date().toLocaleString()}`],
    [],
    ['SUMMARY OVERVIEW'],
    ['Total Users', stats.users?.total_count || 0],
    ['Total Meters', stats.meters?.total_count || 0],
    ['Total Payments', stats.payments?.total_count || 0],
    ['Total Revenue (KSh)', (stats.payments?.total_amount || 0).toFixed(2)],
    ['Active Alerts', stats.alerts?.active_count || 0],
    ['Total Telemetry Records', stats.telemetry?.total_count || 0],
  ]
  const summarySheet = XLSX.utils.aoa_to_sheet(summaryData)
  summarySheet['!cols'] = [{ wch: 30 }, { wch: 20 }]
  XLSX.utils.book_append_sheet(workbook, summarySheet, 'Summary')
  
  XLSX.writeFile(workbook, filename)
}
