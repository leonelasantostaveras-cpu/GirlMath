import { useMemo, useState } from 'react';

const initialTransactions = [
  { id: 1, name: 'Paycheck', category: 'Income', amount: 3600, type: 'income', date: 'Aug 02' },
  { id: 2, name: 'Freelance design', category: 'Income', amount: 840, type: 'income', date: 'Aug 04' },
  { id: 3, name: 'Rent', category: 'Housing', amount: 1550, type: 'expense', date: 'Aug 07' },
  { id: 4, name: 'Groceries', category: 'Food', amount: 420, type: 'expense', date: 'Aug 09' },
  { id: 5, name: 'Streaming', category: 'Fun', amount: 28, type: 'expense', date: 'Aug 10' },
  { id: 6, name: 'Boutique haul', category: 'Shopping', amount: 210, type: 'expense', date: 'Aug 11' },
];

const monthlyFlow = [36, 52, 44, 68, 59, 78, 90, 82, 72, 86, 94, 60];

const navigation = ['Dashboard', 'Accounts', 'Income', 'Expenses', 'Savings', 'Goals', 'Reports'];

const budgetProgress = [
  { label: 'Housing', used: 86, total: 2000, color: 'pink' },
  { label: 'Food', used: 69, total: 900, color: 'rose' },
  { label: 'Fun', used: 59, total: 700, color: 'peach' },
];

const goalProgress = [
  { label: 'Tokyo trip', current: 2400, target: 4000, accent: 'star' },
  { label: 'Emergency fund', current: 7100, target: 10000, accent: 'heart' },
];

function formatCurrency(value) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 2,
  }).format(value);
}

export default function App() {
  const [transactions, setTransactions] = useState(initialTransactions);
  const [form, setForm] = useState({ name: '', amount: '', type: 'expense', category: 'Food' });

  const totals = useMemo(() => {
    const income = transactions
      .filter((item) => item.type === 'income')
      .reduce((sum, item) => sum + Number(item.amount || 0), 0);

    const expenses = transactions
      .filter((item) => item.type === 'expense')
      .reduce((sum, item) => sum + Number(item.amount || 0), 0);

    const balance = income - expenses;
    const savings = Math.min(2640, income * 0.38 + 760);

    return { income, expenses, balance, savings };
  }, [transactions]);

  const updateTransaction = (id, field, value) => {
    setTransactions((current) =>
      current.map((item) => {
        if (item.id !== id) return item;
        const nextItem = { ...item, [field]: value };
        if (field === 'amount') {
          nextItem.amount = Math.max(0, Number(value) || 0);
        }
        return nextItem;
      }),
    );
  };

  const removeTransaction = (id) => {
    setTransactions((current) => current.filter((item) => item.id !== id));
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    const name = form.name.trim();
    const amount = Number(form.amount);

    if (!name || !Number.isFinite(amount) || amount <= 0) return;

    setTransactions((current) => [
      {
        id: Date.now(),
        name,
        category: form.category,
        amount,
        type: form.type,
        date: 'Today',
      },
      ...current,
    ]);

    setForm({ name: '', amount: '', type: 'expense', category: 'Food' });
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">
            <span className="pixel-coin small" />
          </div>
          <div>
            <p className="brand-kicker">cute cash</p>
            <h1>GirlMath</h1>
          </div>
        </div>

        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map((item, index) => (
            <button key={item} type="button" className={`nav-item ${index === 0 ? 'active' : ''}`}>
              <span className={`nav-icon ${['dashboard', 'wallet', 'coin', 'wallet-alt', 'bank', 'star', 'chart'][index]}`} />
              <span>{item}</span>
            </button>
          ))}
        </nav>

        <div className="mini-card">
          <div className="mini-card-header">
            <span className="pixel-sparkle" />
            <span>Streak</span>
          </div>
          <strong>12 days</strong>
          <p>Money habits on track</p>
        </div>
      </aside>

      <main className="content-panel">
        <header className="topbar">
          <div>
            <p className="eyebrow">Financial board</p>
            <h2>Good evening, Mia</h2>
          </div>
          <div className="topbar-actions">
            <button type="button" className="soft-button">Monthly view</button>
            <button type="button" className="primary-button">Add entry</button>
          </div>
        </header>

        <section className="hero-card">
          <div className="hero-stars" aria-hidden="true">
            <span className="star star-1" />
            <span className="star star-2" />
            <span className="star star-3" />
            <span className="star star-4" />
          </div>

          <div className="hero-info">
            <p className="eyebrow">Current balance</p>
            <h3>{formatCurrency(totals.balance)}</h3>
            <div className="hero-meta">
              <span className="trend up">+{formatCurrency(totals.income * 0.18)}</span>
              <span>vs last month</span>
            </div>
          </div>

          <div className="hero-decor" aria-hidden="true">
            <span className="pixel-coin large" />
            <span className="pixel-coin medium" />
            <span className="pixel-coin small" />
            <span className="pixel-sparkle large" />
          </div>
        </section>

        <section className="stats-grid">
          <article className="stat-card accent">
            <div className="card-header">
              <div className="icon-wrap">
                <img src="/assets/decorations/pixel-coin.svg" alt="" />
              </div>
              <span>Income</span>
            </div>
            <strong>{formatCurrency(totals.income)}</strong>
            <small>+12.4% from last month</small>
          </article>

          <article className="stat-card">
            <div className="card-header">
              <div className="icon-wrap">
                <img src="/assets/icons/wallet.svg" alt="" />
              </div>
              <span>Expenses</span>
            </div>
            <strong>{formatCurrency(totals.expenses)}</strong>
            <small>-6.1% from last month</small>
          </article>

          <article className="stat-card">
            <div className="card-header">
              <div className="icon-wrap">
                <img src="/assets/icons/piggy-bank.svg" alt="" />
              </div>
              <span>Savings</span>
            </div>
            <strong>{formatCurrency(totals.savings)}</strong>
            <small>61% of target</small>
          </article>

          <article className="stat-card">
            <div className="card-header">
              <div className="icon-wrap">
                <img src="/assets/decorations/pixel-star.svg" alt="" />
              </div>
              <span>Goals</span>
            </div>
            <strong>3 active</strong>
            <small>2 nearing target</small>
          </article>
        </section>

        <section className="content-grid">
          <article className="panel">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Budget</p>
                <h3>Spending plan</h3>
              </div>
              <span className="pill">82% used</span>
            </div>

            {budgetProgress.map((item) => (
              <div key={item.label} className="budget-item">
                <div className="label-row">
                  <span>{item.label}</span>
                  <strong>
                    {formatCurrency(item.used)} / {formatCurrency(item.total)}
                  </strong>
                </div>
                <div className="bar">
                  <span style={{ width: `${Math.min(item.used / item.total * 100, 100)}%` }} />
                </div>
              </div>
            ))}
          </article>

          <article className="panel">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Goals</p>
                <h3>Dream fund</h3>
              </div>
              <span className="pixel-sparkle small" />
            </div>

            {goalProgress.map((goal) => (
              <div key={goal.label} className="goal-item">
                <div className="goal-head">
                  <div className="goal-label">
                    <span className={`goal-icon ${goal.accent}`} />
                    <span>{goal.label}</span>
                  </div>
                  <strong>
                    {formatCurrency(goal.current)} / {formatCurrency(goal.target)}
                  </strong>
                </div>
                <div className="bar goal-bar">
                  <span style={{ width: `${Math.min(goal.current / goal.target * 100, 100)}%` }} />
                </div>
              </div>
            ))}
          </article>
        </section>

        <section className="bottom-grid">
          <article className="panel chart-panel">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Cash flow</p>
                <h3>Monthly pulse</h3>
              </div>
              <span className="pill success">Healthy</span>
            </div>

            <div className="chart" aria-label="Monthly cash flow chart">
              {monthlyFlow.map((value, index) => (
                <span key={index} className="chart-bar" style={{ height: `${value}%` }} />
              ))}
            </div>
          </article>

          <article className="panel note-panel">
            <div className="note-badge">
              <span className="pixel-star small" />
              Achievement unlocked
            </div>
            <h3>Small wins add up</h3>
            <p>
              You saved <strong>{formatCurrency(380)}</strong> this week by sticking to your planned spending.
            </p>
          </article>
        </section>

        <section className="panel transaction-panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Transactions</p>
              <h3>Editable ledger</h3>
            </div>
          </div>

          <form className="transaction-form" onSubmit={handleSubmit}>
            <input
              type="text"
              placeholder="Name"
              value={form.name}
              onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))}
            />
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="Amount"
              value={form.amount}
              onChange={(event) => setForm((current) => ({ ...current, amount: event.target.value }))}
            />
            <select
              value={form.type}
              onChange={(event) => setForm((current) => ({ ...current, type: event.target.value }))}
            >
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
            <select
              value={form.category}
              onChange={(event) => setForm((current) => ({ ...current, category: event.target.value }))}
            >
              <option value="Food">Food</option>
              <option value="Housing">Housing</option>
              <option value="Transport">Transport</option>
              <option value="Fun">Fun</option>
              <option value="Income">Income</option>
              <option value="Shopping">Shopping</option>
            </select>
            <button type="submit" className="primary-button compact">Add</button>
          </form>

          <div className="transaction-list">
            {transactions.map((transaction) => (
              <div key={transaction.id} className="transaction-row">
                <div className="transaction-info">
                  <span className="transaction-name">{transaction.name}</span>
                  <small>{transaction.date}</small>
                </div>

                <div className="transaction-controls">
                  <select
                    value={transaction.type}
                    onChange={(event) => updateTransaction(transaction.id, 'type', event.target.value)}
                  >
                    <option value="income">Income</option>
                    <option value="expense">Expense</option>
                  </select>

                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={transaction.amount}
                    onChange={(event) => updateTransaction(transaction.id, 'amount', event.target.value)}
                  />

                  <button type="button" className="remove-button" onClick={() => removeTransaction(transaction.id)}>
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
