import requests
import time

url = "http://localhost:8000/ingest"
files = {'file': open('dummy_transactions.csv', 'rb')}
response = requests.post(url, files=files)
print("Upload response:", response.json())

job_id = response.json().get('data', {}).get('job_id')
if job_id:
    for _ in range(10):
        status_resp = requests.get(f"http://localhost:8000/status/{job_id}")
        print("Status:", status_resp.json())
        if status_resp.json().get('data', {}).get('stage') == 'done':
            break
        time.sleep(2)
