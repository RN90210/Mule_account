# Mule Account Detection

This project provides a full-stack web application for detecting mule accounts using Graph Neural Networks (GNN). It consists of a FastAPI backend to handle data ingestion and model inference pipeline, and a React + Vite frontend with TailwindCSS for displaying metrics and network subgraphs.

## Technology Stack

- **Backend**: Python, FastAPI, python-multipart (file upload), cryptography (Fernet), python-dotenv
- **Frontend**: React (Vite), TailwindCSS v4, Axios, Cytoscape.js, Chart.js

## Project Structure

```
mule_detection/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── routers/
│   │   ├── ingest.py        # POST /ingest endpoint
│   │   ├── metrics.py       # GET /metrics endpoint
│   │   └── subgraphs.py     # GET /subgraphs endpoint
│   ├── services/
│   │   ├── security.py      # Fernet encrypt/decrypt + SHA256 hash check
│   │   └── pipeline.py      # Wrapper that simulates pipeline
│   ├── models/
│   │   └── schemas.py       # Pydantic response models
│   └── .env                 # Application environment variables (e.g. Fernet Key)
└── frontend/
    └── src/
        ├── pages/
        │   ├── IngestPage.jsx       # CSV upload + pipeline tracker
        │   ├── DashboardPage.jsx    # KPI cards + ROC curve
        │   └── SubgraphPage.jsx     # Network graph explorer
        ├── components/
        ├── api/
        ├── index.css
        └── App.jsx
```

## Setup Instructions

### Backend Setup

1. **Navigate to the backend directory:**
   ```bash
   cd backend
   ```

2. **Create a virtual environment (optional but recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Add your generated `MULE_ENCRYPTION_KEY` to `.env` (already done via scaffold).**
   If you need to generate a new key, run:
   ```bash
   python -c "from services.security import generate_key; generate_key()"
   ```

5. **Run the FastAPI server:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install dependencies:**
   ```bash
   npm install
   ```

3. **Start the Vite development server:**
   ```bash
   npm run dev
   ```
   The site will be available at `http://localhost:5173`.

## API Documentation

- `POST /ingest`: Accepts a multipart CSV file upload and triggers the background task.
- `GET /status/{job_id}`: Returns the current pipeline stage and progress percent.
- `GET /metrics`: Returns the mocked model evaluation metrics.
- `GET /subgraphs`: Returns subgraphs of flagged mule accounts. Optional `account_id` query param limits results to one account.
