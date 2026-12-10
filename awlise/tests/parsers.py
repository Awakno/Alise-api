"""
Offline tests for the HTML parsers, using anonymized snippets of the
"fam-*" design system pages Alise rolled out in late 2026.

Run with: python awlise/tests/parsers.py (or pytest)
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from awlise.api.bookings import _form_fields, _is_failure_page
from awlise.api.auth import _check_authentication
from awlise.exceptions import AuthenticationError
from awlise.parser.bookings import _html_bookings_parser
from awlise.parser.account import _html_account_parser
from awlise.parser.payments import _html_payments_parser
from awlise.parser.transactions import _html_transactions_parser

HOME_HTML = """
<header class="fam-entete"><p class="fam-entete__service">Espace famille -
<span class="fam-entete__etablissement">LYCEE TEST</span></p></header>
<section class="fam-convive">
  <p class="fam-convive__nom">Connecté sous : <strong>JEAN DUPONT</strong></p>
  <p class="fam-convive__adresse">1 RUE TEST<br>75000 PARIS</p>
  <form class="fam-convive__choix" method="post" action="aliIndexClient.php">
    <button type="submit" class="fam-convive__enfant" name="CLI_ID" value="1" aria-pressed="false">DUPONT MARIE <span class="fam-convive__tarif">(DP TICKET)</span></button>
    <button type="submit" class="fam-convive__enfant" name="CLI_ID" value="2" aria-pressed="true">DUPONT PAUL <span class="fam-convive__tarif">(DP TICKET - TR J)</span></button>
  </form>
  <p class="fam-convive__solde">Solde au <time>10/12/2026</time> : <strong class="fam-convive__montant">-1 234,50 €</strong></p>
</section>
"""

BOOKING_HTML = """
<section class="fam-pile"><h2>DEJEUNER</h2>
<table class="fam-mois"><caption class="fam-mois__titre">Décembre 2026</caption><tbody><tr>
<td></td>
<td class="fam-mois__jour fam-mois__jour--passe"><span class="fam-mois__contenu"><span class="fam-mois__chiffre">1</span></span></td>
<td class="fam-mois__jour fam-mois__jour--ferme fam-mois__jour--aujourdhui"><span class="fam-mois__chiffre">2</span></td>
<td class="fam-mois__jour fam-mois__jour--reserve"><a class="fam-mois__lien" href="aliReservationCancel.php?date=AAA%3D"><span class="fam-mois__chiffre">3</span></a></td>
<td class="fam-mois__jour fam-mois__jour--reservable"><a class="fam-mois__lien" href="aliReservationDetail.php?date=BBB%3D"><span class="fam-mois__chiffre">4</span></a></td>
<td class="fam-mois__jour fam-mois__jour--non-annulable"><span class="fam-mois__chiffre">5</span></td>
</tr></tbody></table>
<table class="fam-mois"><caption class="fam-mois__titre">Janvier 2027</caption><tbody><tr>
<td class="fam-mois__jour fam-mois__jour--ferme"><span class="fam-mois__chiffre">1</span></td>
</tr></tbody></table></section>
"""

OPERATIONS_HTML = """
<section class='operations__compte'>
  <h2 class='operations__entete'>Avance repas</h2>
  <table class='operations__tableau operations__tableau--synthese'><tbody>
    <tr><td class='operations__date'>10/12/26</td><td class='operations__designation'><span class='operations__texte'>REPAS</span></td>
    <td class='operations__debit'>-99.00</td><td class='operations__credit'></td></tr>
  </tbody></table>
  <table class='operations__tableau operations__tableau--ecritures'><tbody>
    <tr><td class='operations__date'>10/12/26</td><td class='operations__designation'><span class='operations__icone'><i></i></span> <span class='operations__texte'>DEJEUNER</span></td>
    <td class='operations__debit'>-4.66</td><td class='operations__credit'></td></tr>
    <tr><td class='operations__date'></td><td class='operations__designation'><span class='operations__texte'>REPORT</span></td>
    <td class='operations__debit'></td><td class='operations__credit'>0.17</td></tr>
  </tbody></table>
</section>
"""

BOOK_FORM_HTML = """
<form class="fam-convive__choix" method="post" action="aliIndexClient.php"><button name="CLI_ID" value="2">X</button></form>
<form id="frmReservation" method="post" action="aliReservationDetail.php">
  <input type="hidden" name="CONS_QUANTITE" value="1">
  <input type="hidden" name="restaurant" value="1" />
  <input type="hidden" name="valide_form" value="1" />
  <button type="submit" name="btnOK" value="Valider">Réserver</button>
</form>
"""

CANCEL_FORM_HTML = """
<form id="frmPaiement" method="post" action="aliReservationCancel.php">
  <input type="radio" name="ref" value="cancel" checked required>
  <input type="radio" name="ref" value="other">
  <input type="hidden" name="valide_form" value="1" />
  <button type="submit" name="btnOK" value="Valider">Annuler</button>
</form>
"""

LOGIN_ERROR_HTML = """
<div class="fam-alerte fam-alerte--danger" role="alert"><p class="fam-alerte__titre">Identifiant ou mot de passe incorrect !</p></div>
<form id="frmAuthentification" method="post"></form>
"""


def test_account():
    account = _html_account_parser(HOME_HTML)
    assert account.establishment == "LYCEE TEST"
    assert account.responsable == "JEAN DUPONT"
    assert account.responsable_first_name == "JEAN"
    assert account.address == "1 RUE TEST\n75000 PARIS"
    assert account.balance == (-1234.5, "€")
    assert account.balance_date == "10/12/2026"
    assert len(account.children) == 2
    assert account.child.id == "2"
    assert account.child.first_name == "PAUL"
    assert account.child.last_name == "DUPONT"
    assert account.child.rate == "DP TICKET - TR J"


def test_bookings():
    bookings = {b["date"]: b for b in _html_bookings_parser(BOOKING_HTML)}
    assert set(bookings) == {
        "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2027-01-01",
    }
    assert bookings["2026-12-01"]["status"] == "past"
    assert bookings["2026-12-02"]["status"] == "non-reservable"
    assert bookings["2026-12-02"]["today"] is True
    assert bookings["2026-12-03"]["status"] == "reserved"
    assert bookings["2026-12-03"]["cancelable"] is True
    assert bookings["2026-12-03"]["identifier"] == "AAA%3D"
    assert bookings["2026-12-04"]["status"] == "available"
    assert bookings["2026-12-04"]["identifier"] == "BBB%3D"
    assert bookings["2026-12-05"]["status"] == "reserved"
    assert bookings["2026-12-05"]["cancelable"] is False
    assert bookings["2026-12-04"]["meal"] == "DEJEUNER"


def test_transactions():
    transactions = _html_transactions_parser(OPERATIONS_HTML)
    assert len(transactions) == 2  # synthesis table is ignored
    assert transactions[0].date == "10/12/26"
    assert transactions[0].description == "DEJEUNER"
    assert transactions[0].debit == 4.66
    assert transactions[0].credit is None
    assert transactions[0].account == "Avance repas"
    assert transactions[1].date is None
    assert transactions[1].credit == 0.17


def test_book_form():
    assert _form_fields(BOOK_FORM_HTML, "aliReservationDetail.php") == {
        "CONS_QUANTITE": "1",
        "restaurant": "1",
        "valide_form": "1",
        "btnOK": "Valider",
    }
    assert _form_fields(BOOK_FORM_HTML, "aliReservationCancel.php") is None


def test_cancel_form():
    assert _form_fields(CANCEL_FORM_HTML, "aliReservationCancel.php") == {
        "ref": "cancel",
        "valide_form": "1",
        "btnOK": "Valider",
    }


def test_login_error():
    response = {"status": 200, "headers": [], "bytes": LOGIN_ERROR_HTML.encode()}
    try:
        _check_authentication(response)
    except AuthenticationError as e:
        assert "incorrect" in str(e)
    else:
        raise AssertionError("expected AuthenticationError")

    _check_authentication({"status": 302, "headers": [], "bytes": b""})


PAYMENTS_HTML = """
<input type="radio" name="rbCredit" value="1|28|REPAS" data-id-prix-repas="4.66" checked>
<label class="label-credit-lib" for="rbType_1">REPAS (4,66 € <sup class="tooltip">?<span class="help">Prix du déjeuner</span></sup>)</label>
"""


def test_payments():
    assert _html_payments_parser(PAYMENTS_HTML) == {"meal_price": (4.66, "€")}
    assert _html_payments_parser("<html></html>") == {"meal_price": (0.0, "€")}


def test_failure_page():
    assert _is_failure_page(LOGIN_ERROR_HTML, "aliReservationDetail.php")
    assert _is_failure_page(BOOK_FORM_HTML, "aliReservationDetail.php")
    assert not _is_failure_page("<html><body>Réserver un repas</body></html>", "aliReservationDetail.php")


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            test()
            print("ok", name)
