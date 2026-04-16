
# isitme – Simple Network & HTTP Checker
A lightweight FastAPI service that checks whether a given target (domain/IP) is reachable via **ping** and **HTTP**, then logs the results into a PostgreSQL database.
## Features
- Ping check (ICMP echo) – returns success (1/0) and latency (ms)
- HTTP GET check – returns success (1/0) and status code
- All results stored with timestamp in a `check` table
- Uses `.env` for database configuration
## Requirements
See `requirements.txt` (or install manually):

fastapi  
uvicorn  
sqlmodel  
psycopg2-binary  
python-dotenv  
httpx

text

## Setup
1. **Clone the repository**
2. **Create a virtual environment** and activate it
3. **Install dependencies**
 ``bash
  pip install -r requirements.txt  ``

4.  **Set up your environment variables**  
    Create a `.env` file in the project root:
    
    text
    
    DB_URL=postgresql://user:password@localhost/dbname
    
5.  **Run the server**
    
    bash
    
    uvicorn isitme:app --reload
    

## API Endpoint

### `POST /request`

Checks a target and stores the result.

**Request** (query parameter):

text

POST /request?target=example.com

**Response** (JSON):

json

{
 "ping": 1,
 "latency": 12.3,
 "http": 1,
 "http_status": 200
}

-   `ping`: 1 = success, 0 = failure/timeout
    
-   `latency`: round‑trip time in ms (‑1 if failed)
    
-   `http`: 1 = HTTP request succeeded, 0 = failed
    
-   `http_status`: HTTP status code (‑1 if failed)
    

## Database Schema

Table `check` is auto‑created on startup:

-   `id` (serial primary key)
    
-   `time` (timestamp)
    
-   `target` (text)
    
-   `ping` (int)
    
-   `latency` (float)
    
-   `http` (int)
    
-   `http_status` (int)
    

## Notes

-   Ping uses OS `ping` command (works on Windows, Linux, macOS)
    
-   HTTP check has a 5‑second timeout
    
-   Database session is committed after each request
    
-   Rate limiting (`@limiter.limit`) is referenced in the code but requires `slowapi` setup – adjust as needed
