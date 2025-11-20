# Gmail Service - Django + Composio Integration

A Django-based service that connects to Gmail via Composio, continuously pulls emails, stores them in a database, and exposes them through an API and UI with real-time WebSocket updates.

## Tasks Completed

✅ **Backend**: Django with Django REST Framework  
✅ **Gmail Integration**: Composio Gmail connector  
✅ **Database**: SQLite for email storage  
✅ **Continuous Polling**: Celery Beat fetches emails every 60 seconds  
✅ **REST API**: Full CRUD API for email management  
✅ **WebSocket**: Real-time email updates via Django Channels  
✅ **UI**: Django templates with live email notifications  
✅ **Email Cleaning**: Automatic removal of tracking URLs, unsubscribe links, and footers  
✅ **Testing**: Comprehensive test suite (36 tests)  
✅ **Windows Support**: Celery configured for Windows compatibility  

##  Quick Start

### Prerequisites

- Python 3.8+
- Redis server
- Composio API key ([Get one here](https://composio.dev/))

### Step 1: Install Dependencies

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Create .env File

Create a `.env` file in the project root:

```env
# Required
COMPOSIO_API_KEY=your-composio-api-key-here

# Optional (uses default if not provided)
GMAIL_AUTH_CONFIG_ID=your-auth-config-id
COMPOSIO_USER_ID=default
```

**How to get COMPOSIO_API_KEY:**
1. Go to https://app.composio.dev/
2. Sign up/Login
3. Navigate to API Keys section
4. Create a new API key
5. Copy and paste into `.env` file

**How to get GMAIL_AUTH_CONFIG_ID (Optional):**
1. Go to https://app.composio.dev/ → Auth Configs
2. Create or find your Gmail auth config
3. Copy the ID (starts with `ac_`)
4. Add to `.env` file

### Step 3: Setup Database

```bash
python manage.py migrate
```

### Step 4: Start Redis

**Windows:**
```bash
# Option 1: Download from https://github.com/microsoftarchive/redis/releases
# Option 2: Use Docker
docker run -d -p 6379:6379 redis:latest
```

**Linux:**
```bash
sudo apt-get install redis-server
sudo systemctl start redis-server
```

**macOS:**
```bash
brew install redis
brew services start redis
```

**Verify Redis is running:**
```bash
redis-cli ping
# Should return: PONG
```

### Step 5: Run the Application

**You need 4 terminals (or 4 separate command prompts):**

#### Terminal 1: Celery Worker
```bash
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/Mac

celery -A gmail_service worker --loglevel=info --pool=solo
```

#### Terminal 2: Celery Beat (Scheduler)
```bash
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/Mac

celery -A gmail_service beat --loglevel=info
```

#### Terminal 3: Django Server

**Option A: Standard Django Server (for development)**
```bash
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/Mac

python manage.py runserver
```

**Daphne Server (for WebSocket support)**
```bash
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/Mac

daphne -b 0.0.0.0 -p 8000 gmail_service.asgi:application
```


### Step 6: Access the Application

- **Connect Gmail**: http://localhost:8000/api/connect/
- **View Live Emails**: http://localhost:8000/api/view-emails/
- **Stored Emails List**: http://localhost:8000/api/emails-list/

## API Endpoints

### Gmail Connection
- `GET /api/connect/` - Connect Gmail account
- `GET /api/accounts/` - List connected accounts
- `GET /api/fetch-emails/` - Manually fetch emails

### Email Management
- `GET /api/emails/` - List all stored emails (JSON, paginated)
- `GET /api/emails/<id>/` - Get email details (JSON)
- `GET /api/emails-list/` - List stored emails (HTML)
- `GET /api/view-emails/` - View live emails with WebSocket (HTML)

### Example API Calls

```bash
# List emails
curl http://localhost:8000/api/emails/

# Get email by ID
curl http://localhost:8000/api/emails/1/

# Search emails
curl "http://localhost:8000/api/emails/?search=important"

# Fetch emails manually
curl http://localhost:8000/api/fetch-emails/?max_results=50
```

## 🧪 Testing

```bash
# Run all tests
python manage.py test

# Run specific test file
python manage.py test emails.tests.test_models
python manage.py test emails.tests.test_views
```


## Configuration

### Email Fetching Settings

In `gmail_service/settings.py`:
- `EMAIL_FETCH_INTERVAL_MINUTES`: Interval between fetches (default: 10 minutes)
- `EMAIL_FETCH_MAX_RESULTS`: Max emails per fetch (default: 50)
- `CELERY_BEAT_SCHEDULE`: Runs every 60 seconds

### Windows-Specific Settings

Celery is automatically configured to use `solo` pool on Windows to avoid multiprocessing issues.

##  Troubleshooting

**Celery worker not starting:**
- Make sure Redis is running: `redis-cli ping`
- Check if port 6379 is available

**No emails being fetched:**
- Verify Gmail account is connected: http://localhost:8000/api/accounts/
- Check Celery worker logs for errors
- Ensure Celery Beat is running

**WebSocket not working:**
- Verify Redis is running
- Check browser console for WebSocket connection errors
- Ensure Daphne server is running (or use `runserver` with Channels)


## Useful Links

- [Composio Documentation](https://docs.composio.dev/)
- [Django Documentation](https://docs.djangoproject.com/)
- [Celery Documentation](https://docs.celeryproject.org/)
- [Django Channels Documentation](https://channels.readthedocs.io/)
