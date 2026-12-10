import pydantic


class Booking(pydantic.BaseModel):
    """
    A single day's booking status on the calendar.

    status is one of:
    - "available": the day can be booked (identifier is set).
    - "reserved": the day is booked (see `cancelable`).
    - "non-reservable": the day is closed / cannot be booked.
    - "past": the day is in the past.
    """
    status: str
    cancelable: bool = False
    link: str | None = None
    date: str | None = None  # ISO 8601 (YYYY-MM-DD)
    identifier: str | None = None  # Value of the `date=` query param of the link.
    meal: str | None = None  # Time slot, e.g. "DEJEUNER".
    today: bool = False
