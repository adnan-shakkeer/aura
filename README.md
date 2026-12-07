# AURA

AURA is a premium perfume e-commerce platform built with Django. It provides a customer-facing storefront and a separate custom admin panel for managing products, orders, customers, offers, coupons, returns, and sales reporting.

The project is organized as a Django backend in `backend/`, with customer applications under `backend/user_panel/` and administrative applications under `backend/admin_panel/`.

## Features

### Customer features

- Email-based registration with OTP verification, login, logout, and OTP-based password reset.
- Google OAuth sign-in through `django-allauth`.
- Profile management, password changes, email changes with OTP verification, and profile image support.
- Address book with add, edit, delete, and default-address management.
- Home page, shop listing, product search suggestions, product detail pages, and brand pages.
- Shopping cart and wishlist.
- Checkout with saved addresses, coupon application, and a Buy Now flow.
- Cash on Delivery, Razorpay, and AURA wallet payment methods.
- Order history, order details, PDF invoice downloads, order and item cancellation, and return requests.
- Wallet with Razorpay top-ups, transaction history, and refunds.
- Referral codes and referral reward tracking.

### Admin features

- Custom admin authentication and protected admin panel.
- Dashboard with business metrics, recent orders, and sales charts.
- Product and product-variant management, including image processing.
- Category, brand, offer, and coupon management.
- Customer listing with block and unblock controls.
- Order listing, order details, and order-status updates.
- Return request review with approve and reject actions.
- Sales reports with CSV and PDF exports.

### Payment and order management

- Razorpay order creation, payment verification, retry, and failure flows.
- Cash on Delivery and wallet payment support.
- Order lifecycle and status-event tracking.
- Coupon validation with total and per-customer usage limits.
- Wallet ledger, top-ups, and refunds.
- PDF invoices and sales reports.

## Technology stack

- Python 3.12
- Django 6.1
- PostgreSQL with `psycopg` 3
- Django templates
- Tailwind CSS via CDN
- JavaScript
- `django-allauth` for authentication and Google OAuth
- Razorpay for payment processing
- ReportLab for PDF invoices and reports
- Pillow for image handling
- `python-dotenv` for environment configuration
- Chart.js and Lucide in the admin interface

The pinned Python dependencies are listed in `backend/requirements.txt`.

## Project structure

```text
aura/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/          # Django settings, URLs, WSGI/ASGI, and email backend
│   ├── user_panel/      # Customer-facing applications
│   ├── admin_panel/     # Custom admin applications
│   ├── templates/       # Shared customer templates
│   └── static/          # Static image assets
├── .gitignore
└── README.md
```

Customer applications in `backend/user_panel/` include authentication, home, shop, brands, cart, wishlist, checkout, orders, payments, wallet, referrals, address, user profile, and pricing.

Administrative applications in `backend/admin_panel/` include admin authentication, dashboard, customer management, products, categories, brands, offers, coupons, orders, returns, and reports.

Local media uploads are stored under `backend/media/` and are not committed to the repository.

## Local setup

### Prerequisites

- Python 3.12 (recommended development version)
- PostgreSQL
- Git

### 1. Clone the repository

```bash
git clone https://github.com/adnan-shakkeer/aura.git
cd aura
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
```

### 4. Configure environment variables

Create a local environment file from the provided template.

Windows PowerShell:

```powershell
Copy-Item backend\.env.example backend\.env
```

macOS or Linux:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and provide your local PostgreSQL, email, Razorpay, and Django settings. Do not commit this file.

### 5. Prepare PostgreSQL

Create a PostgreSQL database matching `DB_NAME` in `backend/.env` and ensure the configured database user has access to it.

### 6. Apply migrations

```bash
cd backend
python manage.py migrate
```

### 7. Create an administrator account

```bash
python manage.py createsuperuser
```

### 8. Run the development server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` for the storefront. Django's built-in admin is available at `/admin/`, and the custom admin panel is available under `/admin-panel/`.

## Environment configuration

Sensitive configuration is supplied through environment variables. `backend/.env.example` is the template for local development.

The following variables are defined in the template:

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Django secret key used for cryptographic signing. |
| `DEBUG` | Enables Django debug mode when set to `True`. |
| `DB_NAME` | PostgreSQL database name. |
| `DB_USER` | PostgreSQL database user. |
| `DB_PASSWORD` | PostgreSQL database password. |
| `DB_HOST` | PostgreSQL host. |
| `DB_PORT` | PostgreSQL port. |
| `EMAIL_HOST_USER` | SMTP account used for email and OTP delivery. |
| `EMAIL_HOST_PASSWORD` | SMTP account password or app password. |
| `RAZORPAY_KEY_ID` | Razorpay API key identifier. |
| `RAZORPAY_KEY_SECRET` | Razorpay API key secret. |

Never commit `backend/.env`, credentials, private keys, or production secrets. Use unique values for each environment.

## Payment configuration

Razorpay payments require both `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to be configured in the environment. Use Razorpay test credentials during development and keep live credentials out of the repository.

Payment availability depends on valid Razorpay configuration. Do not commit real or test credentials to Git.

## Project status

AURA is under active development. Production deployment preparation is ongoing, and the project is not currently presented as a publicly deployed service.

## License

No project-level open-source license is currently provided. No general permission to copy, modify, distribute, or reuse this project is granted.
