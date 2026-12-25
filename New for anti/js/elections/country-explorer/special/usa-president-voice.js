import { escapeHtml } from '../../ui.js';

// The president's own words: Truth Social posts, press sessions and interviews.
// Collected once for 정책 › 미국 › 백악관 (scripts/us_executive/voices.py) and read here from the same file.
const SOURCE = '/public/data/us_executive/voices_white-house_v1.json';
const PERSON = 'donald-trump';
const KIND = { interview: '인터뷰', press: '기자회견' };
const SHOWN = 6;

const link = (url, text, title) => (String(url).startsWith('https://')
    ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(title)}">${escapeHtml(text)} ↗</a>` : escapeHtml(text));
const clip = (text, size) => {
    const all = [...String(text || '')];
    return all.length > size ? `${all.slice(0, size).join('').trimEnd()}…` : all.join('');
};
const kst = (value) => new Date(value).toLocaleString('sv-SE', { timeZone: 'Asia/Seoul' }).slice(5, 16);
const list = (rows, empty) => (rows.length ? `<ul class="usa-president-voice-list">${rows.join('')}</ul>` : `<p class="elections-panel-note">${empty}</p>`);

export const usaPresidentVoiceSlot = () => '<div data-usa-president-voice role="status"></div>';

export const presidentVoiceHtml = (data) => {
    const mine = (rows) => (rows || []).filter((row) => row.person === PERSON).slice(0, SHOWN);
    const posts = mine(data.posts).map((row) => `<li><time>${escapeHtml(kst(row.at))}</time>
        ${link(row.url, clip(String(row.ko || row.text).replace(/https?:\/\/\S+/g, '').replace(/[:\s]+$/, '') || row.text, 180), row.text)}</li>`);
    const talks = mine(data.interviews).map((row) => `<li><time>${escapeHtml(row.date.slice(5))}</time> <span>${escapeHtml(KIND[row.kind] || '')} · ${escapeHtml(row.outlet)}</span>
        ${link(row.url, row.ko || row.title, row.title)}</li>`);
    return `<div class="usa-politics-related-grid usa-president-voice">
        <div class="elections-card"><div class="elections-card-label">트럼프 트루스소셜</div>${list(posts, '수집된 게시물이 없습니다.')}</div>
        <div class="elections-card"><div class="elections-card-label">트럼프 언론 인터뷰·기자회견</div>${list(talks, '수집된 인터뷰가 없습니다.')}</div>
    </div>
    <p class="elections-panel-note usa-president-voice-note">한국어는 AI 번역입니다. <a href="/policy/us/department/white-house">정책 › 백악관에서 모두 보기</a></p>`;
};

const ensureStyle = () => {
    if (document.getElementById('usa-president-voice-css')) return;
    const css = document.createElement('link');
    css.id = 'usa-president-voice-css';
    css.rel = 'stylesheet';
    css.href = new URL('./usa-president-voice.css?v=1', import.meta.url).href;
    document.head.append(css);
};

export const mountUsaPresidentVoice = async (root) => {
    const slot = root?.querySelector('[data-usa-president-voice]');
    if (!slot) return;
    ensureStyle();
    try {
        const response = await fetch(SOURCE, { cache: 'no-cache' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const html = presidentVoiceHtml(await response.json());
        if (slot.isConnected) slot.innerHTML = html;
    } catch {
        if (slot.isConnected) slot.innerHTML = '<p class="elections-panel-note">대통령 발언을 불러오지 못했습니다.</p>';
    }
};
