# app.py
import streamlit as st
import pandas as pd
import plotly.express as px
import os
import json
import datetime

st.set_page_config(page_title="Personal Finance Tracker", layout="wide")

# ---------------------------
# File paths & defaults
# ---------------------------
DATA_DIR = "data"
TRANSACTIONS_FILE = os.path.join(DATA_DIR, "transactions.csv")
BUDGETS_FILE = os.path.join(DATA_DIR, "budgets.json")

EXPENSE_CATEGORIES = [
    "Food", "Transport", "Bills", "Entertainment", "Shopping", "Health", "Rent", "Other"
]
INCOME_CATEGORIES = [
    "Salary", "Freelance", "Investment", "Gift", "Other"
]

# Ensure data dir and initial files exist
os.makedirs(DATA_DIR, exist_ok=True)
if not os.path.exists(TRANSACTIONS_FILE):
    pd.DataFrame(columns=["date","type","amount","category","description","source","recurring"]).to_csv(TRANSACTIONS_FILE, index=False)
if not os.path.exists(BUDGETS_FILE):
    with open(BUDGETS_FILE, "w") as f:
        json.dump({}, f)

# ---------------------------
# Utilities
# ---------------------------
@st.cache_data(ttl=60)
def load_transactions():
    try:
        df = pd.read_csv(TRANSACTIONS_FILE, parse_dates=["date"])
    except Exception:
        df = pd.DataFrame(columns=["date","type","amount","category","description","source","recurring"])
    # normalize
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if "amount" in df.columns:
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    return df

def append_transaction(row_dict):
    header = not os.path.exists(TRANSACTIONS_FILE) or os.stat(TRANSACTIONS_FILE).st_size == 0
    pd.DataFrame([row_dict]).to_csv(TRANSACTIONS_FILE, mode="a", header=header, index=False)

def load_budgets():
    try:
        with open(BUDGETS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def save_budgets(budgets):
    with open(BUDGETS_FILE, "w") as f:
        json.dump(budgets, f)

# ---------------------------
# Layout: sidebar navigation
# ---------------------------
st.title("💸 Personal Finance Tracker")
menu = st.sidebar.radio("Navigate", ["Dashboard", "Add Transaction", "Budgets", "Import / Export", "Recurring"])

# Load data
df = load_transactions()
budgets = load_budgets()

# ---------------------------
# Dashboard
# ---------------------------
if menu == "Dashboard":
    st.header("Dashboard")
    if df.empty or df.shape[0] == 0:
        st.info("No transactions yet — go to 'Add Transaction' to create your first record.")
    else:
        # date filter
        min_date = df["date"].min().date() if not df["date"].isna().all() else datetime.date.today()
        max_date = df["date"].max().date() if not df["date"].isna().all() else datetime.date.today()
        start_date, end_date = st.date_input("Filter date range", value=[min_date, max_date])

        mask = (df["date"].dt.date >= start_date) & (df["date"].dt.date <= end_date)
        view = df.loc[mask].copy()

        total_income = view.loc[view["type"] == "Income", "amount"].sum()
        total_expense = view.loc[view["type"] == "Expense", "amount"].sum()
        net = total_income - total_expense

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Income", f"₹{total_income:,.2f}")
        c2.metric("Total Expense", f"₹{total_expense:,.2f}")
        c3.metric("Net", f"₹{net:,.2f}")

        # Expense category pie
        st.subheader("Expenses by Category")
        expense_view = view[view["type"] == "Expense"]
        if expense_view.empty:
            st.write("No expenses in the selected range.")
        else:
            fig_pie = px.pie(expense_view, names="category", values="amount", title="Expenses by Category")
            st.plotly_chart(fig_pie, use_container_width=True)

        # Income vs Expense by month
        st.subheader("Income vs Expense (Monthly)")
        view["month"] = view["date"].dt.to_period("M").astype(str)
        monthly = view.groupby(["month", "type"])["amount"].sum().reset_index()
        if monthly.empty:
            st.write("No data to show.")
        else:
            fig_bar = px.bar(monthly, x="month", y="amount", color="type", barmode="group", title="Income vs Expense by Month")
            st.plotly_chart(fig_bar, use_container_width=True)

        # Trend line (Expenses)
        st.subheader("Expense Trend")
        trend = view[view["type"] == "Expense"].set_index("date").resample("W")["amount"].sum().reset_index()
        if trend.empty:
            st.write("No expense trend data.")
        else:
            fig_line = px.line(trend, x="date", y="amount", title="Weekly Expense Trend")
            st.plotly_chart(fig_line, use_container_width=True)

        # Recent transactions
        st.subheader("Recent transactions")
        st.dataframe(view.sort_values("date", ascending=False).head(50))

# ---------------------------
# Add Transaction
# ---------------------------
elif menu == "Add Transaction":
    st.header("Add Transaction")
    with st.form("tx_form", clear_on_submit=True):
        tx_type = st.selectbox("Type", ["Expense", "Income"])
        tx_date = st.date_input("Date", datetime.date.today())
        amount = st.number_input("Amount (INR)", min_value=0.0, format="%f")
        if tx_type == "Expense":
            category = st.selectbox("Category", EXPENSE_CATEGORIES)
        else:
            category = st.selectbox("Category", INCOME_CATEGORIES)
        description = st.text_area("Description (optional)")
        source = st.text_input("Source / Account (optional)")
        recurring = st.selectbox("Recurring", ["No", "Monthly", "Weekly", "Yearly"])
        submitted = st.form_submit_button("Save transaction")
        if submitted:
            row = {
                "date": pd.to_datetime(tx_date).strftime("%Y-%m-%d"),
                "type": tx_type,
                "amount": float(amount),
                "category": category,
                "description": description,
                "source": source,
                "recurring": recurring
            }
            append_transaction(row)
            st.success("Transaction saved ✅")
            st.rerun()

# ---------------------------
# Budgets
# ---------------------------
elif menu == "Budgets":
    st.header("Budgets (Monthly)")
    st.write("Set monthly budgets per category. The app shows how much you've spent this month and progress bars.")

    all_categories = sorted(set(list(EXPENSE_CATEGORIES) + df["category"].dropna().unique().tolist()))
    with st.form("budget_form"):
        cat = st.selectbox("Select category", all_categories)
        amt = st.number_input("Monthly budget for this category (INR)", min_value=0.0, format="%f")
        save = st.form_submit_button("Save budget")
        if save:
            budgets[cat] = float(amt)
            save_budgets(budgets)
            st.success(f"Saved budget for {cat}")

    if budgets:
        st.subheader("Budget status for current month")
        month_start = datetime.date.today().replace(day=1)
        mask = df["date"] >= pd.to_datetime(month_start)
        spent_map = df.loc[mask & (df["type"] == "Expense")].groupby("category")["amount"].sum().to_dict()
        for category_name, bud in budgets.items():
            spent = spent_map.get(category_name, 0.0)
            pct = spent / bud if bud > 0 else 0
            st.write(f"**{category_name}** — ₹{spent:,.2f} / ₹{bud:,.2f}")
            st.progress(min(int(pct * 100), 100))
            if pct >= 1:
                st.error(f"Budget exceeded for {category_name} ({pct*100:.0f}%)")
            elif pct >= 0.8:
                st.warning(f"Approaching budget for {category_name} ({pct*100:.0f}%)")

# ---------------------------
# Import / Export
# ---------------------------
elif menu == "Import / Export":
    st.header("Import / Export transactions")
    st.write("You can download existing transactions CSV or upload a CSV to append rows.")
    with open(TRANSACTIONS_FILE, "rb") as f:
        st.download_button("Download transactions CSV", data=f, file_name="transactions.csv")

    uploaded = st.file_uploader("Upload CSV to append (must have same columns)", type=["csv"])
    if uploaded is not None:
        try:
            new_df = pd.read_csv(uploaded, parse_dates=["date"])
            # append
            existing = pd.read_csv(TRANSACTIONS_FILE)
            combined = pd.concat([existing, new_df], ignore_index=True)
            combined.to_csv(TRANSACTIONS_FILE, index=False)
            st.success(f"Appended {len(new_df)} rows.")
            st.rerun()
        except Exception as e:
            st.error("Failed to import CSV: " + str(e))

# ---------------------------
# Recurring
# ---------------------------
elif menu == "Recurring":
    st.header("Recurring Transactions")
    rec_df = df[df["recurring"] != "No"]
    if rec_df.empty:
        st.info("No recurring transactions found. Mark transactions as 'Monthly' (or Weekly/Yearly) when adding to make them recurring.")
    else:
        st.subheader("Active recurring entries")
        st.dataframe(rec_df.sort_values("date", ascending=False))

        if st.button("Generate recurring entries for this month"):
            today = datetime.date.today()
            generated = 0
            for _, r in rec_df.iterrows():
                freq = r["recurring"]
                try:
                    original_day = r["date"].day
                except Exception:
                    original_day = 1
                if freq == "Monthly":
                    # choose day in current month (safe)
                    day = min(original_day, 28)
                    new_date = today.replace(day=day)
                elif freq == "Weekly":
                    new_date = today
                elif freq == "Yearly":
                    new_date = today
                else:
                    continue
                new_row = {
                    "date": pd.to_datetime(new_date).strftime("%Y-%m-%d"),
                    "type": r["type"],
                    "amount": float(r["amount"]),
                    "category": r["category"],
                    "description": r.get("description", ""),
                    "source": r.get("source", ""),
                    "recurring": r["recurring"],
                }
                append_transaction(new_row)
                generated += 1
            st.success(f"Generated {generated} recurring transactions.")
            st.rerun()

