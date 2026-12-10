import re
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from ..core.request import Request
from ..exceptions import BookingError
from ..models.bookings import Booking
from ..models.session import Session
from ..parser.bookings import _html_bookings_parser


async def list_bookings(session: Session) -> list[Booking]:
    """
    Retrieves every booking on the calendar.
    """
    request = Request("aliReservation.php")
    request.set_session(session.get("session_id"))

    response = await request.send(session)
    try:
        data = _html_bookings_parser(response["bytes"].decode("utf-8"))
    except Exception as e:
        raise BookingError(f"Error parsing bookings page: {e}")

    return [Booking(**entry) for entry in data]


async def get_booking(session: Session, identifier: str) -> Booking | None:
    """
    Retrieves the booking matching the given identifier.

    :raises ValueError: If the identifier is empty.
    """
    identifier = identifier.strip()
    if not identifier:
        raise ValueError("Identifier cannot be empty.")

    bookings = await list_bookings(session)
    return next(
        (b for b in bookings if b.identifier and b.identifier.strip() == identifier),
        None,
    )


async def get_booking_by_date(session: Session, date: str) -> Booking | None:
    """
    Retrieves the booking for a specific date.

    :param date: The date in ISO 8601 format (YYYY-MM-DD).
    :raises ValueError: If the date format is invalid.
    """
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        raise ValueError("Invalid date format. Expected ISO 8601 format (YYYY-MM-DD).")

    bookings = await list_bookings(session)
    return next((b for b in bookings if b.date == date), None)


def _form_fields(html: str, endpoint: str) -> dict[str, str] | None:
    """
    Collects the values a browser would submit for the reservation/cancel
    form posting to `endpoint`: hidden/text inputs, checked radios and
    checkboxes, and the named submit button.

    :return: The form fields, or None if the page has no such form
        (the day is not bookable/cancelable).
    """
    soup = BeautifulSoup(html, "html.parser")
    form = next(
        (
            f
            for f in soup.find_all("form", action=True)
            if f["action"].split("?", 1)[0].endswith(endpoint)
        ),
        None,
    )
    if form is None:
        return None

    fields: dict[str, str] = {}
    for field in form.find_all("input"):
        name = field.get("name")
        if not name:
            continue
        kind = (field.get("type") or "text").lower()
        if kind in ("radio", "checkbox") and not field.has_attr("checked"):
            continue
        if kind in ("submit", "image", "button"):
            continue
        fields[name] = field.get("value", "")

    button = form.find("button", attrs={"name": True})
    if button:
        fields[button["name"]] = button.get("value", "")

    return fields


def _is_failure_page(html: str, endpoint: str) -> bool:
    """
    The platform does not return a machine-readable result. A failed
    booking/cancellation shows an error alert or renders the same form
    again; a successful one redirects back to the calendar.
    """
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one(".fam-alerte--danger"):
        return True
    return any(
        f["action"].split("?", 1)[0].endswith(endpoint)
        for f in soup.find_all("form", action=True)
    )


async def _submit_reservation_action(
    session: Session, identifier: str, cancel: bool, quantity: int = 1
) -> bool:
    endpoint = "aliReservationCancel.php" if cancel else "aliReservationDetail.php"

    request_get = Request(f"{endpoint}?date={identifier}")
    request_get.set_session(session.get("session_id"))
    response_get = await request_get.send(session)
    if response_get["status"] != 200:
        return False

    form_data = _form_fields(
        response_get["bytes"].decode("utf-8", errors="replace"), endpoint
    )
    if form_data is None:
        return False
    if not cancel and "CONS_QUANTITE" in form_data:
        form_data["CONS_QUANTITE"] = str(quantity)

    request_post = Request(endpoint)
    request_post.set_session(session.get("session_id"))
    request_post.set_form_data(urlencode(form_data))
    response_post = await request_post.send(session)

    if not 200 <= response_post["status"] < 400:
        return False
    return not _is_failure_page(
        response_post["bytes"].decode("utf-8", errors="replace"), endpoint
    )


async def book_meal(session: Session, identifier: str, quantity: int = 1) -> bool:
    """
    Books a meal reservation.

    :param identifier: The reservation date identifier.
    :param quantity: The quantity to reserve.
    :return: True on success, False otherwise.
    """
    identifier = identifier.strip()
    if not identifier:
        raise ValueError("Identifier cannot be empty.")
    if quantity < 1:
        raise ValueError("Quantity must be greater than 0.")

    return await _submit_reservation_action(session, identifier, cancel=False, quantity=quantity)


async def cancel_meal(session: Session, identifier: str) -> bool:
    """
    Cancels an existing meal reservation.

    :param identifier: The reservation date identifier.
    :return: True on success, False otherwise.
    """
    identifier = identifier.strip()
    if not identifier:
        raise ValueError("Identifier cannot be empty.")

    return await _submit_reservation_action(session, identifier, cancel=True)
