import React, { useEffect, useRef, useState } from 'react';
import { Aperture, ArrowUpRight, Check, Copy, Download, Moon, Search, SlidersHorizontal, Sun, SwatchBook, X } from 'lucide-react';

export const asset = (path) => new URL(path, document.baseURI).href;

export async function getLibrary(path, signal) {
  const response = await fetch(asset(path), { signal });
  if (!response.ok) throw new Error('无法读取资料库。请确认本地库已连接，再重试。');
  return response.json();
}

export function useLibrary(path) {
  const [state, setState] = useState({});
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    getLibrary(path, controller.signal).then((data) => setState({ path, data })).catch((error) => {
      if (error.name !== 'AbortError') setState({ path, error: error.message });
    });
    return () => controller.abort();
  }, [path]);
  return state.path === path ? state : {};
}

const sourceDownloadUrl = import.meta.env.VITE_ATLAS_DOWNLOAD_URL || 'https://github.com/xiao7477/prompt-atlas/releases';

export function Header({ page }) {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'light');
  const dark = theme === 'dark';
  const switchLabel = dark ? '切换到浅色模式' : '切换到深色模式';

  function toggleTheme() {
    const next = dark ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    document.querySelector('meta[name="theme-color"]').content =
      getComputedStyle(document.documentElement).getPropertyValue('--paper').trim();
    setTheme(next);
    try { localStorage.setItem('prompt-atlas-theme', next); } catch { /* Apply for this page even if storage is unavailable. */ }
  }

  return <header className="site-header">
    <div className="site-header-inner">
      <a className="brand" href="./" aria-label="Prompt Atlas 提示词图鉴">
        <span className="brand-icon"><Aperture size={24} strokeWidth={1.6}/></span>
        <span><strong>Prompt Atlas</strong><small>提示词图鉴</small></span>
      </a>
      <nav className="site-nav" aria-label="主导航">
        <a className="library-link" href="./cinelex.html" aria-current={page === 'cinelex' ? 'page' : undefined}>
          <SlidersHorizontal size={18} aria-hidden="true"/>原子预设
        </a>
        <a className="library-link" href="./" aria-current={page === 'styles' ? 'page' : undefined}>
          <SwatchBook size={18} aria-hidden="true"/>风格提示词
        </a>
      </nav>
      <div className="header-actions">
        <a className="source-download" href={sourceDownloadUrl} target="_blank" rel="noopener noreferrer"
          aria-label="在新标签页打开 GitHub 下载源文件" title="在 GitHub 下载源文件">
          <Download size={16} aria-hidden="true"/>下载源文件<ArrowUpRight className="download-external" size={13} aria-hidden="true"/>
        </a>
        <button type="button" className="icon-button theme-toggle" aria-label={switchLabel} title={switchLabel}
          onClick={toggleTheme}>{dark ? <Sun size={18}/> : <Moon size={18}/>}</button>
      </div>
    </div>
  </header>;
}

export function SearchField({ value, onChange, placeholder, label = placeholder, autoFocus }) {
  return <label className="search">
    <Search size={18} aria-hidden="true"/>
    <input type="search" aria-label={label} placeholder={placeholder} value={value} autoFocus={autoFocus}
      onChange={(event) => onChange(event.target.value)}/>
  </label>;
}

export function CopyButton({ text, label = '复制提示词', className = 'button primary', disabled }) {
  const [status, setStatus] = useState('');
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setStatus('已复制');
    } catch {
      const field = document.createElement('textarea');
      field.value = text;
      field.className = 'clipboard-fallback';
      const container = document.activeElement?.closest('dialog[open]') || document.body;
      container.append(field);
      field.select();
      let copied = false;
      try { copied = document.execCommand('copy'); } catch { /* The browser can restrict clipboard access. */ }
      field.remove();
      setStatus(copied ? '已复制' : '请选中文字复制');
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setStatus(''), 1800);
  }
  return <button className={className} type="button" onClick={copy} disabled={disabled || !text}>
    {status === '已复制' ? <Check size={16}/> : <Copy size={16}/>}
    <span aria-live="polite">{status || label}</span>
  </button>;
}

export function DownloadFile({ name, text, extension = 'txt', mediaType = 'text/plain;charset=utf-8', label = '下载提示词' }) {
  function save() {
    const url = URL.createObjectURL(new Blob([text], { type: mediaType }));
    const link = document.createElement('a');
    link.href = url;
    link.download = name + '.' + extension;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <button className="button secondary" type="button" disabled={!text} onClick={save}>
    <Download size={16}/>{label}
  </button>;
}

export function Overlay({ children, label, onClose, className = '' }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    const active = document.activeElement;
    const before = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = 'hidden';
    return () => {
      dialog.close();
      document.body.style.overflow = before;
      if (active?.isConnected) active.focus({ preventScroll: true });
    };
  }, []);
  return <dialog ref={ref} className={'overlay ' + className} aria-label={label}
    onCancel={(event) => {
      if (event.target !== ref.current) return;
      event.preventDefault();
      event.stopPropagation();
      onClose();
    }}
    onClick={(event) => { if (event.target === ref.current) onClose(); }}>
    <div className="overlay-content">
      <button type="button" className="icon-button overlay-close" aria-label="关闭" autoFocus onClick={onClose}><X size={21}/></button>
      {children}
    </div>
  </dialog>;
}

export function Status({ state, label = '正在加载…' }) {
  return <div className="empty-state" role={state.error ? 'alert' : 'status'}>
    <p>{state.error || label}</p>
    {state.error && <button type="button" className="button secondary" onClick={() => location.reload()}>重新加载</button>}
  </div>;
}

export function SourceLink({ source }) {
  if (!source?.url) return null;
  let url;
  try { url = new URL(source.url); } catch { return null; }
  if (url.protocol !== 'https:') return null;
  return <a className="source-link" href={url.href} target="_blank" rel="noreferrer">
    {source.author || '上游来源'}{source.license ? ' · ' + source.license : ''}<ArrowUpRight size={13}/>
  </a>;
}
