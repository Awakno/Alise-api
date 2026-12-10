# Alise HTTP API Reference

Alise (webparent.paiementdp.com) does not publish an official API. This document is a reverse-engineered reference derived from the `awlise` wrapper library.

**Base URL:** `https://webparent.paiementdp.com/`

All responses are HTML pages. There is no JSON or XML API. Data must be extracted by parsing the HTML.

---

## Authentication

Alise uses server-side PHP sessions. Every authenticated request must include a `PHPSESSID` cookie obtained from a login call.

### Login with credentials

```
POST aliAuthentification.php?site={site_id}
```

**Query parameters**

| Parameter | Type   | Required | Description                              |
|-----------|--------|----------|------------------------------------------|
| `site`    | string | Yes      | Establishment identifier (e.g. `12345`) |

**Request body** — `application/x-www-form-urlencoded`

| Field            | Type   | Description                          |
|------------------|--------|--------------------------------------|
| `txtLogin`       | string | Username or e-mail                   |
| `txtMdp`         | string | Password                             |

**Response**

- HTTP 302 redirect to `aliIndexClient.php` on success, with `Set-Cookie: PHPSESSID=<token>`.
- On failure, HTTP 200 with the login page rendered again and an error alert
  (`<div class="fam-alerte fam-alerte--danger" role="alert">Identifiant ou mot de passe incorrect !</div>`).
- **A `PHPSESSID` cookie is set in both cases**: its presence does not prove the login succeeded.

**Session extraction**

Parse the `Set-Cookie` response header. Split on `;`, then on `=`. The cookie name is `PHPSESSID`.

---

### Login with token

```
GET aliAuthentification.php?site={site_id}&token={token}
```

**Query parameters**

| Parameter | Type   | Required | Description              |
|-----------|--------|----------|--------------------------|
| `site`    | string | Yes      | Establishment identifier |
| `token`   | string | Yes      | Pre-issued auth token    |

**Response** — same as credentials login: check `Set-Cookie` for `PHPSESSID`.

---

### Session usage

All subsequent requests must include:

```
Cookie: PHPSESSID=<session_id>
```

A `User-Agent` header that looks like a browser is also required. The platform rejects or misbehaves with missing or bot-like user agents:

```
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36
```

---

## Endpoints

### Home page

```
GET aliIndexClient.php
```

Returns the user's dashboard. Contains account holder info, balance, and the children attached to the account.

**Parsed fields from HTML**

| Field                    | HTML selector                                        | Notes                                              |
|--------------------------|------------------------------------------------------|----------------------------------------------------|
| `establishment`          | `.fam-entete__etablissement`                         | School name                                        |
| `responsable`            | `.fam-convive__nom strong`                           | Full name of the account holder (`FIRSTNAME LASTNAME`) |
| `responsable_first_name` | —                                                    | First token of `responsable`                       |
| `responsable_last_name`  | —                                                    | Remainder after first space                        |
| `address`                | `.fam-convive__adresse`                              | Lines joined with `\n`                             |
| `balance`                | `.fam-convive__montant`                              | Tuple of `(float, currency_symbol)`, e.g. `(18.43, "€")` |
| `balance_date`           | `.fam-convive__solde time`                           | `DD/MM/YYYY`                                       |
| `children[]`             | `button.fam-convive__enfant[name=CLI_ID]`            | One per child; `value` is the `CLI_ID`, `aria-pressed="true"` marks the selected one, `.fam-convive__tarif` holds the rate. Names are displayed `LASTNAME Firstname` |
| `child`                  | —                                                    | The selected child                                 |

**Data model**

```python
class Account(pydantic.BaseModel):
    establishment: str | None
    responsable: str | None
    responsable_first_name: str | None
    responsable_last_name: str | None
    address: str | None
    balance: tuple[float, str] | None   # (amount, currency_symbol)
    balance_date: str | None
    child: Child | None
    children: list[Child]

class Child(pydantic.BaseModel):
    id: str | None          # CLI_ID
    name: str | None
    first_name: str | None
    last_name: str | None
    rate: str | None        # e.g. "DP TICKET - TR J"
    selected: bool
```

---

### Bookings calendar

```
GET aliReservation.php
```

Returns one `<section>` per meal slot (`<h2>DEJEUNER</h2>`), each holding one `<table class="fam-mois">` per month captioned with the month name and year (`<caption>Décembre 2026</caption>`). Each day is a cell:

```html
<td class="fam-mois__jour fam-mois__jour--reservable">
  <a class="fam-mois__lien" href="aliReservationDetail.php?date=…"><span class="fam-mois__chiffre">14</span></a>
</td>
```

The date is not in the markup: it is rebuilt from the caption and the day number (`.fam-mois__chiffre`) as `YYYY-MM-DD`.

| Cell modifier class                | `status`           | `cancelable` | Link                         |
|------------------------------------|--------------------|--------------|------------------------------|
| `fam-mois__jour--reservable`       | `"available"`      | `False`      | `aliReservationDetail.php`   |
| `fam-mois__jour--reserve`          | `"reserved"`       | `True`       | `aliReservationCancel.php`   |
| `fam-mois__jour--non-annulable`    | `"reserved"`       | `False`      | none                         |
| `fam-mois__jour--ferme`            | `"non-reservable"` | `False`      | none                         |
| `fam-mois__jour--passe`            | `"past"`           | `False`      | none                         |

`fam-mois__jour--aujourdhui` is added to today's cell (`today=True`).

**Booking identifier**

The URL fragment `date=…` from the cell's anchor href. This is a URL-encoded opaque string (e.g. `F%2FrWMpaHllxaxwTQSSGlWqWOzTElAh5C0G12VWvKmlg%3D`). It is required by the book/cancel endpoints.

**Data model**

```python
class Booking(pydantic.BaseModel):
    status: str                 # "available" | "reserved" | "non-reservable" | "past"
    cancelable: bool
    link: str | None            # Full href from the anchor
    date: str | None            # YYYY-MM-DD
    identifier: str | None      # Value of the `date=` query param from the link
    meal: str | None            # e.g. "DEJEUNER"
    today: bool
```

---

### Book a meal

Two-step process: GET the detail page first, then POST the confirmation form.

#### Step 1 — Fetch the booking form

```
GET aliReservationDetail.php?date={identifier}
```

**Query parameters**

| Parameter | Type   | Description                             |
|-----------|--------|-----------------------------------------|
| `date`    | string | URL-encoded booking identifier from the calendar |

A HTTP 200 response is required to proceed. Any other status means the slot is not available.

#### Step 2 — Submit the booking

```
POST aliReservationDetail.php
```

The wrapper submits the fields of the `<form action="aliReservationDetail.php">` found in step 1 (hidden inputs and the `btnOK` button), overriding the quantity. Currently:

**Request body** — `application/x-www-form-urlencoded`

| Field            | Value                       | Notes                           |
|------------------|-----------------------------|----------------------------------|
| `CONS_QUANTITE`  | `"1"` (or higher)           | Number of meals to book          |
| `restaurant`     | `1`                         |                                  |
| `valide_form`    | `1`                         |                                  |
| `btnOK`          | `Valider`                   | Submit button (was an image button `btnOK.x`/`btnOK.y` before) |

**Success detection**

The platform does not return a structured success/failure signal. The booking is considered failed when the response shows an error alert (`.fam-alerte--danger`) or renders the booking form again; otherwise (redirect back to the calendar) it succeeded.

---

### Cancel a booking

Two-step process mirroring the book flow, but against the cancel endpoint.

#### Step 1 — Fetch the cancel form

```
GET aliReservationCancel.php?date={identifier}
```

Same query parameter as booking. HTTP 200 required to proceed.

#### Step 2 — Submit the cancellation

```
POST aliReservationCancel.php
```

**Request body** — `application/x-www-form-urlencoded` (fields of the cancel form)

| Field         | Value     | Notes                                  |
|---------------|-----------|----------------------------------------|
| `ref`         | `cancel`  | Checked radio "Repas à annuler"        |
| `valide_form` | `1`       |                                        |
| `btnOK`       | `Valider` |                                        |

**Success detection** — same as booking.

---

### Financial operations

```
GET aliOperationsFin.php
```

Returns a list of debit/credit entries for the account.

**Parsed fields from HTML**

Each account is a `<section class="operations__compte">` with its name in `.operations__entete`. It holds two tables: a per-category summary (`operations__tableau--synthese`, ignored) and the detailed entries (`operations__tableau--ecritures`), whose `tbody tr` rows are parsed:

| Field         | HTML selector                     | Notes                                           |
|---------------|-----------------------------------|-------------------------------------------------|
| `date`        | `td.operations__date`             | `DD/MM/YY` as displayed, `None` for carry-over lines |
| `description` | `.operations__texte`              | Operation label                                 |
| `debit`       | `td.operations__debit`            | Displayed negative (`-4.66`), returned as a positive float. `None` if empty |
| `credit`      | `td.operations__credit`           | Float. `None` if empty                          |
| `account`     | `.operations__entete`             | Account name                                    |

**Data model**

```python
class Transaction(pydantic.BaseModel):
    date: str | None
    description: str | None
    debit: float | None
    credit: float | None
    account: str | None
```

---

### Meal price

```
GET aliEncaissement.php
```

Returns the billing page. Used to read the price of a single canteen meal (not the account balance — that comes from the home page's `balance` field).

**Parsed fields from HTML**

| Field        | HTML selector                       | Notes                                              |
|--------------|--------------------------------------|-----------------------------------------------------|
| `meal_price` | `<label class="label-credit-lib">`  | Parsed out of a `"REPAS (4,66 € ...)"`-style string, comma decimal converted to a float; tuple of `(float, currency_symbol)`. Falls back to the `data-id-prix-repas` attribute of the meal radio |

If the label is missing or empty, defaults to `(0.0, "€")`.

---

## Request structure summary

| Endpoint                    | Method | Auth cookie | Body type                         |
|-----------------------------|--------|-------------|-----------------------------------|
| `aliAuthentification.php`   | POST   | No          | `application/x-www-form-urlencoded` |
| `aliAuthentification.php`   | GET    | No          | —                                 |
| `aliIndexClient.php`        | GET    | Yes         | —                                 |
| `aliReservation.php`        | GET    | Yes         | —                                 |
| `aliReservationDetail.php`  | GET    | Yes         | —                                 |
| `aliReservationDetail.php`  | POST   | Yes         | `application/x-www-form-urlencoded` |
| `aliReservationCancel.php`  | GET    | Yes         | —                                 |
| `aliReservationCancel.php`  | POST   | Yes         | `application/x-www-form-urlencoded` |
| `aliOperationsFin.php`      | GET    | Yes         | —                                 |
| `aliEncaissement.php`       | GET    | Yes         | —                                 |

---

## Notes

- **Redirects must be disabled.** The login response is a 302 redirect that carries the `Set-Cookie` header. Following the redirect loses the cookie. Set `allow_redirects=False`.
- **Identifiers are URL-encoded opaque tokens.** The `date=` parameter values look like base64 but should be treated as opaque — pass them verbatim (still URL-encoded) in query strings.
- **Session is single-child.** The platform session is tied to one child at a time (the one marked `aria-pressed="true"` among the `CLI_ID` buttons on the home page). Switching child is a `POST aliIndexClient.php` with `CLI_ID={id}`, not wrapped yet.
- **No versioning.** All endpoints use plain `.php` filenames with no version prefix. The platform has no published API contract and may change at any time.
