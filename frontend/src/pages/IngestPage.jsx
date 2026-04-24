import { useState, useRef, useCallback, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import PipelineTracker from '../components/PipelineTracker';
import { uploadCSV, getJobStatus } from '../api/client';

export default function IngestPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [jobId, setJobId] = useState(null);
  const [stage, setStage] = useState(null);
  const [error, setError] = useState(null);
  const [uploading, setUploading] = useState(false);

  // ── Drag & Drop handlers ─────────────────────────────────────────
  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
    const droppedFile = e.dataTransfer.files?.[0];
    if (droppedFile && droppedFile.name.endsWith('.csv')) {
      setFile(droppedFile);
      setError(null);
    } else {
      setError('Please drop a .csv file');
    }
  }, []);

  const handleFileSelect = useCallback((e) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
      setError(null);
    }
  }, []);

  // ── Upload & run pipeline ─────────────────────────────────────────
  const handleRunDetection = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);

    try {
      const result = await uploadCSV(file);
      setJobId(result.job_id);
      setStage('ingesting');
    } catch (err) {
      setError(err.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  // ── Poll pipeline status ──────────────────────────────────────────
  useEffect(() => {
    if (!jobId || stage === 'done' || stage === 'error') return;

    const interval = setInterval(async () => {
      try {
        const status = await getJobStatus(jobId);
        setStage(status.stage);

        if (status.stage === 'done') {
          clearInterval(interval);
          setTimeout(() => navigate('/dashboard'), 1200);
        }
        if (status.stage === 'error') {
          clearInterval(interval);
          setError(status.message);
        }
      } catch (err) {
        clearInterval(interval);
        setStage('error');
        setError(err.message);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [jobId, stage, navigate]);

  // ── Retry handler ─────────────────────────────────────────────────
  const handleRetry = () => {
    setJobId(null);
    setStage(null);
    setError(null);
  };

  const formatSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  };

  return (
    <div className="min-h-screen flex flex-col relative overflow-hidden">
      {/* Subtle ambient background glow */}
      <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] bg-[var(--color-teal)]/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-20%] right-[-10%] w-[40%] h-[40%] bg-[var(--color-purple)]/10 rounded-full blur-[120px] pointer-events-none" />

      {/* Header */}
      <header className="border-b border-white/5 bg-[var(--color-bg-surface)]/50 backdrop-blur-xl sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg gradient-teal flex items-center justify-center shadow-lg shadow-cyan-500/20">
            <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>
          <div>
            <h1 className="text-lg font-bold text-white tracking-tight">Mule Detection</h1>
            <p className="text-xs text-[var(--color-teal)] font-medium uppercase tracking-wider">GNN-Powered Analytics</p>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex items-center justify-center px-6 py-16 relative z-10">
        <div className="w-full max-w-2xl space-y-10">
          {/* Title */}
          <div className="text-center animate-fade-in">
            <h2 className="text-4xl font-bold text-white mb-4 tracking-tight drop-shadow-sm">
              Upload Transaction Data
            </h2>
            <p className="text-[var(--color-text-secondary)] max-w-md mx-auto text-lg">
              Provide your network CSV to begin the graph-based mule detection pipeline.
            </p>
          </div>

          {/* Drop Zone */}
          {!jobId && (
            <div
              className={`glass-card relative overflow-hidden transition-all duration-300 ${isDragging ? 'scale-[1.02] border-[var(--color-teal)] shadow-[0_0_40px_rgba(6,182,212,0.15)]' : 'hover:border-white/20'}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
            >
              {/* Highlight gradient on active/file loaded */}
              {(isDragging || file) && (
                <div className="absolute inset-0 bg-gradient-to-br from-[var(--color-teal)]/10 to-transparent pointer-events-none" />
              )}
              
              <div 
                className="p-16 text-center cursor-pointer animate-fade-in-delay-1 relative z-10"
                onClick={() => fileInputRef.current?.click()}
                id="csv-drop-zone"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv"
                  onChange={handleFileSelect}
                  className="hidden"
                  id="csv-file-input"
                />

                <div className={`w-20 h-20 rounded-2xl mx-auto mb-6 flex items-center justify-center transition-all duration-500 ${file ? 'bg-[var(--color-teal)]/20 shadow-[0_0_20px_rgba(6,182,212,0.3)]' : 'bg-white/5'}`}>
                  <svg className={`w-10 h-10 transition-colors duration-300 ${file ? 'text-[var(--color-teal)]' : 'text-[var(--color-text-muted)]'}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
                  </svg>
                </div>

                {file ? (
                  <div className="animate-fade-in">
                    <p className="text-xl text-white font-semibold mb-2">{file.name}</p>
                    <p className="text-[var(--color-teal)] font-medium bg-[var(--color-teal)]/10 inline-block px-3 py-1 rounded-full text-sm">
                      {formatSize(file.size)}
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="text-lg text-white font-medium mb-2">
                      Drag & drop your CSV file here
                    </p>
                    <p className="text-[var(--color-text-muted)]">
                      or click to browse files
                    </p>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Error toast */}
          {error && !jobId && (
            <div className="flex items-center justify-center gap-3 p-4 rounded-xl bg-[var(--color-error)]/10 border border-[var(--color-error)]/20 toast max-w-md mx-auto shadow-[0_0_20px_rgba(239,68,68,0.1)]">
              <svg className="w-5 h-5 text-[var(--color-error)] shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
              </svg>
              <p className="text-sm font-medium text-[var(--color-error)]">{error}</p>
            </div>
          )}

          {/* Run Detection Button */}
          {!jobId && (
            <div className="text-center animate-fade-in-delay-2">
              <button
                onClick={handleRunDetection}
                disabled={!file || uploading}
                className="px-10 py-4 rounded-xl font-semibold text-white bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 shadow-lg transition-all duration-300 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer relative overflow-hidden group"
                id="run-detection-btn"
              >
                {/* Button Hover Gradient */}
                <div className="absolute inset-0 gradient-teal opacity-0 group-hover:opacity-100 transition-opacity duration-300 -z-10" />
                
                <span className="relative z-10 flex items-center gap-2">
                  {uploading ? (
                    <>
                      <svg className="w-5 h-5 animate-spin" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                      </svg>
                      Uploading Data…
                    </>
                  ) : (
                    'Begin Analysis →'
                  )}
                </span>
              </button>
            </div>
          )}

          {/* Pipeline Tracker */}
          {stage && (
            <div className="animate-fade-in w-full max-w-3xl mx-auto">
              <PipelineTracker currentStage={stage} onRetry={handleRetry} />
              {stage === 'done' && (
                <div className="mt-6 text-center animate-fade-in flex items-center justify-center gap-2 bg-[var(--color-success)]/10 text-[var(--color-success)] py-3 px-6 rounded-full w-fit mx-auto border border-[var(--color-success)]/20 shadow-[0_0_20px_rgba(34,197,94,0.15)]">
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span className="font-medium text-sm tracking-wide">Analysis Complete — Redirecting...</span>
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
