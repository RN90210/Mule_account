import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import IngestPage from './pages/IngestPage';
import DashboardPage from './pages/DashboardPage';
import SubgraphPage from './pages/SubgraphPage';

export default function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<IngestPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/subgraph/:accountId" element={<SubgraphPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  );
}
