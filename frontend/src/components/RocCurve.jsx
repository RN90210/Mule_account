import { Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
} from 'chart.js';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

export default function RocCurve({ fpr = [], tpr = [] }) {
  const data = {
    labels: fpr.map(v => v.toFixed(2)),
    datasets: [
      {
        label: 'ROC Curve',
        data: tpr,
        borderColor: '#06b6d4',
        backgroundColor: 'rgba(6, 182, 212, 0.08)',
        borderWidth: 2.5,
        pointRadius: 4,
        pointBackgroundColor: '#06b6d4',
        pointBorderColor: '#0a0e1a',
        pointBorderWidth: 2,
        pointHoverRadius: 7,
        fill: true,
        tension: 0.3,
      },
      {
        label: 'Random Baseline',
        data: fpr, // y = x diagonal
        borderColor: 'rgba(148, 163, 184, 0.35)',
        borderWidth: 1.5,
        borderDash: [6, 4],
        pointRadius: 0,
        fill: false,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      intersect: false,
      mode: 'index',
    },
    plugins: {
      legend: {
        display: true,
        position: 'top',
        align: 'end',
        labels: {
          color: '#94a3b8',
          font: { family: 'Inter', size: 12 },
          padding: 16,
          usePointStyle: true,
          pointStyleWidth: 8,
        },
      },
      tooltip: {
        backgroundColor: 'rgba(17, 24, 39, 0.95)',
        titleColor: '#f1f5f9',
        bodyColor: '#94a3b8',
        borderColor: 'rgba(255, 255, 255, 0.1)',
        borderWidth: 1,
        padding: 12,
        cornerRadius: 8,
        titleFont: { family: 'Inter', weight: '600' },
        bodyFont: { family: 'Inter' },
        callbacks: {
          title: (ctx) => `FPR: ${ctx[0].label}`,
          label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(3)}`,
        },
      },
    },
    scales: {
      x: {
        title: {
          display: true,
          text: 'False Positive Rate',
          color: '#94a3b8',
          font: { family: 'Inter', size: 13, weight: '500' },
          padding: 8,
        },
        ticks: {
          color: '#64748b',
          font: { family: 'Inter', size: 11 },
          maxTicksLimit: 6,
        },
        grid: {
          color: 'rgba(255, 255, 255, 0.04)',
        },
        border: {
          color: 'rgba(255, 255, 255, 0.08)',
        },
      },
      y: {
        title: {
          display: true,
          text: 'True Positive Rate',
          color: '#94a3b8',
          font: { family: 'Inter', size: 13, weight: '500' },
          padding: 8,
        },
        ticks: {
          color: '#64748b',
          font: { family: 'Inter', size: 11 },
          maxTicksLimit: 6,
        },
        grid: {
          color: 'rgba(255, 255, 255, 0.04)',
        },
        border: {
          color: 'rgba(255, 255, 255, 0.08)',
        },
        min: 0,
        max: 1,
      },
    },
  };

  return (
    <div className="glass-card p-6 animate-fade-in-delay-2">
      <h3 className="text-lg font-semibold text-[var(--color-text-primary)] mb-4">
        ROC Curve
      </h3>
      <div className="h-[320px]">
        <Line data={data} options={options} />
      </div>
    </div>
  );
}
