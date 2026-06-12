import { useState } from 'react'
import { FileText, Sheet, Download } from 'lucide-react'
import toast from 'react-hot-toast'
import { statsAPI } from '../../api'
import { exportToPDF, exportToXLSX } from '../../utils/exportData'

const ExportButtons = () => {
  const [loading, setLoading] = useState(false)
  const [exportingFormat, setExportingFormat] = useState(null)

  const handleExport = async (format) => {
    setLoading(true)
    setExportingFormat(format)
    try {
      const response = await statsAPI.getComprehensive()
      const stats = response.data

      if (format === 'pdf') {
        await exportToPDF(stats, `smart-energy-statistics-${new Date().toISOString().split('T')[0]}.pdf`)
        toast.success('PDF exported successfully')
      } else if (format === 'xlsx') {
        exportToXLSX(stats, `smart-energy-statistics-${new Date().toISOString().split('T')[0]}.xlsx`)
        toast.success('XLSX exported successfully')
      }
    } catch (error) {
      console.error('Export error:', error)
      toast.error(error.response?.data?.detail || `Failed to export ${format.toUpperCase()}`)
    } finally {
      setLoading(false)
      setExportingFormat(null)
    }
  }

  return (
    <div className="flex flex-col sm:flex-row gap-3 items-center justify-center">
      {/* PDF Export Button */}
      <button
        onClick={() => handleExport('pdf')}
        disabled={loading}
        className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-medium text-sm transition-all duration-200 bg-red-50 text-red-700 border border-red-200 hover:bg-red-100 hover:border-red-300 disabled:opacity-60 disabled:cursor-not-allowed"
      >
        <FileText className={`w-4.5 h-4.5 ${exportingFormat === 'pdf' ? 'animate-spin' : ''}`} />
        <span>{exportingFormat === 'pdf' ? 'Exporting PDF...' : 'Export as PDF'}</span>
        <Download className="w-3.5 h-3.5" />
      </button>

      {/* XLSX Export Button */}
      <button
        onClick={() => handleExport('xlsx')}
        disabled={loading}
        className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-medium text-sm transition-all duration-200 bg-green-50 text-green-700 border border-green-200 hover:bg-green-100 hover:border-green-300 disabled:opacity-60 disabled:cursor-not-allowed"
      >
        <Sheet className={`w-4.5 h-4.5 ${exportingFormat === 'xlsx' ? 'animate-spin' : ''}`} />
        <span>{exportingFormat === 'xlsx' ? 'Exporting XLSX...' : 'Export as XLSX'}</span>
        <Download className="w-3.5 h-3.5" />
      </button>
    </div>
  )
}

export default ExportButtons
