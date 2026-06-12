const Modal = ({ isOpen, onClose, title, children, size = 'md' }) => {
  if (!isOpen) return null

  const sizes = {
    sm: 'max-w-md',
    md: 'max-w-2xl',
    lg: 'max-w-4xl',
  }

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      <div className="flex items-center justify-center min-h-screen px-4 pt-4 pb-20 text-center sm:block sm:p-0">
        {/* Backdrop */}
        <div
          className="fixed inset-0 transition-opacity bg-[var(--brand-black)]/50"
          onClick={onClose}
        />

        {/* Modal */}
        <div className={`inline-block w-full ${sizes[size]} my-8 overflow-hidden text-left align-middle transition-all transform bg-white border border-[var(--gray-200)] shadow-[var(--shadow-lg)] rounded-2xl`}>
          {/* Header */}
          {title && (
            <div className="px-6 py-4 border-b border-[var(--gray-200)]">
              <h3 className="text-lg font-semibold text-[var(--brand-black)]" style={{ fontFamily: 'var(--font-display)' }}>{title}</h3>
            </div>
          )}

          {/* Content */}
          <div className="px-6 py-4">{children}</div>
        </div>
      </div>
    </div>
  )
}

export default Modal
