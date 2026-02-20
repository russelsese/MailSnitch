# SnitchMail

A lightweight email testing tool written in Python.

It captures outgoing emails via an SMTP server, stores them in memory, and lets you browse them through a web UI or a REST API.

## Features

- **SMTP server** on port `1025` — accepts any email without delivering it
- **Web UI** on port `8025` — browse, search, and delete captured messages
- **REST API** — programmatic access
- **In-memory storage** — no database required; all messages are cleared on restart
- **SQLite storage** — optional persistent backend; emails survive restarts
- **MIME support** — renders HTML emails, plain text, and raw source

## Quick start

```bash
pip install -r requirements.txt
python main.py
```

Open <http://localhost:8025> to view captured messages.

Configure your application to send mail to `localhost:1025` (no auth, no TLS required).

## Options

| Flag | Default | Description |
|---|---|---|
| `--smtp-host` | `0.0.0.0` | SMTP listen host |
| `--smtp-port` | `1025` | SMTP listen port |
| `--http-host` | `0.0.0.0` | HTTP listen host |
| `--http-port` | `8025` | HTTP listen port |
| `--storage` | `memory` | Storage backend: `memory` or `sqlite` |
| `--storage-path` | `snitchmail.db` | Path to the SQLite file (only with `--storage=sqlite`) |

```bash
# Custom ports with persistent SQLite storage
python main.py --smtp-port 1025 --http-port 9090 --storage=sqlite

# Custom database path
python main.py --storage=sqlite --storage-path /var/data/mail.db
```

## REST API

All endpoints follow the v2 API format.

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v2/messages` | List messages (paginated) |
| `DELETE` | `/api/v2/messages` | Delete all messages |
| `GET` | `/api/v2/messages/:id` | Get single message |
| `DELETE` | `/api/v2/messages/:id` | Delete single message |
| `GET` | `/api/v2/search?kind=&query=` | Search messages |

**Query parameters for listing:**

- `start` — zero-based offset (default `0`)
- `limit` — number of results (default `25`)

**Search kinds:** `containing` (body/subject), `from`, `to`

## Docker

Build and run locally:

```bash
docker build -t snitchmail .

# Run with a local volume for SQLite persistence
docker run -d \
  -p 1025:1025 \
  -p 8025:8025 \
  -v snitchmail-data:/data \
  --name snitchmail \
  snitchmail
```

Open <http://localhost:8025> and point your app at `localhost:1025`.

## Deploy to Azure

Uses **Azure Container Registry (ACR)** to store the image and **Azure Container Instances (ACI)** to run it, with an **Azure File Share** for SQLite persistence.

### 1. Create resources

```bash
# Variables — change these to your own values
RG=snitchmail-rg
ACR=snitchmailacr
ACI=snitchmail
LOCATION=eastus
SHARE=snitchmail-data

# Resource group
az group create --name $RG --location $LOCATION

# Container registry
az acr create --resource-group $RG --name $ACR --sku Basic --admin-enabled true

# Storage account + file share for SQLite
az storage account create --name ${ACR}sa --resource-group $RG --location $LOCATION --sku Standard_LRS
az storage share create --name $SHARE --account-name ${ACR}sa
```

### 2. Build and push the image

```bash
az acr build --registry $ACR --image snitchmail:latest .
```

### 3. Deploy the container

```bash
# Get ACR credentials
ACR_SERVER=$(az acr show --name $ACR --query loginServer -o tsv)
ACR_USER=$(az acr credential show --name $ACR --query username -o tsv)
ACR_PASS=$(az acr credential show --name $ACR --query passwords[0].value -o tsv)

# Get storage key
SA_KEY=$(az storage account keys list --account-name ${ACR}sa --resource-group $RG --query [0].value -o tsv)

# Deploy
az container create \
  --resource-group $RG \
  --name $ACI \
  --image ${ACR_SERVER}/snitchmail:latest \
  --registry-login-server $ACR_SERVER \
  --registry-username $ACR_USER \
  --registry-password $ACR_PASS \
  --ports 1025 8025 \
  --ip-address Public \
  --azure-file-volume-account-name ${ACR}sa \
  --azure-file-volume-account-key $SA_KEY \
  --azure-file-volume-share-name $SHARE \
  --azure-file-volume-mount-path /data
```

### 4. Get the public IP

```bash
az container show --resource-group $RG --name $ACI \
  --query ipAddress.ip -o tsv
```

Open `http://<IP>:8025` for the web UI and point your app at `<IP>:1025` for SMTP.

### Redeploy after changes

```bash
az acr build --registry $ACR --image snitchmail:latest .
az container delete --resource-group $RG --name $ACI --yes
# Re-run the az container create command above
```

## Project structure

```
.
├── main.py           # Entry point
├── storage.py        # In-memory and SQLite message stores
├── smtp_server.py    # SMTP server (aiosmtpd)
├── api.py            # FastAPI REST API + CORS middleware
├── Dockerfile        # Container image definition
├── test_storage.py   # Unit tests
├── requirements.txt
└── web/
    ├── index.html    # Web UI markup
    └── app.js        # Web UI logic (vanilla JS)
```

## Running tests

```bash
pip install pytest
pytest test_storage.py -v
```

## Testing with curl

**PowerShell (Windows):**

```powershell
# Send a test email via SMTP
@"
From: sender@example.com
To: recipient@example.com
Subject: Hello from curl

This is a test email.
"@ | curl smtp://localhost:1025 --mail-from sender@example.com --mail-rcpt recipient@example.com --upload-file -

# List captured messages
curl http://localhost:8025/api/v2/messages | python -m json.tool
```

**bash / Git Bash / WSL:**

```bash
# Send a test email via SMTP
curl smtp://localhost:1025 \
  --mail-from sender@example.com \
  --mail-rcpt recipient@example.com \
  --upload-file - <<'EOF'
From: sender@example.com
To: recipient@example.com
Subject: Hello from curl

This is a test email.
EOF

# List captured messages
curl http://localhost:8025/api/v2/messages | python -m json.tool
```
