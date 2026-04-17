from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ACCOUNTS_FILE = DATA_DIR / "HI-Medium_accounts.csv"
TRANSACTIONS_FILE = DATA_DIR / "HI-Medium_Trans.csv"


def resolve_transaction_account_column(frame: pd.DataFrame) -> str:
    for column_name in ("Account", "Account.1"):
        if column_name in frame.columns:
            return column_name
    raise KeyError("Could not find an account column in the transactions file.")


accounts = pd.read_csv(ACCOUNTS_FILE)
transactions = pd.read_csv(TRANSACTIONS_FILE)

transaction_account_column = resolve_transaction_account_column(transactions)

df_join = transactions.merge(
    accounts,
    left_on=transaction_account_column,
    right_on="Account Number",
    how="inner",
)

print(df_join.shape)
print(df_join.head())

df_join.to_csv(DATA_DIR / "joined_data.csv", index=False)