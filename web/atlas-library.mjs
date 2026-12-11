import { createHash } from 'node:crypto';
import { createReadStream, readFileSync, statSync } from 'node:fs';
import { copyFile, mkdir, writeFile, readFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import { dirname, extname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { renderTemplate } from './src/prompt-model.js';

const root = process.env.ATLAS_PROJECT_ROOT || fileURLToPath(new URL('../', import.meta.url));
const styleRoot = process.env.ATLAS_STYLE_LIBRARY || join(root, 'libraries/style-prompts/style-prompts.aigclibrary');
const cinelexRoot = join(root, 'libraries/cinelex/data');
const cacheRoot = process.env.ATLAS_CACHE_DIR || fileURLToPath(new URL('./.atlas-cache/', import.meta.url));
const mime = { '.json': 'application/json; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.mp4': 'video/mp4' };
const manifestPath = /^resources\/([0-9a-f]{32})\/manifest\.json$/;
const assetPath = /^resources\/([0-9a-f]{32})\/assets\/([0-9a-f]{32}\.(?:png|jpg|jpeg|webp))$/;
const previewPath = /^previews\/[0-9a-f]{64}\.(?:webp|jpg|mp4)$/;
const cookbookCredit = '提示词来源：VigoCreativeAI / VigoZhao · CC BY 4.0 中文改编';
const verifiedCookbookStyleUrl = /^https:\/\/github\.com\/VigoZhao\/AI-Visual-Prompt-Cookbook\/tree\/b842db3a8fd7408a45946609c96482f33086d9cf\/styles\/[a-z0-9-]+$/;
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
const styleImageSource = { author: 'Prompt Atlas', assetOrigin: 'original-ai-generated', redistributionAllowed: true };

function checkedBytes(base, name, entry) {
  const bytes = readFileSync(join(base, name));
  if (bytes.length !== entry.sizeBytes || digest(bytes) !== entry.sha256) {
    throw new Error(`库索引校验失败：${name}`);
  }
  return bytes;
}

function stylePromptSource(resource) {
  if (resource.source) return resource.source;
  // This import batch recorded the verified Cookbook attribution in the description.
  const lines = (resource.description ?? '').split(/\r?\n/);
  const creditLine = lines.findIndex((line) => line.startsWith(cookbookCredit));
  if (creditLine < 0) return undefined;
  const url = lines[creditLine + 1]?.trim();
  if (!url || !verifiedCookbookStyleUrl.test(url)) return undefined;
  return {
    url, author: 'VigoCreativeAI / VigoZhao', license: 'CC-BY-4.0',
    licenseUrl: 'https://creativecommons.org/licenses/by/4.0/', modifications: '中文改编',
  };
}

function styleData(json, files, thumbs, publicBuild) {
  const header = JSON.parse(readFileSync(join(styleRoot, 'library.json')));
  const indexBytes = readFileSync(join(styleRoot, 'index.json'));
  if (header.format !== 'aigc-library' || header.formatVersion !== 2 ||
      header.resourceType !== 'prompt' || digest(indexBytes) !== header.indexSha256) {
    throw new Error('Style Prompts 的库头与 v2 索引不一致。');
  }

  const entries = new Map(JSON.parse(indexBytes).entries.map((item) => [item.path, item]));
  const { folders } = JSON.parse(checkedBytes(styleRoot, 'folders.json', entries.get('folders.json')));
  const summaries = [];
  for (const [name, entry] of entries) {
    const match = manifestPath.exec(name);
    if (!match) continue;
    const resource = JSON.parse(checkedBytes(styleRoot, name, entry));
    if (resource.id !== match[1] || resource.resourceType !== 'prompt') continue;
    const promptSource = stylePromptSource(resource);
    if (publicBuild && promptSource?.license !== 'CC-BY-4.0') {
      throw new Error(`风格提示词缺少公开使用许可：${resource.title}`);
    }

    const attachments = new Map();
    for (const file of resource.files) {
      const location = assetPath.exec(file.path);
      const indexed = entries.get(file.path);
      if (!location || location[1] !== resource.id || !indexed || indexed.sha256 !== file.sha256) continue;
      const thumb = `library/thumbs/${indexed.sha256}-640.webp`;
      const source = join(styleRoot, file.path);
      const url = publicBuild ? `library/thumbs/${indexed.sha256}-1440.webp` : `library/styles/media/${location[1]}/${location[2]}`;
      thumbs.set(thumb, { source, edge: 640, quality: 80 });
      // Prompt Atlas owns these generated examples. Publish display copies within the Pages size limit.
      if (publicBuild) thumbs.set(url, { source, edge: 1440, quality: 86 });
      else files.set(url, source);
      const name = publicBuild ? file.name.replace(/\.[^.]+$/, '.webp') : file.name;
      attachments.set(file.fileId, { name, sourceName: file.name, sha256: file.sha256, url, thumb, isPreview: publicBuild });
    }

    const cover = attachments.get(resource.cover) || attachments.values().next().value;
    const gallery = [...new Set([resource.cover, ...(resource.previews || []), ...attachments.keys()])]
      .map((id) => attachments.get(id)).filter(Boolean);
    const { content, template, templateExampleCovers } = resource.payload;
    const examples = (template?.examples || []).map((example) => {
      const binding = templateExampleCovers?.[example.name];
      const image = gallery.find((item) => item.sourceName === binding?.name && item.sha256 === binding?.sha256);
      return { ...example, image };
    });
    const summary = {
      id: resource.id, title: resource.title, description: resource.description,
      tags: resource.tags || [], folderId: resource.folderId, createdAt: resource.createdAt,
      thumb: cover?.thumb, cover: cover?.url,
    };
    const coverExample = examples.find((item) => cover && item.image?.url === cover.url);
    const rendered = (cover && (!template || coverExample))
      ? renderTemplate(content, template, coverExample?.values || {}) : null;
    const coverPrompt = rendered && !rendered.errors.length ? {
      title: resource.title,
      example: coverExample?.name || null,
      image: { name: cover.sourceName, sha256: cover.sha256 },
      values: coverExample?.values || {},
      prompt: rendered.prompt,
      negativePrompt: rendered.negative,
      source: promptSource,
    } : null;
    summaries.push({ ...summary, exampleCount: examples.length, coverPrompt });
    json.set(`library/styles/${resource.id}.json`, {
      ...summary, content, template, examples, gallery,
      source: promptSource, imageSource: styleImageSource,
    });
  }
  summaries.sort((a, b) => b.createdAt - a.createdAt || a.title.localeCompare(b.title, 'zh-CN'));
  json.set('library/styles.json', { folders, styles: summaries, revision: header.revision });
}

function previewCredit(source) {
  if (!source) return undefined;
  const license = source.license;
  const normalized = license?.toLowerCase().replace(/ /g, '-');
  const cc = /^cc-(by(?:-sa|-nd)?)-([0-9.]+)$/.exec(normalized || '');
  let licenseUrl;
  if (cc) licenseUrl = `https://creativecommons.org/licenses/${cc[1]}/${cc[2]}/`;
  if (normalized === 'cc0-1.0') licenseUrl = 'https://creativecommons.org/publicdomain/zero/1.0/';
  if (license === 'Public domain' || license === '公有领域') {
    licenseUrl = 'https://creativecommons.org/publicdomain/mark/1.0/';
  }
  return {
    author: source.creator, url: source.page || source.url, license, licenseUrl,
    photoModel: source.photoModel, representative: source.representative,
    modifications: source.modifications, unchangedImage: cc?.[1] === 'by-nd',
  };
}

function cinelexData(json, files, publicBuild) {
  const pack = JSON.parse(readFileSync(join(cinelexRoot, 'creative-presets-v2.json')));
  const approvedCovers = publicBuild
    ? JSON.parse(readFileSync(join(cinelexRoot, 'public-cover-approvals.json'))).covers
    : {};
  const categories = pack.categories.filter((item) => item.enabled).sort((a, b) => a.sortOrder - b.sortOrder);
  const categoryIds = new Set(categories.map((item) => item.id));
  const preview = (path) => {
    if (!path || !previewPath.test(path)) return null;
    const url = `library/cinelex/${path}`;
    files.set(url, join(cinelexRoot, path));
    return url;
  };
  const presets = pack.presets.filter((item) => item.enabled && categoryIds.has(item.categoryId)).map((item) => {
    const source = item.preview?.source;
    const showPreview = !publicBuild || source?.redistributionAllowed === true;
    const imagePath = item.preview?.image;
    const approvedCover = imagePath && approvedCovers[item.id] === imagePath;
    const showImage = showPreview || approvedCover;
    if (publicBuild && showImage && !previewPath.test(imagePath || '')) {
      throw new Error(`CineLex 公开封面文件路径有误：${item.name}`);
    }
    if (approvedCover && imagePath !== `previews/${digest(readFileSync(join(cinelexRoot, imagePath)))}.webp`) {
      throw new Error(`CineLex 公开封面内容与已确认版本不一致：${item.name}`);
    }
    return {
      id: item.id, name: item.name, description: item.description, englishName: item.englishName,
      categoryId: item.categoryId, subcategoryId: item.subcategoryId, sortOrder: item.sortOrder,
      tags: item.tags, mediaTypes: item.mediaTypes, prompt: item.prompt,
      localizedPrompts: item.localizedPrompts, negativePrompt: item.negativePrompt, conflicts: item.conflicts,
      image: showImage ? preview(imagePath) : null,
      video: showPreview ? preview(item.preview?.video) : null,
      credit: showImage ? previewCredit(source) : undefined,
    };
  });
  json.set('library/cinelex.json', { categories, presets, languageDefault: pack.languageDefault });
}

const thumbnailsInProgress = new Map();

function thumbnail(key, { source, edge, quality }) {
  const destination = join(cacheRoot, key.slice('library/thumbs/'.length));
  if (!thumbnailsInProgress.has(key)) {
    const operation = readFile(destination).catch(async (error) => {
      if (error.code !== 'ENOENT') throw error;
      const dimensions = edge === 640 ? { width: edge } : { width: edge, height: edge, fit: 'inside' };
      const bytes = await sharp(source).rotate().resize({ ...dimensions, withoutEnlargement: true }).webp({ quality }).toBuffer();
      await mkdir(cacheRoot, { recursive: true });
      await writeFile(destination, bytes);
      return bytes;
    }).finally(() => thumbnailsInProgress.delete(key));
    thumbnailsInProgress.set(key, operation);
  }
  return thumbnailsInProgress.get(key);
}

function serveFile(request, response, path, type) {
  const size = statSync(path).size;
  const range = request.headers.range?.match(/^bytes=(\d+)-(\d*)$/);
  const start = range ? Number(range[1]) : 0;
  const end = range?.[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
  if ((request.headers.range && !range) || start > end) {
    response.writeHead(416, { 'Content-Range': `bytes */${size}` }).end();
    return;
  }
  response.writeHead(range ? 206 : 200, {
    'Content-Type': type,
    'Content-Length': end - start + 1,
    'Accept-Ranges': 'bytes',
    'Cache-Control': 'no-cache',
    ...(range ? { 'Content-Range': `bytes ${start}-${end}/${size}` } : {}),
  });
  if (request.method === 'HEAD') response.end();
  else createReadStream(path, { start, end }).on('error', () => response.destroy()).pipe(response);
}

export function atlasLibrary({ styleSnapshot } = {}) {
  let state;
  let output;
  function library() {
    const styleFiles = styleSnapshot
      ? [join(styleSnapshot, 'library/styles.json')]
      : [join(styleRoot, 'library.json'), join(styleRoot, 'index.json')];
    const signature = [...styleFiles, join(cinelexRoot, 'creative-presets-v2.json')]
      .map((path) => statSync(path).mtimeMs).join(':');
    if (state?.signature === signature) return state;
    const json = new Map(), files = new Map(), thumbs = new Map();
    const publicBuild = Boolean(output) && (Boolean(styleSnapshot) || process.env.ATLAS_PUBLIC_BUILD === '1');
    if (!styleSnapshot) styleData(json, files, thumbs, publicBuild);
    cinelexData(json, files, publicBuild);
    state = { signature, json, files, thumbs };
    return state;
  }

  return {
    name: 'prompt-atlas-library',
    configResolved(config) {
      if (config.command === 'build') output = resolve(config.root, config.build.outDir);
    },
    configureServer(server) {
      server.middlewares.use(async (request, response, next) => {
        const key = new URL(request.url, 'http://localhost').pathname.slice(1);
        if (!key.startsWith('library/')) return next();
        if (!['GET', 'HEAD'].includes(request.method)) return response.writeHead(405).end();
        try {
          const { json, files, thumbs } = library();
          if (files.has(key)) return serveFile(request, response, files.get(key), mime[extname(key)]);
          const bytes = json.has(key) ? Buffer.from(JSON.stringify(json.get(key))) :
            thumbs.has(key) ? await thumbnail(key, thumbs.get(key)) : null;
          if (!bytes) return response.writeHead(404).end();
          response.writeHead(200, {
            'Content-Type': mime[extname(key)], 'Content-Length': bytes.length,
            'Cache-Control': thumbs.has(key) ? 'public, max-age=31536000, immutable' : 'no-cache',
          });
          response.end(request.method === 'HEAD' ? undefined : bytes);
        } catch (error) {
          server.config.logger.error(error.message);
          response.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' }).end('资源库读取失败，请检查本地数据。');
        }
      });
    },
    async closeBundle() {
      if (!output) return;
      const { json, files, thumbs } = library();
      const write = async (key, operation) => {
        const destination = resolve(output, key);
        if (!destination.startsWith(output + sep)) throw new Error(`输出路径无效：${key}`);
        await mkdir(dirname(destination), { recursive: true });
        await operation(destination);
      };
      const jobs = [
        ...[...json].map(([key, data]) => [key, (dest) => writeFile(dest, JSON.stringify(data))]),
        ...[...files].map(([key, path]) => [key, (dest) => copyFile(path, dest, constants.COPYFILE_FICLONE)]),
        ...[...thumbs].map(([key, path]) => [key, async (dest) => writeFile(dest, await thumbnail(key, path))]),
      ];
      for (let index = 0; index < jobs.length; index += 8) {
        await Promise.all(jobs.slice(index, index + 8).map(([key, operation]) => write(key, operation)));
      }
      console.log(`Prompt Atlas 数据已构建：${json.size} 份目录与详情，${files.size} 项媒体，${thumbs.size} 张预览衍生图。`);
    },
  };
}
