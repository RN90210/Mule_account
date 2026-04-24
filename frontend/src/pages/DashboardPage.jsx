import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Chart as ChartJS, ArcElement, Tooltip, Legend } from 'chart.js';
import { Doughnut } from 'react-chartjs-2';
import MetricCard from '../components/MetricCard';
import RocCurve from '../components/RocCurve';
import AccountsTable from '../components/AccountsTable';
import { getMetrics, getSubgraphs } from '../api/client';

ChartJS.register(ArcElement, Tooltip, Legend);

export default function DashboardPage() {
  const [metrics, setMetrics] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function fetchData() {
      try {
        const [metricsData, subgraphsData] = await Promise.all([
          getMetrics(),
          getSubgraphs(),
        ]);
        setMetrics(metricsData);
        setAccounts(subgraphsData.accounts);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center relative">
        <div className="absolute inset-0 bg-gradient-to-b from-[var(--color-bg-primary)] to-[var(--color-bg-surface)] -z-10" />
        <div className="flex flex-col items-center gap-6 animate-pulse">
          <div className="w-16 h-16 border-4 border-[var(--color-teal)]/20 border-t-[var(--color-teal)] rounded-full animate-spin shadow-[0_0_30px_rgba(6,182,212,0.4)]" />
          <p className="text-[var(--color-teal)] font-medium tracking-widest uppercase text-sm">Compiling Results…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="glass-card p-10 max-w-md text-center">
          <div className="w-16 h-16 rounded-2xl bg-[var(--color-error)]/10 flex items-center justify-center mx-auto mb-5 border border-[var(--color-error)]/20 shadow-[0_0_20px_rgba(239,68,68,0.2)]">
            <svg className="w-8 h-8 text-[var(--color-error)]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
            </svg>
          </div>
          <h3 className="text-xl font-bold text-white mb-2">Failed to Load Dashboard</h3>
          <p className="text-sm text-[var(--color-text-muted)] mb-6">{error}</p>
          <button
            onClick={() => window.location.reload()}
            className="px-6 py-3 text-sm font-semibold rounded-xl bg-white/5 hover:bg-white/10 text-white border border-white/10 hover:border-white/20 transition-all cursor-pointer"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  // Calculate risk distribution
  const highRisk = accounts.filter(a => a.score > 0.85).length;
  const medRisk = accounts.filter(a => a.score > 0.60 && a.score <= 0.85).length;
  const lowRisk = accounts.filter(a => a.score <= 0.60).length;

  const chartData = {
    labels: ['High Risk', 'Medium Risk', 'Low Risk'],
    datasets: [
      {
        data: [highRisk, medRisk, lowRisk],
        backgroundColor: [
          'rgba(239, 68, 68, 0.8)',
          'rgba(245, 158, 11, 0.8)',
          'rgba(34, 197, 94, 0.8)',
        ],
        borderColor: [
          'rgba(239, 68, 68, 1)',
          'rgba(245, 158, 11, 1)',
          'rgba(34, 197, 94, 1)',
        ],
        borderWidth: 1,
      },
    ],
  };

  const chartOptions = {
    cutout: '75%',
    plugins: {
      legend: {
        position: 'bottom',
        labels: {
          color: '#94a3b8',
          usePointStyle: true,
          padding: 20,
          font: {
            family: "'Inter', sans-serif",
            size: 12
          }
        }
      }
    }
  };

  return (
    <div className="min-h-screen relative">
      {/* Background ambient glow */}
      <div className="fixed top-[-20%] left-[-10%] w-[50%] h-[50%] bg-[var(--color-teal)]/5 rounded-full blur-[150px] pointer-events-none z-0" />

      {/* Header */}
      <header className="border-b border-white/5 bg-[var(--color-bg-surface)]/80 backdrop-blur-xl sticky top-0 z-50">
        <div className="max-w-[1400px] mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl gradient-teal flex items-center justify-center shadow-[0_0_20px_rgba(6,182,212,0.3)]">
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
            </div>
            <div>
              <h1 className="text-xl font-bold text-white tracking-tight">Mule Detection</h1>
              <p className="text-[10px] font-bold text-[var(--color-teal)] uppercase tracking-widest">GNN-Powered Analytics</p>
            </div>
          </div>
          <Link
            to="/"
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[var(--color-teal)]/10 hover:bg-[var(--color-teal)]/20 border border-[var(--color-teal)]/20 text-sm font-semibold text-[var(--color-teal)] transition-all shadow-[0_0_15px_rgba(6,182,212,0.1)] hover:shadow-[0_0_25px_rgba(6,182,212,0.2)]"
            id="new-scan-link"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
            </svg>
            New Scan
          </Link>
        </div>
      </header>

      <main className="max-w-[1400px] mx-auto px-6 py-8 space-y-8 relative z-10">
        {/* Page Title */}
        <div className="animate-fade-in flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold text-white mb-2 tracking-tight">Detection Dashboard</h2>
            <p className="text-[var(--color-text-secondary)]">Overview of model performance and flagged accounts</p>
          </div>
          <div className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-[var(--color-text-muted)] flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[var(--color-success)] shadow-[0_0_8px_rgba(34,197,94,0.6)]" />
            System Live
          </div>
        </div>

        {/* Top Key Metrics Row */}
        {metrics && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <MetricCard 
              title="Mules Found" 
              label="Total accounts flagged" 
              value={metrics.mules_detected != null ? metrics.mules_detected : 'N/A'} 
              subtext="Critical" 
              delay={0} 
              isHighlight={true} 
            />
            <MetricCard 
              title="Accuracy" 
              label="Overall prediction accuracy" 
              value={metrics.accuracy != null ? Number(metrics.accuracy).toFixed(3) : 'N/A'} 
              subtext="Metric" 
              delay={1} 
            />
            <MetricCard 
              title="ROC-AUC" 
              label="Area under curve" 
              value={metrics.auc != null ? Number(metrics.auc).toFixed(3) : 'N/A'} 
              subtext="Metric" 
              delay={2} 
            />
            <MetricCard 
              title="F1 Score" 
              label="Harmonic mean" 
              value={metrics.f1 != null ? Number(metrics.f1).toFixed(3) : 'N/A'} 
              subtext="Metric" 
              delay={3} 
            />
          </div>
        )}

        {/* Charts & Table Row */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column: Charts */}
          <div className="lg:col-span-1 space-y-6 flex flex-col">
            {/* Risk Distribution Chart */}
            <div className="glass-card p-6 animate-fade-in-delay-2 flex-1 min-h-[300px] flex flex-col">
              <h3 className="text-sm font-semibold text-[var(--color-text-primary)] uppercase tracking-wider mb-6">
                Risk Distribution
              </h3>
              <div className="relative flex-1 flex items-center justify-center pb-4">
                <Doughnut data={chartData} options={chartOptions} />
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none mt-[-20px]">
                  <div className="text-center">
                    <p className="text-3xl font-bold text-white">{accounts.length}</p>
                    <p className="text-[10px] uppercase tracking-widest text-[var(--color-text-muted)] font-semibold mt-1">Total Flagged</p>
                  </div>
                </div>
              </div>
            </div>

            {/* ROC Curve */}
            {metrics?.roc_curve && (
              <div className="animate-fade-in-delay-3 h-[300px]">
                <RocCurve fpr={metrics.roc_curve.fpr} tpr={metrics.roc_curve.tpr} />
              </div>
            )}
          </div>

          {/* Right Column: Accounts Table */}
          <div className="lg:col-span-2 flex flex-col h-full">
            <AccountsTable accounts={accounts} />
          </div>
        </div>
      </main>
    </div>
  );
}
