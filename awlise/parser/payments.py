import re

from bs4 import BeautifulSoup


def _html_payments_parser(html: str) -> dict:
    """
    Parses the HTML content of the payment/billing page (aliEncaissement.php).

    The meal price is read from the label of the meal credit option,
    e.g. "REPAS (4,66 € ?Prix du déjeuner)".

    :param html: The HTML content of the payment page.
    :return: A dict with the `meal_price` key: a (float, currency_symbol) tuple.
    """
    soup = BeautifulSoup(html, "html.parser")
    label = soup.find("label", class_="label-credit-lib")
    if label:
        match = re.search(r"\(\s*(\d+(?:[.,]\d+)?)\s*(\S+)", label.get_text(" "))
        if match:
            return {"meal_price": (float(match.group(1).replace(",", ".")), match.group(2))}

    radio = soup.find("input", attrs={"data-id-prix-repas": True})
    if radio:
        try:
            return {"meal_price": (float(radio["data-id-prix-repas"].replace(",", ".")), "€")}
        except ValueError:
            pass

    return {"meal_price": (0.0, "€")}
