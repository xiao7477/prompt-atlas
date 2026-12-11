import React, { useMemo, useRef, useState } from 'react';
import { ApertureIcon } from '@phosphor-icons/react/dist/csr/Aperture';
import { CameraIcon } from '@phosphor-icons/react/dist/csr/Camera';
import { CircleDashedIcon } from '@phosphor-icons/react/dist/csr/CircleDashed';
import { CrosshairSimpleIcon } from '@phosphor-icons/react/dist/csr/CrosshairSimple';
import { FilmStripIcon } from '@phosphor-icons/react/dist/csr/FilmStrip';
import { FrameCornersIcon } from '@phosphor-icons/react/dist/csr/FrameCorners';
import { GridFourIcon } from '@phosphor-icons/react/dist/csr/GridFour';
import { LightbulbIcon } from '@phosphor-icons/react/dist/csr/Lightbulb';
import { MagnifyingGlassIcon } from '@phosphor-icons/react/dist/csr/MagnifyingGlass';
import { PaletteIcon } from '@phosphor-icons/react/dist/csr/Palette';
import { PerspectiveIcon } from '@phosphor-icons/react/dist/csr/Perspective';
import { SquaresFourIcon } from '@phosphor-icons/react/dist/csr/SquaresFour';
import { VideoCameraIcon } from '@phosphor-icons/react/dist/csr/VideoCamera';
import { XCircleIcon } from '@phosphor-icons/react/dist/csr/XCircle';
import { Check, ChevronRight, Eye, LayoutGrid, Play, Plus, X } from 'lucide-react';
import { composePresets, matchesSearch, searchable, togglePreset } from './prompt-model';
import { asset, CopyButton, Overlay, SearchField, SourceLink, Status, useLibrary } from './ui';

const categoryIcons = {
  camera: CameraIcon,
  film: FilmStripIcon,
  lens: CircleDashedIcon,
  focal_length: CrosshairSimpleIcon,
  aperture: ApertureIcon,
  angle: PerspectiveIcon,
  motion: VideoCameraIcon,
  shot_size: FrameCornersIcon,
  composition: GridFourIcon,
  lighting: LightbulbIcon,
  color: PaletteIcon,
};

function PresetCard({ item, selected, onSelect, onPreview }) {
  const previewLabel = (item.video ? '播放视频 ' : '预览 ') + item.name;
  return <article className={'preset-card' + (selected ? ' selected' : '')}>
    <button className="preset-toggle" type="button" aria-pressed={selected} onClick={() => onSelect(item)}>
      {(item.image || item.video) && <span className="preset-picture">
        {item.image && <img src={asset(item.image)} alt="" width="640" height="360" loading="lazy" decoding="async" data-unchanged={item.credit?.unchangedImage || undefined}/>}
      </span>}
      <span className="preset-caption"><span>{item.name}</span>
        <span className="selection-icon" aria-hidden="true">{selected ? <Check size={16}/> : <Plus size={16}/>}</span>
      </span>
    </button>
    <button className="preset-preview" type="button" onClick={() => onPreview(item)} aria-label={previewLabel} title={previewLabel}>
      {item.video ? <Play size={16} fill="currentColor" aria-hidden="true"/> : <Eye size={16} aria-hidden="true"/>}
    </button>
  </article>;
}

function PresetPreview({ item, language, onClose }) {
  const prompt = item.localizedPrompts?.[language] || item.prompt;
  const credit = item.credit;
  return <Overlay label={item.name} onClose={onClose} className="preset-overlay">
    <h2>{item.name}</h2>
    {item.video ? <video controls autoPlay loop muted playsInline poster={item.image ? asset(item.image) : undefined}
      src={asset(item.video)} aria-label={item.name + ' 运镜预览'}/> :
      item.image && <img className="preset-large" alt={item.name + ' 效果预览'} src={asset(item.image)}/>}
    <pre className="prompt-copy preset-prompt">{prompt}</pre>
    <div className="preset-detail-actions">
      <CopyButton text={prompt} label="复制此预设"/>
      {credit && (credit.url || credit.author || credit.license || credit.modifications) && <details className="preset-attribution">
        <summary>图片来源</summary>
        <div className="preset-credit">
          {credit.url ? <SourceLink source={credit}/> : <span>{[credit.author, credit.license].filter(Boolean).join(' · ')}</span>}
          {credit.licenseUrl && <a className="source-link" href={credit.licenseUrl} target="_blank" rel="noreferrer">许可说明</a>}
          {credit.modifications && <small>{credit.modifications}</small>}
        </div>
      </details>}
    </div>
  </Overlay>;
}

function PresetSearch({ query, setQuery, category }) {
  const [open, setOpen] = useState(false);
  const toggle = useRef(null);
  const Icon = open ? XCircleIcon : MagnifyingGlassIcon;
  const label = open ? '收起搜索' : '展开搜索';

  function close() {
    setQuery('');
    setOpen(false);
    toggle.current.focus();
  }

  return <div className="preset-search" onKeyDown={(event) => {
    if (open && event.key === 'Escape' && !event.nativeEvent.isComposing) {
      event.preventDefault();
      close();
    }
  }}>
    <div id="preset-search-field" hidden={!open}>
      {open && <SearchField value={query} onChange={setQuery} placeholder={category ? '搜索' + category.name : '搜索原子预设'}
        label="搜索预设" autoFocus/>}
    </div>
    <button className="icon-button preset-search-toggle" type="button" ref={toggle} aria-label={label} title={label}
      aria-expanded={open} aria-controls="preset-search-field" onClick={() => open ? close() : setOpen(true)}>
      <Icon size={20} weight="duotone" aria-hidden="true"/>
    </button>
  </div>;
}

function SceneField({ scene, setScene }) {
  return <label className="variable scene"><span>你的画面</span>
    <textarea rows={4} maxLength={100000} placeholder="例如：黄昏中的街角，一束光落在行人身后。"
      value={scene} onChange={(event) => setScene(event.target.value)}/>
  </label>;
}

function CompositionOutput({ result, full = false }) {
  return <div className="composition-result">
    <h3>{full ? '完整提示词' : '最终提示词'}</h3>
    {result.prompt ? <pre className="prompt-copy" data-testid={full ? 'combination-output' : 'atomic-output'}>{result.prompt}</pre> :
      <p className="output-placeholder">点选卡片或输入画面描述，组合结果会显示在这里。</p>}
    {result.negative && <details className="negative-output" open={full || undefined}>
      <summary>负面提示词</summary>
      <pre className="prompt-copy">{result.negative}</pre>
      <CopyButton text={result.negative} label="复制负面提示词" className="button secondary" disabled={result.errors.length > 0}/>
    </details>}
  </div>;
}

function CompositionFeedback({ result }) {
  if (!result.errors.length && !result.warnings.length) return null;
  return <div className="composer-feedback" aria-live="polite">
    {result.errors.map((error) => <p className="validation" key={error}>{error}</p>)}
    {result.warnings.map((warning) => <p key={warning}>{warning}</p>)}
  </div>;
}

function CompositionActions({ result, language, setLanguage }) {
  return <div className="composition-actions">
    <CopyButton text={result.prompt} disabled={result.errors.length > 0}/>
    <div className="select-control">
      <select aria-label="输出语言" value={language} onChange={(event) => setLanguage(event.target.value)}>
        <option value="en">English</option><option value="zh-CN">中文</option>
      </select>
    </div>
  </div>;
}

function Composer({ selected, onRemove, onClear, onPreview, scene, setScene, result, language, setLanguage }) {
  return <aside id="preset-composer" className="composer" aria-labelledby="composer-title">
    <div className="composer-heading">
      <div>
        <div className="composer-heading-title">
          <h2 id="composer-title">提示词组合</h2>
          <button type="button" className="text-button" onClick={onPreview}>
            <LayoutGrid size={15}/>组合预览
          </button>
        </div>
        <p>已选 {selected.length} 项预设</p>
      </div>
      {selected.length > 0 && <button type="button" className="text-button composer-clear" onClick={onClear}>清空预设</button>}
    </div>
    {selected.length > 0 && <div className="selected-pills" aria-label="已选预设">
      {selected.map((item) => <button key={item.id} type="button" className="pill selected-pill"
        aria-label={'移除 ' + item.name} onClick={() => onRemove(item.id)}>{item.name}<X size={13}/></button>)}
    </div>}
    <SceneField scene={scene} setScene={setScene}/>
    <CompositionOutput result={result}/>
    <CompositionFeedback result={result}/>
    <CompositionActions result={result} language={language} setLanguage={setLanguage}/>
    <a className="button secondary mobile-back-to-presets" href="#preset-collection">继续选预设</a>
  </aside>;
}

function CombinationPreview({ selected, onRemove, result, scene, setScene, language, setLanguage, onClose }) {
  return <Overlay label="组合预览" className="combination-overlay" onClose={onClose}>
    <header className="combination-heading"><h2>组合预览</h2><p aria-live="polite">已选 {selected.length} 项预设</p></header>
    {selected.length > 0 ? <div className="combination-grid" aria-label="已选预设卡片">
      {selected.map((item) => <article key={item.id} className="preset-card combination-card">
        {(item.image || item.video) && <div className="preset-picture">
          {item.image && <img src={asset(item.image)} width="640" height="360" alt="" loading="lazy" decoding="async" data-unchanged={item.credit?.unchangedImage || undefined}/>}
        </div>}
        <h3>{item.name}</h3>
        <button type="button" className="preset-preview" onClick={() => onRemove(item.id)}
          aria-label={'移除 ' + item.name} title={'移除 ' + item.name}><X size={16}/></button>
      </article>)}
    </div> : <p className="combination-empty">还没有选择预设。</p>}
    <SceneField scene={scene} setScene={setScene}/>
    <CompositionOutput result={result} full/>
    <CompositionFeedback result={result}/>
    <CompositionActions result={result} language={language} setLanguage={setLanguage}/>
  </Overlay>;
}

export function CineLex() {
  const load = useLibrary('library/cinelex.json');
  const [language, setLanguage] = useState('en');
  const [categoryId, setCategoryId] = useState('');
  const [subcategoryId, setSubcategoryId] = useState('');
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState([]);
  const [scene, setScene] = useState('');
  const [preview, setPreview] = useState(null);
  const [combinationOpen, setCombinationOpen] = useState(false);
  const collection = useRef(null);
  const { categories, presets } = load.data || { categories: [], presets: [] };
  const categoryMap = useMemo(() => new Map(categories.map((item) => [item.id, item])), [categories]);
  const activeCategory = categoryMap.get(categoryId);
  const activeSub = activeCategory?.subcategories.find((item) => item.id === subcategoryId);
  const filtered = presets.filter((item) => (!activeCategory || item.categoryId === activeCategory.id) &&
    (!activeSub || item.subcategoryId === activeSub.id) && matchesSearch(searchable(item.name, item.englishName, item.description, item.tags), query))
    .sort((a, b) => categoryMap.get(a.categoryId).sortOrder - categoryMap.get(b.categoryId).sortOrder || a.sortOrder - b.sortOrder);
  const result = useMemo(() => composePresets({ categories, selected, scene, language }), [categories, selected, scene, language]);
  const chosen = new Set(selected.map((item) => item.id));

  function select(item) {
    setSelected((current) => togglePreset(current, item, categoryMap.get(item.categoryId)));
  }

  function remove(id) {
    setSelected((items) => items.filter((item) => item.id !== id));
  }

  function chooseCategory(id) {
    setCategoryId(id);
    setSubcategoryId('');
    if (collection.current.getBoundingClientRect().top < 0) collection.current.scrollIntoView({ block: 'start' });
  }

  if (!load.data) return <main className="shell"><Status state={load}/></main>;
  return <main className="shell cinelex-page">
    <section className="cinelex-heading">
      <h1>CineLex<span>原子预设</span></h1>
      <p>从镜头到光影，按类别挑选预设，组合成一份提示词。</p>
    </section>
    <div className="cinelex-workspace">
      <section id="preset-collection" ref={collection} className="preset-library" aria-label="原子预设列表">
        <div className="facet-bar preset-categories" role="group" aria-label="预设类别">
          {[{ id: '', name: '全部' }, ...categories].map((item) => {
            const Icon = categoryIcons[item.id] || SquaresFourIcon;
            return <button key={item.id} type="button" className="pill preset-category"
              aria-pressed={item.id === categoryId} onClick={() => chooseCategory(item.id)}>
              <Icon size={16} weight="duotone" aria-hidden="true"/>{item.name}
            </button>;
          })}
        </div>
        <div className="preset-location">
          <div className="preset-subcategories">
            {activeCategory?.subcategories.length > 0 && <><ChevronRight size={15}/>
              {[{ id: '', name: '全部' }, ...activeCategory.subcategories].map((item) =>
                <button key={item.id} type="button" aria-pressed={item.id === (activeSub?.id || '')}
                  onClick={() => setSubcategoryId(item.id)}>{item.name}</button>)}</>}
          </div>
          <div className="preset-location-actions">
            <span className="result-count" role="status">{filtered.length} 项</span>
            <PresetSearch query={query} setQuery={setQuery} category={activeCategory}/>
          </div>
        </div>
        {filtered.length > 0 ? <div className="presets-grid">
          {filtered.map((item) => <PresetCard key={item.id} item={item} selected={chosen.has(item.id)} onSelect={select} onPreview={setPreview}/>)}
        </div> : <div className="empty-state"><p>没有匹配的预设。</p>
          <button className="button secondary" type="button" onClick={() => { setQuery(''); chooseCategory(''); }}>清除筛选</button></div>}
      </section>
      <Composer selected={selected} onRemove={remove} onClear={() => setSelected([])} onPreview={() => setCombinationOpen(true)}
        scene={scene} setScene={setScene} result={result} language={language} setLanguage={setLanguage}/>
    </div>
    <a className="button primary mobile-composer-link" href="#preset-composer">提示词组合{selected.length ? '（' + selected.length + '）' : ''}</a>
    {combinationOpen && <CombinationPreview selected={selected} result={result}
      onRemove={remove} scene={scene} setScene={setScene} language={language} setLanguage={setLanguage}
      onClose={() => setCombinationOpen(false)}/>}
    {preview && <PresetPreview item={preview} language={language} onClose={() => setPreview(null)}/>}
  </main>;
}
