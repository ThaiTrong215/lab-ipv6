# IPv6 Resource Monitor

A simple web application to monitor the status of IPv6 (and IPv4) resources using ICMP ping. Data is managed via an Excel file.

## Features
- Real-time status monitoring (Online/Offline).
- Background polling of Excel data.
- API to add new resources to the Excel file.
- Clean and modern frontend.

## Tech Stack
- **Backend**: FastAPI (Python)
- **Data**: Pandas + Openpyxl (Excel)
- **Frontend**: Vanilla HTML/JS/CSS
- **Tools**: Loguru (Logging), python-dotenv (Configuration), Ruff (Linting)

## Setup & Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration**:
   Create a `.env` file in the root directory (one has been provided for you):
   ```env
   APP_HOST=0.0.0.0
   APP_PORT=8000
   EXCEL_FILE=ipv6_data.xlsx
   UPDATE_INTERVAL=5
   PING_TIMEOUT=1000
   ```

3. **Prepare Data**:
   Ensure you have an `ipv6_data.xlsx` file in the root directory with the following columns:
   - `Hostname`
   - `Role`
   - `IPv4 Address`
   - `IPv6 Address (ULA)`
   - `Subnet Mask / Prefix`

## Running the Application

Start the server:
```bash
python main.py
```

Open your browser and navigate to `http://localhost:8000`.

## Development

- **Linting**: Run `ruff check .` to check for code issues.
- **Formatting**: Run `ruff format .` to format the code.
