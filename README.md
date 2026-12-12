# Pre-Owned Merchandise Marketplace

A rebuilt, responsive marketplace demo for listing, discovering and recording purchases of pre-owned items.

## Features
- User registration and login with password hashing
- Create product listings with photo upload
- Search by keyword, category and location; sort by price
- Product detail pages and seller contact details
- Purchase history (records an agreement; no payment processing)
- Ratings and feedback
- FAQ chatbot endpoint at `POST /api/chatbot`
- Health endpoint at `/health`

## Run locally
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000.

## Deployment
Build: `pip install -r requirements.txt`; start: `gunicorn app:app`. Set `SECRET_KEY` and `DATA_DIR` in the host environment.

## Important demo limitations
- This is a rebuilt MVP because the repository originally contained only documentation and database files, not the Django `Product/` or `ProductApp/` source packages.
- The chatbot is an FAQ/rule-based helper, not the original ChatterBot NLP model.
- Purchases are records only; there is no payment gateway, escrow, shipping, or dispute workflow.
- Free hosting storage is ephemeral. Listings, accounts and uploaded photos may be lost when the service restarts or redeploys. Do not use it for real transactions or sensitive data.
- For production use, move the database and uploads to persistent managed services, add CSRF protection, email verification, rate limiting, moderation, and stronger transaction workflows.
