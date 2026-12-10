import pydantic


class Transaction(pydantic.BaseModel):
    """
    A single debit/credit entry on the account.
    """
    date: str | None = None  # DD/MM/YY as displayed, None for carry-over lines.
    description: str | None = None
    debit: float | None = None  # Positive amount withdrawn from the account.
    credit: float | None = None  # Positive amount added to the account.
    account: str | None = None  # Account name, e.g. "Avance repas eleves".
