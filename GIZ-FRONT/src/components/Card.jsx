const Card = ({ children, className = '', title, action }) => {
  return (
    <div className={`bg-white rounded-2xl border border-[var(--gray-200)] shadow-[var(--shadow-md)] ${className}`}>
      {title && (
        <div className="px-6 py-4 border-b border-[var(--gray-200)] flex items-center justify-between">
          <h3 className="text-lg font-semibold text-[var(--brand-black)]" style={{ fontFamily: 'var(--font-display)' }}>
            {title}
          </h3>
          {action && <div>{action}</div>}
        </div>
      )}
      <div className="p-6">{children}</div>
    </div>
  )
}

export default Card
