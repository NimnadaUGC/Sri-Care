import { useCallback, useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Search, ArrowRight, Eye, EyeOff, Info, Bell, Check, CheckCircle2, ChevronRight, CircleHelp, CreditCard, Globe2, LayoutDashboard, LoaderCircle, LogOut, Mail, Menu, MessageSquare, Music2, Phone, ReceiptText, RefreshCw, Settings2, ShieldCheck, Signal, Smartphone, Sparkles, Wifi, X } from 'lucide-react';
import { api, ApiError, date, money, timestamp, type Bill, type Customer, type Notice, type Payment, type Preferences, type Service } from './api';

const displayPhone = (value: string) => /^0\d{9}$/.test(value) ? `+94 ${value.slice(1, 3)} ${value.slice(3, 6)} ${value.slice(6)}` : value;

type Page = 'overview' | 'bills' | 'services' | 'notifications' | 'account' | 'help';
type Toast = { message: string; error?: boolean } | null;
const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'bills', label: 'My bills', icon: ReceiptText },
  { id: 'services', label: 'My services', icon: Signal },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'account', label: 'Account & security', icon: ShieldCheck },
  { id: 'help', label: 'Help & support', icon: CircleHelp },
] as const;

function Logo() { return <div className="logo"><span className="logo-mark"><Signal size={25} strokeWidth={3} /></span><span>Sri<span className="logo-light">Care</span><small>BY SRI TEL</small></span></div>; }
function Spinner() { return <LoaderCircle className="spin" size={18} aria-label="Loading" />; }
function Status({ value }: { value: string }) { return <span className={`status ${value}`}><span />{value === 'succeeded' ? 'Confirmed' : value === 'inactive' ? 'Not active' : value.charAt(0).toUpperCase() + value.slice(1)}</span>; }
function Empty({ title, children }: { title: string; children: ReactNode }) { return <div className="empty"><span className="empty-symbol"><Signal size={26} /></span><h3>{title}</h3><p>{children}</p></div>; }

function Modal({ title, children, onClose, busy = false }: { title: string; children: ReactNode; onClose: () => void; busy?: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => { const el = dialog.current!; el.showModal(); const previous = document.body.style.overflow; document.body.style.overflow = 'hidden'; return () => { el.close(); document.body.style.overflow = previous; }; }, []);
  return <dialog ref={dialog} aria-labelledby={id} onCancel={e => { e.preventDefault(); onClose(); }} onClick={e => { if (e.target === dialog.current) onClose(); }}>
    <div className="modal-heading"><h2 id={id}>{title}</h2><button className="icon-button" aria-label="Close dialog" disabled={busy} onClick={onClose}><X size={20} /></button></div>{children}<button className="secondary full modal-cancel" disabled={busy} onClick={onClose}>Close</button>
  </dialog>;
}

function Auth({ onLogin }: { onLogin: () => void }) {
  const [mode, setMode] = useState<'login' | 'register' | 'reset'>('login');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState(['', '', '', '', '', '']);
  const [confirm, setConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const otpRefs = useRef<(HTMLInputElement | null)[]>([]);
  const [challenge, setChallenge] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  useEffect(() => { if (challenge) otpRefs.current[0]?.focus(); }, [challenge]);
  const switchMode = (next: typeof mode) => { setMode(next); setChallenge(''); setCode(['', '', '', '', '', '']); setPassword(''); setConfirm(''); setShowPassword(false); setShowConfirm(false); setError(''); setMessage(''); };
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    try {
      if (challenge && code.some(digit => !digit)) throw new Error('Enter all six verification digits.');
      if (challenge && password !== confirm) throw new Error('The passwords do not match.');
      if (mode === 'login') { await api('/auth/login', 'POST', { phone, password }); onLogin(); }
      else if (!challenge) {
        const result = await api<{ challenge_id: string; message: string }>('/auth/challenges', 'POST', { phone, purpose: mode });
        setChallenge(result.challenge_id); setMessage(result.message);
      } else {
        await api('/auth/complete', 'POST', { challenge_id: challenge, code: code.join(''), password });
        const successMessage = mode === 'register' ? 'Your account is ready. Sign in to get started.' : 'Password reset. Sign in with your new password.'; switchMode('login'); setMessage(successMessage);
      }
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  return <div className="auth-layout">
    <aside className="auth-story"><Logo /><div className="auth-copy"><span className="eyebrow">A LITTLE MORE CONNECTED.</span><h1>Your connection.<br />Your control.</h1><p>Life moves fast. Manage your mobile services, take care of bills, and stay in the know. All in one place.</p><div className="signal-art" aria-hidden="true"><span /><span /><span /><span /><span /><div><Wifi size={40} /><strong>Made for your<br />everyday.</strong></div></div></div><p className="auth-foot">Sri Tel · Connecting Sri Lanka</p></aside>
    <main className="auth-main" id="main-content" tabIndex={-1}><div className="auth-mobile-logo"><Logo /></div><div className="auth-box"><span className="label-pill"><ShieldCheck size={15} /> Your secure self-care space</span><h1>{mode === 'login' ? 'Welcome back.' : mode === 'register' ? 'Make yourself at home.' : 'Let’s get you back in.'}</h1><p className="muted">{mode === 'login' ? 'Sign in to your Sri-Care account.' : 'We’ll verify you using the email already registered with Sri Tel.'}</p>
      {error && <div className="alert error" role="alert">{error}</div>}{message && <div className="alert info" role="status">{message}</div>}
      {mode !== 'login' && <div className="auth-progress" aria-label={challenge ? 'Step 2 of 2: Verify your account' : 'Step 1 of 2: Your mobile number'}><span className={!challenge ? 'current' : 'done'}><b>1</b> Your number</span><i /><span className={challenge ? 'current' : ''}><b>2</b> Verify & secure</span></div>}
      <form onSubmit={submit}>
        <label>Mobile number<div className="phone-input"><span className="country-prefix" aria-label="Country code Sri Lanka plus 94"><span aria-hidden="true">🇱🇰</span><span>+94</span></span><input type="tel" autoComplete="tel-national" placeholder="77 123 4567" pattern="7[0-9]{8}" title="Enter a 9-digit Sri Lankan mobile number" required value={phone.startsWith('0') ? phone.slice(1) : phone} disabled={!!challenge} onChange={e => { const digits = e.target.value.replace(/\D/g, '').replace(/^94/, '').replace(/^0/, '').slice(0, 9); setPhone(digits ? '0' + digits : ''); }} /></div><small>Enter your Sri Lankan mobile number without the leading zero.</small></label>
        {challenge && <div className="otp-label">Verification code<div className="otp-group" role="group" aria-label="Six-digit verification code">{code.map((digit, i) => <input key={i} ref={el => { otpRefs.current[i] = el; }} aria-label={`Verification digit ${i + 1}`} inputMode="numeric" autoComplete={i === 0 ? 'one-time-code' : 'off'} value={digit} onChange={e => { const digits = e.target.value.replace(/\D/g, ''); const next = [...code]; if (digits.length > 1) { digits.slice(0, 6 - i).split('').forEach ( (d, j) => { next[i + j] = d; }); } else next[i] = digits; setCode(next); if (digits) otpRefs.current[Math.min(i + digits.length, 5)]?.focus(); }} onKeyDown={e => { if (e.key === 'Backspace' && !code[i] && i > 0) otpRefs.current[i - 1]?.focus(); if (e.key === 'ArrowLeft' && i > 0) otpRefs.current[i - 1]?.focus(); if (e.key === 'ArrowRight' && i < 5) otpRefs.current[i + 1]?.focus(); }} onPaste={e => { e.preventDefault(); const digits = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6 - i); const next = [...code]; digits.split('').forEach((d, j) => { next[i + j] = d; }); setCode(next); otpRefs.current[Math.min(i + digits.length, 5)]?.focus(); }} />)}</div><small>Sent to your existing registered email. Valid for 10 minutes.</small></div>}
        {(mode === 'login' || challenge) && <label>{mode === 'login' ? 'Password' : 'Choose a new password'}<div className="password-input"><input type={showPassword ? 'text' : 'password'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength={mode === 'login' ? 1 : 10} maxLength={128} placeholder={mode === 'login' ? 'Enter your password' : 'At least 10 characters'} required value={password} onChange={e => setPassword(e.target.value)} /><button type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={19} /> : <Eye size={19} />}</button></div></label>}
        {challenge && <label>Confirm new password<div className="password-input"><input type={showConfirm ? 'text' : 'password'} autoComplete="new-password" minLength={10} maxLength={128} required value={confirm} onChange={e => setConfirm(e.target.value)} placeholder="Confirm your password" /><button type="button" aria-label={showConfirm ? 'Hide confirmation password' : 'Show confirmation password'} aria-pressed={showConfirm} onClick={() => setShowConfirm(!showConfirm)}>{showConfirm ? <EyeOff size={19} /> : <Eye size={19} />}</button></div></label>}
        {mode === 'login' && <button type="button" className="text-button forgot" onClick={() => switchMode('reset')}>Forgot password?</button>}
        <button className="primary full" disabled={busy}>{busy && <Spinner />}{mode === 'login' ? 'Sign in' : challenge ? (mode === 'register' ? 'Verify & create account' : 'Verify & reset password') : 'Send verification code'}</button>
      </form>
      {mode === 'login' ? <p className="auth-switch">New to Sri-Care? <button className="text-button" onClick={() => switchMode('register')}>Create an account</button></p> : <p className="auth-switch"><button className="text-button" onClick={() => switchMode(challenge ? mode : 'login')}>{challenge ? 'Change number or request a new code' : 'Back to sign in'}</button>{challenge && <> · <button className="text-button" onClick={() => switchMode('login')}>Back to sign in</button></>}</p>}
      <details className="demo-note"><summary><span className="demo-info-icon"><Info size={17} /></span><span><strong>University prototype</strong><small>About this project & demo access</small></span><ChevronRight className="demo-chevron" size={17} /></summary><div className="demo-details"><span className="demo-kicker">A UNIVERSITY OF RUHUNA PROJECT</span><img src="/assets/ruhuna_label.png" alt="University of Ruhuna" /><strong>University of Ruhuna</strong><p>CSC 4222 — Service Oriented Computing<br />Assignment 04 · Sri-Care</p><p><b>Team members</b><br />A.P.N.K. Abeysekara · SC/2021/12375<br />A.S. Jayaranga · SC/2021/12359</p><p>Explore with<br /><b>(+94) 77 123 4567</b> <span className="demo-separator">|</span> <b>SriCare!2026</b></p><p>For registration, use<br /><b>(+94) 77 765 4321</b> and check the <a href="http://localhost:18025" target="_blank" rel="noreferrer">Local Demo Inbox (Mailpit)</a>.</p></div></details>
    </div><p className="auth-legal">Your account. Your services. A simpler way to stay connected.</p></main>
  </div>;
}

function PaymentDialog({ bill, pending, onClose, onSubmit }: { bill: Bill; pending?: Payment; onClose: () => void; onSubmit: (p: Payment) => void }) {
  const [scenario, setScenario] = useState('success');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const key = useRef(crypto.randomUUID());
  const submit = async () => {
    setBusy(true); setError('');
    try { const payment = await api<Payment>('/payments', 'POST', { bill_id: bill.id, idempotency_key: key.current, scenario }); onSubmit(payment); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  };
  return <Modal busy={busy} title={bill.status === 'paid' ? 'Bill details' : 'Pay your bill'} onClose={() => { if (!busy) onClose(); }}>
    <div className="bill-total"><span>{bill.id}</span><strong>{money(bill.amount_cents)}</strong><Status value={bill.status} /></div>
    <dl className="details"><div><dt>Billing period</dt><dd>{bill.period}</dd></div><div><dt>Due date</dt><dd>{date(bill.due_date)}</dd></div>{bill.payment_id && <div><dt>Payment reference</dt><dd className="mono">{bill.payment_id}</dd></div>}</dl>
    {bill.status !== 'paid' && !pending && <><div className="demo-card"><CreditCard /><span>SRI-CARE DEMO CHECKOUT</span><strong>•••• &nbsp; •••• &nbsp; •••• &nbsp; 4242</strong><small>SIMULATED CARD · NO REAL CHARGE</small></div><p className="muted small">This checkout uses a mock payment provider. No card information or real money is involved.</p>
      <details className="simulation-options"><summary><Settings2 size={15} />Demo payment options</summary><label>Payment simulation<select disabled={busy} value={scenario} onChange={e => { setScenario(e.target.value); key.current = crypto.randomUUID(); }}><option value="success">Successful payment</option><option value="declined">Card declined</option><option value="retry">Lost gateway response, then recovery</option></select></label></details>
      {error && <div className="alert error" role="alert">{error}</div>}<button className="primary full" onClick={submit} disabled={busy}>{busy ? <Spinner /> : <ShieldCheck size={18} />}Confirm payment · {money(bill.amount_cents)}</button></>}
    {pending && bill.status !== 'paid' && <div className="alert info"><Spinner />{pending.status === 'succeeded' ? 'Payment confirmed. Billing is updating your balance.' : pending.message}</div>}
    {bill.status === 'paid' && <div className="alert success"><CheckCircle2 size={20} />This bill has been settled.</div>}
  </Modal>;
}

function ServiceDialog({ service, onClose, onDone }: { service: Service; onClose: () => void; onDone: () => void }) {
  const target = service.status === 'active' ? 'inactive' : 'active';
  const [scenario, setScenario] = useState('success');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async () => {
    setBusy(true); setError('');
    try { await api('/services/' + service.code, 'PUT', { target, scenario }); onDone(); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  };
  return <Modal busy={busy} title={`${target === 'active' ? 'Activate' : 'Deactivate'} ${service.name}`} onClose={() => { if (!busy) onClose(); }}>
    <div className="dialog-service"><span className="service-icon"><ServiceIcon code={service.code} /></span><p>{service.description}</p></div><dl className="details"><div><dt>Package</dt><dd>{service.allowance}</dd></div><div><dt>{target === 'active' ? 'Activation charge' : 'Deactivation charge'}</dt><dd>{target === 'active' && service.price_cents ? money(service.price_cents) : 'No charge'}</dd></div></dl>
    <p className="muted small">{target === 'active' ? 'Paid packages create a separate bill after activation. Usage charges may apply. This prototype does not automatically renew packages.' : 'Deactivation stops the service. Existing bills remain payable; there is no automatic refund.'}</p>
    <details className="simulation-options"><summary><Settings2 size={15} />Demo network options</summary><label>Network simulation<select disabled={busy} value={scenario} onChange={e => setScenario(e.target.value)}><option value="success">Successful provisioning</option><option value="rejected">Network rejects the request</option><option value="retry">Lost response, then recovery</option></select></label></details>
    {error && <div className="alert error" role="alert">{error}</div>}<button className="primary full" onClick={submit} disabled={busy}>{busy && <Spinner />}Confirm {target === 'active' ? 'activation' : 'deactivation'}</button>
  </Modal>;
}

function BillTable({ bills, payments, onPay }: { bills: Bill[]; payments: Payment[]; onPay: (b: Bill) => void }) {
  if (!bills.length) return <Empty title="No bills in this view">Try another filter to see your other bills.</Empty>;
  return <div className="table-wrap"><table><thead><tr><th>Bill & period</th><th>Due date</th><th>Amount</th><th>Status</th><th><span className="sr-only">Action</span></th></tr></thead><tbody>{bills.map(b => {
    const pending = payments.find(p => p.bill_id === b.id && p.status !== 'failed');
    return <tr key={b.id}><td data-label="Bill & period"><strong title={b.id}>{b.id.length > 24 ? b.id.slice(0, 20) + '…' : b.id}</strong><small>{b.period}</small></td><td data-label="Due date">{date(b.due_date)}</td><td data-label="Amount" className="amount">{money(b.amount_cents)}</td><td data-label="Status"><Status value={b.status} /></td><td className="bill-action"><button className={b.status === 'paid' ? 'text-button' : 'secondary compact'} onClick={() => onPay(b)}>{b.status === 'paid' ? 'View details' : pending ? 'View payment' : 'Pay bill'}</button></td></tr>;
  })}</tbody></table></div>;
}

function ServiceIcon({ code }: { code: string }) { const Icon = code === 'roaming' ? Globe2 : code === 'ring-tone' ? Music2 : code.startsWith('voice') ? Phone : Wifi; return <Icon size={23} />; }

function SecurityPasswordField({ label, value, onChange, autoComplete, minLength }: { label: string; value: string; onChange: (value: string) => void; autoComplete: string; minLength?: number }) {
  const [visible, setVisible] = useState(false);
  const id = useId();
  return <div className="security-field"><label htmlFor={id}>{label}</label><div className="password-input"><input id={id} type={visible ? 'text' : 'password'} autoComplete={autoComplete} minLength={minLength} maxLength={128} required value={value} onChange={e => onChange(e.target.value)} placeholder={label} /><button type="button" aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`} aria-pressed={visible} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={19} /> : <Eye size={19} />}</button></div></div>;
}

function AccountPage({ customer, notify, onLogout }: { customer: Customer; notify: (s: string, error?: boolean) => void; onLogout: () => void }) {
  const [current, setCurrent] = useState(''); const [next, setNext] = useState(''); const [confirm, setConfirm] = useState(''); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (next !== confirm) { notify('The new passwords do not match.', true); return; }
    setBusy(true);
    try { await api('/auth/password', 'POST', { current_password: current, new_password: next }); onLogout(); notify('Password changed. Sign in again.'); }
    catch (error) { notify((error as Error).message, true); }
    finally { setBusy(false); }
  };
  return <div className="two-columns"><section className="panel"><div className="panel-heading"><h2>Your account</h2><ShieldCheck size={20} /></div><div className="profile"><span className="profile-caption">YOUR PERSONAL CONNECTION</span><div className="avatar large">{customer.name.split(' ').map(n => n[0]).slice(0, 2).join('')}</div><h3>{customer.name}</h3><p className="muted">{customer.account_number}</p></div><dl className="details"><div><dt>Mobile number</dt><dd>{displayPhone(customer.phone)}</dd></div><div><dt>Registered email</dt><dd>{customer.email}</dd></div><div><dt>Connection</dt><dd>Sri Tel · Postpaid</dd></div></dl><p className="muted small">Your registered contact details are used to verify your identity during registration and account recovery.</p></section>
    <section className="panel security-panel"><div className="panel-heading"><h2>Change password</h2><Settings2 size={20} /></div><p className="muted">Use a unique password with at least 10 characters.</p><form onSubmit={submit}><SecurityPasswordField label="Current password" autoComplete="current-password" value={current} onChange={setCurrent} /><SecurityPasswordField label="New password" autoComplete="new-password" minLength={10} value={next} onChange={setNext} /><SecurityPasswordField label="Confirm new password" autoComplete="new-password" minLength={10} value={confirm} onChange={setConfirm} /><button className="primary" disabled={busy}>{busy ? <Spinner /> : <ShieldCheck size={17} />}Update password</button><p className="muted small">Changing your password signs you out on all devices.</p></form></section></div>;
}

function NotificationsPage({ notices, notify, refresh }: { notices: Notice[]; notify: (s: string, error?: boolean) => void; refresh: () => void }) {
  const [visibleCount, setVisibleCount] = useState(8);
  const [savedPrefs, setSavedPrefs] = useState<Preferences | null>(null);
  const [prefs, setPrefs] = useState<Preferences | null>(null); const [busy, setBusy] = useState(false); const [unread, setUnread] = useState(false);
  useEffect(() => { api<Preferences>('/notifications/preferences').then(value => { setPrefs(value); setSavedPrefs(value); }).catch(e => notify(e.message, true)); }, []);
  const save = async () => { setBusy(true); try { await api('/notifications/preferences', 'PUT', prefs); setSavedPrefs(prefs); notify('Notification preferences saved.'); } catch (e) { notify((e as Error).message, true); } finally { setBusy(false); } };
  const mark = async (id: string) => { try { await api(`/notifications/${id}/read`, 'PATCH'); refresh(); } catch (e) { notify((e as Error).message, true); } };
  const visible = notices.filter(n => !unread || !n.read);
  return <div className="notification-layout"><section className="panel"><div className="panel-heading"><div><h2>Your updates</h2><p>{notices.filter(n => !n.read).length} unread · {notices.length} recent updates</p></div><button className="text-button" aria-pressed={unread} onClick={() => { setUnread(!unread); setVisibleCount(8); }}>{unread ? 'Show all' : 'Unread only'}</button></div>{visible.length ? <div className="notice-list">{visible.slice(0, visibleCount).map(n => <article className={`notice ${n.read ? '' : 'unread'}`} key={n.id}><span className="notice-icon"><Bell size={19} /></span><div><div className="notice-title"><h3>{n.title}</h3><time>{timestamp(n.created_at)}</time></div><p>{n.body}</p><div className="delivery-list">{n.deliveries.map(d => <span key={d.channel} title={`${d.attempts} delivery attempts`}>{d.channel}: {d.status}</span>)}</div>{!n.read && <button className="text-button" onClick={() => mark(n.id)}>Mark as read</button>}</div></article>)}{visible.length > visibleCount && <div className="feed-more"><p>Showing {Math.min(visibleCount, visible.length)} of {visible.length} updates</p><button className="secondary" onClick={() => setVisibleCount(count => count + 8)}>Show more updates</button></div>}</div> : <Empty title={unread ? "No unread updates" : "You’re all caught up"}>{unread ? "You’ve read all your updates." : "Your account updates and reminders will appear here."}</Empty>}</section>
    <aside className="panel preferences"><h2>Keep me in the loop</h2><p className="muted">Choose how you’d like to receive future account alerts.</p>{prefs ? <>{(['email', 'sms', 'push'] as const).map(channel => <label className="toggle-row" key={channel}><span>{channel === 'email' ? <Mail size={19} /> : channel === 'sms' ? <MessageSquare size={19} /> : <Smartphone size={19} />}<span><strong>{channel === 'email' ? 'Email' : channel === 'sms' ? 'SMS alerts' : 'Push notifications'}</strong><small>{channel === 'email' ? 'Delivered to the local demo inbox' : 'Simulated in this prototype'}</small></span></span><input type="checkbox" role="switch" checked={prefs[channel]} onChange={e => setPrefs({ ...prefs, [channel]: e.target.checked })} /></label>)}<button className="primary full" disabled={busy || JSON.stringify(prefs) === JSON.stringify(savedPrefs)} onClick={save}>{busy && <Spinner />}{JSON.stringify(prefs) === JSON.stringify(savedPrefs) ? 'Preferences saved' : 'Save preferences'}</button></> : <Spinner />}<p className="muted small">Updates always remain available in your portal inbox. Changes apply to new alerts.</p></aside></div>;
}

export default function App() {
  const [customer, setCustomer] = useState<Customer | null>(null); const [booting, setBooting] = useState(true);
  const [page, setPage] = useState<Page>('overview'); const [menu, setMenu] = useState(false);
  const [bills, setBills] = useState<Bill[]>([]); const [services, setServices] = useState<Service[]>([]); const [payments, setPayments] = useState<Payment[]>([]); const [notices, setNotices] = useState<Notice[]>([]);
  const [loading, setLoading] = useState(true); const [errors, setErrors] = useState<string[]>([]); const [toast, setToast] = useState<Toast>(null);
  const [selectedBill, setSelectedBill] = useState<Bill | null>(null); const [selectedService, setSelectedService] = useState<Service | null>(null);
  const [serviceSearch, setServiceSearch] = useState('');
  const [billFilter, setBillFilter] = useState('all'); const [serviceFilter, setServiceFilter] = useState('All');
  const activeCustomer = useRef<string | null>(null);
  activeCustomer.current = customer?.id || null;
  const refreshing = useRef(false);
  const notify = useCallback((message: string, error = false) => setToast({ message, error }), []);
  useEffect(() => { if (toast) { const timer = setTimeout(() => setToast(null), 6500); return () => clearTimeout(timer); } }, [toast]);
  const loadCustomer = useCallback(async () => {
    try { setCustomer(await api<Customer>('/auth/me')); }
    catch (e) { setCustomer(null); if (!(e instanceof ApiError && e.status === 401)) notify((e as Error).message, true); }
    finally { setBooting(false); }
  }, [notify]);
  useEffect(() => { void loadCustomer(); }, [loadCustomer]);
  const refresh = useCallback(async () => {
    if (refreshing.current) return;
    refreshing.current = true;
    const accountAtStart = activeCustomer.current;
    const results = await Promise.allSettled([api<Bill[]>('/bills'), api<Service[]>('/services'), api<Payment[]>('/payments'), api<Notice[]>('/notifications')]);
    if (activeCustomer.current !== accountAtStart) { refreshing.current = false; return; }
    const labels = ['Bills', 'Services', 'Payments', 'Notifications'];
    const setters = [setBills, setServices, setPayments, setNotices] as ((value: any) => void)[];
    const failed: string[] = [];
    results.forEach((result, i) => { if (result.status === 'fulfilled') setters[i](result.value); else if (result.reason instanceof ApiError && result.reason.status === 401) setCustomer(null); else failed.push(`${labels[i]} could not be refreshed.`); });
    setErrors(failed); setLoading(false); refreshing.current = false;
  }, []);
  useEffect(() => {
    if (!customer) { setBills([]); setPayments([]); setServices([]); setNotices([]); setLoading(true); return; }
    void refresh(); const timer = setInterval(() => { if (!document.hidden) void refresh(); }, 4000); return () => clearInterval(timer);
  }, [customer, refresh]);
  useEffect(() => { const read = () => { const target = location.hash.slice(1); setPage(navigation.some(n => n.id === target) ? target as Page : 'overview'); }; read(); window.addEventListener('hashchange', read); return () => window.removeEventListener('hashchange', read); }, []);
  const navigate = (next: Page) => { location.hash = next; setPage(next); setMenu(false); };
  const logout = async () => { try { await api('/auth/logout', 'POST'); setCustomer(null); setSelectedBill(null); setSelectedService(null); } catch (e) { notify((e as Error).message, true); } };
  const total = bills.filter(b => b.status !== 'paid').reduce((sum, b) => sum + b.amount_cents, 0);
  const outstanding = bills.filter(b => b.status !== 'paid');
  const unread = notices.filter(n => !n.read).length;
  const active = services.filter(s => s.status === 'active');
  const currentBill = selectedBill && (bills.find(b => b.id === selectedBill.id) || selectedBill);
  const currentPayment = currentBill ? payments.find(p => p.bill_id === currentBill.id && p.status !== 'failed') : undefined;
  useEffect(() => { window.scrollTo(0, 0); setMenu(false); }, [page]);
  useEffect(() => { if (!menu) return; const close = (e: KeyboardEvent) => { if (e.key === 'Escape') setMenu(false); }; window.addEventListener('keydown', close); return () => window.removeEventListener('keydown', close); }, [menu]);
  if (booting) return <div className="splash"><Logo /><Spinner /><p>Getting your account ready…</p></div>;
  return <><a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>{!customer ? <Auth onLogin={loadCustomer} /> : <div className="app-shell">
    {menu && <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setMenu(false)} />}<aside className={`sidebar ${menu ? 'open' : ''}`}><Logo /><p className="nav-label">YOUR SELF-CARE SPACE</p><nav aria-label="Main navigation">{navigation.map(item => <a href={'#' + item.id} onClick={() => { setPage(item.id); setMenu(false); }} key={item.id} className={page === item.id ? 'active' : ''} aria-current={page === item.id ? 'page' : undefined}><item.icon size={20} />{item.label}{item.id === 'notifications' && unread > 0 && <span className="nav-count">{unread}</span>}</a>)}</nav><div className="sidebar-bottom"><div className="connection-card"><span className="tiny-signal"><Signal size={18} /></span><strong>Your Sri Tel connection</strong><p>{displayPhone(customer.phone)}</p><small>{customer.account_number} · Postpaid</small></div><button className="logout" onClick={logout}><LogOut size={18} />Sign out</button><p className="prototype-tag">Sri-Care · University prototype</p></div></aside>
    <div className="main-shell"><header className="topbar"><div><button className="icon-button mobile-menu" aria-label="Toggle navigation" aria-expanded={menu} onClick={() => setMenu(!menu)}><Menu /></button><span className="breadcrumb">My Sri-Care <ChevronRight size={15} /><strong>{navigation.find(n => n.id === page)?.label}</strong></span></div><div className="topbar-actions"><button className="icon-button" aria-label="Refresh account" onClick={() => { void refresh(); notify('Refreshing your account.'); }}><RefreshCw size={18} /></button><button className="icon-button bell" aria-label={`Notifications, ${unread} unread`} onClick={() => navigate('notifications')}><Bell size={21} />{unread > 0 && <span />}</button><span className="topbar-divider" /><button className="profile-button" onClick={() => navigate('account')}><span className="avatar">{customer.name.split(' ').map(n => n[0]).slice(0, 2).join('')}</span><span><strong>{customer.name}</strong><small>Personal account</small></span></button></div></header>
      <main className="content" id="main-content" tabIndex={-1}><div className="page-heading"><div><span className="eyebrow">{page === 'overview' ? 'YOUR EVERYDAY, SIMPLIFIED' : 'YOUR SRI TEL ACCOUNT'}</span><h1>{page === 'overview' ? `Hello, ${customer.name.split(' ')[0]}.` : navigation.find(n => n.id === page)?.label}</h1><p>{({ overview: 'A little less admin. A lot more connected.', bills: 'Your bills and payments, all in one place.', services: 'Make your connection work for you.', notifications: 'Stay up to date with your connection.', account: 'Your details and a little peace of mind.', help: 'A little guidance when you need it.' })[page]}</p></div><span className="connection-pill"><Signal size={16} />{displayPhone(customer.phone)}</span></div>
      {errors.length > 0 && <div className="alert error" role="alert">{errors.join(' ')} Previously loaded information may be out of date. <button className="text-button" onClick={() => void refresh()}>Try again</button></div>}
      {loading && !errors.length && page !== 'account' && page !== 'help' ? <div className="loading-panel"><Spinner /><p>Loading your account…</p></div> : <>
      {page === 'overview' && <><div className="overview-grid"><section className="balance-card"><span className="eyebrow">YOUR ACCOUNT AT A GLANCE</span><p>Total outstanding</p><h2>{money(total)}</h2><div className="balance-meta"><span>{outstanding.length} unpaid {outstanding.length === 1 ? 'bill' : 'bills'}</span>{outstanding.some(b => b.status === 'overdue') && <span className="overdue-label">Includes an overdue balance</span>}</div><button className="white-button" disabled={!outstanding.length || errors.some(e => e.startsWith('Bills'))} onClick={() => setSelectedBill(outstanding.find(b => b.status === 'overdue') || outstanding[0])}><CreditCard size={18} />{outstanding.length ? 'Make a payment' : 'All bills paid'}</button><Signal className="balance-art" size={190} strokeWidth={1.1} /></section><section className="connected-card"><img className="connection-illustration" src="/assets/connection-orbit.svg" alt="" /><span className="round-icon"><Wifi size={25} /></span><h2>More possibilities.<br />One connection.</h2><p>Find the right data, voice and travel services for your everyday.</p><button className="text-button" onClick={() => navigate('services')}>Explore your services <ArrowRight size={17} /></button></section></div>
        <div className="quick-actions" aria-label="Quick actions"><span>QUICK ACCESS</span><button onClick={() => navigate('bills')}><ReceiptText size={17} />View bills<ArrowRight size={15} /></button><button onClick={() => navigate('services')}><Signal size={17} />Find a package<ArrowRight size={15} /></button><button onClick={() => navigate('help')}><CircleHelp size={17} />Get help<ArrowRight size={15} /></button></div><div className="stat-grid"><button className="stat-card" onClick={() => navigate('services')}><span className="stat-icon purple"><Signal /></span><div><span>Active services</span><strong>{active.length.toString().padStart(2, '0')}</strong></div><ChevronRight className="stat-arrow" size={18} /></button><button className="stat-card" onClick={() => navigate('bills')}><span className="stat-icon coral"><ReceiptText /></span><div><span>Unpaid bills</span><strong>{outstanding.length.toString().padStart(2, '0')}</strong></div><ChevronRight className="stat-arrow" size={18} /></button><button className="stat-card" onClick={() => navigate('notifications')}><span className="stat-icon green"><Bell /></span><div><span>Unread updates</span><strong>{unread.toString().padStart(2, '0')}</strong></div><ChevronRight className="stat-arrow" size={18} /></button></div>
        <section className="panel bill-panel"><div className="panel-heading"><div><h2>Recent bills</h2><p>Keep your connection going.</p></div><button className="text-button" onClick={() => navigate('bills')}>View all bills <ChevronRight size={16} /></button></div><BillTable bills={bills.slice(0, 3)} payments={payments} onPay={setSelectedBill} /></section>
        <div className="two-columns"><section className="panel"><div className="panel-heading"><h2>Your active services</h2><Signal size={20} /></div>{active.length ? active.map(s => <div className="mini-service" key={s.code}><span className="service-icon"><ServiceIcon code={s.code} /></span><div><strong>{s.name}</strong><p>{s.allowance}</p></div><Status value="active" /></div>) : <Empty title="Make it your own">Explore our services and activate a package that suits you.</Empty>}<button className="secondary full" onClick={() => navigate('services')}>Manage services</button></section><section className="panel"><div className="panel-heading"><h2>Latest updates</h2><button className="text-button" onClick={() => navigate('notifications')}>View all</button></div>{notices.length ? notices.slice(0, 3).map(n => <div className="mini-notice" key={n.id}><span className="notice-icon"><Bell size={17} /></span><div><strong>{n.title}</strong><p>{n.body}</p><small>{timestamp(n.created_at)}</small></div></div>) : <Empty title="No new updates">We’ll keep you informed about your account here.</Empty>}</section></div>
      </>}
      {page === 'bills' && <><div className="bill-summary"><div><span>Total outstanding</span><strong>{money(total)}</strong></div><p>Payments update automatically after confirmation.<br />A pending payment does not mean your bill is settled yet.</p></div><section className="panel bill-panel"><div className="panel-heading"><h2>Your bills</h2><div className="tabs" aria-label="Filter bills">{['all', 'unpaid', 'paid'].map(f => <button key={f} className={billFilter === f ? 'selected' : ''} aria-pressed={billFilter === f} onClick={() => setBillFilter(f)}>{f.charAt(0).toUpperCase() + f.slice(1)}</button>)}</div></div><BillTable bills={bills.filter(b => billFilter === 'all' || (billFilter === 'paid' ? b.status === 'paid' : b.status !== 'paid'))} payments={payments} onPay={setSelectedBill} /></section><section className="panel"><div className="panel-heading"><h2>Payment history</h2><CreditCard size={20} /></div>{payments.length ? <div className="payment-list">{payments.map(p => <div className="payment-row" key={p.id}><span className="service-icon"><CreditCard size={20} /></span><div><strong>{p.bill_id}</strong><p>{p.status === 'succeeded' && bills.some(b => b.id === p.bill_id && b.status === 'paid') ? 'Payment confirmed. Bill settled.' : p.message}</p><small>{timestamp(p.created_at)}{p.gateway_reference ? ` · ${p.gateway_reference}` : ''}</small></div><div className="payment-amount"><strong>{money(p.amount_cents)}</strong><Status value={p.status} /></div></div>)}</div> : <Empty title="No payments yet">Your payment confirmations will appear here.</Empty>}</section></>}
      {page === 'services' && <><div className="section-toolbar"><div className="tabs" aria-label="Filter services">{['All', 'Data', 'Voice', 'VAS'].map(f => <button key={f} className={serviceFilter === f ? 'selected' : ''} aria-pressed={serviceFilter === f} onClick={() => setServiceFilter(f)}>{f === 'All' ? 'All services' : f === 'VAS' ? 'Extras' : f}</button>)}</div><span className="muted small">{active.length} active services</span></div><label className="service-search"><Search size={18} /><input type="search" aria-label="Search services" placeholder="Find data, voice or roaming…" value={serviceSearch} onChange={e => setServiceSearch(e.target.value)} /></label><div className="service-grid">{services.filter(s => (serviceFilter === 'All' || s.category === serviceFilter) && `${s.name} ${s.description} ${s.allowance}`.toLowerCase().includes(serviceSearch.trim().toLowerCase())).map(s => <article className={`service-card category-${s.category.toLowerCase()} ${s.status === 'active' ? 'enabled' : ''}`} key={s.code}><div className="service-card-top"><span className="service-icon"><ServiceIcon code={s.code} /></span><Status value={s.status} /></div><span className="eyebrow">{s.category === 'VAS' ? 'Extras' : s.category}</span><h2>{s.name}</h2><p>{s.description}</p><div className="allowance">{s.allowance}</div><div className="service-price"><strong>{s.price_cents ? money(s.price_cents) : 'Free to activate'}</strong>{s.price_cents > 0 && <span>per activation</span>}</div>{s.message && <p className="service-message" role="status">{s.message}</p>}<button className={s.status === 'active' ? 'secondary full' : 'primary full'} disabled={s.status === 'pending' || errors.some(e => e.startsWith('Services'))} onClick={() => setSelectedService(s)}>{s.status === 'pending' ? <><Spinner />Processing request</> : s.status === 'active' ? 'Deactivate service' : 'Activate service'}</button></article>)}</div>{!services.some(s => (serviceFilter === 'All' || s.category === serviceFilter) && `${s.name} ${s.description} ${s.allowance}`.toLowerCase().includes(serviceSearch.trim().toLowerCase())) && <section className="panel"><Empty title="No matching services">Try another search or choose a different category.</Empty><button className="text-button" onClick={() => { setServiceSearch(''); setServiceFilter('All'); }}>Clear filters</button></section>}<div className="inline-note"><CircleHelp size={19} /><p>Service changes take effect after network confirmation. Paid activations create a new bill. Data usage, automatic renewals and package expiry are outside this prototype.</p></div></>}
      {page === 'notifications' && <NotificationsPage notices={notices} notify={notify} refresh={refresh} />}
      {page === 'account' && <AccountPage customer={customer} notify={notify} onLogout={() => setCustomer(null)} />}
      {page === 'help' && <div className="two-columns"><section className="panel faq"><div className="panel-heading"><div><h2>A few helpful answers</h2><p>Quick guidance for common questions.</p></div><CircleHelp size={20} /></div>{[
        ['My payment is pending. Should I pay again?', 'Please wait for confirmation. We automatically retry checking the payment result. Your payment history and bill status will update here.'],
        ['Why is my service change still processing?', 'Your request is waiting for the telecom network to confirm the change. The portal updates automatically when confirmation arrives.'],
        ['Where do my email alerts go?', 'For this demonstration, email is delivered to the local demo inbox on port 18025. SMS and push deliveries are simulated and labelled in Notifications.'],
        ['Can I recover my account without calling support?', 'Yes. Select “Forgot password?” on the sign-in page. A time-limited code is sent to the email already registered with Sri Tel.'],
      ].map(([q, a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}</section><section className="panel support-panel"><span className="round-icon"><MessageSquare size={28} /></span><span className="support-label">HERE TO HELP</span><h2>Customer care</h2><p>Live agent chat is planned for Sri-Care. This university prototype includes its architecture proposal; live chat is not enabled.</p><a className="secondary" href="http://localhost:18025" target="_blank" rel="noreferrer"><Mail size={18} />Open demo email inbox</a><div className="inline-note"><ShieldCheck size={19} /><p>All bills, customers, payments and network changes in this prototype are demonstrations.</p></div></section></div>}
      </>}
      <footer><span>© {new Date().getFullYear()} Sri Tel · Sri-Care</span><span>Your connection, your control.</span></footer></main></div>
    {currentBill && <PaymentDialog key={currentBill.id} bill={currentBill} pending={currentPayment} onClose={() => setSelectedBill(null)} onSubmit={() => { setSelectedBill(null); navigate('bills'); notify('Payment submitted. Track confirmation in your payment history.'); void refresh(); }} />}
    {selectedService && <ServiceDialog service={selectedService} onClose={() => setSelectedService(null)} onDone={() => { setSelectedService(null); notify('Service change requested. Waiting for network confirmation.'); void refresh(); }} />}
  </div>}{toast && <div className={`toast ${toast.error ? 'error' : ''}`} role={toast.error ? 'alert' : 'status'}>{toast.error ? <CircleHelp size={20} /> : <Check size={20} />}<span>{toast.message}</span><button className="icon-button" aria-label="Dismiss message" onClick={() => setToast(null)}><X size={17} /></button></div>}</>;
}
