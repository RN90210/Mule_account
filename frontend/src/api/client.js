import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
});

/**
 * Upload a CSV file and trigger the detection pipeline.
 * @param {File} file
 * @returns {Promise<{job_id: string, status: string}>}
 */
export async function uploadCSV(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await api.post('/ingest', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  if (!res.data.success) throw new Error(res.data.error || 'Upload failed');
  return res.data.data;
}

/**
 * Poll the current pipeline status for a given job.
 * @param {string} jobId
 * @returns {Promise<{stage: string, progress: number, message: string}>}
 */
export async function getJobStatus(jobId) {
  const res = await api.get(`/status/${jobId}`);
  if (!res.data.success) throw new Error(res.data.error || 'Status check failed');
  return res.data.data;
}

/**
 * Fetch model evaluation metrics.
 * @returns {Promise<{auc, f1, precision, recall, mules_detected, threshold, roc_curve}>}
 */
export async function getMetrics() {
  const res = await api.get('/metrics');
  if (!res.data.success) throw new Error(res.data.error || 'Metrics fetch failed');
  return res.data.data;
}

/**
 * Fetch flagged mule accounts with subgraph data.
 * @param {string|null} accountId - optional filter
 * @returns {Promise<{accounts: Array}>}
 */
export async function getSubgraphs(accountId = null) {
  const params = accountId ? { account_id: accountId } : {};
  const res = await api.get('/subgraphs', { params });
  if (!res.data.success) throw new Error(res.data.error || 'Subgraphs fetch failed');
  return res.data.data;
}

export default api;
