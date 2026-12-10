import re

from bs4 import BeautifulSoup

MONTHS = {
    "janvier": 1,
    "février": 2,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
    "decembre": 12,
}

DAY_CLASS = "fam-mois__jour"


def _parse_caption(caption: str) -> tuple[int, int] | None:
    """Parses a month caption such as "Décembre 2026" into (year, month)."""
    match = re.match(r"\s*(\S+)\s+(\d{4})", caption)
    if not match:
        return None
    month = MONTHS.get(match.group(1).lower())
    if not month:
        return None
    return int(match.group(2)), month


def _cell_status(classes: list[str]) -> tuple[str, bool]:
    """Returns (status, cancelable) from the modifier classes of a day cell."""
    modifiers = {c[len(DAY_CLASS) + 2:] for c in classes if c.startswith(DAY_CLASS + "--")}
    if "reserve" in modifiers:
        return "reserved", True
    if "non-annulable" in modifiers:
        return "reserved", False
    if "reservable" in modifiers:
        return "available", False
    if "passe" in modifiers:
        return "past", False
    return "non-reservable", False


def _html_bookings_parser(html: str) -> list:
    """
    Parses the HTML content of the booking page (aliReservation.php).

    The calendar is one <table class="fam-mois"> per month, captioned
    "Décembre 2026"; each day is a <td class="fam-mois__jour fam-mois__jour--{state}">
    holding the day number and, when actionable, a book/cancel link.

    :param html: The HTML content of the booking page.
    :return: A list of dictionaries containing the parsed data.
    """
    soup = BeautifulSoup(html, "html.parser")
    bookings = []

    for table in soup.find_all("table", class_="fam-mois"):
        caption = table.find("caption")
        year_month = _parse_caption(caption.get_text()) if caption else None
        if not year_month:
            continue
        year, month = year_month

        section = table.find_parent("section")
        heading = section.find("h2") if section else None
        meal = heading.get_text(strip=True) if heading else None

        for cell in table.find_all("td", class_=DAY_CLASS):
            number = cell.find(class_="fam-mois__chiffre")
            if not number or not number.get_text(strip=True).isdigit():
                continue
            classes = cell.get("class", [])
            status, cancelable = _cell_status(classes)

            booking = {
                "date": f"{year:04d}-{month:02d}-{int(number.get_text(strip=True)):02d}",
                "status": status,
                "cancelable": cancelable,
                "meal": meal,
                "today": f"{DAY_CLASS}--aujourdhui" in classes,
            }

            link = cell.find("a", href=True)
            if link:
                href = link["href"]
                booking["link"] = href
                if "date=" in href:
                    booking["identifier"] = href.split("date=", 1)[1]
                if "aliReservationCancel.php" in href:
                    booking["status"], booking["cancelable"] = "reserved", True
                elif "aliReservationDetail.php" in href:
                    booking["status"] = "available"

            bookings.append(booking)

    return bookings
