# Image to Recipe Predictor

Image to Recipe Predictor identifies a dish from an image and generates a recipe. Users can create an account, store images in Azure Blob Storage, and revisit stored images to generate recipes again.

## Requirements

- Windows PowerShell
- Python 3.11 and the project `venv`
- Node.js 20.19+ or 22.12+ with npm, or Docker Desktop with the project's `react-dev` container
- Azure SQL, Azure Blob Storage, and the configured Azure OpenAI/Foundry model

## Configuration

Create a `.env` file in the project root. Set these variables to your own Azure resource values; do not commit secrets:

```dotenv
FOUNDRY_ENDPOINT=
FOUNDRY_KEY=
MODEL_NAME=
AZURE_STORAGE_CONNECTION_STRING=
AZURE_STORAGE_CONTAINER=
AZURE_SQL_SERVER=
AZURE_SQL_DATABASE=
AZURE_SQL_USER=
AZURE_SQL_PASSWORD=
```

The frontend uses `http://127.0.0.1:8000` by default. To use another API address, set `VITE_API_URL` in `frontend/.env.local`. To change the allowed browser origins, set `FRONTEND_ORIGINS` in the project `.env` as a comma-separated list. By default, the API allows Vite on `localhost:5173` and `127.0.0.1:5173`.

## Run The Site Step By Step

Run the commands below in PowerShell. Start from the repository root, `C:\Users\HP\Cloud_AZURE_PROJECT_2027`.

### One-Time Setup

1. Create the root `.env` file and fill in the Azure values listed under [Configuration](#configuration). Do not commit this file or share its secrets.

2. Activate the Python virtual environment and install backend packages:

	```powershell
	Set-Location C:\Users\HP\Cloud_AZURE_PROJECT_2027
	.\venv\Scripts\Activate.ps1
	python -m pip install -r requirements.txt
	```

3. If using a local Node.js installation, install frontend packages:

	```powershell
	Set-Location .\frontend
	npm install
	Set-Location ..
	```

4. Create the Azure SQL tables. Run this once, and again only if the database tables need to be recreated. The configured SQL account needs permission to create tables:

	```powershell
	python .\backend\utils\manage_db.py setup
	```

### Start The Backend

5. Open a PowerShell terminal at the project root. Activate the environment if needed, then start FastAPI:

	```powershell
	Set-Location C:\Users\HP\Cloud_AZURE_PROJECT_2027
	.\venv\Scripts\Activate.ps1
	python -m uvicorn backend.src.main:app --reload --host 127.0.0.1 --port 8000
	```

	Leave this terminal running. Check the API at <http://127.0.0.1:8000/health>; API documentation is at <http://127.0.0.1:8000/docs>.

### Start The Frontend

6. Open a second PowerShell terminal. If Node.js/npm is installed on Windows, start Vite locally:

	```powershell
	Set-Location C:\Users\HP\Cloud_AZURE_PROJECT_2027\frontend
	npm run dev -- --host 127.0.0.1
	```

	If PowerShell says `npm` is not recognized, Node.js/npm is missing from the host PATH. Install Node.js, reopen PowerShell, and verify with `node --version` and `npm --version`; or use the existing Docker frontend container instead:

	```powershell
	docker start react-dev
	docker exec -d react-dev sh -lc "cd /app && npm run dev -- --host 0.0.0.0 --port 5173 --bypass-lock >/tmp/vite.log 2>&1"
	```

	The Docker option requires a `react-dev` container configured with `frontend` mounted at `/app` and the frontend packages installed. Leave the server running. Open <http://127.0.0.1:5173>.

### Use The App

7. Create an account or sign in.

8. Select **Browse files**, drop an image onto the upload area, or choose **Open camera** and grant camera permission. Supported formats are JPG, PNG, and WEBP; the upload limit is 10 MB.

9. Choose the number of servings and select **Identify & get recipe**. The image is uploaded to Blob Storage and associated with your account; the API then classifies the image and generates a recipe. Saved image IDs appear in **Image library**.

### Stop The Services

10. Press `Ctrl+C` in both terminals if you used local processes. If you started the frontend with Docker instead, stop the container with:

	```powershell
	docker stop react-dev
	```
