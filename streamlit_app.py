import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).with_name("girlmath.db")

st.set_page_config(page_title="GirlMath", page_icon="💸", layout="wide")


@st.cache_resource
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            type TEXT DEFAULT 'checking'
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            date TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            account_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income','expense','transfer_in','transfer_out')),
            amount REAL NOT NULL DEFAULT 0,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(account_id) REFERENCES accounts(id)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            UNIQUE(month, category)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS savings_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            name TEXT NOT NULL,
            target REAL NOT NULL,
            saved REAL NOT NULL DEFAULT 0,
            notes TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS monthly_settings (
            month TEXT NOT NULL UNIQUE,
            starting_balance REAL NOT NULL DEFAULT 0
        )
        """
    )

    default_accounts = ["Cash", "Bank", "Savings", "Digital Wallet", "Other"]
    for account_name in default_accounts:
        conn.execute("INSERT OR IGNORE INTO accounts(name) VALUES (?)", (account_name,))

    basic_month = date.today().strftime("%Y-%m")
    for category, amount in [
        ("Food", 900),
        ("Transportation", 600),
        ("Education", 500),
        ("Entertainment", 700),
        ("Shopping", 800),
        ("Subscriptions", 300),
    ]:
        conn.execute(
            "INSERT OR IGNORE INTO budgets(month, category, amount) VALUES (?, ?, ?)",
            (basic_month, category, amount),
        )

    conn.commit()


def currency(value):
    return f"RD${value:,.2f}"


def month_label(month_str):
    try:
        year, month = month_str.split("-")
        return pd.to_datetime(f"{year}-{month}-01").strftime("%B %Y")
    except Exception:
        return month_str


def month_options():
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT month FROM transactions ORDER BY month DESC"
    ).fetchall()
    values = [row["month"] for row in rows]
    current = date.today().strftime("%Y-%m")
    if current not in values:
        values.insert(0, current)
    return values or [current]


def get_previous_month(month_str):
    year, mon = map(int, month_str.split("-"))
    if mon == 1:
        return f"{year - 1}-12"
    return f"{year}-{mon - 1:02d}"


def get_month_summary(month_str):
    conn = get_connection()
    tx = conn.execute(
        """
        SELECT type, amount, category, account_id, description, date
        FROM transactions
        WHERE month = ?
        """,
        (month_str,),
    ).fetchall()

    prev_month = get_previous_month(month_str)
    prev_summary = get_month_summary(prev_month) if prev_month in month_options() else None
    starting = _starting_balance_for_month(month_str)
    if starting == 0 and prev_summary:
        starting = prev_summary["available"]

    income = sum(row["amount"] for row in tx if row["type"] == "income")
    expenses = sum(row["amount"] for row in tx if row["type"] == "expense")
    transfer_in = sum(row["amount"] for row in tx if row["type"] == "transfer_in")
    transfer_out = sum(row["amount"] for row in tx if row["type"] == "transfer_out")
    count = len(tx)
    saved = income + transfer_in - expenses - transfer_out
    available = starting + income + transfer_in - expenses - transfer_out

    budgets = conn.execute(
        "SELECT category, amount FROM budgets WHERE month = ? ORDER BY category",
        (month_str,),
    ).fetchall()
    spent_by_category = {}
    for row in tx:
        if row["type"] == "expense":
            spent_by_category[row["category"]] = spent_by_category.get(row["category"], 0) + row["amount"]

    total_budget = sum(row["amount"] for row in budgets)
    budget_used = sum(spent_by_category.get(row["category"], 0) for row in budgets)
    remaining_budget = total_budget - budget_used

    return {
        "starting": starting,
        "income": income,
        "expenses": expenses,
        "transfer_in": transfer_in,
        "transfer_out": transfer_out,
        "saved": saved,
        "available": available,
        "budget_used": budget_used,
        "remaining_budget": remaining_budget,
        "budget_total": total_budget,
        "transaction_count": count,
        "transactions": tx,
    }


def _starting_balance_for_month(month_str):
    conn = get_connection()
    row = conn.execute(
        "SELECT starting_balance FROM monthly_settings WHERE month = ?",
        (month_str,),
    ).fetchone()
    return float(row["starting_balance"]) if row else 0.0


def set_starting_balance(month_str, amount):
    conn = get_connection()
    conn.execute(
        "INSERT INTO monthly_settings(month, starting_balance) VALUES(?, ?) ON CONFLICT(month) DO UPDATE SET starting_balance = excluded.starting_balance",
        (month_str, amount),
    )
    conn.commit()


def fetch_transactions(month_str):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT t.id, t.date, t.description, t.category, a.name AS account_name, t.type, t.amount, t.notes
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
        WHERE t.month = ?
        ORDER BY date DESC, id DESC
        """,
        (month_str,),
    ).fetchall()
    return [dict(row) for row in rows]


def fetch_accounts_balances():
    conn = get_connection()
    accounts = conn.execute("SELECT id, name FROM accounts ORDER BY name").fetchall()
    output = []
    for account in accounts:
        inflow = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE account_id = ? AND type IN ('income','transfer_in')",
            (account["id"],),
        ).fetchone()[0]
        outflow = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE account_id = ? AND type IN ('expense','transfer_out')",
            (account["id"],),
        ).fetchone()[0]
        recent = conn.execute(
            "SELECT description, type, amount, date FROM transactions WHERE account_id = ? ORDER BY date DESC LIMIT 5",
            (account["id"],),
        ).fetchall()
        output.append(
            {
                "name": account["name"],
                "balance": float(inflow - outflow),
                "income": float(inflow),
                "expenses": float(outflow),
                "recent": [dict(r) for r in recent],
            }
        )
    return output


def fetch_month_history():
    conn = get_connection()
    months = conn.execute(
        "SELECT DISTINCT month FROM transactions ORDER BY month DESC"
    ).fetchall()
    history = []
    for row in months:
        month = row["month"]
        summary = get_month_summary(month)
        history.append(
            {
                "month": month,
                "income": summary["income"],
                "expenses": summary["expenses"],
                "savings": summary["saved"],
                "final_balance": summary["available"],
            }
        )
    return pd.DataFrame(history)


def fetch_budget_rows(month_str):
    conn = get_connection()
    budget_rows = conn.execute(
        "SELECT category, amount FROM budgets WHERE month = ? ORDER BY category",
        (month_str,),
    ).fetchall()
    out = []
    for row in budget_rows:
        category = row["category"]
        spent = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE month = ? AND category = ? AND type = 'expense'",
            (month_str, category),
        ).fetchone()[0]
        out.append({
            "category": category,
            "budget": float(row["amount"]),
            "spent": float(spent),
            "remaining": float(row["amount"]) - float(spent),
            "used": float(spent) / float(row["amount"]) * 100 if float(row["amount"]) else 0,
        })
    return pd.DataFrame(out)


def fetch_goals(month_str):
    conn = get_connection()
    goals = conn.execute(
        "SELECT name, target, saved, notes FROM savings_goals WHERE month = ? ORDER BY name",
        (month_str,),
    ).fetchall()
    return [dict(goal) for goal in goals]


def add_transaction(data):
    conn = get_connection()
    account = conn.execute("SELECT id FROM accounts WHERE name = ?", (data["account"],)).fetchone()
    if not account:
        raise ValueError("Account not found")
    conn.execute(
        "INSERT INTO transactions(month, date, description, category, account_id, type, amount, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["month"],
            data["date"],
            data["description"],
            data["category"],
            account["id"],
            data["type"],
            float(data["amount"]),
            data["notes"],
        ),
    )
    conn.commit()


def delete_transaction(tx_id):
    conn = get_connection()
    conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    conn.commit()


def save_goals(month_str, goals):
    conn = get_connection()
    conn.execute("DELETE FROM savings_goals WHERE month = ?", (month_str,))
    for row in goals:
        if row.get("name"):
            conn.execute(
                "INSERT INTO savings_goals(month, name, target, saved, notes) VALUES (?, ?, ?, ?, ?)",
                (
                    month_str,
                    row["name"],
                    float(row["target"]),
                    float(row["saved"]),
                    row.get("notes", ""),
                ),
            )
    conn.commit()


def save_budget_rows(month_str, rows):
    conn = get_connection()
    conn.execute("DELETE FROM budgets WHERE month = ?", (month_str,))
    for row in rows:
        if row.get("category"):
            conn.execute(
                "INSERT INTO budgets(month, category, amount) VALUES (?, ?, ?)",
                (month_str, row["category"], float(row["budget"])),
            )
    conn.commit()


init_db()

st.markdown(
    """
    <style>
        :root {
            --bg: #fff8fb;
            --pastel-1: #fbe3ed;
            --pastel-2: #f6d7e5;
            --pastel-3: #f4c4d8;
            --pink: #ed9bb8;
            --pink-strong: #de7fa0;
            --pink-deep: #b84d74;
            --pink-dark: #7d2d4c;
            --ink: #492736;
            --muted: #77596a;
        }
        html, body, [data-testid="stAppViewContainer"] {
            background: linear-gradient(180deg, #fffafc 0%, #fff3f8 100%);
            color: var(--ink);
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        .pink-shell {
            background: rgba(255,255,255,0.72);
            border: 3px solid rgba(184,77,116,0.15);
            border-radius: 22px;
            padding: 1rem 1.2rem;
            box-shadow: 0 12px 24px rgba(157,72,109,0.08);
        }
        .pixel-head {
            color: var(--pink-dark);
            font-weight: 800;
            letter-spacing: 0.04em;
        }
        .kpi {
            background: rgba(255,255,255,0.78);
            border: 3px solid rgba(184,77,116,0.15);
            border-radius: 18px;
            padding: 1rem;
            box-shadow: 0 10px 20px rgba(157,72,109,0.08);
        }
        .stButton > button {
            background: linear-gradient(180deg, #b84d74, #c75a88);
            color: white;
            border: 2px solid rgba(125,45,76,0.16);
            border-radius: 12px;
            font-weight: 700;
        }
        .stTabs [role="tablist"] {
            gap: 0.5rem;
        }
        .stTabs [role="tab"] {
            background: rgba(255,255,255,0.6);
            border: 2px solid rgba(184,77,116,0.12);
            border-radius: 12px 12px 0 0;
            color: var(--pink-dark);
            font-weight: 700;
        }
        div[data-baseweb="select"] > div {
            border-radius: 12px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


month_values = month_options()
selected_month = st.selectbox("Select month", month_values, index=0)

left_btn, center, right_btn = st.columns([1, 4, 1])
with left_btn:
    if st.button("← Prev", use_container_width=True):
        prev = get_previous_month(selected_month)
        if prev in month_values:
            selected_month = prev
            st.session_state["selected_month"] = prev
with right_btn:
    if st.button("Next →", use_container_width=True):
        next_month = pd.to_datetime(f"{selected_month}-01") + pd.DateOffset(months=1)
        next_month = next_month.strftime("%Y-%m")
        if next_month not in month_values:
            month_values.append(next_month)
        selected_month = next_month
        st.session_state["selected_month"] = next_month

if "selected_month" in st.session_state:
    selected_month = st.session_state["selected_month"]
else:
    st.session_state["selected_month"] = selected_month

st.markdown(f"<div class='pink-shell'><div class='pixel-head' style='font-size:2rem;'>{month_label(selected_month)}</div></div>", unsafe_allow_html=True)

summary = get_month_summary(selected_month)

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Starting balance</div><div class='pixel-head' style='font-size:1.8rem;'>{currency(summary['starting'])}</div></div>", unsafe_allow_html=True)
with col2:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Income</div><div class='pixel-head' style='font-size:1.8rem;'>{currency(summary['income'])}</div></div>", unsafe_allow_html=True)
with col3:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Expenses</div><div class='pixel-head' style='font-size:1.8rem;'>{currency(summary['expenses'])}</div></div>", unsafe_allow_html=True)
with col4:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Available</div><div class='pixel-head' style='font-size:1.8rem;'>{currency(summary['available'])}</div></div>", unsafe_allow_html=True)

col5, col6, col7, col8 = st.columns(4)
with col5:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Transferred</div><div class='pixel-head' style='font-size:1.5rem;'>{currency(summary['transfer_in'] - summary['transfer_out'])}</div></div>", unsafe_allow_html=True)
with col6:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Saved</div><div class='pixel-head' style='font-size:1.5rem;'>{currency(summary['saved'])}</div></div>", unsafe_allow_html=True)
with col7:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Budget left</div><div class='pixel-head' style='font-size:1.5rem;'>{currency(summary['remaining_budget'])}</div></div>", unsafe_allow_html=True)
with col8:
    st.markdown(f"<div class='kpi'><div style='color:#77596a; font-size:0.8rem; text-transform:uppercase;'>Transactions</div><div class='pixel-head' style='font-size:1.5rem;'>{summary['transaction_count']}</div></div>", unsafe_allow_html=True)

st.write("")

left_col, right_col = st.columns([1.2, 1])
with left_col:
    st.markdown("<div class='pink-shell'><div class='pixel-head' style='font-size:1.2rem;'>✨ Monthly financial summary ✨</div></div>", unsafe_allow_html=True)
    st.caption("Starting money")
    st.write(currency(summary["starting"]))
    st.caption("Income")
    st.write(currency(summary["income"]))
    st.caption("Expenses")
    st.write(currency(summary["expenses"]))
    st.caption("Saved")
    st.write(currency(summary["saved"]))
    st.caption("Available")
    st.write(currency(summary["available"]))

with right_col:
    st.markdown("<div class='pink-shell'><div class='pixel-head' style='font-size:1.2rem;'>🏦 Budget overview</div></div>", unsafe_allow_html=True)
    budget_rows = fetch_budget_rows(selected_month)
    if budget_rows.empty:
        st.info("✦ No budget set for this month yet ✦")
    else:
        for _, row in budget_rows.iterrows():
            used = min(row["used"], 100)
            if row["spent"] > row["budget"]:
                st.warning(f"{row['category']}: budget exceeded ({currency(row['spent'])} / {currency(row['budget'])})")
            st.progress(min(used, 100), text=f"{row['category']}: {currency(row['spent'])} / {currency(row['budget'])}")

st.write("")

accounts = fetch_accounts_balances()
account_df = pd.DataFrame(
    [{"Account": a["name"], "Balance": a["balance"], "Income": a["income"], "Expenses": a["expenses"]} for a in accounts]
)
if not account_df.empty:
    st.markdown("<div class='pink-shell'><div class='pixel-head' style='font-size:1.2rem;'>💳 Accounts</div></div>", unsafe_allow_html=True)
    st.dataframe(account_df, use_container_width=True, hide_index=True)

st.write("")

trans_tab, expense_tab = st.tabs(["Add income", "Add expense"])

with trans_tab:
    with st.form("income_form"):
        amount = st.number_input("Amount", min_value=0.0, step=1.0)
        date_val = st.date_input("Date", value=pd.to_datetime(selected_month + "-01").to_pydatetime())
        description = st.text_input("Description")
        category = st.selectbox("Category", ["Salary", "Freelance", "Side Hustle", "Gift", "Bonus", "Other"]) 
        account = st.selectbox("Account", [row["name"] for row in get_connection().execute("SELECT name FROM accounts ORDER BY name")])
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Add income")
        if submitted:
            if amount > 0 and description:
                add_transaction(
                    {
                        "month": selected_month,
                        "date": date_val.isoformat(),
                        "description": description,
                        "category": category,
                        "account": account,
                        "type": "income",
                        "amount": amount,
                        "notes": notes,
                    }
                )
                st.success("Income successfully added! ✦")
            else:
                st.warning("Please add a valid description and amount.")

with expense_tab:
    with st.form("expense_form"):
        amount = st.number_input("Amount", min_value=0.0, step=1.0, key="expense_amount")
        date_val = st.date_input("Date", value=pd.to_datetime(selected_month + "-01").to_pydatetime(), key="expense_date")
        description = st.text_input("Description", key="expense_desc")
        category = st.selectbox("Category", ["Food", "Transportation", "Education", "Entertainment", "Shopping", "Subscriptions", "Housing", "Health", "Other"], key="expense_category")
        account = st.selectbox("Account", [row["name"] for row in get_connection().execute("SELECT name FROM accounts ORDER BY name")], key="expense_account")
        notes = st.text_area("Notes", key="expense_notes")
        submitted = st.form_submit_button("Add expense")
        if submitted:
            if amount > 0 and description:
                add_transaction(
                    {
                        "month": selected_month,
                        "date": date_val.isoformat(),
                        "description": description,
                        "category": category,
                        "account": account,
                        "type": "expense",
                        "amount": amount,
                        "notes": notes,
                    }
                )
                st.success("Expense registered! ♡")
            else:
                st.warning("Please add a valid description and amount.")

st.write("")

tx_rows = fetch_transactions(selected_month)
if not tx_rows:
    st.markdown(
        """
        <div class='pink-shell' style='text-align:center; padding:2rem;'>
            <div style='font-size:2rem;'>✦ No transactions yet ✦</div>
            <div style='margin-top:0.5rem; color:#77596a;'>Start tracking your money for this month!</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    tx_df = pd.DataFrame(tx_rows)
    st.markdown("<div class='pink-shell'><div class='pixel-head' style='font-size:1.2rem;'>📒 Transactions</div></div>", unsafe_allow_html=True)
    st.data_editor(tx_df, use_container_width=True, hide_index=True, num_rows="static")
    for tx in tx_rows:
        col_del, col_view = st.columns([1, 3])
        with col_del:
            if st.button(f"Delete {tx['description']}", key=f"del_{tx['id']}"):
                delete_transaction(tx["id"])
                st.success("Transaction deleted.")

# monthly history
history_df = fetch_month_history()
if not history_df.empty:
    st.markdown("<div class='pink-shell'><div class='pixel-head' style='font-size:1.2rem;'>🕘 Monthly history</div></div>", unsafe_allow_html=True)
    st.dataframe(history_df, use_container_width=True, hide_index=True)

# budgets and goals editor
st.write("")
st.subheader("Budget editor")
budget_editor_df = fetch_budget_rows(selected_month)
if budget_editor_df.empty:
    budget_editor_df = pd.DataFrame([
        {"category": "Food", "budget": 900},
        {"category": "Transportation", "budget": 600},
        {"category": "Education", "budget": 500},
        {"category": "Entertainment", "budget": 700},
        {"category": "Shopping", "budget": 800},
        {"category": "Subscriptions", "budget": 300},
    ])
edited_budgets = st.data_editor(budget_editor_df, use_container_width=True, hide_index=True, num_rows="dynamic")
if st.button("Save budget plan"):
    save_budget_rows(selected_month, edited_budgets.to_dict("records"))
    st.success("Monthly budget saved! ✦")

st.write("")
st.subheader("Savings goals")
existing_goals = fetch_goals(selected_month)
if not existing_goals:
    existing_goals = [{"name": "New laptop", "target": 50000, "saved": 20000, "notes": ""}]

goals_df = pd.DataFrame(existing_goals)
edited_goals = st.data_editor(goals_df, use_container_width=True, hide_index=True, num_rows="dynamic")
if st.button("Save savings goals"):
    save_goals(selected_month, edited_goals.to_dict("records"))
    st.success("Savings goals updated! ✨")

for goal in edited_goals.to_dict("records"):
    if goal.get("name"):
        pct = min(float(goal.get("saved", 0)) / float(goal.get("target", 1)) * 100, 100) if float(goal.get("target", 0)) else 0
        st.progress(pct, text=f"{goal['name']}: {currency(float(goal.get('saved', 0)))} / {currency(float(goal.get('target', 0)))}")
        if pct >= 100:
            st.balloons()
            st.success("✨ Savings goal reached! ✨")

st.write("")
st.subheader("Charts")
months_order = sorted(month_options())
month_summary_df = pd.DataFrame(
    [
        {
            "Month": month,
            "Income": get_month_summary(month)["income"],
            "Expenses": get_month_summary(month)["expenses"],
            "Saved": get_month_summary(month)["saved"],
            "Balance": get_month_summary(month)["available"],
        }
        for month in months_order
    ]
)

if not month_summary_df.empty:
    income_expense_chart = px.bar(
        month_summary_df,
        x="Month",
        y=["Income", "Expenses"],
        title="Income vs Expenses by month",
        color_discrete_sequence=["#b84d74", "#ed9bb8"],
    )
    st.plotly_chart(income_expense_chart, use_container_width=True)

    expense_by_category = pd.DataFrame(
        [
            {"Category": row["category"], "Amount": row["amount"]}
            for row in get_connection().execute(
                "SELECT category, SUM(amount) AS amount FROM transactions WHERE month = ? AND type = 'expense' GROUP BY category ORDER BY amount DESC",
                (selected_month,),
            ).fetchall()
        ]
    )
    if not expense_by_category.empty:
        st.plotly_chart(px.pie(expense_by_category, names="Category", values="Amount", title="Expenses by category"), use_container_width=True)

    income_by_category = pd.DataFrame(
        [
            {"Category": row["category"], "Amount": row["amount"]}
            for row in get_connection().execute(
                "SELECT category, SUM(amount) AS amount FROM transactions WHERE month = ? AND type = 'income' GROUP BY category ORDER BY amount DESC",
                (selected_month,),
            ).fetchall()
        ]
    )
    if not income_by_category.empty:
        st.plotly_chart(px.pie(income_by_category, names="Category", values="Amount", title="Income by category"), use_container_width=True)

    balance_line = px.line(
        month_summary_df,
        x="Month",
        y="Balance",
        title="Balance evolution",
        line_shape="spline",
        color_discrete_sequence=["#b84d74"],
    )
    st.plotly_chart(balance_line, use_container_width=True)

    savings_line = px.line(
        month_summary_df,
        x="Month",
        y="Saved",
        title="Savings evolution",
        line_shape="spline",
        color_discrete_sequence=["#ed9bb8"],
    )
    st.plotly_chart(savings_line, use_container_width=True)

    account_spending = pd.DataFrame(
        [
            {"Account": name, "Spent": float(total)}
            for name, total in [
                (a["name"], sum(tx["amount"] for tx in get_connection().execute("SELECT amount FROM transactions WHERE account_id = ? AND type = 'expense'", (a["id"],)).fetchall()))
                for a in get_connection().execute("SELECT id, name FROM accounts ORDER BY name").fetchall()
            ]
        ]
    )
    if not account_spending.empty:
        st.plotly_chart(px.bar(account_spending, x="Account", y="Spent", title="Spending by account", color_discrete_sequence=["#b84d74"]), use_container_width=True)

    budget_chart = px.bar(
        fetch_budget_rows(selected_month),
        x="category",
        y="budget",
        title="Budget usage",
        color_discrete_sequence=["#de7fa0"],
    )
    st.plotly_chart(budget_chart, use_container_width=True)

st.write("")
st.subheader("Monthly calendar")
calendar_days = []
for day in range(1, 32):
    try:
        current_day = pd.to_datetime(f"{selected_month}-{day:02d}")
    except ValueError:
        continue
    entries = get_connection().execute(
        "SELECT description, type, amount FROM transactions WHERE month = ? AND date LIKE ? ORDER BY date",
        (selected_month, f"{current_day.strftime('%Y-%m')}-{day:02d}"),
    ).fetchall()
    calendar_days.append((day, entries))

for day, entries in calendar_days:
    if not entries:
        continue
    st.write(f"**{day}**")
    for entry in entries:
        st.write(f"- {entry['description']} — {entry['type']} — {currency(float(entry['amount']))}")

st.caption("Built to keep money organized month by month, with cute retro pink energy.")
