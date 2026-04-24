import { useMemo } from 'react';

const STAGES = [
  { key: 'ingesting',            label: 'CSV Ingest' },
  { key: 'building_graph',       label: 'Graph Build' },
  { key: 'extracting_subgraphs', label: 'Analysis & Scoring' },
  { key: 'done',                 label: 'Complete' },
];

export default function PipelineTracker({ currentStage, onRetry }) {
  const stageStates = useMemo(() => {
    const stageKeys = STAGES.map(s => s.key);
    const currentIdx = stageKeys.indexOf(currentStage);
    const isError = currentStage === 'error';

    return STAGES.map((stage, i) => {
      if (isError) {
        return i < currentIdx ? 'done' : i === currentIdx ? 'error' : 'pending';
      }
      if (i < currentIdx) return 'done';
      if (i === currentIdx) return currentStage === 'done' ? 'done' : 'active';
      return 'pending';
    });
  }, [currentStage]);

  const isError = currentStage === 'error';

  return (
    <div className="glass-card p-6 md:p-8 relative overflow-hidden">
      {/* Subtle active glow behind the card content */}
      {!isError && currentStage !== 'done' && (
        <div className="absolute top-0 left-0 w-full h-1 bg-[var(--color-teal)] opacity-20 animate-pulse" />
      )}

      <div className="flex items-center justify-between mb-8">
        <h3 className="text-lg font-semibold text-[var(--color-text-primary)] flex items-center gap-2">
          Pipeline Progress
          {currentStage !== 'done' && !isError && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[var(--color-teal)]/20 text-[var(--color-teal)] font-medium animate-pulse">
              Running
            </span>
          )}
        </h3>
        {isError && onRetry && (
          <button
            onClick={onRetry}
            className="px-4 py-2 text-sm font-medium rounded-lg bg-[var(--color-error)]/20 text-[var(--color-error)] border border-[var(--color-error)]/30 hover:bg-[var(--color-error)]/30 transition-colors cursor-pointer"
          >
            ↻ Retry Pipeline
          </button>
        )}
      </div>

      {/* Minimal Linear Pipeline */}
      <div className="relative">
        {/* Background track line */}
        <div className="absolute top-[15px] left-10 right-10 h-1 bg-white/5 rounded-full z-0" />

        <div className="flex justify-between relative z-10 px-4">
          {STAGES.map((stage, i) => {
            const state = stageStates[i];
            
            return (
              <div key={stage.key} className="flex flex-col items-center gap-3 w-28">
                {/* Step Indicator */}
                <div 
                  className={`
                    w-8 h-8 rounded-full flex items-center justify-center transition-all duration-500 bg-[var(--color-bg-surface)] border-[3px] z-10
                    ${state === 'done' ? 'border-[var(--color-success)] shadow-[0_0_15px_rgba(34,197,94,0.3)]' : ''}
                    ${state === 'active' ? 'border-[var(--color-teal)] shadow-[0_0_20px_rgba(6,182,212,0.5)]' : ''}
                    ${state === 'error' ? 'border-[var(--color-error)] shadow-[0_0_15px_rgba(239,68,68,0.3)]' : ''}
                    ${state === 'pending' ? 'border-white/10' : ''}
                  `}
                >
                  {state === 'done' && (
                    <svg className="w-4 h-4 text-[var(--color-success)]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                  {state === 'active' && (
                    <div className="w-2.5 h-2.5 rounded-full bg-[var(--color-teal)] animate-pulse" />
                  )}
                  {state === 'error' && (
                    <div className="w-2.5 h-2.5 rounded-full bg-[var(--color-error)]" />
                  )}
                </div>

                {/* Label */}
                <span className={`
                  text-xs font-semibold text-center uppercase tracking-wider transition-colors duration-300
                  ${state === 'done' ? 'text-white' : ''}
                  ${state === 'active' ? 'text-[var(--color-teal)] drop-shadow-[0_0_8px_rgba(6,182,212,0.8)]' : ''}
                  ${state === 'error' ? 'text-[var(--color-error)]' : ''}
                  ${state === 'pending' ? 'text-[var(--color-text-muted)] opacity-50' : ''}
                `}>
                  {stage.label}
                </span>
              </div>
            );
          })}
        </div>

        {/* Progress Fill Line */}
        <div 
          className="absolute top-[15px] left-10 h-1 rounded-full gradient-teal transition-all duration-700 ease-out z-0"
          style={{ 
            width: `calc(${Math.min(100, Math.max(0, (STAGES.findIndex(s => s.key === currentStage) + (currentStage === 'done' || currentStage === 'error' ? 0 : 0.5)) / (STAGES.length - 1) * 100))}% - 5rem)`,
            boxShadow: '0 0 10px rgba(6, 182, 212, 0.5)'
          }}
        />
      </div>
    </div>
  );
}
