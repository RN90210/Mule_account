import { useNavigate } from 'react-router-dom';

function RiskBadge({ score }) {
  if (score > 0.85) return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-[var(--color-risk-high)]/10 text-[var(--color-risk-high)] border border-[var(--color-risk-high)]/20 shadow-[0_0_10px_rgba(239,68,68,0.2)]">
      <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-risk-high)] animate-pulse" />
      High
    </span>
  );
  if (score >= 0.60) return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-[var(--color-risk-medium)]/10 text-[var(--color-risk-medium)] border border-[var(--color-risk-medium)]/20 shadow-[0_0_10px_rgba(245,158,11,0.1)]">
      <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-risk-medium)]" />
      Medium
    </span>
  );
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-[var(--color-risk-low)]/10 text-[var(--color-risk-low)] border border-[var(--color-risk-low)]/20">
      <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-risk-low)]" />
      Low
    </span>
  );
}

export default function AccountsTable({ accounts = [] }) {
  const navigate = useNavigate();

  if (!accounts.length) {
    return (
      <div className="glass-card p-12 text-center flex flex-col items-center justify-center gap-4 animate-fade-in-delay-3">
        <div className="w-12 h-12 rounded-full bg-white/5 flex items-center justify-center">
          <svg className="w-6 h-6 text-[var(--color-text-muted)]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
        </div>
        <p className="text-[var(--color-text-muted)] font-medium">No flagged accounts found.</p>
      </div>
    );
  }

  return (
    <div className="glass-card overflow-hidden animate-fade-in-delay-3 flex flex-col">
      <div className="px-6 py-5 border-b border-white/5 flex items-center justify-between bg-white/[0.02]">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight">
            Flagged Mule Accounts
          </h3>
          <p className="text-sm text-[var(--color-text-muted)] mt-1 font-medium">
            Click a row to inspect its transaction subgraph
          </p>
        </div>
        <div className="text-xs px-3 py-1 rounded-full bg-[var(--color-teal)]/10 text-[var(--color-teal)] font-semibold uppercase tracking-wider border border-[var(--color-teal)]/20">
          {accounts.length} Detected
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="data-table">
          <thead>
            <tr>
              <th>Account ID</th>
              <th>Bank</th>
              <th>Mule Score</th>
              <th>Connections</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {accounts.map((acc, idx) => (
              <tr
                key={acc.id}
                onClick={() => navigate(`/subgraph/${acc.id}`)}
                id={`account-row-${acc.id}`}
                className="group relative"
                style={{ animationDelay: `${idx * 50}ms` }}
              >
                {/* Subtle hover background highlight */}
                <td className="absolute inset-0 bg-gradient-to-r from-[var(--color-teal)]/0 via-[var(--color-teal)]/5 to-[var(--color-teal)]/0 opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none -z-10" />
                
                <td className="relative z-10">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center group-hover:border-[var(--color-teal)]/30 transition-colors">
                      <svg className="w-4 h-4 text-[var(--color-text-secondary)] group-hover:text-[var(--color-teal)] transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                      </svg>
                    </div>
                    <span className="font-mono font-bold text-white group-hover:text-[var(--color-teal)] transition-colors">
                      {acc.id}
                    </span>
                  </div>
                </td>
                <td className="relative z-10 font-medium">{acc.bank}</td>
                <td className="relative z-10">
                  <span className="font-mono font-bold text-[var(--color-teal)]">
                    {acc.score.toFixed(3)}
                  </span>
                </td>
                <td className="relative z-10">
                  <span className="inline-flex items-center gap-1.5 font-medium">
                    <svg className="w-4 h-4 text-[var(--color-text-muted)]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                    </svg>
                    {acc.connections}
                  </span>
                </td>
                <td className="relative z-10">
                  <RiskBadge score={acc.score} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
