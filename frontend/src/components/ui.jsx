import { useEffect, useId, useRef } from 'react';
import { AlertCircle, ArrowRight, Check, LoaderCircle, PackageOpen, Star, X } from 'lucide-react';
import { statusNames } from '../lib/helpers';

export function Button({ children, className = '', variant = 'primary', busy, disabled, type = 'button', icon: Icon, ...props }) {
  return <button type={type} className={`button ${variant} ${className}`} disabled={busy || disabled} {...props}>
    {busy ? <LoaderCircle size={17} className="spin" /> : Icon ? <Icon size={17} /> : null}{children}
  </button>;
}
export function IconButton({ icon: Icon, label, className = '', ...props }) {
  return <button type="button" className={`icon-button ${className}`} aria-label={label} title={label} {...props}><Icon size={20} /></button>;
}
export function Field({ label, hint, children, ...props }) {
  const id = useId();
  return <div className="field"><label htmlFor={id}>{label}</label>
    {children ? <div className="field-control">{typeof children === 'function' ? children(id) : children}</div>
      : <input id={id} {...props} />}
    {hint && <small>{hint}</small>}
  </div>;
}
export function SelectField({ label, options, placeholder = 'Выберите из списка', ...props }) {
  return <Field label={label}>{id => <select id={id} {...props}>
    <option value="">{placeholder}</option>
    {options.map(option => <option key={option.value} value={option.value} disabled={option.disabled}>{option.label}</option>)}
  </select>}</Field>;
}
export function Modal({ title, subtitle, children, onClose, wide = false }) {
  const panel = useRef();
  const titleId = useId();
  useEffect(() => {
    const previous = document.activeElement;
    const before = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const timer = setTimeout(() => (panel.current?.querySelector('input,select,textarea') || panel.current?.querySelector('button'))?.focus(), 30);
    const keyboard = event => {
      if (event.key === 'Escape') onClose();
      if (event.key === 'Tab') {
        const elements = [...panel.current.querySelectorAll('button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),a[href]')];
        const first = elements[0], last = elements.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    document.addEventListener('keydown', keyboard);
    return () => { clearTimeout(timer); document.body.style.overflow = before; document.removeEventListener('keydown', keyboard); previous?.focus?.(); };
  }, []);
  return <div className="modal-overlay" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <section ref={panel} className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-labelledby={titleId}>
      <div className="modal-heading"><div><h2 id={titleId}>{title}</h2>{subtitle && <p>{subtitle}</p>}</div><IconButton icon={X} label="Закрыть окно" onClick={onClose} /></div>
      {children}
    </section>
  </div>;
}
export function Empty({ icon: Icon = PackageOpen, title = 'Пока ничего нет', text, action, compact = false }) {
  return <div className={`empty-state ${compact ? 'compact' : ''}`}><span className="empty-icon"><Icon size={30} strokeWidth={1.5} /></span>
    <h3>{title}</h3>{text && <p>{text}</p>}{action}
  </div>;
}
export function PageHeading({ eyebrow, title, text, action }) {
  return <div className="page-heading"><div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h1>{title}</h1>{text && <p>{text}</p>}</div>{action}</div>;
}
export function ErrorNote({ children }) { return children ? <div className="error-note" role="alert"><AlertCircle size={17} /><span>{children}</span></div> : null; }
export function Status({ value }) { return <span className={`status status-${value}`}>{statusNames[value] || value}</span>; }
export function Stars({ value = 0, count, interactive = false, onChange }) {
  return <span className={`stars ${interactive ? 'interactive' : ''}`} aria-label={`Оценка ${value} из 5`}>
    {[1, 2, 3, 4, 5].map(n => interactive
      ? <button type="button" key={n} aria-label={`Оценка ${n}`} aria-pressed={n === Number(value)} onClick={() => onChange(n)}><Star size={25} fill={n <= value ? 'currentColor' : 'none'} /></button>
      : <Star key={n} size={14} fill={n <= value ? 'currentColor' : 'none'} />)}
    {count !== undefined && <span className="rating-count">({count})</span>}
  </span>;
}
export function Skeletons({ count = 6 }) { return <div className="product-grid">{Array.from({ length: count }, (_, i) => <div key={i} className="skeleton-card"><div className="skeleton art" /><div className="skeleton line" /><div className="skeleton line short" /></div>)}</div>; }
export function Confirm({ title, text, onConfirm, onClose, busy }) {
  return <Modal title={title} onClose={onClose}><p className="modal-text">{text}</p><div className="modal-actions"><Button variant="secondary" onClick={onClose}>Отмена</Button><Button variant="danger" busy={busy} onClick={onConfirm}>Удалить</Button></div></Modal>;
}
export function CheckLine({ children }) { return <span className="check-line"><Check size={15} />{children}</span>; }
export function TextLink({ children, onClick }) { return <button className="text-link" onClick={onClick}>{children}<ArrowRight size={16} /></button>; }
