const key = '[A-Z][A-Z0-9_]{0,63}';
const tick = String.fromCharCode(96);
const code = '(?<!' + tick + ')(?<ticks>' + tick + '+)(?!' + tick + ')(?:(?!(?<!' + tick +
  ')\\k<ticks>(?!' + tick + '))[^\\r\\n])*(?<!' + tick + ')\\k<ticks>(?!' + tick + ')';
const tokens = new RegExp(code + '|\\\\\\{(?<literal>' + key + ')\\\\?\\}|\\{(?<key>' + key + ')\\}', 'g');
const fences = new RegExp('^ {0,3}(' + tick + '{3,}|~{3,})([^\\r\\n]*)');

export function templateParts(source) {
  const parts = [];
  let fence = '';

  function append(text) {
    if (!text) return;
    const previous = parts.at(-1);
    if (previous && !previous.key) previous.text += text;
    else parts.push({ text });
  }

  for (const line of source.match(/[^\r\n]*(?:\r\n|\r|\n|$)/g) || []) {
    const boundary = line.match(fences);
    if (fence || boundary) {
      if (!fence) fence = boundary[1];
      else if (boundary && boundary[1][0] === fence[0] && boundary[1].length >= fence.length && !boundary[2].trim()) fence = '';
      append(line);
      continue;
    }
    let offset = 0;
    for (const match of line.matchAll(tokens)) {
      append(line.slice(offset, match.index));
      if (match.groups.key) parts.push({ key: match.groups.key, text: match[0] });
      else append(match.groups.literal ? '{' + match.groups.literal + '}' : match[0]);
      offset = match.index + match[0].length;
    }
    append(line.slice(offset));
  }
  return parts;
}

export function normalizeAspectRatio(value) {
  const match = value.normalize('NFKC').trim().match(/^(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)$/);
  if (!match) return null;
  const [width, height] = match.slice(1).map(Number);
  return [width, height].every((side) => Number.isFinite(side) && side > 0) ? width + ':' + height : null;
}

export function renderTemplate(content, template, values) {
  if (!template) return { prompt: content, negative: '', errors: [] };
  const positiveParts = templateParts(content);
  const negativeParts = templateParts(template.negativePrompt || '');
  const used = new Set([...positiveParts, ...negativeParts].flatMap((part) => part.key ? [part.key] : []));
  const resolved = {};
  const errors = [];
  for (const variable of template.variables) {
    if (!used.has(variable.key)) continue;
    let value = (variable.editable ? values[variable.key] : undefined) ?? variable.defaultValue ?? '';
    if (variable.required && !value.trim()) errors.push('请填写「' + variable.label + '」');
    if (value && variable.type === 'select' && !variable.options.includes(value)) {
      const customRatio = variable.key === 'ASPECT_RATIO' ? normalizeAspectRatio(value) : null;
      if (customRatio) value = customRatio;
      else errors.push(variable.key === 'ASPECT_RATIO' ? '请填写有效的画面比例，例如 4:5' : '「' + variable.label + '」不在候选选项中');
    }
    resolved[variable.key] = value;
  }
  if (errors.length) return { prompt: '', negative: '', errors };
  const render = (parts) => parts.map((part) => {
    return part.key ? (resolved[part.key] ?? part.text) : part.text;
  }).join('');
  const prompt = render(positiveParts);
  const negative = render(negativeParts);
  if ([...prompt].length > 64000 || [...negative].length > 64000) errors.push('渲染结果超过 64000 字符');
  if (!prompt.trim()) errors.push('渲染后的提示词为空');
  return { prompt: errors.length ? '' : prompt, negative: errors.length ? '' : negative, errors };
}

export function togglePreset(selected, preset, category) {
  const exists = selected.some((item) => item.id === preset.id);
  const others = selected.filter((item) => {
    if (item.id === preset.id) return false;
    if (exists || item.categoryId !== category.id || category.selectionMode === 'multiple') return true;
    return category.selectionMode === 'grouped-single' && item.subcategoryId !== preset.subcategoryId;
  });
  return exists ? others : [...others, preset];
}

export function composePresets({ selected, categories, scene, media, language }) {
  const order = new Map(categories.map((item, index) => [item.id, index]));
  const active = selected.filter((item) => !media || item.mediaTypes.includes(media)).sort((a, b) =>
    order.get(a.categoryId) - order.get(b.categoryId) || a.sortOrder - b.sortOrder || a.id.localeCompare(b.id));
  const ids = new Set(active.map((item) => item.id));
  const warnings = selected.filter((item) => !ids.has(item.id))
    .map((item) => item.name + ' 不适用于当前媒体类型，已暂停应用');
  const errors = [];
  const fragments = new Set();
  const negatives = new Set();
  for (const item of active) {
    const fragment = (item.localizedPrompts?.[language] || item.prompt).trim();
    if (fragment) fragments.add(fragment);
    if (item.negativePrompt.trim()) negatives.add(item.negativePrompt.trim());
    if (item.conflicts.some((id) => ids.has(id))) warnings.push(item.name + ' 与其他已选预设存在已知冲突');
  }
  const hasFocal = active.some((item) => item.categoryId === 'focal_length');
  if (hasFocal && ids.has('lens.fisheye')) errors.push('鱼眼投影与直线投影焦距描述冲突，请取消其中一项');
  if (ids.has('angle.pov') && ['angle.top-down', 'angle.bird-eye', 'angle.aerial-oblique'].some((id) => ids.has(id))) {
    warnings.push('眼睛主观视点与高空或顶视机位可能冲突');
  }
  const parts = [scene.trim()];
  if (hasFocal && active.some((item) => item.id.includes('zoom'))) {
    warnings.push('变焦与静态焦距同时选择，焦距将作为起始视野的描述参考');
    parts.push(language === 'en' ? 'Starting field of view before the zoom:' : '以下焦距描述为变焦前的起始视野：');
  }
  return {
    prompt: [...parts, ...fragments].filter(Boolean).join('\n\n'),
    negative: [...negatives].join('\n'),
    warnings,
    errors,
  };
}

export const styleFacets = [
  { id: 'type', title: '字体与版式', pattern: /字体|标题|窄体|排版|字效|字墙|typograph|type poster/i },
  { id: 'photo', title: '摄影与人像', pattern: /摄影|实拍|人像|肖像|照片|镜头|portrait|photograph/i },
  { id: 'illustration', title: '插画与漫画', pattern: /插画|漫画|涂鸦|卡通|手绘|吉祥物|illustrat|manga|doodle/i },
  { id: 'brand', title: '产品与广告', pattern: /产品|品牌|广告|商品|商业|product|campaign/i },
  { id: 'print', title: '拼贴与印刷', pattern: /拼贴|剪贴|贴纸|网点|印刷|复古|risograph|collage|halftone/i },
  { id: 'place', title: '城市与旅行', pattern: /城市|旅行|街景|地铁|建筑|风景|travel|urban/i },
];

export const searchable = (...parts) => parts.flat().filter(Boolean).join(' ').normalize('NFKC').toLocaleLowerCase();
export const matchesSearch = (text, query) => searchable(query).trim().split(/\s+/).every((word) => text.includes(word));

export function applyStyleFacets(style) {
  const text = searchable(style.title, style.description, style.tags);
  return { ...style, text, facets: styleFacets.filter((facet) => facet.pattern.test(text)).map((facet) => facet.id) };
}
