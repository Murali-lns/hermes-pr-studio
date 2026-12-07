import React, { createContext, useContext, useSyncExternalStore, useState } from 'react'
import { QueryClient, useQuery as uq, useQueryClient as uqc } from '@tanstack/react-query'
export const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
export const useQuery = o => uq(o, queryClient)
export const useQueryClient = () => uqc(queryClient)
export function atom(v) { let val = v; const subs = new Set(); return { get: () => val, set: n => { val = n; subs.forEach(f => f()) }, subscribe: f => { subs.add(f); return () => subs.delete(f) } } }
export const useValue = a => useSyncExternalStore(a.subscribe, a.get)
window.__log = []
const log = (k, v) => window.__log.push({ k, v })
export const host = {
  state: { cwd: atom(''), focusedSessionId: atom('sess-main'), activeSessionId: atom('sess-main') },
  notify: n => { log('notify', n); window.__toasts = (window.__toasts || []).concat(n); window.dispatchEvent(new Event('toast')) },
  request: async (m, p) => { log('request', { m, p }); if (m === 'session.create') { const n = window.__log.filter(x => x.k === 'request' && x.v.m === 'session.create').length; return { session_id: 's' + n, stored_session_id: 'st' + n } } return {} },
  composer: { submit: (sid, text) => { log('composer.submit', { sid, text }); return true }, insertText: async () => true },
  openSession: async id => log('openSession', id),
  openWorkspace: (id, o) => { window.__tile = o; window.dispatchEvent(new Event('tile')); return () => {} },
  paneVisibility: () => true, revealPane: () => {}
}
const ICON = { sparkle: '✦', add: '+', 'chevron-down': '▾', 'chevron-right': '▸', refresh: '⟳', 'git-pull-request': '⇄', comment: '◌', eye: '◉', 'eye-closed': '○', 'link-external': '↗', 'arrow-left': '←', close: '✕', repo: '▤', check: '✓' }
export const Codicon = ({ name, size = 14 }) => <span style={{ fontSize: size, lineHeight: 1 }}>{ICON[name] || '•'}</span>
export const Button = ({ children, variant, size, asChild, ...r }) => <button {...r} style={{ font: 'inherit', fontSize: 12, padding: '3px 9px', borderRadius: 4, cursor: r.disabled ? 'not-allowed' : 'pointer', opacity: r.disabled ? .45 : 1, border: variant === 'ghost' ? '1px solid transparent' : '1px solid var(--ui-stroke-primary)', background: variant === 'outline' || variant === 'ghost' || variant === 'secondary' ? 'transparent' : variant === 'destructive' ? '#7a2e38' : 'var(--ui-accent)', color: !variant || variant === 'default' ? '#10131a' : 'var(--ui-text-primary)', fontWeight: 500 }}>{children}</button>
const DD = createContext({})
export const DropdownMenu = ({ open, onOpenChange, children }) => <DD.Provider value={{ open, onOpenChange }}><span style={{ position: 'relative' }}>{children}</span></DD.Provider>
export const DropdownMenuTrigger = ({ children }) => { const c = useContext(DD); return React.cloneElement(children, { onClick: () => c.onOpenChange(!c.open) }) }
export const DropdownMenuContent = ({ children }) => { const c = useContext(DD); return c.open ? <div style={{ position: 'absolute', bottom: '110%', left: 0, zIndex: 50, width: 280, background: 'var(--ui-bg-card)', border: '1px solid var(--ui-stroke-primary)', borderRadius: 6 }}>{children}</div> : null }
export const ModelMenuCloseContext = createContext(() => {})
export const ModelCatalogMenu = ({ controller }) => <div style={{ padding: 6, display: 'grid', gap: 2 }}>
  <div style={{ fontSize: 10.5, color: 'var(--ui-text-tertiary)', padding: '2px 6px' }}>CHOOSE A MODEL</div>
  {[['gpt-5.6-sol', 'OpenAI Codex'], ['deepseek-v4.1-flash', 'OpenCode Go'], ['claude-sonnet-5-5', 'Anthropic']].map(([m, p]) => <button key={m} onClick={() => controller.select(m, p)} style={{ textAlign: 'left', background: 'none', border: 0, color: 'var(--ui-text-primary)', padding: '5px 6px', font: 'inherit', cursor: 'pointer' }}>{m} <span style={{ color: 'var(--ui-text-tertiary)' }}>{p}</span></button>)}</div>
export const SearchField = ({ value, onChange, placeholder }) => <input className="prs-in" style={{ width: '100%', background: 'var(--ui-bg-secondary)', borderColor: 'var(--ui-stroke-secondary)' }} value={value} placeholder={placeholder} onChange={e => onChange(e.target.value)} />
export const SegmentedControl = ({ options, value, onChange }) => <span>{options.map(o => <button key={o.id} onClick={() => onChange(o.id)} style={{ font: 'inherit', background: value === o.id ? 'var(--ui-bg-tertiary)' : 'none', color: 'inherit', border: '1px solid var(--ui-stroke-secondary)', padding: '2px 8px' }}>{o.label}</button>)}</span>
const SEL = createContext(null)
const itemLabel = (children, value) => {
  for (const c of React.Children.toArray(children)) {
    if (!c?.props) continue
    if (c.type === SelectItem && c.props.value === value) return c.props.children
    const hit = itemLabel(c.props.children, value)
    if (hit) return hit
  }
  return null
}
export const Select = ({ value, onValueChange, children }) => { const [open, setOpen] = useState(false); return <SEL.Provider value={{ value, onValueChange, open, setOpen, label: itemLabel(children, value) }}><div style={{ position: 'relative' }}>{children}</div></SEL.Provider> }
export const SelectTrigger = props => { const c = useContext(SEL); return <button aria-label={props['aria-label']} onClick={() => c.setOpen(!c.open)} style={{ width: '100%', textAlign: 'left', font: 'inherit', color: 'inherit', border: '1px solid var(--ui-stroke-secondary)', borderRadius: 4, padding: '3px 8px', background: 'var(--ui-bg-secondary)' }}>{c.label} ▾</button> }
export const SelectValue = () => null
export const SelectContent = ({ children }) => { const c = useContext(SEL); return c.open ? <div role="listbox" style={{ position: 'absolute', top: '110%', right: 0, zIndex: 50, minWidth: 170, background: 'var(--ui-bg-card)', border: '1px solid var(--ui-stroke-primary)', borderRadius: 6, padding: 4, display: 'grid' }}>{children}</div> : null }
export function SelectItem({ value, children, disabled }) { const c = useContext(SEL); return <button role="option" aria-selected={c.value === value} disabled={disabled} onClick={() => { c.onValueChange(value); c.setOpen(false) }} style={{ textAlign: 'left', background: c.value === value ? 'var(--ui-bg-tertiary)' : 'none', border: 0, color: 'var(--ui-text-primary)', padding: '4px 8px', font: 'inherit', cursor: 'pointer' }}>{children}</button> }
export const ConfirmDialog = ({ open, title, description, confirmLabel, onClose, onConfirm }) => open ? <div style={{ position: 'absolute', inset: 0, background: '#0008', display: 'grid', placeItems: 'center', zIndex: 60 }}><div style={{ background: 'var(--ui-bg-card)', border: '1px solid var(--ui-stroke-primary)', borderRadius: 8, padding: 16, width: 330 }}><div style={{ fontWeight: 600 }}>{title}</div><p style={{ color: 'var(--ui-text-secondary)' }}>{description}</p><div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}><Button variant="outline" onClick={onClose}>Cancel</Button><Button onClick={() => { onConfirm(); onClose() }}>{confirmLabel}</Button></div></div></div> : null
export const PALETTE_AREA = 'palette'
export const STATUSBAR_AREAS = { right: 'sb.right' }
