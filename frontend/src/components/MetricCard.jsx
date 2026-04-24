export default function MetricCard({ title, label, value, subtext, delay = 0, isHighlight = false }) {
  const delayClass = [
    'animate-fade-in',
    'animate-fade-in-delay-1',
    'animate-fade-in-delay-2',
    'animate-fade-in-delay-3',
    'animate-fade-in-delay-4',
  ][delay] || 'animate-fade-in';

  return (
    <div className={`glass-card p-5 ${delayClass} relative overflow-hidden group`}>
      {isHighlight && (
        <div className="absolute inset-0 bg-gradient-to-br from-[var(--color-teal)]/5 to-transparent pointer-events-none" />
      )}
      
      {/* Decorative top border glow on hover */}
      <div className="absolute top-0 left-0 w-full h-[2px] bg-gradient-to-r from-transparent via-[var(--color-teal)] to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />

      <div className="flex items-center justify-between mb-3 relative z-10">
        <p className="text-sm font-semibold text-[var(--color-text-primary)] uppercase tracking-wider">
          {title || label}
        </p>
        {subtext && (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-white/5 text-[var(--color-text-secondary)] tracking-widest uppercase border border-white/5">
            {subtext}
          </span>
        )}
      </div>
      
      <p className={`text-4xl font-bold tracking-tight mb-1 relative z-10 ${isHighlight ? 'gradient-text' : 'text-white'}`}>
        {value}
      </p>
      
      <p className="text-xs text-[var(--color-text-muted)] font-medium relative z-10">
        {label}
      </p>
    </div>
  );
}
