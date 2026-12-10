import pydantic


class Child(pydantic.BaseModel):
    """
    A child (convive) attached to the account.
    """
    id: str | None = None  # CLI_ID used by the platform to switch between children.
    name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    rate: str | None = None  # Pricing category, e.g. "DP TICKET - TR J".
    selected: bool = False  # True for the child currently displayed.


class Account(pydantic.BaseModel):
    """
    The account holder's information, as shown on the dashboard.
    """
    establishment: str | None = None
    responsable: str | None = None
    responsable_first_name: str | None = None
    responsable_last_name: str | None = None
    address: str | None = None
    balance: tuple[float, str] | None = None
    balance_date: str | None = None  # DD/MM/YYYY
    child: Child | None = None  # The currently selected child.
    children: list[Child] = []
