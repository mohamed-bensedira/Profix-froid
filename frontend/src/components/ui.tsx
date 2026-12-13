import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'
import { LoaderCircle, Plus, Search, X } from 'lucide-react'
import { statusLabel } from '../lib/api'
import { tr } from '../lib/i18n'

export function Button({ children, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`btn ${className}`} {...props}>{children}</button>
}
export function PrimaryButton({ children, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`btn btn-primary ${className}`} {...props}>{children}</button>
}
export function IconButton({ label, children, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return <button className={`icon-button ${className}`} aria-label={label} title={label} {...props}>{children}</button>
}
export function PageTitle({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
  return <div className="page-title"><div><h1>{title}</h1><p>{subtitle}</p></div>{action}</div>
}
export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`panel ${className}`}>{children}</section>
}
export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
}
export function TextInput(props: InputHTMLAttributes<HTMLInputElement>) { return <input className="input" {...props} /> }
export function SelectInput(props: SelectHTMLAttributes<HTMLSelectElement>) { return <select className="input" {...props} /> }
export function TextArea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) { return <textarea className="input textarea" {...props} /> }
export function SearchBox({ value, onChange, placeholder = 'Rechercher...' }: { value: string; onChange: (value: string) => void; placeholder?: string }) {
  return <div className="search-box"><Search size={17}/><input value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder}/>{value && <button type="button" onClick={() => onChange('')} aria-label={tr("Effacer")}><X size={15}/></button>}</div>
}
export function Loading({ label = 'Chargement...' }: { label?: string }) { return <div className="loading"><LoaderCircle className="spin" size={20}/>{label}</div> }
export function Empty({ title, text, action }: { title: string; text: string; action?: ReactNode }) { return <div className="empty"><div className="empty-mark"><Plus size={20}/></div><strong>{title}</strong><p>{text}</p>{action}</div> }
export function StatusPill({ status }: { status: string }) { return <span className={`pill pill-${status}`}>{statusLabel(status)}</span> }
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal"><div className="modal-head"><h2>{title}</h2><IconButton label={tr("Fermer")} type="button" onClick={onClose}><X size={18}/></IconButton></div>{children}</div></div>
}
