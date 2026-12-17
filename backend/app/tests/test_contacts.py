"""Tests for contact CRUD endpoints."""

import pytest
from httpx import AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_create_and_list_contacts():
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Create contact
        resp = await client.post("/api/contacts", json={
            "full_name": "Rahul Sharma",
            "email": "rahul@example.com",
            "company": "Acme Corp",
            "job_title": "Engineer",
        })
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["full_name"] == "Rahul Sharma"
        assert data["email"] == "rahul@example.com"
        contact_id = data["id"]

        # List contacts
        resp = await client.get("/api/contacts")
        assert resp.status_code == 200
        contacts = resp.json()
        assert len(contacts) >= 1
        assert any(c["id"] == contact_id for c in contacts)

        # Get single contact
        resp = await client.get(f"/api/contacts/{contact_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == contact_id

        # Update contact
        resp = await client.put(f"/api/contacts/{contact_id}", json={
            "job_title": "Senior Engineer",
        })
        assert resp.status_code == 200
        assert resp.json()["job_title"] == "Senior Engineer"

        # Delete contact
        resp = await client.delete(f"/api/contacts/{contact_id}")
        assert resp.status_code == 204

        # Verify deleted
        resp = await client.get(f"/api/contacts/{contact_id}")
        assert resp.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_email_rejected():
    async with AsyncClient(app=app, base_url="http://test") as client:
        await client.post("/api/contacts", json={
            "full_name": "Rahul",
            "email": "dup@example.com",
        })
        resp = await client.post("/api/contacts", json={
            "full_name": "Rahul 2",
            "email": "dup@example.com",
        })
        assert resp.status_code == 409