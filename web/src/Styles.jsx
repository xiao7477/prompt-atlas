import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown, ArrowUpRight, ChevronDown, ChevronLeft, ChevronRight, Download, Expand, LockKeyhole, Pencil, RotateCcw, SlidersHorizontal,
} from 'lucide-react';
import { applyStyleFacets, matchesSearch, normalizeAspectRatio, renderTemplate, styleFacets, templateParts } from './prompt-model';
import { asset, CopyButton, DownloadFile, Overlay, SearchField, SourceLink, Status, useLibrary } from './ui';

const featuredIds = [
  '7c0c28c9ee644591b1b3980f8025c50a',
  '4836449455b74dbb88165a018c1770cc',
  '74dcb1fe62d144e09d52eccd2193f05e',
];
const stylesPerPage = 12;

function StyleHero({ styles, onOpen }) {
  const featured = featuredIds.map((id) => styles.find((item) => item.id === id)).filter(Boolean);
  return <section className="style-hero" aria-labelledby="styles-title">
    <div className="hero-copy">
      <h1 id="styles-title">Style Prompts<span>风格提示词</span></h1>
      <p>选一种视觉风格，填入你的主体、构图和文字。</p>
      <a className="button primary hero-action" href="#style-library">浏览风格 <ArrowDown size={16}/></a>
    </div>
    <div className="hero-plates" aria-label="精选风格">
      {featured.map((style) => <button className="hero-plate" key={style.id} type="button"
        onClick={() => onOpen(style.id)} aria-label={'打开' + style.title}>
        <img src={asset(style.thumb)} alt="" fetchPriority="high"/>
        <span>{style.title}<ArrowUpRight size={14}/></span>
      </button>)}
    </div>
  </section>;
}

function styleDescription(description) {
  return description?.split(/提示词来源|https?:\/\//, 1)[0].trim();
}

function StyleCard({ style, onOpen }) {
  const description = styleDescription(style.description);
  const facets = styleFacets.filter((facet) => style.facets.includes(facet.id));
  return <article className="style-card">
    <button className="card-picture style-card-cover" type="button" aria-label={'打开 ' + style.title}
      onClick={() => onOpen(style.id)}>
      {style.thumb && <img src={asset(style.thumb)} alt="" width="640" height="360" loading="lazy" decoding="async"/>}
      {style.exampleCount > 0 && <span className="example-count">{style.exampleCount} 个示例</span>}
    </button>
    <div className="style-card-caption">
      {facets.length > 0 && <p className="card-facet">{facets[0].title}</p>}
      <h3>{style.title}</h3>
      {description && <p className="card-description">{description}</p>}
    </div>
    <div className="style-card-actions">
      <CopyButton text={style.coverPrompt ? JSON.stringify(style.coverPrompt, null, 2) : ''}
        label="复制 JSON" className="button secondary"/>
      <button className="button primary" type="button" onClick={() => onOpen(style.id)}>
        <Pencil size={14} aria-hidden="true"/>编辑提示词
      </button>
    </div>
  </article>;
}

function StylePagination({ page, pageCount, onChange }) {
  return <nav className="style-pagination" aria-label="风格提示词分页">
    <button className="button secondary" type="button" disabled={page === 1} onClick={() => onChange(page - 1)}>
      <ChevronLeft size={16} aria-hidden="true"/>上一页
    </button>
    <div className="select-control">
      <select aria-label="跳转到页码" value={page} onChange={(event) => onChange(Number(event.target.value))}>
        {Array.from({ length: pageCount }, (_, index) => <option key={index + 1} value={index + 1}>
          第 {index + 1} / {pageCount} 页
        </option>)}
      </select>
    </div>
    <button className="button secondary" type="button" disabled={page === pageCount} onClick={() => onChange(page + 1)}>
      下一页<ChevronRight size={16} aria-hidden="true"/>
    </button>
  </nav>;
}

function AspectRatio({ label, options, value, onChange }) {
  const [editing, setEditing] = useState(false);
  const beforeEdit = useRef(value);
  const control = useRef(null);
  const returnFocus = useRef(false);
  const normalized = normalizeAspectRatio(value);
  const presets = [...new Set([...options, '1:1', '4:5'])];

  useEffect(() => {
    if (!editing && returnFocus.current) {
      control.current?.focus({ preventScroll: true });
      returnFocus.current = false;
    }
  }, [editing]);

  function finish(next) {
    if (next !== value) onChange(next);
    returnFocus.current = true;
    setEditing(false);
  }

  if (!editing) return <button className="inline-variable aspect-ratio-trigger" ref={control}
    type="button" data-empty={!value.trim() || undefined} aria-label={'编辑' + label} aria-expanded={false}
    onClick={() => { beforeEdit.current = value; setEditing(true); }}>
    {value || '填写' + label}<ChevronDown size={13} aria-hidden="true"/>
  </button>;

  return <span className="aspect-ratio-editor" onKeyDown={(event) => {
    if (event.key !== 'Escape' || event.nativeEvent.isComposing) return;
    event.preventDefault();
    event.stopPropagation();
    finish(beforeEdit.current);
  }}>
    <span className="aspect-ratio-row">
      <input type="text" className="inline-input" aria-label={'填写' + label} placeholder="例如 4:5"
        autoFocus maxLength={48} value={value} onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.nativeEvent.isComposing && normalized) {
            event.preventDefault();
            finish(normalized);
          }
        }}/>
      <button type="button" className="button secondary" disabled={!normalized}
        onClick={() => finish(normalized)}>应用</button>
    </span>
    <span className="aspect-ratio-presets" role="group" aria-label="常用画面比例">
      {presets.map((ratio) => <button key={ratio} type="button" className="pill"
        aria-pressed={ratio === normalized} onClick={() => finish(ratio)}>{ratio}</button>)}
    </span>
  </span>;
}

function InlineVariable({ variable, value, onChange }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const cancelled = useRef(false);
  const label = '填写' + variable.label;

  if (variable.type === 'select' && variable.key === 'ASPECT_RATIO') {
    return <AspectRatio label={variable.label} options={variable.options} value={value} onChange={onChange}/>;
  }
  if (variable.type === 'select') {
    return <select className="inline-variable inline-select" aria-label={label}
      value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{label}</option>
      {variable.options.map((option) => <option key={option} value={option}>{option}</option>)}
    </select>;
  }

  if (!editing) {
    return <button className="inline-variable" data-empty={!value.trim() || undefined}
      type="button" aria-label={'编辑' + variable.label} title={variable.description || variable.label}
      onClick={() => { cancelled.current = false; setDraft(value); setEditing(true); }}>
      {value.trim() ? value : label}
    </button>;
  }

  const multiline = variable.type === 'textarea' || value.includes('\n');
  const props = {
    autoFocus: true,
    className: 'inline-input',
    'aria-label': label,
    maxLength: 20000,
    placeholder: variable.description || label,
    value: draft,
    onChange: (event) => setDraft(event.target.value),
    onBlur: () => {
      if (!cancelled.current && draft !== value) onChange(draft);
      setEditing(false);
    },
    onKeyDown: (event) => {
      if (event.nativeEvent.isComposing) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        cancelled.current = true;
        event.currentTarget.blur();
      } else if (event.key === 'Enter' && (!multiline || event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        event.currentTarget.blur();
      }
    },
  };
  return multiline ? <textarea {...props} rows={Math.max(2, Math.min(5, Math.ceil(draft.length / 42)))}/> : <input {...props}/>;
}

function PromptDocument({ source, variables, values, onChange, plainText }) {
  const parts = useMemo(() => templateParts(source), [source]);
  const byKey = useMemo(() => new Map(variables.map((item) => [item.key, item])), [variables]);
  return <div className="prompt-document">
    {plainText !== undefined ? plainText : parts.map((part, index) => {
      const variable = byKey.get(part.key);
      if (!variable) return part.text;
      const value = (variable.editable ? values[variable.key] : undefined) ?? variable.defaultValue ?? '';
      if (!onChange) return value;
      if (!variable.editable) return <span className="fixed-variable" key={index}>
        <LockKeyhole size={13} aria-label={'固定变量：' + variable.label}/>{value}
      </span>;
      return <InlineVariable key={index} variable={variable} value={value} onChange={(next) => onChange(variable.key, next)}/>;
    })}
  </div>;
}

function StyleEditor({ detail }) {
  const first = detail.examples.find((item) => item.image?.url === detail.cover) || detail.examples[0];
  const [values, setValues] = useState(first?.values || {});
  const [activeExample, setActiveExample] = useState(first?.name);
  const [image, setImage] = useState(first?.image || detail.gallery[0]);
  const [section, setSection] = useState('fields');
  const [expandedImage, setExpandedImage] = useState(false);
  const [fieldReset, setFieldReset] = useState(0);
  const variables = detail.template?.variables || [];
  const result = useMemo(() => renderTemplate(detail.content, detail.template, values), [detail, values]);
  const exportText = result.errors.length ? '' : [result.prompt, result.negative && '负面提示词\n' + result.negative].filter(Boolean).join('\n\n');
  const description = styleDescription(detail.description);
  const negativeSource = detail.template?.negativePrompt || '';
  const templateFile = JSON.stringify({ title: detail.title, content: detail.content, template: detail.template, source: detail.source }, null, 2);
  const sourceText = [detail.content, detail.template?.negativePrompt && ('负面提示词\n' + detail.template.negativePrompt)].filter(Boolean).join('\n\n');

  function editValue(key, value) {
    setValues((current) => ({ ...current, [key]: value }));
    setActiveExample(undefined);
  }

  function useExample(example) {
    setFieldReset((current) => current + 1);
    if (example.image) setImage(example.image);
    setActiveExample(example.name);
    setValues({ ...example.values });
  }

  return <><div className="style-detail">
    <div className="detail-media">
      <figure className="detail-figure">
        {image && <button type="button" className="figure-preview" aria-label={image.isPreview ? '放大示例图' : '放大预览原图'} onClick={() => setExpandedImage(true)}>
          <img key={image.url} src={asset(image.url)} alt={detail.title + ' 示例'}/>
          <span className="figure-expand"><Expand size={17}/></span>
        </button>}
      </figure>
      {detail.gallery.length > 1 && <div className="gallery-strip" aria-label="示例图片">
        {detail.gallery.map((item, index) => <button className="gallery-thumb" type="button" key={item.url}
          aria-label={'查看示例图 ' + (index + 1)} aria-pressed={item.url === image?.url} onClick={() => setImage(item)}>
          <img src={asset(item.thumb)} alt=""/>
        </button>)}
      </div>}
      <div className="gallery-actions">
        <SourceLink source={detail.source}/>
        {detail.source?.license === 'CC-BY-4.0' && <a className="source-link" href="https://creativecommons.org/licenses/by/4.0/"
          target="_blank" rel="noreferrer">{detail.source.modifications ? detail.source.modifications + ' · 许可说明' : '许可说明'}</a>}
        {detail.imageSource && <small className="style-image-credit">示例图 · {detail.imageSource.author} 生成</small>}
        {image && <a className="button secondary" href={asset(image.url)} download={image.name}>
          <Download size={16}/>{image.isPreview ? '下载示例图' : '下载原图'}
        </a>}
      </div>
    </div>
    <div className="detail-editor">
      <div className="editor-heading">
        <h2>{detail.title}</h2>
        {description && <p>{description}</p>}
      </div>
      <div className="editor-tabs" aria-label="提示词编辑模式">
        <button type="button" aria-pressed={section === 'fields'} onClick={() => setSection('fields')}>编辑提示词</button>
        <button type="button" aria-pressed={section === 'output'} onClick={() => setSection('output')}>完整提示词</button>
      </div>
      {detail.examples.length > 0 && <div className="editor-examples">
        <div className="examples-heading"><strong>套用示例</strong>
          <button className="text-button" type="button" onClick={() => { setValues({}); setActiveExample(undefined); setFieldReset((current) => current + 1); }}>
            <RotateCcw size={14}/>重置
          </button>
        </div>
        <div className="pills">
          {detail.examples.map((example) => <button type="button" className="pill" key={example.name}
            aria-pressed={example.name === activeExample} onClick={() => useExample(example)}>{example.name}</button>)}
        </div>
      </div>}
      <div className="editor-scroll">
        <PromptDocument key={fieldReset} source={detail.content} variables={variables} values={values}
          onChange={section === 'fields' ? editValue : undefined}
          plainText={section === 'output' && !result.errors.length ? result.prompt : undefined}/>
        {negativeSource && <details className="negative-output">
          <summary>负面提示词</summary>
          <PromptDocument key={fieldReset} source={negativeSource} variables={variables} values={values}
            onChange={section === 'fields' ? editValue : undefined}
            plainText={section === 'output' && !result.errors.length ? result.negative : undefined}/>
          <CopyButton text={result.negative} label="复制负面提示词" className="button secondary"/>
        </details>}
      </div>
      <div className="editor-actions">
        {result.errors.length > 0 && <p className="validation" role="status">{result.errors[0]}</p>}
        <div className="editor-actions-buttons">
          <CopyButton text={result.prompt}/>
          <DownloadFile name={detail.title} text={exportText}/>
          <DownloadFile name={detail.title} text={templateFile} extension="json" mediaType="application/json" label="下载模板"/>
          <CopyButton text={sourceText} label="复制模板" className="button quiet"/>
        </div>
      </div>
    </div>
  </div>
    {expandedImage && image && <Overlay label={image.isPreview ? '示例图预览' : '原图预览'} className="image-overlay" onClose={() => setExpandedImage(false)}>
      <img src={asset(image.url)} alt={detail.title + ' 原图'}/>
    </Overlay>}
  </>;
}

function StyleDialog({ id, onClose }) {
  const state = useLibrary('library/styles/' + encodeURIComponent(id) + '.json');
  return <Overlay label={state.data?.title || '风格提示词编辑器'} onClose={onClose} className="style-overlay">
    {state.data ? <StyleEditor key={id} detail={state.data}/> : <Status state={state}/>}
  </Overlay>;
}

function currentStyle() {
  const id = new URL(location.href).searchParams.get('style');
  return /^[0-9a-f]{32}$/.test(id || '') ? id : null;
}

export function Styles() {
  const load = useLibrary('library/styles.json');
  const [{ search, facet, folder, sort }, setFilters] = useState({ search: '', facet: '', folder: '', sort: 'recent' });
  const [page, setPage] = useState(1);
  const [opened, setOpened] = useState(currentStyle);
  const libraryHeading = useRef(null);
  const styles = useMemo(() => (load.data?.styles || []).map(applyStyleFacets), [load.data]);
  const found = styles.filter((item) => (!facet || item.facets.includes(facet)) &&
    (!folder || item.folderId === folder) && matchesSearch(item.text, search));
  if (sort === 'title') found.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'));
  const pageCount = Math.ceil(found.length / stylesPerPage);
  const firstStyle = (page - 1) * stylesPerPage;
  const visibleStyles = found.slice(firstStyle, firstStyle + stylesPerPage);
  const inUse = new Set(styles.map((item) => item.folderId));
  const folders = (load.data?.folders || []).filter((item) => inUse.has(item.id));

  useEffect(() => {
    const onPop = () => setOpened(currentStyle());
    addEventListener('popstate', onPop);
    return () => removeEventListener('popstate', onPop);
  }, []);

  function updateFilters(changes) {
    setFilters((filters) => ({ ...filters, ...changes }));
    setPage(1);
  }

  function goToPage(nextPage) {
    setPage(nextPage);
    libraryHeading.current.focus({ preventScroll: true });
    libraryHeading.current.scrollIntoView({ block: 'start' });
  }

  function open(id) {
    const url = new URL(location.href);
    url.hash = '';
    url.searchParams.set('style', id);
    history.pushState({ atlasStyle: true }, '', url);
    setOpened(id);
  }

  function close() {
    if (history.state?.atlasStyle) {
      history.back();
      return;
    }
    const url = new URL(location.href);
    url.searchParams.delete('style');
    history.replaceState(null, '', url);
    setOpened(null);
  }

  if (!load.data) return <main className="shell"><Status state={load}/></main>;
  return <main className="shell styles-page">
    <StyleHero styles={styles} onOpen={open}/>
    <section id="style-library" className="style-library" aria-labelledby="library-title">
      <div className="library-top">
        <div><h2 id="library-title" ref={libraryHeading} tabIndex={-1}>浏览风格</h2><p className="result-count" aria-live="polite">{found.length} / {styles.length} 条风格</p></div>
        <div className="library-controls">
          <SearchField value={search} onChange={(value) => updateFilters({ search: value })} placeholder="搜索风格或标签"/>
          {folders.length > 1 && <label className="select-control">
            <SlidersHorizontal size={16}/>
            <select aria-label="目录" value={folder} onChange={(event) => updateFilters({ folder: event.target.value })}>
              <option value="">全部目录</option>
              {folders.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>}
          <label className="select-control sort">
            <SlidersHorizontal size={16}/>
            <select aria-label="排序" value={sort} onChange={(event) => updateFilters({ sort: event.target.value })}>
              <option value="recent">最近收录</option><option value="title">按名称</option>
            </select>
          </label>
        </div>
      </div>
      <div className="facet-bar" role="group" aria-label="按视觉特征筛选">
        {[{ id: '', title: '全部风格' }, ...styleFacets].map((item) =>
          <button type="button" className="pill" key={item.id} aria-pressed={facet === item.id} onClick={() => updateFilters({ facet: item.id })}>{item.title}</button>)}
      </div>
      {found.length ? <div className="style-grid">{visibleStyles.map((item) => <StyleCard key={item.id} style={item} onOpen={open}/>)}</div> :
        <div className="empty-state"><p>没有匹配的风格。</p>
          <button type="button" className="button secondary" onClick={() => updateFilters({ search: '', facet: '', folder: '' })}>清除筛选</button></div>}
      {pageCount > 1 && <StylePagination page={page} pageCount={pageCount} onChange={goToPage}/>}
    </section>
    {opened && <StyleDialog id={opened} onClose={close}/>}
  </main>;
}
