# Merge Instructions for Phases 1-2

When your friend's Phase 1-2 code is ready, follow these steps:

## 1. Checkout their branches

```bash
git fetch origin
git checkout phase1-foundation  # or whatever branch name they use
# OR merge their main branch first:
git checkout main
git pull origin main  # or phase1-complete
```

## 2. Merge Phase 1-2 into your branch

```bash
git checkout feature/commitment-prep-automation
git merge phase1-foundation  # or their main branch
```

## 3. Update stub implementations

Replace the stub implementations in `backend/interfaces.py` with real implementations that hook into your APIs. For example:

```python
# Current stub:
def get_contact(self, contact_id: str) -> Optional[ContactProfile]:
    return ContactProfile(id=contact_id, name=f"Contact {contact_id}", ...)

# After Phase 1 merged:
def get_contact(self, contact_id: str) -> Optional[ContactProfile]:
    # Call your actual contact API
    response = requests.get(f"{self.base_url}/contacts/{contact_id}")
    return ContactProfile(**response.json())
```

## 4. Configure environment variables

Copy `.env.example` to `.env` and fill in:
- `DATABASE_URL` - Your PostgreSQL connection string
- `GOOGLE_API_KEY` - For Gemini summarization
- `GOOGLE_CLIENT_ID/SECRET` - For Google Calendar OAuth
- `SECRET_KEY` - For JWT tokens

## 5. Run migrations

```bash
python -m backend.db.migrations
```

## 6. Test the integration

```bash
# Start the server
uvicorn backend.main:app --reload

# Run tests
python -m pytest tests/ -v

# Test the API
curl http://localhost:8000/health
```

## Files Modified During Merge (by your friend)

When Phase 1-2 merges, these files will be updated:

| File | What they implement |
|------|---------------------|
| `backend/interfaces.py` | Real API implementations (replace stubs) |
| `backend/db/migrations.py` | Add Phase 1-2 tables |
| `backend/db/schemas.py` | Add Phase 1-2 SQLAlchemy models |

## API Compatibility

The routes in `commitment_routes.py` and `preparation_routes.py` call the interfaces via the service locator pattern:

```python
# Get the contacts API
from backend.interfaces import get_contacts_api
contacts = get_contacts_api()

# Get the retrieval API  
from backend.interfaces import get_retrieval_api
retrieval = get_retrieval_api()
```

Your friend should call `set_contacts_api()`, `set_retrieval_api()`, and/or `set_meeting_api()` during app startup to inject their implementations.